"""Regression tests verifying the real SkyCity Auckland Restaurants & Bars.csv dataset (1,696 rows)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.data.ingest import load
from src.data.loader import load_verified_run
from src.data.validation import audit
from src.features.engineering import compute_portfolio_summary, derive

REAL_CSV = Path("data/raw/SkyCity Auckland Restaurants & Bars.csv")


@pytest.mark.skipif(not REAL_CSV.is_file(), reason="Original SkyCity Auckland CSV not present.")
def test_real_dataset_schema_reconciliation_and_determinism(policy: dict, mapping: dict) -> None:
    raw, meta = load(REAL_CSV, mapping=mapping)
    assert meta["row_count_raw"] == 1696
    assert meta["column_count_raw"] == 30
    assert not meta["missing_required_columns"]

    res = audit(raw, policy=policy, mapping=mapping)
    assert not res.blocked
    assert res.summary["raw_row_count"] == 1696
    assert res.summary["accepted_count"] == 1696
    assert res.summary["excluded_count"] == 0
    assert res.summary["duplicate_collapsed_count"] == 0
    assert res.summary["accounting_balanced"] is True

    # Source InStoreShare denominator difference preserved & flagged without rejecting valid rows
    assert "source_InStoreShare" in res.accepted.columns
    assert res.accepted["audit_flags"].str.contains("SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR").sum() > 1500

    # Unique IDs vs repeated names
    assert res.accepted["RestaurantID"].nunique() == 1696
    assert res.accepted["RestaurantName"].nunique() == 256

    df = derive(res.accepted)
    port = compute_portfolio_summary(df)
    assert int(round(port["total_orders"])) == 2019134
    assert port["total_revenue"] == pytest.approx(77739306.80, abs=0.02)
    assert port["total_profit"] == pytest.approx(7866306.13, abs=0.02)
    assert port["portfolio_margin"] == pytest.approx(0.101188, abs=0.0001)
    assert int((df["total_profit"] < 0).sum()) == 408
    assert int((df["UberEatsNetProfit"] < 0).sum()) == 538
    assert int((df["DoorDashNetProfit"] < 0).sum()) == 538
    assert int((df["InStoreNetProfit"] < 0).sum()) == 0

    # Canonical InStoreShare uses MonthlyOrders; AggregatorDependence uses TotalDeliveryOrders
    in_check = df["InStoreOrdersCount"] / df["MonthlyOrders"]
    assert (df["InStoreShare"] - in_check).abs().max() < 1e-9
    tot_del = df["UberEatsOrdersCount"] + df["DoorDashOrdersCount"] + df["SelfDeliveryOrdersCount"]
    assert (df["agg_delivery"] - ((df["UberEatsOrdersCount"] + df["DoorDashOrdersCount"]) / tot_del)).abs().max() < 1e-9
    assert (df["agg_all"] - ((df["UberEatsOrdersCount"] + df["DoorDashOrdersCount"]) / df["MonthlyOrders"])).abs().max() < 1e-9

    # Deterministic relationships confirmed
    assert (df.groupby("Subregion")["GrowthFactor"].nunique() == 1).all()
    assert df["DeliveryCostOrder"].corr(df["DeliveryRadiusKM"]) > 0.99999


@pytest.mark.skipif(not REAL_CSV.is_file(), reason="Original SkyCity Auckland CSV not present.")
def test_active_production_run_integrity() -> None:
    run = load_verified_run("artifacts")
    if not run.ok or run.manifest.get("mode") != "real":
        pytest.skip("No active real production run found in artifacts/current_run.json.")

    assert run.manifest["counts"]["accepted"] == 1696
    assert run.manifest["counts"]["excluded"] == 0
    assert run.restaurants["RestaurantID"].nunique() == 1696
    assert run.restaurants["gpi"].between(0.0, 100.0).all()
    assert run.restaurants["action_code"].isin({"HOLD", "REBALANCE", "REVIEW_EXPANSION", "OPTIMIZE"}).all()
    assert run.policy_review.get("available") is True
    assert run.policy_review["branches_changing_action"] == 250
    assert len(run.model_metadata["selected_model"].get("clustering_variants", [])) >= 4
