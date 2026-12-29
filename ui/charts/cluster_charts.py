"""Restaurant group charts: range-and-dot comparison, treemap, heatmap, 2D density, and PCA."""

from __future__ import annotations

from html import escape
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.analytics.insights import compute_density_grid, group_display_name
from ui.charts.chart_theme import (
    CHARCOAL,
    CLUSTER_PALETTE,
    CLUSTER_SYMBOLS,
    FACTORS,
    INK,
    PALETTE,
    PRIMARY,
    SURFACE,
    TEXT,
    _apply_clean_layout,
    frame,
)
from ui.theme.labels import action_name

STRENGTH_LABELS: list[str] = ["Demand", "Cost control", "Earnings", "Order mix", "Delivery potential"]


def _fmt_metric_value(key: str, value: float | None) -> str:
    if value is None or not np.isfinite(value):
        return "—"
    if key == "margin":
        return f"{value:.1f}%"
    if key == "gpi":
        return f"{value:.1f}"
    return f"{value:,.0f}"


def _axis_domain(stats: list[dict[str, Any]], key: str) -> tuple[float, float, float | None]:
    """Compute a readable padded axis domain covering every group's IQR (and 0 for margin)."""
    lo_vals: list[float] = []
    hi_vals: list[float] = []
    for g in stats:
        d = g[key]
        if d["q25"] is not None:
            lo_vals.append(float(d["q25"]))
        if d["q75"] is not None:
            hi_vals.append(float(d["q75"]))
    if not lo_vals or not hi_vals:
        return (0.0, 100.0, None) if key != "margin" else (-10.0, 20.0, 0.0)

    if key == "gpi":
        return (0.0, 100.0, None)
    if key == "margin":
        lo = min(0.0, min(lo_vals))
        hi = max(0.0, max(hi_vals))
        span = max(hi - lo, 10.0)
        pad = span * 0.16
        return (lo - pad, hi + pad, 0.0)
    # Monthly orders: start cleanly near zero or below lowest q25 with headroom
    lo = min(lo_vals)
    hi = max(hi_vals)
    span = max(hi - lo, 100.0)
    return (max(0.0, lo - span * 0.35), hi + span * 0.25, None)


