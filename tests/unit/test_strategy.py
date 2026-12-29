"""Recommendation priority rule and What-If simulator tests (T08, T09)."""

from __future__ import annotations

import pytest

from src.analytics.recommendations import recommend, simulate_what_if
from src.analytics.scoring import score
from src.data.validation import audit
from src.features.engineering import derive


def test_t08_expansion_vs_optimize_boundary(policy: dict) -> None:
    row_expand = {
        "gpi": 80.0,
        "margin": 0.10,
        "growth_rate": 0.01,
        "agg_all": 0.20,
        "platform_profit": 500.0,
        "platform_orders": 100.0,
        "delivery_orders": 150.0,
        "cost_burden": 0.60,
        "comp_growth": 80.0,
        "comp_cost": 70.0,
        "comp_quality": 85.0,
        "comp_balance": 90.0,
        "comp_logistics": 75.0,
    }
    assert recommend(row_expand, policy)["action_code"] == "REVIEW_EXPANSION"

    row_opt = dict(row_expand)
    row_opt["gpi"] = 79.999
    assert recommend(row_opt, policy)["action_code"] == "OPTIMIZE"


def test_t09_rebalance_and_hold_risk_override(policy: dict) -> None:
    row = {
        "gpi": 90.0,
        "margin": 0.08,
        "growth_rate": 0.01,
        "agg_all": 0.60,
        "platform_profit": 100.0,
        "platform_orders": 600.0,
        "delivery_orders": 600.0,
        "cost_burden": 0.62,
        "comp_growth": 90.0,
        "comp_cost": 85.0,
        "comp_quality": 95.0,
        "comp_balance": 80.0,
        "comp_logistics": 90.0,
    }
    rec_reb = recommend(row, policy)
    assert rec_reb["action_code"] == "REBALANCE"
    assert rec_reb["risk_override"] is True

    # Zero margin overrides everything -> HOLD
    row_hold = dict(row)
    row_hold["margin"] = 0.0
    rec_hold = recommend(row_hold, policy)
    assert rec_hold["action_code"] == "HOLD"
    assert rec_hold["risk_override"] is True


def test_simulator_does_not_mutate_original_and_updates_metrics(
    demo_raw, policy: dict, mapping: dict
) -> None:
    aud = audit(demo_raw, policy=policy, mapping=mapping)
    feat = derive(aud.accepted)
    scored, ref, ok = score(feat, policy=policy)
    assert ok
    combined = feat.merge(scored, on="RestaurantID")
    orig = combined.iloc[0].to_dict()
    orig_gpi = orig["gpi"]

    sim = simulate_what_if(
        orig,
        ref,
        policy,
        delta_opex_pp=-5.0,
        aov_mult=1.10,
        orders_mult=1.05,
        shift_platform_to_sd_pp=10.0,
    )
    assert combined.iloc[0]["gpi"] == pytest.approx(orig_gpi)
    assert sim["total_profit"] > orig["total_profit"]
    assert sim["cost_burden"] < orig["cost_burden"]
    assert sim["total_revenue"] > orig["total_revenue"]
    assert 0.0 <= sim["gpi"] <= 100.0
