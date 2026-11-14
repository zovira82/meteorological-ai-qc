"""Isolated browser acceptance server; receipts never enter real project data."""
import sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server
import event_engine
event_engine.ROOT=Path(tempfile.mkdtemp(prefix='web-acceptance-',dir=ROOT/'tmp'))
print('Acceptance server on 18541; isolated receipts',flush=True)
server.ThreadingHTTPServer(('127.0.0.1',18541),server.Handler).serve_forever()
