"""DineIQ Public Demo Entrypoint for Streamlit Community Cloud.

Explicitly loads the checksum-verified synthetic demo run from ``demo_artifacts/``
so the public app never exposes the private SkyCity Auckland dataset and never
silently falls back from real data. Every page and export carries DEMO MODE labels.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from config.paths import CURRENT_RUN_POINTER_NAME, FAVICON_FILE, ROOT_DIR
from config.settings import APP_TITLE
from src.analytics.filters import apply_global_filters
from src.data.loader import LoadedRun, load_verified_run
from ui.components.layouts import inject_css, render_footer, render_status_banners
from ui.components.sidebar import render_sidebar_nav_and_filters
from ui.views import compare, dashboard, restaurant_details, restaurant_groups

DEMO_ARTIFACTS_DIR: Path = ROOT_DIR / "demo_artifacts"

st.set_page_config(
    page_title=f"{APP_TITLE} (Public Demo)",
    page_icon=str(FAVICON_FILE) if FAVICON_FILE.is_file() else "chart_with_upwards_trend",
    layout="wide",
    initial_sidebar_state="auto",
)


def _demo_pointer_signature() -> str:
    pointer_path = DEMO_ARTIFACTS_DIR / CURRENT_RUN_POINTER_NAME
    if not pointer_path.is_file():
        return "missing"
    stat = pointer_path.stat()
    return f"{stat.st_mtime_ns}_{stat.st_size}"


@st.cache_data(show_spinner="Loading synthetic demo data…")
def _cached_load_demo_run(pointer_sig: str) -> LoadedRun:
    _ = pointer_sig
    return load_verified_run(DEMO_ARTIFACTS_DIR)


def main() -> None:
    """Initialize theme, load explicit synthetic demo run, and render the active page."""
    inject_css()

    run = _cached_load_demo_run(_demo_pointer_signature())
    if not run.ok:
        st.error(run.error_message or "Verified demo artifacts unavailable in demo_artifacts/.")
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
