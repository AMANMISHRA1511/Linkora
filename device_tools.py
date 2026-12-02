"""Room-scoped device utilities: verified key exchange directory and presentation controls."""
import base64, hmac
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

class PublicKey(BaseModel):
    public_key: str = Field(pattern=r'^[A-Za-z0-9_-]{87}$')
class Presentation(BaseModel):
    helper: str = Field(pattern=r'^[a-f0-9]{32}$')
    pages: list[str] = Field(min_length=1,max_length=30)
class Step(BaseModel):
    revision: int = Field(ge=1)
    direction: int = Field(ge=-1,le=1)


def install(s):
    app=s.app
    with s.db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS pair_keys(room TEXT REFERENCES rooms(id),member TEXT REFERENCES users(id),public_key TEXT NOT NULL,PRIMARY KEY(room,member));
        CREATE TABLE IF NOT EXISTS presentations(room TEXT PRIMARY KEY REFERENCES rooms(id),host TEXT NOT NULL,helper TEXT NOT NULL,host_token TEXT NOT NULL,helper_token TEXT, pages TEXT NOT NULL,page INTEGER NOT NULL,revision INTEGER NOT NULL,expires INTEGER NOT NULL);''')
    import json
    def direct(c,r,u):
        room=s.require_member(c,r,u)
        if room['kind']!='chat':raise HTTPException(409,'Verified keys are for fixed two-person direct conversations only')
        members=c.execute('SELECT user_id FROM members WHERE room_id=?',(r,)).fetchall()
        if len(members)!=2: raise HTTPException(409,'Verified keys are for two-person rooms only')
    @app.get('/api/rooms/{r}/device-keys')
    def keys(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:
            direct(c,r,u)
            return [dict(x) for x in c.execute('SELECT member,public_key FROM pair_keys WHERE room=? ORDER BY member',(r,))]
    @app.put('/api/rooms/{r}/device-keys')
    def publish(req:Request,r:str,p:PublicKey):
        u=s.user(req)['id']
        try:
            raw=base64.urlsafe_b64decode(p.public_key+'=')
            if len(raw)!=65 or raw[0]!=4 or base64.urlsafe_b64encode(raw).decode().rstrip('=')!=p.public_key:raise ValueError()
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),raw)
        except ValueError:raise HTTPException(400,'Invalid P-256 public key')
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');direct(c,r,u)
            old=c.execute('SELECT public_key FROM pair_keys WHERE room=? AND member=?',(r,u)).fetchone()
            if old and old[0]!=p.public_key:raise HTTPException(409,'Key is pinned to the original device; use the original device or a new room')
            c.execute('INSERT OR IGNORE INTO pair_keys VALUES(?,?,?)',(r,u,p.public_key))
        return {'published':True}
    def current(c,r):
        row=c.execute('SELECT * FROM presentations WHERE room=? AND expires>?',(r,s.now())).fetchone()
        if row and not c.execute('SELECT 1 FROM sessions WHERE token=? AND expires>?',(row['host_token'],s.now())).fetchone():return None
        if row and row['helper_token'] and not c.execute('SELECT 1 FROM sessions WHERE token=? AND expires>?',(row['helper_token'],s.now())).fetchone():return None
        return row
    def view(row,u):
        if not row or u not in (row['host'],row['helper']):return None
        return {'host':row['host'],'helper':row['helper'],'accepted':bool(row['helper_token']),'page':row['page'],'revision':row['revision'],'expires':row['expires'],'pages':json.loads(row['pages']) if row['helper_token'] or u==row['host'] else []}
    def token(req):return s.token_hash(req.cookies.get('linkora_session',''))
    @app.get('/api/rooms/{r}/presentation')
    def get(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:s.require_member(c,r,u);return {'presentation':view(current(c,r),u)}
    @app.post('/api/rooms/{r}/presentation')
    async def start(req:Request,r:str,p:Presentation):
        u=s.user(req)['id'];pages=[x.strip() for x in p.pages]
        if any(not x or len(x)>2000 for x in pages) or p.helper==u:raise HTTPException(400,'Choose a different participant and 1-30 nonempty pages (2000 characters each)')
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);s.require_member(c,r,p.helper)
            if current(c,r):raise HTTPException(409,'A presentation is already active')
            c.execute('DELETE FROM presentations WHERE room=?',(r,));c.execute('INSERT INTO presentations VALUES(?,?,?,?,?,?,?,?,?)',(r,u,p.helper,token(req),None,json.dumps(pages),0,1,s.now()+600));data=view(current(c,r),u)
        await s.notify([u,p.helper],{'type':'presentation_changed','room_id':r});return {'presentation':data}
    @app.post('/api/rooms/{r}/presentation/accept')
    async def accept(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);row=current(c,r)
            if not row or row['helper']!=u or row['helper_token']:raise HTTPException(403,'No unaccepted invitation for you')
            c.execute('UPDATE presentations SET helper_token=?,revision=revision+1 WHERE room=?',(token(req),r));data=view(current(c,r),u);host=row['host']
        await s.notify([host,u],{'type':'presentation_changed','room_id':r});return {'presentation':data}
    @app.put('/api/rooms/{r}/presentation')
    async def move(req:Request,r:str,p:Step):
        u=s.user(req)['id'];s.rate(('presentation-step',u),30,10)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);row=current(c,r)
            if not row or not row['helper_token'] or not ((row['host']==u and hmac.compare_digest(row['host_token'],token(req))) or (row['helper']==u and hmac.compare_digest(row['helper_token'],token(req)))):raise HTTPException(403,'Control is not authorized on this device')
            if not c.execute('SELECT 1 FROM sessions WHERE token=? AND expires>?',(row['helper_token'],s.now())).fetchone():raise HTTPException(403,'Helper session expired')
            if p.revision!=row['revision']:raise HTTPException(409,'Refresh presentation state')
            if p.direction==0:raise HTTPException(400,'Choose previous or next')
            page=max(0,min(len(json.loads(row['pages']))-1,row['page']+p.direction))
            c.execute('UPDATE presentations SET page=?,revision=revision+1 WHERE room=?',(page,r));data=view(current(c,r),u);ids=[row['host'],row['helper']]
        await s.notify(ids,{'type':'presentation_changed','room_id':r});return {'presentation':data}
    @app.delete('/api/rooms/{r}/presentation')
    async def end(req:Request,r:str):
        u=s.user(req)['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);row=c.execute('SELECT * FROM presentations WHERE room=?',(r,)).fetchone()
            if not row or u not in (row['host'],row['helper']):raise HTTPException(404,'Presentation not found')
            ids=[row['host'],row['helper']];c.execute('DELETE FROM presentations WHERE room=?',(r,))
        await s.notify(ids,{'type':'presentation_changed','room_id':r});return {'presentation':None}
