"""Worked example KPI math, portfolio margin, and GPI scoring tests (T04, T07, T13)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.analytics.scoring import compute_weighted_gpi, score
from src.data.validation import audit
from src.features.engineering import compute_portfolio_summary, derive


def test_fictional_branch_exact_worked_example(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    res = audit(fictional_raw, policy=policy, mapping=mapping)
    feat = derive(res.accepted)
    r = feat.iloc[0]

    assert r["RestaurantID"] == "0001"
    assert r["total_revenue"] == pytest.approx(40000.0, abs=0.0001)
    assert r["total_profit"] == pytest.approx(8700.0, abs=0.0001)
    assert r["margin"] == pytest.approx(0.2175, abs=0.0001)
    assert r["scale"] == pytest.approx(1040.0, abs=0.0001)
    assert r["growth_rate"] == pytest.approx(0.04, abs=0.0001)
    assert r["cost_burden"] == pytest.approx(0.65, abs=0.0001)
    assert r["agg_delivery"] == pytest.approx(500.0 / 600.0, abs=0.0001)
    assert r["agg_all"] == pytest.approx(0.50, abs=0.0001)
    assert r["headroom_proxy"] == pytest.approx(60.0, abs=0.0001)
    assert r["quality_proxy"] == pytest.approx(8.70, abs=0.0001)
    assert r["channel_balance_raw"] == pytest.approx(93.3333333333, abs=0.0001)


def test_t04_portfolio_margin_vs_median_margin() -> None:
    df = pd.DataFrame(
        {
            "total_revenue": [100.0, 900.0],
            "total_profit": [50.0, 90.0],
            "margin": [0.50, 0.10],
            "orders": [10.0, 90.0],
        }
    )
    summary = compute_portfolio_summary(df)
    assert summary["portfolio_margin"] == pytest.approx(0.14, abs=0.0001)
    assert summary["branch_median_margin"] == pytest.approx(0.30, abs=0.0001)


def test_t07_weighted_gpi_components(policy: dict) -> None:
    pts, gpi = compute_weighted_gpi(
        {"growth": 90.0, "cost": 80.0, "quality": 85.0, "balance": 60.0, "logistics": 70.0},
        policy["weights"],
    )
    assert pts["growth"] == pytest.approx(27.0, abs=0.0001)
    assert pts["cost"] == pytest.approx(20.0, abs=0.0001)
    assert pts["quality"] == pytest.approx(17.0, abs=0.0001)
    assert pts["balance"] == pytest.approx(9.0, abs=0.0001)
    assert pts["logistics"] == pytest.approx(7.0, abs=0.0001)
    assert gpi == pytest.approx(80.0, abs=0.0001)


def test_t13_constant_feature_gives_50(policy: dict) -> None:
    n = 10
    df = pd.DataFrame(
        {
            "RestaurantID": [f"{i:04d}" for i in range(1, n + 1)],
            "growth_rate": [0.05] * n,  # constant
            "scale": [1000.0] * n,  # constant
            "cost_burden": [0.65] * n,  # constant
            "quality_proxy": np.linspace(5.0, 14.0, n),
            "headroom_proxy": [20.0] * n,  # constant
            "channel_balance_raw": [80.0] * n,
        }
    )
    scored, ref, ok = score(df, policy=policy)
    assert ok is True
    assert (scored["comp_growth"] == 50.0).all()
    assert (scored["comp_cost"] == 50.0).all()
    assert (scored["comp_logistics"] == 50.0).all()
    assert ref["distributions"]["growth_rate"]["constant"] is True


def test_single_row_cohort_suppresses_score(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    res = audit(fictional_raw, policy=policy, mapping=mapping)
    feat = derive(res.accepted)
    scored, ref, ok = score(feat, policy=policy)
    assert ok is False
    assert pd.isna(scored.loc[0, "gpi"])
    assert scored.loc[0, "gpi_status"] == "Insufficient data"
    assert ref["scoring_available"] is False
