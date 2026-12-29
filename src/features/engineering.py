"""Derived business KPI calculations and peer aggregations (docs/04_Data.md)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Element-wise division returning NaN where denominator is 0 or non-finite."""
    num = pd.to_numeric(numerator, errors="coerce").astype(float)
    den = pd.to_numeric(denominator, errors="coerce").astype(float)
    result = pd.Series(np.nan, index=num.index, dtype=float)
    valid = num.notna() & den.notna() & np.isfinite(num) & np.isfinite(den) & (den != 0.0)
    result.loc[valid] = num.loc[valid] / den.loc[valid]
    return result


def derive(snapshot: pd.DataFrame) -> pd.DataFrame:
    """Compute all derived business KPIs from a canonical validated snapshot.

    Preserves all source columns and uses RestaurantID as the branch key.
    Any undefined division returns NaN (never silently zero-filled).
    """
    df = snapshot.copy()

    n_orders = pd.to_numeric(df["MonthlyOrders"], errors="coerce").astype(float)
    in_orders = pd.to_numeric(df["InStoreOrdersCount"], errors="coerce").astype(float)
    ue_orders = pd.to_numeric(df["UberEatsOrdersCount"], errors="coerce").astype(float)
    dd_orders = pd.to_numeric(df["DoorDashOrdersCount"], errors="coerce").astype(float)
    sd_orders = pd.to_numeric(df["SelfDeliveryOrdersCount"], errors="coerce").astype(float)

    in_rev = pd.to_numeric(df["InStoreRevenue"], errors="coerce").astype(float)
    ue_rev = pd.to_numeric(df["UberEatsRevenue"], errors="coerce").astype(float)
    dd_rev = pd.to_numeric(df["DoorDashRevenue"], errors="coerce").astype(float)
    sd_rev = pd.to_numeric(df["SelfDeliveryRevenue"], errors="coerce").astype(float)

    in_prof = pd.to_numeric(df["InStoreNetProfit"], errors="coerce").astype(float)
    ue_prof = pd.to_numeric(df["UberEatsNetProfit"], errors="coerce").astype(float)
    dd_prof = pd.to_numeric(df["DoorDashNetProfit"], errors="coerce").astype(float)
    sd_prof = pd.to_numeric(df["SelfDeliveryNetProfit"], errors="coerce").astype(float)

    growth_factor = pd.to_numeric(df["GrowthFactor"], errors="coerce").astype(float)
    aov = pd.to_numeric(df["AOV"], errors="coerce").astype(float)
    cogs = pd.to_numeric(df["COGSRate"], errors="coerce").astype(float)
    opex = pd.to_numeric(df["OPEXRate"], errors="coerce").astype(float)
    radius = pd.to_numeric(df["DeliveryRadiusKM"], errors="coerce").astype(float)
    sd_unit_cost = pd.to_numeric(df["DeliveryCostOrder"], errors="coerce").astype(float)
    sd_total_cost = pd.to_numeric(df["SD_DeliveryTotalCost"], errors="coerce").astype(float)

    delivery_orders = ue_orders + dd_orders + sd_orders
    platform_orders = ue_orders + dd_orders
    total_revenue = in_rev + ue_rev + dd_rev + sd_rev
    total_profit = in_prof + ue_prof + dd_prof + sd_prof
    platform_revenue = ue_rev + dd_rev
    platform_profit = ue_prof + dd_prof
    delivery_profit = ue_prof + dd_prof + sd_prof

    # Core derived metrics per docs/04_Data.md
    df["orders"] = n_orders
    df["delivery_orders"] = delivery_orders
    df["platform_orders"] = platform_orders
    df["total_revenue"] = total_revenue
    df["total_profit"] = total_profit
    df["platform_revenue"] = platform_revenue
    df["platform_profit"] = platform_profit
    df["delivery_profit"] = delivery_profit

    df["scale"] = n_orders * growth_factor
    df["growth_rate"] = growth_factor - 1.0
    df["margin"] = _safe_divide(total_profit, total_revenue)
    df["cost_burden"] = cogs + opex
    df["cost_resilience_raw"] = 1.0 - df["cost_burden"]

    # Channel fractions of ALL orders (used in clustering & GPI Balance)
    df["in_store_frac"] = _safe_divide(in_orders, n_orders)
    df["ue_frac"] = _safe_divide(ue_orders, n_orders)
    df["dd_frac"] = _safe_divide(dd_orders, n_orders)
    df["sd_frac"] = _safe_divide(sd_orders, n_orders)

    # Aggregator dependence (delivery-only denominator) vs platform exposure (all orders)
    df["agg_delivery"] = _safe_divide(platform_orders, delivery_orders)
    df["agg_all"] = _safe_divide(platform_orders, n_orders)
    df["sd_delivery_share"] = _safe_divide(sd_orders, delivery_orders)
    df["delivery_order_share"] = _safe_divide(delivery_orders, n_orders)

    # Revenue share metrics
    df["platform_rev_share"] = _safe_divide(platform_revenue, total_revenue)
    df["in_store_rev_share"] = _safe_divide(in_rev, total_revenue)
    df["sd_rev_share"] = _safe_divide(sd_rev, total_revenue)

    # Channel margins (nullable when channel revenue == 0)
    df["in_store_margin"] = _safe_divide(in_prof, in_rev)
    df["ue_margin"] = _safe_divide(ue_prof, ue_rev)
    df["dd_margin"] = _safe_divide(dd_prof, dd_rev)
    df["sd_margin"] = _safe_divide(sd_prof, sd_rev)
    df["platform_margin"] = _safe_divide(platform_profit, platform_revenue)

    # Profit per order metrics
    df["profit_per_order"] = _safe_divide(total_profit, n_orders)
    df["platform_profit_per_order"] = _safe_divide(platform_profit, platform_orders)
    df["sd_profit_per_order"] = _safe_divide(sd_prof, sd_orders)
    df["delivery_profit_per_order"] = _safe_divide(delivery_profit, delivery_orders)

    # Proxies explicitly labelled per docs/04_Data.md
    effective_radius = np.maximum(radius.fillna(0.0), 1.0)
    df["headroom_proxy"] = np.where(
        delivery_orders.notna() & radius.notna(),
        delivery_orders / effective_radius,
        np.nan,
    )
    df["quality_proxy"] = aov * df["margin"]

    # Logistics cost efficiency (self-delivery cost as % of self-delivery revenue)
    df["sd_cost_ratio"] = _safe_divide(sd_total_cost, sd_rev)
    df["delivery_cost_to_aov"] = _safe_divide(sd_unit_cost, aov)

    # Channel Balance score helper (0..100, exact formula from docs/05_Analytics.md)
    # 100 * (1 - sum(p_i^2)) / 0.75 where p_i are all-order fractions across 4 channels
    sum_sq = (
        df["in_store_frac"] ** 2
        + df["ue_frac"] ** 2
        + df["dd_frac"] ** 2
        + df["sd_frac"] ** 2
    )
    df["channel_hhi"] = sum_sq
    df["channel_balance_raw"] = 100.0 * (1.0 - sum_sq) / 0.75

    # Implied operating dollars for EDA/audit
    df["estimated_cogs_dollars"] = total_revenue * cogs
    df["estimated_opex_dollars"] = total_revenue * opex
    df["estimated_commission_dollars"] = platform_revenue * pd.to_numeric(
        df["CommissionRate"], errors="coerce"
    ).astype(float)

    # Flags for zero-delivery / loss-making branches
    df["is_zero_delivery"] = (delivery_orders == 0.0).fillna(False)
    df["is_loss_making"] = (total_profit < 0.0).fillna(False)
    df["has_platform_loss"] = ((platform_orders > 0.0) & (platform_profit <= 0.0)).fillna(False)

    return df


