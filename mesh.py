"""Explicitly configured, TLS-linked store-and-forward mesh for small messages/files.
Endpoint pairs manually exchange a random 256-bit key out of band. Relays never
receive that key. This is a development transport, not an audited E2EE protocol.
"""
import argparse, base64, hashlib, hmac, json, re, secrets, sqlite3, ssl, time, urllib.request, threading
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAX_PAYLOAD = 64 * 1024
MAX_WIRE = 100 * 1024
MAX_ITEMS = 256
MAX_HOPS = 8
MAX_AGE = 86400
ID = re.compile(r'^[a-f0-9]{32}$')

def b64(x): return base64.b64encode(x).decode('ascii')
def unb64(x): return base64.b64decode(x, validate=True)
def canonical(x): return json.dumps(x, sort_keys=True, separators=(',', ':')).encode()
def key(raw):
    k = unb64(raw)
    if len(k) != 32: raise ValueError('Expected a random 32-byte key')
    return k

def validate(e, now=None):
    now = int(time.time()) if now is None else now
    if not isinstance(e, dict) or set(e) != {'header','nonce','cipher','hops'}: raise ValueError('Invalid envelope')
    h=e['header']
    if not isinstance(h,dict) or set(h) != {'id','from','to','kind','expires','limit'}: raise ValueError('Invalid header')
    if any(not isinstance(h[k],str) or not ID.fullmatch(h[k]) for k in ('id','from','to')) or h['from']==h['to']: raise ValueError('Invalid identity')
    if h['kind'] not in ('text','file','ack') or type(h['expires']) is not int or not now < h['expires'] <= now+MAX_AGE: raise ValueError('Invalid expiry or kind')
    if type(h['limit']) is not int or not 1 <= h['limit'] <= MAX_HOPS or type(e['hops']) is not int or not 0 <= e['hops'] <= h['limit']: raise ValueError('Invalid hop count')
    if len(unb64(e['nonce']))!=12 or not 16 <= len(unb64(e['cipher'])) <= MAX_PAYLOAD+16: raise ValueError('Invalid ciphertext size')
    return h

