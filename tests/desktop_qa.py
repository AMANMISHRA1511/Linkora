import os, sys, tempfile, subprocess, time, urllib.request, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    env=dict(os.environ,LINKORA_DATA=tmp)
    p=subprocess.Popen([sys.executable,str(root/'desktop'/'launch.py'),'--port','0','--no-browser'],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    try:
        url=None
        for _ in range(25):
            line=p.stdout.readline()
            if line.startswith('Local Linkora: '):url=line.split('Local Linkora: ')[1].strip();break
        assert url and url.startswith('http://127.0.0.1:'),url
        for _ in range(50):
            try:
                with urllib.request.urlopen(url+'api/health',timeout=1) as res:data=json.load(res)
                break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('Local server unavailable')
        assert data['status']=='ok' and data['version']=='0.8.0'
        assert (Path(tmp)/'linkora.sqlite3').exists()
        with urllib.request.urlopen(url,timeout=2) as response:assert b'Linkora' in response.read()
        print('PASS: actual desktop launcher process, private loopback binding, health, persistent DB and UI delivery')
    finally:p.terminate();p.wait(timeout=10)
