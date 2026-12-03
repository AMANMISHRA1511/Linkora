"""Linkora working web release. Authenticated LAN/Internet signaling and storage."""
from __future__ import annotations
import asyncio, base64, hashlib, hmac, json, os, re, secrets, sqlite3, time, uuid, threading, sys
from contextlib import contextmanager
from pathlib import Path
from collections import defaultdict, deque
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, UploadFile, File, Form, Query
import auth2fa
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('LINKORA_DATA', str(ROOT/'data')))
DATA.mkdir(parents=True, exist_ok=True)
BLOBS = DATA/'files'; BLOBS.mkdir(exist_ok=True)
DB = DATA/'linkora.sqlite3'
MAX_FILE = int(os.environ.get('LINKORA_MAX_FILE_MB','64'))*1024*1024
MAX_CALL = 6
MAX_ROOM = 20
SESSION_TTL = 7*86400
app = FastAPI(title='Linkora', version='0.8.0', docs_url='/api/docs' if os.environ.get('LINKORA_DEV_DOCS')=='1' else None, redoc_url=None)

@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        yield c
        c.commit()
    except BaseException:
        c.rollback(); raise
    finally: c.close()

def now(): return int(time.time())
def uid(): return uuid.uuid4().hex
def token_hash(value): return hashlib.sha256(value.encode()).hexdigest()
def asdict(row): return dict(row) if row else None

