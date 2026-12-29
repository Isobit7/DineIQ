"""Pure-Python filtering, selection, and comparison helpers consumed by Streamlit views and tests."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def apply_global_filters(
    df: pd.DataFrame,
    subregions: list[str] | None = None,
    cuisines: list[str] | None = None,
    segments: list[str] | None = None,
) -> pd.DataFrame:
    """OR within each filter, AND across filters. Empty list means all (docs/02_Design.md)."""
    if df.empty:
        return df.copy()
    mask = pd.Series(True, index=df.index, dtype=bool)
    if subregions:
        mask &= df["Subregion"].isin(subregions)
    if cuisines:
        mask &= df["CuisineType"].isin(cuisines)
    if segments:
        mask &= df["Segment"].isin(segments)
    out = df.loc[mask].copy()
    if "gpi" in out.columns:
        out = out.sort_values(
            by=["gpi", "RestaurantID"], ascending=[False, True], na_position="last"
        ).reset_index(drop=True)
    return out


def format_branch_option(row: pd.Series | dict[str, Any]) -> str:
    """Disambiguate branches cleanly even when RestaurantName is duplicated (T11)."""
    rid = str(row["RestaurantID"])
    name = str(row.get("RestaurantName", rid))
    sub = str(row.get("Subregion", ""))
    return f"{rid} — {name} ({sub})" if sub else f"{rid} — {name}"


def build_comparison_table(
    row_a: dict[str, Any],
    row_b: dict[str, Any],
    currency: str = "NZD",
) -> pd.DataFrame:
    """Build side-by-side comparison dataframe with A - B deltas and explicit units (pp for rates)."""
    specs: list[tuple[str, str, str]] = [
        ("gpi", "Growth Potential Index (GPI)", "pts"),
        ("total_revenue", f"Total Revenue ({currency})", "money"),
        ("total_profit", f"Total Net Profit ({currency})", "money"),
        ("margin", "Net Profit Margin", "pp"),
        ("growth_rate", "Growth Rate (GrowthFactor − 1)", "pp"),
        ("orders", "Monthly Orders", "int"),
        ("scale", "Scale (Orders × GrowthFactor)", "num"),
        ("AOV", f"Average Order Value ({currency})", "money"),
        ("cost_burden", "Cost Burden (COGS + OPEX)", "pp"),
        ("COGSRate", "COGS Rate", "pp"),
        ("OPEXRate", "OPEX Rate", "pp"),
        ("CommissionRate", "Commission Rate", "pp"),
        ("agg_all", "Platform Exposure (All Orders)", "pp"),
        ("agg_delivery", "Aggregator Dependence (Delivery)", "pp"),
        ("in_store_frac", "In-Store Order Share (All Orders)", "pp"),
        ("sd_frac", "Self-Delivery Order Share (All Orders)", "pp"),
        ("headroom_proxy", "Headroom Proxy (Del / eff. km)", "num"),
        ("quality_proxy", f"Revenue Quality Proxy ({currency})", "money"),
        ("DeliveryRadiusKM", "Delivery Radius (km)", "num"),
        ("DeliveryCostOrder", f"Self-Delivery Cost / Order ({currency})", "money"),
        ("comp_growth", "Component: Growth & Demand", "pts"),
        ("comp_cost", "Component: Cost Resilience", "pts"),
        ("comp_quality", "Component: Revenue Quality", "pts"),
        ("comp_balance", "Component: Channel Balance", "pts"),
        ("comp_logistics", "Component: Logistics Scalability", "pts"),
    ]

    def _to_f(val: Any) -> float | None:
        try:
            f = float(val)
            return f if math.isfinite(f) else None
        except (TypeError, ValueError):
            return None

    def _fmt(v: float | None, kind: str) -> str:
        if v is None:
            return "N/A"
        if kind == "money":
            return f"{'-' if v < 0 else ''}{currency} {abs(v):,.2f}"
        if kind == "pp":
            return f"{v*100:.1f}%"
        if kind == "int":
            return f"{int(round(v)):,}"
        if kind == "pts":
            return f"{v:.2f}"
        return f"{v:,.2f}"

    def _fmt_diff(va: float | None, vb: float | None, kind: str) -> str:
        if va is None or vb is None:
            return "N/A"
        d = va - vb
        sign = "+" if d > 0 else ("-" if d < 0 else "")
        if kind == "money":
            return f"{sign}{currency} {abs(d):,.2f}"
        if kind == "pp":
            return f"{d*100:+.1f} pp"
        if kind == "int":
            return f"{int(round(d)):+,}"
        if kind == "pts":
            return f"{d:+.2f} pts"
        return f"{d:+,.2f}"

    records: list[dict[str, Any]] = []
    for key, label, kind in specs:
        va = _to_f(row_a.get(key))
        vb = _to_f(row_b.get(key))
        diff = (va - vb) if (va is not None and vb is not None) else None
        records.append(
            {
                "Metric": label,
                "key": key,
                "unit_kind": kind,
                "A_raw": va,
                "B_raw": vb,
                "Diff_raw": diff,
                "Branch A": _fmt(va, kind),
                "Branch B": _fmt(vb, kind),
                "A − B": _fmt_diff(va, vb, kind),
            }
        )
    return pd.DataFrame(records)


def restaurant_options(frame):
    """Build picker labels without converting all financial columns to dictionaries."""
    return {str(rid): format_branch_option({"RestaurantID": rid, "RestaurantName": name, "Subregion": area})
            for rid, name, area in zip(frame.RestaurantID, frame.RestaurantName, frame.Subregion)}
