"""Optional RFC 6238 authenticator codes, with transactional replay protection.
Seed encryption key is local server state, not a substitute for host security.
"""
import asyncio, base64, hashlib, hmac, os, secrets, struct, time
from urllib.parse import quote, urlencode
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

class Proof(BaseModel):
    password: str = Field(min_length=1,max_length=128)
    otp: str | None = Field(default=None,pattern=r'^\d{6}$')

def counter_now(): return int(time.time())//30

def totp(seed, counter):
    digest=hmac.new(seed,struct.pack('>Q',counter),hashlib.sha1).digest()
    offset=digest[-1]&15
    return f'{(int.from_bytes(digest[offset:offset+4],"big")&0x7fffffff)%1000000:06d}'

def cipher(s):
    path=s.DATA/'totp-fernet.key'
    # Only generate when absent; never replace a missing key if any seeds exist.
    if not path.exists():
        with s.db() as c:
            if c.execute('SELECT 1 FROM totp_factors LIMIT 1').fetchone() or c.execute('SELECT 1 FROM totp_pending LIMIT 1').fetchone():
                raise HTTPException(503,'Authenticator service key unavailable; contact the server operator')
        try:
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,'wb') as f: f.write(Fernet.generate_key())
        except FileExistsError: pass
    try:return Fernet(path.read_bytes())
    except (OSError,ValueError):raise HTTPException(503,'Authenticator service key unavailable')

def decrypt(s,value):
    try:return cipher(s).decrypt(value)
    except InvalidToken:raise HTTPException(503,'Authenticator service unavailable')

def matched(seed, code, last):
    if not code or len(code)!=6 or not code.isascii() or not code.isdigit():return None
    now=counter_now()
    # Prefer newest counter; accepted counters cannot be reused.
    for t in (now+1,now,now-1):
        if t>=0 and t>last and hmac.compare_digest(totp(seed,t),code):return t
    return None

def require_code(s,c,u,code):
    row=c.execute('SELECT seed,last_counter FROM totp_factors WHERE user_id=?',(u,)).fetchone()
    if not row:return
    if not code:raise HTTPException(401,'Authenticator code required')
    t=matched(decrypt(s,row['seed']),code,row['last_counter'])
    if t is None:raise HTTPException(401,'Invalid or already used authenticator code')
    c.execute('UPDATE totp_factors SET last_counter=? WHERE user_id=?',(t,u))

async def password(s,req,p,action):
    u=s.user(req);s.rate(('totp-'+action,u['id']),6,300)
    with s.db() as c: row=c.execute('SELECT password FROM users WHERE id=?',(u['id'],)).fetchone()
    if not row or not await asyncio.to_thread(s.check_password,p.password,row[0]):raise HTTPException(403,'Incorrect password')
    return u,row[0],s.token_hash(req.cookies['linkora_session'])

def check_session(s,c,u,pw,token):
    if not c.execute('SELECT 1 FROM users u JOIN sessions se ON se.user_id=u.id WHERE u.id=? AND u.password=? AND se.token=? AND se.expires>? AND NOT EXISTS(SELECT 1 FROM account_flags WHERE user_id=u.id AND suspended=1)',(u,pw,token,s.now())).fetchone():raise HTTPException(401,'Session changed')

def revoke_others(c,u,token):
    c.execute('DELETE FROM sessions WHERE user_id=? AND token<>?',(u,token))

async def disconnect_others(s,u,token):
    for ws in list(s.sockets.get(u,())):
        raw=ws.cookies.get('linkora_session')
        if raw and s.token_hash(raw)!=token:await s.disconnect_session(raw)

def install(s):
    app=s.app
    with s.db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS totp_factors(user_id TEXT PRIMARY KEY REFERENCES users(id),seed BLOB NOT NULL,last_counter INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS totp_pending(user_id TEXT PRIMARY KEY REFERENCES users(id),seed BLOB NOT NULL,session TEXT NOT NULL,expires INTEGER NOT NULL);''')
    @app.get('/api/security/totp')
    def status(req:Request):
        u=s.user(req)['id']
        with s.db() as c:return {'enabled':bool(c.execute('SELECT 1 FROM totp_factors WHERE user_id=?',(u,)).fetchone())}
    @app.post('/api/security/totp/begin')
    async def begin(req:Request,p:Proof):
        u,pw,token=await password(s,req,p,'begin');ident=u['id'];seed=secrets.token_bytes(20);encrypted=cipher(s).encrypt(seed)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');check_session(s,c,ident,pw,token)
            if c.execute('SELECT 1 FROM totp_factors WHERE user_id=?',(ident,)).fetchone():raise HTTPException(409,'Authenticator already enabled')
            c.execute('DELETE FROM totp_pending WHERE expires<=?',(s.now(),))
            c.execute('INSERT INTO totp_pending VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET seed=excluded.seed,session=excluded.session,expires=excluded.expires',(ident,encrypted,token,s.now()+600))
        secret=base64.b32encode(seed).decode().rstrip('=')
        return {'secret':secret,'uri':'otpauth://totp/'+quote('Linkora:'+u['username'],safe='')+'?'+urlencode({'secret':secret,'issuer':'Linkora','algorithm':'SHA1','digits':6,'period':30}),'expires_in':600}
    @app.post('/api/security/totp/confirm')
    async def confirm(req:Request,p:Proof):
        u,pw,token=await password(s,req,p,'confirm');ident=u['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');check_session(s,c,ident,pw,token)
            if c.execute('SELECT 1 FROM totp_factors WHERE user_id=?',(ident,)).fetchone():raise HTTPException(409,'Authenticator already enabled')
            row=c.execute('SELECT seed FROM totp_pending WHERE user_id=? AND session=? AND expires>?',(ident,token,s.now())).fetchone()
            if not row:raise HTTPException(409,'Setup expired or started on another device')
            counter=matched(decrypt(s,row['seed']),p.otp,-1)
            if counter is None:raise HTTPException(401,'Invalid authenticator code')
            c.execute('INSERT INTO totp_factors VALUES(?,?,?)',(ident,row['seed'],counter));c.execute('DELETE FROM totp_pending WHERE user_id=?',(ident,));c.execute('DELETE FROM recovery_codes WHERE user_id=?',(ident,))
            # Generate a high-entropy one-time recovery code, invalidating any old one.
            recovery=secrets.token_urlsafe(32);c.execute('INSERT INTO recovery_codes VALUES(?,?)',(ident,s.token_hash(recovery)));revoke_others(c,ident,token)
        await disconnect_others(s,ident,token);return {'enabled':True,'recovery_code':recovery}
    @app.post('/api/security/totp/disable')
    async def disable(req:Request,p:Proof):
        u,pw,token=await password(s,req,p,'disable');ident=u['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');check_session(s,c,ident,pw,token)
            if not c.execute('SELECT 1 FROM totp_factors WHERE user_id=?',(ident,)).fetchone():raise HTTPException(409,'Authenticator is not enabled')
            require_code(s,c,ident,p.otp);c.execute('DELETE FROM totp_factors WHERE user_id=?',(ident,));c.execute('DELETE FROM totp_pending WHERE user_id=?',(ident,));c.execute('DELETE FROM recovery_codes WHERE user_id=?',(ident,));revoke_others(c,ident,token)
        await disconnect_others(s,ident,token);return {'enabled':False}
