"""Independent batch for the browser sandbox. Never modifies a user session."""
from datetime import datetime, timezone, timedelta
import json, struct, hashlib
from pathlib import Path
import pandas as pd
from qijian.schema import normalize
from qijian.v2_pipeline import predict
ROOT=Path(__file__).resolve().parent
HOURS=240

def sample(area, day):
    raw=(ROOT/'public/assets/domestic'/area['file']).read_bytes()
    assert hashlib.sha256(raw).hexdigest()[:10] in area['file']
    first=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    start=(first.date()-datetime.fromisoformat(area['start']).date()).days*24
    assert start>=0 and start+HOURS<=area['hours']
    rows=[]
    for i,site in enumerate(area['stations']):
        for j in range(HOURS):
            temp,dew,wind,minute=struct.unpack_from('<hhhB',raw,7*(i*area['hours']+start+j))
            if temp==-32768:continue
            t=first+timedelta(hours=j)
            rows.append(dict(station_id=site['id'],time=t.isoformat(),available_at=(t+timedelta(minutes=minute)).isoformat(),
                 temp_c=temp/100,dewpoint_c=None if dew==-32768 else dew/100,wind_ms=None if wind==-32768 else wind/100,
                 latitude=site['lat'],longitude=site['lon'],elevation_m=site['elev']))
    return first,normalize(pd.DataFrame(rows))


_baselines={}
def baseline(a,bundle):
    key=(a['file'],id(bundle))
    if key not in _baselines:
        first,base=sample(a,'2026-05-07')
        orig,_=predict(base.copy(),bundle,include_ablations=False)
        _baselines[key]=(first,base,orig)
    return _baselines[key]

def simulate(p,bundle):
    areas=json.loads((ROOT/'web/networks.ts').read_text(encoding='utf8').split(' = ',1)[1].rstrip(';\n'))
    a=next((a for a in areas if a['name']==p.get('area')),None)
    if not a or not any(site['id']==p.get('station') for site in a['stations']):
        raise ValueError('未知站点')
    name=p['station']
    start,duration,amount,mode=[p.get(k) for k in ('start','duration','amount','mode')]
    if not (type(start)==type(duration)==int and 72<=start<239 and 1<=duration<=20 and start+duration<240 and
            type(amount) in (float,int) and -12<=amount<=12 and mode in ('突刺','卡死','漂移','同步降温')):
        raise ValueError('参数超出实验范围')
    first,base,orig=baseline(a,bundle)
    edited=base.copy()
    h=(base.time-first).dt.total_seconds()/3600
    target=(base.station_id==name)&(h>=start)&(h<start+duration)
    if target.sum()!=duration:raise ValueError('此处有缺测，换个时刻再试')
    if mode=='卡死':edited.loc[target,'temp_c']=base.loc[target,'temp_c'].iloc[0]
    elif mode=='突刺':edited.loc[target,'temp_c']+=amount
    else:
        mask=(h>=start)&(h<start+duration) if mode=='同步降温' else target
        edited.loc[mask,'temp_c']+=amount*(h[mask]-start+1)/duration
    after,_=predict(edited.copy(),bundle,include_ablations=False)
    if not (base.row_id.equals(orig.row_id) and base.row_id.equals(after.row_id)):raise ValueError('观测顺序异常')
    changed=target & edited.temp_c.ne(base.temp_c)
    return dict(total=int(changed.sum()),original=int((orig.flagged&changed).sum()),
                hours=h[changed & after.flagged & ~orig.flagged].astype(int).tolist())
