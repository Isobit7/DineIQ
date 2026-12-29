"""Shared layout utilities: theme injection, status disclosures, page heading, empty state, and footer."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from ui.theme.styles import apply_theme


def inject_css() -> None:
    apply_theme()


def render_status_banners(manifest: dict[str, Any], stale_warning: str | None = None) -> None:
    """Keep real-mode headers ultra clean; only surface demo or stale-run warnings prominently."""
    mode = str(manifest.get("mode", "unknown")).lower()
    run_id = html.escape(str(manifest.get("run_id", "unknown")))

    if mode == "demo":
        st.markdown(
            '<div class="dq-banner-demo">'
            '<span><strong>DEMO MODE · SYNTHETIC TEST FIXTURE</strong> — Values below are synthetic verification data, not actual SkyCity Auckland performance.</span>'
            f'<span>Run: <code>{run_id}</code></span></div>',
            unsafe_allow_html=True,
        )

    if stale_warning:
        st.markdown(
            f'<div class="dq-override-box"><strong>Stale Run Warning:</strong> {html.escape(stale_warning)}</div>',
            unsafe_allow_html=True,
        )


def render_page_title(title: str, subtitle: str = "") -> None:
    sub_html = f'<p class="dq-page-sub">{html.escape(subtitle)}</p>' if subtitle else ""
    st.markdown(f'<h1 class="dq-page-title">{html.escape(title)}</h1>{sub_html}', unsafe_allow_html=True)


def render_empty_filter_state(on_reset_key: str = "empty_reset_btn") -> bool:
    st.markdown(
        '<div style="background:#FFFFFF;border:1px solid #DFE1E5;border-radius:14px;padding:2.2rem 1.4rem;text-align:center;">'
        '<div style="font-size:18px;font-weight:700;color:#151518;margin-bottom:0.35rem;">No matching restaurants</div>'
        '<div style="font-size:14px;color:#55565C;">Clear one or more Region, Cuisine, or Type filters in the sidebar to see restaurants again.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    from ui.components.sidebar import reset_global_filters
    return st.button("Clear filters", key=on_reset_key, type="primary", on_click=reset_global_filters)


def render_footer(manifest: dict[str, Any]) -> None:
    mode = str(manifest.get("mode", "unknown")).upper()
    run_id = html.escape(str(manifest.get("run_id", "unknown")))
    policy_ver = html.escape(str(manifest.get("policy_version", "unknown")))
    currency = html.escape(str(manifest.get("currency", "NZD")))
    curr_status = "confirmed" if manifest.get("currency_confirmed", False) else "assumed"
    src_file = html.escape(str(manifest.get("source_file", "unknown")))
    st.markdown(
        '<div class="dq-footer">'
        f'<span>Source: {src_file} · Currency: {currency} ({curr_status}) · Single snapshot (period unspecified) · Illustrative cuisine photos</span>'
        f'<span>Run: {run_id} · Mode: {mode} · Policy v{policy_ver}</span>'
        '</div>',
        unsafe_allow_html=True,
    )
