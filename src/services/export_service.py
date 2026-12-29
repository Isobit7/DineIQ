"""Safe CSV/Markdown/JSON export helpers and display formatting utilities."""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd

FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")

EXPORT_COLUMNS: tuple[str, ...] = (
    "RestaurantID",
    "RestaurantName",
    "Subregion",
    "CuisineType",
    "Segment",
    "orders",
    "total_revenue",
    "total_profit",
    "margin",
    "growth_rate",
    "scale",
    "cost_burden",
    "agg_all",
    "agg_delivery",
    "headroom_proxy",
    "quality_proxy",
    "pc1",
    "pc2",
    "cluster_id",
    "cluster_label",
    "comp_growth",
    "comp_cost",
    "comp_quality",
    "comp_balance",
    "comp_logistics",
    "pts_growth",
    "pts_cost",
    "pts_quality",
    "pts_balance",
    "pts_logistics",
    "gpi",
    "action_code",
    "reason",
    "next_measure",
    "flags",
    "run_id",
    "mode",
)


def sanitize_formula_cell(val: object) -> object:
    """Escape spreadsheet formula prefixes in untrusted text fields (docs/03_Architecture.md)."""
    if isinstance(val, str) and val.startswith(FORMULA_PREFIXES):
        return "'" + val
    return val


def sanitize_dataframe_for_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Return copy with object/string columns escaped for formula injection while leaving numbers numeric."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].map(sanitize_formula_cell)
    return out


