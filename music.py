"""Authorized Jamendo read API adapter. Never extracts JioSaavn audio."""
import asyncio
import json
import os
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from fastapi import HTTPException, Request as WebRequest, Query

API = 'https://api.jamendo.com/v3.0/tracks/'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def valid_url(value, domain):
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 33 for c in value):
        return None
    try:
        p = urlsplit(value)
        h = p.hostname or ''
        if (p.scheme == 'https' and not p.username and not p.password and p.port in (None, 443)
                and (h == domain or h.endswith('.' + domain))):
            return value
    except ValueError:
        pass
    return None

def normalize(data):
    if not isinstance(data, dict) or data.get('headers', {}).get('status') != 'success' or not isinstance(data.get('results'), list):
        raise ValueError('Invalid music provider response')
    tracks = []
    for row in data['results'][:20]:
        if not isinstance(row, dict):
            continue
        source = valid_url(row.get('shareurl'), 'jamendo.com')
        stream = valid_url(row.get('audio'), 'jamendo.com')
        track_id = str(row.get('id', ''))
        if not source or not stream or not re.fullmatch(r'[0-9]{1,18}', track_id):
            continue
        license_url = valid_url(row.get('license_ccurl'), 'creativecommons.org')
        tracks.append({'id':track_id, 'title':str(row.get('name') or '')[:180],
                       'artist':str(row.get('artist_name') or '')[:180],
                       'source':source, 'audio':stream, 'license':license_url})
    return tracks

def fetch_tracks(q, client_id):
    params = urlencode({'client_id':client_id,'format':'json','limit':20,'search':q,'type':'single albumtrack','audioformat':'mp32'})
    request = Request(API + '?' + params, headers={'Accept':'application/json','User-Agent':'Linkora-Music/0.5'})
    with build_opener(NoRedirect()).open(request, timeout=7) as r:
        data = r.read(512 * 1024 + 1)
    if len(data) > 512 * 1024:
        raise ValueError('Music response too large')
    return normalize(json.loads(data))

def install(s):
    @s.app.get('/api/music/config')
    async def config(req:WebRequest):
        s.user(req)
        return {'jamendo_enabled':bool(os.environ.get('LINKORA_JAMENDO_CLIENT_ID','').strip()),
                'jiosaavn':'official_links_only'}

    @s.app.get('/api/music/search')
    async def search(req:WebRequest, q:str=Query(min_length=1,max_length=100)):
        u = s.user(req)
        q = q.strip()
        if not q:
            raise HTTPException(400,'Enter a song, artist or genre')
        client_id = os.environ.get('LINKORA_JAMENDO_CLIENT_ID','').strip()
        if not client_id:
            raise HTTPException(503,'Jamendo is not configured. The operator must register a free non-commercial client ID.')
        s.rate(('music',u['id']),12,60)
        s.rate(('music','global'),60,60)
        try:
            tracks = await asyncio.to_thread(fetch_tracks,q,client_id)
        except Exception:
            raise HTTPException(502,'Music provider unavailable. Try again later.') from None
        return {'provider':'Jamendo','tracks':tracks}
