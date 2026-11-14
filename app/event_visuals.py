"""Evidence-focused visual primitives; all marks come from saved observations."""
from html import escape
import math

import altair as alt
import pandas as pd


COLORS = dict(background='#0c1725', surface='#122235', text='#e5edf5',
              observation='#70d3c5', action='#82b5ff', caution='#e4b877')


def history_frame(rows):
    data = pd.DataFrame(rows).copy()
    if data.empty or 'time' not in data:
        return pd.DataFrame(columns=['time', 'time_key', 'temp_c', 'neighbor_temp_v2', 'residual'])
    data['time'] = pd.to_datetime(data.time, utc=True, errors='coerce')
    data = data.dropna(subset=['time']).sort_values('time')
    for field in ['temp_c', 'neighbor_temp_v2']:
        data[field] = pd.to_numeric(data[field], errors='coerce') if field in data else float('nan')
        data[field] = data[field].where(data[field].map(lambda v: pd.isna(v) or math.isfinite(v)))
    data['time_key'] = data.time.map(lambda v: v.isoformat())
    data['time_label'] = data.time.dt.strftime('%Y-%m-%d %H:%M')
    data['residual'] = data.temp_c - data.neighbor_temp_v2
    gap = data.time.diff().gt(pd.Timedelta(minutes=90))
    for field in ['temp_c', 'neighbor_temp_v2', 'residual']:
        data[field + '_segment'] = (gap | data[field].isna() | data[field].shift().isna()).cumsum()
    return data


def evidence_times(item, start, end):
    """Only use timestamps in structured evidence, never model prose."""
    result = item.get('result', {})
    rows = result.get('observations', [])
    values = [r.get('time') for r in rows if isinstance(r, dict)]
    if result.get('time'):
        values.append(result['time'])
    times = pd.to_datetime(pd.Series(values, dtype='object'), utc=True, errors='coerce').dropna()
    return sorted(set(t for t in times if pd.Timestamp(start) <= t <= pd.Timestamp(end)))


def evidence_chart(data, event, selected_time=None, focus_times=()):
    x = alt.X('time:T', title=None, scale=alt.Scale(type='utc'),
              axis=alt.Axis(format='%m-%d %H:%M', tickCount=4, labelAngle=0))
    colors = alt.Scale(domain=['本站气温', '邻站参考'], range=['#70d3c5', '#98b4d8'])
    series = []
    for field, label in [('temp_c', '本站气温'), ('neighbor_temp_v2', '邻站参考')]:
        part = data[['time', field, field + '_segment']].rename(columns={field: 'value', field + '_segment': 'segment'})
        part['series'] = label
        series.append(part)
    long = pd.concat(series, ignore_index=True)
    line = alt.Chart(long).mark_line(strokeWidth=2.3).encode(
        x=x, y=alt.Y('value:Q', title='气温 °C', scale=alt.Scale(zero=False)),
        color=alt.Color('series:N', scale=colors, title=None, legend=alt.Legend(orient='top')),
        detail=['series:N', 'segment:N'])
    window = pd.DataFrame({'time': [pd.Timestamp(event['start'])], 'end': [pd.Timestamp(event['end'])]})
    shade = alt.Chart(window).mark_rect(color='#e4b877', opacity=.09).encode(x=x, x2='end:T')
    hit = alt.selection_point(name='observed_time', fields=['time_key'], nearest=True,
                              on='click', clear=False, empty=False)
    points = alt.Chart(data).mark_circle(size=42, opacity=.55, color='#70d3c5').encode(
        x=x, y=alt.Y('temp_c:Q', title='气温 °C'),
        tooltip=[alt.Tooltip('time_label:N', title='时间 UTC'),
                 alt.Tooltip('temp_c:Q', title='本站 °C', format='.1f'),
                 alt.Tooltip('neighbor_temp_v2:Q', title='邻站 °C', format='.1f'),
                 alt.Tooltip('residual:Q', title='温差 °C', format='.1f')]).add_params(hit)
    extent = alt.Chart(data[['time']]).mark_rule(opacity=0).encode(x=x)
    top = extent + shade + line + points
    base = alt.Chart(data)
    residual = base.mark_line(color='#e4b877', strokeWidth=1.8).encode(
        x=x, y=alt.Y('residual:Q', title='温差 °C', scale=alt.Scale(zero=True)),
        detail='residual_segment:N',
        tooltip=[alt.Tooltip('time_label:N', title='时间 UTC'), alt.Tooltip('residual:Q', title='本站 − 邻站 °C', format='.1f')])
    zero = alt.Chart(pd.DataFrame({'zero':[0]})).mark_rule(color='#71859b',strokeDash=[3,4]).encode(y='zero:Q')
    bottom = extent + shade + zero + residual
    if focus_times:
        marks = alt.Chart(pd.DataFrame({'time':focus_times})).mark_rule(color='#82b5ff',opacity=.3,strokeWidth=2).encode(x=x)
        top += marks
        bottom += marks
    if selected_time:
        cursor = alt.Chart(pd.DataFrame({'time':[pd.Timestamp(selected_time)]})).mark_rule(color='#ecf4fc',opacity=.85,strokeDash=[4,3]).encode(x=x)
        top += cursor
        bottom += cursor
    def styled(chart,height):
        return chart.properties(height=height,background=COLORS['background']).configure_view(stroke=None).configure_axis(
            labelFontSize=11,titleFontSize=12,labelColor='#adbdce',titleColor='#adbdce',
            gridColor='#233346',gridOpacity=.65,domain=False,tickColor='#3b5067').configure_axisY(
            minExtent=40,maxExtent=40).configure_legend(labelFontSize=12,labelColor='#c8d6e4',padding=8)
    # Separate responsive views avoid concat's child width extending past the card.
    # Identical complete timestamp extents, Y-axis extents and cursor align their timelines.
    return styled(top,220),styled(bottom,85)


def sparkline_svg(rows):
    """Small time-scaled trace with explicit gaps; no fabricated or interpolated points."""
    data = history_frame(rows)
    if data.empty or data.temp_c.notna().sum() < 2:
        return '<span class="trace-unavailable">有效气温点不足</span>'
    low, high = data.temp_c.min(), data.temp_c.max()
    total = max((data.time.max() - data.time.min()).total_seconds(), 1)
    paths = []
    for _, part in data[data.temp_c.notna()].groupby('temp_c_segment'):
        coords = []
        for row in part.itertuples():
            x = 2 + (row.time-data.time.min()).total_seconds()/total*196
            y = 22 - (row.temp_c-low)/(high-low if high>low else 1)*18
            coords.append(f'{x:.1f},{y:.1f}')
        paths.append('<polyline points="'+' '.join(coords)+'"/>')
    return '<svg viewBox="0 0 200 26" role="img" aria-label="事件气温趋势" class="event-spark"><g fill="none" stroke="currentColor" stroke-width="1.5">'+''.join(paths)+'</g></svg>'


def workflow_html(report, saved, running=False):
    states = [('发现异常', True), ('AI 取证', bool(report)), ('人工复核', bool(saved)), ('结论归档', bool(saved))]
    active = 3 if saved else 2 if report else 1
    return '<div class="event-workflow" aria-label="事件处理进度">'+''.join(
        f'<span class="{"complete" if done else "active" if i==active else "upcoming"}"><i>{"✓" if done else i+1}</i>{escape(label)}{"中" if running and i==1 else ""}</span>'
        for i,(label,done) in enumerate(states))+'</div>'
