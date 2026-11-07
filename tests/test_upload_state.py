import sys
from io import BytesIO
from hashlib import sha256
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from qc_workspace import source_is_ready


def test_changed_or_cleared_upload_stays_open_until_reanalyzed():
    old=b'station_id,time,temp_c\nA,2026-01-01T00:00:00Z,20\n'
    state=dict(qc_data=object(),qc_mode='上传CSV · 运行模型',qc_mode_loaded='上传CSV · 运行模型',
               qc_upload=BytesIO(old),qc_data_sha=sha256(old).hexdigest())
    assert source_is_ready(state)
    state['qc_upload']=BytesIO(old.replace(b',20',b',90'))
    assert not source_is_ready(state)
    state['qc_data_sha']=sha256(state['qc_upload'].getvalue()).hexdigest()
    assert source_is_ready(state)
    state['qc_upload']=None
    assert not source_is_ready(state)
