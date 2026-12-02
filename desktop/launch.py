"""Desktop launcher: local Linkora server with the existing browser UI."""
import argparse, os, sys, socket, threading, time, webbrowser
from pathlib import Path
# Source and PyInstaller layouts both resolve modules from the project/bundle root.
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
def storage():
    if sys.platform=='win32':base=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))
    elif sys.platform=='darwin':base=Path.home()/'Library'/'Application Support'
    else:base=Path(os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local'/'share')))
    return base/'Linkora'
def main():
    p=argparse.ArgumentParser(description='Launch your private local Linkora instance');p.add_argument('--port',type=int,default=8000);p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    data=Path(os.environ.setdefault('LINKORA_DATA',str(storage())));data.mkdir(parents=True,exist_ok=True)
    import uvicorn, server
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:sock.bind(('127.0.0.1',a.port));sock.listen(128)
    except OSError as e:print('Cannot start local Linkora:',e,file=sys.stderr);sock.close();return 1
    port=sock.getsockname()[1];url=f'http://127.0.0.1:{port}/';runner=uvicorn.Server(uvicorn.Config(server.app,host='127.0.0.1',port=port,workers=1,proxy_headers=False))
    def open_when_ready():
        for _ in range(200):
            if runner.started:
                if not a.no_browser:webbrowser.open(url)
                return
            if runner.should_exit:return
            time.sleep(.05)
    threading.Thread(target=open_when_ready,daemon=True).start()
    print('Local Linkora:',url,'\nPress Ctrl+C to stop. No public Internet listener.',flush=True)
    try:runner.run(sockets=[sock]);return 0
    finally:sock.close()
if __name__=='__main__':raise SystemExit(main())
