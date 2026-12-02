import os,sys,tempfile,subprocess,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-cast-qa-')
from fastapi.testclient import TestClient
import server
pw='test-long-password'
a,b,c,d=map(lambda _:TestClient(server.app),range(4))
assert a.post('/api/register',json={'username':'castuser','display':'Cast User','password':pw}).status_code==200
for client in (b,d):assert client.post('/api/login',json={'username':'castuser','password':pw}).status_code==200
assert c.post('/api/register',json={'username':'outsider','display':'Outsider','password':pw}).status_code==200
room=a.post('/api/meetings',json={'title':'Cast testing'}).json()['id']
with tempfile.TemporaryDirectory() as tmp:
 path=Path(tmp)/'qa.mp4';subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=160x120:d=2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True);video=path.read_bytes()
file=a.post(f'/api/rooms/{room}/files',files={'file':('qa.mp4',video)}).json()['file_id']
ready=b.post('/api/cast/receiver').json()['cast'];ident=ready['id'];p={'code':ready['code'],'room':room,'file_id':file};assert ready['status']=='waiting'
assert c.post('/api/cast/connect',json=p).status_code==404
assert b.post('/api/cast/connect',json=p).status_code==409
pending=a.post('/api/cast/connect',json=p);assert pending.status_code==200,pending.text
assert pending.json()['cast']['status']=='pending' and pending.json()['cast']['stream'] is None
assert d.post('/api/cast/connect',json=p).status_code==404
assert a.post(f'/api/cast/{ident}/accept').status_code==403
assert d.get('/api/cast').json()=={'cast':None};assert c.get('/api/cast').json()=={'cast':None}
assert a.put(f'/api/cast/{ident}/playback',json={'version':2,'position':0,'playing':True}).status_code==403
approved=b.post(f'/api/cast/{ident}/accept').json()['cast'];assert approved['status']=='active';url=approved['stream'];assert b.get(url).content==video;assert c.get(url).status_code==404
assert b.get(url,headers={'Range':'bytes=0-31'}).content==video[:32]
print('PASS: two separate same-account sessions, one-time pairing code, receiver-only approval, outsiders denied, actual MP4 bytes and range seeking')
params={'version':approved['version'],'position':0.75,'playing':True};assert b.put(f'/api/cast/{ident}/playback',json=params).status_code==403
p=a.put(f'/api/cast/{ident}/playback',json=params);assert p.status_code==200,p.text
assert b.get('/api/cast').json()['cast']['position']==0.75
assert a.put(f'/api/cast/{ident}/playback',json=params).status_code==409
assert d.delete(f'/api/cast/{ident}').status_code==404
assert b.delete(f'/api/cast/{ident}').status_code==200;assert a.get('/api/cast').json()=={'cast':None}
print('PASS: sender-only synchronization, stale update rejection, another session denied, immediate receiver stop')
ready=b.post('/api/cast/receiver').json()['cast'];ident=ready['id'];assert a.post('/api/cast/connect',json={'code':ready['code'],'room':room,'file_id':file}).status_code==200
assert b.post(f'/api/cast/{ident}/accept').status_code==200
assert a.post('/api/logout').status_code==200;assert b.get('/api/cast').json()=={'cast':None}
ready=b.post('/api/cast/receiver').json()['cast'];
with server.db() as db:db.execute('UPDATE cast_sessions SET expires=? WHERE id=?',(time.time()-1,ready['id']))
assert d.post('/api/cast/connect',json={'code':ready['code'],'room':room,'file_id':file}).status_code==404
assert 'static/casting.js' in b.get('/sw.js').text
print('PASS: logout revokes pairing/control, code expiration, cast shell integration')
