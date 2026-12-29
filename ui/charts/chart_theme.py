"""Shared Plotly theme, palettes, layout helpers, and grouped column builder."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

from ui.theme.colors import (
    BLUE,
    BORDER,
    CHARCOAL,
    COLORS,
    NEG,
    POS,
    PRIMARY,
    SIDEBAR_BG,
    SURFACE,
    TEXT,
    TEXT_MUTED,
)

CORAL = "#FA5946"
INK = "#272832"
GREEN = "#148460"
RED = "#BF3246"
PALETTE: list[str] = [CORAL, INK, BLUE, GREEN, "#D49536", "#9569B3"]
CLUSTER_PALETTE: list[str] = [PRIMARY, CHARCOAL, "#4B5563", "#E07A5F", POS, "#6B7280", "#B45309", "#374151"]
CLUSTER_SYMBOLS: list[str] = ["circle", "diamond", "square", "triangle-up", "cross", "x", "star", "hexagon"]

FACTORS: list[str] = ["growth", "cost", "quality", "balance", "logistics"]
SHORT: list[str] = ["Demand", "Costs", "Earnings", "Order mix", "Delivery"]

ACTION_ORDER: list[str] = ["REVIEW_EXPANSION", "OPTIMIZE", "REBALANCE", "HOLD"]
ACTION_COLORS: dict[str, str] = {
    "REVIEW_EXPANSION": POS,
    "OPTIMIZE": "#374151",
    "REBALANCE": PRIMARY,
    "HOLD": NEG,
    "INSUFFICIENT_DATA": "#9CA3AF",
}


def style_chart(fig: Any) -> Any:
    """Apply clean coral/charcoal Plotly layout on crisp white card surface."""
    fig.update_layout(
        colorway=COLORS,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(color=TEXT, family="Inter, Manrope, -apple-system, Segoe UI, sans-serif", size=12),
        hoverlabel=dict(bgcolor=SIDEBAR_BG, font_color="#FFFFFF", font_size=12, bordercolor=SIDEBAR_BG),
    )
    fig.update_xaxes(gridcolor="#ECEDF0", linecolor=BORDER, zerolinecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#ECEDF0", linecolor=BORDER, zerolinecolor="#CBD5E1")
    return fig


def _apply_clean_layout(fig: go.Figure, height: int = 330, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(family="Inter, sans-serif", size=15, color=TEXT),
            x=0,
            xanchor="left",
        )
        if title
        else None,
        height=height,
        margin=dict(l=46, r=22, t=42 if title else 18, b=46),
    )
    style_chart(fig)
    return fig


def frame(fig: go.Figure, height: int = 310) -> go.Figure:
    """Apply compact frame styling used by dashboard, group, and comparison charts."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=14, t=16, b=10),
        font=dict(family="Arial, sans-serif", size=12, color=INK),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", y=-0.23, yanchor="top", font_size=11),
        dragmode=False,
        hoverlabel=dict(bgcolor="white"),
    )
    for update in (fig.update_xaxes, fig.update_yaxes):
        update(automargin=True, gridcolor="#EDF0F3", zerolinecolor="#ABB1BC", fixedrange=True)
    return fig


def show(fig: go.Figure) -> None:
    """Render a Plotly figure consistently with mode bar and zoom disabled."""
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False, "scrollZoom": False})


def columns(series: list[tuple[str, list[float]]], labels: list[str]) -> go.Figure:
    """Render side-by-side grouped columns for two or more series."""
    fig = go.Figure()
    for i, (name, vals) in enumerate(series):
        fig.add_bar(
            name=name,
            x=labels,
            y=vals,
            marker=dict(color=PALETTE[i % 6], cornerradius=4),
            hovertemplate="%{x}<br>%{y:,.2f}<extra>%{fullData.name}</extra>",
        )
    frame(fig)
    fig.update_layout(barmode="group", bargap=0.33, bargroupgap=0.07)
    fig.update_xaxes(showgrid=False)
    return fig


__all__ = [
    "ACTION_COLORS",
    "ACTION_ORDER",
    "BLUE",
    "BORDER",
    "CHARCOAL",
    "CLUSTER_PALETTE",
    "CLUSTER_SYMBOLS",
    "COLORS",
    "CORAL",
    "FACTORS",
    "GREEN",
    "INK",
    "NEG",
    "PALETTE",
    "POS",
    "PRIMARY",
    "RED",
    "SHORT",
    "SURFACE",
    "TEXT",
    "TEXT_MUTED",
    "_apply_clean_layout",
    "columns",
    "frame",
    "show",
    "style_chart",
]
