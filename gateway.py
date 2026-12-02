"""Explicitly approved, fixed-destination TCP relay for Linkora TLS traffic.
Outer TLS authenticates the local gateway. Inner TLS must be verified by the
application client against the actual origin hostname; relay cannot decrypt it.
No UDP media relay, transparent routing, or unrestricted proxy is provided.
"""
import argparse, asyncio, hashlib, hmac, json, os, re, secrets, ssl, time
from pathlib import Path

MAX_CONNECTIONS=4
MAX_BYTES=256*1024*1024

def server_context(cert,key):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key);return ctx

def client_context(ca):
    ctx=ssl.create_default_context(cafile=ca);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;return ctx

async def close(writer):
    if writer:
        writer.close()
        try:await asyncio.wait_for(writer.wait_closed(),2)
        except Exception:pass

class Relay:
    def __init__(self,origin_host,origin_port,grants):
        self.host=origin_host;self.port=origin_port;self.grants=Path(grants);self.usage={};self.active={}
    def grant(self,digest):
        try:
            row=json.loads(self.grants.read_text()).get(digest)
            if not isinstance(row,dict) or not isinstance(row.get('expires'),int) or row['expires']<=time.time():return None
            limit=row.get('max_bytes',MAX_BYTES)
            if not isinstance(limit,int) or isinstance(limit,bool) or not 1<=limit<=MAX_BYTES:return None
            return limit
        except (OSError,ValueError,TypeError,AttributeError):return None
    async def handle(self,reader,writer):
        upstream=None;digest=None;accepted=False
        try:
            line=await asyncio.wait_for(reader.readline(),5)
            if not re.fullmatch(rb'[A-Za-z0-9_-]{43}\n',line):return
            digest=hashlib.sha256(line.strip()).hexdigest();limit=self.grant(digest)
            if not limit or self.active.get(digest,0)>=MAX_CONNECTIONS or self.usage.get(digest,0)>=limit:
                writer.write(b'DENIED\n');await writer.drain();return
            self.active[digest]=self.active.get(digest,0)+1;accepted=True
            try:remote,upstream=await asyncio.wait_for(asyncio.open_connection(self.host,self.port),8)
            except (OSError,asyncio.TimeoutError):writer.write(b'UNAVAILABLE\n');await writer.drain();return
            writer.write(b'OK\n');await writer.drain()
            async def pump(src,dst):
                while True:
                    data=await src.read(65536)
                    if not data:return
                    limit=self.grant(digest)
                    if not limit or self.usage.get(digest,0)+len(data)>limit:return
                    self.usage[digest]=self.usage.get(digest,0)+len(data)
                    dst.write(data);await dst.drain()
            async def watch():
                while True:
                    limit=self.grant(digest)
                    if not limit or self.usage.get(digest,0)>=limit:return
                    await asyncio.sleep(1)
            tasks=[asyncio.create_task(pump(reader,upstream)),asyncio.create_task(pump(remote,writer)),asyncio.create_task(watch())]
            try:await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
        except (OSError,ValueError,asyncio.TimeoutError):pass
        finally:
            if accepted:self.active[digest]-=1
            await close(upstream);await close(writer)

class LocalClient:
    def __init__(self,host,port,server_name,context,token):
        self.host=host;self.port=port;self.name=server_name;self.context=context;self.token=token
    async def handle(self,reader,writer):
        tunnel=None
        try:
            remote,tunnel=await asyncio.wait_for(asyncio.open_connection(self.host,self.port,ssl=self.context,server_hostname=self.name),8)
            tunnel.write(self.token.encode()+b'\n');await tunnel.drain()
            if await asyncio.wait_for(remote.readline(),8)!=b'OK\n':return
            async def pump(src,dst):
                while data:=await src.read(65536):dst.write(data);await dst.drain()
            tasks=[asyncio.create_task(pump(reader,tunnel)),asyncio.create_task(pump(remote,writer))]
            try:await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
        except (OSError,asyncio.TimeoutError):pass
        finally:await close(tunnel);await close(writer)

async def run(a):
    if a.mode=='host':
        r=Relay(a.origin_host,a.origin_port,a.grants)
        server=await asyncio.start_server(r.handle,a.bind,a.port,ssl=server_context(a.cert,a.key),ssl_handshake_timeout=8,limit=128)
    else:
        token=os.environ.get('LINKORA_GATEWAY_TOKEN','')
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):raise SystemExit('Set LINKORA_GATEWAY_TOKEN to an approved token')
        c=LocalClient(a.gateway,a.port,a.server_name,client_context(a.ca),token)
        server=await asyncio.start_server(c.handle,'127.0.0.1',a.local_port)
    print('Listening on',', '.join(str(s.getsockname()) for s in server.sockets),flush=True)
    async with server:await server.serve_forever()

def main():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='mode',required=True)
    g=sp.add_parser('grant');g.add_argument('--grants',required=True);g.add_argument('--minutes',type=int,default=60);g.add_argument('--max-bytes',type=int,default=MAX_BYTES)
    h=sp.add_parser('host');h.add_argument('--bind',required=True);h.add_argument('--port',type=int,default=9443);h.add_argument('--origin-host',required=True);h.add_argument('--origin-port',type=int,default=443);h.add_argument('--grants',required=True);h.add_argument('--cert',required=True);h.add_argument('--key',required=True)
    c=sp.add_parser('client');c.add_argument('--gateway',required=True);c.add_argument('--port',type=int,default=9443);c.add_argument('--server-name',required=True);c.add_argument('--ca',required=True);c.add_argument('--local-port',type=int,default=8443)
    a=p.parse_args()
    if a.mode=='grant':
        if not 1<=a.minutes<=1440 or not 1<=a.max_bytes<=MAX_BYTES:p.error('Grant must be limited to 1-1440 minutes and at most 256 MiB')
        path=Path(a.grants);data=json.loads(path.read_text()) if path.exists() else {};token=secrets.token_urlsafe(32);digest=hashlib.sha256(token.encode()).hexdigest();data[digest]={'expires':int(time.time())+a.minutes*60,'max_bytes':a.max_bytes};tmp=path.with_name(path.name+'.tmp');fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,'w') as f:json.dump(data,f)
        os.replace(tmp,path);print('Share privately with approved client:',token);print('Revoke by removing grant:',digest);return
    asyncio.run(run(a))
if __name__=='__main__':main()
