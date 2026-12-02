import asyncio, hashlib, json, os, secrets, ssl, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gateway import Relay,LocalClient,client_context,server_context,close

async def main():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)
        for n in ['gateway','origin']:
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN='+n,'-addext','subjectAltName=DNS:'+n,'-keyout',str(p/(n+'.key')),'-out',str(p/(n+'.crt'))],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        token=secrets.token_urlsafe(32);digest=hashlib.sha256(token.encode()).hexdigest();grants=p/'grants.json';grants.write_text(json.dumps({digest:{'expires':int(time.time())+60,'max_bytes':1000000}}))
        async def echo(r,w):
            try:
                while data:=await r.read(65536):w.write(data);await w.drain()
            finally:await close(w)
        origin=await asyncio.start_server(echo,'127.0.0.1',0,ssl=server_context(p/'origin.crt',p/'origin.key'))
        relay=Relay('127.0.0.1',origin.sockets[0].getsockname()[1],grants)
        gateway=await asyncio.start_server(relay.handle,'127.0.0.1',0,ssl=server_context(p/'gateway.crt',p/'gateway.key'),limit=128)
        client=LocalClient('127.0.0.1',gateway.sockets[0].getsockname()[1],'gateway',client_context(p/'gateway.crt'),token)
        local=await asyncio.start_server(client.handle,'127.0.0.1',0)
        try:
            # Origin TLS is verified independently, over the authenticated TLS gateway.
            r,w=await asyncio.open_connection('127.0.0.1',local.sockets[0].getsockname()[1],ssl=client_context(p/'origin.crt'),server_hostname='origin')
            payload=b'Private Linkora payload\x00'+os.urandom(200000);w.write(payload);await w.drain();assert await asyncio.wait_for(r.readexactly(len(payload)),5)==payload
            assert relay.usage[digest]>len(payload)*2
            print('PASS: authenticated LAN TCP relay, verified nested origin TLS and 200 KB exact round-trip')
            # Wrong token rejected.
            rr,ww=await asyncio.open_connection('127.0.0.1',gateway.sockets[0].getsockname()[1],ssl=client_context(p/'gateway.crt'),server_hostname='gateway');ww.write((secrets.token_urlsafe(32)+'\n').encode());await ww.drain();assert await rr.readline()==b'DENIED\n';await close(ww)
            print('PASS: unauthorized relay token rejected')
            # Revoke active grant and confirm active tunnel closes.
            grants.write_text('{}');assert await asyncio.wait_for(r.read(),4)==b'';await close(w)
            print('PASS: revocation closes active tunnel')
        finally:
            for srv in (local,gateway,origin):srv.close();await srv.wait_closed()
if __name__=='__main__':asyncio.run(main())
