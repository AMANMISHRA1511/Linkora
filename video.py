"""Official video discovery and room-authorized watch sessions. No media extraction."""
import asyncio, html, json, os, re, time
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, build_opener
from fastapi import HTTPException, Request as WebRequest, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from music import NoRedirect

YT_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
PT_ID = re.compile(r'^(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[A-Za-z0-9]{22})$')
HOST = re.compile(r'^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$')
YT_API = 'https://www.googleapis.com/youtube/v3/'
VIDEO_TYPES = {'.mp4':'video/mp4','.webm':'video/webm','.ogv':'video/ogg','.m4v':'video/mp4'}
WATCH_TTL = 4*3600


def peers():
    # Trusted, operator-configured public instance hostnames only. No user-supplied fetch targets.
    return sorted({h.strip().lower() for h in os.getenv('LINKORA_PEERTUBE_HOSTS','').split(',')
                   if HOST.fullmatch(h.strip().lower()) and not h.strip().lower().endswith(('.local','.internal','.localhost','.test'))})[:10]


def parse_link(value):
    if not isinstance(value,str) or len(value)>2048 or any(ord(c)<33 or c=='\\' for c in value):
        raise ValueError('Use an official HTTPS video link')
    try:
        u=urlsplit(value); h=u.hostname; port=u.port
        if u.scheme!='https' or u.username or u.password or port not in (None,443): raise ValueError()
        parts=u.path.strip('/').split('/')
        if h in ('youtube.com','www.youtube.com','m.youtube.com','www.youtube-nocookie.com','youtu.be'):
            if h=='youtu.be' and len(parts)==1: ident=parts[0]
            elif u.path=='/watch': ident=parse_qs(u.query).get('v',[''])[0]
            elif len(parts)==2 and parts[0] in ('shorts','embed','live'): ident=parts[1]
            else: raise ValueError()
            if not YT_ID.fullmatch(ident): raise ValueError()
            return {'provider':'YouTube','id':ident,'url':'https://www.youtube.com/watch?v='+ident}
        if h in peers():
            ident=parts[-1]
            if (len(parts)==2 and parts[0]=='w') or (len(parts)==3 and parts[:2] in (['videos','watch'],['videos','embed'])):
                if PT_ID.fullmatch(ident):
                    return {'provider':'PeerTube','id':ident,'host':h,'url':f'https://{h}/w/{ident}'}
    except (ValueError,TypeError): pass
    raise ValueError('Unsupported video link or unconfigured PeerTube instance')


def get_json(base, params):
    request=Request(base+'?'+urlencode(params),headers={'Accept':'application/json','User-Agent':'Linkora-Video/0.6'})
    with build_opener(NoRedirect()).open(request,timeout=7) as r:
        data=r.read(1024*1024+1)
    if len(data)>1024*1024: raise ValueError('Provider response too large')
    return json.loads(data)


def yt_search(q,key):
    payload=get_json(YT_API+'search',{'key':key,'part':'snippet','type':'video','maxResults':12,
                 'videoEmbeddable':'true','videoSyndicated':'true','safeSearch':'moderate','q':q})
    rows=[]
    for item in payload['items'][:12]:
        ident=item.get('id',{}).get('videoId',''); sn=item.get('snippet',{})
        if not isinstance(ident,str) or not YT_ID.fullmatch(ident): continue
        rows.append({'provider':'YouTube','id':ident,'url':'https://www.youtube.com/watch?v='+ident,
                     'title':html.unescape(str(sn.get('title',''))),'channel':html.unescape(str(sn.get('channelTitle','')))})
    return rows


def yt_status(ident,key):
    payload=get_json(YT_API+'videos',{'key':key,'part':'id,status','id':ident})
    item=next((x for x in payload['items'] if x.get('id')==ident),{})
    status=item.get('status',{})
    # Do not embed MFK or unknown-status videos in this general-audience development app.
    return status.get('embeddable') is True and status.get('madeForKids') is False and status.get('privacyStatus')=='public'


def pt_search(q,host):
    if host not in peers(): raise ValueError('Unknown PeerTube instance')
    payload=get_json(f'https://{host}/api/v1/search/videos',{'search':q,'count':12,'nsfw':'false','isLocal':'true'})
    rows=[]
    for item in payload['data'][:12]:
        ident=item.get('uuid','')
        if not isinstance(ident,str) or not PT_ID.fullmatch(ident) or item.get('nsfw') is not False: continue
        privacy=item.get('privacy')
        if (privacy.get('id') if isinstance(privacy,dict) else privacy)!=1: continue
        stream=pt_stream(item,host)
        rows.append({'provider':'PeerTube','id':ident,'url':f'https://{host}/w/{ident}',
                     'title':str(item.get('name','')),'channel':str((item.get('channel') or {}).get('displayName','')),
                     'stream':stream})
    return rows


