"""Launch this checkout at the established URL; never terminate another project."""
import json,os,socket,subprocess,sys,time,urllib.request,webbrowser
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
    global PORT,URL
    # Reuse only this checkout. A second unpacked copy must not open the first.
    listeners={c.laddr.port:c.pid for c in psutil.net_connections(kind='tcp')
               if c.status==psutil.CONN_LISTEN and c.laddr.ip in ('0.0.0.0','127.0.0.1')}
    free=None
    info=None
    for candidate in range(18538,18561):
        if candidate not in listeners:
            if free is None:
                with socket.socket() as probe:
                    try:probe.bind(('127.0.0.1',candidate))
                    except OSError:continue
                    free=candidate
            continue
        pid=listeners[candidate]
        if not pid:continue
        try:
            proc=psutil.Process(pid)
            if not any(str(ROOT/'server.py')==arg or (arg=='server.py' and Path(proc.cwd())==ROOT) for arg in proc.cmdline()):continue
        except psutil.Error:continue
        PORT=candidate
        URL=f'http://127.0.0.1:{PORT}'
        info=health()
        if not isinstance(info,dict) or info.get('instance')!=str(ROOT):continue
        if '--restart' in sys.argv:
            proc.terminate();proc.wait(10);info=None
        break
    else:
        if free is None:raise RuntimeError('本机 18538 至 18560 均不可用。')
        PORT=free
        URL=f'http://127.0.0.1:{PORT}'
        info=None
    if not info:
        (ROOT/'tmp').mkdir(exist_ok=True)
        with (ROOT/'tmp/observatory.log').open('ab') as log:
            child=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(PORT)],cwd=ROOT,stdout=log,stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        print('正在加载本地模型，首次启动可能需要一两分钟…',flush=True)
        deadline=time.monotonic()+150
        while time.monotonic()<deadline:
            if child.poll() is not None:raise RuntimeError('启动失败，请查看 tmp/observatory.log。')
            info=health()
            if isinstance(info,dict) and info.get('instance')==str(ROOT):break
            time.sleep(.25)
        else:
            if child.poll() is None:child.terminate()
            raise RuntimeError('服务未就绪，请查看日志。')
    print('气象智核——AI驱动的气象观测质控与复核系统 '+URL)
    if '--no-browser' not in sys.argv:webbrowser.open(URL)

def launch():
    if os.name!='nt':
        main()
        return
    # Two Windows copies may be loading their models before either port is bound.
    import ctypes
    from ctypes import wintypes as wt
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateMutexW.argtypes=(wt.LPVOID,wt.BOOL,wt.LPCWSTR)
    api.CreateMutexW.restype=wt.HANDLE
    api.WaitForSingleObject.argtypes=(wt.HANDLE,wt.DWORD)
    api.WaitForSingleObject.restype=wt.DWORD
    api.CloseHandle.argtypes=api.ReleaseMutex.argtypes=(wt.HANDLE,)
    lock=api.CreateMutexW(None,False,r'Local\QijianWebLocalStartup')
    if not lock:raise ctypes.WinError(ctypes.get_last_error())
    try:
        state=api.WaitForSingleObject(lock,180000)
        if state not in (0,128):raise RuntimeError('其他副本仍在启动，请稍后重试。')
        try:main()
        finally:api.ReleaseMutex(lock)
    finally:api.CloseHandle(lock)

if __name__=='__main__':
    try:launch()
    except (RuntimeError,OSError,psutil.Error) as e:print(str(e));sys.exit(1)
