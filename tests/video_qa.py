"""Video integration QA. Provider metadata fixtures, actual MP4 bytes and watch state."""
import os, sys, tempfile, subprocess, shutil, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-video-')
os.environ.pop('LINKORA_YOUTUBE_API_KEY',None)
os.environ['LINKORA_PEERTUBE_HOSTS']='framatube.org,bad.test,https://evil.test,evil.test;evil'
from fastapi.testclient import TestClient
import server, video

def signup(c,n):
    r=c.post('/api/register',json={'username':n,'display':n,'password':'long-test-password'});assert r.status_code==200,r.text;return c.cookies.get('linkora_session')
def use(c,t):c.cookies.set('linkora_session',t)
def join(c,host,guest,room):
    use(c,guest);assert c.post('/api/meetings/join',json={'code':room['code']}).status_code==200
    use(c,host);request=c.get('/api/requests').json()[0]['id'];assert c.post(f'/api/requests/{request}/decision',json={'accept':True}).status_code==200

with TestClient(server.app) as c:
    assert c.get('/api/video/config').status_code==401
    host=signup(c,'videohost');guest=signup(c,'videoguest');outsider=signup(c,'videooutside');use(c,host)
    assert c.get('/api/video/config').json()=={'youtube_search':False,'peertube_hosts':['framatube.org']}
    for bad in ['http://youtu.be/M7lc1UVf-VE','https://youtu.be.evil.test/M7lc1UVf-VE','https://youtube.com@evil.test/watch?v=M7lc1UVf-VE','https://youtube.com:444/watch?v=M7lc1UVf-VE','https://youtube.com/watch?v=bad','https://127.0.0.1/w/52a10666-3a18-4e73-93da-e8d3c12c305a','https://framatube.org/w/../../bad','https://framatube.org\\@evil.test/w/bad']:
        assert c.get('/api/video/resolve',params={'url':bad}).status_code==400,bad
    youtube='https://youtu.be/M7lc1UVf-VE';result=c.get('/api/video/resolve',params={'url':youtube}).json();assert result['embed'] is None and result['url']=='https://www.youtube.com/watch?v=M7lc1UVf-VE'
    assert c.get('/api/video/search?q=test').status_code==503
    assert c.get('/api/video/search?q=test&provider=peertube&host=evil.test').status_code==400
    pt='https://framatube.org/w/52a10666-3a18-4e73-93da-e8d3c12c305a';result=c.get('/api/video/resolve',params={'url':pt}).json();assert result['embed'].startswith('https://framatube.org/videos/embed/')
    assert 'https://framatube.org' in c.get('/').headers['content-security-policy'] and 'bad.test' not in c.get('/').headers['content-security-policy']
    print('PASS: provider configuration, strict URL handling, no-key fallback, CSP allowlist')
    with patch.dict(os.environ,{'LINKORA_YOUTUBE_API_KEY':'fixture-key'}):
        for response,allowed in [({'embeddable':True,'madeForKids':False,'privacyStatus':'public'},True),({'embeddable':True,'madeForKids':True,'privacyStatus':'public'},False),({'embeddable':True,'privacyStatus':'public'},False),({'embeddable':False,'madeForKids':False,'privacyStatus':'public'},False)]:
            with patch.object(video,'get_json',return_value={'items':[{'id':'M7lc1UVf-VE','status':response}]}):
                r=c.get('/api/video/resolve',params={'url':youtube});assert r.status_code==200 and bool(r.json()['embed'])==allowed
        with patch.object(video,'get_json',return_value={'items':[{'id':{'videoId':'M7lc1UVf-VE'},'snippet':{'title':'Video &amp; music','channelTitle':'Fixture channel'}},{'id':{'videoId':'invalid'}}]}) as f:
            r=c.get('/api/video/search?q=video');assert r.status_code==200 and len(r.json()['videos'])==1 and r.json()['videos'][0]['title']=='Video & music';assert 'fixture-key' not in r.text;assert f.call_args.args[1]['videoEmbeddable']=='true'
        with patch.object(video,'get_json',side_effect=RuntimeError('secret-key')):
            r=c.get('/api/video/search?q=video');assert r.status_code==502 and 'secret-key' not in r.text
    with patch.object(video,'get_json',return_value={'data':[{'uuid':'52a10666-3a18-4e73-93da-e8d3c12c305a','name':'Example','channel':{'displayName':'Channel'},'nsfw':False,'privacy':{'id':1},'files':[{'fileUrl':'https://framatube.org/static/webseed/example.mp4'}]},{'uuid':'62a10666-3a18-4e73-93da-e8d3c12c305a','nsfw':True,'privacy':{'id':1}}]}) as f:
        r=c.get('/api/video/search?q=test&provider=peertube&host=framatube.org');assert r.status_code==200 and len(r.json()['videos'])==1
        assert r.json()['videos'][0]['stream']=='https://framatube.org/static/webseed/example.mp4'
        assert f.call_args.args[1]['isLocal']=='true'
    with patch.object(video,'get_json',return_value={'data':[{'uuid':'52a10666-3a18-4e73-93da-e8d3c12c305a','name':'Example','channel':{},'nsfw':False,'privacy':{'id':1},'files':[{'fileUrl':'https://evil.example/tracking.mp4'}]}]}):
        assert c.get('/api/video/search?q=test&provider=peertube&host=framatube.org').json()['videos'][0]['stream'] is None
    assert c.get('/api/video/playback?host=evil.test&id=52a10666-3a18-4e73-93da-e8d3c12c305a').status_code==400
    with patch.object(video,'get_json',return_value={'privacy':{'id':1},'nsfw':False,'streamingPlaylists':[{'playlistUrl':'https://framatube.org/static/streaming/test.m3u8'}]}):
        resolved=c.get('/api/video/playback?host=framatube.org&id=52a10666-3a18-4e73-93da-e8d3c12c305a')
        assert resolved.status_code==200 and resolved.json()['stream'].endswith('test.m3u8')
    with patch.object(video,'get_json',return_value={'privacy':{'id':1},'nsfw':False,'files':[{'fileUrl':'https://evil.example/test.mp4'}]}):
        assert c.get('/api/video/playback?host=framatube.org&id=52a10666-3a18-4e73-93da-e8d3c12c305a').json()['stream'] is None
    print('PASS: official search response fixtures, API key confidentiality and YouTube embed eligibility')
    room=c.post('/api/meetings',json={'title':'Video QA'}).json();r=room['id'];join(c,host,guest,room)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'test.mp4'
        if shutil.which('ffmpeg'):
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=160x120:d=2','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],check=True)
            data=path.read_bytes();print('Created actual two-second MP4 test clip with ffmpeg')
        else:data=b'\x00\x00\x00\x18ftypisom'+b'\x00'*200;print('ffmpeg absent: using container header fixture only')
    upload=c.post(f'/api/rooms/{r}/files',files={'file':('test.mp4',data)});assert upload.status_code==200;fid=upload.json()['file_id']
    invalid=c.post(f'/api/rooms/{r}/files',files={'file':('fake.mp4',b'<html>no video</html>')}).json()['file_id']
    assert [x['id'] for x in c.get(f'/api/rooms/{r}/videos').json()['videos']]==[fid]
    assert c.post(f'/api/rooms/{r}/watch',json={'file_id':invalid}).status_code==415
    use(c,guest);url=f'/api/rooms/{r}/videos/{fid}/stream';resp=c.get(url);assert resp.content==data and resp.headers['content-type']=='video/mp4'
    resp=c.get(url,headers={'Range':'bytes=0-31'});assert resp.status_code==206 and resp.content==data[:32]
    use(c,outsider);assert c.get(url).status_code==404 and c.get(f'/api/rooms/{r}/watch').status_code==404 and c.post(f'/api/rooms/{r}/watch',json={'file_id':fid}).status_code==404
    print('PASS: actual uploaded video bytes, HTTP range requests, media validation, outsider rejection')
    use(c,host)
    with c.websocket_connect('/ws',headers={'cookie':'linkora_session='+guest}) as ws:
        assert ws.receive_json()['type']=='ready'
        w=c.post(f'/api/rooms/{r}/watch',json={'file_id':fid}).json()['watch'];assert w['version']==1 and not w['playing']
        assert ws.receive_json()=={'type':'watch_changed','room_id':r}
        use(c,guest);p={'session':w['session'],'version':w['version'],'position':1.0,'playing':True};assert c.put(f'/api/rooms/{r}/watch',json=p).status_code==403;assert c.post(f'/api/rooms/{r}/watch/end',json={'session':w['session']}).status_code==403
        assert c.post(f'/api/rooms/{r}/watch',json={'file_id':fid}).status_code==409
        use(c,host);updated=c.put(f'/api/rooms/{r}/watch',json=p).json()['watch'];assert updated['position']==1.0 and updated['playing'] and updated['version']==2;assert ws.receive_json()['type']=='watch_changed'
        assert c.put(f'/api/rooms/{r}/watch',json=p).status_code==409
        use(c,guest);seen=c.get(f'/api/rooms/{r}/watch').json()['watch'];assert seen['version']==2 and seen['server_time']>=seen['updated']
        use(c,host);p.update(version=2,playing=False,position=1.5);paused=c.put(f'/api/rooms/{r}/watch',json=p).json()['watch'];assert not paused['playing'] and paused['position']==1.5;assert ws.receive_json()['type']=='watch_changed'
        assert c.post(f'/api/rooms/{r}/watch/end',json={'session':w['session']}).status_code==200;assert ws.receive_json()['type']=='watch_changed'
        assert c.get(f'/api/rooms/{r}/watch').json()=={'watch':None}
    print('PASS: live watch events, host-only controls, stale revision rejection and end session')
    assert 'static/video.js' in c.get('/').text and 'static/video.js' in c.get('/sw.js').text
    assert c.get('/api/health').json()['version']=='0.8.0'
    print('PASS: PWA assets and release version')
print('Video QA passed (5 groups; provider and browser playback not live-tested)')
