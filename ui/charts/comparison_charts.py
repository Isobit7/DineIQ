"""Restaurant comparison charts (dumbbell gap plot and paired channel profit bars)."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from ui.charts.chart_theme import (
    CHARCOAL,
    CORAL,
    FACTORS,
    INK,
    PRIMARY,
    SHORT,
    _apply_clean_layout,
    frame,
)


def gaps(a,b):
    fig=go.Figure()
    va,vb=([float(r["comp_"+k]) for k in FACTORS] for r in (a,b))
    for label,x,y in zip(SHORT,va,vb):
        fig.add_scatter(x=[x,y],y=[label,label],mode="lines",line=dict(color="#CBD0D9",width=4),showlegend=False,hoverinfo="skip")
    for vals,name,color,symbol in [(va,"A",CORAL,"circle"),(vb,"B",INK,"diamond-open")]:
        fig.add_scatter(x=vals,y=SHORT,mode="markers",name=name,
            marker=dict(size=11 if name=="A" else 14,color=color,symbol=symbol,line_width=2),
            hovertemplate=name+" · %{y} · %{x:.1f}/100<extra></extra>")
    frame(fig,300)
    fig.update_xaxes(range=[-5,105],dtick=20)
    fig.update_yaxes(autorange="reversed")
    return fig


def chart_comparison_channels(
    row_a: dict[str, Any],
    row_b: dict[str, Any],
    label_a: str,
    label_b: str,
    currency: str = "NZD",
) -> go.Figure:
    channels = ["In-store", "Uber Eats", "DoorDash", "Self-delivery"]
    prof_a = [
        float(row_a.get("InStoreNetProfit", 0) or 0),
        float(row_a.get("UberEatsNetProfit", 0) or 0),
        float(row_a.get("DoorDashNetProfit", 0) or 0),
        float(row_a.get("SelfDeliveryNetProfit", 0) or 0),
    ]
    prof_b = [
        float(row_b.get("InStoreNetProfit", 0) or 0),
        float(row_b.get("UberEatsNetProfit", 0) or 0),
        float(row_b.get("DoorDashNetProfit", 0) or 0),
        float(row_b.get("SelfDeliveryNetProfit", 0) or 0),
    ]
    fig = go.Figure()
    fig.add_trace(go.Bar(name=label_a, x=channels, y=prof_a, marker=dict(color=PRIMARY, cornerradius=6)))
    fig.add_trace(go.Bar(name=label_b, x=channels, y=prof_b, marker=dict(color=CHARCOAL, cornerradius=6)))
    _apply_clean_layout(fig, height=320, title=f"Profit by sales channel ({currency})")
    fig.update_layout(barmode="group", bargap=0.28, legend=dict(orientation="h", y=-0.22, x=0))
    fig.update_yaxes(title=f"Net profit ({currency})")
    fig.update_xaxes(title="", showgrid=False)
    return fig
