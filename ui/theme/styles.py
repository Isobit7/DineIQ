"""Modular CSS loader for DineIQ (reads assets/styles/*.css and caches the compiled sheet)."""

from __future__ import annotations

from functools import lru_cache

import streamlit as st

from config.paths import STYLES_DIR
from ui.components.icons import svg_data_uri
from ui.theme.colors import (
    BORDER,
    CANVAS,
    ICON_BG,
    ICON_FG,
    NEG,
    POS,
    PRIMARY,
    PRIMARY_HOVER,
    SIDEBAR_BG,
    SURFACE,
    TEXT,
    TEXT_MUTED,
)

# Exact cascade order preserving approved polished visual design
_CSS_FILES: tuple[str, ...] = (
    "global.css",
    "sidebar.css",
    "cards.css",
    "charts.css",
    "tables.css",
    "responsive.css",
)


@lru_cache(maxsize=1)
def load_compiled_css() -> str:
    """Build and cache the complete DineIQ stylesheet once per Python process."""
    ico_home = svg_data_uri("home", "#FFFFFF", 20, 1.9)
    ico_layers = svg_data_uri("layers", "#FFFFFF", 20, 1.9)
    ico_store = svg_data_uri("store", "#FFFFFF", 20, 1.9)
    ico_compare = svg_data_uri("compare", "#FFFFFF", 20, 1.9)
    ico_dl = svg_data_uri("download", "#151518", 17, 2.0)
    ico_search = svg_data_uri("search", "#55565C", 16, 2.0)

    vars_block = f"""
:root {{
  --dq-accent: {PRIMARY};
  --dq-accent-hover: {PRIMARY_HOVER};
  --dq-sidebar: {SIDEBAR_BG};
  --dq-canvas: {CANVAS};
  --dq-surface: {SURFACE};
  --dq-text: {TEXT};
  --dq-muted: {TEXT_MUTED};
  --dq-border: {BORDER};
  --dq-icon-bg: {ICON_BG};
  --dq-icon-fg: {ICON_FG};
  --dq-pos: {POS};
  --dq-neg: {NEG};
  --dq-radius: 14px;
  --dq-radius-sm: 10px;
  --dq-ico-home: url("{ico_home}");
  --dq-ico-layers: url("{ico_layers}");
  --dq-ico-store: url("{ico_store}");
  --dq-ico-compare: url("{ico_compare}");
  --dq-ico-download: url("{ico_dl}");
  --dq-ico-search: url("{ico_search}");
}}
"""
    parts = [vars_block]
    for name in _CSS_FILES:
        css_path = STYLES_DIR / name
        if css_path.is_file():
            parts.append(css_path.read_text(encoding="utf-8"))
    return "<style>\n" + "\n".join(parts) + "\n</style>"


def apply_theme() -> None:
    """Inject the cached DineIQ stylesheet after st.set_page_config on every rerun."""
    st.markdown(load_compiled_css(), unsafe_allow_html=True)
