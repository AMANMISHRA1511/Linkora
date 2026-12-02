"""Real HTTP and WebSocket tests of games and account controls."""
import asyncio, os, socket, tempfile, json, base64, hashlib, hmac, time
import httpx, websockets
from network_qa import launch, stop, receive

async def main():
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as tmp:
        secret='ephemeral-test-turn-secret';os.environ['LINKORA_TURN_URL']='turn:localhost:3478';os.environ['LINKORA_TURN_SECRET']=secret
        proc=launch(port,tmp);base=f'http://127.0.0.1:{port}';wsurl=f'ws://127.0.0.1:{port}/ws'
        try:
            async with httpx.AsyncClient(base_url=base) as a,httpx.AsyncClient(base_url=base) as b,httpx.AsyncClient(base_url=base) as c,httpx.AsyncClient(base_url=base) as other:
                async def signup(client,name):return (await client.post('/api/register',json={'username':name,'display':name,'password':'test-password-123'})).json()['id']
                aa=await signup(a,'alex');bb=await signup(b,'maya');cc=await signup(c,'charlie');m=(await a.post('/api/meetings',json={'title':'Game test'})).json();room=m['id'];path=f'/api/rooms/{room}/play'
                assert (await b.post('/api/meetings/join',json={'code':m['code']})).status_code==200
                request=(await a.get('/api/requests')).json()[0]['id'];assert (await a.post(f'/api/requests/{request}/decision',json={'accept':True})).status_code==200
                assert (await c.get(path)).status_code==404
                assert (await a.post(path,json={'kind':'connect4','opponent':cc})).status_code==404
                async with websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+b.cookies['linkora_session']}) as wb:
                    await receive(wb,'ready');g=(await a.post(path,json={'kind':'connect4','opponent':bb})).json();assert (await receive(wb,'extra_game_changed'))['room_id']==room
                    assert (await b.post(path+'/move',json={'revision':0,'move':'0'})).status_code==403
                    assert (await a.post(path+'/move',json={'revision':0,'move':'8'})).status_code==400
                    for i,(client,move) in enumerate([(a,0),(b,1),(a,0),(b,1),(a,0),(b,1),(a,0)]):
                        result=await client.post(path+'/move',json={'revision':i,'move':str(move)});assert result.status_code==200,result.text
                        assert (await receive(wb,'extra_game_changed'))['room_id']==room
                    assert result.json()['winner']==aa
                    assert (await a.post(path+'/move',json={'revision':7,'move':'2'})).status_code==409
                    print('PASS: synchronized Connect Four, legal turns, membership authorization, win detection')
                    g=(await a.post(path,json={'kind':'rps','opponent':bb})).json();assert g['revision']==0
                    assert (await a.post(path+'/move',json={'revision':0,'move':'rock'})).status_code==200
                    hidden=(await b.get(path)).json();assert hidden['myChoice'] is None and 'revealed' not in hidden and 'choices' not in hidden
                    assert (await b.post(path+'/move',json={'revision':0,'move':'scissors'})).status_code==409
                    outcome=(await b.post(path+'/move',json={'revision':1,'move':'scissors'})).json();assert outcome['winner']==aa and outcome['revealed'][aa]=='rock'
                    print('PASS: rock paper scissors choice secrecy, stale revision rejection and winner')
                assert (await a.post(path,json={'kind':'connect4','opponent':bb})).status_code==200
                assert (await b.post(path+'/forfeit')).json()['winner']==aa
                print('PASS: forfeiting and rematch')
                assert (await other.post('/api/login',json={'username':'alex','password':'test-password-123'})).status_code==200
                rows=(await a.get('/api/security/sessions')).json();assert len(rows)==2 and sum(x['current'] for x in rows)==1;otherid=next(x['id'] for x in rows if not x['current']);assert (await b.delete('/api/security/sessions/'+otherid)).status_code==404
                async with websockets.connect(wsurl,additional_headers={'Cookie':'linkora_session='+other.cookies['linkora_session']}) as wo:
                    await receive(wo,'ready');assert (await a.delete('/api/security/sessions/'+otherid)).status_code==200;assert (await other.get('/api/me')).status_code==401
                    try:await asyncio.wait_for(wo.recv(),4);raise AssertionError('session still open')
                    except websockets.exceptions.ConnectionClosed:pass
                print('PASS: private session listing, cross-user denial, instant revocation over HTTP and WebSocket')
                assert (await other.post('/api/login',json={'username':'alex','password':'test-password-123'})).status_code==200
                assert (await a.post('/api/security/password',json={'current':'wrong','new':'new-password-123'})).status_code==403
                assert (await a.post('/api/security/password',json={'current':'test-password-123','new':'new-password-123'})).json()['revoked']==1
                assert (await other.get('/api/me')).status_code==401 and (await a.get('/api/me')).status_code==200
                assert (await other.post('/api/login',json={'username':'alex','password':'test-password-123'})).status_code==401
                assert (await other.post('/api/login',json={'username':'alex','password':'new-password-123'})).status_code==200
                print('PASS: authenticated password change, old password rejected, other sessions revoked')
                config=(await a.get('/api/config')).json()['iceServers'][0];assert int(config['username'].split(':')[0])>time.time();assert config['credential']==base64.b64encode(hmac.new(secret.encode(),config['username'].encode(),hashlib.sha1).digest()).decode();assert secret not in json.dumps(config)
                print('PASS: expiring TURN credentials generated without leaking shared secret (no TURN media server tested)')
                stop(proc);proc=launch(port,tmp);assert (await a.get(path)).json()['winner']==aa;assert (await a.get('/api/me')).status_code==200
                print('PASS: games and sessions persist after backend restart')
        finally:stop(proc)
if __name__=='__main__':asyncio.run(main())
