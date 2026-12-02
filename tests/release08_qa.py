import os, sys, tempfile, base64, time, concurrent.futures
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-v8-test-')
from fastapi.testclient import TestClient
import server, auth2fa
PASSWORD='test-long-password'
NEW='another-long-password'
def signup(c,name):
 r=c.post('/api/register',json={'username':name,'display':name,'password':PASSWORD});assert r.status_code==200,r.text;return r.json()['id']
def login(c,name,pw=PASSWORD,otp=None):
 body={'username':name,'password':pw};
 if otp is not None:body['otp']=otp
 return c.post('/api/login',json=body)
assert auth2fa.totp(b'12345678901234567890',1)=='287082' # RFC 6238 SHA-1 vector (six-digit truncation)
a,b,z=TestClient(server.app),TestClient(server.app),TestClient(server.app)
aid,bid,zid=signup(a,'authuser'),signup(b,'peeruser'),signup(z,'outsideuser')
other=TestClient(server.app);assert login(other,'authuser').status_code==200
old_recovery=a.post('/api/security/recovery-code',json={'password':PASSWORD}).json()['code']
assert a.get('/api/security/totp').json()=={'enabled':False}
assert z.get('/api/security/totp').json()=={'enabled':False}
assert a.post('/api/security/totp/begin',json={'password':'wrong'}).status_code==403
setup=a.post('/api/security/totp/begin',json={'password':PASSWORD});assert setup.status_code==200,setup.text
secret=base64.b32decode(setup.json()['secret']);assert len(secret)==20
assert setup.json()['uri'].startswith('otpauth://totp/Linkora%3Aauthuser?')
clock=50000000
with patch.object(auth2fa,'counter_now',return_value=clock):
 otp=auth2fa.totp(secret,clock)
 assert other.post('/api/security/totp/confirm',json={'password':PASSWORD,'otp':otp}).status_code==409
 assert a.post('/api/security/totp/confirm',json={'password':PASSWORD,'otp':'000000' if otp!='000000' else '000001'}).status_code==401
 enabled=a.post('/api/security/totp/confirm',json={'password':PASSWORD,'otp':otp});assert enabled.status_code==200,enabled.text
 rescue=enabled.json()['recovery_code'];assert rescue!=old_recovery
 assert a.get('/api/security/totp').json()=={'enabled':True}
 assert other.get('/api/me').status_code==401
 assert login(other,'authuser').status_code==401
 assert login(other,'authuser',otp=otp).status_code==401
 assert a.post('/api/security/password',json={'current':PASSWORD,'new':NEW}).status_code==401
 assert a.post('/api/security/recovery-code',json={'password':PASSWORD}).status_code==401
 assert a.post('/api/security/totp/disable',json={'password':PASSWORD,'otp':otp}).status_code==401
 assert other.post('/api/recover',json={'username':'authuser','code':old_recovery,'password':NEW}).status_code==403
 with server.db() as c:
  stored=c.execute('SELECT seed FROM totp_factors WHERE user_id=?',(aid,)).fetchone()[0]
  assert stored!=secret and auth2fa.decrypt(server,stored)==secret
 assert server.DATA.joinpath('totp-fernet.key').stat().st_mode&0o777==0o600
print('PASS: RFC 6238 vector, password and session-bound enrollment, encrypted seed, old recovery invalidation, immediate session revocation and OTP enforcement')
with patch.object(auth2fa,'counter_now',return_value=clock+2):
 # Exactly one concurrent login may consume this counter.
 otp=auth2fa.totp(secret,clock+2)
 def attempt(_):
  with TestClient(server.app) as c:return login(c,'authuser',otp=otp).status_code
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,[0,1]))
 assert sorted(results)==[200,401],results
with patch.object(auth2fa,'counter_now',return_value=clock+4):
 otp=auth2fa.totp(secret,clock+4)
 assert a.post('/api/security/password',json={'current':PASSWORD,'new':NEW,'otp':otp}).status_code==200
 assert a.get('/api/security/totp').json()=={'enabled':True}
 assert login(other,'authuser',NEW,otp).status_code in (401,429)
 assert z.post('/api/recover',json={'username':'authuser','code':rescue,'password':PASSWORD}).status_code==200
 assert a.get('/api/me').status_code==401
 assert z.post('/api/recover',json={'username':'authuser','code':rescue,'password':NEW}).status_code==403
print('PASS: concurrent OTP replay prevention, password change retains factor, single-use emergency recovery resets factor and sessions')
# Avoid earlier intentional login throttling in the next independent feature test.
a.cookies.clear();server.limits.clear();assert login(a,'authuser').status_code==200;assert a.get('/api/security/totp').json()=={'enabled':False}
setup=a.post('/api/security/totp/begin',json={'password':PASSWORD}).json();secret=base64.b32decode(setup['secret'])
with patch.object(auth2fa,'counter_now',return_value=clock+10):
 assert a.post('/api/security/totp/confirm',json={'password':PASSWORD,'otp':auth2fa.totp(secret,clock+10)}).status_code==200
with patch.object(auth2fa,'counter_now',return_value=clock+12):
 assert a.post('/api/security/totp/disable',json={'password':PASSWORD,'otp':auth2fa.totp(secret,clock+12)}).status_code==200
assert a.get('/api/security/totp').json()=={'enabled':False}
print('PASS: authenticated disabling with fresh code')
code=a.post('/api/pair/code').json()['code'];assert b.post('/api/pair/request',json={'code':code}).status_code==200
r=a.post('/api/requests/'+a.get('/api/requests').json()[0]['id']+'/decision',json={'accept':True}).json()['room_id'];endpoint=f'/api/rooms/{r}/messages'
# Seed 305 same-timestamp messages to exercise pagination, including ordering ties.
with server.db() as c:
 for i in range(305):c.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?,?)',(server.uid(),r,aid,'text',str(i),None,'qa-message-'+str(i),1700000000))
first=b.get(endpoint).json();assert len(first)==250 and [m['body'] for m in first]==[str(i) for i in range(55,305)]
older=b.get(endpoint,params={'before':first[0]['id'],'limit':100}).json();assert [m['body'] for m in older]==[str(i) for i in range(55)]
assert b.get(endpoint,params={'before':older[0]['id']}).json()==[]
assert z.get(endpoint,params={'before':first[0]['id']}).status_code==404
m=a.post('/api/meetings',json={'title':'Separate room'}).json()['id'];mid=a.post(f'/api/rooms/{m}/messages',json={'body':'private','client_id':'other-room-id'}).json()['id']
assert b.get(endpoint,params={'before':mid}).status_code==404
assert b.get(endpoint,params={'limit':251}).status_code==422
print('PASS: 305-message ordered pagination, no duplicate or skipped rows with identical timestamps, room-scoped cursor and outsider denial')
assert 'static/release08.js' in a.get('/').text and 'static/call_stats.js' in a.get('/sw.js').text
assert a.get('/api/health').json()['version']=='0.8.0'
print('PASS: new UI assets served and version consistent')
