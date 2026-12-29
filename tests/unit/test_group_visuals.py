"""Unit tests for Restaurant Groups range-and-dot statistics, insights, and 2D density grid."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.analytics.insights import (
    compute_density_grid,
    compute_group_comparison_stats,
    explain_group_headline,
    explain_group_loss_banner,
)
from ui.charts.cluster_charts import cuisines, density_heatmap, range_dot_comparison_html, strengths


def _sample_two_groups() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "RestaurantID": ["1", "2", "3", "4", "5", "6"],
            "RestaurantName": ["A", "B", "C", "D", "E", "F"],
            "CuisineType": ["Burgers", "Pizza", "Pizza", "Thai", "Thai", "Indian"],
            "cluster_id": [0, 0, 0, 1, 1, 1],
            "cluster_label": [
                "Low-Margin & High-Cost",
                "Low-Margin & High-Cost",
                "Low-Margin & High-Cost",
                "Delivery-Led Operators",
                "Delivery-Led Operators",
                "Delivery-Led Operators",
            ],
            "margin": [-0.10, -0.06, -0.02, 0.12, 0.16, 0.20],
            "gpi": [30.0, 41.6, 50.0, 55.0, 61.9, 75.0],
            "orders": [1100, 1316, 1600, 900, 1145, 1300],
            "total_profit": [-5000.0, -2000.0, 500.0, 8000.0, 10000.0, 12000.0],
            "comp_growth": [40, 50, 60, 45, 48, 52],
            "comp_cost": [10, 13, 20, 60, 63, 70],
            "comp_quality": [10, 13, 20, 60, 63, 70],
            "comp_balance": [90, 95, 98, 88, 92, 96],
            "comp_logistics": [45, 50, 55, 48, 50, 54],
        }
    )


def test_group_stats_medians_percentiles_and_losses() -> None:
    df = _sample_two_groups()
    stats = compute_group_comparison_stats(df)
    assert len(stats) == 2

    hc, dfoc = stats[0], stats[1]
    assert hc["display_name"] == "High-Cost Restaurants"
    assert hc["count"] == 3
    assert hc["loss_count"] == 2
    assert hc["margin"]["median"] == pytest.approx(-6.0)
    assert hc["margin"]["q25"] == pytest.approx(-8.0)
    assert hc["margin"]["q75"] == pytest.approx(-4.0)
    assert hc["gpi"]["median"] == pytest.approx(41.6)
    assert hc["orders"]["median"] == pytest.approx(1316.0)

    assert dfoc["display_name"] == "Delivery-Focused Restaurants"
    assert dfoc["loss_count"] == 0
    assert dfoc["margin"]["median"] == pytest.approx(16.0)
    assert dfoc["gpi"]["median"] == pytest.approx(61.9)
    assert dfoc["orders"]["median"] == pytest.approx(1145.0)


def test_dynamic_insights_and_negative_margin_banner() -> None:
    stats = compute_group_comparison_stats(_sample_two_groups())
    headline = explain_group_headline(stats)
    banner = explain_group_loss_banner(stats)
    assert "High-Cost Restaurants" in headline
    assert "negative" in headline.lower()
    assert "2 of 3" in banner
    assert "66.7%" in banner
    assert "No delivery-focused restaurant recorded a loss" in banner


def test_single_restaurant_and_single_group() -> None:
    single = _sample_two_groups().iloc[[0]]
    stats = compute_group_comparison_stats(single)
    assert len(stats) == 1
    assert stats[0]["count"] == 1
    assert stats[0]["margin"]["median"] == pytest.approx(-10.0)
    assert "Only High-Cost Restaurants" in explain_group_headline(stats)
    assert "All 1 high-cost restaurants lost money" in explain_group_loss_banner(stats)
    html_out = range_dot_comparison_html(stats)
    assert "dq-rg-zero" in html_out
    assert "-10.0%" in html_out


def test_empty_and_missing_values() -> None:
    empty_df = _sample_two_groups().iloc[0:0]
    assert compute_group_comparison_stats(empty_df) == []
    assert "No restaurant groups" in explain_group_headline([])
    assert "No loss statistics" in explain_group_loss_banner([])
    assert "No restaurants match" in range_dot_comparison_html([])

    missing_df = pd.DataFrame(
        {
            "RestaurantID": ["1", "2"],
            "cluster_id": [0, 0],
            "cluster_label": ["Low-Margin & High-Cost", "Low-Margin & High-Cost"],
            "margin": [np.nan, np.nan],
            "gpi": [np.nan, 50.0],
            "orders": [100, np.nan],
            "total_profit": [np.nan, np.nan],
        }
    )
    stats = compute_group_comparison_stats(missing_df)
    assert stats[0]["margin"]["median"] is None
    assert stats[0]["gpi"]["median"] == pytest.approx(50.0)
    assert stats[0]["orders"]["median"] == pytest.approx(100.0)
    assert "Profit data is unavailable" in explain_group_loss_banner(stats)
    assert "No data" in range_dot_comparison_html(stats)


def test_density_grid_counts_match_valid_rows() -> None:
    df = _sample_two_groups().copy()
    df.loc[df.index[0], "margin"] = np.nan
    grid = compute_density_grid(df, nbins_x=10, nbins_y=8)
    assert grid["valid_count"] == 5
    assert int(np.sum(grid["counts"])) == 5

    fig = density_heatmap(df)
    assert fig.data[0].type == "heatmap"
    assert int(np.nansum(fig.data[0].z)) == 5


def test_treemap_and_strengths_labels() -> None:
    df = _sample_two_groups()
    tm = cuisines(df)
    assert "percent root" in tm.data[0].textinfo
    assert sum(tm.data[0].values) == 6

    hm = strengths(df)
    assert list(hm.data[0].y) == ["Demand", "Cost control", "Earnings", "Order mix", "Delivery potential"]
    assert hm.layout.coloraxis.colorbar.title.text == "Score" or hm.data[0].colorbar.title.text == "Score"
