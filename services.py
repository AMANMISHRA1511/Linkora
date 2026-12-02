"""Durable notification, scheduling, safety, account recovery and operations services.
No private conversation content is exposed to the operations dashboard.
"""
import asyncio, hashlib, logging, os, secrets, time, sqlite3
from collections import Counter
from contextlib import suppress
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

log = logging.getLogger('linkora.services')

class Scheduled(BaseModel):
    body: str = Field(min_length=1, max_length=8000)
    at: int
class Reminder(BaseModel):
    title: str = Field(min_length=1,max_length=120)
    at: int
class PasswordProof(BaseModel):
    password: str = Field(min_length=1,max_length=128)
    otp: str | None = Field(default=None,pattern=r"^\d{6}$")
class Recovery(BaseModel):
    username: str = Field(min_length=3,max_length=32)
    code: str = Field(min_length=20,max_length=128)
    password: str = Field(min_length=10,max_length=128)
class Contact(BaseModel):
    user_id: str = Field(pattern=r'^[a-f0-9]{32}$')
class Safety(BaseModel):
    kind: str = Field(pattern=r'^(checkin|sos)$')
    note: str = Field(max_length=500,default='')
class Report(BaseModel):
    category: str = Field(pattern=r'^(support|abuse|security)$')
    detail: str = Field(min_length=3,max_length=2000)
class Resolve(BaseModel):
    status: str = Field(pattern=r'^(open|resolved)$')
class Suspension(BaseModel):
    suspended: bool
class Preferences(BaseModel):
    muted: bool

SCHEMA='''
CREATE TABLE IF NOT EXISTS account_flags(user_id TEXT PRIMARY KEY REFERENCES users(id), suspended INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS administrators(user_id TEXT PRIMARY KEY REFERENCES users(id));
CREATE TABLE IF NOT EXISTS notifications(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), kind TEXT NOT NULL, title TEXT NOT NULL, room TEXT, created INTEGER NOT NULL, seen INTEGER, event_key TEXT NOT NULL, UNIQUE(user_id,event_key));
CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id,created DESC);
CREATE TABLE IF NOT EXISTS notification_preferences(user_id TEXT PRIMARY KEY REFERENCES users(id),muted INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS scheduled_messages(id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), room TEXT NOT NULL REFERENCES rooms(id), body TEXT NOT NULL, at INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending', message TEXT REFERENCES messages(id));
CREATE INDEX IF NOT EXISTS scheduled_due ON scheduled_messages(state,at);
CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), title TEXT NOT NULL, at INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending');
CREATE INDEX IF NOT EXISTS reminders_due ON reminders(state,at);
CREATE TABLE IF NOT EXISTS recovery_codes(user_id TEXT PRIMARY KEY REFERENCES users(id),digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trusted_contacts(owner TEXT NOT NULL REFERENCES users(id),contact TEXT NOT NULL REFERENCES users(id),PRIMARY KEY(owner,contact));
CREATE TABLE IF NOT EXISTS safety_events(id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id),kind TEXT NOT NULL,note TEXT NOT NULL,created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS safety_recipients(event TEXT NOT NULL REFERENCES safety_events(id),recipient TEXT NOT NULL REFERENCES users(id),ack INTEGER,PRIMARY KEY(event,recipient));
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),category TEXT NOT NULL,detail TEXT NOT NULL,created INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'open');
CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,actor TEXT NOT NULL,action TEXT NOT NULL,target TEXT NOT NULL,created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS bookmarks(user_id TEXT NOT NULL REFERENCES users(id),message TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,PRIMARY KEY(user_id,message));
'''

