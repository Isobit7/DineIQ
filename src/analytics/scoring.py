"""Growth Potential Index (GPI) scoring, reference freezing, and sensitivity analysis (docs/05_Analytics.md)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

from src.analytics.policy import REQUIRED_WEIGHT_KEYS

COMPONENT_LABELS: dict[str, str] = {
    "growth": "Growth & Demand",
    "cost": "Cost Resilience",
    "quality": "Revenue Quality",
    "balance": "Channel Balance",
    "logistics": "Logistics Scalability",
}

RANKED_FEATURES: tuple[str, ...] = (
    "growth_rate",
    "scale",
    "cost_burden",
    "quality_proxy",
    "headroom_proxy",
)


def _rank_scores(series: pd.Series) -> tuple[pd.Series, dict[str, Any]]:
    """Compute Q(x) = 100 * (average ascending rank - 1) / (n - 1).

    Ties receive mean rank. A constant feature yields 50 for every row.
    """
    vals = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    valid_mask = np.isfinite(vals)
    out = np.full(len(vals), np.nan, dtype=float)
    n = int(valid_mask.sum())

    if n == 0:
        return pd.Series(out, index=series.index, dtype=float), {"n": 0, "constant": True, "values": []}

    valid_vals = vals[valid_mask]
    if n == 1 or float(np.nanmax(valid_vals) - np.nanmin(valid_vals)) <= 1e-12:
        out[valid_mask] = 50.0
        return (
            pd.Series(out, index=series.index, dtype=float),
            {"n": n, "constant": True, "values": sorted(float(v) for v in valid_vals)},
        )

    ranks = rankdata(valid_vals, method="average")
    q_vals = 100.0 * (ranks - 1.0) / (n - 1.0)
    out[valid_mask] = q_vals
    return (
        pd.Series(out, index=series.index, dtype=float),
        {"n": n, "constant": False, "values": sorted(float(v) for v in valid_vals)},
    )


def _rank_against_reference(value: float, sorted_ref: list[float]) -> float:
    """Evaluate a single value against a frozen sorted reference distribution (for What-If simulation)."""
    if not np.isfinite(value) or not sorted_ref:
        return float("nan")
    n = len(sorted_ref)
    if n == 1 or (sorted_ref[-1] - sorted_ref[0]) <= 1e-12:
        return 50.0
    arr = np.asarray(sorted_ref, dtype=float)
    # Use mid-rank interpolation against the frozen reference cohort
    less = int(np.sum(arr < value - 1e-12))
    equal = int(np.sum(np.abs(arr - value) <= 1e-12))
    if equal > 0:
        avg_rank = less + (equal + 1.0) / 2.0
    elif less == 0:
        avg_rank = 1.0
    elif less == n:
        avg_rank = float(n)
    else:
        # Linearly interpolate between adjacent reference ranks
        lo = arr[less - 1]
        hi = arr[less]
        frac = (value - lo) / (hi - lo) if hi > lo else 0.0
        avg_rank = less + frac
    score = 100.0 * (avg_rank - 1.0) / (n - 1.0)
    return float(np.clip(score, 0.0, 100.0))


def compute_weighted_gpi(
    components: dict[str, float],
    weights: dict[str, float],
) -> tuple[dict[str, float], float]:
    """Compute weighted point contributions and total GPI from 0-100 component scores.

    Rejects non-finite or out-of-range results beyond floating-point tolerance.
    """
    points: dict[str, float] = {}
    total = 0.0
    for key in REQUIRED_WEIGHT_KEYS:
        comp = float(components[key])
        w = float(weights[key])
        if not math.isfinite(comp) or comp < -1e-6 or comp > 100.0 + 1e-6:
            raise ValueError(f"Component '{key}' score out of [0, 100] range: {comp}")
        comp_clamped = max(0.0, min(100.0, comp))
        pts = comp_clamped * w
        points[key] = pts
        total += pts

    if not math.isfinite(total) or total < -1e-6 or total > 100.0 + 1e-6:
        raise ValueError(f"Computed GPI out of [0, 100] range: {total}")
    return points, max(0.0, min(100.0, total))


def score(
    features_df: pd.DataFrame,
    policy: dict[str, Any],
    reference: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any], bool]:
    """Compute GPI component scores, weighted points, total GPI, and driver explanations.

    Returns (scores_df, reference_dict, scoring_available).
    When len(features_df) < min_cohort and no frozen reference is supplied,
    suppresses scores and returns scoring_available=False per docs/05_Analytics.md.
    """
    weights: dict[str, float] = policy["weights"]
    min_cohort = int(policy["min_cohort"])
    n = len(features_df)

    base_out = pd.DataFrame(
        {"RestaurantID": features_df["RestaurantID"].astype(str).values},
        index=features_df.index,
    )

    if reference is None and n < min_cohort:
        for k in REQUIRED_WEIGHT_KEYS:
            base_out[f"comp_{k}"] = np.nan
            base_out[f"pts_{k}"] = np.nan
        base_out["gpi"] = np.nan
        base_out["gpi_status"] = "Insufficient data"
        base_out["top_positive_driver"] = ""
        base_out["top_negative_driver"] = ""
        base_out["score_explanation"] = (
            f"Cohort size ({n}) is below minimum threshold ({min_cohort}); GPI suppressed."
        )
        return base_out, {
            "cohort_n": n,
            "scoring_available": False,
            "reason": f"Cohort size ({n}) < min_cohort ({min_cohort}).",
        }, False

    if reference is None:
        # Check mandatory feature availability across dataset
        q_growth_rate, ref_gr = _rank_scores(features_df["growth_rate"])
        q_scale, ref_sc = _rank_scores(features_df["scale"])
        q_cost_burden, ref_cb = _rank_scores(features_df["cost_burden"])
        q_quality, ref_qp = _rank_scores(features_df["quality_proxy"])
        q_headroom, ref_hr = _rank_scores(features_df["headroom_proxy"])
        ref_out: dict[str, Any] = {
            "cohort_n": n,
            "scoring_available": True,
            "weights": dict(weights),
            "distributions": {
                "growth_rate": ref_gr,
                "scale": ref_sc,
                "cost_burden": ref_cb,
                "quality_proxy": ref_qp,
                "headroom_proxy": ref_hr,
            },
        }
    else:
        dists = reference["distributions"]
        q_growth_rate = pd.Series(
            [_rank_against_reference(float(v), dists["growth_rate"]["values"]) for v in features_df["growth_rate"]],
            index=features_df.index,
        )
        q_scale = pd.Series(
            [_rank_against_reference(float(v), dists["scale"]["values"]) for v in features_df["scale"]],
            index=features_df.index,
        )
        q_cost_burden = pd.Series(
            [_rank_against_reference(float(v), dists["cost_burden"]["values"]) for v in features_df["cost_burden"]],
            index=features_df.index,
        )
        q_quality = pd.Series(
            [_rank_against_reference(float(v), dists["quality_proxy"]["values"]) for v in features_df["quality_proxy"]],
            index=features_df.index,
        )
        q_headroom = pd.Series(
            [_rank_against_reference(float(v), dists["headroom_proxy"]["values"]) for v in features_df["headroom_proxy"]],
            index=features_df.index,
        )
        ref_out = reference

    # Five component formulas per docs/05_Analytics.md
    comp_growth = (q_growth_rate + q_scale) / 2.0
    comp_cost = 100.0 - q_cost_burden
    comp_quality = q_quality
    comp_balance = pd.to_numeric(features_df["channel_balance_raw"], errors="coerce").clip(0.0, 100.0)
    comp_logistics = q_headroom

    base_out["comp_growth"] = comp_growth
    base_out["comp_cost"] = comp_cost
    base_out["comp_quality"] = comp_quality
    base_out["comp_balance"] = comp_balance
    base_out["comp_logistics"] = comp_logistics

    # Weighted points
    total_gpi = pd.Series(0.0, index=features_df.index, dtype=float)
    valid_all = pd.Series(True, index=features_df.index, dtype=bool)
    for k in REQUIRED_WEIGHT_KEYS:
        c_col = base_out[f"comp_{k}"]
        pts = c_col * float(weights[k])
        base_out[f"pts_{k}"] = pts
        valid_all &= c_col.notna() & np.isfinite(c_col)
        total_gpi = total_gpi + pts.fillna(0.0)

    total_gpi = total_gpi.where(valid_all, np.nan)
    if valid_all.any():
        mn = float(total_gpi[valid_all].min())
        mx = float(total_gpi[valid_all].max())
        if mn < -1e-6 or mx > 100.0 + 1e-6:
            raise ValueError(f"GPI out of [0, 100] bounds: min={mn}, max={mx}")
        total_gpi = total_gpi.clip(0.0, 100.0)

    base_out["gpi"] = total_gpi
    base_out["gpi_status"] = np.where(valid_all, "Scored", "Incomplete inputs")

    # Component cohort medians saved in reference for radar overlay (fixed reference!)
    if reference is None:
        ref_out["component_medians"] = {
            k: round(float(base_out[f"comp_{k}"].median()), 4)
            for k in REQUIRED_WEIGHT_KEYS
            if base_out[f"comp_{k}"].notna().any()
        }
        ref_out["gpi_median"] = (
            round(float(total_gpi.median()), 4) if total_gpi.notna().any() else None
        )

    # Identify top positive & negative drivers and concise explanation per row
    pos_drivers: list[str] = []
    neg_drivers: list[str] = []
    explanations: list[str] = []

    for idx in base_out.index:
        if not bool(valid_all.loc[idx]):
            pos_drivers.append("N/A")
            neg_drivers.append("N/A")
            explanations.append("Score unavailable due to missing or non-finite component inputs.")
            continue

        # Sort by component score (0..100) for positive driver, and by weighted gap to 100 for drag
        comp_vals = [(k, float(base_out.loc[idx, f"comp_{k}"])) for k in REQUIRED_WEIGHT_KEYS]
        best_k, best_v = max(comp_vals, key=lambda t: (t[1], weights[t[0]]))
        gaps = [(k, (100.0 - float(base_out.loc[idx, f"comp_{k}"])) * float(weights[k])) for k in REQUIRED_WEIGHT_KEYS]
        worst_k, worst_gap = max(gaps, key=lambda t: t[1])
        worst_v = float(base_out.loc[idx, f"comp_{worst_k}"])

        pos_drivers.append(f"{COMPONENT_LABELS[best_k]} ({best_v:.1f}/100)")
        neg_drivers.append(f"{COMPONENT_LABELS[worst_k]} ({worst_v:.1f}/100, -{worst_gap:.2f} pts)")

        parts = [
            f"{COMPONENT_LABELS[k]}: {float(base_out.loc[idx, f'pts_{k}']):.2f} pts "
            f"({float(base_out.loc[idx, f'comp_{k}']):.1f} × {weights[k]*100:.0f}%)"
            for k in REQUIRED_WEIGHT_KEYS
        ]
        explanations.append(
            f"GPI {float(total_gpi.loc[idx]):.2f} = " + " + ".join(parts) + "."
        )

    base_out["top_positive_driver"] = pos_drivers
    base_out["top_negative_driver"] = neg_drivers
    base_out["score_explanation"] = explanations

    return base_out.reset_index(drop=True), ref_out, True


def score_single_row_against_reference(
    row_dict: dict[str, Any],
    reference: dict[str, Any],
    policy: dict[str, Any],
) -> dict[str, Any]:
    """Score one hypothetical/simulated branch against the frozen cohort reference (never alters cohort)."""
    dists = reference["distributions"]
    weights = policy["weights"]

    comp = {
        "growth": 0.5
        * (
            _rank_against_reference(float(row_dict["growth_rate"]), dists["growth_rate"]["values"])
            + _rank_against_reference(float(row_dict["scale"]), dists["scale"]["values"])
        ),
        "cost": 100.0
        - _rank_against_reference(float(row_dict["cost_burden"]), dists["cost_burden"]["values"]),
        "quality": _rank_against_reference(
            float(row_dict["quality_proxy"]), dists["quality_proxy"]["values"]
        ),
        "balance": float(np.clip(float(row_dict["channel_balance_raw"]), 0.0, 100.0)),
        "logistics": _rank_against_reference(
            float(row_dict["headroom_proxy"]), dists["headroom_proxy"]["values"]
        ),
    }
    points, gpi = compute_weighted_gpi(comp, weights)
    return {"components": comp, "points": points, "gpi": gpi}


def _rescale_weights_shift(
    base_weights: dict[str, float],
    target_key: str,
    delta: float,
) -> dict[str, float]:
    """Shift one weight by `delta` and proportionally rescale the other four to sum to 1."""
    new_target = max(0.0, min(1.0, base_weights[target_key] + delta))
    others = [k for k in REQUIRED_WEIGHT_KEYS if k != target_key]
    other_sum = sum(base_weights[k] for k in others)
    remaining = 1.0 - new_target
    res = {target_key: new_target}
    if other_sum > 0:
        for k in others:
            res[k] = base_weights[k] * (remaining / other_sum)
    else:
        for k in others:
            res[k] = remaining / len(others)
    return res


def sensitivity_analysis(
    scored_df: pd.DataFrame,
    policy: dict[str, Any],
    recommend_fn: Any,
    delta: float = 0.05,
) -> pd.DataFrame:
    """Shift each weight by ±5pp (rescaled) plus a no-logistics variant per docs/05_Analytics.md."""
    if scored_df.empty or "gpi" not in scored_df.columns or scored_df["gpi"].isna().all():
        return pd.DataFrame()

    base_weights: dict[str, float] = policy["weights"]
    base_gpi = scored_df["gpi"].to_numpy(dtype=float)
    base_actions = [recommend_fn(r, policy)["action_code"] for _, r in scored_df.iterrows()]
    expand_min = float(policy["expand_min"])
    hold_below = float(policy["hold_below"])

    scenarios: list[tuple[str, dict[str, float]]] = []
    for k in REQUIRED_WEIGHT_KEYS:
        scenarios.append((f"{COMPONENT_LABELS[k]} +5pp", _rescale_weights_shift(base_weights, k, +delta)))
        scenarios.append((f"{COMPONENT_LABELS[k]} -5pp", _rescale_weights_shift(base_weights, k, -delta)))

    # No-logistics variant (rescale remaining 4 weights to 1)
    no_log_weights = _rescale_weights_shift(base_weights, "logistics", -base_weights["logistics"])
    scenarios.append(("No-Logistics Variant (0% logistics)", no_log_weights))

    records: list[dict[str, Any]] = []
    for label, w_map in scenarios:
        alt_gpi = np.zeros(len(scored_df), dtype=float)
        for k in REQUIRED_WEIGHT_KEYS:
            alt_gpi += scored_df[f"comp_{k}"].to_numpy(dtype=float) * float(w_map[k])

        if np.std(base_gpi) > 1e-12 and np.std(alt_gpi) > 1e-12:
            rho = float(spearmanr(base_gpi, alt_gpi).statistic)
        else:
            rho = float("nan")

        action_flips = 0
        crossed_expand = 0
        crossed_hold = 0
        for i, (_, row) in enumerate(scored_df.iterrows()):
            alt_row = row.to_dict()
            alt_row["gpi"] = float(alt_gpi[i])
            alt_act = recommend_fn(alt_row, policy)["action_code"]
            if alt_act != base_actions[i]:
                action_flips += 1
            if (base_gpi[i] >= expand_min) != (alt_gpi[i] >= expand_min):
                crossed_expand += 1
            if (base_gpi[i] < hold_below) != (alt_gpi[i] < hold_below):
                crossed_hold += 1

        diffs = alt_gpi - base_gpi
        records.append(
            {
                "scenario": label,
                "spearman_rho": round(rho, 4) if np.isfinite(rho) else None,
                "mean_abs_gpi_shift": round(float(np.mean(np.abs(diffs))), 3),
                "max_abs_gpi_shift": round(float(np.max(np.abs(diffs))), 3),
                "action_changes": int(action_flips),
                "action_change_pct": round(100.0 * action_flips / len(scored_df), 2),
                "crossed_expand_threshold": int(crossed_expand),
                "crossed_hold_threshold": int(crossed_hold),
                **{f"w_{k}": round(float(w_map[k]), 4) for k in REQUIRED_WEIGHT_KEYS},
            }
        )

    return pd.DataFrame(records)