def compute_portfolio_summary(df: pd.DataFrame) -> dict[str, float | int | None]:
    """Compute portfolio totals and revenue-weighted margin (never mean of margins)."""
    if df.empty:
        return {
            "count": 0,
            "total_orders": 0.0,
            "total_revenue": 0.0,
            "total_profit": 0.0,
            "portfolio_margin": None,
            "branch_median_margin": None,
            "median_gpi": None,
            "median_growth_rate": None,
            "median_agg_all": None,
            "zero_delivery_count": 0,
            "loss_making_count": 0,
        }

    total_rev = float(pd.to_numeric(df["total_revenue"], errors="coerce").sum())
    total_prof = float(pd.to_numeric(df["total_profit"], errors="coerce").sum())
    total_orders = float(pd.to_numeric(df["orders"], errors="coerce").sum())
    margins = pd.to_numeric(df["margin"], errors="coerce").dropna()
    gpi = pd.to_numeric(df["gpi"], errors="coerce").dropna() if "gpi" in df.columns else pd.Series(dtype=float)
    growth = pd.to_numeric(df["growth_rate"], errors="coerce").dropna() if "growth_rate" in df.columns else pd.Series(dtype=float)
    agg_all = pd.to_numeric(df["agg_all"], errors="coerce").dropna() if "agg_all" in df.columns else pd.Series(dtype=float)

    return {
        "count": int(len(df)),
        "total_orders": total_orders,
        "total_revenue": total_rev,
        "total_profit": total_prof,
        "portfolio_margin": (total_prof / total_rev) if total_rev != 0.0 else None,
        "branch_median_margin": float(margins.median()) if not margins.empty else None,
        "median_gpi": float(gpi.median()) if not gpi.empty else None,
        "median_growth_rate": float(growth.median()) if not growth.empty else None,
        "median_agg_all": float(agg_all.median()) if not agg_all.empty else None,
        "zero_delivery_count": int((pd.to_numeric(df["delivery_orders"], errors="coerce") == 0).sum())
        if "delivery_orders" in df.columns
        else 0,
        "loss_making_count": int((pd.to_numeric(df["total_profit"], errors="coerce") < 0).sum()),
    }


