"""Restaurant details charts (score gauge, waterfall bridge, order mix donut, radar, channel profit)."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from ui.charts.chart_theme import (
    BORDER,
    CHARCOAL,
    CORAL,
    GREEN,
    INK,
    NEG,
    PALETTE,
    POS,
    PRIMARY,
    SURFACE,
    TEXT,
    TEXT_MUTED,
    _apply_clean_layout,
    frame,
    style_chart,
)


def gauge(score):
    if score is None or not math.isfinite(float(score)):
        return ""
    pct=min(100,max(0,float(score)))
    return f'<div aria-hidden="true" class="vi-arc" style="--fill:{pct*1.8}deg"></div>'


def waterfall(row):
    revenue=float(row["total_revenue"])
    costs=[-float(row[k]) for k in ("estimated_cogs_dollars","estimated_opex_dollars","estimated_commission_dollars","SD_DeliveryTotalCost")]
    profit=float(row["total_profit"])
    delta=profit-revenue-sum(costs)
    names=["Sales","Food","Overheads","App fees","Delivery"]
    vals=[revenue,*costs]
    if abs(delta)>.00001:
        names.append("Other")
        vals.append(delta)
    fig=frame(go.Figure(go.Waterfall(x=names+["Net profit"],y=vals+[profit],
        measure=["absolute"]+["relative"]*(len(vals)-1)+["total"],
        decreasing_marker_color=CORAL,increasing_marker_color=GREEN,totals_marker_color=INK,
        connector_line_color="#A1A6AE",hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>")),310)
    fig.update_xaxes(showgrid=False)
    return fig


def channels(rows):
    return frame(go.Figure(go.Pie(labels=[r["channel"] for r in rows],values=[r["orders"] for r in rows],
        hole=.61,sort=False,marker=dict(colors=PALETTE,line_color="white",line_width=2),
        textinfo="percent",textposition="inside",hovertemplate="%{label} · %{value:,} orders<extra></extra>")),310).update_layout(legend_y=-.04)


def chart_gpi_radar(
    branch_components: dict[str, float],
    cohort_medians: dict[str, float],
    branch_label: str,
    compare_components: dict[str, float] | None = None,
    compare_label: str | None = None,
    height: int = 365,
) -> go.Figure:
    axes = [
        ("growth", "Demand &<br>orders"),
        ("cost", "Cost<br>Control"),
        ("quality", "Profit<br>per order"),
        ("balance", "Order<br>mix"),
        ("logistics", "Delivery<br>Potential"),
    ]
    theta = [lbl for _, lbl in axes] + [axes[0][1]]

    def _r(d: dict[str, float]) -> list[float]:
        vals = [float(d.get(k, 0.0) or 0.0) for k, _ in axes]
        return vals + [vals[0]]

    fig = go.Figure()
    if cohort_medians:
        fig.add_trace(
            go.Scatterpolar(
                r=_r(cohort_medians),
                theta=theta,
                name="All restaurants median",
                line=dict(color="#9CA3AF", width=1.8, dash="dash"),
                fill="none",
                hovertemplate="%{theta}: %{r:.1f}/100<extra>Portfolio Median</extra>",
            )
        )

    fig.add_trace(
        go.Scatterpolar(
            r=_r(branch_components),
            theta=theta,
            name=branch_label,
            line=dict(color=PRIMARY, width=2.6),
            fill="toself",
            fillcolor="rgba(255, 81, 63, 0.16)",
            hovertemplate="%{theta}: %{r:.1f}/100<extra>" + branch_label + "</extra>",
        )
    )

    if compare_components is not None and compare_label:
        fig.add_trace(
            go.Scatterpolar(
                r=_r(compare_components),
                theta=theta,
                name=compare_label,
                line=dict(color=CHARCOAL, width=2.4),
                fill="toself",
                fillcolor="rgba(25, 25, 29, 0.10)",
                hovertemplate="%{theta}: %{r:.1f}/100<extra>" + compare_label + "</extra>",
            )
        )

    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[0, 25, 50, 75, 100],
                gridcolor=BORDER,
                tickfont=dict(size=10, color=TEXT_MUTED),
            ),
            angularaxis=dict(gridcolor=BORDER, tickfont=dict(size=11, color=TEXT)),
            bgcolor=SURFACE,
        ),
        height=height,
        margin=dict(l=68, r=68, t=44, b=82),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5, font=dict(size=11.5)),
        showlegend=True,
    )
    style_chart(fig)
    return fig


def chart_channel_profit_zero_line(
    channel_rows: list[dict[str, Any]],
    currency: str = "NZD",
) -> go.Figure:
    """Simple horizontal profit bar chart with bold zero baseline; losses extend left in red."""
    ordered = list(reversed(channel_rows))
    names = [str(r["channel"]) for r in ordered]
    profs = [float(r["profit"]) for r in ordered]
    colors = [NEG if p < 0 else (POS if p > 0 else "#9CA3AF") for p in profs]
    labels = [f"{'-' if p < 0 else ''}{currency} {abs(p):,.0f}" for p in profs]

    max_abs = max((abs(p) for p in profs), default=1.0)
    pad = max(max_abs * 0.34, 1.0)

    fig = go.Figure(
        go.Bar(
            x=profs,
            y=names,
            orientation="h",
            marker=dict(color=colors, cornerradius=6),
            text=labels,
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=12, color=TEXT),
            hovertemplate="<b>%{y}</b><br>Net profit: " + currency + " %{x:,.2f}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, height=250, title=f"Net profit by ordering channel ({currency})")
    fig.add_vline(x=0, line_width=2, line_color=CHARCOAL)
    fig.update_xaxes(
        title=f"Net profit ({currency}) — left of 0 is a loss",
        range=[min(-pad * 0.35, min(profs) - pad), max(pad * 0.35, max(profs) + pad)] if any(p < 0 for p in profs) else [0, max_abs + pad],
        showgrid=True,
        gridcolor="#ECEDF0",
    )
    fig.update_yaxes(title="", showgrid=False, automargin=True)
    fig.update_layout(margin=dict(l=16, r=24, t=42, b=46))
    return fig


def chart_channel_breakdown(row: dict[str, Any], currency: str = "NZD") -> go.Figure:
    channels = ["In-store", "Uber Eats", "DoorDash", "Self-delivery"]
    revs = [
        float(row.get("InStoreRevenue", 0) or 0),
        float(row.get("UberEatsRevenue", 0) or 0),
        float(row.get("DoorDashRevenue", 0) or 0),
        float(row.get("SelfDeliveryRevenue", 0) or 0),
    ]
    profs = [
        float(row.get("InStoreNetProfit", 0) or 0),
        float(row.get("UberEatsNetProfit", 0) or 0),
        float(row.get("DoorDashNetProfit", 0) or 0),
        float(row.get("SelfDeliveryNetProfit", 0) or 0),
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name=f"Revenue ({currency})",
            x=channels,
            y=revs,
            marker=dict(color=CHARCOAL, cornerradius=6),
            hovertemplate=f"%{{x}}<br>Revenue: {currency} %{{y:,.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Profit ({currency})",
            x=channels,
            y=profs,
            marker=dict(color=[PRIMARY if p >= 0 else NEG for p in profs], cornerradius=6),
            hovertemplate=f"%{{x}}<br>Profit: {currency} %{{y:,.2f}}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, height=300, title="Revenue vs profit by sales channel")
    fig.update_layout(barmode="group", bargap=0.28, legend=dict(orientation="h", y=-0.22, x=0.0))
    fig.update_yaxes(title=f"Amount ({currency})")
    fig.update_xaxes(title="", showgrid=False)
    return fig
