"""Convenient launch helper for a single-process development server."""
import argparse, socket
import uvicorn

def lan_ip():
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',9)); return s.getsockname()[0]
    except OSError:return 'YOUR-LAN-IP'

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Start the Linkora development server')
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8000)
    p.add_argument('--cert');p.add_argument('--key');a=p.parse_args()
    if bool(a.cert)!=bool(a.key):p.error('--cert and --key must be provided together')
    scheme='https' if a.cert else 'http'
    print(f'Linkora: {scheme}://localhost:{a.port}',flush=True)
    if a.host=='0.0.0.0':print(f'LAN (verify host address): {scheme}://{lan_ip()}:{a.port}',flush=True)
    print('Development release. Do not use confidential data or expose publicly.',flush=True)
    uvicorn.run('server:app',host=a.host,port=a.port,ssl_certfile=a.cert,ssl_keyfile=a.key,workers=1)