def compute_peer_benchmarks(df: pd.DataFrame, restaurant_id: str) -> pd.DataFrame:
    """Compare a selected restaurant against Portfolio, Cluster, Cuisine, and Segment medians."""
    matches = df[df["RestaurantID"].astype(str) == str(restaurant_id)]
    if matches.empty:
        return pd.DataFrame()

    row = matches.iloc[0]
    metrics: list[tuple[str, str]] = [
        ("gpi", "GPI (0–100)"),
        ("total_revenue", "Total Revenue"),
        ("total_profit", "Total Net Profit"),
        ("margin", "Net Profit Margin"),
        ("growth_rate", "Growth Rate"),
        ("orders", "Monthly Orders"),
        ("AOV", "Average Order Value"),
        ("cost_burden", "Cost Burden (COGS+OPEX)"),
        ("agg_all", "Platform Exposure (All Orders)"),
        ("agg_delivery", "Aggregator Dependence (Delivery)"),
        ("headroom_proxy", "Headroom Proxy (Del/km)"),
        ("quality_proxy", "Revenue Quality Proxy"),
    ]
    metrics = [(col, label) for col, label in metrics if col in df.columns]

    cohorts: list[tuple[str, pd.DataFrame]] = [("Portfolio", df)]
    if "cluster_id" in df.columns and pd.notna(row.get("cluster_id")):
        c_label = str(row.get("cluster_label", f"Cluster {row['cluster_id']}"))
        cohorts.append((f"Cluster: {c_label}", df[df["cluster_id"] == row["cluster_id"]]))
    if "CuisineType" in df.columns:
        cohorts.append((f"Cuisine: {row['CuisineType']}", df[df["CuisineType"] == row["CuisineType"]]))
    if "Segment" in df.columns:
        cohorts.append((f"Segment: {row['Segment']}", df[df["Segment"] == row["Segment"]]))

    records: list[dict[str, object]] = []
    for col, label in metrics:
        branch_val = pd.to_numeric(pd.Series([row[col]]), errors="coerce").iloc[0]
        rec: dict[str, object] = {
            "metric_key": col,
            "metric": label,
            "branch_value": float(branch_val) if pd.notna(branch_val) else np.nan,
        }
        for cohort_name, cohort_df in cohorts:
            series = pd.to_numeric(cohort_df[col], errors="coerce").dropna()
            key_prefix = cohort_name.split(":")[0]
            rec[f"{key_prefix}_label"] = cohort_name
            rec[f"{key_prefix}_n"] = int(len(series))
            rec[f"{key_prefix}_median"] = float(series.median()) if not series.empty else np.nan
        records.append(rec)

    return pd.DataFrame(records)
