import os, sys, tempfile, base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-device-')
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
import server

def key():return base64.urlsafe_b64encode(ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)).decode().rstrip('=')
with TestClient(server.app) as c:
    def signup(n):
        a=c.post('/api/register',json={'username':n,'display':n,'password':'test-long-password'});assert a.status_code==200,a.text;return a.json()['id'],c.cookies.get('linkora_session')
    def use(t):c.cookies.clear();c.cookies.set('linkora_session',t)
    aid,a=signup('hostdevice');bid,b=signup('guestdevice');cid,z=signup('outside');use(a)
    code=c.post('/api/pair/code').json()['code'];use(b);assert c.post('/api/pair/request',json={'code':code}).status_code==200
    use(a);req=c.get('/api/requests').json()[0]['id'];r=c.post('/api/requests/'+req+'/decision',json={'accept':True}).json()['room_id'];base=f'/api/rooms/{r}'
    meeting=c.post('/api/meetings',json={'title':'No pair key in meetings'}).json()['id'];assert c.get(f'/api/rooms/{meeting}/device-keys').status_code==409
    k=key();assert c.put(base+'/device-keys',json={'public_key':'A'*87}).status_code==400;assert c.put(base+'/device-keys',json={'public_key':k}).status_code==200;assert c.put(base+'/device-keys',json={'public_key':key()}).status_code==409
    use(b);assert c.put(base+'/device-keys',json={'public_key':key()}).status_code==200;assert len(c.get(base+'/device-keys').json())==2
    use(z);assert c.get(base+'/device-keys').status_code==404
    print('PASS: valid public keys, immutable key pins and room membership authorization')
    use(a);payload={'helper':bid,'pages':['First slide','Second slide']};p=c.post(base+'/presentation',json=payload);assert p.status_code==200,p.text;assert not p.json()['presentation']['accepted']
    use(b);assert c.get(base+'/presentation').json()['presentation']['pages']==[];assert c.put(base+'/presentation',json={'revision':1,'direction':1}).status_code==403
    use(z);assert c.get(base+'/presentation').status_code==404
    use(b);p=c.post(base+'/presentation/accept').json()['presentation'];assert p['accepted'] and p['pages']==payload['pages'];p=c.put(base+'/presentation',json={'revision':p['revision'],'direction':1}).json()['presentation'];assert p['page']==1;assert c.put(base+'/presentation',json={'revision':1,'direction':-1}).status_code==409
    c.cookies.clear();other=c.post('/api/login',json={'username':'guestdevice','password':'test-long-password'});assert other.status_code==200;assert c.put(base+'/presentation',json={'revision':p['revision'],'direction':-1}).status_code==403
    use(a);assert c.delete(base+'/presentation').status_code==200;use(b);assert c.put(base+'/presentation',json={'revision':p['revision'],'direction':-1}).status_code==403
    print('PASS: explicit presentation consent, live page change, stale update, other device and outsider rejection, revocation')
    use(a);assert c.post(base+'/presentation',json=payload).status_code==200;use(b);assert c.post(base+'/presentation/accept').status_code==200
    use(a);assert c.post('/api/logout').status_code==200;use(b);assert c.get(base+'/presentation').json()['presentation'] is None
    print('PASS: presentation unavailable after owner logout')