def range_dot_comparison_html(stats: list[dict[str, Any]]) -> str:
    """Build a crisp responsive range-and-dot (25th–75th pct + median) comparison matrix."""
    if not stats:
        return '<div class="dq-rg-empty">No restaurants match the current filters.</div>'

    metric_specs = [
        ("margin", "Profit margin", "Middle 50% (25th–75th) & median"),
        ("gpi", "Growth score", "Out of 100"),
        ("orders", "Monthly orders", "Orders per month"),
    ]
    domains = {k: _axis_domain(stats, k) for k, _, _ in metric_specs}

    def _pct(val: float, lo: float, hi: float) -> float:
        return max(0.0, min(100.0, (val - lo) / max(hi - lo, 1e-9) * 100.0))

    header_cells = ['<div class="dq-rg-hdr-cell dq-rg-grp-col">Restaurant group</div>']
    for key, title, sub in metric_specs:
        lo, hi, zero = domains[key]
        ticks_html = (
            f'<span>{_fmt_metric_value(key, lo)}</span>'
            + (f'<span class="dq-rg-tick-zero" style="left:{_pct(zero, lo, hi):.2f}%">0%</span>' if zero is not None else "")
            + f'<span>{_fmt_metric_value(key, hi)}</span>'
        )
        header_cells.append(
            f'<div class="dq-rg-hdr-cell">'
            f'<div class="dq-rg-col-title">{escape(title)}</div>'
            f'<div class="dq-rg-col-sub">{escape(sub)}</div>'
            f'<div class="dq-rg-axis">{ticks_html}</div>'
            f'</div>'
        )

    rows_html: list[str] = []
    for idx, g in enumerate(stats):
        is_high_cost = "high-cost" in g["display_name"].lower() or (idx == 0 and len(stats) > 1)
        color = PRIMARY if is_high_cost else CHARCOAL
        count_txt = f"{g['count']:,} {'restaurant' if g['count'] == 1 else 'restaurants'}"
        loss_txt = f"{g['loss_count']:,} at a loss" if g["loss_count"] > 0 else "No losses"
        cells = [
            f'<div class="dq-rg-group">'
            f'<div class="dq-rg-name"><span class="dq-rg-swatch" style="background:{color};"></span>{escape(g["display_name"])}</div>'
            f'<div class="dq-rg-meta">{count_txt} ({g["share_pct"]:.0f}%) · {loss_txt}</div>'
            f'</div>'
        ]
        for key, title, _ in metric_specs:
            d = g[key]
            lo, hi, zero = domains[key]
            med = d["median"]
            q25, q75 = d["q25"], d["q75"]
            if med is None or q25 is None or q75 is None:
                cells.append(
                    f'<div class="dq-rg-cell" data-metric="{escape(title)}">'
                    f'<div class="dq-rg-track"><span class="dq-rg-na">No data</span></div>'
                    f'<div class="dq-rg-val">—</div>'
                    f'</div>'
                )
                continue

            left_pct = _pct(q25, lo, hi)
            right_pct = _pct(q75, lo, hi)
            width_pct = max(1.2, right_pct - left_pct)
            med_pct = _pct(med, lo, hi)
            zero_line = (
                f'<div class="dq-rg-zero" style="left:{_pct(zero, lo, hi):.2f}%;"></div>'
                if zero is not None
                else ""
            )
            tip = (
                f"{g['display_name']} — {title}\n"
                f"Median: {_fmt_metric_value(key, med)}\n"
                f"25th–75th pct: {_fmt_metric_value(key, q25)} to {_fmt_metric_value(key, q75)}\n"
                f"Mean: {_fmt_metric_value(key, d['mean'])}\n"
                f"Range: {_fmt_metric_value(key, d['min'])} to {_fmt_metric_value(key, d['max'])}"
            )
            val_cls = "dq-rg-val neg" if (key == "margin" and med < 0) else "dq-rg-val"
            cells.append(
                f'<div class="dq-rg-cell" data-metric="{escape(title)}" title="{escape(tip)}">'
                f'<div class="dq-rg-track">'
                f'{zero_line}'
                f'<div class="dq-rg-range" style="left:{left_pct:.2f}%;width:{width_pct:.2f}%;background:{color};"></div>'
                f'<div class="dq-rg-dot" style="left:{med_pct:.2f}%;background:{color};"></div>'
                f'</div>'
                f'<div class="{val_cls}">{_fmt_metric_value(key, med)}</div>'
                f'</div>'
            )
        rows_html.append(f'<div class="dq-rg-row">{"".join(cells)}</div>')

    legend = (
        '<div class="dq-rg-legend">'
        '<span><i class="dq-rg-leg-dot" style="background:#19191D;"></i>Median (middle restaurant)</span>'
        '<span><i class="dq-rg-leg-bar" style="background:#9CA3AF;"></i>Middle 50% range (25th–75th percentile)</span>'
        '<span><i class="dq-rg-leg-zero"></i>0% break-even line (margin)</span>'
        '</div>'
    )
    return f'<div class="dq-rg-wrap"><div class="dq-rg-header">{"".join(header_cells)}</div>{"".join(rows_html)}{legend}</div>'


