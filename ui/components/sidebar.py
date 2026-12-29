"""Left charcoal sidebar navigation and filters."""

from __future__ import annotations

import base64

import pandas as pd
import streamlit as st

from config.paths import SIDEBAR_ICON_FILE
from config.settings import NAV_LABELS, NAV_PAGES


def reset_global_filters() -> None:
    st.session_state["filter_subregions"] = []
    st.session_state["filter_cuisines"] = []
    st.session_state["filter_segments"] = []


def _set_active_page(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def _logo_data_uri() -> str:
    p = SIDEBAR_ICON_FILE
    if not p.is_file():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def render_sidebar_nav_and_filters(
    df: pd.DataFrame,
) -> tuple[str, list[str], list[str], list[str]]:
    """Render charcoal left sidebar matching the approved DineIQ reference."""
    if "active_page" not in st.session_state or st.session_state["active_page"] not in NAV_PAGES:
        st.session_state["active_page"] = "Overview"
    keys = ("filter_subregions", "filter_cuisines", "filter_segments")
    for k in keys:
        if k not in st.session_state:
            st.session_state[k] = []

    current = st.session_state["active_page"]
    logo_uri = _logo_data_uri()

    with st.sidebar:
        st.markdown(
            f'<div class="dq-side-logo">'
            f'<img class="dq-side-icon" src="{logo_uri}" alt="DineIQ" />'
            f'<span class="dq-side-wordmark">DineIQ</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Four primary destinations
        with st.container(key="side_nav_group"):
            for name in NAV_PAGES:
                st.button(
                    NAV_LABELS[name],
                    key=f"nav_btn_{name}",
                    type="primary" if current == name else "secondary",
                    width="stretch",
                    on_click=_set_active_page,
                    args=(name,),
                )

        st.markdown('<div class="dq-side-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="dq-side-heading">Filters</div>', unsafe_allow_html=True)

        sub_opts = sorted(df["Subregion"].dropna().astype(str).unique().tolist()) if not df.empty else []
        cui_opts = sorted(df["CuisineType"].dropna().astype(str).unique().tolist()) if not df.empty else []
        seg_opts = sorted(df["Segment"].dropna().astype(str).unique().tolist()) if not df.empty else []

        st.multiselect(
            "Region",
            options=sub_opts,
            key="filter_subregions",
            placeholder="All regions",
            label_visibility="collapsed",
        )
        st.multiselect(
            "Cuisine",
            options=cui_opts,
            key="filter_cuisines",
            placeholder="All cuisines",
            label_visibility="collapsed",
        )
        st.multiselect(
            "Restaurant type",
            options=seg_opts,
            key="filter_segments",
            placeholder="All types",
            label_visibility="collapsed",
        )

        if any(st.session_state.get(k) for k in ("filter_subregions", "filter_cuisines", "filter_segments")):
            st.button("Clear filters", key="sidebar_reset_btn", on_click=reset_global_filters)

    return (
        st.session_state["active_page"],
        st.session_state["filter_subregions"],
        st.session_state["filter_cuisines"],
        st.session_state["filter_segments"],
    )
