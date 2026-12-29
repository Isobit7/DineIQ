"""DineIQ — Restaurant Growth Intelligence Platform (Read-Only Streamlit Application)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from config.paths import ARTIFACTS_DIR, CURRENT_RUN_POINTER_NAME, FAVICON_FILE
from config.settings import APP_TITLE
from src.analytics.filters import apply_global_filters
from src.data.loader import LoadedRun, load_verified_run
from ui.components.layouts import inject_css, render_footer, render_status_banners
from ui.components.sidebar import render_sidebar_nav_and_filters
from ui.views import compare, dashboard, restaurant_details, restaurant_groups

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=str(FAVICON_FILE) if FAVICON_FILE.is_file() else "chart_with_upwards_trend",
    layout="wide",
    initial_sidebar_state="auto",
)


def _get_pointer_signature(artifacts_dir: Path = ARTIFACTS_DIR) -> str:
    """Return a lightweight cache key that invalidates when the active run changes."""
    pointer_path = artifacts_dir / CURRENT_RUN_POINTER_NAME
    if not pointer_path.is_file():
        return "missing"
    stat = pointer_path.stat()
    return f"{stat.st_mtime_ns}_{stat.st_size}"


@st.cache_data(show_spinner="Loading restaurant data…")
def _cached_load_run(pointer_sig: str) -> LoadedRun:
    """Cache the checksum-verified production run until current_run.json changes."""
    _ = pointer_sig
    return load_verified_run(ARTIFACTS_DIR)


def _render_setup_error(message: str) -> None:
    """Show a clear setup prompt when no verified run is available."""
    st.markdown(
        '<div style="background:#FFFFFF;border:1px solid #DFE1E5;border-top:4px solid #FF513F;'
        'border-radius:14px;max-width:740px;margin:2.5rem auto;padding:1.8rem 2rem;">'
        '<h2 style="margin:0 0 0.4rem 0;color:#151518;">DineIQ setup required</h2>'
        '<p style="color:#55565C;font-size:14.5px;margin:0;">'
        "No verified dataset run could be loaded. DineIQ never silently falls back to demo data."
        "</p></div>",
        unsafe_allow_html=True,
    )
    st.error(message)
    st.code(
        'python -m src.pipelines.build --input "data/raw/SkyCity Auckland Restaurants & Bars.csv" '
        "--policy policy.json --mode real --feature-variant no_geo_growth",
        language="bash",
    )


def main() -> None:
    """Initialize theme, load active run, apply global filters, and dispatch the active page."""
    inject_css()

    run = _cached_load_run(_get_pointer_signature())
    if not run.ok:
        _render_setup_error(run.error_message or "Verified run unavailable.")
        return

    page, sub_sel, cui_sel, seg_sel = render_sidebar_nav_and_filters(run.restaurants)
    filtered_df = apply_global_filters(
        run.restaurants,
        subregions=sub_sel,
        cuisines=cui_sel,
        segments=seg_sel,
    )

    render_status_banners(run.manifest, stale_warning=run.stale_warning)

    routes = {
        "Overview": dashboard.render,
        "Clusters": restaurant_groups.render,
        "Scorecard": restaurant_details.render,
        "Compare": compare.render,
    }
    routes.get(page, dashboard.render)(run, filtered_df)

    render_footer(run.manifest)


if __name__ == "__main__":
    main()
