"""Durable additional games and account-session security controls."""
import hashlib, asyncio, json, re
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

class Start(BaseModel):
    kind: str = Field(pattern='^(connect4|rps)$')
    opponent: str = Field(pattern='^[a-f0-9]{32}$')
class Move(BaseModel):
    revision: int = Field(ge=0)
    move: str = Field(max_length=8)
class PasswordChange(BaseModel):
    current: str = Field(min_length=1,max_length=128)
    new: str = Field(min_length=10,max_length=128)
    otp: str | None = Field(default=None,pattern=r"^\d{6}$")

def session_id(digest): return hashlib.sha256(('linkora-session-id:'+digest).encode()).hexdigest()
def win(board, x, y, mark):
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        total=1
        for sign in (-1,1):
            for step in range(1,4):
                xx=x+sign*step*dx;yy=y+sign*step*dy
                if not(0<=xx<7 and 0<=yy<6) or board[yy*7+xx]!=mark: break
                total+=1
        if total>=4:return True
    return False

def public_game(g,uid):
    if g is None:return None
    g=json.loads(g) if isinstance(g,str) else dict(g)
    choices=g.pop('choices',{})
    if g['kind']=='rps':
        g['played']=list(choices);g['myChoice']=choices.get(uid)
        if g['winner']:g['revealed']=choices
    return g

