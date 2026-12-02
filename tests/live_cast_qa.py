"""Real TCP HTTP casting and persistence, no browser or physical-TV claims."""
import os,sys,tempfile,time,socket,subprocess
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='linkora-cast-live-') as tmp:
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}';env=dict(os.environ,LINKORA_DATA=tmp)
    def start():
        p=subprocess.Popen([sys.executable,'-m','uvicorn','server:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            if p.poll() is not None:raise RuntimeError('Server exited unexpectedly')
            try:
                if httpx.get(url+'/api/health',timeout=.5).status_code==200:return p
            except httpx.HTTPError:pass
            time.sleep(.08)
        p.terminate();p.wait(timeout=10);raise RuntimeError('Server unavailable')
    p=start()
    try:
        with httpx.Client(base_url=url,timeout=10) as phone,httpx.Client(base_url=url,timeout=10) as receiver:
            pw='test-long-password';assert phone.post('/api/register',json={'username':'livesender','display':'Live sender','password':pw}).status_code==200
            assert receiver.post('/api/login',json={'username':'livesender','password':pw}).status_code==200
            room=phone.post('/api/meetings',json={'title':'Real HTTP casting'}).json()['id']
            mp4=Path(tmp)/'sample.mp4';wav=Path(tmp)/'voice.wav'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=size=160x120:rate=15:duration=2','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(mp4)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:duration=1','-c:a','pcm_s16le',str(wav)],check=True)
            data=mp4.read_bytes();resp=phone.post(f'/api/rooms/{room}/files',files={'file':('sample.mp4',data)});assert resp.status_code==200;fid=resp.json()['file_id']
            voice=phone.post(f'/api/rooms/{room}/files',files={'file':('voice.wav',wav.read_bytes())});assert voice.status_code==200;assert receiver.get('/api/files/'+voice.json()['file_id']).content==wav.read_bytes()
            cast=receiver.post('/api/cast/receiver').json()['cast'];ident=cast['id']
            assert phone.post('/api/cast/connect',json={'code':cast['code'],'room':room,'file_id':fid}).status_code==200
            approved=receiver.post(f'/api/cast/{ident}/accept').json()['cast'];stream=approved['stream']
            assert phone.put(f'/api/cast/{ident}/playback',json={'version':approved['version'],'position':.5,'playing':True}).status_code==200
            r=receiver.get(stream);assert r.status_code==200 and r.content==data
            got=Path(tmp)/'received.mp4';got.write_bytes(r.content);subprocess.run(['ffmpeg','-v','error','-i',str(got),'-f','null','-'],check=True)
            assert receiver.get(stream,headers={'Range':'bytes=0-63'}).content==data[:64]
            p.terminate();p.wait(timeout=10);p=start()
            persisted=receiver.get('/api/cast').json()['cast'];assert persisted['id']==ident and persisted['position']==.5 and persisted['playing']
            assert receiver.get(stream).content==data
            assert receiver.delete(f'/api/cast/{ident}').status_code==200;assert phone.get('/api/cast').json()=={'cast':None}
            print('PASS: live TCP HTTP sessions, real MP4 streaming and FFmpeg decoding, range requests, real WAV bytes, cast recovery after server restart, receiver stop. No browser playback or microphone test.')
    finally:
        if p.poll() is None:p.terminate();p.wait(timeout=10)
