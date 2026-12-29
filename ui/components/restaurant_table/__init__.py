"""Interactive Restaurant Table Streamlit custom component with circular cuisine photography."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ui.components.cuisine_images import get_image_data_uri
from ui.theme.labels import action_name

_COMPONENT_DIR = Path(__file__).resolve().parent
_table_component = components.declare_component("dineiq_restaurant_table", path=str(_COMPONENT_DIR))


def render_restaurant_table(
    page_df: pd.DataFrame,
    *,
    key: str = "dq_restaurant_table",
    duplicate_names: set[str] | None = None,
) -> str | None:
    """Render clickable restaurant table with circular food photos. Returns clicked RestaurantID or None."""
    dup_set = duplicate_names or set()
    rows: list[dict[str, Any]] = []
    for _, r in page_df.iterrows():
        rid = str(r["RestaurantID"])
        name = str(r["RestaurantName"])
        cuisine = str(r["CuisineType"])
        margin = float(r["margin"]) if pd.notna(r.get("margin")) else None
        gpi = float(r["gpi"]) if pd.notna(r.get("gpi")) else None
        is_dup = name in dup_set
        rows.append(
            {
                "id": rid,
                "name": name,
                "cuisine": cuisine,
                "action": action_name(r.get("action_code")),
                "sub": f"ID {rid} · {r.get('Subregion', '')}" if is_dup else str(r.get("Subregion", "")),
                "show_sub": is_dup,
                "margin_str": f"{margin*100:.2f}%" if margin is not None else "N/A",
                "margin_neg": bool(margin is not None and margin < 0),
                "gpi_str": f"{gpi:.2f}" if gpi is not None else "N/A",
                "img": get_image_data_uri(rid, cuisine),
            }
        )

    evt = _table_component(rows=rows, key=key, default=None)
    if isinstance(evt, dict) and evt.get("id"):
        token = (key, str(evt["id"]), evt.get("ts"))
        if token != st.session_state.get("last_table_event") and any(row["id"] == token[1] for row in rows):
            st.session_state["last_table_event"] = token
            return token[1]
    return None
