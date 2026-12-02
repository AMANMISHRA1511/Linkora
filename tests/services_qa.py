"""Real HTTP and WebSocket tests for the v0.4 additions, including downtime."""
import asyncio, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx, websockets
from network_qa import launch,stop,receive
ROOT=Path(__file__).resolve().parents[1]
async def main():
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='linkora-v04-') as data:
        proc=launch(port,data);base=f'http://127.0.0.1:{port}';wsbase=f'ws://127.0.0.1:{port}/ws'
        try:
            async with httpx.AsyncClient(base_url=base) as a,httpx.AsyncClient(base_url=base) as b,httpx.AsyncClient(base_url=base) as x,httpx.AsyncClient(base_url=base) as admin,httpx.AsyncClient(base_url=base) as other:
                async def call(client,method,path,payload=None,status=200):
                    kw={'json':payload} if payload is not None else {};r=await client.request(method,path,**kw);assert r.status_code==status,(method,path,r.status_code,r.text);return r.json()
                async def signup(c,n):return await call(c,'POST','/api/register',{'username':n,'display':n.title(),'password':'test-password-123'})
                aa,bb,xx,ad=[await signup(c,n) for c,n in [(a,'alice'),(b,'bob'),(x,'outsider'),(admin,'operator')]]
                code=(await call(a,'POST','/api/pair/code'))['code'];rq=(await call(b,'POST','/api/pair/request',{'code':code}))['request_id'];room=(await call(a,'POST',f'/api/requests/{rq}/decision',{'accept':True}))['room_id'];prefix=f'/api/rooms/{room}'
                msg=await call(a,'POST',prefix+'/messages',{'body':'searchable green apple','client_id':'search-message-001'});await call(a,'POST',prefix+'/messages',{'body':'searchable green apple','client_id':'search-message-001'})
                notes=await call(b,'GET','/api/notifications');matches=[n for n in notes['items'] if n['kind']=='message'];assert len(matches)==1 and 'apple' not in str(matches);await call(x,'POST','/api/notifications/'+matches[0]['id']+'/read',status=404);await call(b,'POST','/api/notifications/'+matches[0]['id']+'/read');assert (await call(b,'GET','/api/notifications'))['unread']==notes['unread']-1
                await call(b,'PUT','/api/notification-preferences',{'muted':True});assert (await call(b,'GET','/api/notification-preferences'))['muted'];assert not (await call(a,'GET','/api/notification-preferences'))['muted']
                print('PASS: durable notification metadata, idempotent message notice, unread isolation and preferences')
                assert (await call(b,'GET',prefix+'/search?q=GREEN'))[0]['id']==msg['id'];await call(x,'GET',prefix+'/search?q=green',status=404);await call(b,'PUT','/api/bookmarks/'+msg['id']);assert (await call(b,'GET','/api/bookmarks'))[0]['id']==msg['id'];await call(x,'PUT','/api/bookmarks/'+msg['id'],status=404);assert await call(x,'GET','/api/bookmarks')==[];await call(b,'DELETE','/api/bookmarks/'+msg['id']);assert await call(b,'GET','/api/bookmarks')==[]
                print('PASS: authorized message search and private starred messages')
                at=int(time.time())+4
                scheduled=await call(a,'POST',prefix+'/scheduled-messages',{'body':'send after restart','at':at});cancelled=await call(a,'POST',prefix+'/scheduled-messages',{'body':'never send this','at':at});await call(x,'POST',prefix+'/scheduled-messages',{'body':'blocked','at':at},404);await call(b,'DELETE','/api/scheduled-messages/'+scheduled['id'],status=404);await call(a,'DELETE','/api/scheduled-messages/'+cancelled['id']);rem=await call(b,'POST','/api/reminders',{'title':'bring charger','at':at});await call(x,'DELETE','/api/reminders/'+rem['id'],status=404)
                meeting=await call(a,'POST','/api/meetings',{'title':'Schedule test'});await call(a,'PUT','/api/rooms/'+meeting['id']+'/schedule',{'starts':int(time.time())+240});await call(a,'POST','/api/logout');stop(proc);await asyncio.sleep(max(0,at-time.time()+1));proc=launch(port,data)
                await call(a,'POST','/api/login',{'username':'alice','password':'test-password-123'});
                for _ in range(20):
                    messages=await call(b,'GET',prefix+'/messages')
                    if any(m['body']=='send after restart' for m in messages):break
                    await asyncio.sleep(.5)
                assert [m['body'] for m in messages].count('send after restart')==1;assert not any(m['body']=='never send this' for m in messages)
                await asyncio.sleep(2.2);assert [m['body'] for m in await call(b,'GET',prefix+'/messages')].count('send after restart')==1
                status={s['id']:s['state'] for s in await call(a,'GET','/api/scheduled-messages')};assert status[scheduled['id']]=='sent' and status[cancelled['id']]=='cancelled';assert any(n['kind']=='reminder' and 'charger' in n['title'] for n in (await call(b,'GET','/api/notifications'))['items']);assert sum(n['kind']=='meeting_reminder' for n in (await call(a,'GET','/api/notifications'))['items'])==1
                print('PASS: server-side scheduled message, reminder and meeting notice survive logout/downtime; no duplicate or cancelled delivery')
                await call(a,'POST','/api/trusted-contacts',{'user_id':xx['id']},403);await call(a,'POST','/api/trusted-contacts',{'user_id':bb['id']});event=await call(a,'POST','/api/safety/events',{'kind':'checkin','note':'I arrived safely'});assert event['status']=='stored_on_server' and event['acknowledged']==0;assert (await call(x,'GET','/api/safety/events'))=={'incoming':[],'outgoing':[]};await call(x,'POST',f"/api/safety/events/{event['id']}/ack",status=404);assert (await call(b,'GET','/api/safety/events'))['incoming'][0]['note']=='I arrived safely';await call(b,'POST',f"/api/safety/events/{event['id']}/ack");assert (await call(a,'GET','/api/safety/events'))['outgoing'][0]['recipients'][0]['ack'];await call(a,'DELETE','/api/trusted-contacts/'+bb['id']);await call(a,'POST','/api/safety/events',{'kind':'sos'},409)
                print('PASS: trusted contacts require prior approval, recipient-only safety access and acknowledged delivery status')
                await call(a,'POST','/api/security/recovery-code',{'password':'incorrect'},403);r1=(await call(a,'POST','/api/security/recovery-code',{'password':'test-password-123'}))['code'];r2=(await call(a,'POST','/api/security/recovery-code',{'password':'test-password-123'}))['code'];assert r1!=r2;await call(other,'POST','/api/recover',{'username':'alice','code':r1,'password':'new-password-123'},403)
                async with websockets.connect(wsbase,additional_headers={'Cookie':'linkora_session='+a.cookies['linkora_session']}) as wa:
                    await receive(wa,'ready');await call(other,'POST','/api/recover',{'username':'alice','code':r2,'password':'new-password-123'});
                    try:await asyncio.wait_for(wa.recv(),3);raise AssertionError('Revoked socket remained open')
                    except websockets.ConnectionClosed:pass
                await call(a,'GET','/api/me',status=401);await call(other,'POST','/api/recover',{'username':'alice','code':r2,'password':'newer-password-123'},403);await call(a,'POST','/api/login',{'username':'alice','password':'test-password-123'},401);await call(a,'POST','/api/login',{'username':'alice','password':'new-password-123'})
                print('PASS: single-use recovery, rotated code denial, password reset and immediate session/socket revocation')
                await call(x,'GET','/api/admin/metrics',status=403);assert not (await call(admin,'GET','/api/admin/access'))['admin'];subprocess.run([sys.executable,'admin_cli.py','grant',ad['id']],cwd=ROOT,env={**os.environ,'LINKORA_DATA':data},check=True);assert (await call(admin,'GET','/api/admin/access'))['admin'];report=await call(b,'POST','/api/reports',{'category':'abuse','detail':'A test report about an unwanted request'});assert await call(x,'GET','/api/reports')==[];await call(x,'GET','/api/admin/reports',status=403);assert (await call(admin,'GET','/api/admin/reports'))[0]['id']==report['id'];await call(admin,'PUT','/api/admin/reports/'+report['id'],{'status':'resolved'});assert (await call(b,'GET','/api/reports'))[0]['status']=='resolved';await call(admin,'GET',prefix+'/messages',status=404)
                metrics=await call(admin,'GET','/api/admin/metrics');assert metrics['request_counts']['requests']>0 and metrics['database_rows']['users']==4 and metrics['mean_http_ms']>0 and metrics['background_job_last_success'];assert 'apple' not in str(metrics);await call(admin,'PUT','/api/admin/accounts/'+ad['id']+'/suspension',{'suspended':True},403)
                async with websockets.connect(wsbase,additional_headers={'Cookie':'linkora_session='+b.cookies['linkora_session']}) as wb:
                    await receive(wb,'ready');await call(admin,'PUT','/api/admin/accounts/'+bb['id']+'/suspension',{'suspended':True});
                    try:await asyncio.wait_for(wb.recv(),3);raise AssertionError('Suspended socket remained open')
                    except websockets.ConnectionClosed:pass
                await call(b,'GET','/api/me',status=401);await call(b,'POST','/api/login',{'username':'bob','password':'test-password-123'},403);await call(admin,'PUT','/api/admin/accounts/'+bb['id']+'/suspension',{'suspended':False});await call(b,'POST','/api/login',{'username':'bob','password':'test-password-123'});audit=await call(admin,'GET','/api/admin/audit');assert {'suspend','unsuspend','report_resolved','admin_grant'}<={v['action'] for v in audit}
                print('PASS: operator-only administration, report resolution, no chat override, measured metrics, suspension and audit history')
                assert (await a.get('/')).status_code==200 and (await a.get('/static/services.js')).status_code==200
                print('PASS: updated web shell and feature script served by real HTTP server')
        finally:
            if proc.poll() is None:stop(proc)
if __name__=='__main__':asyncio.run(main())
