from io import BytesIO
import pytest
from pypdf import PdfReader
from case_pdf import make_pdf

def test_case_report_without_metadata():
    t='2026-02-01T07:00:00+00:00'
    detail=dict(event=dict(station='北京大兴',title='读数异常',start=t,end=t,count=1,id='evt0001'),
                reviews=[],history=[dict(time=t,temp_c=-1.0,neighbor_temp_v2=None)])
    try:
        content=make_pdf(detail,[])
    except ValueError as exc:
        if '中文字体' in str(exc):pytest.skip(str(exc))
        raise
    file=PdfReader(BytesIO(content))
    assert len(file.pages)==1
    assert '待复核' in file.pages[0].extract_text()
    assert '北京大兴' in file.pages[0].extract_text()
    assert file.metadata is None and file.xmp_metadata is None
