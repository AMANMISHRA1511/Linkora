"""Real TCP HTTP/WebSocket integration, including server restart persistence."""
import asyncio, hashlib, json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx, websockets
ROOT=Path(__file__).resolve().parents[1]

def launch(port, data):
    env={**os.environ,'LINKORA_DATA':data}
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','server:app','--host','127.0.0.1','--port',str(port),'--log-level','warning'],cwd=ROOT,env=env)
    for i in range(100):
        try:
            if httpx.get(f'http://127.0.0.1:{port}/api/health',timeout=.3).status_code==200:return proc
        except httpx.RequestError: pass
        if proc.poll() is not None:raise RuntimeError('Server exited')
        time.sleep(.08)
    proc.terminate();raise RuntimeError('Server did not start')

def stop(proc):
    proc.terminate();proc.wait(timeout=10)

async def receive(ws,kind):
    for _ in range(15):
        event=json.loads(await asyncio.wait_for(ws.recv(),5))
        if event['type']==kind:return event
    raise AssertionError('Missing event: '+kind)

async def main():
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='linkora-network-') as tmp:
        proc=launch(port,tmp); base=f'http://127.0.0.1:{port}'; wbase=f'ws://127.0.0.1:{port}/ws'
        try:
            async with httpx.AsyncClient(base_url=base) as a,httpx.AsyncClient(base_url=base) as b:
                aa=(await a.post('/api/register',json={'display':'Alex','username':'alex','password':'test-password-123'})).json()
                bb=(await b.post('/api/register',json={'display':'Maya','username':'maya','password':'test-password-123'})).json()
                async with websockets.connect(wbase,additional_headers={'Cookie':'linkora_session='+a.cookies['linkora_session']}) as wa,websockets.connect(wbase,additional_headers={'Cookie':'linkora_session='+b.cookies['linkora_session']}) as wb:
                    await receive(wa,'ready');await receive(wb,'ready')
                    code=(await a.post('/api/pair/code')).json()['code'];assert (await b.post('/api/pair/request',json={'code':code})).status_code==200
                    await receive(wa,'request');rq=(await a.get('/api/requests')).json()[0]['id'];room=(await a.post('/api/requests/'+rq+'/decision',json={'accept':True})).json()['room_id'];await receive(wb,'rooms_changed');
                    msg={'body':'Persistent LAN message','client_id':'persistent-0001'};assert (await a.post(f'/api/rooms/{room}/messages',json=msg)).status_code==200;assert (await receive(wb,'message'))['message']['body']==msg['body']
                    blob=b'\x00network-file-test\xff';f=(await a.post(f'/api/rooms/{room}/files',files={'file':('packet.bin',blob)})).json();assert f['sha256']==hashlib.sha256(blob).hexdigest();assert (await b.get('/api/files/'+f['file_id'])).content==blob
                    await wa.send(json.dumps({'type':'call_join','room_id':room}));await receive(wa,'call_presence');await receive(wb,'call_presence');await wb.send(json.dumps({'type':'call_join','room_id':room}));assert len((await receive(wa,'call_presence'))['participants'])==2;await receive(wb,'call_presence')
                    await wa.send(json.dumps({'type':'signal','room_id':room,'to':bb['id'],'signal':{'candidate':{'candidate':'test-signaling-only'}}}));assert (await receive(wb,'signal'))['from']==aa['id']
                stop(proc);proc=launch(port,tmp)
                saved=(await b.get(f'/api/rooms/{room}/messages')).json();assert len(saved)==2;assert saved[0]['body']==msg['body'];assert (await b.get('/api/files/'+f['file_id'])).content==blob
                replay=(await a.post(f'/api/rooms/{room}/messages',json=msg)).json();assert replay['id']==saved[0]['id']
                print('PASS: live HTTP, live WebSocket notifications/signaling, file bytes, persisted sessions/messages/files after restart, idempotent replay.')
        finally:stop(proc)
if __name__=='__main__':asyncio.run(main())
