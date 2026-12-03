"""Actual public provider probes, separate from fixture-based unit tests."""
import os
import sys
from urllib.request import Request, urlopen

os.environ['LINKORA_PEERTUBE_HOSTS'] = 'framatube.org'
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import music
import video

tracks = music.fetch_tracks('instrumental', '709fa152')
assert tracks, 'Jamendo test client returned no playable live results'
print(f'LIVE Jamendo: {len(tracks)} tracks; first artist: {tracks[0]["artist"]}')
audio = tracks[0]['audio']
with urlopen(Request(audio, headers={'Range': 'bytes=0-4095'}), timeout=15) as response:
    sample = response.read(4096)
    assert response.status in (200, 206) and len(sample) > 128
print('LIVE Jamendo: received actual audio bytes')

videos = video.pt_search('music', 'framatube.org')
assert videos, 'PeerTube returned no public, safe live search results'
print(f'LIVE PeerTube: {len(videos)} results; first: {videos[0]["title"][:80]}')
stream = next((v['stream'] for v in videos if v['stream']), None)
if stream:
    with urlopen(Request(stream, headers={'Range': 'bytes=0-4095'}), timeout=15) as response:
        sample = response.read(4096)
        assert response.status in (200, 206) and len(sample) > 128
    print('LIVE PeerTube: received actual video bytes')
else:
    print('LIVE PeerTube search passed; no direct file URL in these results. Playback remains unverified.')
