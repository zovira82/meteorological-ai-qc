import json,urllib.request,webbrowser,runpy,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
url='http://127.0.0.1:18537'
try:
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    info=json.load(opener.open(url+'/api/health',timeout=2))
    if info.get('instance')!=str(ROOT):raise SystemExit('端口已由另一个项目占用，请更改本项目启动端口。')
    webbrowser.open(url)
except (OSError,ValueError):
    sys.argv=['server.py','--open'];runpy.run_path(str(ROOT/'server.py'),run_name='__main__')
