import os, tempfile, hashlib
from pathlib import Path
os.environ['LINKORA_DATA']=tempfile.mkdtemp(prefix='linkora-tests-')
from fastapi.testclient import TestClient
from server import app, DB

def signup(c,n):
    r=c.post('/api/register',json={'username':n,'display':n.title(),'password':'long-test-password'})
    assert r.status_code==200,r.text
    return r.json()

def test_pair_chat_file_game_meeting():
    a,b,c=TestClient(app),TestClient(app),TestClient(app)
    alice=signup(a,'alice'); bob=signup(b,'bob'); outsider=signup(c,'charlie')
    assert a.get('/api/me').json()['id']==alice['id']
    assert c.post('/api/register',json={'username':'alice','display':'Another','password':'long-test-password'}).status_code==409
    code=a.post('/api/pair/code').json()['code']
    assert b.post('/api/pair/request',json={'code':code}).json()['status']=='pending'
    req=a.get('/api/requests').json()[0]['id']
    assert c.post(f'/api/requests/{req}/decision',json={'accept':True}).status_code==404
    r=a.post(f'/api/requests/{req}/decision',json={'accept':True}).json()['room_id']
    assert len(b.get('/api/rooms').json())==1
    assert c.get(f'/api/rooms/{r}/messages').status_code==404
    payload={'body':'Hello offline LAN','client_id':'message-id-001'}
    x=a.post(f'/api/rooms/{r}/messages',json=payload).json()
    assert a.post(f'/api/rooms/{r}/messages',json=payload).json()['id']==x['id']
    assert len(b.get(f'/api/rooms/{r}/messages').json())==1
    data=b'Linkora file test\x00\x01'
    f=a.post(f'/api/rooms/{r}/files',files={'file':('test.bin',data)}).json()
    assert f['sha256']==hashlib.sha256(data).hexdigest()
    d=b.get('/api/files/'+f['file_id']); assert d.content==data
    assert c.get('/api/files/'+f['file_id']).status_code==404
    game=a.post(f'/api/rooms/{r}/game').json(); assert game['board']=='.........'
    assert b.post(f'/api/rooms/{r}/game/move',json={'cell':0}).status_code==403
    for client,cell in [(a,0),(b,3),(a,1),(b,4),(a,2)]:
        move=client.post(f'/api/rooms/{r}/game/move',json={'cell':cell}); assert move.status_code==200,move.text
    assert move.json()['winner']=='X'
    m=a.post('/api/meetings',json={'title':'Friends'}).json()
    assert b.post('/api/meetings/join',json={'code':m['code']}).json()['status']=='pending'
    j=a.get('/api/requests').json()[0]['id']
    assert a.post(f'/api/requests/{j}/decision',json={'accept':True}).json()['room_id']==m['id']
    assert b.get(f"/api/rooms/{m['id']}/messages").status_code==200
    assert DB.exists()
    assert a.post('/api/logout').status_code==200
    assert a.get('/api/me').status_code==401
    assert a.post('/api/login',json={'username':'alice','password':'bad'}).status_code==401
    assert a.post('/api/login',json={'username':'alice','password':'long-test-password'}).status_code==200

def test_username_connection_requires_approval():
    a,b,c=TestClient(app),TestClient(app),TestClient(app)
    signup(a,'nomcode_a'); signup(b,'nomcode_b'); signup(c,'nomcode_c')
    assert a.post('/api/pair/username',json={'username':'nomcode_b'}).json()['status']=='pending'
    assert a.post('/api/pair/username',json={'username':'nomcode_b'}).json()['status']=='pending'
    assert a.get('/api/rooms').json()==[]
    assert b.get('/api/rooms').json()==[]
    request=b.get('/api/requests').json()[0]['id']
    assert c.post(f'/api/requests/{request}/decision',json={'accept':True}).status_code==404
    assert b.post(f'/api/requests/{request}/decision',json={'accept':True}).status_code==200
    assert a.post('/api/pair/username',json={'username':'nomcode_b'}).json()['status']=='connected'
    assert len(a.get('/api/rooms').json())==1
    assert a.post('/api/pair/username',json={'username':'nomcode_a'}).status_code==404
    assert a.post('/api/pair/username',json={'username':'unknown_test'}).status_code==404
    assert a.post('/api/pair/username',json={'username':'bad-name!'}).status_code==400
    assert c.post('/api/pair/username',json={'username':'nomcode_a'}).status_code==200
    request=a.get('/api/requests').json()[0]['id']
    assert a.post(f'/api/requests/{request}/decision',json={'accept':False}).status_code==200
    assert c.get('/api/rooms').json()==[]

def test_ws_authenticated_room_signaling_and_consent():
    # One TestClient portal for all websocket connections; use explicitly scoped cookies.
    with TestClient(app) as a:
        u=signup(a,'daniel'); token_a=a.cookies.get('linkora_session'); code=a.post('/api/pair/code').json()['code']
        v=signup(a,'eva'); token_b=a.cookies.get('linkora_session'); a.post('/api/pair/request',json={'code':code}); a.cookies.set('linkora_session',token_a)
        rid=a.get('/api/requests').json()[0]['id']; room=a.post(f'/api/requests/{rid}/decision',json={'accept':True}).json()['room_id']
        with a.websocket_connect('/ws',headers={'cookie':'linkora_session='+token_a}) as wa, a.websocket_connect('/ws',headers={'cookie':'linkora_session='+token_b}) as wb:
            assert wa.receive_json()['type']=='ready'; assert wb.receive_json()['type']=='ready'
            wa.send_json({'type':'call_join','room_id':room,'ring':True,'video':True})
            assert wa.receive_json()['participants']==[u['id']]
            assert wb.receive_json()['type']=='call_presence'
            invite=wb.receive_json()
            assert invite['type']=='call_invite' and invite['from']==u['id'] and invite['video'] is True
            wb.send_json({'type':'call_decline','room_id':room,'to':u['id']})
            assert wa.receive_json()['type']=='call_declined'
            wb.send_json({'type':'call_join','room_id':room}); assert len(wa.receive_json()['participants'])==2; assert len(wb.receive_json()['participants'])==2
            wa.send_json({'type':'signal','room_id':room,'to':v['id'],'signal':{'description':{'type':'offer','sdp':'test only'}}})
            received=wb.receive_json(); assert received['type']=='signal' and received['from']==u['id']
            wa.send_json({'type':'recording_request','room_id':room}); assert wa.receive_json()['type']=='recording_request'; assert wb.receive_json()['type']=='recording_request'
            wb.send_json({'type':'recording_decision','room_id':room,'to':u['id'],'accept':True}); assert wa.receive_json()['type']=='recording_allowed'; assert wb.receive_json()['type']=='recording_allowed'
            wb.send_json({'type':'recording_stop','room_id':room}); assert wa.receive_json()['type']=='recording_stop'; assert wb.receive_json()['type']=='recording_stop'

def test_csrf_and_auth():
    c=TestClient(app)
    assert c.get('/api/rooms').status_code==401
    assert c.post('/api/register',headers={'origin':'https://other.invalid'},json={'username':'attacker','display':'Test','password':'long-password'}).status_code==403
