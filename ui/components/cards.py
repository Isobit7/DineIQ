"""Reusable DineIQ SaaS cards, icon KPI tiles, coral progress bars, donut, and badges."""

from __future__ import annotations

import html
import math

import streamlit as st

from ui.components.icons import svg_icon
from ui.theme.labels import action_name


def action_badge_html(action_code: str) -> str:
    """Return accessible pill badge HTML using simplified business-friendly labels."""
    code = str(action_code or "INSUFFICIENT_DATA")
    label = action_name(code)
    cls_map = {
        "HOLD": "dq-badge-hold",
        "REBALANCE": "dq-badge-rebalance",
        "REVIEW_EXPANSION": "dq-badge-expansion",
        "OPTIMIZE": "dq-badge-optimize",
    }
    sym_map = {
        "HOLD": "■",
        "REBALANCE": "▲",
        "REVIEW_EXPANSION": "★",
        "OPTIMIZE": "●",
    }
    cls = cls_map.get(code, "dq-badge-neutral")
    sym = sym_map.get(code, "○")
    return f'<span class="dq-badge {cls}">{sym} {html.escape(label)}</span>'


def render_kpi_card(
    label: str,
    value: str,
    *,
    icon: str = "bars_up",
    footnote: str = "",
    tone: str = "default",
    tooltip: str = "",
) -> None:
    """Render clean white KPI tile with soft coral square icon box on the left."""
    val_cls = "dq-kpi-val neg" if tone == "neg" else ("dq-kpi-val pos" if tone == "pos" else "dq-kpi-val")
    ico_svg = svg_icon(icon, color="#AC3027", size=24, stroke_width=2.0)
    note_html = f'<div class="dq-kpi-note">{html.escape(footnote)}</div>' if footnote else ""
    title_attr = f' title="{html.escape(tooltip)}"' if tooltip else ""
    html_str = (
        f'<div class="dq-kpi-card"{title_attr}>'
        f'<div class="dq-kpi-icon">{ico_svg}</div>'
        '<div class="dq-kpi-body">'
        f'<div class="dq-kpi-label">{html.escape(label)}</div>'
        f'<div class="{val_cls}">{html.escape(value)}</div>'
        f'{note_html}'
        '</div></div>'
    )
    st.markdown(html_str, unsafe_allow_html=True)


def render_section_header(title: str, subtitle: str = "") -> None:
    sub_html = f'<div class="dq-card-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="dq-card-title">{html.escape(title)}</div>{sub_html}', unsafe_allow_html=True)


def _track(value: float, maximum: float, signed: bool, color: str, cls: str) -> str:
    """Share a zero line across all bars whenever the comparison includes a loss."""
    fraction = min(1., abs(value) / max(maximum, 1e-9)) if math.isfinite(value) else 0.
    width = fraction * (50 if signed else 100)
    left = (50 - width if value < 0 else 50) if signed else 0
    axis = ' dq-signed' if signed else ''
    return (f'<div class="{cls}{axis}"><div class="dq-bar-fill" '
            f'style="margin-left:{left:.2f}%;width:{width:.2f}%;background:{color};"></div></div>')


def render_progress_bars(
    labels: list[str],
    values: list[float],
    formatted_values: list[str],
    *,
    fixed_max: float | None = None,
    slim: bool = False,
    default_color: str = "#FF513F",
    colors: list[str] | None = None,
    hints: list[str] | None = None,
) -> None:
    """Render clean coral pill-ended horizontal bars on light-grey tracks (negative shown crimson)."""
    if fixed_max is not None:
        max_val = max(1e-9, float(fixed_max))
    else:
        max_val = max((abs(v) for v in values if math.isfinite(v)), default=1.0)
        if max_val <= 1e-12:
            max_val = 1.0

    signed = any(v < 0 for v in values)
    track_cls = "dq-bar-track slim" if slim else "dq-bar-track"
    rows: list[str] = []
    for i, (lbl, val, fval) in enumerate(zip(labels, values, formatted_values)):
        is_neg = math.isfinite(val) and val < 0
        bar_col = "#C93636" if is_neg else (colors[i % len(colors)] if colors else default_color)
        v_cls = "dq-bar-val neg" if is_neg else "dq-bar-val"
        hint_txt = hints[i] if (hints and i < len(hints)) else ""
        title_attr = f' title="{html.escape(hint_txt)}"' if hint_txt else ""
        hint_html = f'<span class="dq-bar-hint">{html.escape(hint_txt)}</span>' if hint_txt else ""
        rows.append(
            f'<div class="dq-bar-item"{title_attr}>'
            '<div class="dq-bar-row">'
            f'<span class="dq-bar-name">{html.escape(str(lbl))}</span>'
            f'{_track(val, max_val, signed, bar_col, track_cls)}'
            f'<span class="{v_cls}">{html.escape(str(fval))}</span>'
            '</div>'
            f'{hint_html}'
            '</div>'
        )
    st.markdown(f'<div class="dq-bars">{"".join(rows)}</div>', unsafe_allow_html=True)


