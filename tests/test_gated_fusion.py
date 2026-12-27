import io

import numpy as np
import pandas as pd
import pytest

from qijian.models import choose_gated_threshold, choose_threshold, gated_flags
from qijian.noaa import parse_global_hourly
from qijian.rules import combine_model


def test_gated_fusion_keeps_hard_rules_but_does_not_force_every_soft_rule():
    rules=pd.DataFrame({"flagged": [True,True,True,False],"hard_violation": [True,False,False,False],"fault_type": ["unknown"]*4,"status": ["可疑待复核"]*4,"suggestion": [""]*4,"evidence": [[] for _ in range(4)]})
    features=pd.DataFrame({"extreme_supported": [1,0,1,0],"extreme_candidate": [1,0,1,0]})
    out=combine_model(rules,features,np.array([.01,.2,.85,.9]),.5,["spike"]*4,policy="gated",extreme_threshold=.95)
    assert out.flagged.tolist()==[True,False,False,True]
    assert out.loc[2,"fault_type"]=="normal"
    assert rules.flagged.tolist()==[True,True,True,False]


def test_validation_budget_can_be_met_without_a_rule_union_floor():
    probabilities=np.array([.1,.2,.15,.8,.9,.95])
    labels=np.array(["normal"]*3+["spike"]*3)
    _,old=choose_threshold(probabilities,labels,np.ones(6,bool))
    threshold,extreme,note=choose_gated_threshold(probabilities,labels,np.zeros(6,bool),np.zeros(6,bool))
    assert not old["budget_met"] and note["budget_met"]
    assert gated_flags(probabilities,np.zeros(6,bool),np.zeros(6,bool),threshold,extreme).tolist()==[False]*3+[True]*3


def test_noaa_empty_reports_are_excluded_only_with_explicit_policy():
    frame=pd.DataFrame({"STATION": ["54511099999"]*2,"DATE": ["2024-01-01T00:00:00","2024-01-01T01:00:00"],"TMP": ["+0200,1","+9999,9"],"DEW": ["+0100,1","+9999,9"],"WND": ["000,1,N,0010,1","999,9,9,9999,9"],"SLP": ["10100,1","99999,9"]})
    def source():
        return io.StringIO(frame.to_csv(index=False))
    with pytest.raises(ValueError,match="全部气象变量缺测"):
        parse_global_hourly(source())
    parsed=parse_global_hourly(source(),drop_empty_reports=True)
    assert len(parsed)==1 and parsed.attrs["empty_reports_excluded"]==1


def test_invalid_gate_shapes_and_thresholds_are_rejected():
    with pytest.raises(ValueError):
        gated_flags([.5],[False,False],[False],.5,.9)
    with pytest.raises(ValueError):
        gated_flags([.5],[False],[False],.9,.5)