def density_heatmap(df: pd.DataFrame) -> go.Figure:
    """2D density heatmap showing where restaurants concentrate by profit margin vs growth score."""
    grid = compute_density_grid(df, nbins_x=22, nbins_y=16)
    fig = go.Figure()
    if grid["valid_count"] == 0:
        return frame(fig, 340)

    x_edges = grid["x_edges"]
    y_edges = grid["y_edges"]
    x_centers = [(x_edges[i] + x_edges[i + 1]) / 2.0 for i in range(len(x_edges) - 1)]
    y_centers = [(y_edges[i] + y_edges[i + 1]) / 2.0 for i in range(len(y_edges) - 1)]
    z = np.array(grid["counts"], dtype=float)
    z_masked = np.where(z > 0, z, np.nan)

    fig.add_trace(
        go.Heatmap(
            x=x_centers,
            y=y_centers,
            z=z_masked,
            colorscale=[
                [0.0, "#FFF0ED"],
                [0.3, "#FFABA0"],
                [0.65, "#FF513F"],
                [1.0, "#19191D"],
            ],
            colorbar=dict(title="Restaurants", thickness=14, len=0.82),
            hoverongaps=False,
            hovertemplate=(
                "Profit margin: ~%{x:.1f}%<br>"
                "Growth score: ~%{y:.0f}/100<br>"
                "<b>%{z:.0f} restaurants</b> in this area<extra></extra>"
            ),
        )
    )
    if x_edges[0] < 0 < x_edges[-1]:
        fig.add_vline(x=0, line_width=1.5, line_dash="dash", line_color="#4B5563")
    frame(fig, 360)
    fig.update_layout(margin=dict(l=14, r=18, t=18, b=14))
    fig.update_xaxes(title="Profit margin", ticksuffix="%", showgrid=False)
    fig.update_yaxes(title="Growth score (0–100)", range=[0, 100], showgrid=False)
    return fig


def bubbles(df: pd.DataFrame) -> go.Figure:
    """Bubble scatter plot (moved to Model details for academic evaluation)."""
    fig = go.Figure()
    for i, (_, g) in enumerate(df.groupby("cluster_id", sort=True)):
        fig.add_scatter(
            x=g.margin * 100,
            y=g.gpi,
            mode="markers",
            name=group_display_name(str(g.cluster_label.iloc[0])),
            text=[escape(str(n)) for n in g.RestaurantName],
            customdata=g.orders,
            marker=dict(
                color=PALETTE[i % 6],
                opacity=0.55,
                size=g.orders.clip(lower=0),
                sizemode="area",
                sizeref=2 * max(df.orders.max(), 1) / 20**2,
                sizemin=3,
                line_width=0.4,
            ),
            hovertemplate="%{text}<br>Margin %{x:.1f}% · Score %{y:.1f}<br>%{customdata:,} orders<extra></extra>",
        )
    frame(fig, 355)
    fig.update_xaxes(title="Profit margin", ticksuffix="%")
    fig.update_yaxes(title="Growth score", range=[-3, 103])
    return fig


def cuisines(df: pd.DataFrame) -> go.Figure:
    """Interactive cuisine treemap showing count and share percentage labels."""
    counts = df["CuisineType"].fillna("Unknown").value_counts()
    colors = [PRIMARY, CHARCOAL, "#4F62B0", "#16804B", "#C5892E", "#7B5BA1", "#D97559", "#3B4252"]
    return frame(
        go.Figure(
            go.Treemap(
                labels=counts.index.tolist(),
                values=counts.tolist(),
                parents=[""] * len(counts),
                marker_colors=[colors[i % len(colors)] for i in range(len(counts))],
                textinfo="label+value+percent root",
                textfont=dict(color="white", size=13),
                tiling_pad=5,
                hovertemplate="<b>%{label}</b><br>%{value:,} restaurants · %{percentRoot:.1%} of selection<extra></extra>",
            )
        ),
        340,
    )


def strengths(df: pd.DataFrame) -> go.Figure:
    """Clean median comparison heatmap (0–100 scores across five named dimensions)."""
    grouped = df.groupby("cluster_id", sort=True)
    matrix = grouped[["comp_" + k for k in FACTORS]].median().T
    labels = [
        group_display_name(str(g.cluster_label.iloc[0])).replace(" Restaurants", "").replace(" ", "<br>")
        for _, g in grouped
    ]
    fig = frame(
        go.Figure(
            go.Heatmap(
                x=labels,
                y=STRENGTH_LABELS,
                z=matrix.to_numpy(),
                zmin=0,
                zmax=100,
                colorscale=[[0.0, "#FFE2D9"], [0.5, "#F1F3F6"], [1.0, "#87D6BA"]],
                showscale=True,
                colorbar=dict(title="Score", thickness=12, len=0.85, ticksuffix=""),
                texttemplate="%{z:.1f}",
                textfont=dict(color=INK, size=13),
                xgap=6,
                ygap=6,
                hovertemplate="%{x} · %{y}<br><b>%{z:.1f} / 100</b><extra></extra>",
            )
        ),
        310,
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=False)
    return fig


