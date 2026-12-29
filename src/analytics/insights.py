"""Deterministic, data-driven plain-English explanation helpers for DineIQ visualizations.

Rules:
- Zero external APIs or hardcoded findings/restaurant names.
- Never claim correlation proves causation.
- Never present regional GrowthFactor as branch-observed growth.
- Distinguish percentage changes (%) from percentage-point differences (pp).
- Handle empty data, ties, zero denominators, negative values, and missing data safely.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from config.constants import COMPONENT_LABELS, action_name

GROUP_DISPLAY_NAMES: dict[str, str] = {
    "Low-Margin & High-Cost": "High-Cost Restaurants",
    "Delivery-Led Operators": "Delivery-Focused Restaurants",
}


def _safe_float(val: Any) -> float | None:
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _fmt_money_short(val: float, currency: str = "NZD") -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1_000_000:
        return f"{sign}{currency} {av / 1_000_000:.2f}M"
    if av >= 10_000:
        return f"{sign}{currency} {av / 1_000:.1f}K"
    return f"{sign}{currency} {av:,.0f}"


def group_display_name(raw_label: str) -> str:
    """Return owner-friendly display name while preserving original model labels for technical tabs."""
    s = str(raw_label or "Unlabelled Group")
    return GROUP_DISPLAY_NAMES.get(s, s)


def explain_regional_performance(
    reg_rows: list[tuple[str, float, str]],
    measure: str = "Revenue",
    currency: str = "NZD",
) -> str:
    """Explain the highest, runner-up, and lowest region from sorted (name, value, formatted) tuples."""
    del currency  # formatted strings already carry appropriate units
    clean = [(str(n), float(v), str(f)) for n, v, f in reg_rows if _safe_float(v) is not None]
    if not clean:
        return "No regional data is available for the current filters."

    ordered = sorted(clean, key=lambda x: x[1], reverse=True)
    m_low = measure.lower()
    if len(ordered) == 1:
        name, _, fval = ordered[0]
        return f"Only {name} is selected ({m_low}: {fval}). Reset filters to compare all regions."

    top_n, top_v, top_f = ordered[0]
    sec_n, sec_v, sec_f = ordered[1]
    low_n, low_v, low_f = ordered[-1]

    if math.isclose(top_v, low_v, rel_tol=1e-6, abs_tol=1e-6):
        return f"All visible regions are tied on {m_low} at {top_f}."
    if math.isclose(top_v, sec_v, rel_tol=1e-6, abs_tol=1e-6):
        return f"{top_n} and {sec_n} share the highest {m_low} ({top_f}), ahead of {low_n} ({low_f})."

    if measure == "Profit margin":
        gap_pp = top_v - low_v
        return (
            f"{top_n} has the highest {m_low} ({top_f}), followed by {sec_n} ({sec_f}). "
            f"That is {gap_pp:.1f} percentage points above {low_n} ({low_f})."
        )
    return (
        f"{top_n} generates the highest {m_low} ({top_f}), followed by {sec_n} ({sec_f}). "
        f"{low_n} is lowest at {low_f}."
    )


def explain_profitability(
    total_count: int,
    loss_count: int,
    total_profit: float | None = None,
    currency: str = "NZD",
) -> str:
    """Summarize profitable vs loss-making share in plain English."""
    if total_count <= 0:
        return "No restaurants match the current filters."
    loss_n = max(0, min(total_count, int(loss_count)))
    prof_n = total_count - loss_n
    loss_pct = (loss_n / total_count) * 100.0
    if loss_n == 0:
        return f"All {prof_n:,} visible restaurants are breaking even or earning a profit."
    if prof_n == 0:
        return f"All {loss_n:,} visible restaurants are currently operating at a loss and need urgent cost review."
    msg = (
        f"About {loss_pct:.0f}% ({loss_n:,} of {total_count:,}) of restaurants are operating at a loss, "
        f"while {prof_n:,} break even or earn a profit."
    )
    if total_profit is not None and math.isfinite(total_profit) and total_profit < 0:
        msg += f" Combined net profit is negative ({_fmt_money_short(total_profit, currency)})."
    return msg


def explain_component_score(key: str, score: float | None, cohort_median: float | None = None) -> str:
    """Return a concise, dynamic plain-English interpretation for one 0–100 score component."""
    s = _safe_float(score)
    if s is None:
        return "Not enough data to calculate this score."
    med = _safe_float(cohort_median)

    topic_map = {
        "growth": "Regional demand trend and order volume",
        "cost": "Food and operating cost control",
        "quality": "Net profit kept per order",
        "balance": "Mix of in-store, own delivery, and app orders",
        "logistics": "Delivery efficiency relative to distance",
    }
    topic = topic_map.get(key, "This score area")

    if med is None:
        band = "strong" if s >= 70 else ("middle-of-the-pack" if s >= 45 else "weak")
        return f"{topic} looks {band} at {s:.0f}/100."

    diff = s - med
    if abs(diff) < 3.0:
        return f"{topic} is close to typical restaurants (median {med:.0f}/100)."
    if diff > 0:
        if key == "cost":
            return f"Operating and food costs are better controlled than typical restaurants ({s:.0f} vs median {med:.0f})."
        if key == "growth":
            return f"Combined regional demand and order volume rank above typical restaurants (median {med:.0f})."
        if key == "quality":
            return f"Earns more profit per order than typical restaurants (median {med:.0f})."
        if key == "balance":
            return f"Less reliant on a single ordering channel than typical restaurants (median {med:.0f})."
        return f"Deliveries per kilometre of reach rank above the midpoint (median {med:.0f})."
    # Below median
    if key == "cost":
        return f"Higher food or operating costs push this score below typical restaurants (median {med:.0f})."
    if key == "growth":
        return f"Lower order volume or softer regional demand pull this below typical restaurants (median {med:.0f})."
    if key == "quality":
        return f"Keeps less profit per order than typical restaurants (median {med:.0f})."
    if key == "balance":
        return f"Heavier reliance on delivery apps or one channel lowers this below typical restaurants (median {med:.0f})."
    return f"Delivery volume per distance is weaker than typical restaurants (median {med:.0f})."


def explain_growth_score(row: dict[str, Any], cohort_medians: dict[str, float] | None = None) -> str:
    """Summarize what drives a restaurant's overall 0–100 Growth Score."""
    gpi = _safe_float(row.get("gpi"))
    if gpi is None:
        return "Growth Score is unavailable because required financial fields are missing."
    comps = {k: _safe_float(row.get(f"comp_{k}")) for k in ("growth", "cost", "quality", "balance", "logistics")}
    valid = {k: v for k, v in comps.items() if v is not None}
    if not valid:
        return f"Overall Growth Score is {gpi:.0f}/100."

    best_k = max(valid, key=lambda k: valid[k])
    worst_k = min(valid, key=lambda k: valid[k])
    tier = "strong readiness" if gpi >= 70 else ("moderate readiness" if gpi >= 50 else "early-stage / higher risk")
    med_note = ""
    if cohort_medians:
        vals = [_safe_float(cohort_medians.get(k)) for k in ("growth", "cost", "quality", "balance", "logistics")]
        if all(v is not None for v in vals):
            pass
    return (
        f"Scores {gpi:.0f}/100 ({tier}). Strongest pillar is {COMPONENT_LABELS[best_k]} ({valid[best_k]:.0f}/100), "
        f"while {COMPONENT_LABELS[worst_k]} ({valid[worst_k]:.0f}/100) has the most room to improve.{med_note}"
    )


