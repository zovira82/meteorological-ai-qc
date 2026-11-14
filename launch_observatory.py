"""Launch this checkout at the established URL; never terminate another project."""
import json,os,subprocess,sys,time,urllib.request,webbrowser
from pathlib import Path
import psutil
ROOT=Path(__file__).resolve().parent
PORT=18538
URL=f'http://127.0.0.1:{PORT}'

def health():
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return json.load(opener.open(URL+'/api/health',timeout=2))
    except (OSError,ValueError):return None

def main():
    if not (ROOT/'dist/index.html').exists():raise RuntimeError('请运行 setup_observatory.ps1 安装与构建。')
    for conn in psutil.net_connections(kind='tcp'):
        if conn.status!=psutil.CONN_LISTEN or conn.laddr.port!=PORT:continue
        proc=psutil.Process(conn.pid);args=proc.cmdline()
        if str(ROOT/'server.py') in args:
            if '--restart' in sys.argv:proc.terminate();proc.wait(10)
        elif str(ROOT/'app/streamlit_app.py') in args and 'streamlit' in args:
            # Explicit migration of this independent copy's previous entry point only.
            proc.terminate();proc.wait(10)
        else:raise RuntimeError('18538 被其他项目占用，未停止任何进程。')
    info=health()
    if info and info.get('instance')!=str(ROOT):raise RuntimeError('入口对应其他工程，已停止启动。')
    if not info:
        (ROOT/'tmp').mkdir(exist_ok=True)
        with (ROOT/'tmp/observatory.log').open('ab') as log:
            child=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(PORT)],cwd=ROOT,stdout=log,stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            if child.poll() is not None:raise RuntimeError('启动失败，请查看 tmp/observatory.log。')
            info=health()
            if info and info.get('instance')==str(ROOT):break
            time.sleep(.25)
        else:raise RuntimeError('服务未就绪，请查看日志。')
    print('气象智核——AI驱动的气象观测质控与复核系统 '+URL)
    if '--no-browser' not in sys.argv:webbrowser.open(URL)

if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,psutil.Error) as e:print(str(e));sys.exit(1)