def pt_stream(item,host):
    # A federated video may advertise third-party media hosts. Only allow
    # first-party HTTPS URLs from the configured instance to reach clients.
    candidates=[file.get('fileUrl') for file in item.get('files') or [] if isinstance(file,dict)]
    candidates += [entry.get('playlistUrl') for entry in item.get('streamingPlaylists') or [] if isinstance(entry,dict)]
    for candidate in candidates:
        try:
            p=urlsplit(candidate or '')
            if p.scheme=='https' and p.hostname==host and not p.username and not p.password and p.port in (None,443):
                return candidate
        except ValueError: continue
    return None


class WatchStart(BaseModel):
    file_id:str=Field(pattern=r'^[0-9a-f]{32}$')

class WatchUpdate(BaseModel):
    session:str=Field(pattern=r'^[0-9a-f]{32}$')
    version:int=Field(ge=1)
    position:float=Field(ge=0,le=86400,allow_inf_nan=False)
    playing:bool

class WatchEnd(BaseModel):
    session:str=Field(pattern=r'^[0-9a-f]{32}$')


def video_type(path,name):
    typ=VIDEO_TYPES.get(Path(name).suffix.lower())
    if not typ: return None
    try:
        with path.open('rb') as f: head=f.read(16)
    except OSError: return None
    if typ=='video/mp4' and head[4:8]==b'ftyp':return typ
    if typ=='video/webm' and head.startswith(b'\x1a\x45\xdf\xa3'):return typ
    if typ=='video/ogg' and head.startswith(b'OggS'):return typ
    return None