class Node:
    def __init__(self, db, cfg):
        self.db=Path(db); self.id=cfg['id']; self.keys={i:key(k) for i,k in cfg.get('keys',{}).items()}; self.peers=cfg.get('peers',[]); self.relay=cfg.get('relay',False) is True
        if not ID.fullmatch(self.id) or any(not ID.fullmatch(i) for i in self.keys): raise ValueError('Invalid node ID')
        for p in self.peers:
            if not p['url'].startswith('https://') or len(p['token'])<32: raise ValueError('TLS and high-entropy link tokens required')
        with self.conn() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS packets(id TEXT PRIMARY KEY,wire TEXT NOT NULL,expires INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY,sender TEXT NOT NULL,kind TEXT NOT NULL,data BLOB NOT NULL); CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,sender TEXT NOT NULL);''')
    @contextmanager
    def conn(self):
        with closing(sqlite3.connect(self.db,timeout=8)) as c:
            with c: yield c
    def make(self,to,kind,data,age=3600,limit=MAX_HOPS):
        if to not in self.keys or len(data)>MAX_PAYLOAD or not 1<=age<=MAX_AGE: raise ValueError('Unknown recipient or invalid payload/expiry')
        h={'id':secrets.token_hex(16),'from':self.id,'to':to,'kind':kind,'expires':int(time.time())+age,'limit':limit}
        n=secrets.token_bytes(12); e={'header':h,'nonce':b64(n),'cipher':b64(AESGCM(self.keys[to]).encrypt(n,data,canonical(h))),'hops':0}; validate(e);return e
    def put(self,e,originated=False):
        h=validate(e); ident=h['id']; local=h['to']==self.id
        if originated and (h['from']!=self.id or e['hops']!=0): raise ValueError('Invalid local origin')
        if not originated and h['from']==self.id:return 'own-packet'
        if not originated and not local and not self.relay: return 'not-relaying' 
        if not local and e['hops']>=h['limit']: return 'hop-limit'
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE'); c.execute('DELETE FROM packets WHERE expires<=?',(int(time.time()),))
            old=c.execute('SELECT wire FROM packets WHERE id=?',(ident,)).fetchone()
            if old:
                # Reject collisions with different authenticated contents; only permit shorter routes.
                prev=json.loads(old[0]); a=dict(prev); b=dict(e); a.pop('hops'); b.pop('hops')
                if a!=b: raise ValueError('Conflicting packet ID')
                if e['hops']<prev['hops']: c.execute('UPDATE packets SET wire=? WHERE id=?',(canonical(e).decode(),ident))
                return 'duplicate'
            if c.execute('SELECT COUNT(*) FROM packets').fetchone()[0]>=MAX_ITEMS: return 'full'
            if local:
                if h['from'] not in self.keys: return 'unknown-sender'
                try: data=AESGCM(self.keys[h['from']]).decrypt(unb64(e['nonce']),unb64(e['cipher']),canonical(h))
                except Exception: raise ValueError('Authentication failed') from None
                if h['kind']=='ack':
                    target=data.decode('ascii')
                    if not ID.fullmatch(target): raise ValueError('Invalid receipt')
                    orig=c.execute('SELECT wire FROM packets WHERE id=?',(target,)).fetchone()
                    if orig:
                        original=json.loads(orig[0])['header']
                        if original['from']==self.id and original['to']==h['from']: c.execute('INSERT OR IGNORE INTO receipts VALUES(?,?)',(target,h['from']))
                else:
                    if c.execute('SELECT COUNT(*) FROM inbox').fetchone()[0]>=MAX_ITEMS: return 'inbox-full'
                    # Receipt created atomically with inbox write. Limit total queue to bounded size.
                    if c.execute('SELECT COUNT(*) FROM packets').fetchone()[0]>=MAX_ITEMS-1: return 'full'
                    if c.execute('INSERT OR IGNORE INTO inbox VALUES(?,?,?,?)',(ident,h['from'],h['kind'],data)).rowcount:
                        ack=self.make(h['from'],'ack',ident.encode(),age=min(MAX_AGE,max(1,h['expires']-int(time.time()))),limit=h['limit']);c.execute('INSERT INTO packets VALUES(?,?,?)',(ack['header']['id'],canonical(ack).decode(),ack['header']['expires']))
            c.execute('INSERT INTO packets VALUES(?,?,?)',(ident,canonical(e).decode(),h['expires']))
        return 'stored'
    def send(self,to,kind,data):
        e=self.make(to,kind,data)
        if self.put(e,originated=True)!='stored': raise RuntimeError('Queue unavailable')
        return e['header']['id']
    def sync(self):
        results=[]
        with self.conn() as c: rows=[json.loads(r[0]) for r in c.execute('SELECT wire FROM packets WHERE expires>?',(int(time.time()),))]
        for p in self.peers:
            ctx=ssl.create_default_context(cafile=p['ca']);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ctx))
            for e in rows:
                if e['header']['to']==self.id or e['hops']>=e['header']['limit']:continue
                outgoing=dict(e,hops=e['hops']+1)
                req=urllib.request.Request(p['url'].rstrip('/')+'/packet',data=canonical(outgoing),headers={'Authorization':'Bearer '+p['token'],'Content-Type':'application/json'},method='POST')
                try:
                    with opener.open(req,timeout=3) as res: results.append((e['header']['id'],json.loads(res.read(1024))['status']))
                except (OSError,ValueError): results.append((e['header']['id'],'unreachable'))
        return results
    def inbox(self):
        with self.conn() as c:return [{'id':i,'from':s,'kind':k,'data':b64(d)} for i,s,k,d in c.execute('SELECT * FROM inbox')]
    def receipts(self):
        with self.conn() as c:return [r[0] for r in c.execute('SELECT id FROM receipts')]

def serve(node,host,port,cert,keyfile):
    tokens=[p['token'] for p in node.peers]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,code,data):
            raw=canonical(data);self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            self.connection.settimeout(5)
            if self.path!='/packet':return self.reply(404,{'error':'unknown route'})
            auth=self.headers.get('Authorization','');allowed=any(hmac.compare_digest(auth,'Bearer '+t) for t in tokens)
            if not allowed:return self.reply(403,{'error':'link not authorized'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=MAX_WIRE: return self.reply(413,{'error':'packet too large'})
                e=json.loads(self.rfile.read(n));validate(e)
                if e['hops']<1:raise ValueError('Invalid inbound hop')
                status=node.put(e);self.reply(200,{'status':status})
            except (ValueError,TypeError,KeyError,UnicodeError):self.reply(400,{'error':'invalid packet'})
    server=ThreadingHTTPServer((host,port),Handler);ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,keyfile);server.socket=ctx.wrap_socket(server.socket,server_side=True);return server

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',default='mesh.json');p.add_argument('--db',default='mesh.sqlite3');sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('identity');sub.add_parser('key');sub.add_parser('sync');sub.add_parser('inbox');sub.add_parser('receipts');de=sub.add_parser('delete');de.add_argument('id');sv=sub.add_parser('serve');sv.add_argument('--sync-interval',type=int,default=0,help='Opt-in background forwarding interval in seconds; 0 disables it');sv.add_argument('--host',default='127.0.0.1');sv.add_argument('--port',type=int,default=9444);sv.add_argument('--cert',required=True);sv.add_argument('--tls-key',required=True)
    se=sub.add_parser('send');se.add_argument('to');g=se.add_mutually_exclusive_group(required=True);g.add_argument('--text');g.add_argument('--file',type=Path)
    a=p.parse_args()
    if a.cmd=='identity':print(secrets.token_hex(16));return
    if a.cmd=='key':print(b64(secrets.token_bytes(32)));return
    node=Node(a.db,json.loads(Path(a.config).read_text()))
    if a.cmd=='serve':
        if a.sync_interval and not 5<=a.sync_interval<=3600:p.error('sync interval must be 0 or 5-3600 seconds')
        if a.sync_interval:
            def cycle():
                while True:
                    try:node.sync()
                    except (ValueError,OSError,sqlite3.Error) as exc:print('Mesh sync failed:',type(exc).__name__,flush=True)
                    time.sleep(a.sync_interval)
            threading.Thread(target=cycle,daemon=True).start()
        serve(node,a.host,a.port,a.cert,a.tls_key).serve_forever()
    elif a.cmd=='send':print(node.send(a.to,'file' if a.file else 'text',a.file.read_bytes() if a.file else a.text.encode()))
    elif a.cmd=='sync':print(json.dumps(node.sync()))
    elif a.cmd=='inbox':print(json.dumps(node.inbox()))
    elif a.cmd=='receipts':print(json.dumps(node.receipts()))
    elif a.cmd=='delete':
        with node.conn() as c:print(c.execute('DELETE FROM inbox WHERE id=?',(a.id,)).rowcount)
if __name__=='__main__':main()
