"""Read a public image without saving anything into the event store."""
import base64
import io
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import multimodal as mm


def test_example_isolated(monkeypatch):
    monkeypatch.setattr(mm, 'save', lambda _: pytest.fail('example saved into user records'))
    def transport(payload):
        url = payload['messages'][1]['content'][1]['image_url']['url']
        with Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))) as image:
            assert image.format == 'JPEG'
            assert image.size == (1536, 1024)
        raw = {'station': '演示站01', 'observed_text': '测试读取', 'anchors': [
            {'field': 'station', 'quote': '演示站01', 'box': [80, 60, 200, 80]}]}
        return {'choices': [{'message': {'content': json.dumps(raw)}}]}
    answer = mm.read_example('inspection', 'unused', 'test', transport)
    assert not answer['live_model']
    assert answer['extraction']['station'] == '演示站01'
    assert answer['anchors'][0]['quote'] == '演示站01'
    with pytest.raises(ValueError):
        mm.read_example('../inspection', 'unused', 'test', transport)
