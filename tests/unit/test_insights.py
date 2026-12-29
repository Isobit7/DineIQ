"""Unit tests for deterministic plain-English explanation functions in src/insights.py."""

from __future__ import annotations

import pandas as pd

from src.analytics.insights import (
    build_channel_rows,
    build_strengths_and_attention,
    explain_channel_performance,
    explain_component_score,
    explain_group_difference,
    explain_growth_score,
    explain_peer_comparison,
    explain_profitability,
    explain_regional_performance,
    explain_restaurant_comparison,
    explain_scenario_changes,
    group_card_summary,
    group_display_name,
    key_comparison_differences,
)


def test_explain_regional_performance_handles_normal_single_tie_empty():
    assert "No regional data" in explain_regional_performance([])
    single = explain_regional_performance([("CBD", 10.0, "10.0M")], measure="Revenue")
    assert "Only CBD is selected" in single
    tied = explain_regional_performance([("A", 5.0, "5.0M"), ("B", 5.0, "5.0M")], measure="Revenue")
    assert "tied" in tied.lower()
    normal = explain_regional_performance(
        [("West", 21.6, "21.60M"), ("South", 20.76, "20.76M"), ("CBD", 17.36, "17.36M")],
        measure="Revenue",
    )
    assert "West generates the highest revenue" in normal
    assert "South" in normal and "CBD" in normal
    marg = explain_regional_performance(
        [("West", 14.0, "14.0%"), ("CBD", 6.0, "6.0%")],
        measure="Profit margin",
    )
    assert "8.0 percentage points" in marg


def test_explain_profitability_edge_cases():
    assert "No restaurants" in explain_profitability(0, 0)
    assert "All 10 visible restaurants are breaking even" in explain_profitability(10, 0, 5000.0)
    assert "All 5 visible restaurants are currently operating at a loss" in explain_profitability(5, 5, -500.0)
    mixed = explain_profitability(100, 24, 10000.0)
    assert "24%" in mixed and "24 of 100" in mixed and "76" in mixed
    neg_total = explain_profitability(10, 7, -12000.0, currency="NZD")
    assert "negative" in neg_total.lower()


def test_explain_component_and_growth_score():
    assert "Not enough data" in explain_component_score("cost", None, 50.0)
    assert "better controlled" in explain_component_score("cost", 80.0, 55.0)
    assert "Higher food or operating costs" in explain_component_score("cost", 30.0, 55.0)
    assert "close to typical" in explain_component_score("quality", 51.0, 50.0)
    row = {
        "gpi": 78.4,
        "comp_growth": 70.0,
        "comp_cost": 90.0,
        "comp_quality": 82.0,
        "comp_balance": 60.0,
        "comp_logistics": 50.0,
    }
    txt = explain_growth_score(row)
    assert "78/100" in txt and "Cost Control" in txt and "Delivery Potential" in txt


def test_channel_rows_and_explanation_loss_and_profit():
    prof_row = {
        "InStoreOrdersCount": 200, "InStoreRevenue": 8000, "InStoreNetProfit": 1500, "in_store_margin": 0.1875,
        "UberEatsOrdersCount": 300, "UberEatsRevenue": 12000, "UberEatsNetProfit": 900, "ue_margin": 0.075,
        "DoorDashOrdersCount": 0, "DoorDashRevenue": 0, "DoorDashNetProfit": 0, "dd_margin": None,
        "SelfDeliveryOrdersCount": 100, "SelfDeliveryRevenue": 4000, "SelfDeliveryNetProfit": 800, "sd_margin": 0.20,
    }
    rows = build_channel_rows(prof_row)
    assert len(rows) == 4
    assert rows[2]["status"] == "No orders"
    assert "All active channels are profitable" in explain_channel_performance(prof_row, "NZD")

    loss_row = dict(prof_row)
    loss_row["UberEatsNetProfit"] = -1200
    loss_row["ue_margin"] = -0.10
    msg = explain_channel_performance(loss_row, "NZD")
    assert "Uber Eats" in msg and "operating at a loss" in msg and "50%" in msg


