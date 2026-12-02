import os, sys, tempfile, subprocess, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
os.chdir(root)
with tempfile.TemporaryDirectory() as tmp:
    env=os.environ.copy();env['LINKORA_DATA']=tmp
    server=subprocess.Popen([sys.executable,'-m','uvicorn','server:app','--host','127.0.0.1','--port','18765'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:urllib.request.urlopen('http://127.0.0.1:18765/api/health',timeout=1);break
            except Exception:time.sleep(.1)
        else:raise RuntimeError('Server failed to start')
        f=Path(tmp)/'qa.mp4';subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=size=160x120:rate=15:duration=5','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(f)],check=True)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
            page=browser.new_page();errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
            try:page.goto('http://127.0.0.1:18765',timeout=8000)
            except Exception as e:print('BLOCKED: browser navigation:',str(e).splitlines()[0]);sys.exit(2)
            page.locator('#display').fill('Video QA');page.locator('#username').fill('videoqa');page.locator('#password').fill('long-test-password');page.locator('#auth-submit').click();page.locator('#app').wait_for(state='visible',timeout=10000)
            page.get_by_text('▶ Video',exact=True).click();page.get_by_label('Select local video').set_input_files(str(f));page.locator('.video-workspace video').wait_for(state='visible',timeout=6000)
            page.evaluate('document.querySelector(".video-workspace video").play()');page.wait_for_function('document.querySelector(".video-workspace video").currentTime > .2',timeout=8000)
            assert not errors,errors
            print('PASS: real browser local MP4 playback')
            browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
