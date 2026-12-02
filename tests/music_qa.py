"""Music API integration with explicit provider fixtures; does not claim live streaming."""
import os, sys, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-music-')
os.environ.pop('LINKORA_JAMENDO_CLIENT_ID',None)
from fastapi.testclient import TestClient
import server, music

sample={'headers':{'status':'success'},'results':[
    {'id':'123','name':'Fixture track','artist_name':'Fixture artist','audio':'https://mp3d.jamendo.com/audio/test.mp3','shareurl':'https://www.jamendo.com/track/123/test','license_ccurl':'https://creativecommons.org/licenses/by/4.0/'},
    {'id':'456','name':'Invalid external URL','artist_name':'Other','audio':'https://jamendo.com.evil.test/audio','shareurl':'https://www.jamendo.com/track/456'},
    {'id':'789','audio':'https://mp3d.jamendo.com/test','shareurl':'javascript:alert(1)'}]}
with TestClient(server.app) as c:
    assert c.get('/api/music/config').status_code==401
    assert c.get('/api/music/search?q=music').status_code==401
    assert c.post('/api/register',json={'username':'musicuser','display':'Music user','password':'long-test-password'}).status_code==200
    assert c.get('/api/music/config').json()=={'jamendo_enabled':False,'jiosaavn':'official_links_only'}
    assert c.get('/api/music/search?q=music').status_code==503
    assert c.get('/api/music/search?q=%20').status_code==400
    assert c.get('/api/music/search',params={'q':'x'*101}).status_code==422
    print('PASS: authentication, disabled provider and search bounds')
    assert music.valid_url('https://jamendo.com.evil.test/audio','jamendo.com') is None
    assert music.valid_url('https://jamendo.com@evil.test/audio','jamendo.com') is None
    assert music.valid_url('http://jamendo.com/track','jamendo.com') is None
    assert music.valid_url('https://jamendo.com:444/track','jamendo.com') is None
    normalized=music.normalize(sample)
    assert len(normalized)==1 and normalized[0]['license'].endswith('/4.0/')
    print('PASS: provider attribution and URL filtering')
    with patch.dict(os.environ,{'LINKORA_JAMENDO_CLIENT_ID':'fixture-not-a-real-key'}):
        assert c.get('/api/music/config').json()['jamendo_enabled'] is True
        with patch.object(music,'fetch_tracks',return_value=normalized) as fetch:
            r=c.get('/api/music/search',params={'q':'Hindi & Marathi'})
            assert r.status_code==200 and r.json()['tracks']==normalized
            fetch.assert_called_once_with('Hindi & Marathi','fixture-not-a-real-key')
            assert 'fixture-not-a-real-key' not in r.text
        with patch.object(music,'fetch_tracks',side_effect=RuntimeError('provider unavailable secret')):
            r=c.get('/api/music/search?q=rock');assert r.status_code==502 and 'secret' not in r.text
        with patch.object(music,'fetch_tracks',return_value=[]) as fetch:
            for _ in range(10):assert c.get('/api/music/search?q=rock').status_code==200
            assert c.get('/api/music/search?q=rock').status_code==429
        print('PASS: authenticated search adapter, provider failure and rate limit (fixtures)')
    m=c.post('/api/meetings',json={'title':'Music test'}).json()
    link='https://www.jiosaavn.com/song/example/example-id'
    msg=c.post(f"/api/rooms/{m['id']}/messages",json={'body':link,'client_id':'music-link-test-001'})
    assert msg.status_code==200 and msg.json()['body']==link
    assert c.get(f"/api/rooms/{m['id']}/messages").json()[0]['body']==link
    assert 'static/music.js' in c.get('/').text
    assert 'static/music.js' in c.get('/sw.js').text
    assert 'https://*.jamendo.com' in c.get('/').headers['content-security-policy']
    print('PASS: real message persistence and static music integration')
print('Music QA passed (4 groups; upstream and browser playback not verified)')
