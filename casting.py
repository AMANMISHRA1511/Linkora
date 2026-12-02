"""Same-account, session-scoped casting for shared unencrypted video files.
No screen interception, native Chromecast, third-party media extraction or remote OS control.
"""
import secrets,time
from fastapi import HTTPException,Request
from pydantic import BaseModel,Field
from video import video_type

class Connect(BaseModel):
    code:str=Field(pattern=r'^\d{6}$')
    room:str=Field(pattern=r'^[a-f0-9]{32}$')
    file_id:str=Field(pattern=r'^[a-f0-9]{32}$')
class Playback(BaseModel):
    version:int=Field(ge=1)
    playing:bool
    position:float=Field(ge=0,le=86400,allow_inf_nan=False)

PAIR_TTL=120
ACTIVE_TTL=1800

def install(s):
    app=s.app
    with s.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS cast_sessions(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),
         receiver TEXT NOT NULL,sender TEXT,code TEXT UNIQUE,room TEXT REFERENCES rooms(id),file_id TEXT REFERENCES files(id),
         status TEXT NOT NULL,position REAL NOT NULL DEFAULT 0,playing INTEGER NOT NULL DEFAULT 0,updated REAL NOT NULL,version INTEGER NOT NULL DEFAULT 1,expires REAL NOT NULL)''')
        c.execute('CREATE INDEX IF NOT EXISTS cast_devices ON cast_sessions(owner,receiver,sender,expires)')
    def identity(req):return s.user(req)['id'],s.token_hash(req.cookies['linkora_session'])
    def current(c,u,t,ident=None):
        args=[u,t,t,time.time(),s.now(),s.now()]
        sql='''SELECT cs.*,f.name FROM cast_sessions cs LEFT JOIN files f ON cs.file_id=f.id
           WHERE cs.owner=? AND (cs.receiver=? OR cs.sender=?) AND cs.expires>?
           AND EXISTS(SELECT 1 FROM sessions se WHERE se.token=cs.receiver AND se.user_id=cs.owner AND se.expires>?)
           AND (cs.sender IS NULL OR EXISTS(SELECT 1 FROM sessions se WHERE se.token=cs.sender AND se.user_id=cs.owner AND se.expires>?))'''
        if ident:sql+=' AND cs.id=?';args.append(ident)
        return c.execute(sql+' ORDER BY cs.updated DESC LIMIT 1',args).fetchone()
    def clean(c):
        c.execute('''DELETE FROM cast_sessions WHERE expires<=? OR NOT EXISTS(SELECT 1 FROM sessions se WHERE se.token=receiver AND se.expires>?) OR (sender IS NOT NULL AND NOT EXISTS(SELECT 1 FROM sessions se WHERE se.token=sender AND se.expires>?))''',(time.time(),s.now(),s.now()))
    def snapshot(row,t):
        if not row:return None
        receiver=row['receiver']==t
        return {'id':row['id'],'role':'receiver' if receiver else 'sender','status':row['status'],'code':row['code'] if receiver and row['status']=='waiting' else None,'name':row['name'],'position':row['position'],'playing':bool(row['playing']),'updated':row['updated'],'server_time':time.time(),'version':row['version'],'expires':row['expires'],'stream':f"/api/rooms/{row['room']}/videos/{row['file_id']}/stream" if receiver and row['status']=='active' else None}
    @app.get('/api/cast')
    def state(req:Request):
        u,t=identity(req)
        with s.db() as c:return {'cast':snapshot(current(c,u,t),t)}
    @app.post('/api/cast/receiver')
    def receive(req:Request):
        u,t=identity(req);s.rate(('cast-receiver',u),10,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');clean(c)
            if current(c,u,t):raise HTTPException(409,'End the existing cast session first')
            for _ in range(20):
                code=f'{secrets.randbelow(1000000):06d}'
                if not c.execute('SELECT 1 FROM cast_sessions WHERE code=?',(code,)).fetchone():break
            else:raise HTTPException(503,'Try generating another code')
            ts=time.time();c.execute('INSERT INTO cast_sessions(id,owner,receiver,code,status,updated,expires) VALUES(?,?,?,?,?,?,?)',(s.uid(),u,t,code,'waiting',ts,ts+PAIR_TTL))
            return {'cast':snapshot(current(c,u,t),t)}
    @app.post('/api/cast/connect')
    def connect(req:Request,p:Connect):
        u,t=identity(req);s.rate(('cast-connect',u),10,120)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');clean(c)
            if current(c,u,t):raise HTTPException(409,'End the existing cast session first')
            row=c.execute('SELECT * FROM cast_sessions WHERE code=? AND owner=? AND status=? AND receiver<>?',(p.code,u,'waiting',t)).fetchone()
            if not row:raise HTTPException(404,'Code expired or not available on your account')
            s.require_member(c,p.room,u);f=c.execute('SELECT * FROM files WHERE room_id=? AND id=?',(p.room,p.file_id)).fetchone()
            if not f:raise HTTPException(404,'Video not found')
            if not video_type(s.BLOBS/p.file_id,f['name']):raise HTTPException(415,'Select a supported shared video')
            ts=time.time();c.execute("UPDATE cast_sessions SET sender=?,room=?,file_id=?,code=NULL,status='pending',updated=?,version=version+1,expires=? WHERE id=?",(t,p.room,p.file_id,ts,ts+PAIR_TTL,row['id']))
            return {'cast':snapshot(current(c,u,t),t)}
    @app.post('/api/cast/{ident}/accept')
    def accept(req:Request,ident:str):
        u,t=identity(req)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');row=current(c,u,t,ident)
            if not row:raise HTTPException(404,'Cast unavailable')
            if row['receiver']!=t or row['status']!='pending':raise HTTPException(403,'Only the receiving device can approve')
            ts=time.time();c.execute("UPDATE cast_sessions SET status='active',updated=?,version=version+1,expires=? WHERE id=?",(ts,ts+ACTIVE_TTL,ident));return {'cast':snapshot(current(c,u,t,ident),t)}
    @app.put('/api/cast/{ident}/playback')
    def playback(req:Request,ident:str,p:Playback):
        u,t=identity(req);s.rate(('cast-playback',u),60,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');row=current(c,u,t,ident)
            if not row:raise HTTPException(404,'Cast unavailable')
            if row['sender']!=t or row['status']!='active':raise HTTPException(403,'Only the approved sender controls playback')
            if row['version']!=p.version:raise HTTPException(409,'Refresh casting state')
            s.require_member(c,row['room'],u);ts=time.time();c.execute('UPDATE cast_sessions SET position=?,playing=?,updated=?,version=version+1,expires=? WHERE id=?',(p.position,int(p.playing),ts,ts+ACTIVE_TTL,ident));return {'cast':snapshot(current(c,u,t,ident),t)}
    @app.delete('/api/cast/{ident}')
    def end(req:Request,ident:str):
        u,t=identity(req)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');row=current(c,u,t,ident)
            if not row:raise HTTPException(404,'Cast unavailable')
            c.execute('DELETE FROM cast_sessions WHERE id=?',(ident,))
        return {'cast':None}
