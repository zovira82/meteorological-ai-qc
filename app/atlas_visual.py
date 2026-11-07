"""Offline globe and interactive regional observation network; all values come from observations."""
from html import escape
import json,math
from pathlib import Path
import pandas as pd
import streamlit as st
from v94_spatial_page import LABELS
from continuous_data import load_continuous
from qijian.features import haversine


@st.cache_data(show_spinner=False)
def atlas_data(root):
    data=load_continuous(root)
    common=data.groupby('time').station_id.nunique()
    timestamp=common[common==data.station_id.nunique()].index.max()
    stations=[]
    for sid in ['METAR_ZBAA','CHI0000ZBAD','CHI0000ZBTJ','CHI0000ZBSJ']:
        rows=data[data.station_id==sid].sort_values('time')
        row=rows[rows.time==timestamp].iloc[-1]
        history=rows[rows.time<=timestamp].tail(24)
        values=[float(v) for v in history.temp_c if pd.notna(v)]
        low,high=min(values),max(values)
        path=' '.join(('M' if i==0 else 'L')+f'{i*128/max(1,len(values)-1):.1f},{43-(v-low)/max(1,high-low)*34:.1f}' for i,v in enumerate(values))
        stations.append(dict(id=sid,name=LABELS[sid],lat=float(row.latitude),lon=float(row.longitude),temp=float(row.temp_c),count=len(rows),spark=path,low=low,high=high))
    return dict(stations=stations,count=len(data),days=data.time.dt.date.nunique(),timestamp=timestamp.strftime('%Y-%m-%d %H:%M UTC'),period=f'{data.time.min():%Y.%m.%d} — {data.time.max():%Y.%m.%d}')


def regional_position(station):
    return 420+(station['lon']-114.2)/3.8*245,238+(40.6-station['lat'])/3.0*166


