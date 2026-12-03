"""Run against a fresh local server. Uses Chromium synthetic camera/mic, not physical hardware."""
import os, time, pathlib, json
from playwright.sync_api import sync_playwright, expect
URL=os.environ.get('LINKORA_TEST_URL','http://127.0.0.1:8765')
OUT=pathlib.Path(os.environ.get('LINKORA_SCREENSHOTS','screenshots'));OUT.mkdir(parents=True,exist_ok=True)
def until(page, expression, seconds=15):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if page.evaluate(expression):return
        time.sleep(.25)
    raise AssertionError(f'Browser condition did not pass within {seconds}s: {expression}')
with sync_playwright() as p:
    executable=os.environ.get('CHROMIUM_PATH')
    browser=p.chromium.launch(**({'executable_path':executable} if executable else {}),headless=True,args=['--no-sandbox','--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--autoplay-policy=no-user-gesture-required'])
    ctxa=browser.new_context(viewport={'width':1440,'height':1050},permissions=['camera','microphone'],accept_downloads=True)
    ctxb=browser.new_context(viewport={'width':1280,'height':900},permissions=['camera','microphone'],accept_downloads=True)
    a,b=ctxa.new_page(),ctxb.new_page();errors=[]
    for pg in [a,b]:pg.on('pageerror',lambda exc:errors.append(str(exc)))
    for pg,name in [(a,'alex'),(b,'maya')]:
        pg.goto(URL);expect(pg.locator('#auth-title')).to_be_visible();pg.locator('#display').fill(name.title());pg.locator('#username').fill(name);pg.locator('#password').fill('test-password-2026');pg.locator('#auth-submit').click();expect(pg.locator('#app')).to_be_visible();expect(pg.locator('#connection')).to_have_text('Connected',timeout=10000)
    a.screenshot(path=str(OUT/'desktop-home.png'),full_page=True)
    a.locator('.welcome [data-action="pair"]').click();a.locator('#make-code').click();expect(a.locator('.meeting-code')).to_have_text(__import__('re').compile(r'^\d{6}$'));code=a.locator('.meeting-code').inner_text();a.locator('#dialog-close').click()
    b.locator('.welcome [data-action="pair"]').click();b.locator('#their-code').fill(code);b.locator('#pair-form button').click();expect(a.locator('#request-count')).to_have_text('1');a.locator('#notifications').click();a.get_by_role('button',name='Accept',exact=True).click();expect(a.locator('#message-input')).to_be_visible();b.locator('#navigation [data-page="chats"]').click();b.locator('#room-list .room-row').click();expect(b.locator('#message-input')).to_be_visible()
    a.locator('#message-input').fill('Hello from Linkora!');a.locator('#composer button[type="submit"]').click();expect(b.locator('#messages')).to_contain_text('Hello from Linkora!')
    a.locator('#file-input').set_input_files({'name':'hello.txt','mimeType':'text/plain','buffer':b'Linkora real file transfer'});expect(b.locator('#messages')).to_contain_text('hello.txt');with_download=b.expect_download();
    with with_download as info:b.get_by_role('link',name='↗ hello.txt').click()
    assert info.value.path().read_bytes()==b'Linkora real file transfer'
    a.locator('#game-open').click();a.get_by_role('button',name='Start game').click();b.locator('#game-open').click();expect(b.locator('#game-container')).to_contain_text('Alex');a.get_by_role('button',name='Cell 1: empty').click();expect(b.get_by_role('button',name='Cell 1: X')).to_be_visible();b.get_by_role('button',name='Cell 2: empty').click();expect(a.get_by_role('button',name='Cell 2: O')).to_be_visible();a.locator('#dialog-close').click();b.locator('#dialog-close').click()
    a.locator('#video-call').click();expect(a.locator('#call-panel')).to_be_visible();b.locator('#video-call').click();expect(b.locator('#call-panel')).to_be_visible();expect(a.locator('#call-status')).to_contain_text('1 media links',timeout=20000);expect(b.locator('#call-status')).to_contain_text('1 media links',timeout=20000)
    for pg in [a,b]:until(pg,"[...document.querySelectorAll('#video-grid video')].some(v=>!v.muted && v.videoWidth>0 && v.readyState>=2)")
    # A rendered remote frame alone can conceal a stalled stream; require inbound RTP packets.
    for pg in [a,b]:
        until(pg,"""async () => {
          const peers = [...state.call.peers.values()];
          if (!peers.length) return false;
          const stats = await peers[0].pc.getStats();
          return [...stats.values()].some(s => s.type === 'inbound-rtp' && s.kind === 'video' && s.packetsReceived > 0)
            && [...stats.values()].some(s => s.type === 'inbound-rtp' && s.kind === 'audio' && s.packetsReceived > 0);
        }""")
    a.locator('#message-input').fill('Messaging while on a video call.');a.locator('#composer button[type="submit"]').click();expect(b.locator('#messages')).to_contain_text('Messaging while on a video call.')
    a.screenshot(path=str(OUT/'desktop-live-call.png'),full_page=True)
    # Browser recording consent path, then actual local recording/download.
    a.locator('#record-call').click();expect(b.locator('#dialog-title')).to_have_text('Recording permission');b.get_by_role('button',name='Allow recording').click();expect(a.locator('#record-call')).to_have_text('Stop recording',timeout=10000);a.wait_for_timeout(1100)
    with a.expect_download(timeout=15000) as recording:a.locator('#record-call').click()
    assert recording.value.path().stat().st_size>1000
    a.locator('#end-call').click();b.locator('#end-call').click();expect(a.locator('#call-panel')).to_be_hidden()
    a.locator('#navigation [data-page="meetings"]').click();a.locator('[data-action="new-meeting"]').click();a.locator('#meeting-value').fill('Weekend catch-up');a.locator('#meeting-form button').click();expect(a.locator('.meeting-code')).to_be_visible();meeting_code=a.locator('.meeting-code').inner_text();a.locator('#dialog-close').click()
    b.locator('#navigation [data-page="meetings"]').click();b.locator('[data-action="join-meeting"]').click();b.locator('#meeting-value').fill(meeting_code);b.locator('#meeting-form button').click();expect(a.locator('#request-count')).to_have_text('1');a.locator('#notifications').click();a.get_by_role('button',name='Accept',exact=True).click();expect(a.locator('.chat-person h3')).to_have_text('Weekend catch-up')
    b.locator('#navigation [data-page="home"]').click();b.set_viewport_size({'width':390,'height':844});b.screenshot(path=str(OUT/'mobile-home.png'),full_page=True)
    assert not errors, errors
    print('PASS: real two-browser registration, pairing, chat, file download, game synchronization, WebRTC video media, simultaneous chat, consent recording download, meeting approval, desktop/mobile rendering.')
    browser.close()