def init():
    with db() as c:
        c.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE NOT NULL, display TEXT NOT NULL, password TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('chat','meeting')),title TEXT NOT NULL,owner TEXT NOT NULL REFERENCES users(id),code TEXT UNIQUE,code_expires INTEGER,created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS members(room_id TEXT REFERENCES rooms(id) ON DELETE CASCADE,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,joined INTEGER NOT NULL,PRIMARY KEY(room_id,user_id));
        CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('pair','join')),sender TEXT REFERENCES users(id),recipient TEXT REFERENCES users(id),room_id TEXT REFERENCES rooms(id),state TEXT NOT NULL DEFAULT 'pending',created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY,room_id TEXT NOT NULL REFERENCES rooms(id),owner TEXT NOT NULL REFERENCES users(id),name TEXT NOT NULL,size INTEGER NOT NULL,sha256 TEXT NOT NULL,created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,room_id TEXT NOT NULL REFERENCES rooms(id),sender TEXT NOT NULL REFERENCES users(id),kind TEXT NOT NULL CHECK(kind IN ('text','file')),body TEXT NOT NULL,file_id TEXT REFERENCES files(id),client_id TEXT NOT NULL,created INTEGER NOT NULL,UNIQUE(sender,client_id));
        CREATE TABLE IF NOT EXISTS games(room_id TEXT PRIMARY KEY REFERENCES rooms(id) ON DELETE CASCADE,x TEXT NOT NULL REFERENCES users(id),o TEXT NOT NULL REFERENCES users(id),board TEXT NOT NULL,turn TEXT NOT NULL,winner TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS ix_messages ON messages(room_id,created,id);
        CREATE INDEX IF NOT EXISTS ix_requests ON requests(recipient,state);
        CREATE INDEX IF NOT EXISTS ix_sessions ON sessions(expires);
        ''')
init()

def password_hash(password,salt=None):
    salt = salt or secrets.token_bytes(16)
    k = hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32)
    return salt.hex()+':'+k.hex()
def check_password(p,stored):
    try: return hmac.compare_digest(password_hash(p,bytes.fromhex(stored.split(':')[0])),stored)
    except (ValueError,TypeError): return False

def auth_token(raw):
    if not raw: return None
    with db() as c:
        return asdict(c.execute('SELECT u.id,u.username,u.display,u.created FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.token=? AND s.expires>? AND NOT EXISTS(SELECT 1 FROM account_flags f WHERE f.user_id=u.id AND f.suspended=1)',(token_hash(raw),now())).fetchone())
def user(req):
    u=auth_token(req.cookies.get('linkora_session'))
    if not u: raise HTTPException(401,'Sign in required')
    return u

def issue_session(u,req,expected_password=None,otp=None):
    t=secrets.token_urlsafe(32)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM account_flags WHERE user_id=? AND suspended=1',(u['id'],)).fetchone():raise HTTPException(403,'Account unavailable')
        if expected_password is not None and not c.execute('SELECT 1 FROM users WHERE id=? AND password=?',(u['id'],expected_password)).fetchone():raise HTTPException(401,'Invalid username or password')
        auth2fa.require_code(sys.modules[__name__],c,u['id'],otp)
        c.execute('DELETE FROM sessions WHERE expires<=?',(now(),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(token_hash(t),u['id'],now()+SESSION_TTL))
    res=JSONResponse(u)
    res.set_cookie('linkora_session',t,httponly=True,samesite='strict',secure=req.url.scheme=='https' or os.environ.get('LINKORA_SECURE_COOKIE')=='1',max_age=SESSION_TTL,path='/')
    return res

limits=defaultdict(deque)
limit_windows={}
rate_lock=threading.Lock()
rate_cleanup=0.0
def rate(key,max_hits,window):
    global rate_cleanup
    t=time.monotonic()
    with rate_lock:
        if t>=rate_cleanup:
            for k,q in list(limits.items()):
                if not q or q[-1]<=t-limit_windows.get(k,300):
                    limits.pop(k,None);limit_windows.pop(k,None)
            for k in list(limit_windows):
                if k not in limits:limit_windows.pop(k,None)
            rate_cleanup=t+60
        if key not in limits and len(limits)>=100000:raise HTTPException(429,'Rate-limit capacity reached. Try again later.')
        q=limits[key];limit_windows[key]=window
        while q and q[0]<=t-window: q.popleft()
        if len(q)>=max_hits: raise HTTPException(429,'Too many attempts. Try again later.')
        q.append(t)

def same_origin(req):
    origin=req.headers.get('origin')
    if not origin: return True # API clients still require a session token
    host=req.headers.get('host','')
    return origin in ('http://'+host,'https://'+host)

@app.middleware('http')
async def security(req, call_next):
    if req.method not in ('GET','HEAD','OPTIONS') and not same_origin(req):
        return JSONResponse({'detail':'Cross-origin request rejected'},status_code=403)
    if req.url.path.startswith('/api/') and req.method in ('POST','PUT','PATCH'):
        try:
            size=int(req.headers.get('content-length','0'))
        except ValueError: return JSONResponse({'detail':'Invalid content length'},status_code=400)
        if size>MAX_FILE+1024*1024: return JSONResponse({'detail':'Upload too large'},status_code=413)
    res=await call_next(req)
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['Referrer-Policy']='no-referrer'
    res.headers['X-Frame-Options']='DENY'
    res.headers['Permissions-Policy']='camera=(self), microphone=(self), display-capture=(self)'
    res.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob: https://jamendo.com https://*.jamendo.com; connect-src 'self' ws: wss:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    res.headers['Content-Security-Policy'] += "; frame-src https://www.youtube-nocookie.com" + "".join(" https://"+h for h in video.peers())
    if req.url.path.startswith('/api/') or req.url.path=='/': res.headers['Cache-Control']='no-store'
    return res

class Register(BaseModel):
    username:str=Field(min_length=3,max_length=32)
    display:str=Field(min_length=1,max_length=40)
    password:str=Field(min_length=10,max_length=128)
class Login(BaseModel):
    username:str=Field(max_length=32)
    password:str=Field(max_length=128)
    otp:str|None=Field(default=None,pattern=r"^\d{6}$")
class Code(BaseModel): code:str=Field(pattern=r'^\d{6}$')
class Handle(BaseModel): username:str=Field(min_length=3,max_length=32)
class Decision(BaseModel): accept:bool
class Meeting(BaseModel): title:str=Field(min_length=1,max_length=80)
class Message(BaseModel):
    body:str=Field(min_length=1,max_length=8000)
    client_id:str=Field(min_length=8,max_length=100)
class GameMove(BaseModel): cell:int=Field(ge=0,le=8)

@app.post('/api/register')
async def register(req:Request,p:Register):
    rate(('register',req.client.host),12,300)
    name=p.username.strip().lower(); display=p.display.strip()
    if not re.fullmatch(r'[a-z0-9_]{3,32}',name) or not display: raise HTTPException(400,'Use 3-32 lowercase letters, numbers or underscores for username.')
    u={'id':uid(),'username':name,'display':display,'created':now()}
    hashed=await asyncio.to_thread(password_hash,p.password)
    try:
        with db() as c: c.execute('INSERT INTO users VALUES(?,?,?,?,?)',(u['id'],name,display,hashed,u['created']))
    except sqlite3.IntegrityError: raise HTTPException(409,'Username is already in use')
    return issue_session(u,req)

@app.post('/api/login')
async def login(req:Request,p:Login):
    rate(('login-ip',req.client.host),60,120)
    rate(('login',req.client.host,p.username.strip().lower()),8,120)
    with db() as c: row=c.execute('SELECT * FROM users WHERE username=?',(p.username.strip(),)).fetchone()
    if not row or not await asyncio.to_thread(check_password,p.password,row['password']): raise HTTPException(401,'Invalid username or password')
    return issue_session({k:row[k] for k in ('id','username','display','created')},req,row['password'],p.otp)

@app.post('/api/logout')
async def logout(req:Request):
    raw=req.cookies.get('linkora_session')
    if raw:
        with db() as c: c.execute('DELETE FROM sessions WHERE token=?',(token_hash(raw),))
        # Revoke this session's live sockets before acknowledging logout.
        await disconnect_session(raw)
    res=JSONResponse({'ok':True}); res.delete_cookie('linkora_session',path='/'); return res

@app.get('/api/me')
def me(req:Request): return user(req)

@app.get('/api/health')
def health():
    with db() as c: c.execute('SELECT 1').fetchone()
    return {'status':'ok','version':'0.8.0'}

# All durable room state is in SQLite. Connections and call presence are transient.
sockets=defaultdict(set)
# room -> user -> websocket (one active calling device per user per room)
active=defaultdict(dict)
consents=defaultdict(dict)
recording=defaultdict(set)

async def send_one(ws,payload):
    # Revalidate before outbound delivery, not only when a client sends data.
    # An expired/revoked session must never keep receiving private events.
    if not auth_token(ws.cookies.get('linkora_session')):
        try: await ws.close(code=1008)
        except Exception: pass
        return
    try: await ws.send_json(payload)
    except Exception: pass

async def disconnect_session(raw):
    # Only the logged-out session is revoked; other signed-in devices remain valid.
    for ident, peers in list(sockets.items()):
        for ws in list(peers):
            if ws.cookies.get('linkora_session') != raw: continue
            peers.discard(ws)
            for r in list(active): await leave_call(r,ident,ws)
            try: await ws.close(code=1008)
            except Exception: pass
async def notify(ids,payload):
    ids=set(ids)
    persist_event(ids,payload)
    for u in ids:
        for ws in list(sockets.get(u,())): await send_one(ws,payload)
def member_ids(r):
    with db() as c: return [x[0] for x in c.execute('SELECT user_id FROM members WHERE room_id=?',(r,))]
def require_member(c,r,u):
    row=c.execute('SELECT rooms.* FROM rooms JOIN members ON rooms.id=members.room_id WHERE rooms.id=? AND members.user_id=?',(r,u)).fetchone()
    if not row: raise HTTPException(404,'Room not found or access denied')
    return row

def unique_code(c,table,expiry_col):
    # One namespace across room and pairing codes, inside the write transaction.
    c.execute('DELETE FROM codes WHERE expires<=?',(now(),))
    c.execute('UPDATE rooms SET code=NULL, code_expires=NULL WHERE code_expires<=?',(now(),))
    for _ in range(100):
        v=str(secrets.randbelow(900000)+100000)
        if not c.execute('SELECT 1 FROM codes WHERE code=? UNION SELECT 1 FROM rooms WHERE code=?',(v,v)).fetchone(): return v
    raise HTTPException(503,'Could not allocate a connection code')

@app.post('/api/pair/code')
def pair_code(req:Request):
    u=user(req); rate(('code',u['id']),12,60)
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); c.execute('DELETE FROM codes WHERE user_id=?',(u['id'],)); code=unique_code(c,'codes','expires'); expires=now()+300
        c.execute('INSERT INTO codes VALUES(?,?,?)',(code,u['id'],expires))
    return {'code':code,'expires':expires}

@app.post('/api/pair/request')
async def pair_request(req:Request,p:Code):
    u=user(req); rate(('pair',u['id']),8,60)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT user_id FROM codes WHERE code=? AND expires>?',(p.code,now())).fetchone()
        if not row or row[0]==u['id']: raise HTTPException(404,'Valid connection code not found')
        result=_create_pair_request(c,u['id'],row[0])
    if result['status']=='pending': await notify([row[0]],{'type':'request','from':u['display']})
    return result

def _create_pair_request(c,sender,to):
    # The recipient approves a connection before chat or call access exists.
    existing=c.execute("SELECT r.id FROM rooms r JOIN members a ON a.room_id=r.id JOIN members b ON b.room_id=r.id WHERE r.kind='chat' AND a.user_id=? AND b.user_id=?",(sender,to)).fetchone()
    if existing: return {'status':'connected','room_id':existing[0]}
    c.execute("UPDATE requests SET state='expired' WHERE state='pending' AND created<?",(now()-600,))
    prev=c.execute("SELECT id FROM requests WHERE kind='pair' AND state='pending' AND sender=? AND recipient=?",(sender,to)).fetchone()
    rid=prev[0] if prev else uid()
    if not prev: c.execute('INSERT INTO requests(id,kind,sender,recipient,created) VALUES(?,?,?,?,?)',(rid,'pair',sender,to,now()))
    return {'status':'pending','request_id':rid}

@app.post('/api/pair/username')
async def pair_username(req:Request,p:Handle):
    u=user(req); rate(('pair',u['id']),8,60)
    name=p.username.strip().lower()
    if not re.fullmatch(r'[a-z0-9_]{3,32}',name): raise HTTPException(400,'Enter a valid Linkora username')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT id FROM users WHERE username=?',(name,)).fetchone()
        if not row or row[0]==u['id']: raise HTTPException(404,'Linkora user not found')
        result=_create_pair_request(c,u['id'],row[0])
    if result['status']=='pending': await notify([row[0]],{'type':'request','from':u['display']})
    return result

@app.get('/api/requests')
def get_requests(req:Request):
    u=user(req)
    with db() as c:
        return [dict(x) for x in c.execute("SELECT q.id,q.kind,q.created,s.display AS sender,s.username,r.title FROM requests q JOIN users s ON s.id=q.sender LEFT JOIN rooms r ON r.id=q.room_id WHERE q.recipient=? AND q.state='pending' AND q.created>? ORDER BY q.created DESC",(u['id'],now()-600))]

@app.post('/api/requests/{rid}/decision')
async def decide(req:Request,rid:str,p:Decision):
    u=user(req)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        q=c.execute("SELECT * FROM requests WHERE id=? AND recipient=? AND state='pending' AND created>?",(rid,u['id'],now()-600)).fetchone()
        if not q: raise HTTPException(404,'Request not found or expired')
        room=q['room_id']
        if p.accept and q['kind']=='pair':
            exists=c.execute("SELECT r.id FROM rooms r JOIN members a ON a.room_id=r.id JOIN members b ON b.room_id=r.id WHERE r.kind='chat' AND a.user_id=? AND b.user_id=?",(u['id'],q['sender'])).fetchone()
            if exists: room=exists[0]
            else:
                room=uid(); c.execute('INSERT INTO rooms VALUES(?,?,?,?,?,?,?)',(room,'chat','Direct chat',u['id'],None,None,now()))
                c.executemany('INSERT INTO members VALUES(?,?,?)',[(room,u['id'],now()),(room,q['sender'],now())])
        if p.accept and q['kind']=='join':
            r=require_member(c,room,u['id'])
            if r['owner']!=u['id']: raise HTTPException(403,'Only the meeting host may approve requests')
            if c.execute('SELECT COUNT(*) FROM members WHERE room_id=?',(room,)).fetchone()[0]>=MAX_ROOM: raise HTTPException(409,'Meeting membership limit reached')
            c.execute('INSERT OR IGNORE INTO members VALUES(?,?,?)',(room,q['sender'],now()))
        c.execute('UPDATE requests SET state=? WHERE id=?',('accepted' if p.accept else 'rejected',rid))
    await notify([u['id'],q['sender']],{'type':'request_decision','accepted':p.accept,'room_id':room if p.accept else None})
    if p.accept: await notify(member_ids(room),{'type':'rooms_changed','room_id':room})
    return {'accepted':p.accept,'room_id':room if p.accept else None}

@app.post('/api/meetings')
async def create_meeting(req:Request,p:Meeting):
    u=user(req); rate(('meeting',u['id']),10,60); title=p.title.strip()
    if not title: raise HTTPException(400,'Enter a meeting title')
    r=uid()
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); code=unique_code(c,'rooms','code_expires'); expiry=now()+86400
        c.execute('INSERT INTO rooms VALUES(?,?,?,?,?,?,?)',(r,'meeting',title,u['id'],code,expiry,now()))
        c.execute('INSERT INTO members VALUES(?,?,?)',(r,u['id'],now()))
    await notify([u['id']],{'type':'rooms_changed','room_id':r}); return {'id':r,'code':code,'code_expires':expiry}

@app.post('/api/meetings/join')
async def join_meeting(req:Request,p:Code):
    u=user(req); rate(('meeting-join',u['id']),8,60)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute("SELECT * FROM rooms WHERE code=? AND code_expires>? AND kind='meeting'",(p.code,now())).fetchone()
        if not r: raise HTTPException(404,'Meeting code not found or expired')
        if c.execute('SELECT 1 FROM members WHERE room_id=? AND user_id=?',(r['id'],u['id'])).fetchone(): return {'status':'connected','room_id':r['id']}
        c.execute("UPDATE requests SET state='expired' WHERE state='pending' AND created<?",(now()-600,))
        prev=c.execute("SELECT id FROM requests WHERE kind='join' AND sender=? AND room_id=? AND state='pending'",(u['id'],r['id'])).fetchone()
        if not prev: c.execute('INSERT INTO requests(id,kind,sender,recipient,room_id,created) VALUES(?,?,?,?,?,?)',(uid(),'join',u['id'],r['owner'],r['id'],now()))
    await notify([r['owner']],{'type':'request','from':u['display']}); return {'status':'pending'}

@app.post('/api/rooms/{r}/code')
def refresh_meeting_code(req:Request,r:str):
    u=user(req)
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); room=require_member(c,r,u['id'])
        if room['kind']!='meeting' or room['owner']!=u['id']: raise HTTPException(403,'Host only')
        code=unique_code(c,'rooms','code_expires'); expiry=now()+86400
        c.execute('UPDATE rooms SET code=?,code_expires=? WHERE id=?',(code,expiry,r))
    return {'code':code,'code_expires':expiry}

@app.get('/api/rooms')
def rooms(req:Request):
    u=user(req)
    with db() as c:
        rs=c.execute('SELECT r.* FROM rooms r JOIN members m ON m.room_id=r.id WHERE m.user_id=? ORDER BY r.created DESC',(u['id'],)).fetchall(); out=[]
        for row in rs:
            r=dict(row); members=[dict(x) for x in c.execute('SELECT u.id,u.display,u.username FROM users u JOIN members m ON m.user_id=u.id WHERE m.room_id=? ORDER BY u.display',(r['id'],))]
            r['members']=members
            if r['kind']=='chat': r['title']=next((m['display'] for m in members if m['id']!=u['id']),'Direct chat')
            if r['owner']!=u['id'] or (r['code_expires'] or 0)<=now(): r['code']=None
            r['last']=asdict(c.execute('SELECT body,kind,created FROM messages WHERE room_id=? ORDER BY rowid DESC LIMIT 1',(r['id'],)).fetchone())
            out.append(r)
        return out

def message_row(c,id):
    return asdict(c.execute('''SELECT m.*,u.display AS display,f.name AS file_name,f.size AS file_size,f.sha256 AS sha256 FROM messages m JOIN users u ON u.id=m.sender LEFT JOIN files f ON f.id=m.file_id WHERE m.id=?''',(id,)).fetchone())

@app.get('/api/rooms/{r}/messages')
def messages(req:Request,r:str,before:str|None=Query(default=None,pattern=r'^[a-f0-9]{32}$'),limit:int=Query(default=250,ge=1,le=250)):
    u=user(req)
    with db() as c:
        require_member(c,r,u['id'])
        params=[r]
        condition=''
        if before:
            cursor=c.execute('SELECT rowid FROM messages WHERE room_id=? AND id=?',(r,before)).fetchone()
            if not cursor:raise HTTPException(404,'Message cursor not found')
            condition=' AND m.rowid<?';params.append(cursor[0])
        params.append(limit)
        rows=c.execute('SELECT m.*,u.display AS display,f.name AS file_name,f.size AS file_size,f.sha256 AS sha256 FROM messages m JOIN users u ON u.id=m.sender LEFT JOIN files f ON f.id=m.file_id WHERE m.room_id=?'+condition+' ORDER BY m.rowid DESC LIMIT ?',params).fetchall()
        return [dict(x) for x in reversed(rows)]

@app.post('/api/rooms/{r}/messages')
async def post_message(req:Request,r:str,p:Message):
    u=user(req); rate(('message',u['id']),90,60); body=p.body.strip()
    if not body: raise HTTPException(400,'Empty message')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); require_member(c,r,u['id'])
        existing=c.execute('SELECT id,room_id FROM messages WHERE sender=? AND client_id=?',(u['id'],p.client_id)).fetchone()
        if existing and existing['room_id']!=r: raise HTTPException(409,'Message identifier conflict')
        m=existing['id'] if existing else uid()
        if not existing: c.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?,?)',(m,r,u['id'],'text',body,None,p.client_id,now()))
        data=message_row(c,m)
    if not existing: await notify(member_ids(r),{'type':'message','room_id':r,'message':data})
    return data

@app.post('/api/rooms/{r}/files')
async def upload(req:Request,r:str,file:UploadFile=File(...)):
    u=user(req); rate(('upload',u['id']),30,60)
    with db() as c: require_member(c,r,u['id'])
    name=Path((file.filename or 'file').replace('\\','/')).name[:180] or 'file'
    fid=uid(); path=BLOBS/fid; digest=hashlib.sha256(); size=0
    try:
        with path.open('xb') as dst:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>MAX_FILE: raise HTTPException(413,'File exceeds configured limit')
                digest.update(chunk); dst.write(chunk)
        mid=uid()
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); require_member(c,r,u['id'])
            c.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?)',(fid,r,u['id'],name,size,digest.hexdigest(),now()))
            c.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?,?)',(mid,r,u['id'],'file',name,fid,uid(),now()))
            data=message_row(c,mid)
    except BaseException:
        path.unlink(missing_ok=True); raise
    finally: await file.close()
    await notify(member_ids(r),{'type':'message','room_id':r,'message':data}); return data

@app.get('/api/files/{fid}')
def download(req:Request,fid:str):
    u=user(req)
    with db() as c:
        f=c.execute('SELECT * FROM files WHERE id=?',(fid,)).fetchone()
        if not f: raise HTTPException(404,'File not found')
        require_member(c,f['room_id'],u['id'])
    return FileResponse(BLOBS/fid,filename=f['name'],media_type='application/octet-stream',headers={'X-Content-SHA256':f['sha256'],'Cache-Control':'no-store'})

@app.get('/api/rooms/{r}/game')
def get_game(req:Request,r:str):
    u=user(req)
    with db() as c: require_member(c,r,u['id']); return asdict(c.execute('SELECT * FROM games WHERE room_id=?',(r,)).fetchone())

@app.post('/api/rooms/{r}/game')
async def start_game(req:Request,r:str):
    u=user(req)
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); require_member(c,r,u['id']); other=c.execute('SELECT user_id FROM members WHERE room_id=? AND user_id<>? ORDER BY joined,user_id LIMIT 1',(r,u['id'])).fetchone()
        if not other: raise HTTPException(409,'Connect another participant first')
        prev=c.execute('SELECT * FROM games WHERE room_id=?',(r,)).fetchone()
        if prev and not prev['winner']: raise HTTPException(409,'Game already in progress')
        c.execute('INSERT OR REPLACE INTO games VALUES(?,?,?,?,?,?,?)',(r,u['id'],other[0],'.........','X','',now()))
        data=asdict(c.execute('SELECT * FROM games WHERE room_id=?',(r,)).fetchone())
    await notify(member_ids(r),{'type':'game','room_id':r,'game':data}); return data

@app.post('/api/rooms/{r}/game/move')
async def move(req:Request,r:str,p:GameMove):
    u=user(req)
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); require_member(c,r,u['id']); g=c.execute('SELECT * FROM games WHERE room_id=?',(r,)).fetchone()
        if not g or g['winner']: raise HTTPException(409,'No active game')
        if g[g['turn'].lower()]!=u['id']: raise HTTPException(403,'Wait for your turn')
        board=list(g['board'])
        if board[p.cell]!='.': raise HTTPException(409,'Cell already occupied')
        turn=g['turn']; board[p.cell]=turn; winner=''
        if any(board[a]==board[b]==board[d]==turn for a,b,d in [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]): winner=turn
        elif '.' not in board: winner='draw'
        c.execute('UPDATE games SET board=?,turn=?,winner=?,updated=? WHERE room_id=?',(''.join(board),'O' if turn=='X' else 'X',winner,now(),r)); data=asdict(c.execute('SELECT * FROM games WHERE room_id=?',(r,)).fetchone())
    await notify(member_ids(r),{'type':'game','room_id':r,'game':data}); return data

@app.get('/api/config')
def config(req:Request):
    user(req)
    # Operators may configure STUN. TURN credentials should be short-lived in a public release.
    stun=os.environ.get('LINKORA_STUN_URL','').strip()
    servers=[{'urls':stun}] if stun else []
    turn=os.environ.get('LINKORA_TURN_URL','').strip(); secret=os.environ.get('LINKORA_TURN_SECRET','')
    if turn and secret:
        # Coturn REST shared-secret authentication; never expose the shared secret.
        username=str(now()+3600)+':'+user(req)['id']
        credential=base64.b64encode(hmac.new(secret.encode(),username.encode(),hashlib.sha1).digest()).decode()
        servers.append({'urls':turn,'username':username,'credential':credential})
    return {'iceServers':servers,'maxFileMB':MAX_FILE//(1024*1024),'maxCallParticipants':MAX_CALL}

async def room_presence(r):
    await notify(member_ids(r),{'type':'call_presence','room_id':r,'participants':list(active.get(r,{}))})
async def stop_recording(r,reason):
    if recording[r] or consents[r]:
        recording[r].clear(); consents[r].clear()
        await notify(member_ids(r),{'type':'recording_stop','room_id':r,'reason':reason})
async def leave_call(r,u,ws):
    if active[r].get(u) is ws:
        del active[r][u]; await stop_recording(r,'Participant left'); await room_presence(r)

@app.websocket('/ws')
async def websocket(ws:WebSocket):
    raw=ws.cookies.get('linkora_session'); u=auth_token(raw)
    if not u or not same_origin(ws): await ws.close(code=1008); return
    await ws.accept(); ident=u['id']; sockets[ident].add(ws)
    await send_one(ws,{'type':'ready','user_id':ident})
    try:
        while True:
            # Periodically revalidate session even when an idle socket receives no events.
            try: msg=await asyncio.wait_for(ws.receive_text(),timeout=45)
            except asyncio.TimeoutError:
                if not auth_token(raw): await ws.close(code=1008); break
                await send_one(ws,{'type':'ping'}); continue
            if not auth_token(raw): await ws.close(code=1008); break
            if len(msg)>131072: await ws.close(code=1009); break
            try: data=json.loads(msg)
            except ValueError: continue
            if not isinstance(data,dict): continue
            typ=data.get('type'); r=data.get('room_id')
            if typ=='ping': await send_one(ws,{'type':'pong'}); continue
            if not isinstance(r,str) or len(r)!=32: continue
            with db() as c:
                try: require_member(c,r,ident)
                except HTTPException: await send_one(ws,{'type':'error','message':'Room access denied'}); continue
            if typ=='call_status': await send_one(ws,{'type':'call_presence','room_id':r,'participants':list(active.get(r,{}))})
            elif typ=='call_join':
                if active[r].get(ident) not in (None,ws): await send_one(ws,{'type':'error','message':'Another device is already in this call'}); continue
                if ident not in active[r] and len(active[r])>=MAX_CALL: await send_one(ws,{'type':'error','message':'Call participant limit reached'}); continue
                if ident not in active[r]: await stop_recording(r,'Participant joined')
                active[r][ident]=ws; await room_presence(r)
                if data.get('ring') is True:
                    try: rate(('call-invite',ident),6,60)
                    except HTTPException: await send_one(ws,{'type':'error','message':'Too many call invitations'}); continue
                    waiting=[member for member in member_ids(r) if member!=ident and member not in active[r]]
                    await notify(waiting,{'type':'call_invite','room_id':r,'from':ident,
                        'display':u['display'],'video':data.get('video') is True})
            elif typ=='call_leave': await leave_call(r,ident,ws)
            elif typ=='call_decline':
                target=data.get('to')
                if isinstance(target,str) and target in active[r] and target!=ident:
                    await send_one(active[r][target],{'type':'call_declined','room_id':r,'from':ident})
            elif typ=='signal':
                target=data.get('to'); signal=data.get('signal')
                if active[r].get(ident) is not ws or not isinstance(target,str) or target==ident or target not in active[r] or not isinstance(signal,dict): continue
                await send_one(active[r][target],{'type':'signal','room_id':r,'from':ident,'signal':signal})
            elif typ=='reaction':
                if data.get('emoji') not in ['\u2764\ufe0f','\U0001f44d','\U0001f602','\U0001f389','\U0001f44f','\U0001f525']: continue
                try: rate(('reaction',ident),30,10)
                except HTTPException: continue
                await notify(member_ids(r),{'type':'reaction','room_id':r,'from':ident,'display':u['display'],'emoji':data['emoji']})
            elif typ=='recording_request' and active[r].get(ident) is ws:
                if recording[r] or consents[r]: continue
                consents[r]={ident:{ident}}; await notify(list(active[r]),{'type':'recording_request','room_id':r,'from':ident,'display':u['display']})
                if len(active[r])==1:
                    recording[r].add(ident); consents[r].clear(); await notify(list(active[r]),{'type':'recording_allowed','room_id':r,'from':ident})
            elif typ=='recording_decision' and active[r].get(ident) is ws:
                target=data.get('to')
                if not isinstance(target,str) or target not in consents[r]: continue
                if data.get('accept') is not True: await stop_recording(r,'Recording consent declined'); continue
                consents[r][target].add(ident)
                if consents[r][target]==set(active[r]):
                    recording[r].add(target); consents[r].clear(); await notify(list(active[r]),{'type':'recording_allowed','room_id':r,'from':target})
            elif typ=='recording_stop' and active[r].get(ident) is ws: await stop_recording(r,'Recording stopped or consent withdrawn')
    except (WebSocketDisconnect,RuntimeError): pass
    finally:
        sockets[ident].discard(ws)
        for r in list(active): await leave_call(r,ident,ws)

@app.get('/')
def index(): return FileResponse(ROOT/'static'/'index.html')
@app.get('/sw.js')
def sw(): return FileResponse(ROOT/'static'/'sw.js',media_type='application/javascript',headers={'Service-Worker-Allowed':'/','Cache-Control':'no-cache'})
import advanced, extras, services, music, video, device_tools, local_ai, casting
advanced.install(sys.modules[__name__])
extras.install(sys.modules[__name__])
services.install(sys.modules[__name__])
music.install(sys.modules[__name__])
video.install(sys.modules[__name__])
device_tools.install(sys.modules[__name__])
local_ai.install(sys.modules[__name__])
auth2fa.install(sys.modules[__name__])
casting.install(sys.modules[__name__])
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
