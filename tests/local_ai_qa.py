"""Runtime-boundary tests, not an AI model quality or inference test."""
import sys, os, tempfile, wave, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-ai-test-')
from fastapi.testclient import TestClient
import server, local_ai
with TestClient(server.app,base_url='http://localhost',client=('127.0.0.1',12345)) as c:
    assert c.get('/api/local-ai/config').status_code==401
    assert c.post('/api/register',json={'username':'local_ai_qa','display':'Local test','password':'long-test-password'}).status_code==200
    with patch.dict(os.environ,{'LINKORA_LOCAL_AI':'0'}):assert c.get('/api/local-ai/config').status_code==403
    with patch.dict(os.environ,{'LINKORA_LOCAL_AI':'1','LINKORA_LLAMA_BIN':'','LINKORA_LLAMA_MODEL':'','LINKORA_WHISPER_BIN':'','LINKORA_WHISPER_MODEL':''}):
        assert c.get('/api/local-ai/config').json()=={'assistant':False,'transcription':False}
        assert c.get('/api/local-ai/config',headers={'X-Forwarded-For':'8.8.8.8'}).status_code==403
        assert c.get('/api/local-ai/config',headers={'Host':'external.test'}).status_code==403
        assert c.post('/api/local-ai/ask',json={'prompt':'Private content','consent':False}).status_code==400
        assert c.post('/api/local-ai/ask',json={'prompt':'Private content','consent':True}).status_code==503
        assert c.post('/api/local-ai/transcribe',data={'consent':'false'},files={'audio':('test.wav',b'bad')}).status_code==400
        print('PASS: local-only authorization, disabled/unconfigured model behavior, explicit consent, proxy and external host denial')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);fixture=p/'fixture';fixture.write_text('#!'+sys.executable+'\nimport sys,pathlib\na=sys.argv[1:]\nf=pathlib.Path(a[a.index("-f")+1])\nif "-otxt" in a:\n pathlib.Path(a[a.index("-of")+1]+".txt").write_text("FIXTURE: transcript")\nelse:\n print("FIXTURE: "+f.read_text())\n');fixture.chmod(0o700);model=p/'fixture-model';model.write_bytes(b'not a model')
        env={'LINKORA_LOCAL_AI':'1','LINKORA_LLAMA_BIN':str(fixture),'LINKORA_LLAMA_MODEL':str(model),'LINKORA_WHISPER_BIN':str(fixture),'LINKORA_WHISPER_MODEL':str(model)}
        with patch.dict(os.environ,env):
            assert c.get('/api/local-ai/config').json()=={'assistant':True,'transcription':True}
            assert c.post('/api/local-ai/ask',json={'prompt':'local subprocess','consent':True}).json()['text']=='FIXTURE: local subprocess'
            assert c.post('/api/local-ai/transcribe',data={'consent':'true'},files={'audio':('bad.wav',b'bad')}).status_code==503
            wav=io.BytesIO()
            with wave.open(wav,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*1600)
            assert c.post('/api/local-ai/transcribe',data={'consent':'true'},files={'audio':('test.wav',wav.getvalue())}).json()['text']=='FIXTURE: transcript'
        print('PASS: real local subprocess execution and PCM WAV validation, using a labeled test executable (no AI model installed)')