def install(s):
    app=s.app
    with s.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS watch_sessions(room TEXT PRIMARY KEY REFERENCES rooms(id) ON DELETE CASCADE,
            session TEXT UNIQUE NOT NULL, host TEXT NOT NULL REFERENCES users(id), file_id TEXT NOT NULL REFERENCES files(id),
            position REAL NOT NULL, playing INTEGER NOT NULL, updated REAL NOT NULL, version INTEGER NOT NULL, expires REAL NOT NULL)''')

    @app.get('/api/video/config')
    def config(req:WebRequest):
        s.user(req)
        return {'youtube_search':bool(os.getenv('LINKORA_YOUTUBE_API_KEY','').strip()),'peertube_hosts':peers()}

    @app.get('/api/video/search')
    async def search(req:WebRequest,q:str=Query(min_length=1,max_length=100),provider:str='youtube',host:str=''):
        u=s.user(req); q=q.strip()
        if not q: raise HTTPException(400,'Enter a video search')
        if provider not in ('youtube','peertube'): raise HTTPException(400,'Unknown provider')
        key=os.getenv('LINKORA_YOUTUBE_API_KEY','').strip()
        if provider=='youtube' and not key: raise HTTPException(503,'YouTube search requires a configured free Data API key')
        if provider=='peertube' and host not in peers(): raise HTTPException(400,'Select an approved PeerTube instance')
        s.rate(('video-search',u['id']),10,60); s.rate(('video-search','global',provider),30,60)
        try: rows=await asyncio.to_thread(yt_search,q,key) if provider=='youtube' else await asyncio.to_thread(pt_search,q,host)
        except Exception: raise HTTPException(502,'Video provider unavailable') from None
        return {'videos':rows}

    @app.get('/api/video/playback')
    async def playback(req:WebRequest,host:str,id:str):
        u=s.user(req)
        if host not in peers() or not PT_ID.fullmatch(id): raise HTTPException(400,'Invalid PeerTube video')
        s.rate(('video-playback',u['id']),20,60)
        try:
            item=await asyncio.to_thread(get_json,f'https://{host}/api/v1/videos/{id}',{})
            privacy=item.get('privacy')
            if (privacy.get('id') if isinstance(privacy,dict) else privacy)!=1 or item.get('nsfw') is not False:
                raise HTTPException(404,'Video is unavailable')
            return {'stream':pt_stream(item,host),'url':f'https://{host}/w/{id}'}
        except HTTPException: raise
        except Exception: raise HTTPException(502,'PeerTube playback unavailable') from None

    @app.get('/api/video/resolve')
    async def resolve(req:WebRequest,url:str=Query(min_length=1,max_length=2048)):
        u=s.user(req)
        try: result=parse_link(url)
        except ValueError as e: raise HTTPException(400,str(e)) from None
        result['embed']=None
        if result['provider']=='YouTube':
            key=os.getenv('LINKORA_YOUTUBE_API_KEY','').strip()
            if not key:
                result['reason']='Official link available. Configure the Data API key to verify eligibility for embedding.'
                return result
            s.rate(('video-resolve',u['id']),20,60); s.rate(('video-resolve','global'),60,60)
            try: allowed=await asyncio.to_thread(yt_status,result['id'],key)
            except Exception: allowed=False
            if allowed: result['embed']='https://www.youtube-nocookie.com/embed/'+result['id']+'?autoplay=0&playsinline=1'
            else: result['reason']='Embedded playback unavailable or eligibility could not be verified. Open the official site.'
        else:
            result['embed']=f"https://{result['host']}/videos/embed/{result['id']}?autoplay=0&p2p=0"
        return result

    def file_row(c,r,fid):
        row=c.execute('SELECT * FROM files WHERE room_id=? AND id=?',(r,fid)).fetchone()
        if not row: raise HTTPException(404,'Video not found in this room')
        typ=video_type(s.BLOBS/fid,row['name'])
        if not typ: raise HTTPException(415,'Only supported unencrypted MP4, WebM or Ogg video files can be streamed')
        return row,typ

    def current(c,r):
        return c.execute('SELECT w.*,f.name FROM watch_sessions w JOIN files f ON f.id=w.file_id WHERE w.room=? AND w.expires>?',(r,time.time())).fetchone()

    def snapshot(row):
        if not row:return None
        return {**dict(row),'playing':bool(row['playing']),'server_time':time.time()}

    @app.get('/api/rooms/{r}/videos')
    def room_videos(req:WebRequest,r:str):
        u=s.user(req)['id']
        with s.db() as c:
            s.require_member(c,r,u)
            rows=c.execute('SELECT id,name,size FROM files WHERE room_id=? ORDER BY created DESC LIMIT 200',(r,)).fetchall()
            return {'videos':[dict(f) for f in rows if video_type(s.BLOBS/f['id'],f['name'])]}

    @app.get('/api/rooms/{r}/videos/{fid}/stream')
    def stream(req:WebRequest,r:str,fid:str):
        u=s.user(req)['id']
        with s.db() as c:
            s.require_member(c,r,u); row,typ=file_row(c,r,fid)
        return FileResponse(s.BLOBS/fid,media_type=typ,headers={'Cache-Control':'no-store','X-Content-SHA256':row['sha256']})

    @app.get('/api/rooms/{r}/watch')
    def get_watch(req:WebRequest,r:str):
        u=s.user(req)['id']
        with s.db() as c:s.require_member(c,r,u); return {'watch':snapshot(current(c,r))}

    @app.post('/api/rooms/{r}/watch')
    async def start(req:WebRequest,r:str,p:WatchStart):
        u=s.user(req)['id']; s.rate(('watch-start',u),12,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);file_row(c,r,p.file_id)
            if current(c,r):raise HTTPException(409,'A watch session is already active')
            t=time.time();c.execute('DELETE FROM watch_sessions WHERE room=?',(r,))
            c.execute('INSERT INTO watch_sessions VALUES(?,?,?,?,0,0,?,1,?)',(r,s.uid(),u,p.file_id,t,t+WATCH_TTL)); row=snapshot(current(c,r))
        await s.notify(s.member_ids(r),{'type':'watch_changed','room_id':r});return {'watch':row}

    @app.put('/api/rooms/{r}/watch')
    async def update(req:WebRequest,r:str,p:WatchUpdate):
        u=s.user(req)['id'];s.rate(('watch-update',u),60,60)
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');s.require_member(c,r,u);old=current(c,r)
            if not old or old['session']!=p.session:raise HTTPException(409,'Watch session changed')
            if old['host']!=u:raise HTTPException(403,'Only the watch host controls shared playback')
            if old['version']!=p.version:raise HTTPException(409,'Playback changed on another device; refresh')
            t=time.time();c.execute('UPDATE watch_sessions SET position=?,playing=?,updated=?,version=version+1,expires=? WHERE room=?',(p.position,int(p.playing),t,t+WATCH_TTL,r));row=snapshot(current(c,r))
        await s.notify(s.member_ids(r),{'type':'watch_changed','room_id':r});return {'watch':row}

    @app.post('/api/rooms/{r}/watch/end')
    async def end(req:WebRequest,r:str,p:WatchEnd):
        u=s.user(req)['id']
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');room=s.require_member(c,r,u);old=current(c,r)
            if not old or old['session']!=p.session:raise HTTPException(409,'Watch session changed')
            if u not in (old['host'],room['owner']):raise HTTPException(403,'Only the watch host or room owner can end the session')
            c.execute('DELETE FROM watch_sessions WHERE room=?',(r,))
        await s.notify(s.member_ids(r),{'type':'watch_changed','room_id':r});return {'watch':None}