def test_strengths_and_attention_capped_at_three():
    row = {
        "margin": -0.05, "total_profit": -2500.0, "cost_burden": 0.88, "agg_all": 0.72, "growth_rate": -0.01,
        "InStoreOrdersCount": 100, "InStoreRevenue": 4000, "InStoreNetProfit": 200,
        "UberEatsOrdersCount": 400, "UberEatsRevenue": 16000, "UberEatsNetProfit": -1800,
        "DoorDashOrdersCount": 100, "DoorDashRevenue": 4000, "DoorDashNetProfit": -900,
        "SelfDeliveryOrdersCount": 50, "SelfDeliveryRevenue": 2000, "SelfDeliveryNetProfit": 100,
        "comp_cost": 15.0, "comp_quality": 20.0, "comp_balance": 35.0, "comp_logistics": 72.0, "comp_growth": 40.0,
    }
    s, a = build_strengths_and_attention(row, cohort_medians={"logistics": 50.0}, currency="NZD")
    assert 1 <= len(s) <= 3
    assert 1 <= len(a) <= 3
    assert any("loss" in x.lower() for x in a)


def test_group_display_names_and_differences():
    assert group_display_name("Low-Margin & High-Cost") == "High-Cost Restaurants"
    assert group_display_name("Delivery-Led Operators") == "Delivery-Focused Restaurants"
    profiles = pd.DataFrame(
        [
            {"cluster_id": 0, "cluster_label": "Low-Margin & High-Cost", "margin_median": -0.06, "cost_burden_median": 0.87, "agg_all_median": 0.60, "orders_median": 1300, "gpi_median": 42.0},
            {"cluster_id": 1, "cluster_label": "Delivery-Led Operators", "margin_median": 0.16, "cost_burden_median": 0.63, "agg_all_median": 0.68, "orders_median": 1150, "gpi_median": 62.0},
        ]
    )
    summary0 = group_card_summary(profiles.iloc[0].to_dict())
    assert "Lower food" in summary0["focus"]
    diffs = explain_group_difference(profiles)
    assert len(diffs) == 3
    assert any("percentage points" in d for d in diffs)


def test_peer_scenario_and_restaurant_comparison():
    assert "percentage points higher" in explain_peer_comparison("Profit Margin", 0.22, 0.16, "pp")
    assert "more" in explain_peer_comparison("Revenue", 60000, 40000, "money", currency="NZD")
    assert "Adjust any lever" in explain_scenario_changes(
        {"total_profit": 1000, "margin": 0.1, "gpi": 50, "action_code": "OPTIMIZE"},
        {"total_profit": 1000, "margin": 0.1, "gpi": 50, "action_code": "OPTIMIZE"},
    )
    sc = explain_scenario_changes(
        {"total_profit": 1000, "margin": 0.10, "gpi": 50, "action_code": "OPTIMIZE"},
        {"total_profit": 3500, "margin": 0.20, "gpi": 64, "action_code": "REVIEW_EXPANSION"},
    )
    assert "increase" in sc and "Consider expanding" in sc

    ra = {"RestaurantName": "Alpha", "total_profit": 15000, "margin": 0.20, "gpi": 82, "orders": 1200, "cost_burden": 0.60, "agg_all": 0.45}
    rb = {"RestaurantName": "Beta", "total_profit": 2500, "margin": 0.08, "gpi": 55, "orders": 800, "cost_burden": 0.78, "agg_all": 0.70}
    kdiffs = key_comparison_differences(ra, rb, currency="NZD")
    assert len(kdiffs) == 3
    summary = explain_restaurant_comparison(ra, rb, currency="NZD")
    assert "Alpha" in summary and "winner" not in summary.lower()
