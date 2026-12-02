import sys, tempfile, subprocess, threading, secrets, json, ssl, urllib.request, urllib.error, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mesh import Node, serve, b64, canonical

def main():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp); cert=d/'cert.pem'; key=d/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),'-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        import socket
        def free():
            with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
        ports=[free() for _ in range(3)]; ids=[secrets.token_hex(16) for _ in range(3)]; ab=secrets.token_urlsafe(32);bc=secrets.token_urlsafe(32);shared=b64(secrets.token_bytes(32))
        def peer(i,t):return {'url':f'https://localhost:{ports[i]}','ca':str(cert),'token':t}
        configs=[{'id':ids[0],'keys':{ids[2]:shared},'peers':[peer(1,ab)]},{'id':ids[1],'relay':True,'peers':[peer(0,ab),peer(2,bc)]},{'id':ids[2],'keys':{ids[0]:shared},'peers':[peer(1,bc)]}]
        nodes=[Node(d/f'{i}.db',cfg) for i,cfg in enumerate(configs)];servers=[serve(n,'127.0.0.1',port,str(cert),str(key)) for n,port in zip(nodes,ports)];threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in servers]
        for t in threads:t.start()
        a,b,c=nodes
        try:
            data=b'Private message across two hops';mid=a.send(c.id,'text',data);a.sync();assert c.inbox()==[];assert b.inbox()==[];assert data not in (d/'1.db').read_bytes();
            # restart the relay with same database while recipient is disconnected
            servers[1].shutdown();servers[1].server_close();threads[1].join();b=Node(d/'1.db',configs[1]);servers[1]=serve(b,'127.0.0.1',ports[1],str(cert),str(key));threads[1]=threading.Thread(target=servers[1].serve_forever,daemon=True);threads[1].start()
            b.sync();assert c.inbox()[0]['data']==b64(data);assert a.receipts()==[];c.sync();b.sync();assert mid in a.receipts();print('PASS: actual three-node HTTPS delivery, relay restart, opaque relay, authenticated return receipt')
            a.sync();b.sync();c.sync();b.sync();assert len(c.inbox())==1;print('PASS: duplicate deliveries suppressed')
            file=secrets.token_bytes(60000);fid=a.send(c.id,'file',file);a.sync();b.sync();assert any(r['id']==fid and r['data']==b64(file) for r in c.inbox());print('PASS: binary file round trip through intermediate peer')
            e=a.make(c.id,'text',b'limited',limit=1);a.put(e,originated=True);a.sync();b.sync();assert not any(r['id']==e['header']['id'] for r in c.inbox());print('PASS: relay enforces hop limit')
            tamper=a.make(c.id,'text',b'tampered');tamper['header']['kind']='file';
            try:c.put(tamper);raise AssertionError('tamper accepted')
            except ValueError:pass
            expired=a.make(c.id,'text',b'old');expired['header']['expires']=int(time.time())-1
            try:b.put(expired);raise AssertionError('expired accepted')
            except ValueError:pass
            req=urllib.request.Request(f'https://localhost:{ports[1]}/packet',data=canonical(a.make(c.id,'text',b'no permission')),headers={'Authorization':'Bearer wrong'},method='POST')
            try:urllib.request.urlopen(req,context=ssl.create_default_context(cafile=str(cert)));raise AssertionError('unauthorized accepted')
            except urllib.error.HTTPError as exc:assert exc.code==403
            disabled=Node(d/'disabled.db',dict(configs[1],relay=False));assert disabled.put(a.make(c.id,'text',b'not permitted'))=='not-relaying';print('PASS: tampering, expiration, unauthorized links and nonconsenting relay rejected')
        finally:
            for s in servers:s.shutdown();s.server_close()
if __name__=='__main__':main()