def build_channel_rows(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Build normalized per-channel financial breakdown for In-store, Uber Eats, DoorDash, Self-delivery."""
    specs = [
        ("In-store", "InStoreOrdersCount", "InStoreRevenue", "InStoreNetProfit", "in_store_margin"),
        ("Uber Eats", "UberEatsOrdersCount", "UberEatsRevenue", "UberEatsNetProfit", "ue_margin"),
        ("DoorDash", "DoorDashOrdersCount", "DoorDashRevenue", "DoorDashNetProfit", "dd_margin"),
        ("Self-delivery", "SelfDeliveryOrdersCount", "SelfDeliveryRevenue", "SelfDeliveryNetProfit", "sd_margin"),
    ]
    out: list[dict[str, Any]] = []
    for name, c_ord, c_rev, c_prof, c_marg in specs:
        orders = _safe_float(row.get(c_ord)) or 0.0
        rev = _safe_float(row.get(c_rev)) or 0.0
        prof = _safe_float(row.get(c_prof)) or 0.0
        marg = _safe_float(row.get(c_marg))
        if marg is None and rev > 0:
            marg = prof / rev
        if orders <= 0 and rev <= 0:
            status = "No orders"
        elif prof > 0:
            status = "Profitable"
        elif prof < 0:
            status = "Loss"
        else:
            status = "Break-even"
        out.append(
            {
                "channel": name,
                "orders": int(round(orders)),
                "revenue": rev,
                "profit": prof,
                "margin": marg,
                "status": status,
            }
        )
    return out


def explain_channel_performance(row: dict[str, Any], currency: str = "NZD") -> str:
    """Produce a grounded, single-sentence business takeaway from channel profits & revenues."""
    ch_rows = build_channel_rows(row)
    active = [c for c in ch_rows if c["orders"] > 0 or c["revenue"] > 0]
    if not active:
        return "No channel order or revenue data is available for this restaurant."

    total_rev = sum(c["revenue"] for c in active)
    best = max(active, key=lambda c: c["profit"])
    losers = [c for c in active if c["profit"] < 0]

    if not losers:
        return (
            f"All active channels are profitable. {best['channel']} delivers the largest net profit "
            f"({_fmt_money_short(best['profit'], currency)})."
        )

    worst = min(losers, key=lambda c: c["profit"])
    rev_share = (worst["revenue"] / total_rev * 100.0) if total_rev > 0 else 0.0
    if rev_share >= 15.0:
        return (
            f"{worst['channel']} brings in {rev_share:.0f}% of revenue but is operating at a loss "
            f"({_fmt_money_short(worst['profit'], currency)}). "
            + (
                f"{best['channel']} is the strongest earner ({_fmt_money_short(best['profit'], currency)})."
                if best["profit"] > 0
                else "Every active channel is currently under pressure."
            )
        )
    loss_names = ", ".join(c["channel"] for c in losers)
    return (
        f"{loss_names} {'is' if len(losers) == 1 else 'are'} currently operating at a loss "
        f"(largest drag: {worst['channel']} at {_fmt_money_short(worst['profit'], currency)})."
    )


def build_strengths_and_attention(
    row: dict[str, Any],
    cohort_medians: dict[str, float] | None = None,
    currency: str = "NZD",
) -> tuple[list[str], list[str]]:
    """Generate up to 3 grounded strengths and up to 3 items needing attention."""
    strengths: list[str] = []
    attention: list[str] = []
    med = cohort_medians or {}

    margin = _safe_float(row.get("margin"))
    profit = _safe_float(row.get("total_profit"))
    cost_b = _safe_float(row.get("cost_burden"))
    agg_all = _safe_float(row.get("agg_all"))
    growth_r = _safe_float(row.get("growth_rate"))

    if margin is not None and profit is not None:
        if profit > 0 and margin >= 0.15:
            strengths.append(f"Strong {margin*100:.1f}% profit margin ({_fmt_money_short(profit, currency)} net profit).")
        elif profit > 0 and margin >= 0.05:
            strengths.append(f"Profitable overall at {margin*100:.1f}% margin ({_fmt_money_short(profit, currency)}).")
        elif profit < 0:
            attention.append(f"Operating at a loss of {_fmt_money_short(profit, currency)} ({margin*100:.1f}% margin).")
        else:
            attention.append(f"Very thin {margin*100:.1f}% profit margin leaves little buffer for cost spikes.")

    # Check channel losses
    losers = [c for c in build_channel_rows(row) if c["orders"] > 0 and c["profit"] < 0]
    if losers:
        worst = min(losers, key=lambda c: c["profit"])
        names = " and ".join(c["channel"] for c in losers[:2])
        attention.append(f"{names} {'loses' if len(losers) == 1 else 'lose'} money (worst: {_fmt_money_short(worst['profit'], currency)}).")

    if cost_b is not None:
        if cost_b <= 0.65:
            strengths.append(f"Food and operating costs are well contained ({cost_b*100:.1f}% of sales).")
        elif cost_b >= 0.80:
            attention.append(f"Food and operating costs consume {cost_b*100:.1f}% of sales.")

    if agg_all is not None:
        if agg_all >= 0.65:
            attention.append(f"High delivery app dependency ({agg_all*100:.0f}% of all orders come through apps).")
        elif agg_all <= 0.45:
            strengths.append(f"Balanced sales with only {agg_all*100:.0f}% of orders via delivery apps.")

    if growth_r is not None and growth_r < 0:
        attention.append(f"Located in a region with a negative regional demand factor ({growth_r*100:.1f}%, shared across the region).")

    # Fill up to 3 using best/worst score components if needed
    scored = [
        (k, _safe_float(row.get(f"comp_{k}")))
        for k in ("cost", "quality", "balance", "logistics", "growth")
    ]
    valid = [(k, v) for k, v in scored if v is not None]
    for k, v in sorted(valid, key=lambda x: x[1], reverse=True):
        if len(strengths) >= 3:
            break
        m = _safe_float(med.get(k))
        if v >= 65 and (m is None or v >= m):
            line = f"{COMPONENT_LABELS[k]} scores {v:.0f}/100" + (f" (above median {m:.0f})." if m is not None else ".")
            if line not in strengths:
                strengths.append(line)
    for k, v in sorted(valid, key=lambda x: x[1]):
        if len(attention) >= 3:
            break
        m = _safe_float(med.get(k))
        if v < 50 or (m is not None and v < m - 5):
            line = f"{COMPONENT_LABELS[k]} scores {v:.0f}/100" + (f" (below median {m:.0f})." if m is not None else ".")
            if line not in attention:
                attention.append(line)

    if not strengths:
        strengths.append("No major strengths stand out yet — focus on stabilizing costs and margins first.")
    if not attention:
        attention.append("No urgent red flags detected in this single-month snapshot.")

    return strengths[:3], attention[:3]


def group_card_summary(profile_row: dict[str, Any]) -> dict[str, str]:
    """Derive plain-English main strength, challenge, and suggested focus strictly from group medians."""
    med_m = _safe_float(profile_row.get("margin_median")) or 0.0
    med_cost = _safe_float(profile_row.get("cost_burden_median")) or 0.0
    med_agg = _safe_float(profile_row.get("agg_all_median")) or 0.0
    med_ord = _safe_float(profile_row.get("orders_median")) or 0.0

    if med_m < 0:
        strength = f"{med_ord:,.0f} median monthly orders"
        challenge = f"Food and operating costs take {med_cost*100:.1f}% of sales"
        focus = "Lower food and operating expenses before growing orders."
    else:
        strength = f"Food and operating costs take {med_cost*100:.1f}% of sales"
        challenge = (
            f"Heavy app reliance ({med_agg*100:.0f}% of orders via delivery apps)"
            if med_agg >= 0.55
            else f"Room to scale volume ({med_ord:,.0f} median orders/mo)"
        )
        focus = "Compare delivery costs with app fees before moving orders."
    return {"strength": strength, "challenge": challenge, "focus": focus}


def explain_group_difference(profiles_df: pd.DataFrame) -> list[str]:
    """Return 2–3 concise data-driven observations comparing discovered restaurant groups."""
    if profiles_df.empty or len(profiles_df) < 2:
        return ["Your filters match one group. Clear a filter to compare groups."]

    rows = profiles_df.sort_values("cluster_id").to_dict("records")
    g0, g1 = rows[0], rows[1]
    n0 = group_display_name(str(g0.get("cluster_label", "Group 1")))
    n1 = group_display_name(str(g1.get("cluster_label", "Group 2")))

    obs: list[str] = []
    m0 = (_safe_float(g0.get("margin_median")) or 0.0) * 100.0
    m1 = (_safe_float(g1.get("margin_median")) or 0.0) * 100.0
    if not math.isclose(m0, m1, abs_tol=0.1):
        hi, hi_m, lo, lo_m = (n1, m1, n0, m0) if m1 > m0 else (n0, m0, n1, m1)
        obs.append(
            f"**Profitability gap:** {hi} earn a median margin of **{hi_m:.1f}%**, "
            f"which is **{hi_m - lo_m:.1f} percentage points higher** than {lo} ({lo_m:.1f}%)."
        )

    c0 = (_safe_float(g0.get("cost_burden_median")) or 0.0) * 100.0
    c1 = (_safe_float(g1.get("cost_burden_median")) or 0.0) * 100.0
    if not math.isclose(c0, c1, abs_tol=0.5):
        hi, hi_c, lo, lo_c = (n0, c0, n1, c1) if c0 > c1 else (n1, c1, n0, c0)
        obs.append(
            f"**Cost difference:** {hi} spend **{hi_c:.1f}%** of revenue on food and operating expenses, "
            f"**{hi_c - lo_c:.1f} percentage points more** than {lo} ({lo_c:.1f}%)."
        )

    a0 = (_safe_float(g0.get("agg_all_median")) or 0.0) * 100.0
    a1 = (_safe_float(g1.get("agg_all_median")) or 0.0) * 100.0
    if abs(a0 - a1) >= 2.0:
        hi, hi_a, lo, lo_a = (n1, a1, n0, a0) if a1 > a0 else (n0, a0, n1, a1)
        obs.append(
            f"**Order mix:** {hi} receive **{hi_a:.0f}%** of orders from delivery apps, "
            f"compared with **{lo_a:.0f}%** for {lo}."
        )
    else:
        gpi0 = _safe_float(g0.get("gpi_median")) or 0.0
        gpi1 = _safe_float(g1.get("gpi_median")) or 0.0
        hi, hi_g, lo, lo_g = (n1, gpi1, n0, gpi0) if gpi1 > gpi0 else (n0, gpi0, n1, gpi1)
        obs.append(
            f"**Growth readiness:** {hi} carry a median Growth Score of **{hi_g:.0f}/100**, "
            f"compared with **{lo_g:.0f}/100** for {lo}."
        )
    return obs[:3]


def explain_peer_comparison(
    metric_label: str,
    branch_val: float | None,
    peer_val: float | None,
    kind: str,
    peer_desc: str = "similar restaurants",
    currency: str = "NZD",
) -> str:
    """Compare one restaurant metric vs peer median using exact units (pp for rates, % for magnitudes)."""
    b = _safe_float(branch_val)
    p = _safe_float(peer_val)
    if b is None or p is None:
        return f"Not enough data to compare {metric_label.lower()} with {peer_desc}."

    diff = b - p
    if kind == "pp":
        diff_pp = diff * 100.0
        if abs(diff_pp) < 0.2:
            return f"Your {metric_label.lower()} matches the median of {peer_desc}."
        direction = "higher" if diff_pp > 0 else "lower"
        return f"Your {metric_label.lower()} is {abs(diff_pp):.1f} percentage points {direction} than the median of {peer_desc}."
    if kind == "pts":
        if abs(diff) < 0.5:
            return f"Your {metric_label.lower()} is right in line with {peer_desc}."
        direction = "higher" if diff > 0 else "lower"
        return f"Your {metric_label.lower()} is {abs(diff):.1f} points {direction} than the median of {peer_desc}."
    if kind == "money":
        if abs(diff) < 1.0:
            return f"Your {metric_label.lower()} matches the median of {peer_desc}."
        direction = "more" if diff > 0 else "less"
        return f"Your {metric_label.lower()} is {_fmt_money_short(abs(diff), currency)} {direction} than the median of {peer_desc}."
    if abs(diff) < 1.0:
        return f"Your {metric_label.lower()} matches the median of {peer_desc}."
    direction = "more" if diff > 0 else "fewer"
    return f"You handle {abs(diff):,.0f} {direction} monthly orders than the median of {peer_desc}."


def explain_scenario_changes(
    original: dict[str, Any],
    simulated: dict[str, Any],
    currency: str = "NZD",
) -> str:
    """Highlight the biggest impact of a simulated scenario without treating it as a guarantee."""
    dp = (_safe_float(simulated.get("total_profit")) or 0.0) - (_safe_float(original.get("total_profit")) or 0.0)
    dm_pp = ((_safe_float(simulated.get("margin")) or 0.0) - (_safe_float(original.get("margin")) or 0.0)) * 100.0
    dg = (_safe_float(simulated.get("gpi")) or 0.0) - (_safe_float(original.get("gpi")) or 0.0)
    orig_act = str(original.get("action_code", ""))
    sim_act = str(simulated.get("action_code", ""))

    if abs(dp) < 1.0 and abs(dg) < 0.05 and orig_act == sim_act:
        return "Adjust any lever above to preview how monthly profit, margin, and Growth Score would change."

    verb = "increase" if dp > 0 else ("decrease" if dp < 0 else "remain unchanged")
    if verb == "remain unchanged":
        parts = [f"Estimated monthly profit is unchanged ({_fmt_money_short(0, currency)})"]
    else:
        parts = [f"Estimated monthly profit would {verb} by **{_fmt_money_short(abs(dp), currency)}** ({dm_pp:+.1f} pp margin)"]
    if abs(dg) >= 0.1:
        parts.append(f"and Growth Score would move **{dg:+.1f} pts**")
    msg = " ".join(parts) + "."
    if orig_act != sim_act:
        msg += f" Recommended action shifts from **{action_name(orig_act)}** to **{action_name(sim_act)}**."
    return msg


def key_comparison_differences(
    row_a: dict[str, Any],
    row_b: dict[str, Any],
    currency: str = "NZD",
) -> list[str]:
    """Return the three most meaningful plain-English differences between two restaurants."""
    name_a = str(row_a.get("RestaurantName", "Restaurant A"))
    name_b = str(row_b.get("RestaurantName", "Restaurant B"))

    candidates: list[tuple[float, str]] = []

    pa = _safe_float(row_a.get("total_profit"))
    pb = _safe_float(row_b.get("total_profit"))
    if pa is not None and pb is not None and abs(pa - pb) >= 1.0:
        hi, lo, d = (name_a, name_b, pa - pb) if pa > pb else (name_b, name_a, pb - pa)
        candidates.append((abs(pa - pb) / max(1000.0, abs(pa) + abs(pb)) * 2.5, f"{hi} earns **{_fmt_money_short(d, currency)} more** in monthly profit than {lo}."))

    ma = _safe_float(row_a.get("margin"))
    mb = _safe_float(row_b.get("margin"))
    if ma is not None and mb is not None and abs(ma - mb) >= 0.002:
        hi, lo, dpp = (name_a, name_b, (ma - mb) * 100.0) if ma > mb else (name_b, name_a, (mb - ma) * 100.0)
        candidates.append((abs(dpp) / 10.0, f"{hi} has a profit margin that is **{dpp:.1f} percentage points higher** than {lo}."))

    ga = _safe_float(row_a.get("gpi"))
    gb = _safe_float(row_b.get("gpi"))
    if ga is not None and gb is not None and abs(ga - gb) >= 0.2:
        hi, lo, dg = (name_a, name_b, ga - gb) if ga > gb else (name_b, name_a, gb - ga)
        candidates.append((abs(dg) / 15.0, f"{hi} has a Growth Score **{dg:.1f} pts higher** than {lo}."))

    oa = _safe_float(row_a.get("orders"))
    ob = _safe_float(row_b.get("orders"))
    if oa is not None and ob is not None and abs(oa - ob) >= 10:
        hi, lo, do = (name_a, name_b, oa - ob) if oa > ob else (name_b, name_a, ob - oa)
        candidates.append((abs(do) / max(100.0, oa + ob) * 2.0, f"{hi} handles **{do:,.0f} more** monthly orders than {lo}."))

    ca = _safe_float(row_a.get("cost_burden"))
    cb = _safe_float(row_b.get("cost_burden"))
    if ca is not None and cb is not None and abs(ca - cb) >= 0.01:
        lo_n, hi_n, dpp = (name_a, name_b, (cb - ca) * 100.0) if ca < cb else (name_b, name_a, (ca - cb) * 100.0)
        candidates.append((abs(dpp) / 12.0, f"{lo_n} keeps food & operating costs **{dpp:.1f} percentage points lower** than {hi_n}."))

    aa = _safe_float(row_a.get("agg_all"))
    ab = _safe_float(row_b.get("agg_all"))
    if aa is not None and ab is not None and abs(aa - ab) >= 0.02:
        hi, lo, dpp = (name_a, name_b, (aa - ab) * 100.0) if aa > ab else (name_b, name_a, (ab - aa) * 100.0)
        candidates.append((abs(dpp) / 15.0, f"{hi} relies **{dpp:.1f} percentage points more** on delivery apps than {lo}."))

    if not candidates:
        return [f"{name_a} and {name_b} have very similar performance across revenue, profit, and Growth Score."]

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [text for _, text in candidates[:3]]


def explain_restaurant_comparison(
    row_a: dict[str, Any],
    row_b: dict[str, Any],
    currency: str = "NZD",
) -> str:
    """One-to-two sentence neutral summary of the comparison without declaring an arbitrary overall winner."""
    diffs = key_comparison_differences(row_a, row_b, currency=currency)
    clean = [d.replace("**", "") for d in diffs[:2]]
    return " ".join(clean)


def visible_profiles(frame: pd.DataFrame) -> pd.DataFrame:
    """Describe the selected rows without changing their original model assignments."""
    result = frame.groupby("cluster_id", observed=True).agg(
        cluster_label=("cluster_label", "first"), branch_count=("RestaurantID", "size"),
        cluster_total_revenue=("total_revenue", "sum"), margin_median=("margin", "median"),
        cost_burden_median=("cost_burden", "median"), orders_median=("orders", "median"),
        agg_all_median=("agg_all", "median"), gpi_median=("gpi", "median")
    ).reset_index()
    result["branch_share"] = result.branch_count / max(1, len(frame))
    return result


def _metric_distribution(series: pd.Series, scale: float = 1.0) -> dict[str, float | None]:
    """Compute robust summary statistics (min, q25, median, q75, max, mean) ignoring missing values."""
    vals = pd.to_numeric(series, errors="coerce").dropna() * scale
    if vals.empty:
        return {"min": None, "q25": None, "median": None, "q75": None, "max": None, "mean": None, "count": 0}
    return {
        "min": float(vals.min()),
        "q25": float(vals.quantile(0.25)),
        "median": float(vals.median()),
        "q75": float(vals.quantile(0.75)),
        "max": float(vals.max()),
        "mean": float(vals.mean()),
        "count": int(len(vals)),
    }


def compute_group_comparison_stats(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute per-group median and IQR statistics dynamically for range-and-dot comparisons."""
    if frame is None or frame.empty or "cluster_id" not in frame.columns:
        return []

    total_rows = len(frame)
    stats: list[dict[str, Any]] = []
    for cid, grp in frame.groupby("cluster_id", sort=True, observed=True):
        raw_label = str(grp["cluster_label"].iloc[0]) if "cluster_label" in grp.columns and len(grp) else f"Group {cid}"
        count = int(len(grp))
        if "total_profit" in grp.columns:
            prof = pd.to_numeric(grp["total_profit"], errors="coerce")
            valid_prof = prof.dropna()
            loss_count = int((valid_prof < 0).sum())
            profit_valid_count = int(len(valid_prof))
        else:
            loss_count = 0
            profit_valid_count = 0

        loss_pct = (loss_count / profit_valid_count * 100.0) if profit_valid_count > 0 else 0.0
        stats.append(
            {
                "cluster_id": int(cid) if _safe_float(cid) is not None else cid,
                "raw_label": raw_label,
                "display_name": group_display_name(raw_label),
                "count": count,
                "share_pct": (count / total_rows * 100.0) if total_rows > 0 else 0.0,
                "loss_count": loss_count,
                "profit_valid_count": profit_valid_count,
                "loss_pct": loss_pct,
                "margin": _metric_distribution(grp["margin"], scale=100.0) if "margin" in grp.columns else _metric_distribution(pd.Series(dtype=float)),
                "gpi": _metric_distribution(grp["gpi"], scale=1.0) if "gpi" in grp.columns else _metric_distribution(pd.Series(dtype=float)),
                "orders": _metric_distribution(grp["orders"], scale=1.0) if "orders" in grp.columns else _metric_distribution(pd.Series(dtype=float)),
            }
        )
    return stats


def explain_group_headline(stats: list[dict[str, Any]]) -> str:
    """Generate a concise one-line comparison headline from actual group statistics."""
    if not stats:
        return "No restaurant groups are available for the current filters."

    if len(stats) == 1:
        g = stats[0]
        m = g["margin"]["median"]
        o = g["orders"]["median"]
        parts = [f"Only {g['display_name']} is visible ({g['count']:,} {'restaurant' if g['count'] == 1 else 'restaurants'})."]
        if m is not None:
            parts.append(f"Median profit margin is {m:.1f}%")
        if o is not None:
            parts[-1] += f" across {o:,.0f} median monthly orders." if m is not None else f" Median monthly orders: {o:,.0f}."
        elif m is not None:
            parts[-1] += "."
        return " ".join(parts)

    g0, g1 = stats[0], stats[1]
    m0, m1 = g0["margin"]["median"], g1["margin"]["median"]
    o0, o1 = g0["orders"]["median"], g1["orders"]["median"]
    name0, name1 = g0["display_name"], g1["display_name"]

    if m0 is not None and m1 is not None and o0 is not None and o1 is not None:
        hi_ord, lo_ord = (g0, g1) if o0 >= o1 else (g1, g0)
        lo_m = hi_ord["margin"]["median"]
        hi_m = lo_ord["margin"]["median"]
        if abs(o0 - o1) >= 1 and lo_m is not None and lo_m < 0 and hi_m is not None and hi_m >= 0:
            return f"{hi_ord['display_name']} handle more orders, but their median profit margin is negative ({lo_m:.1f}%)."
        if abs(o0 - o1) >= 1 and lo_m is not None and hi_m is not None and lo_m < hi_m:
            gap = hi_m - lo_m
            return (
                f"{hi_ord['display_name']} handle more orders, yet trail {lo_ord['display_name'].lower()} "
                f"by {gap:.1f} percentage points in median profit margin."
            )
        if m0 != m1:
            hi_grp, lo_grp = (g0, g1) if m0 > m1 else (g1, g0)
            return (
                f"{hi_grp['display_name']} earn a median profit margin {abs(m0 - m1):.1f} percentage points higher "
                f"than {lo_grp['display_name'].lower()}."
            )
    return f"Comparing median performance and typical range (25th–75th percentile) for {name0} and {name1}."


def explain_group_loss_banner(stats: list[dict[str, Any]]) -> str:
    """Summarize loss counts dynamically for each visible restaurant group."""
    if not stats:
        return "No loss statistics available for the current filters."

    sentences: list[str] = []
    for g in stats:
        valid_n = int(g.get("profit_valid_count", 0))
        loss_n = int(g.get("loss_count", 0))
        label_l = g["display_name"].lower()
        if valid_n == 0:
            sentences.append(f"Profit data is unavailable for {label_l}.")
        elif loss_n == 0:
            singular = label_l[:-1] if label_l.endswith("s") else label_l
            sentences.append(f"No {singular} recorded a loss.")
        elif loss_n == valid_n:
            sentences.append(f"All {valid_n:,} {label_l} lost money (100.0%).")
        else:
            pct = loss_n / valid_n * 100.0
            sentences.append(f"{loss_n:,} of {valid_n:,} {label_l} lost money ({pct:.1f}%).")
    return " ".join(sentences)


def compute_density_grid(
    frame: pd.DataFrame,
    *,
    nbins_x: int = 24,
    nbins_y: int = 20,
) -> dict[str, Any]:
    """Compute 2D histogram counts for profit margin (%) vs growth score without overlapping circles."""
    if frame is None or frame.empty or "margin" not in frame.columns or "gpi" not in frame.columns:
        return {"counts": [], "x_edges": [], "y_edges": [], "valid_count": 0}

    margins = pd.to_numeric(frame["margin"], errors="coerce") * 100.0
    scores = pd.to_numeric(frame["gpi"], errors="coerce")
    valid = margins.notna() & scores.notna()
    mx = margins[valid].to_numpy(dtype=float)
    gy = scores[valid].to_numpy(dtype=float)
    if len(mx) == 0:
        return {"counts": [], "x_edges": [], "y_edges": [], "valid_count": 0}

    x_min, x_max = float(mx.min()), float(mx.max())
    if math.isclose(x_min, x_max):
        x_min, x_max = x_min - 5.0, x_max + 5.0
    y_min, y_max = 0.0, 100.0

    import numpy as np

    counts, x_edges, y_edges = np.histogram2d(
        mx,
        gy,
        bins=[nbins_x, nbins_y],
        range=[[x_min, x_max], [y_min, y_max]],
    )
    return {
        "counts": counts.T.tolist(),  # shape (nbins_y, nbins_x) for Plotly Heatmap
        "x_edges": [float(v) for v in x_edges],
        "y_edges": [float(v) for v in y_edges],
        "valid_count": int(len(mx)),
    }