def render_profitability_donut(total_count: int, loss_count: int, note: str = "") -> None:
    """Render thick coral + charcoal Profit and Loss donut with centered total matching reference."""
    safe_total = max(1, total_count)
    profitable_count = max(0, total_count - loss_count)
    loss_deg = 360.0 * loss_count / safe_total
    # Start loss arc at ~11 o'clock matching reference aesthetic
    start_deg = 360.0 - loss_deg if loss_deg > 0 else 360.0
    grad = f"conic-gradient(#222229 0deg {start_deg:.2f}deg, #FF513F {start_deg:.2f}deg 360deg)"
    note_html = f'<div class="dq-insight-line">{html.escape(note)}</div>' if note else ""
    html_str = (
        '<div class="dq-donut-wrap">'
        f'<div class="dq-donut" style="background:{grad};" role="img" aria-label="{profitable_count} no loss, {loss_count} at a loss out of {total_count}">'
        f'<div class="dq-donut-hole">{total_count:,}</div>'
        '</div>'
        '<div class="dq-donut-legend">'
        f'<div class="dq-leg-item"><span class="dq-leg-swatch" style="background:#222229;"></span><span class="dq-leg-num">{profitable_count:,}</span><span>No loss</span></div>'
        f'<div class="dq-leg-item"><span class="dq-leg-swatch" style="background:#FF513F;"></span><span class="dq-leg-num">{loss_count:,}</span><span>At a loss</span></div>'
        '</div></div>'
        f'{note_html}'
    )
    st.markdown(html_str, unsafe_allow_html=True)


def render_meaning_box(text: str, title: str = "What this means") -> None:
    """Render a subtle, single-message explanation box beneath any major visualization."""
    if not text:
        return
    st.markdown(
        '<div class="dq-meaning-box">'
        f'<span class="dq-meaning-title">{html.escape(title)}</span>'
        f'<span class="dq-meaning-text">{html.escape(str(text))}</span>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_paired_bars(
    items: list[dict[str, object]],
    *,
    label_a: str,
    label_b: str,
    color_a: str = "#FF513F",
    color_b: str = "#1E1E22",
) -> None:
    """Render aligned paired horizontal bars with consistent unit-safe scales per row.

    Each item dict: {"name": str, "val_a": float, "val_b": float, "fmt_a": str, "fmt_b": str,
                     "fixed_max": float | None, "note": str}
    """
    legend_html = (
        '<div class="dq-pair-legend">'
        f'<span><i style="background:{color_a};"></i>{html.escape(label_a)}</span>'
        f'<span><i style="background:{color_b};"></i>{html.escape(label_b)}</span>'
        '</div>'
    )
    blocks: list[str] = []
    for it in items:
        name = str(it.get("name", ""))
        va = float(it.get("val_a", 0.0) or 0.0)
        vb = float(it.get("val_b", 0.0) or 0.0)
        fa = str(it.get("fmt_a", f"{va:,.1f}"))
        fb = str(it.get("fmt_b", f"{vb:,.1f}"))
        fmax = it.get("fixed_max")
        mx = float(fmax) if fmax is not None else max(abs(va), abs(vb), 1e-9)
        ca = "#C93636" if va < 0 else color_a
        cb = "#C93636" if vb < 0 else color_b
        note = str(it.get("note", ""))
        note_html = f'<div class="dq-pair-note">{html.escape(note)}</div>' if note else ""
        blocks.append(
            '<div class="dq-pair-block">'
            f'<div class="dq-pair-name">{html.escape(name)}</div>'
            '<div class="dq-pair-lines">'
            f'<div class="dq-pair-line"><b class="dq-series">A</b>{_track(va, mx, min(va,vb)<0, ca, "dq-bar-track slim")}<span class="dq-pair-val">{html.escape(fa)}</span></div>'
            f'<div class="dq-pair-line"><b class="dq-series">B</b>{_track(vb, mx, min(va,vb)<0, cb, "dq-bar-track slim")}<span class="dq-pair-val">{html.escape(fb)}</span></div>'
            '</div>'
            f'{note_html}'
            '</div>'
        )
    st.markdown(f'{legend_html}<div class="dq-pairs">{"".join(blocks)}</div>', unsafe_allow_html=True)


def render_status_pill(status: str) -> str:
    """Return accessible status pill for Profitable / Loss / Break-even channels."""
    if status == "Profitable":
        return '<span class="dq-badge dq-badge-expansion">▲ Profitable</span>'
    if status == "Loss":
        return '<span class="dq-badge dq-badge-hold">▼ Loss</span>'
    if status == "Break-even":
        return '<span class="dq-badge dq-badge-optimize">● Break-even</span>'
    return '<span class="dq-badge dq-badge-neutral">○ No orders</span>'

