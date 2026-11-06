"""Past-only robust residual CUSUM: review evidence, never automatic repair."""
import numpy as np
import pandas as pd

def cumulative_evidence(frame):
 records=[]
 for _,g in frame.groupby('station_id',sort=True):
  g=g.sort_values('time');pos=neg=0.;last=None;last_arrival=None;history=[]
  for row in g.itertuples(index=False):
   time=pd.Timestamp(row.time);arrival=pd.Timestamp(row.available_at);value=row.neighbor_residual
   if last is None or (time-last).total_seconds()>3*3600:pos=neg=0.;history=[]
   if last_arrival is not None and arrival<last_arrival:pos=neg=0.
   eligible=[(t,v) for t,a,v in history if a<=arrival and 6<=(time-t).total_seconds()/3600<=48]
   center=float(np.median([v for t,v in eligible])) if len(eligible)>=4 else 0.
   sigma=max(.5,1.4826*float(np.median(np.abs(np.array([v for t,v in eligible])-center)))) if len(eligible)>=4 else .5
   if np.isfinite(value) and len(eligible)>=4:
    z=float(np.clip((value-center)/sigma,-5,5));pos=max(0,.97*pos+z-.25);neg=max(0,.97*neg-z-.25)
   else:pos=neg=0.
   records.append(dict(row_id=row.row_id,cusum_positive=pos,cusum_negative=neg,cusum_score=max(pos,neg),residual_center=center,residual_scale=sigma,history_support=len(eligible)))
   if np.isfinite(value):history.append((time,arrival,value))
   history=[r for r in history if (time-r[0]).total_seconds()<=48*3600];last=time;last_arrival=arrival
 return pd.DataFrame(records).set_index('row_id').loc[frame.row_id].reset_index()

def add_review_lane(predicted,threshold):
 out=predicted.copy(deep=True);e=cumulative_evidence(out);score=e.cusum_score.to_numpy()
 candidate=(score>=threshold)&(out.neighbor_count_v2.to_numpy()>=1)
 out['cusum_score']=score;out['cusum_review']=candidate
 # Extreme-supported candidates remain candidates; hard physics always first.
 out.loc[candidate & ~out.hard_violation & ~out.candidate_v2,'lane']='review'
 out.loc[candidate & ~out.hard_violation,'suspected_type']='slow_drift_review'
 out['risk']=np.maximum(out.risk,np.minimum(score/max(threshold,1e-6),1.))
 out['priority']=np.maximum(out.priority,np.minimum(score/max(threshold,1e-6),1.)*(1-.35*out.support_index))
 return out
