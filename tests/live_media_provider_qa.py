"""Actual public provider probes, separate from fixture-based unit tests."""
import os
import sys
from urllib.request import Request, urlopen

os.environ['LINKORA_PEERTUBE_HOSTS'] = 'framatube.org'
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import music
import video

failed = []
try:
    tracks = music.fetch_tracks('instrumental', '709fa152')
    assert tracks, 'Jamendo test client returned no playable live results'
    print(f'LIVE Jamendo: {len(tracks)} tracks; first artist: {tracks[0]["artist"]}', flush=True)
    with urlopen(Request(tracks[0]['audio'], headers={'Range': 'bytes=0-4095'}), timeout=15) as response:
        sample = response.read(4096)
        assert response.status in (200, 206) and len(sample) > 128
    print('LIVE Jamendo: received actual audio bytes', flush=True)
except Exception as e:
    failed.append('Jamendo')
    print(f'BLOCKED Jamendo: {type(e).__name__}: {e}', flush=True)

try:
    videos = video.pt_search('music', 'framatube.org')
    assert videos, 'PeerTube returned no public, safe live search results'
    print(f'LIVE PeerTube: {len(videos)} results; first: {videos[0]["title"][:80]}', flush=True)
    stream = next((v['stream'] for v in videos if v['stream']), None)
    if not stream:
        from urllib.parse import urlsplit
        for entry in videos[:5]:
            detail = video.get_json(f'https://framatube.org/api/v1/videos/{entry["id"]}', {})
            stream = video.pt_stream(detail, 'framatube.org')
            sources = [v.get('fileUrl') for v in detail.get('files') or []]
            sources += [v.get('playlistUrl') for v in detail.get('streamingPlaylists') or []]
            hosts = sorted({urlsplit(v).hostname for v in sources if isinstance(v, str) and urlsplit(v).hostname})
            print(f'LIVE PeerTube detail: {len(sources)} sources, origin hosts: {hosts}', flush=True)
            if stream:
                break
    if stream:
        with urlopen(Request(stream, headers={'Range': 'bytes=0-4095'}), timeout=15) as response:
            sample = response.read(4096)
            assert response.status in (200, 206) and len(sample) > 128
        print('LIVE PeerTube: received actual video bytes', flush=True)
    else:
        print('LIVE PeerTube search passed; direct video stream not returned. Playback unverified.', flush=True)
except Exception as e:
    failed.append('PeerTube')
    print(f'BLOCKED PeerTube: {type(e).__name__}: {e}', flush=True)

if failed:
    raise SystemExit('Provider probes blocked: ' + ', '.join(failed))