def chart_pca_clusters(
    df: pd.DataFrame,
    pc1_var: float,
    pc2_var: float,
    selected_id: str | None = None,
    currency: str = "NZD",
) -> go.Figure:
    """Interactive PCA cluster scatter plot (preserved in Model details)."""
    fig = go.Figure()
    if df.empty or "cluster_id" not in df.columns:
        return _apply_clean_layout(fig, height=420, title="Restaurant map")

    marker_size = 7.5 if len(df) > 250 else 11
    marker_alpha = 0.78 if len(df) > 250 else 0.92
    marker_line_w = 0.45 if len(df) > 250 else 1.1

    for i, cid in enumerate(sorted(df["cluster_id"].dropna().unique())):
        grp = df[df["cluster_id"] == cid]
        label = group_display_name(str(grp["cluster_label"].iloc[0]))
        color = CLUSTER_PALETTE[int(i) % len(CLUSTER_PALETTE)]
        symbol = CLUSTER_SYMBOLS[int(i) % len(CLUSTER_SYMBOLS)]

        custom = np.column_stack(
            [
                grp["RestaurantID"].astype(str).values,
                grp["RestaurantName"].astype(str).values,
                (grp["margin"].fillna(0.0).values * 100.0),
                grp["gpi"].fillna(0.0).values,
                grp["action_code"].map(action_name).values,
                grp["Subregion"].astype(str).values,
                grp["total_revenue"].fillna(0.0).values,
            ]
        )
        fig.add_trace(
            go.Scatter(
                x=grp["pc1"],
                y=grp["pc2"],
                mode="markers",
                name=f"Group {int(cid)+1}: {label} ({len(grp):,})",
                marker=dict(
                    size=marker_size,
                    color=color,
                    symbol=symbol,
                    line=dict(color=SURFACE, width=marker_line_w),
                    opacity=marker_alpha,
                ),
                customdata=custom,
                hovertemplate=(
                    "<b>%{customdata[1]}</b> · ID %{customdata[0]}<br>"
                    "Region: %{customdata[5]}<br>"
                    "Growth score: %{customdata[3]:.2f} · Margin: %{customdata[2]:.2f}%<br>"
                    f"Revenue: {currency} %{{customdata[6]:,.2f}}<br>"
                    "Action: %{customdata[4]}<extra></extra>"
                ),
            )
        )

    if selected_id:
        sel = df[df["RestaurantID"].astype(str) == str(selected_id)]
        if not sel.empty and sel["pc1"].notna().any():
            sr = sel.iloc[0]
            fig.add_trace(
                go.Scatter(
                    x=[sr["pc1"]],
                    y=[sr["pc2"]],
                    mode="markers",
                    name="Selected",
                    marker=dict(
                        size=18,
                        color="rgba(0,0,0,0)",
                        line=dict(color=PRIMARY, width=3.0),
                        symbol="circle",
                    ),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
            fig.add_annotation(
                x=sr["pc1"],
                y=sr["pc2"],
                text=f"<b>{sr['RestaurantName']}</b>",
                showarrow=True,
                arrowhead=2,
                arrowsize=0.9,
                arrowwidth=1.4,
                arrowcolor=PRIMARY,
                ax=0,
                ay=-30,
                bgcolor="rgba(255,255,255,0.94)",
                bordercolor=PRIMARY,
                borderwidth=1.2,
                borderpad=4,
                font=dict(size=11.5, color=TEXT, family="Inter, sans-serif"),
            )

    _apply_clean_layout(fig, height=440, title="Operating groups map")
    fig.update_layout(
        plot_bgcolor="#FAFBFD",
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="left", x=0, font=dict(size=12)),
        margin=dict(l=54, r=24, t=44, b=88),
    )
    fig.update_xaxes(title=f"PC1 ({pc1_var*100:.1f}% variance explained)")
    fig.update_yaxes(title=f"PC2 ({pc2_var*100:.1f}% variance explained)")
    return fig
