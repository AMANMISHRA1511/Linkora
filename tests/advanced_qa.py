"""Live advanced feature regression tests, including restart-resumed transfers."""
import asyncio, hashlib, os, socket, tempfile, time
from pathlib import Path
import httpx
from network_qa import launch,stop

async def main():
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    with tempfile.TemporaryDirectory() as tmp:
        proc=launch(port,tmp);base=f'http://127.0.0.1:{port}'
        try:
            async with httpx.AsyncClient(base_url=base) as a,httpx.AsyncClient(base_url=base) as b,httpx.AsyncClient(base_url=base) as c:
                for cl,n in [(a,'alice'),(b,'bob'),(c,'charlie')]:assert (await cl.post('/api/register',json={'username':n,'display':n,'password':'test-password-2026'})).status_code==200
                meeting=(await a.post('/api/meetings',json={'title':'Test meeting'})).json();r=meeting['id'];join=(await b.post('/api/meetings/join',json={'code':meeting['code']})).json();assert (await a.post('/api/requests/'+(await a.get('/api/requests')).json()[0]['id']+'/decision',json={'accept':True})).status_code==200
                blob=os.urandom(2*1024*1024+20);metadata={'name':'big.bin','size':len(blob),'digest':hashlib.sha256(blob).hexdigest()};url=f'/api/rooms/{r}/transfers'
                t=(await a.post(url,json=metadata)).json();tid=t['id'];cs=t['chunkSize'];path='/api/transfers/'+tid
                assert (await c.post(url,json=metadata)).status_code==404
                assert (await b.get(path)).status_code==404
                assert (await b.put(path+'/chunks/0',content=blob[:cs])).status_code==404
                assert (await a.put(path+'/chunks/3',content=b'x')).status_code==400
                assert (await a.put(path+'/chunks/0',content=b'x')).status_code==400
                assert (await a.put(path+'/chunks/0',content=blob[:cs])).status_code==200
                assert (await a.put(path+'/chunks/0',content=blob[:cs])).status_code==200
                assert (await a.put(path+'/chunks/0',content=os.urandom(cs))).status_code==409
                assert (await a.post(path+'/complete')).status_code==409
                stop(proc);proc=launch(port,tmp)
                resumed=(await a.post(url,json=metadata)).json();assert resumed['id']==tid and resumed['received']==[0]
                for i in [1,2]:assert (await a.put(path+f'/chunks/{i}',content=blob[i*cs:(i+1)*cs])).status_code==200
                result=await a.post(path+'/complete');assert result.status_code==200,result.text;m=result.json();assert m['sha256']==metadata['digest'];assert (await b.get('/api/files/'+m['file_id'])).content==blob
                assert (await a.post(path+'/complete')).json()['id']==m['id'];assert (await c.get('/api/files/'+m['file_id'])).status_code==404
                print('PASS: 2 MiB+ resumable upload after process restart, duplicate and wrong chunks, membership checks, SHA-256 and exact download bytes')
                bad=(await a.post(url,json={'name':'corrupt.bin','size':3,'digest':'0'*64})).json()['id'];badpath='/api/transfers/'+bad;assert (await a.put(badpath+'/chunks/0',content=b'abc')).status_code==200;assert (await a.post(badpath+'/complete')).status_code==422;assert (await a.delete(badpath)).status_code==200;assert (await a.get(badpath)).status_code==404
                print('PASS: mismatched final hash rejected and incomplete transfer cancelled')
                start=int(time.time())+600;assert (await b.put(f'/api/rooms/{r}/schedule',json={'starts':start})).status_code==403;assert (await a.put(f'/api/rooms/{r}/schedule',json={'starts':1})).status_code==400;assert (await a.put(f'/api/rooms/{r}/schedule',json={'starts':start})).status_code==200;assert (await b.get('/api/schedules')).json()[0]['starts']==start;assert (await c.get('/api/schedules')).json()==[]
                print('PASS: meeting schedule persisted, only host can change, outsiders excluded')
                pollurl=f'/api/rooms/{r}/polls';payload={'question':'What to play?','choices':['Chess','Carrom']};assert (await b.post(pollurl,json=payload)).status_code==403;assert (await c.get(pollurl)).status_code==404
                p=(await a.post(pollurl,json=payload)).json()['id'];voteurl=pollurl+'/'+p+'/vote';assert (await b.post(voteurl,json={'choice':2})).status_code==400;assert (await b.post(voteurl,json={'choice':0})).status_code==200;assert (await a.post(voteurl,json={'choice':0})).status_code==200;assert (await b.post(voteurl,json={'choice':1})).json()['counts']==[1,1];assert (await b.post(pollurl+'/'+p+'/close')).status_code==404;assert (await a.post(pollurl+'/'+p+'/close')).status_code==200;assert (await b.post(voteurl,json={'choice':0})).status_code==409
                print('PASS: polls, choice validation, per-person vote update, host close and post-close rejection')
                assert (await b.post(f'/api/rooms/{r}/read',json={'ids':[m['id']]})).status_code==200;assert (await a.get(f'/api/rooms/{r}/receipts')).json()[m['id']]==1;assert (await c.post(f'/api/rooms/{r}/read',json={'ids':[m['id']]})).status_code==404
                print('PASS: persisted read markers and outsider denial')
                n=(await a.post('/api/notes',json={'title':'Personal','body':'note contents'})).json()['id'];assert (await b.get('/api/notes')).json()==[];assert (await b.put('/api/notes/'+n,json={'title':'steal','body':'x'})).status_code==404;assert (await a.put('/api/notes/'+n,json={'title':'Edited','body':'new'})).status_code==200;assert (await a.get('/api/notes')).json()[0]['body']=='new';assert (await a.delete('/api/notes/'+n)).status_code==200;assert (await a.get('/api/notes')).json()==[]
                print('PASS: personal notes create, edit, delete and account isolation')
                diag=(await a.get('/api/diagnostics')).json();assert diag['yourUploadedBytes']==len(blob) and diag['yourRooms']==1
                print('PASS: actual account metrics match stored bytes and rooms')
        finally:stop(proc)
if __name__=='__main__':asyncio.run(main())
