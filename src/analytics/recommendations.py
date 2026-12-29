"""Explainable rule-based strategic recommendation engine & isolated What-If simulator (docs/05_Analytics.md)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from src.analytics.policy import REQUIRED_WEIGHT_KEYS
from src.analytics.scoring import COMPONENT_LABELS, score_single_row_against_reference

# Tie-break order matches docs/05_Analytics.md table order
OPTIMIZE_MAP: dict[str, tuple[str, str]] = {
    "growth": (
        "Conduct repeat-order & customer retention analysis to unlock organic demand growth.",
        "MonthlyOrders & repeat-order rate",
    ),
    "cost": (
        "Audit ingredient waste, supplier pricing, and fixed overhead to reduce cost burden.",
        "Cost burden (COGSRate + OPEXRate)",
    ),
    "quality": (
        "Review menu engineering, item profitability, and AOV uplift opportunities.",
        "Revenue quality proxy (AOV × net margin)",
    ),
    "balance": (
        "Review channel economics and fulfilment mix across dine-in, platforms, and direct delivery.",
        "Channel balance & profit per order by channel",
    ),
    "logistics": (
        "Optimize delivery route utilization, radius efficiency, and self-delivery dispatch density.",
        "Headroom proxy (delivery orders / effective km)",
    ),
}

ACTION_DISPLAY: dict[str, dict[str, str]] = {
    "HOLD": {
        "label": "Hold & Stabilize",
        "symbol": "■",
        "badge": "■ HOLD",
        "color": "#B42318",
        "bg": "#FEF3F2",
    },
    "REBALANCE": {
        "label": "Rebalance Channels",
        "symbol": "▲",
        "badge": "▲ REBALANCE",
        "color": "#B54708",
        "bg": "#FFFAEB",
    },
    "REVIEW_EXPANSION": {
        "label": "Review Expansion",
        "symbol": "★",
        "badge": "★ EXPANSION",
        "color": "#00685F",
        "bg": "#ECFDF3",
    },
    "OPTIMIZE": {
        "label": "Optimize Operations",
        "symbol": "●",
        "badge": "● OPTIMIZE",
        "color": "#1D4ED8",
        "bg": "#EFF6FF",
    },
    "INSUFFICIENT_DATA": {
        "label": "Insufficient Data",
        "symbol": "○",
        "badge": "○ UNSCORED",
        "color": "#475467",
        "bg": "#F2F4F7",
    },
}


def _to_float(val: Any) -> float:
    try:
        f = float(val)
        return f if math.isfinite(f) else float("nan")
    except (TypeError, ValueError):
        return float("nan")


def recommend(row: dict[str, Any] | Any, policy: dict[str, Any]) -> dict[str, Any]:
    """Assign exactly one priority action using ordered rules from docs/05_Analytics.md.

    Priority (first matching rule wins):
    1. HOLD: margin <= 0 OR growth_rate < 0 OR gpi < hold_below (35)
    2. REBALANCE: agg_all >= exposure_min (0.60) AND (margin < margin_floor (0.10) OR platform_profit <= 0)
    3. REVIEW_EXPANSION: gpi >= expand_min (80) AND growth_rate > 0 AND margin >= margin_floor (0.10)
    4. OPTIMIZE: all remaining eligible branches (targets largest weighted gap to 100)
    """
    r = row.to_dict() if hasattr(row, "to_dict") else dict(row)

    gpi = _to_float(r.get("gpi"))
    margin = _to_float(r.get("margin"))
    growth_rate = _to_float(r.get("growth_rate"))
    agg_all = _to_float(r.get("agg_all"))
    agg_delivery = _to_float(r.get("agg_delivery"))
    platform_profit = _to_float(r.get("platform_profit"))
    platform_orders = _to_float(r.get("platform_orders"))
    delivery_orders = _to_float(r.get("delivery_orders"))
    cost_burden = _to_float(r.get("cost_burden"))

    expand_min = float(policy["expand_min"])
    hold_below = float(policy["hold_below"])
    exposure_min = float(policy["exposure_min"])
    margin_floor = float(policy["margin_floor"])
    weights = policy["weights"]

    if any(not math.isfinite(x) for x in (gpi, margin, growth_rate, agg_all)):
        return {
            "action_code": "INSUFFICIENT_DATA",
            "trigger": "Missing GPI or mandatory financial KPIs.",
            "reason": "Cannot assign an automated strategy without finite GPI, margin, growth rate, and platform exposure.",
            "evidence": "One or more core metrics are unavailable.",
            "risk_flags": ["INSUFFICIENT_SCORING_INPUTS"],
            "suggested_actions": ["Complete missing data fields and re-run the validated pipeline."],
            "next_measure": "Data completeness across all 30 contract fields.",
            "risk_override": False,
        }

    # Collect separate risk flags regardless of which rule fires
    risk_flags: list[str] = []
    if margin <= 0.0:
        risk_flags.append("NON_POSITIVE_MARGIN")
    elif margin < margin_floor:
        risk_flags.append("LOW_MARGIN_BELOW_FLOOR")
    if growth_rate < 0.0:
        risk_flags.append("NEGATIVE_GROWTH_SIGNAL")
    if gpi < hold_below:
        risk_flags.append("LOW_GPI_BELOW_HOLD_THRESHOLD")
    if agg_all >= exposure_min:
        risk_flags.append("HIGH_PLATFORM_EXPOSURE")
    if math.isfinite(platform_orders) and platform_orders > 0 and math.isfinite(platform_profit) and platform_profit <= 0:
        risk_flags.append("NON_POSITIVE_PLATFORM_PROFIT")
    if math.isfinite(cost_burden) and cost_burden >= 0.80:
        risk_flags.append("ELEVATED_COST_BURDEN")
    if math.isfinite(delivery_orders) and delivery_orders == 0:
        risk_flags.append("ZERO_DELIVERY_LIMITED_LOGISTICS_APPLICABILITY")

    # Rule 1 — HOLD
    hold_triggers: list[str] = []
    if margin <= 0.0:
        hold_triggers.append(f"net margin {margin*100:.1f}% ≤ 0.0%")
    if growth_rate < 0.0:
        hold_triggers.append(f"growth rate {growth_rate*100:+.1f}% < 0.0%")
    if gpi < hold_below:
        hold_triggers.append(f"GPI {gpi:.2f} < {hold_below:.0f}")

    if hold_triggers:
        risk_override = gpi >= expand_min or gpi >= 60.0
        trigger_str = "; ".join(hold_triggers)
        return {
            "action_code": "HOLD",
            "trigger": trigger_str,
            "reason": (
                f"Priority Rule 1 (HOLD) triggered by: {trigger_str}. "
                + ("Financial/growth risk overrides the otherwise strong GPI score." if risk_override else "Stabilize core unit economics before committing new capital.")
            ),
            "evidence": (
                f"GPI={gpi:.2f} (hold < {hold_below:.0f}) | Margin={margin*100:.1f}% | "
                f"Growth={growth_rate*100:+.1f}% | Exposure={agg_all*100:.1f}%"
            ),
            "risk_flags": risk_flags,
            "suggested_actions": [
                "Stabilize operations and pause discretionary expansion commitments.",
                "Audit the specific triggering metric(s): " + trigger_str + ".",
                "Re-evaluate cost structure (COGS/OPEX) and loss-making channel orders next month.",
            ],
            "next_measure": "Triggering metric recovery (net margin, growth rate, or GPI) next review cycle.",
            "risk_override": risk_override,
        }

    # Rule 2 — REBALANCE
    plat_profit_nonpos = (
        math.isfinite(platform_orders)
        and platform_orders > 0
        and math.isfinite(platform_profit)
        and platform_profit <= 0.0
    )
    margin_below_floor = margin < margin_floor
    if agg_all >= exposure_min and (margin_below_floor or plat_profit_nonpos):
        sub_triggers: list[str] = []
        if margin_below_floor:
            sub_triggers.append(f"net margin {margin*100:.1f}% < {margin_floor*100:.1f}% floor")
        if plat_profit_nonpos:
            sub_triggers.append(f"combined platform profit {platform_profit:,.2f} ≤ 0")
        risk_override = gpi >= expand_min
        agg_del_txt = f"{agg_delivery*100:.1f}%" if math.isfinite(agg_delivery) else "N/A"
        trigger_str = f"platform exposure {agg_all*100:.1f}% ≥ {exposure_min*100:.0f}% and " + " & ".join(sub_triggers)
        return {
            "action_code": "REBALANCE",
            "trigger": trigger_str,
            "reason": (
                f"Priority Rule 2 (REBALANCE) triggered by: {trigger_str}. "
                "Heavy third-party aggregator reliance is compressing profitability."
                + (" Channel risk overrides a high GPI score." if risk_override else "")
            ),
            "evidence": (
                f"Exposure={agg_all*100:.1f}% of all orders (threshold ≥ {exposure_min*100:.0f}%) | "
                f"Delivery-only dependence={agg_del_txt} | Margin={margin*100:.1f}% | "
                f"Platform Profit={platform_profit:,.2f}"
            ),
            "risk_flags": risk_flags,
            "suggested_actions": [
                "Compare direct self-delivery fulfilment cost per order against third-party platform commissions.",
                "Test direct ordering incentives or menu price adjustments on aggregator platforms.",
                "Review unprofitable delivery radius tiers and minimum order thresholds.",
            ],
            "next_measure": "Profit per delivery order and platform exposure share (% of all orders).",
            "risk_override": risk_override,
        }

    # Rule 3 — REVIEW_EXPANSION
    if gpi >= expand_min and growth_rate > 0.0 and margin >= margin_floor:
        trigger_str = (
            f"GPI {gpi:.2f} ≥ {expand_min:.0f}, growth rate {growth_rate*100:+.1f}% > 0%, "
            f"and net margin {margin*100:.1f}% ≥ {margin_floor*100:.1f}%"
        )
        return {
            "action_code": "REVIEW_EXPANSION",
            "trigger": trigger_str,
            "reason": (
                f"Priority Rule 3 (REVIEW_EXPANSION) met: {trigger_str}. "
                "Strong readiness warrants management due diligence — not an automatic expansion decision."
            ),
            "evidence": (
                f"GPI={gpi:.2f} (≥ {expand_min:.0f}) | Margin={margin*100:.1f}% (≥ {margin_floor*100:.1f}%) | "
                f"Growth={growth_rate*100:+.1f}% | Exposure={agg_all*100:.1f}%"
            ),
            "risk_flags": risk_flags,
            "suggested_actions": [
                "Verify kitchen capacity, staffing availability, and local unmet demand before any pilot.",
                "Stress-test margin resilience against +5pp cost or commission increases.",
                "Confirm single-snapshot metrics across consecutive months before capital deployment.",
            ],
            "next_measure": "Incremental net profit and capacity utilization during a controlled pilot.",
            "risk_override": False,
        }

    # Rule 4 — OPTIMIZE (largest weighted gap to 100; ties broken in table order)
    best_gap_key = REQUIRED_WEIGHT_KEYS[0]
    best_gap_val = -1.0
    for k in REQUIRED_WEIGHT_KEYS:
        comp_val = _to_float(r.get(f"comp_{k}"))
        if math.isfinite(comp_val):
            gap = (100.0 - comp_val) * float(weights[k])
            if gap > best_gap_val + 1e-12:
                best_gap_val = gap
                best_gap_key = k

    opt_action, opt_metric = OPTIMIZE_MAP[best_gap_key]
    comp_score_gap = _to_float(r.get(f"comp_{best_gap_key}"))
    trigger_str = (
        f"Largest weighted gap: {COMPONENT_LABELS[best_gap_key]} "
        f"({comp_score_gap:.1f}/100, -{best_gap_val:.2f} pts from max)"
    )
    return {
        "action_code": "OPTIMIZE",
        "trigger": trigger_str,
        "reason": (
            f"Priority Rule 4 (OPTIMIZE): branch did not trigger HOLD, REBALANCE, or REVIEW_EXPANSION "
            f"(GPI={gpi:.2f}, margin={margin*100:.1f}%, growth={growth_rate*100:+.1f}%). "
            f"Focus improvement on {COMPONENT_LABELS[best_gap_key]}, the largest weighted gap ({best_gap_val:.2f} pts)."
        ),
        "evidence": (
            f"GPI={gpi:.2f} (expand ≥ {expand_min:.0f}, hold < {hold_below:.0f}) | "
            f"Margin={margin*100:.1f}% | Exposure={agg_all*100:.1f}% | "
            f"Top gap={COMPONENT_LABELS[best_gap_key]} (-{best_gap_val:.2f} pts)"
        ),
        "risk_flags": risk_flags,
        "suggested_actions": [
            opt_action,
            "Re-run evaluation after one review cycle to verify GPI contribution improvement.",
        ],
        "next_measure": opt_metric,
        "risk_override": False,
    }


def simulate_what_if(
    original_row: dict[str, Any],
    reference: dict[str, Any],
    policy: dict[str, Any],
    *,
    delta_opex_pp: float = 0.0,
    delta_cogs_pp: float = 0.0,
    delta_comm_pp: float = 0.0,
    aov_mult: float = 1.0,
    orders_mult: float = 1.0,
    sd_cost_mult: float = 1.0,
    shift_platform_to_sd_pp: float = 0.0,
    shift_platform_to_instore_pp: float = 0.0,
) -> dict[str, Any]:
    """Isolated in-memory What-If scenario simulator. Never mutates source or run artifacts.

    Assumptions explicitly disclosed:
    - Holds GrowthFactor and DeliveryRadiusKM constant.
    - Scores the simulated branch against the FROZEN original cohort reference distribution.
    - Channel shifts move share proportionally out of Uber Eats & DoorDash without exceeding platform orders.
    """
    n_orig = float(original_row["orders"])
    aov_orig = float(original_row["AOV"])
    cogs_orig = float(original_row["COGSRate"])
    opex_orig = float(original_row["OPEXRate"])
    comm_orig = float(original_row["CommissionRate"])
    sd_unit_orig = float(original_row["DeliveryCostOrder"])
    gf = float(original_row["GrowthFactor"])
    radius = float(original_row["DeliveryRadiusKM"])

    in_f = float(original_row["in_store_frac"])
    ue_f = float(original_row["ue_frac"])
    dd_f = float(original_row["dd_frac"])
    sd_f = float(original_row["sd_frac"])

    # Shift platform share cleanly (capped by available platform share)
    plat_f = ue_f + dd_f
    req_to_sd = max(0.0, shift_platform_to_sd_pp / 100.0)
    req_to_in = max(0.0, shift_platform_to_instore_pp / 100.0)
    total_req = req_to_sd + req_to_in
    if total_req > plat_f and total_req > 0:
        scale_down = plat_f / total_req
        req_to_sd *= scale_down
        req_to_in *= scale_down
    actual_shift = req_to_sd + req_to_in
    if plat_f > 0 and actual_shift > 0:
        keep_ratio = (plat_f - actual_shift) / plat_f
        ue_new = ue_f * keep_ratio
        dd_new = dd_f * keep_ratio
    else:
        ue_new = ue_f
        dd_new = dd_f
    sd_new = sd_f + req_to_sd
    in_new = in_f + req_to_in

    # Normalize fractions defensively
    f_sum = in_new + ue_new + dd_new + sd_new
    if f_sum > 0:
        in_new, ue_new, dd_new, sd_new = in_new / f_sum, ue_new / f_sum, dd_new / f_sum, sd_new / f_sum

    orders_sim = max(1.0, n_orig * orders_mult)
    aov_sim = max(0.01, aov_orig * aov_mult)
    cogs_sim = float(np.clip(cogs_orig + delta_cogs_pp / 100.0, 0.0, 1.0))
    opex_sim = float(np.clip(opex_orig + delta_opex_pp / 100.0, 0.0, 1.0))
    comm_sim = float(np.clip(comm_orig + delta_comm_pp / 100.0, 0.0, 1.0))
    sd_unit_sim = max(0.0, sd_unit_orig * sd_cost_mult)

    in_ord = orders_sim * in_new
    ue_ord = orders_sim * ue_new
    dd_ord = orders_sim * dd_new
    sd_ord = orders_sim * sd_new
    plat_ord = ue_ord + dd_ord
    deliv_ord = plat_ord + sd_ord

    in_rev = in_ord * aov_sim
    ue_rev = ue_ord * aov_sim
    dd_rev = dd_ord * aov_sim
    sd_rev = sd_ord * aov_sim
    total_rev = in_rev + ue_rev + dd_rev + sd_rev
    sd_total_cost = sd_ord * sd_unit_sim

    in_prof = in_rev * (1.0 - cogs_sim - opex_sim)
    ue_prof = ue_rev * (1.0 - cogs_sim - opex_sim - comm_sim)
    dd_prof = dd_rev * (1.0 - cogs_sim - opex_sim - comm_sim)
    sd_prof = sd_rev * (1.0 - cogs_sim - opex_sim) - sd_total_cost
    plat_prof = ue_prof + dd_prof
    total_prof = in_prof + plat_prof + sd_prof

    margin_sim = total_prof / total_rev if total_rev > 0 else float("nan")
    growth_rate = gf - 1.0
    scale_sim = orders_sim * gf
    cost_burden_sim = cogs_sim + opex_sim
    agg_all_sim = plat_ord / orders_sim if orders_sim > 0 else float("nan")
    agg_del_sim = plat_ord / deliv_ord if deliv_ord > 0 else float("nan")
    headroom_sim = deliv_ord / max(radius, 1.0)
    quality_sim = aov_sim * margin_sim if math.isfinite(margin_sim) else float("nan")
    sum_sq = in_new**2 + ue_new**2 + dd_new**2 + sd_new**2
    balance_sim = 100.0 * (1.0 - sum_sq) / 0.75

    sim_features = {
        "orders": orders_sim,
        "AOV": aov_sim,
        "COGSRate": cogs_sim,
        "OPEXRate": opex_sim,
        "CommissionRate": comm_sim,
        "DeliveryCostOrder": sd_unit_sim,
        "SD_DeliveryTotalCost": sd_total_cost,
        "total_revenue": total_rev,
        "total_profit": total_prof,
        "platform_profit": plat_prof,
        "platform_orders": plat_ord,
        "delivery_orders": deliv_ord,
        "margin": margin_sim,
        "growth_rate": growth_rate,
        "scale": scale_sim,
        "cost_burden": cost_burden_sim,
        "agg_all": agg_all_sim,
        "agg_delivery": agg_del_sim,
        "headroom_proxy": headroom_sim,
        "quality_proxy": quality_sim,
        "channel_balance_raw": balance_sim,
        "in_store_frac": in_new,
        "ue_frac": ue_new,
        "dd_frac": dd_new,
        "sd_frac": sd_new,
        "InStoreNetProfit": in_prof,
        "UberEatsNetProfit": ue_prof,
        "DoorDashNetProfit": dd_prof,
        "SelfDeliveryNetProfit": sd_prof,
    }

    scored = score_single_row_against_reference(sim_features, reference, policy)
    for k, v in scored["components"].items():
        sim_features[f"comp_{k}"] = v
    for k, v in scored["points"].items():
        sim_features[f"pts_{k}"] = v
    sim_features["gpi"] = scored["gpi"]

    rec = recommend(sim_features, policy)
    sim_features["action_code"] = rec["action_code"]
    sim_features["trigger"] = rec["trigger"]
    sim_features["reason"] = rec["reason"]
    sim_features["risk_flags"] = rec["risk_flags"]
    sim_features["actual_platform_shift_pp"] = round(actual_shift * 100.0, 2)

    return sim_features
