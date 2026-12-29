"""Dashboard visual charts (regional columns, score histogram, stacked recommendations)."""

from __future__ import annotations

from html import escape

import numpy as np
import plotly.graph_objects as go

from ui.charts.chart_theme import BLUE, CORAL, GREEN, INK, RED, frame
from ui.theme.labels import action_name


def region(rows):
    names,values,labels = zip(*rows)
    high,low = max(0,max(values)),min(0,min(values))
    pad=(high-low or 1)*.27
    fig=frame(go.Figure(go.Bar(x=[escape(s).replace(" ","<br>") for s in names],y=values,
        text=labels,textposition="outside",textfont=dict(size=12,color=INK),cliponaxis=False,
        marker=dict(cornerradius=6,color=[RED if v<0 else CORAL if v==high else "#FFAB98" for v in values]),
        hovertemplate="%{x} · %{text}<extra></extra>")),170)
    fig.update_layout(bargap=.46,margin=dict(l=2,r=2,t=4,b=2))
    fig.update_yaxes(range=[low-(pad if low<0 else 0),high+pad],showticklabels=False,nticks=4)
    fig.update_xaxes(tickangle=0,tickfont_size=11,showgrid=False)
    return fig


def histogram(df):
    counts,_=np.histogram(df.gpi.dropna(),bins=np.arange(0,101,10))
    fig=frame(go.Figure(go.Bar(x=list(range(5,100,10)),y=counts.tolist(),
        marker=dict(color=BLUE,cornerradius=4),customdata=[f"{i} to <{i+10}" if i<90 else "90 to 100" for i in range(0,100,10)],
        hovertemplate="Score %{customdata}<br>%{y:,} restaurants<extra></extra>")),230)
    fig.update_layout(bargap=.08)
    fig.update_xaxes(range=[0,100],dtick=20,title="Growth score",showgrid=False)
    fig.update_yaxes(title="Restaurants",rangemode="tozero")
    return fig


def actions(df):
    colors={"REVIEW_EXPANSION":GREEN,"OPTIMIZE":BLUE,"REBALANCE":"#B67415","HOLD":RED}
    counts=df.action_code.fillna("INSUFFICIENT_DATA").value_counts()
    pieces,labels=[],[]
    for code,n in counts.items():
        pct=100*n/len(df)
        color=colors.get(code,INK)
        pieces.append(f'<div style="width:{pct}%;background:{color}"></div>')
        labels.append(f'<div class="vi-key"><i style="background:{color}"></i>{escape(action_name(code))}<b>{n:,} · {pct:.1f}%</b></div>')
    return '<div class="vi-stack">'+''.join(pieces)+'</div>'+''.join(labels)
