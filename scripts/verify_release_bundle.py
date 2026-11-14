"""Run the copied release, with the existing interpreter but no original source paths."""
import hashlib,json,os,subprocess,sys,time,zipfile
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1]
RELEASE=ROOT/'提交材料/气象智核_WEB_运行与源码'


def main():
    started=time.monotonic()
    with zipfile.ZipFile(ROOT/'提交材料/气象智核-软件及工程源码.zip') as archive:
        assert archive.testzip() is None
        assert not any(Path(n).name=='.env' or '/event_reviews/' in n or '/node_modules/' in n or '/.venv/' in n for n in archive.namelist())
    manifest=json.loads((RELEASE/'release_manifest.json').read_text(encoding='utf-8'))
    for name,digest in manifest['files'].items():
        assert hashlib.sha256((RELEASE/name).read_bytes()).hexdigest()==digest,name
    (RELEASE/'tmp').mkdir(exist_ok=True)
    env=os.environ.copy();env.pop('PYTHONPATH',None);env['PYTHONNOUSERSITE']='1'
    with (RELEASE/'tmp/acceptance.log').open('wb') as log:
        child=subprocess.Popen([sys.executable,str(RELEASE/'server.py'),'--port','18542'],cwd=RELEASE,
            env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    http=requests.Session();http.trust_env=False;base='http://127.0.0.1:18542/api/'
    try:
        deadline=time.monotonic()+35
        while True:
            if child.poll() is not None:raise RuntimeError('Release server failed to start')
            try:
                response=http.get(base+'health',timeout=2)
                if response.ok:break
            except requests.RequestException:pass
            if time.monotonic()>deadline:raise TimeoutError('Release start timeout')
            time.sleep(.2)
        assert response.json()['instance']==str(RELEASE)
        assert http.post(base+'demo',timeout=5).status_code==202
        deadline=time.monotonic()+20
        while http.get(base+'status',timeout=3).json()['state']!='ready':
            if time.monotonic()>deadline:raise TimeoutError('Demo loading timeout')
            time.sleep(.1)
        data=http.get(base+'events',timeout=5).json();assert data['rows']==471
        detail=http.get(base+'event',params={'id':data['events'][0]['id']},timeout=5).json()
        assert set(detail['diagnostics']['algorithms'])=={'hampel','cusum','trend'}
        assert detail['report_sha256']
        assert http.get(base+'statistics',timeout=5).json()['rows']==471
        visual=http.get(base+'analytics',timeout=10).json();assert visual['rows']==471 and len(visual['correlation'])==121
        filtered=http.get(base+'analytics',params={'station':'CHI0000ZBAD'},timeout=10).json();assert filtered['rows']==117
        template=http.get(base+'template',timeout=5).content
        assert http.post(base+'analyze',data=template,timeout=5).status_code==202
        deadline=time.monotonic()+45
        while http.get(base+'status',timeout=3).json()['state']!='ready':
            if time.monotonic()>deadline:raise TimeoutError('Model upload timeout')
            time.sleep(.2)
        assert http.get(base+'events',timeout=5).json()['rows']==60
        result={'zip_integrity':True,'file_hashes_verified':len(manifest['files']),'source_isolation':True,
                'demo_rows':471,'analytics_rows':471,'filtered_analytics_rows':117,'algorithms':3,'actual_model_upload_rows':60,
                'runtime_seconds':round(time.monotonic()-started,2),
                'limit':'使用已安装依赖的现有 Python 解释器验证复制目录；不是干净新机器安装时间。'}
        (ROOT/'docs/发行包复现验收_20261114.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False))
    finally:
        child.terminate();child.wait(10)


if __name__=='__main__':main()