def render_atlas(root):
    data=atlas_data(root)
    globe=(root/'app/assets/maps/globe_fragment.svg').read_text(encoding='utf-8')
    stations=data['stations'];nodes=[];connections=[]
    offsets={'METAR_ZBAA':(17,-13),'CHI0000ZBAD':(-17,24),'CHI0000ZBTJ':(18,6),'CHI0000ZBSJ':(16,21)}
    for i,a in enumerate(stations):
        x,y=regional_position(a)
        dx,dy=offsets[a['id']]
        anchor='end' if dx<0 else 'start'
        nodes.append(f'''<g class="atlas-station {'is-selected' if i==0 else ''}" data-index="{i}" tabindex="0" role="button" aria-label="查看{escape(a['name'])}历史观测" aria-pressed="{'true' if i==0 else 'false'}">
        <circle class="node-hit" cx="{x:.2f}" cy="{y:.2f}" r="17" fill="transparent"/>
        <circle class="node-halo" cx="{x:.2f}" cy="{y:.2f}" r="13" fill="none" stroke="#6dded4" opacity=".3"/>
        <circle class="node-core" cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#b3f4f0"/>
        <text x="{x+dx:.2f}" y="{y+dy:.2f}" text-anchor="{anchor}">{escape(a['name'])}</text></g>''')
        for b in stations[i+1:]:
            if haversine(a['lat'],a['lon'],b['lat'],b['lon'])<=150:
                bx,by=regional_position(b);mx=(x+bx)/2;my=(y+by)/2-18
                path=f'M{x:.2f},{y:.2f} Q{mx:.2f},{my:.2f} {bx:.2f},{by:.2f}'
                connections.append(f'<path d="{path}" fill="none" stroke="#3e7f9d" stroke-width="1.3"/><path class="atlas-beam" d="{path}" fill="none" stroke="#91e7f3" stroke-width="2" pathLength="100"/>')
    grid=''.join(f'<path d="M{x},225 V420"/>' for x in range(400,700,45))+''.join(f'<path d="M398,{y} H708"/>' for y in range(240,420,35))
    first=stations[0]
    payload=json.dumps(stations,ensure_ascii=False).replace('<','\\u003c')
    html=f'''<div id="atlas-network" class="atlas-network">
    <svg viewBox="0 0 760 540" role="group" aria-label="地球与京津冀四站历史观测网络">
    {globe}
    <g transform="rotate(-23 285 252)"><ellipse class="orbit-trail" cx="285" cy="252" rx="266" ry="102" pathLength="100" fill="none" stroke="#77cde9" stroke-width="1.3"/><ellipse class="orbit-satellite" cx="285" cy="252" rx="266" ry="102" pathLength="100" fill="none" stroke="#d6f6ff" stroke-width="4" stroke-linecap="round"/></g>
    <g transform="rotate(38 285 252)"><ellipse cx="285" cy="252" rx="248" ry="86" fill="none" stroke="#5aa2cd" stroke-opacity=".16"/><ellipse class="orbit-satellite orbit-secondary" cx="285" cy="252" rx="248" ry="86" pathLength="100" fill="none" stroke="#8cdbf1" stroke-width="3" stroke-linecap="round"/></g>
    <circle class="globe-target" cx="315" cy="205" r="29" fill="none" stroke="#88d5ec" stroke-opacity=".45" stroke-dasharray="3 5"/>
    <circle cx="315" cy="205" r="7" fill="#b5efff" opacity=".8" filter="url(#atlas-glow)"/>
    <circle cx="315" cy="205" r="3" fill="#d6f8ff"/>
    <path d="M337,218 L382,248" fill="none" stroke="#73b8d5" stroke-width="1" stroke-dasharray="3 5"/>
    <text x="451" y="70" fill="#e2f1ff" font-size="25" font-weight="500">京津冀站网</text>
    <text x="453" y="96" fill="#789ab7" font-size="13">四站历史观测 · 邻站参照关系</text>
    <path d="M453,112 H679" stroke="#2b4965"/>
    <g class="atlas-region">
    <rect x="385" y="185" width="341" height="247" rx="12" fill="#091a2b" fill-opacity=".94" stroke="#3f6c88" stroke-opacity=".7"/>
    <path d="M399,203 H418 M399,203 V220 M712,203 H693 M712,203 V220 M399,417 H418 M399,417 V400 M712,417 H693 M712,417 V400" fill="none" stroke="#8dccdf" stroke-opacity=".6"/>
    <text x="408" y="219" fill="#698da9" font-size="11">114°E</text><text x="670" y="219" fill="#698da9" font-size="11">118°E</text>
    <g stroke="#36607e" stroke-opacity=".15" stroke-width=".7">{grid}</g>
    {''.join(connections)}{''.join(nodes)}
    </g>
    <g class="atlas-detail">
    <text id="atlas-site-name" x="411" y="462" fill="#bcd7ed" font-size="17">{escape(first['name'])}</text>
    <text id="atlas-site-temp" x="411" y="497" fill="#ecf8ff" font-size="29" font-family="Bahnschrift,Segoe UI,sans-serif">{first['temp']:.1f} °C</text>
    <text id="atlas-site-coord" x="411" y="519" fill="#6f94b0" font-size="11">{first['lat']:.2f}°N / {first['lon']:.2f}°E</text>
    <g transform="translate(583 452)"><path id="atlas-site-spark" d="{first['spark']}" fill="none" stroke="#73cbd5" stroke-width="1.6"/><path d="M0,48 H128" stroke="#264359"/><text x="0" y="65" fill="#6f94b0" font-size="11">最近 24 条气温观测</text></g>
    </g>
    <text x="65" y="504" fill="#577b9a" font-size="12">历史快照</text>
    <text x="65" y="524" fill="#7b9bb7" font-size="12">{data['timestamp']}</text>
    </svg>
    <div class="atlas-interaction-note">点击站点查看气温</div>
    <script>(()=>{{
      const root=document.getElementById('atlas-network');if(!root||root.dataset.ready)return;root.dataset.ready='1';
      const sites={payload};
      const select=(node)=>{{const s=sites[Number(node.dataset.index)];
        root.querySelectorAll('.atlas-station').forEach(n=>{{n.classList.toggle('is-selected',n===node);n.setAttribute('aria-pressed',String(n===node));}});
        root.querySelector('#atlas-site-name').textContent=s.name;
        root.querySelector('#atlas-site-temp').textContent=s.temp.toFixed(1)+' °C';
        root.querySelector('#atlas-site-coord').textContent=s.lat.toFixed(2)+'°N / '+s.lon.toFixed(2)+'°E';
        root.querySelector('#atlas-site-spark').setAttribute('d',s.spark);
        if(!window.matchMedia('(prefers-reduced-motion: reduce)').matches)root.querySelector('.atlas-detail').animate([{{opacity:.25}},{{opacity:1}}],{{duration:350,easing:'ease-out'}});
      }};
      root.querySelectorAll('.atlas-station').forEach(n=>{{n.addEventListener('click',()=>select(n));n.addEventListener('keydown',e=>{{if(e.key==='Enter'||e.key===' '){{e.preventDefault();select(n);}}}});}});
    }})();</script></div>'''
    # st.html sanitizes SVG markup even when script execution is enabled.
    # Reconstitute this local, generated SVG explicitly; no untrusted markup enters it.
    begin=html.index('<svg '); end=html.index('</svg>',begin)+6
    svg_json=json.dumps(html[begin:end],ensure_ascii=False).replace('<','\\u003c')
    html=html[:begin]+html[end:]
    html=html.replace("root.dataset.ready='1';","root.dataset.ready='1';root.insertAdjacentHTML('afterbegin',"+svg_json+");")
    st.html(html,unsafe_allow_javascript=True)


def feature_figure(kind):
    if kind=='qc':
        drawing='<path d="M5 52 L25 48 L42 55 L57 43 L71 48 L87 14 L98 46 L117 40 L137 47 L157 38 L178 42 L198 35"/><circle cx="87" cy="14" r="5" stroke="#f3ba72" fill="#17202d"/><path d="M87 5 V67" stroke="#f3ba72" stroke-opacity=".3" stroke-dasharray="3 5"/>'
    elif kind=='spatial':
        drawing='<path d="M26 49 L82 18 L125 51 L180 24 M26 49 L125 51 M82 18 L180 24" stroke-opacity=".45"/>'+''.join(f'<circle cx="{x}" cy="{y}" r="5" fill="#132b40"/>' for x,y in [(26,49),(82,18),(125,51),(180,24)])
    else:
        drawing='<path d="M14 16 H125 M14 35 H160 M14 54 H94" stroke-opacity=".35" stroke-width="4"/><path d="M162 48 L174 59 L198 31" stroke="#8adbc4" stroke-width="3"/>'
    return f'<svg class="feature-figure" viewBox="0 0 210 72" aria-hidden="true"><g fill="none" stroke="#7eafd6" stroke-width="1.5">{drawing}</g></svg>'
