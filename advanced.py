"""Additional persistent, room-authorized development APIs."""
import hashlib, os, re, secrets, time
from pathlib import Path
from fastapi import HTTPException, Request, Body
from pydantic import BaseModel, Field


def install(s):
    app, db, now, uid, user = s.app, s.db, s.now, s.uid, s.user
    require, notify, members = s.require_member, s.notify, s.member_ids
    parts=s.DATA/'parts'; parts.mkdir(exist_ok=True)
    chunk_size=1024*1024
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS transfers(id TEXT PRIMARY KEY, room TEXT NOT NULL REFERENCES rooms(id), owner TEXT NOT NULL REFERENCES users(id), name TEXT NOT NULL, size INTEGER NOT NULL, digest TEXT NOT NULL, created INTEGER NOT NULL, message TEXT REFERENCES messages(id));
        CREATE TABLE IF NOT EXISTS chunks(transfer TEXT REFERENCES transfers(id) ON DELETE CASCADE, n INTEGER NOT NULL, digest TEXT NOT NULL, size INTEGER NOT NULL, PRIMARY KEY(transfer,n));
        CREATE TABLE IF NOT EXISTS schedules(room TEXT PRIMARY KEY REFERENCES rooms(id), starts INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS polls(id TEXT PRIMARY KEY, room TEXT REFERENCES rooms(id), owner TEXT REFERENCES users(id), question TEXT NOT NULL, choices TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS votes(poll TEXT REFERENCES polls(id) ON DELETE CASCADE, voter TEXT REFERENCES users(id), choice INTEGER NOT NULL, PRIMARY KEY(poll,voter));
        CREATE TABLE IF NOT EXISTS receipts(message TEXT REFERENCES messages(id) ON DELETE CASCADE, reader TEXT REFERENCES users(id), read_at INTEGER NOT NULL, PRIMARY KEY(message,reader));
        CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY, owner TEXT REFERENCES users(id), title TEXT NOT NULL, body TEXT NOT NULL, updated INTEGER NOT NULL);
        ''')
    import json
    class Transfer(BaseModel):
        name:str=Field(min_length=1,max_length=180)
        size:int=Field(ge=0,le=s.MAX_FILE)
        digest:str=Field(pattern=r'^[0-9a-f]{64}$')
    def transfer(c,t,u):
        row=c.execute('SELECT * FROM transfers WHERE id=? AND owner=?',(t,u)).fetchone()
        if not row: raise HTTPException(404,'Transfer not found')
        require(c,row['room'],u)
        return row
    def status(c,t):
        return {'id':t['id'],'chunkSize':chunk_size,'size':t['size'],'received':[x[0] for x in c.execute('SELECT n FROM chunks WHERE transfer=? ORDER BY n',(t['id'],))],'message':s.message_row(c,t['message']) if t['message'] else None}
    @app.post('/api/rooms/{r}/transfers')
    def create_transfer(req:Request,r:str,p:Transfer):
        u=user(req)['id']; s.rate(('new-transfer',u),30,60)
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); require(c,r,u)
            name=Path(p.name.replace('\\','/')).name or 'file'
            # Identical files resume the same active upload; completed uploads are idempotent.
            existing=c.execute('SELECT * FROM transfers WHERE room=? AND owner=? AND name=? AND size=? AND digest=? ORDER BY created DESC LIMIT 1',(r,u,name,p.size,p.digest)).fetchone()
            if existing:return status(c,existing)
            # Drop abandoned partial uploads after one day. Never delete completed files.
            stale=c.execute('SELECT id FROM transfers WHERE message IS NULL AND created<?',(now()-86400,)).fetchall()
            for row in stale:
                for f in parts.glob(row['id']+'-*'):f.unlink(missing_ok=True)
                c.execute('DELETE FROM transfers WHERE id=?',(row['id'],))
            if c.execute('SELECT COUNT(*) FROM transfers WHERE owner=? AND message IS NULL',(u,)).fetchone()[0]>=4:raise HTTPException(429,'Four unfinished transfers already exist; cancel one first')
            t=uid(); c.execute('INSERT INTO transfers VALUES(?,?,?,?,?,?,?,NULL)',(t,r,u,name,p.size,p.digest,now()))
            return status(c,transfer(c,t,u))
    @app.get('/api/transfers/{t}')
    def transfer_status(req:Request,t:str):
        u=user(req)['id']
        with db() as c:return status(c,transfer(c,t,u))
    @app.put('/api/transfers/{t}/chunks/{n}')
    async def put_chunk(req:Request,t:str,n:int):
        u=user(req)['id']; buf=bytearray()
        with db() as c:
            row=transfer(c,t,u); count=(row['size']+chunk_size-1)//chunk_size
            if row['message']:raise HTTPException(409,'Transfer complete')
            if n<0 or n>=count:raise HTTPException(400,'Invalid chunk index')
            expected=min(chunk_size,row['size']-n*chunk_size)
        async for block in req.stream():
            buf.extend(block)
            if len(buf)>expected:raise HTTPException(413,'Chunk too large')
        if len(buf)!=expected:raise HTTPException(400,'Incomplete chunk')
        digest=hashlib.sha256(buf).hexdigest(); path=parts/f'{t}-{n}'
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); row=transfer(c,t,u)
            if row['message']:raise HTTPException(409,'Transfer complete')
            old=c.execute('SELECT digest FROM chunks WHERE transfer=? AND n=?',(t,n)).fetchone()
            if old:
                if old[0]!=digest:raise HTTPException(409,'Chunk differs from original')
                if path.exists():return {'n':n,'sha256':digest}
            temp=parts/f'{t}-{n}-{uid()}.tmp'
            try:temp.write_bytes(buf); os.replace(temp,path)
            finally:temp.unlink(missing_ok=True)
            c.execute('INSERT OR IGNORE INTO chunks VALUES(?,?,?,?)',(t,n,digest,len(buf)))
            return {'n':n,'sha256':digest}
    @app.delete('/api/transfers/{t}')
    def cancel(req:Request,t:str):
        u=user(req)['id']
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); row=transfer(c,t,u)
            if row['message']:raise HTTPException(409,'Transfer complete')
            c.execute('DELETE FROM transfers WHERE id=?',(t,))
            for f in parts.glob(t+'-*'):f.unlink(missing_ok=True)
        return {'cancelled':True}
    @app.post('/api/transfers/{t}/complete')
    async def complete(req:Request,t:str):
        u=user(req)['id']; final=None
        try:
            with db() as c:
                c.execute('BEGIN IMMEDIATE'); row=transfer(c,t,u)
                if row['message']:return s.message_row(c,row['message'])
                count=(row['size']+chunk_size-1)//chunk_size
                chunks=c.execute('SELECT n FROM chunks WHERE transfer=? ORDER BY n',(t,)).fetchall()
                if [x[0] for x in chunks]!=list(range(count)):raise HTTPException(409,'Chunks are missing')
                fid=uid(); final=s.BLOBS/fid; digest=hashlib.sha256(); size=0
                with final.open('xb') as dst:
                    for i in range(count):
                        path=parts/f'{t}-{i}'
                        if not path.exists():raise HTTPException(409,'Chunk storage unavailable; restart transfer')
                        data=path.read_bytes();digest.update(data);size+=len(data);dst.write(data)
                if digest.hexdigest()!=row['digest'] or size!=row['size']:raise HTTPException(422,'File integrity check failed; cancel and restart')
                m=uid();r=row['room'];c.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?)',(fid,r,u,row['name'],size,digest.hexdigest(),now()))
                c.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?,?)',(m,r,u,'file',row['name'],fid,uid(),now()));c.execute('UPDATE transfers SET message=? WHERE id=?',(m,t));data=s.message_row(c,m)
        except BaseException:
            if final:final.unlink(missing_ok=True)
            raise
        for f in parts.glob(t+'-*'):f.unlink(missing_ok=True)
        await notify(members(r),{'type':'message','room_id':r,'message':data});return data
    class Schedule(BaseModel): starts:int
    @app.put('/api/rooms/{r}/schedule')
    def schedule(req:Request,r:str,p:Schedule):
        u=user(req)['id']
        with db() as c:
            room=require(c,r,u)
            if room['kind']!='meeting' or room['owner']!=u:raise HTTPException(403,'Only the meeting host can schedule')
            if not now()<p.starts<now()+366*86400:raise HTTPException(400,'Choose a future date within one year')
            c.execute('INSERT INTO schedules VALUES(?,?) ON CONFLICT(room) DO UPDATE SET starts=excluded.starts',(r,p.starts))
        return {'starts':p.starts}
    @app.get('/api/schedules')
    def schedules(req:Request):
        u=user(req)['id']
        with db() as c:return [dict(x) for x in c.execute('SELECT s.room,s.starts,r.title FROM schedules s JOIN members m ON m.room_id=s.room JOIN rooms r ON r.id=s.room WHERE m.user_id=? ORDER BY s.starts',(u,))]
    class Poll(BaseModel):
        question:str=Field(min_length=1,max_length=160)
        choices:list[str]=Field(min_length=2,max_length=8)
    class Vote(BaseModel): choice:int=Field(ge=0,le=7)
    def poll_data(c,p,u):
        options=json.loads(p['choices']); counts=[0]*len(options)
        for row in c.execute('SELECT choice,COUNT(*) FROM votes WHERE poll=? GROUP BY choice',(p['id'],)):counts[row[0]]=row[1]
        v=c.execute('SELECT choice FROM votes WHERE poll=? AND voter=?',(p['id'],u)).fetchone()
        return {'id':p['id'],'question':p['question'],'choices':options,'counts':counts,'closed':bool(p['closed']),'mine':v[0] if v else None,'owner':p['owner']}
    @app.get('/api/rooms/{r}/polls')
    def get_polls(req:Request,r:str):
        u=user(req)['id']
        with db() as c:require(c,r,u);return [poll_data(c,p,u) for p in c.execute('SELECT * FROM polls WHERE room=? ORDER BY created DESC LIMIT 30',(r,))]
    @app.post('/api/rooms/{r}/polls')
    async def create_poll(req:Request,r:str,p:Poll):
        u=user(req)['id'];opts=[x.strip() for x in p.choices];question=p.question.strip()
        if not question or any(not x or len(x)>80 for x in opts) or len(set(opts))!=len(opts):raise HTTPException(400,'Use distinct, nonempty options of up to 80 characters')
        with db() as c:
            room=require(c,r,u)
            if room['owner']!=u:raise HTTPException(403,'Only the room host can create a poll')
            id=uid();c.execute('INSERT INTO polls VALUES(?,?,?,?,?,0,?)',(id,r,u,question,json.dumps(opts),now()))
        await notify(members(r),{'type':'poll_update','room_id':r});return {'id':id}
    @app.post('/api/rooms/{r}/polls/{p}/vote')
    async def vote(req:Request,r:str,p:str,v:Vote):
        u=user(req)['id']
        with db() as c:
            c.execute('BEGIN IMMEDIATE');require(c,r,u);row=c.execute('SELECT * FROM polls WHERE id=? AND room=?',(p,r)).fetchone()
            if not row:raise HTTPException(404,'Poll not found')
            if row['closed']:raise HTTPException(409,'Poll closed')
            if v.choice>=len(json.loads(row['choices'])):raise HTTPException(400,'Invalid choice')
            c.execute('INSERT INTO votes VALUES(?,?,?) ON CONFLICT(poll,voter) DO UPDATE SET choice=excluded.choice',(p,u,v.choice));data=poll_data(c,row,u)
        await notify(members(r),{'type':'poll_update','room_id':r});return data
    @app.post('/api/rooms/{r}/polls/{p}/close')
    async def close_poll(req:Request,r:str,p:str):
        u=user(req)['id']
        with db() as c:
            require(c,r,u);result=c.execute('UPDATE polls SET closed=1 WHERE id=? AND room=? AND owner=?',(p,r,u))
            if not result.rowcount:raise HTTPException(404,'Poll not found or not owned by you')
        await notify(members(r),{'type':'poll_update','room_id':r});return {'closed':True}
    class ReadBatch(BaseModel): ids:list[str]=Field(max_length=250)
    @app.post('/api/rooms/{r}/read')
    async def mark_read(req:Request,r:str,p:ReadBatch):
        u=user(req)['id']
        with db() as c:
            require(c,r,u)
            c.executemany('INSERT OR IGNORE INTO receipts SELECT id,?,? FROM messages WHERE room_id=? AND sender<>? AND id=?',[(u,now(),r,u,m) for m in p.ids])
        return {'ok':True}
    @app.get('/api/rooms/{r}/receipts')
    def receipts(req:Request,r:str):
        u=user(req)['id']
        with db() as c:require(c,r,u);return {x[0]:x[1] for x in c.execute('SELECT m.id,COUNT(rec.reader) FROM messages m JOIN receipts rec ON rec.message=m.id WHERE m.room_id=? GROUP BY m.id',(r,))}
    class Note(BaseModel):
        title:str=Field(min_length=1,max_length=80)
        body:str=Field(max_length=16000)
    @app.get('/api/notes')
    def notes(req:Request):
        u=user(req)['id']
        with db() as c:return [dict(x) for x in c.execute('SELECT id,title,body,updated FROM notes WHERE owner=? ORDER BY updated DESC LIMIT 200',(u,))]
    @app.post('/api/notes')
    def new_note(req:Request,p:Note):
        u=user(req)['id'];id=uid()
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT COUNT(*) FROM notes WHERE owner=?',(u,)).fetchone()[0]>=200:raise HTTPException(409,'Note limit reached')
            c.execute('INSERT INTO notes VALUES(?,?,?,?,?)',(id,u,p.title,p.body,now()))
        return {'id':id}
    @app.put('/api/notes/{n}')
    def update_note(req:Request,n:str,p:Note):
        u=user(req)['id']
        with db() as c:
            if not c.execute('UPDATE notes SET title=?,body=?,updated=? WHERE id=? AND owner=?',(p.title,p.body,now(),n,u)).rowcount:raise HTTPException(404,'Note not found')
        return {'id':n}
    @app.delete('/api/notes/{n}')
    def delete_note(req:Request,n:str):
        u=user(req)['id']
        with db() as c:
            if not c.execute('DELETE FROM notes WHERE id=? AND owner=?',(n,u)).rowcount:raise HTTPException(404,'Note not found')
        return {'deleted':True}
    @app.get('/api/diagnostics')
    def diag(req:Request):
        u=user(req)['id']
        with db() as c:
            return {'connectedDevices':len(s.sockets.get(u,())),'yourActiveCalls':sum(u in x for x in s.active.values()),'yourRooms':c.execute('SELECT COUNT(*) FROM members WHERE user_id=?',(u,)).fetchone()[0],'yourUploadedBytes':c.execute('SELECT COALESCE(SUM(size),0) FROM files WHERE owner=?',(u,)).fetchone()[0],'serverTime':now()}