def install(s):
    app=s.app
    with s.db() as c:c.execute('CREATE TABLE IF NOT EXISTS extra_games(room TEXT PRIMARY KEY REFERENCES rooms(id), state TEXT NOT NULL)')
    def read(c,r):
        row=c.execute('SELECT state FROM extra_games WHERE room=?',(r,)).fetchone()
        return json.loads(row[0]) if row else None
    def save(c,r,g):c.execute('INSERT INTO extra_games(room,state) VALUES(?,?) ON CONFLICT(room) DO UPDATE SET state=excluded.state',(r,json.dumps(g)))
    async def update(r):await s.notify(s.member_ids(r),{'type':'extra_game_changed','room_id':r})
    @app.get('/api/rooms/{r}/play')
    def game(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:s.require_member(c,r,u);return public_game(read(c,r),u)
    @app.post('/api/rooms/{r}/play')
    async def start(req:Request,r:str,p:Start):
        u=s.user(req)['id'];s.rate(('extra-start',u),15,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);s.require_member(c,r,p.opponent)
            if u==p.opponent:raise HTTPException(400,'Choose another participant')
            old=read(c,r)
            if old and not old['winner']:raise HTTPException(409,'Game already in progress')
            g={'id':s.uid(),'kind':p.kind,'players':[u,p.opponent],'revision':0,'winner':'','turn':u if p.kind=='connect4' else None,'board':'.'*42 if p.kind=='connect4' else None,'choices':{}}
            save(c,r,g)
        await update(r);return public_game(g,u)
    @app.post('/api/rooms/{r}/play/move')
    async def move(req:Request,r:str,p:Move):
        u=s.user(req)['id'];s.rate(('extra-move',u),120,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);g=read(c,r)
            if not g or g['winner']:raise HTTPException(409,'No active game')
            if u not in g['players']:raise HTTPException(403,'Spectators cannot play')
            if p.revision!=g['revision']:raise HTTPException(409,'Game changed; refresh')
            if g['kind']=='connect4':
                if g['turn']!=u:raise HTTPException(403,'Wait for your turn')
                if not re.fullmatch('[0-6]',p.move):raise HTTPException(400,'Invalid column')
                x=int(p.move);board=list(g['board']);y=next((i for i in range(5,-1,-1) if board[i*7+x]=='.'),None)
                if y is None:raise HTTPException(409,'Column full')
                mark='X' if u==g['players'][0] else 'O';board[y*7+x]=mark;g['board']=''.join(board)
                if win(board,x,y,mark):g['winner']=u
                elif '.' not in board:g['winner']='draw'
                else:g['turn']=next(i for i in g['players'] if i!=u)
            else:
                if p.move not in ('rock','paper','scissors'):raise HTTPException(400,'Invalid move')
                if u in g['choices']:raise HTTPException(409,'Already chosen')
                g['choices'][u]=p.move
                if len(g['choices'])==2:
                    a,b=g['players'];x,y=g['choices'][a],g['choices'][b];g['winner']='draw' if x==y else a if (x,y) in (('rock','scissors'),('paper','rock'),('scissors','paper')) else b
            g['revision']+=1;save(c,r,g)
        await update(r);return public_game(g,u)
    @app.post('/api/rooms/{r}/play/forfeit')
    async def forfeit(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);g=read(c,r)
            if not g or g['winner']:raise HTTPException(409,'No active game')
            if u not in g['players']:raise HTTPException(403,'Spectators cannot forfeit')
            g['winner']=next(i for i in g['players'] if i!=u);g['revision']+=1;save(c,r,g)
        await update(r);return public_game(g,u)
    async def close_digests(digests):
        for peers in list(s.sockets.values()):
            for ws in list(peers):
                raw=ws.cookies.get('linkora_session')
                if raw and s.token_hash(raw) in digests:await s.disconnect_session(raw)
    @app.get('/api/security/sessions')
    def sessions(req:Request):
        u=s.user(req)['id'];current=s.token_hash(req.cookies['linkora_session'])
        with s.db() as c:return [{'id':session_id(t),'expires':exp,'current':t==current} for t,exp in c.execute('SELECT token,expires FROM sessions WHERE user_id=? AND expires>?',(u,s.now()))]
    @app.delete('/api/security/sessions/{sid}')
    async def revoke(req:Request,sid:str):
        u=s.user(req)['id'];current=s.token_hash(req.cookies['linkora_session'])
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');digest=next((t for t, in c.execute('SELECT token FROM sessions WHERE user_id=?',(u,)) if session_id(t)==sid),None)
            if not digest:raise HTTPException(404,'Session not found')
            if digest==current:raise HTTPException(400,'Use sign out for this session')
            c.execute('DELETE FROM sessions WHERE token=? AND user_id=?',(digest,u))
        await close_digests({digest});return {'ok':True}
    @app.post('/api/security/password')
    async def change_password(req:Request,p:PasswordChange):
        u=s.user(req)['id'];current=s.token_hash(req.cookies['linkora_session']);s.rate(('password-change',u),5,300)
        with s.db() as c:old=c.execute('SELECT password FROM users WHERE id=?',(u,)).fetchone()[0]
        if not await asyncio.to_thread(s.check_password,p.current,old):raise HTTPException(403,'Incorrect current password')
        if p.current==p.new:raise HTTPException(400,'Choose a different password')
        new=await asyncio.to_thread(s.password_hash,p.new)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM sessions WHERE token=? AND user_id=? AND expires>?',(current,u,s.now())).fetchone():raise HTTPException(401,'Sign in required')
            s.auth2fa.require_code(s,c,u,p.otp)
            if c.execute('UPDATE users SET password=? WHERE id=? AND password=?',(new,u,old)).rowcount!=1:raise HTTPException(409,'Password changed; try again')
            # Preserve a high-entropy emergency recovery code for TOTP-enabled accounts.
            if not c.execute('SELECT 1 FROM totp_factors WHERE user_id=?',(u,)).fetchone():c.execute('DELETE FROM recovery_codes WHERE user_id=?',(u,))
            c.execute('DELETE FROM totp_pending WHERE user_id=?',(u,))
            revoked={t for t, in c.execute('SELECT token FROM sessions WHERE user_id=? AND token<>?',(u,current))};c.execute('DELETE FROM sessions WHERE user_id=? AND token<>?',(u,current))
        await close_digests(revoked);return {'ok':True,'revoked':len(revoked)}
