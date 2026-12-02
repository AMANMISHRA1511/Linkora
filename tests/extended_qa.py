"""Independent live-server QA. Uses only disposable accounts, files and database.
Run from project root: python tests/extended_qa.py
"""
import asyncio, hashlib, json, os, socket, sqlite3, tempfile
from contextlib import AsyncExitStack
from pathlib import Path
import httpx, websockets
from network_qa import launch, stop, receive

results=[]
async def check(name, fn):
    try:
        await fn(); results.append((name,'PASS','')); print('PASS:',name,flush=True)
    except Exception as e:
        results.append((name,'FAIL',repr(e))); print('FAIL:',name,repr(e),flush=True)

async def main():
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    os.environ['LINKORA_MAX_FILE_MB']='2'
    with tempfile.TemporaryDirectory(prefix='linkora-extended-') as tmp:
        proc=launch(port,tmp); base=f'http://127.0.0.1:{port}'; wsurl=f'ws://127.0.0.1:{port}/ws'
        try:
            async with AsyncExitStack() as stack:
                clients=[await stack.enter_async_context(httpx.AsyncClient(base_url=base,timeout=10)) for _ in range(8)]
                a,b,c,*others=clients
                anon=await stack.enter_async_context(httpx.AsyncClient(base_url=base))
                users=[]; room=None; meet=None; code=None
                async def static():
                    for path in ['/','/static/app.js','/static/style.css','/static/manifest.json','/static/logo.svg','/sw.js','/api/health']:
                        r=await anon.get(path); assert r.status_code==200 and len(r.content)>0,(path,r.status_code)
                    assert (await anon.get('/')).headers['x-frame-options']=='DENY'
                    assert (await anon.get('/api/rooms')).status_code==401
                await check('HTTP startup, static assets, security headers and anonymous room denial',static)
                async def register():
                    for i,cl in enumerate(clients):
                        r=await cl.post('/api/register',json={'username':f'qauser{i}','display':f'QA {i}','password':'safe-test-only-2026'});assert r.status_code==200,r.text;users.append(r.json())
                        assert 'httponly' in r.headers['set-cookie'].lower()
                    assert len({u['id'] for u in users})==8
                    assert (await anon.post('/api/register',json={'username':'QAUSER0','display':'dup','password':'safe-test-only-2026'})).status_code==409
                    assert (await anon.post('/api/register',json={'username':'bad user','display':'Invalid','password':'safe-test-only-2026'})).status_code==400
                    assert (await anon.post('/api/register',json={'username':'shortpw','display':'Invalid','password':'123'})).status_code==422
                    with sqlite3.connect(Path(tmp)/'linkora.sqlite3') as db:
                        assert all(p[0]!='safe-test-only-2026' and ':' in p[0] for p in db.execute('select password from users'))
                await check('Eight accounts, unique IDs, input validation, duplicate rejection and password hashing',register)
                async def pairing():
                    nonlocal room,code
                    old=(await a.post('/api/pair/code')).json()['code'];code=(await a.post('/api/pair/code')).json()['code']
                    assert old!=code
                    assert (await b.post('/api/pair/request',json={'code':old})).status_code==404
                    assert (await a.post('/api/pair/request',json={'code':code})).status_code==404
                    pending=(await b.post('/api/pair/request',json={'code':code})).json(); assert pending['status']=='pending'
                    assert (await b.post('/api/pair/request',json={'code':code})).json()['request_id']==pending['request_id']
                    assert (await b.get('/api/rooms')).json()==[]
                    rid=pending['request_id']; assert (await c.post(f'/api/requests/{rid}/decision',json={'accept':True})).status_code==404
                    replies=await asyncio.gather(*[a.post(f'/api/requests/{rid}/decision',json={'accept':True}) for _ in range(2)])
                    assert sorted(r.status_code for r in replies)==[200,404]
                    room=next(r.json()['room_id'] for r in replies if r.status_code==200)
                    assert len((await b.get('/api/rooms')).json())==1
                    with sqlite3.connect(Path(tmp)/'linkora.sqlite3') as db:db.execute('update codes set expires=0 where code=?',(code,))
                    assert (await c.post('/api/pair/request',json={'code':code})).status_code==404
                await check('Pairing rotation, expiry, duplicate request and concurrent approval protection',pairing)
                async def privacy():
                    for path in [f'/api/rooms/{room}/messages',f'/api/rooms/{room}/game']:
                        assert (await c.get(path)).status_code==404
                    assert (await c.post(f'/api/rooms/{room}/messages',json={'body':'unauthorized','client_id':'intruder-001'})).status_code==404
                    assert (await c.post(f'/api/rooms/{room}/files',files={'file':('bad.bin',b'bad')})).status_code==404
                    assert (await a.post(f'/api/rooms/{room}/messages',headers={'Origin':'https://untrusted.invalid'},json={'body':'bad','client_id':'cross-origin'})).status_code==403
                    try:
                        async with websockets.connect(wsurl): raise AssertionError('Anonymous websocket accepted')
                    except websockets.exceptions.InvalidStatus as e: assert e.response.status_code==403
                    async with websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+c.cookies['linkora_session']}) as w:
                        await receive(w,'ready'); await w.send(json.dumps({'type':'call_status','room_id':room}));assert (await receive(w,'error'))['message']=='Room access denied'
                await check('Private chat/file authorization, CSRF and unauthenticated/outsider WebSocket denial',privacy)
                async def messages():
                    payload={'body':'Repeated network retry','client_id':'parallel-test-001'}
                    rs=await asyncio.gather(*[a.post(f'/api/rooms/{room}/messages',json=payload) for _ in range(10)])
                    assert all(r.status_code==200 for r in rs); assert len({r.json()['id'] for r in rs})==1
                    rs=await asyncio.gather(*[a.post(f'/api/rooms/{room}/messages',json={'body':f'Unique message {i}','client_id':f'parallel-unique-{i}'}) for i in range(20)])
                    assert all(r.status_code==200 for r in rs)
                    assert len((await b.get(f'/api/rooms/{room}/messages')).json())==21
                    assert (await a.post(f'/api/rooms/{room}/messages',json={'body':'   ','client_id':'blank-000'})).status_code==400
                await check('30 concurrent message submissions: deduplication and persistence',messages)
                async def files():
                    chunks=[bytes([i])*1024*1024 for i in range(1,5)]
                    rs=await asyncio.gather(*[a.post(f'/api/rooms/{room}/files',files={'file':(f'../sample{i}.bin',data)}) for i,data in enumerate(chunks)])
                    assert all(r.status_code==200 for r in rs)
                    for i,(r,data) in enumerate(zip(rs,chunks)):
                        f=r.json(); assert f['file_name']==f'sample{i}.bin'; assert f['sha256']==hashlib.sha256(data).hexdigest()
                        downloaded=await b.get('/api/files/'+f['file_id']); assert downloaded.content==data
                        assert downloaded.headers['x-content-sha256']==f['sha256']; assert (await c.get('/api/files/'+f['file_id'])).status_code==404
                    too_large=await a.post(f'/api/rooms/{room}/files',files={'file':('too-large.bin',b'x'*(2*1024*1024+1))});assert too_large.status_code==413,too_large.text
                await check('Four concurrent 1 MiB file transfers, SHA-256, filename safety and configured size limit',files)
                async def meeting():
                    nonlocal meet
                    m=(await a.post('/api/meetings',json={'title':'QA meeting'})).json();meet=m['id']
                    assert (await b.post('/api/meetings/join',json={'code':m['code']})).json()['status']=='pending'
                    q=(await a.get('/api/requests')).json()[0]['id']; assert (await a.post(f'/api/requests/{q}/decision',json={'accept':False})).json()['accepted']==False
                    assert (await b.get(f'/api/rooms/{meet}/messages')).status_code==404
                    new=(await a.post(f'/api/rooms/{meet}/code')).json()['code']; assert (await b.post('/api/meetings/join',json={'code':m['code']})).status_code==404
                    for cl in clients[1:]:
                        assert (await cl.post('/api/meetings/join',json={'code':new})).json()['status']=='pending'
                        q=(await a.get('/api/requests')).json()[0]['id'];assert (await a.post(f'/api/requests/{q}/decision',json={'accept':True})).status_code==200
                    assert len(next(r for r in (await a.get('/api/rooms')).json() if r['id']==meet)['members'])==8
                    assert next(r for r in (await b.get('/api/rooms')).json() if r['id']==meet)['code'] is None
                    assert (await b.post(f'/api/rooms/{meet}/code')).status_code==403
                await check('Meeting rejection, rotated invite, eight-member approval and host-only code',meeting)
                async def game():
                    assert (await a.post(f'/api/rooms/{room}/game')).status_code==200
                    assert (await b.post(f'/api/rooms/{room}/game/move',json={'cell':0})).status_code==403
                    assert (await a.post(f'/api/rooms/{room}/game/move',json={'cell':9})).status_code==422
                    for cl,cell in [(a,0),(b,3),(a,1),(b,4),(a,2)]:
                        r=await cl.post(f'/api/rooms/{room}/game/move',json={'cell':cell});assert r.status_code==200,r.text
                    assert r.json()['winner']=='X'; assert (await b.post(f'/api/rooms/{room}/game/move',json={'cell':5})).status_code==409
                    assert (await b.post(f'/api/rooms/{room}/game')).status_code==200
                await check('Game turn validation, invalid cell, win, post-win rejection and rematch',game)
                async def signaling():
                    async with AsyncExitStack() as ss:
                        ws=[]
                        for cl in clients[:7]:
                            w=await ss.enter_async_context(websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+cl.cookies['linkora_session']}));await receive(w,'ready');ws.append(w)
                        async def send(w,kind,**args):await w.send(json.dumps({'type':kind,'room_id':meet,**args}))
                        for i in range(6):
                            await send(ws[i],'call_join');r=await receive(ws[i],'call_presence');
                            # Earlier join broadcasts may be queued; wait for the newest count.
                            while len(r['participants'])<i+1:r=await receive(ws[i],'call_presence')
                            assert len(r['participants'])==i+1
                        await send(ws[6],'call_join'); assert (await receive(ws[6],'error'))['message']=='Call participant limit reached'
                        await send(ws[0],'signal',to=users[1]['id'],signal={'candidate':{'candidate':'signaling-test-only'}});assert (await receive(ws[1],'signal'))['from']==users[0]['id']
                        await send(ws[0],'reaction',emoji='👍'); assert (await receive(ws[1],'reaction'))['emoji']=='👍'
                        await send(ws[0],'recording_request');assert (await receive(ws[1],'recording_request'))['from']==users[0]['id']
                        await send(ws[1],'recording_decision',to=users[0]['id'],accept=False);assert (await receive(ws[0],'recording_stop'))['reason']=='Recording consent declined'
                        await send(ws[0],'recording_request'); await receive(ws[0],'recording_request')
                        for i in range(1,6):await send(ws[i],'recording_decision',to=users[0]['id'],accept=True)
                        assert (await receive(ws[0],'recording_allowed'))['from']==users[0]['id']
                        await send(ws[2],'call_leave');assert (await receive(ws[0],'recording_stop'))['reason']=='Participant left'
                await check('Six call participants, seventh denied, signaling, reaction, consent decline/all-approve/leave',signaling)
                async def revoked():
                    token=b.cookies['linkora_session']
                    async with websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+token}) as w:
                        await receive(w,'ready');assert (await b.post('/api/logout')).status_code==200
                        assert (await b.get('/api/me')).status_code==401
                        r=await a.post(f'/api/rooms/{room}/messages',json={'body':'Revocation check - test only','client_id':'revoke-test-001'});assert r.status_code==200
                        try:event=await asyncio.wait_for(w.recv(),1.5)
                        except (asyncio.TimeoutError,websockets.exceptions.ConnectionClosed):return
                        event=json.loads(event)
                        assert event.get('type')!='message','Logged-out WebSocket still receives private messages until revalidation'
                await check('Immediate revocation of private WebSocket delivery after logout',revoked)
                async def devices():
                    async with httpx.AsyncClient(base_url=base) as one,httpx.AsyncClient(base_url=base) as two:
                        for client in (one,two):assert (await client.post('/api/login',json={'username':'qauser1','password':'safe-test-only-2026'})).status_code==200
                        tokens=[client.cookies['linkora_session'] for client in (one,two)]
                        async with websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+tokens[0]}) as w1,websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+tokens[1]}) as w2:
                            await receive(w1,'ready');await receive(w2,'ready')
                            assert (await one.post('/api/logout')).status_code==200
                            assert (await two.get('/api/me')).status_code==200
                            assert (await a.post(f'/api/rooms/{room}/messages',json={'body':'Other session remains valid','client_id':'multi-session-001'})).status_code==200
                            assert (await receive(w2,'message'))['message']['body']=='Other session remains valid'
                            try:await asyncio.wait_for(w1.recv(),1.5);raise AssertionError('Revoked session was not closed')
                            except websockets.exceptions.ConnectionClosed:pass
                            with sqlite3.connect(Path(tmp)/'linkora.sqlite3') as db:db.execute('update sessions set expires=0 where token=?',(hashlib.sha256(tokens[1].encode()).hexdigest(),))
                            assert (await a.post(f'/api/rooms/{room}/messages',json={'body':'Expired session check','client_id':'expired-session-001'})).status_code==200
                            try:await asyncio.wait_for(w2.recv(),1.5);raise AssertionError('Expired session was not closed')
                            except websockets.exceptions.ConnectionClosed:pass
                await check('Independent device sessions and expired-session outbound revocation',devices)
                async def login_limit():
                    for _ in range(8):assert (await anon.post('/api/login',json={'username':'qauser7','password':'wrong'})).status_code==401
                    assert (await anon.post('/api/login',json={'username':'qauser7','password':'wrong'})).status_code==429
                await check('Repeated incorrect password rate limiting',login_limit)
        finally:stop(proc)
    print(f'\nSUMMARY: {sum(x[1]=="PASS" for x in results)} passed, {sum(x[1]=="FAIL" for x in results)} failed.',flush=True)
    return 1 if any(x[1]=='FAIL' for x in results) else 0
if __name__=='__main__':raise SystemExit(asyncio.run(main()))