def install(s):
    app, db, now, uid = s.app,s.db,s.now,s.uid
    with db() as c:c.executescript(SCHEMA)
    start=time.monotonic();cpu_start=time.process_time();stats=Counter();total_latency=0.;max_latency=0.;last_job=None;workers={}
    def who(req):return s.user(req)['id']
    def administrator(req):
        u=who(req)
        with db() as c:
            if not c.execute('SELECT 1 FROM administrators WHERE user_id=?',(u,)).fetchone():raise HTTPException(403,'Administrator access required')
        return u
    def notification(c,u,kind,title,key,room=None):
        n=uid();cur=c.execute('INSERT OR IGNORE INTO notifications VALUES(?,?,?,?,?,?,NULL,?)',(n,u,kind,title,room,now(),key))
        return n if cur.rowcount else None
    def persist_event(ids,payload):
        # Fixed metadata only, never bodies, filenames, SDP or access codes.
        typ=payload.get('type');room=payload.get('room_id');key=uid();title=None
        if typ=='message':
            m=payload['message'];key='message:'+m['id'];title='New shared file' if m['kind']=='file' else 'New message';ids=set(ids)-{m['sender']}
        elif typ=='request':title='New connection or meeting request'
        elif typ=='request_decision':title='Connection approved' if payload.get('accepted') else 'Connection declined'
        elif typ=='recording_request':title='Recording permission requested';ids=set(ids)-{payload.get('from')}
        elif typ=='recording_stop':title='Recording stopped'
        if title:
            with db() as c:
                for u in set(ids):notification(c,u,typ,title,key,room)
    s.persist_event=persist_event

    @app.middleware('http')
    async def meter(req,call_next):
        nonlocal total_latency,max_latency
        t=time.perf_counter();status=500
        try:
            response=await call_next(req);status=response.status_code;return response
        finally:
            elapsed=(time.perf_counter()-t)*1000
            stats['requests']+=1;stats[f'{status//100}xx']+=1;total_latency+=elapsed;max_latency=max(max_latency,elapsed)
    @app.get('/api/notifications')
    def get_notifications(req:Request):
        u=who(req)
        with db() as c:
            return {'items':[dict(x) for x in c.execute('SELECT id,kind,title,room,created,seen FROM notifications WHERE user_id=? ORDER BY created DESC,rowid DESC LIMIT 200',(u,))], 'unread':c.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND seen IS NULL',(u,)).fetchone()[0]}
    @app.post('/api/notifications/read')
    def read_all(req:Request):
        with db() as c:c.execute('UPDATE notifications SET seen=? WHERE user_id=? AND seen IS NULL',(now(),who(req)))
        return {'ok':True}
    @app.post('/api/notifications/{n}/read')
    def read_one(req:Request,n:str):
        with db() as c:
            if not c.execute('UPDATE notifications SET seen=COALESCE(seen,?) WHERE user_id=? AND id=?',(now(),who(req),n)).rowcount:raise HTTPException(404,'Notification not found')
        return {'ok':True}
    @app.get('/api/notification-preferences')
    def prefs(req:Request):
        with db() as c:r=c.execute('SELECT muted FROM notification_preferences WHERE user_id=?',(who(req),)).fetchone()
        return {'muted':bool(r and r[0])}
    @app.put('/api/notification-preferences')
    def set_prefs(req:Request,p:Preferences):
        with db() as c:c.execute('INSERT INTO notification_preferences VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET muted=excluded.muted',(who(req),p.muted))
        return {'muted':p.muted}
    def validate_time(at):
        if not now()<at<=now()+366*86400:raise HTTPException(400,'Choose a future time within one year')
    @app.post('/api/rooms/{r}/scheduled-messages')
    def schedule_message(req:Request,r:str,p:Scheduled):
        u=who(req);validate_time(p.at);s.rate(('schedule-message',u),20,60)
        body=p.body.strip()
        if not body:raise HTTPException(400,'Empty message')
        with db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u)
            if c.execute("SELECT COUNT(*) FROM scheduled_messages WHERE owner=? AND state='pending'",(u,)).fetchone()[0]>=100:raise HTTPException(429,'Pending message limit reached')
            ident=uid();c.execute('INSERT INTO scheduled_messages(id,owner,room,body,at) VALUES(?,?,?,?,?)',(ident,u,r,body,p.at))
        return {'id':ident,'state':'pending','at':p.at}
    @app.get('/api/scheduled-messages')
    def scheduled(req:Request):
        with db() as c:return [dict(x) for x in c.execute('SELECT id,room,body,at,state,message FROM scheduled_messages WHERE owner=? ORDER BY at DESC LIMIT 200',(who(req),))]
    @app.delete('/api/scheduled-messages/{ident}')
    def cancel_scheduled(req:Request,ident:str):
        with db() as c:
            if not c.execute("UPDATE scheduled_messages SET state='cancelled',body='' WHERE id=? AND owner=? AND state='pending'",(ident,who(req))).rowcount:raise HTTPException(404,'Pending message not found')
        return {'ok':True}
    @app.post('/api/reminders')
    def reminder(req:Request,p:Reminder):
        u=who(req);validate_time(p.at);s.rate(('reminder',u),20,60)
        if not p.title.strip():raise HTTPException(400,'Enter a reminder')
        ident=uid()
        with db() as c:c.execute('INSERT INTO reminders(id,owner,title,at) VALUES(?,?,?,?)',(ident,u,p.title.strip(),p.at))
        return {'id':ident,'state':'pending'}
    @app.get('/api/reminders')
    def reminders(req:Request):
        with db() as c:return [dict(x) for x in c.execute('SELECT id,title,at,state FROM reminders WHERE owner=? ORDER BY at DESC LIMIT 200',(who(req),))]
    @app.delete('/api/reminders/{ident}')
    def cancel_reminder(req:Request,ident:str):
        with db() as c:
            if not c.execute("UPDATE reminders SET state='cancelled' WHERE id=? AND owner=? AND state='pending'",(ident,who(req))).rowcount:raise HTTPException(404,'Pending reminder not found')
        return {'ok':True}

    async def run_due():
        nonlocal last_job
        t=now();events=[];delivered=[]
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('DELETE FROM codes WHERE expires<=?',(t,));c.execute('DELETE FROM sessions WHERE expires<=?',(t,))
            c.execute('DELETE FROM presentations WHERE expires<=? OR NOT EXISTS(SELECT 1 FROM sessions WHERE sessions.token=presentations.host_token) OR (helper_token IS NOT NULL AND NOT EXISTS(SELECT 1 FROM sessions WHERE sessions.token=presentations.helper_token))',(t,))
            c.execute('UPDATE rooms SET code=NULL,code_expires=NULL WHERE code_expires<=?',(t,))
            c.execute("UPDATE requests SET state='expired' WHERE state='pending' AND created<=?",(t-600,))
            for item in c.execute("SELECT * FROM scheduled_messages WHERE state='pending' AND at<=? ORDER BY at LIMIT 100",(t,)).fetchall():
                u,r,ident=item['owner'],item['room'],item['id']
                allowed=c.execute('SELECT 1 FROM members WHERE room_id=? AND user_id=? AND NOT EXISTS(SELECT 1 FROM account_flags WHERE user_id=? AND suspended=1)',(r,u,u)).fetchone()
                if not allowed:
                    c.execute("UPDATE scheduled_messages SET state='failed' WHERE id=?",(ident,));notification(c,u,'schedule_failed','Scheduled message could not be sent','schedule:'+ident,r);continue
                m=uid();c.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?,?)',(m,r,u,'text',item['body'],None,'scheduled:'+uid(),t));c.execute("UPDATE scheduled_messages SET state='sent',message=?,body='' WHERE id=?",(m,ident))
                recipients=[x[0] for x in c.execute('SELECT user_id FROM members WHERE room_id=?',(r,))]
                for recipient in recipients:
                    if recipient!=u:notification(c,recipient,'message','New message','message:'+m,r)
                notification(c,u,'schedule_sent','Scheduled message sent','schedule:'+ident,r)
                delivered.append((recipients,{'type':'message','room_id':r,'message':s.message_row(c,m)}))
            for item in c.execute("SELECT * FROM reminders WHERE state='pending' AND at<=? ORDER BY at LIMIT 100",(t,)).fetchall():
                notification(c,item['owner'],'reminder','Personal reminder: '+item['title'],'reminder:'+item['id']);c.execute("UPDATE reminders SET state='sent' WHERE id=?",(item['id'],));events.append(item['owner'])
            # Notify each current participant once per meeting start; allow catch-up after downtime.
            for room,starts,u in c.execute('SELECT sc.room,sc.starts,m.user_id FROM schedules sc JOIN members m ON m.room_id=sc.room WHERE sc.starts BETWEEN ? AND ?',(t-86400,t+300)):
                if notification(c,u,'meeting_reminder','Meeting reminder','meeting:'+room+':'+str(starts),room):events.append(u)
        for ids,event in delivered:await s.notify(ids,event)
        for u in set(events):await s.notify([u],{'type':'notification_changed'})
        last_job=t
    s.run_due=run_due
    async def work():
        while True:
            try:await run_due()
            except Exception:log.exception('Background job failed; will retry')
            await asyncio.sleep(2)
    async def startup():
        # A lifespan owns its task on its own event loop. In production use one
        # process; concurrent in-process test lifespans must not cancel each other.
        loop=asyncio.get_running_loop()
        if loop not in workers:workers[loop]=loop.create_task(work())
    async def shutdown():
        worker=workers.pop(asyncio.get_running_loop(),None)
        if worker:
            worker.cancel()
            with suppress(asyncio.CancelledError):await worker
    app.router.add_event_handler('startup',startup);app.router.add_event_handler('shutdown',shutdown)

    @app.post('/api/security/recovery-code')
    async def recovery_code(req:Request,p:PasswordProof):
        u=who(req);s.rate(('recovery-generate',u),5,300)
        with db() as c:old=c.execute('SELECT password FROM users WHERE id=?',(u,)).fetchone()[0]
        if not await asyncio.to_thread(s.check_password,p.password,old):raise HTTPException(403,'Incorrect password')
        code=secrets.token_urlsafe(32)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM users u JOIN sessions se ON se.user_id=u.id WHERE u.id=? AND u.password=? AND se.token=? AND se.expires>?',(u,old,s.token_hash(req.cookies['linkora_session']),now())).fetchone():raise HTTPException(401,'Session changed')
            s.auth2fa.require_code(s,c,u,p.otp)
            c.execute('INSERT INTO recovery_codes VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET digest=excluded.digest',(u,s.token_hash(code)))
        return {'code':code,'warning':'Save offline. This single-use recovery code replaces any previous code.'}
    @app.post('/api/recover')
    async def recover(req:Request,p:Recovery):
        s.rate(('recover-ip',req.client.host),10,300)
        name=p.username.strip().lower();digest=s.token_hash(p.code.strip());s.rate(('recover-user',name),5,300)
        with db() as c:row=c.execute('SELECT u.id FROM users u JOIN recovery_codes r ON r.user_id=u.id WHERE u.username=? AND r.digest=? AND NOT EXISTS(SELECT 1 FROM account_flags WHERE user_id=u.id AND suspended=1)',(name,digest)).fetchone()
        if not row:raise HTTPException(403,'Invalid recovery credentials')
        u=row[0];new=await asyncio.to_thread(s.password_hash,p.password)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM account_flags WHERE user_id=? AND suspended=1',(u,)).fetchone() or not c.execute('DELETE FROM recovery_codes WHERE user_id=? AND digest=?',(u,digest)).rowcount:raise HTTPException(403,'Invalid recovery credentials')
            c.execute('UPDATE users SET password=? WHERE id=?',(new,u));c.execute('DELETE FROM sessions WHERE user_id=?',(u,));c.execute('DELETE FROM totp_factors WHERE user_id=?',(u,));c.execute('DELETE FROM totp_pending WHERE user_id=?',(u,));notification(c,u,'security','Password recovered; all sessions revoked; authenticator reset','recovery:'+uid())
        await revoke_user(u);return {'ok':True}
    async def revoke_user(u):
        for ws in list(s.sockets.get(u,())):
            await s.disconnect_session(ws.cookies.get('linkora_session'))

    @app.get('/api/trusted-contacts')
    def contacts(req:Request):
        with db() as c:return [dict(x) for x in c.execute('SELECT u.id,u.display,u.username FROM trusted_contacts t JOIN users u ON u.id=t.contact WHERE t.owner=? ORDER BY u.display',(who(req),))]
    @app.post('/api/trusted-contacts')
    def trust(req:Request,p:Contact):
        u=who(req)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if u==p.user_id or not c.execute("SELECT 1 FROM rooms r JOIN members a ON a.room_id=r.id JOIN members b ON b.room_id=r.id WHERE r.kind='chat' AND a.user_id=? AND b.user_id=?",(u,p.user_id)).fetchone():raise HTTPException(403,'Choose an approved direct contact')
            c.execute('INSERT OR IGNORE INTO trusted_contacts VALUES(?,?)',(u,p.user_id))
        return {'ok':True}
    @app.delete('/api/trusted-contacts/{contact}')
    def untrust(req:Request,contact:str):
        with db() as c:c.execute('DELETE FROM trusted_contacts WHERE owner=? AND contact=?',(who(req),contact))
        return {'ok':True}
    @app.post('/api/safety/events')
    async def safety(req:Request,p:Safety):
        u=who(req);s.rate(('safety',u),10,60);ident=uid()
        with db() as c:
            c.execute('BEGIN IMMEDIATE');targets=[x[0] for x in c.execute('SELECT contact FROM trusted_contacts WHERE owner=? AND NOT EXISTS(SELECT 1 FROM account_flags WHERE user_id=contact AND suspended=1)',(u,))]
            if not targets:raise HTTPException(409,'Add an available trusted contact first')
            c.execute('INSERT INTO safety_events VALUES(?,?,?,?,?)',(ident,u,p.kind,p.note,now()))
            for target in targets:
                c.execute('INSERT INTO safety_recipients VALUES(?,?,NULL)',(ident,target));notification(c,target,'safety','Trusted contact sent '+('an SOS' if p.kind=='sos' else 'a check-in'),'safety:'+ident)
        await s.notify(targets,{'type':'notification_changed'});return {'id':ident,'status':'stored_on_server','recipients':len(targets),'acknowledged':0}
    @app.get('/api/safety/events')
    def safety_events(req:Request):
        u=who(req)
        with db() as c:
            outgoing=[{**dict(e),'recipients':[dict(x) for x in c.execute('SELECT r.recipient,u.display,r.ack FROM safety_recipients r JOIN users u ON u.id=r.recipient WHERE r.event=?',(e['id'],))]} for e in c.execute('SELECT * FROM safety_events WHERE owner=? ORDER BY created DESC LIMIT 100',(u,))]
            incoming=[dict(x) for x in c.execute('SELECT e.id,e.kind,e.note,e.created,u.display,r.ack FROM safety_events e JOIN safety_recipients r ON r.event=e.id JOIN users u ON u.id=e.owner WHERE r.recipient=? ORDER BY e.created DESC LIMIT 100',(u,))]
        return {'outgoing':outgoing,'incoming':incoming}
    @app.post('/api/safety/events/{ident}/ack')
    def acknowledge(req:Request,ident:str):
        with db() as c:
            if not c.execute('UPDATE safety_recipients SET ack=COALESCE(ack,?) WHERE event=? AND recipient=?',(now(),ident,who(req))).rowcount:raise HTTPException(404,'Safety event not found')
        return {'ok':True}

    @app.get('/api/rooms/{r}/search')
    def search(req:Request,r:str,q:str):
        u=who(req);q=q.strip()
        if not 1<=len(q)<=120:raise HTTPException(400,'Enter 1–120 search characters')
        with db() as c:
            s.require_member(c,r,u);return [s.message_row(c,x[0]) for x in c.execute("SELECT id FROM messages WHERE room_id=? AND instr(lower(body),lower(?))>0 ORDER BY rowid DESC LIMIT 100",(r,q))]
    @app.put('/api/bookmarks/{m}')
    def bookmark(req:Request,m:str):
        u=who(req)
        with db() as c:
            row=c.execute('SELECT room_id FROM messages WHERE id=?',(m,)).fetchone()
            if not row:raise HTTPException(404,'Message not found')
            s.require_member(c,row[0],u);c.execute('INSERT OR IGNORE INTO bookmarks VALUES(?,?)',(u,m))
        return {'ok':True}
    @app.delete('/api/bookmarks/{m}')
    def unbookmark(req:Request,m:str):
        with db() as c:c.execute('DELETE FROM bookmarks WHERE user_id=? AND message=?',(who(req),m))
        return {'ok':True}
    @app.get('/api/bookmarks')
    def bookmarks(req:Request):
        u=who(req)
        with db() as c:return [s.message_row(c,x[0]) for x in c.execute('SELECT b.message FROM bookmarks b JOIN messages m ON m.id=b.message JOIN members r ON r.room_id=m.room_id AND r.user_id=b.user_id WHERE b.user_id=? ORDER BY m.created DESC LIMIT 200',(u,))]

    @app.post('/api/reports')
    def report(req:Request,p:Report):
        u=who(req);s.rate(('support-report',u),5,3600)
        if len(p.detail.strip())<3:raise HTTPException(400,'Describe the issue')
        ident=uid()
        with db() as c:c.execute('INSERT INTO reports(id,owner,category,detail,created) VALUES(?,?,?,?,?)',(ident,u,p.category,p.detail.strip(),now()))
        return {'id':ident,'status':'open'}
    @app.get('/api/reports')
    def reports(req:Request):
        with db() as c:return [dict(x) for x in c.execute('SELECT id,category,detail,created,status FROM reports WHERE owner=? ORDER BY created DESC LIMIT 100',(who(req),))]
    @app.get('/api/admin/access')
    def access(req:Request):
        with db() as c:return {'admin':bool(c.execute('SELECT 1 FROM administrators WHERE user_id=?',(who(req),)).fetchone())}
    @app.get('/api/admin/metrics')
    def metrics(req:Request):
        administrator(req);t=time.perf_counter()
        with db() as c:
            counts={table:c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('users','rooms','messages','files','reports','notifications')};database_ms=(time.perf_counter()-t)*1000
            blob_bytes=c.execute('SELECT COALESCE(SUM(size),0) FROM files').fetchone()[0]
        return {'uptime_seconds':round(time.monotonic()-start,2),'process_cpu_seconds':round(time.process_time()-cpu_start,3),'request_counts':dict(stats),'mean_http_ms':round(total_latency/max(1,stats['requests']),3),'max_http_ms':round(max_latency,3),'active_websockets':sum(len(x) for x in s.sockets.values()),'active_calls':sum(bool(x) for x in s.active.values()),'active_call_participants':sum(len(x) for x in s.active.values()),'database_query_ms':round(database_ms,3),'database_rows':counts,'stored_file_bytes':blob_bytes,'background_job_last_success':last_job}
    @app.get('/api/admin/accounts')
    def accounts(req:Request,offset:int=0):
        administrator(req)
        with db() as c:return [dict(x) for x in c.execute('SELECT u.id,u.username,u.display,u.created,COALESCE(f.suspended,0) AS suspended,EXISTS(SELECT 1 FROM administrators a WHERE a.user_id=u.id) AS admin FROM users u LEFT JOIN account_flags f ON f.user_id=u.id ORDER BY u.created DESC,u.id LIMIT 100 OFFSET ?',(max(0,offset),))]
    @app.put('/api/admin/accounts/{target}/suspension')
    async def suspend(req:Request,target:str,p:Suspension):
        u=administrator(req)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM users WHERE id=?',(target,)).fetchone():raise HTTPException(404,'Account not found')
            if c.execute('SELECT 1 FROM administrators WHERE user_id=?',(target,)).fetchone():raise HTTPException(403,'Administrator accounts require operator management')
            c.execute('INSERT INTO account_flags VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET suspended=excluded.suspended',(target,p.suspended))
            if p.suspended:c.execute('DELETE FROM sessions WHERE user_id=?',(target,))
            c.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(uid(),u,'suspend' if p.suspended else 'unsuspend',target,now()))
        if p.suspended:await revoke_user(target)
        return {'ok':True}
    @app.get('/api/admin/reports')
    def admin_reports(req:Request):
        administrator(req)
        with db() as c:return [dict(x) for x in c.execute('SELECT * FROM reports ORDER BY created DESC LIMIT 100')]
    @app.put('/api/admin/reports/{ident}')
    def resolve(req:Request,ident:str,p:Resolve):
        u=administrator(req)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('UPDATE reports SET status=? WHERE id=?',(p.status,ident)).rowcount:raise HTTPException(404,'Report not found')
            c.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(uid(),u,'report_'+p.status,ident,now()))
        return {'ok':True}
    @app.get('/api/admin/audit')
    def audit(req:Request):
        administrator(req)
        with db() as c:return [dict(x) for x in c.execute('SELECT * FROM audit ORDER BY created DESC,rowid DESC LIMIT 100')]
