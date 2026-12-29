"""Unit tests for DineIQ chart builders in ui.charts."""

from __future__ import annotations

import pandas as pd
import pytest

from ui.charts import chart_theme, cluster_charts, comparison_charts, dashboard_charts, restaurant_charts


def test_histogram_edges() -> None:
    bars = dashboard_charts.histogram(pd.DataFrame({"gpi": [0, 9, 10, 99, 100, None]})).data[0]
    assert list(bars.y) == [2, 1, 0, 0, 0, 0, 0, 0, 0, 2]


def test_region_handles_losses_and_zero() -> None:
    for values in [[-1], [-2, 3], [0]]:
        chart = dashboard_charts.region([(str(i), v, str(v)) for i, v in enumerate(values)])
        low, high = chart.layout.yaxis.range
        assert low <= min(0, *values) and high >= max(0, *values) and high > low


@pytest.mark.parametrize("profit", [-12, 0, 35])
def test_cost_bridge_reconciles(profit: float) -> None:
    data = dict(
        total_revenue=100,
        estimated_cogs_dollars=25,
        estimated_opex_dollars=30,
        estimated_commission_dollars=8,
        SD_DeliveryTotalCost=2,
        total_profit=profit,
    )
    trace = restaurant_charts.waterfall(data).data[0]
    assert sum(trace.y[:-1]) == pytest.approx(profit)
    assert trace.measure[-1] == "total"
    assert ("Other" in trace.x) == (profit != 35)


def test_filtered_groups() -> None:
    df = pd.DataFrame(
        {
            "cluster_id": [1, 1],
            "cluster_label": ["Local", "Local"],
            "RestaurantName": ["A", "B"],
            "CuisineType": ["Thai", "Thai"],
            "orders": [0, 100],
            "gpi": [20, 80],
            "margin": [-0.1, 0.1],
            **{"comp_" + k: [20, 80] for k in chart_theme.FACTORS},
        }
    )
    assert len(cluster_charts.bubbles(df).data[0].x) == 2
    assert sum(cluster_charts.cuisines(df).data[0].values) == 2
    assert cluster_charts.strengths(df).data[0].z[0][0] == 50
    assert list(comparison_charts.gaps(df.iloc[0], df.iloc[1]).data[0].x) == [20, 80]


def test_missing_score() -> None:
    assert restaurant_charts.gauge(float("nan")) == restaurant_charts.gauge(None) == ""
