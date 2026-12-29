"""Validation, reconciliation, duplicate handling, and unit checks (T01, T02, T03, T15)."""

from __future__ import annotations

import pandas as pd

from src.data.validation import audit
from src.features.engineering import derive


def test_worked_example_fictional_branch_reconciles(fictional_raw: pd.DataFrame, policy: dict, mapping: dict) -> None:
    res = audit(fictional_raw, policy=policy, mapping=mapping)
    assert not res.blocked
    assert res.summary["raw_row_count"] == 1
    assert res.summary["accepted_count"] == 1
    assert res.summary["excluded_count"] == 0
    assert res.summary["duplicate_collapsed_count"] == 0
    assert res.summary["accounting_balanced"] is True
    # Preserve leading zeros in RestaurantID
    assert res.accepted.loc[0, "RestaurantID"] == "0001"


def test_t01_order_count_mismatch_excluded(fictional_raw: pd.DataFrame, policy: dict, mapping: dict) -> None:
    bad = fictional_raw.copy()
    bad.loc[0, "MonthlyOrders"] = "999"
    res = audit(bad, policy=policy, mapping=mapping)
    assert res.summary["accepted_count"] == 0
    assert res.summary["excluded_count"] == 1
    assert "ORDER_COUNT_MISMATCH" in res.excluded.loc[0, "exclusion_reason"]
    assert int(res.excluded.loc[0, "_source_row"]) == 2


def test_t02_exact_duplicate_collapsed_and_conflicting_quarantined(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    # Exact duplicate
    dup_df = pd.concat([fictional_raw, fictional_raw.copy()], ignore_index=True)
    dup_df["_source_row"] = [2, 3]
    res_dup = audit(dup_df, policy=policy, mapping=mapping)
    assert res_dup.summary["accepted_count"] == 1
    assert res_dup.summary["duplicate_collapsed_count"] == 1
    assert res_dup.summary["excluded_count"] == 0
    assert res_dup.summary["accounting_balanced"] is True

    # Conflicting duplicate for same ID
    conf_df = pd.concat([fictional_raw, fictional_raw.copy()], ignore_index=True)
    conf_df["_source_row"] = [2, 3]
    conf_df.loc[1, "OPEXRate"] = "0.40"
    res_conf = audit(conf_df, policy=policy, mapping=mapping)
    assert res_conf.summary["accepted_count"] == 0
    assert res_conf.summary["excluded_count"] == 2
    assert all("CONFLICTING_DUPLICATE" in r for r in res_conf.excluded["exclusion_reason"])


def test_t03_zero_delivery_all_instore_no_div_zero(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    row = fictional_raw.copy()
    row.loc[0, "InStoreOrdersCount"] = "1000"
    row.loc[0, "UberEatsOrdersCount"] = "0"
    row.loc[0, "DoorDashOrdersCount"] = "0"
    row.loc[0, "SelfDeliveryOrdersCount"] = "0"
    row.loc[0, "InStoreRevenue"] = "40000"
    row.loc[0, "UberEatsRevenue"] = "0"
    row.loc[0, "DoorDashRevenue"] = "0"
    row.loc[0, "SelfDeliveryRevenue"] = "0"
    row.loc[0, "SD_DeliveryTotalCost"] = "0"
    row.loc[0, "InStoreNetProfit"] = "14000"  # 40000 * (1 - 0.30 - 0.35)
    row.loc[0, "UberEatsNetProfit"] = "0"
    row.loc[0, "DoorDashNetProfit"] = "0"
    row.loc[0, "SelfDeliveryNetProfit"] = "0"
    row.loc[0, "InStoreShare"] = "1.0"
    row.loc[0, "UE_share"] = ""
    row.loc[0, "DD_share"] = ""
    row.loc[0, "SD_share"] = ""

    res = audit(row, policy=policy, mapping=mapping)
    assert res.summary["accepted_count"] == 1
    feat = derive(res.accepted)
    assert pd.isna(feat.loc[0, "agg_delivery"])
    assert feat.loc[0, "agg_all"] == 0.0
    assert feat.loc[0, "headroom_proxy"] == 0.0
    assert bool(feat.loc[0, "is_zero_delivery"]) is True


def test_t15_documented_percent_column_converted_once(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    pct_df = fictional_raw.copy()
    pct_df.loc[0, "COGSRate"] = "30"
    map_cfg = dict(mapping)
    map_cfg["percent_columns"] = ["COGSRate"]
    res = audit(pct_df, policy=policy, mapping=map_cfg)
    assert res.summary["accepted_count"] == 1
    assert abs(float(res.accepted.loc[0, "COGSRate"]) - 0.30) < 1e-9

    # Mixed percent signs must trigger ambiguity block/warning
    mixed_df = pd.concat([fictional_raw, fictional_raw.copy()], ignore_index=True)
    mixed_df["_source_row"] = [2, 3]
    mixed_df.loc[0, "RestaurantID"] = "0001"
    mixed_df.loc[1, "RestaurantID"] = "0002"
    mixed_df.loc[1, "COGSRate"] = "30%"
    res_mixed = audit(mixed_df, policy=policy, mapping=mapping)
    assert res_mixed.blocked is True
    assert "COGSRate" in res_mixed.summary["ambiguous_unit_columns"]


def test_missing_essential_numeric_excluded_not_zero_filled(
    fictional_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    miss = fictional_raw.copy()
    miss.loc[0, "OPEXRate"] = ""
    res = audit(miss, policy=policy, mapping=mapping)
    assert res.summary["accepted_count"] == 0
    assert res.summary["excluded_count"] == 1
    assert "MISSING_REQUIRED_NUMERIC" in res.excluded.loc[0, "exclusion_reason"]
