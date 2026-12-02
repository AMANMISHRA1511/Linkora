"""Opt-in, same-machine, local model integration. No external service or model download."""
from pathlib import Path
import os, subprocess, tempfile, asyncio, wave, threading
from fastapi import Request, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field

class Ask(BaseModel):
    prompt: str = Field(min_length=1,max_length=6000)
    consent: bool
class LocalRuntimeError(Exception): pass
lock=threading.Lock()

def configured(kind):
    prefix='LINKORA_LLAMA' if kind=='assistant' else 'LINKORA_WHISPER'
    exe=os.getenv(prefix+'_BIN','');model=os.getenv(prefix+'_MODEL','')
    if not exe or not model:return None
    e,m=Path(exe),Path(model)
    if not e.is_absolute() or not m.is_absolute() or not e.is_file() or not m.is_file():return None
    return e,m

def run_model(kind,data):
    pair=configured(kind)
    if not pair:raise LocalRuntimeError('Local model not configured')
    if not lock.acquire(False):raise LocalRuntimeError('Local model is busy')
    try:
        with tempfile.TemporaryDirectory(prefix='linkora-ai-') as td:
            root=Path(td);exe,model=pair
            if kind=='assistant':
                f=root/'prompt.txt';f.write_text(data,encoding='utf-8');cmd=[str(exe),'-m',str(model),'-f',str(f),'-n','256','--no-conversation','--no-display-prompt'];result=None
            else:
                f=root/'audio.wav';f.write_bytes(data)
                try:
                    with wave.open(str(f),'rb') as w:
                        if w.getframerate()!=16000 or w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getnframes()>16000*120:raise LocalRuntimeError('Choose mono 16 kHz PCM WAV up to 2 minutes')
                except (wave.Error,EOFError):raise LocalRuntimeError('Choose a valid PCM WAV file')
                result=root/'transcript.txt';cmd=[str(exe),'-m',str(model),'-f',str(f),'-l','auto','-otxt','-of',str(root/'transcript')]
            try:
                # Bound execution time and returned output; use trusted locally installed executables only.
                with (root/'stdout.txt').open('wb') as out:
                    subprocess.run(cmd,cwd=root,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,timeout=120,check=True)
                output=result or root/'stdout.txt'
                with output.open('rb') as stream:raw=stream.read(65537)
                if len(raw)>65536:raise LocalRuntimeError('Local model output exceeded limit')
                text=raw.decode('utf-8',errors='replace').strip()
                if not text:raise LocalRuntimeError('Local model returned no text')
                return text
            except (OSError,subprocess.SubprocessError):raise LocalRuntimeError('Local model execution failed or timed out; check installed runtime and model')
    finally:lock.release()

def install(s):
    def permitted(req):
        s.user(req)
        if os.getenv('LINKORA_LOCAL_AI')!='1' or req.client.host not in ('127.0.0.1','::1') or req.url.hostname not in ('localhost','127.0.0.1','::1') or any(req.headers.get(x) for x in ('forwarded','x-forwarded-for','x-forwarded-host','x-real-ip')):
            raise HTTPException(403,'Local AI is enabled only for a direct, same-machine server. Do not enable behind a public proxy.')
    @s.app.get('/api/local-ai/config')
    def config(req:Request):
        permitted(req);return {'assistant':configured('assistant') is not None,'transcription':configured('transcription') is not None}
    @s.app.post('/api/local-ai/ask')
    async def ask(req:Request,p:Ask):
        permitted(req)
        if not p.consent:raise HTTPException(400,'Explicit local processing consent required')
        try:return {'text':await asyncio.to_thread(run_model,'assistant',p.prompt)}
        except LocalRuntimeError as e:raise HTTPException(503,str(e))
    @s.app.post('/api/local-ai/transcribe')
    async def transcribe(req:Request,consent:bool=Form(...),audio:UploadFile=File(...)):
        permitted(req)
        if not consent:raise HTTPException(400,'Confirm consent from everyone recorded')
        data=await audio.read(4*1024*1024+1)
        if len(data)>4*1024*1024:raise HTTPException(413,'Audio too large')
        try:return {'text':await asyncio.to_thread(run_model,'transcription',data)}
        except LocalRuntimeError as e:raise HTTPException(503,str(e))
