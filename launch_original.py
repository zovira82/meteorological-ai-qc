"""Launch the complete copied application in the browser, isolated from AIC."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import webbrowser

import psutil

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app" / "streamlit_app.py"
PORT = 18538
URL = f"http://127.0.0.1:{PORT}"
STATE = ROOT / "tmp" / "original-web.json"


def healthy():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(URL + "/_stcore/health", timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


def owned_listener():
    for connection in psutil.net_connections(kind="tcp"):
        if connection.status != psutil.CONN_LISTEN or connection.laddr.port != PORT:
            continue
        try:
            process = psutil.Process(connection.pid)
            args = process.cmdline()
            if str(APP) in args and "streamlit" in args and str(PORT) in args:
                return process
        except (psutil.Error, OSError):
            pass
        raise RuntimeError(f"端口 {PORT} 已被其他程序占用，未停止任何进程。")
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    options = parser.parse_args()
    (ROOT / "tmp").mkdir(exist_ok=True)
    process = owned_listener()
    if process is None:
        env = os.environ.copy()
        env.update(PYTHONNOUSERSITE="1", TEMP=str(ROOT / "tmp"), TMP=str(ROOT / "tmp"))
        command = [sys.executable, "-m", "streamlit", "run", str(APP),
                   "--server.address", "127.0.0.1", "--server.port", str(PORT),
                   "--server.headless", "true", "--browser.gatherUsageStats", "false"]
        with (ROOT / "tmp/original-web.stdout.log").open("ab") as out, \
             (ROOT / "tmp/original-web.stderr.log").open("ab") as err:
            child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=out, stderr=err,
                                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError("网页版启动失败，请查看 tmp/original-web.stderr.log。")
            if healthy():
                process = owned_listener()
                break
            time.sleep(0.25)
    if process is None or not healthy():
        raise RuntimeError("服务尚未就绪，请查看 tmp/original-web.stderr.log 后重新打开。")
    STATE.write_text(json.dumps({"root": str(ROOT), "app": str(APP), "url": URL,
                                 "pid": process.pid, "created": process.create_time()},
                                ensure_ascii=False, indent=2), encoding="utf-8")
    print(URL)
    if not options.no_browser:
        webbrowser.open(URL)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, psutil.Error) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
