"""AI sorting may not demote hard physical failures or mutate detector output."""
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import ai_workbench


def test_hard_failures_remain_first_and_unassessed_stay_above_ai_low(monkeypatch):
    frame = pd.DataFrame([
        dict(row_id='hard', lane='hard', priority=0, time=pd.Timestamp('2026-01-01')),
        dict(row_id='low', lane='review', priority=10, time=pd.Timestamp('2026-01-01')),
        dict(row_id='unknown', lane='review', priority=1, time=pd.Timestamp('2026-01-01')),
        dict(row_id='high', lane='review', priority=1, time=pd.Timestamp('2026-01-01')),
    ])
    original = frame.copy(deep=True)
    monkeypatch.setattr(ai_workbench, 'assessments', lambda: {
        'hard': {'result': {'priority': '低'}}, 'low': {'result': {'priority': '低'}},
        'high': {'result': {'priority': '高'}}})
    assert ai_workbench.order_for_review(frame).row_id.tolist() == ['hard', 'high', 'unknown', 'low']
    pd.testing.assert_frame_equal(frame, original)


def test_ai_review_clears_stale_filter_without_changing_data(monkeypatch):
    class State(dict):
        __setattr__ = dict.__setitem__
    state = State(qc_review_scope={'digest': 'x', 'ids': ['old']}, qc_data='unchanged')
    monkeypatch.setattr(ai_workbench.st, 'session_state', state)
    routed = []
    monkeypatch.setattr(ai_workbench, 'navigate', routed.append)
    ai_workbench.open_ai_review('new')
    assert 'qc_review_scope' not in state
    assert state['review_row_id'] == 'new'
    assert state['qc_data'] == 'unchanged'
    assert routed == ['案例复核']