def export_filtered_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize filtered restaurant rows with stable column ordering and formula-injection escaping."""
    cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    # Include any remaining requested fields without duplicating
    subset = df[cols].copy()
    safe_df = sanitize_dataframe_for_csv(subset)
    return safe_df.to_csv(index=False).encode("utf-8-sig")


def format_currency(val: object, currency: str = "NZD", confirmed: bool = False) -> str:
    """Format monetary value to 2 decimals with currency code."""
    try:
        f = float(val)
        if not math.isfinite(f):
            return "N/A"
    except (TypeError, ValueError):
        return "N/A"
    prefix = f"{currency} " if confirmed else f"{currency} "
    sign = "-" if f < 0 else ""
    return f"{sign}{prefix}{abs(f):,.2f}"


def format_pct(val: object, decimals: int = 1, signed: bool = False) -> str:
    """Format fraction as percentage string with one decimal by default."""
    try:
        f = float(val)
        if not math.isfinite(f):
            return "N/A"
    except (TypeError, ValueError):
        return "N/A"
    fmt = f"{{:{'+' if signed else ''}.{decimals}f}}%"
    return fmt.format(f * 100.0)


def format_gpi(val: object) -> str:
    """Format GPI strictly to 2 decimal places per docs/02_Design.md."""
    try:
        f = float(val)
        if not math.isfinite(f):
            return "N/A"
    except (TypeError, ValueError):
        return "N/A"
    return f"{f:.2f}"


def build_scorecard_markdown(row: dict[str, Any], manifest: dict[str, Any]) -> str:
    """Generate downloadable single-branch analytical brief in Markdown."""
    mode = str(manifest.get("mode", row.get("mode", "unknown"))).upper()
    currency = manifest.get("currency", "NZD")
    curr_note = "" if manifest.get("currency_confirmed", False) else " (unconfirmed)"
    run_id = manifest.get("run_id", row.get("run_id", "unknown"))

    demo_banner = (
        "> **DEMO MODE — SYNTHETIC TEST DATA**: Values below are from an isolated fixture, "
        "not actual SkyCity Auckland restaurant performance.\n\n"
        if mode == "DEMO"
        else ""
    )

    lines = [
        f"# DineIQ Branch Scorecard — {row.get('RestaurantName', row.get('RestaurantID'))} (`{row.get('RestaurantID')}`)",
        "",
        demo_banner,
        f"- **Run ID:** `{run_id}` | **Mode:** `{mode}` | **Currency:** {currency}{curr_note}",
        f"- **Subregion:** {row.get('Subregion')} | **Cuisine:** {row.get('CuisineType')} | **Segment:** {row.get('Segment')}",
        f"- **Cluster Assignment:** {row.get('cluster_label', 'Unclassified')} (ID: {row.get('cluster_id', 'N/A')})",
        f"- **Growth Potential Index (GPI):** **{format_gpi(row.get('gpi'))} / 100**",
        f"- **Primary Priority Action:** **{row.get('action_code', 'N/A')}**",
        "",
        "## Financial Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Monthly Orders | {int(round(float(row.get('orders', 0)))):,} |",
        f"| Total Revenue | {format_currency(row.get('total_revenue'), currency, True)} |",
        f"| Total Net Profit | {format_currency(row.get('total_profit'), currency, True)} |",
        f"| Net Profit Margin | {format_pct(row.get('margin'))} |",
        f"| Growth Rate (GrowthFactor − 1) | {format_pct(row.get('growth_rate'), signed=True)} |",
        f"| Cost Burden (COGS + OPEX) | {format_pct(row.get('cost_burden'))} |",
        f"| Platform Exposure (All Orders) | {format_pct(row.get('agg_all'))} |",
        f"| Aggregator Dependence (Delivery Only) | {format_pct(row.get('agg_delivery'))} |",
        f"| Headroom Proxy (Deliveries / effective km) | {float(row.get('headroom_proxy', float('nan'))):.2f} |",
        f"| Revenue Quality Proxy (AOV × Margin) | {format_currency(row.get('quality_proxy'), currency, True)} |",
        "",
        "## GPI Component Breakdown",
        "",
        "| Component | Score (0–100) | Weighted Points |",
        "|---|---:|---:|",
        f"| Growth & Demand (30%) | {float(row.get('comp_growth', float('nan'))):.2f} | {float(row.get('pts_growth', float('nan'))):.2f} |",
        f"| Cost Resilience (25%) | {float(row.get('comp_cost', float('nan'))):.2f} | {float(row.get('pts_cost', float('nan'))):.2f} |",
        f"| Revenue Quality (20%) | {float(row.get('comp_quality', float('nan'))):.2f} | {float(row.get('pts_quality', float('nan'))):.2f} |",
        f"| Channel Balance (15%) | {float(row.get('comp_balance', float('nan'))):.2f} | {float(row.get('pts_balance', float('nan'))):.2f} |",
        f"| Logistics Scalability (10%) | {float(row.get('comp_logistics', float('nan'))):.2f} | {float(row.get('pts_logistics', float('nan'))):.2f} |",
        f"| **Total GPI** | — | **{format_gpi(row.get('gpi'))}** |",
        "",
        f"**Score Formula Trace:** {row.get('score_explanation', '')}",
        "",
        "## Strategic Recommendation",
        "",
        f"- **Action:** `{row.get('action_code')}`",
        f"- **Trigger:** {row.get('trigger', '')}",
        f"- **Rationale:** {row.get('reason', '')}",
        f"- **Evidence:** {row.get('evidence', '')}",
        f"- **Follow-up Metric:** {row.get('next_measure', '')}",
        f"- **Flags:** `{row.get('flags', '') or 'None'}`",
        "",
        "---",
        "*Generated by DineIQ. A GPI score measures relative preparedness within the reference cohort and does not guarantee future performance.*",
    ]
    return "\n".join(lines)


def build_scorecard_json(row: dict[str, Any], manifest: dict[str, Any]) -> bytes:
    """Serialize single-branch record and run provenance safely as JSON bytes."""
    clean_row = {}
    for k, v in row.items():
        if isinstance(v, float) and math.isnan(v):
            clean_row[k] = None
        else:
            clean_row[k] = v
    payload = {
        "run_id": manifest.get("run_id"),
        "mode": manifest.get("mode"),
        "currency": manifest.get("currency"),
        "currency_confirmed": manifest.get("currency_confirmed"),
        "branch": clean_row,
    }
    return json.dumps(payload, indent=2, default=str).encode("utf-8")
