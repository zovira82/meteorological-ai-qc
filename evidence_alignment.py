"""Conservative, local consistency checks. Coordinates refer to the oriented upload."""
import re
from datetime import datetime, timedelta, timezone

def anchors(raw,fields):
    items=raw.get('anchors')
    if not isinstance(items,list):
        return []
    out=[]
    for a in items[:12]:
        if not isinstance(a,dict):
            continue
        k=a.get('field')
        quote=a.get('quote')
        box=a.get('box')
        if k not in ('station','record_time','observed_text','visible_findings','equipment'):
            continue
        if not isinstance(quote,str) or not quote.strip() or quote not in fields.get(k,'') or len(quote)>120:
            continue
        if not isinstance(box,list) or len(box)!=4 or not all(type(n) in (int,float) and 0<=n<=1000 for n in box):
            continue
        if box[2]-box[0]<5 or box[3]-box[1]<5:
            continue
        out.append(dict(field=k,quote=quote,box=box))
    return out[:6]

def time_status(raw,start,end):
    # Reject ambiguous dates, intervals and unspecified time zones.
    value=raw.strip().upper().replace('年','-').replace('月','-').replace('日','').replace('/','-')
    zone=r'(北京时间|UTC\+0?8(?::?00)?|\+0?8:?00|UTC|Z)'
    m=re.fullmatch(zone+r'?\s*(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T]+(\d{1,2}):(\d\d)(?::(\d\d))?)?\s*'+zone+r'?',value)
    if not m or (m[1] and m[8]) or not (m[1] or m[8]):
        return 'unknown'
    try:
        offset=0 if (m[1] or m[8]) in ('UTC','Z') else 8
        dt=datetime(*(int(v or 0) for v in m.groups()[1:7]),tzinfo=timezone(timedelta(hours=offset)))
        begin,finish=[datetime.fromisoformat(s.replace('Z','+00:00')) for s in (start,end)]
        if begin.tzinfo is None or finish.tzinfo is None:
            return 'unknown'
        if m[5] is None:
            return 'date' if dt<=finish and dt+timedelta(days=1)>begin else 'outside'
        return 'inside' if begin<=dt<=finish else 'outside'
    except (ValueError,TypeError,OverflowError):
        return 'unknown'

def alignment(fields,event):
    normalize=lambda s:re.sub(r'\s+','',s).upper()
    sid=normalize(event['station_id'])
    name=normalize(event.get('station') or sid)
    station=normalize(fields.get('station',''))
    aliases={sid,name}
    if re.fullmatch(r'(?:METAR_|CHI0000)Z[A-Z]{3}',sid):
        aliases.add(sid[-4:])
    match='unknown'
    if station and not re.search('不详|缺失|无法|不清|未知|未注明|未标|不明',station):
        short=re.sub(r'(?:气象观测站|气象站|观测站|国际机场|机场)$','',station)
        if short in aliases or station in aliases:
            match='same'
        elif all(a not in station for a in aliases):
            match='check'
    time=time_status(fields.get('record_time',''),event['start'],event['end'])
    return dict(station=match,time=time,station_name=event.get('station') or sid,
                start=event['start'],end=event['end'],
                context_only=match=='check' or time=='outside')
