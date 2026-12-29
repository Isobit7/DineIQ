"""Technical ML model evaluation charts (candidates, elbow, dendrogram, PCA, heatmap, sensitivity)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.cluster.hierarchy import dendrogram as scipy_dendrogram

from ui.charts.chart_theme import (
    CHARCOAL,
    POS,
    PRIMARY,
    TEXT,
    _apply_clean_layout,
)


def chart_model_candidates(candidates_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if candidates_df.empty:
        return _apply_clean_layout(fig, height=290, title="Candidate silhouette by k")
    for algo, color, sym in (("kmeans", PRIMARY, "circle"), ("ward", CHARCOAL, "diamond")):
        sub = candidates_df[candidates_df["algorithm"] == algo].sort_values("k")
        if not sub.empty:
            fig.add_trace(
                go.Scatter(
                    x=sub["k"],
                    y=sub["silhouette"],
                    mode="lines+markers",
                    name=algo.upper(),
                    line=dict(color=color, width=2.2),
                    marker=dict(size=9, symbol=sym),
                    hovertemplate=f"{algo.upper()} k=%{{x}}<br>Silhouette: %{{y:.4f}}<extra></extra>",
                )
            )
    sel = candidates_df[candidates_df["selected"].astype(bool)] if "selected" in candidates_df.columns else pd.DataFrame()
    if not sel.empty:
        sr = sel.iloc[0]
        fig.add_trace(
            go.Scatter(
                x=[sr["k"]],
                y=[sr["silhouette"]],
                mode="markers",
                name="Selected model",
                marker=dict(size=16, color="rgba(0,0,0,0)", line=dict(color=POS, width=2.8)),
            )
        )
    _apply_clean_layout(fig, height=315, title="Silhouette score across candidate models")
    fig.update_xaxes(title="Number of clusters (k)", dtick=1)
    fig.update_yaxes(title="Silhouette score")
    fig.update_layout(legend=dict(orientation="h", y=-0.26, x=0), margin=dict(l=52, r=20, t=42, b=82))
    return fig


def chart_elbow_inertia(candidates_df: pd.DataFrame) -> go.Figure:
    sub = candidates_df[candidates_df["algorithm"] == "kmeans"].sort_values("k")
    fig = go.Figure()
    if not sub.empty and sub["inertia"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=sub["k"],
                y=sub["inertia"],
                mode="lines+markers",
                name="K-Means Inertia",
                line=dict(color=CHARCOAL, width=2.2),
                marker=dict(size=8, color=PRIMARY),
            )
        )
    _apply_clean_layout(fig, height=315, title="K-Means elbow curve (inertia)")
    fig.update_xaxes(title="Number of clusters (k)", dtick=1)
    fig.update_yaxes(title="Within-cluster SSE")
    fig.update_layout(margin=dict(l=52, r=20, t=42, b=82))
    return fig


def chart_dendrogram(dendro_data: dict[str, Any]) -> go.Figure:
    fig = go.Figure()
    if not dendro_data.get("available"):
        return _apply_clean_layout(fig, height=300, title="Ward dendrogram (unavailable)")
    z = np.asarray(dendro_data["linkage"], dtype=float)
    labels = dendro_data.get("leaf_labels")
    truncate = bool(dendro_data.get("truncated", False))
    ddata = scipy_dendrogram(
        z,
        labels=labels if not truncate else None,
        truncate_mode="lastp" if truncate else None,
        p=30 if truncate else 0,
        no_plot=True,
    )
    for xs, ys in zip(ddata["icoord"], ddata["dcoord"]):
        fig.add_trace(
            go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=CHARCOAL, width=1.4), hoverinfo="skip", showlegend=False)
        )
    tick_locs = [5 + 10 * i for i in range(len(ddata["ivl"]))]
    fig.update_xaxes(tickvals=tick_locs, ticktext=ddata["ivl"], tickangle=-60, tickfont=dict(size=8))
    _apply_clean_layout(fig, height=350, title="Ward hierarchical dendrogram" + (" (top 30 merges)" if truncate else ""))
    fig.update_yaxes(title="Euclidean Distance (Retained PCs)")
    fig.update_layout(margin=dict(l=48, r=20, t=42, b=95))
    return fig


def chart_pca_variance(pca_var_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if pca_var_df.empty:
        return _apply_clean_layout(fig, height=280, title="PCA explained variance")
    fig.add_trace(
        go.Bar(
            x=pca_var_df["component"],
            y=pca_var_df["explained_variance_ratio"] * 100.0,
            name="Individual (%)",
            marker_color=[PRIMARY if r else "#D4D6DC" for r in pca_var_df["retained"]],
        )
    )
    fig.add_trace(
        go.Scatter(
            x=pca_var_df["component"],
            y=pca_var_df["cumulative_variance_ratio"] * 100.0,
            name="Cumulative (%)",
            mode="lines+markers",
            line=dict(color=CHARCOAL, width=2.2),
        )
    )
    fig.add_hline(y=90.0, line_dash="dash", line_color="#6B7280", annotation_text="90% target", annotation_position="bottom right")
    _apply_clean_layout(fig, height=310, title="PCA explained variance (coral = retained)")
    fig.update_yaxes(title="Variance Explained (%)", range=[0, 105])
    fig.update_layout(legend=dict(orientation="h", y=-0.24, x=0), margin=dict(l=48, r=20, t=42, b=68))
    return fig


def chart_pca_loadings(loadings_df: pd.DataFrame, component: str = "PC1", top_n: int = 10) -> go.Figure:
    sub = loadings_df[loadings_df["component"] == component].head(top_n).iloc[::-1]
    fig = go.Figure(
        go.Bar(
            x=sub["loading"],
            y=sub["feature"],
            orientation="h",
            marker_color=[PRIMARY if v >= 0 else CHARCOAL for v in sub["loading"]],
            hovertemplate="%{y}<br>Loading: %{x:.4f}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, height=320, title=f"Top {len(sub)} feature loadings — {component}")
    fig.update_xaxes(title="Signed Loading", zeroline=True, zerolinecolor=CHARCOAL)
    fig.update_yaxes(title="", showgrid=False, automargin=True)
    return fig


def chart_cluster_profile_heatmap(profiles_df: pd.DataFrame) -> go.Figure:
    metrics = [
        ("gpi_median", "Growth score"),
        ("margin_median", "Margin (%)"),
        ("growth_rate_median", "Reg. growth (%)"),
        ("cost_burden_median", "Costs (%)"),
        ("agg_all_median", "App orders (%)"),
        ("orders_median", "Orders/mo"),
        ("AOV_median", "Avg order"),
    ]
    avail = [(col, lbl) for col, lbl in metrics if col in profiles_df.columns]
    if profiles_df.empty or not avail:
        return _apply_clean_layout(go.Figure(), height=240, title="Group medians")

    y_labels = [
        f"G{int(r['cluster_id'])+1}: {str(r['cluster_label'])} (n={int(r['branch_count'])})"
        for _, r in profiles_df.iterrows()
    ]
    z_norm, text_mat = [], []
    for col, lbl in avail:
        vals = pd.to_numeric(profiles_df[col], errors="coerce").to_numpy(dtype=float)
        mn, mx = np.nanmin(vals), np.nanmax(vals)
        norm = (vals - mn) / (mx - mn) if np.isfinite(mx - mn) and (mx - mn) > 1e-12 else np.full_like(vals, 0.5)
        z_norm.append(norm)
        row_txt = []
        for v in vals:
            if not np.isfinite(v):
                row_txt.append("N/A")
            elif "(%)" in lbl:
                row_txt.append(f"{v*100:.1f}%")
            elif "Orders" in lbl:
                row_txt.append(f"{v:,.0f}")
            else:
                row_txt.append(f"{v:.1f}")
        text_mat.append(row_txt)

    fig = go.Figure(
        go.Heatmap(
            z=np.array(z_norm).T,
            x=[lbl for _, lbl in avail],
            y=y_labels,
            text=np.array(text_mat).T,
            texttemplate="%{text}",
            textfont=dict(size=12, color=TEXT),
            colorscale=[[0.0, "#F4F5F7"], [0.5, "#FFC4BD"], [1.0, "#FF6E5E"]],
            showscale=False,
            hovertemplate="%{y}<br>%{x}: %{text}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, height=max(220, 68 * len(y_labels) + 92), title="Group median comparison")
    fig.update_yaxes(automargin=True)
    fig.update_layout(margin=dict(l=16, r=16, t=42, b=36))
    return fig


def chart_sensitivity(sens_df: pd.DataFrame) -> go.Figure:
    if sens_df.empty:
        return _apply_clean_layout(go.Figure(), height=260, title="Effect of changing score weights")
    ordered = sens_df.sort_values("action_changes", ascending=True)
    fig = go.Figure(
        go.Bar(
            y=ordered["scenario"],
            x=ordered["action_changes"],
            orientation="h",
            marker_color=CHARCOAL,
            text=[
                f"{int(c)} flips (ρ={r:.3f})"
                for c, r in zip(ordered["action_changes"], ordered["spearman_rho"].fillna(0))
            ],
            textposition="outside",
            cliponaxis=False,
        )
    )
    _apply_clean_layout(fig, height=340, title="Effect of changing score weights (±5pp & no-delivery)")
    fig.update_xaxes(title="Restaurants changing recommended action", rangemode="tozero")
    fig.update_yaxes(title="", showgrid=False, automargin=True)
    fig.update_layout(margin=dict(l=16, r=104, t=42, b=38))
    return fig
