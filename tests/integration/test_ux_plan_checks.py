"""Acceptance tests on the active verified run: loss count, score invariance, export counts & repeated names."""

from __future__ import annotations

from src.analytics.filters import apply_global_filters, format_branch_option
from src.analytics.insights import explain_regional_performance
from src.data.loader import load_verified_run
from src.services.export_service import export_filtered_csv_bytes


def test_real_run_loss_rows_and_score_invariance():
    run = load_verified_run()
    assert run.ok
    df = run.restaurants

    assert len(df) == 1696
    losses = df[df["total_profit"] < 0].sort_values(["total_profit", "RestaurantID"])
    assert len(losses) == 408
    assert (losses["total_profit"] < 0).all()
    assert losses["total_profit"].iloc[0] <= losses["total_profit"].iloc[-1]

    # Scores stay identical under filtering
    south = apply_global_filters(df, subregions=["South Auckland"])
    full_map = df.set_index("RestaurantID")["gpi"].to_dict()
    for _, r in south.iterrows():
        assert r["gpi"] == full_map[r["RestaurantID"]]


def test_export_counts_match_loss_subset_vs_full_selection():
    run = load_verified_run()
    df = run.restaurants
    losses = df[df["total_profit"] < 0]
    csv_all = export_filtered_csv_bytes(df).decode("utf-8").strip().splitlines()
    csv_loss = export_filtered_csv_bytes(losses).decode("utf-8").strip().splitlines()
    assert len(csv_all) - 1 == 1696
    assert len(csv_loss) - 1 == 408


def test_regional_gap_west_vs_south_and_repeated_names():
    run = load_verified_run()
    df = run.restaurants
    by_reg = df.groupby("Subregion")["total_revenue"].sum().sort_values(ascending=False)
    gap_m = (float(by_reg.iloc[0]) - float(by_reg.iloc[1])) / 1_000_000.0
    assert by_reg.index[0] == "West Auckland"
    assert by_reg.index[1] == "South Auckland"
    assert abs(gap_m - 0.84) < 0.05

    reg_rows = [(str(k), float(v), f"{float(v)/1e6:.2f}M") for k, v in by_reg.items()]
    txt = explain_regional_performance(reg_rows, measure="Revenue")
    assert "West Auckland" in txt and "South Auckland" in txt

    dup_name = df["RestaurantName"].value_counts().idxmax()
    dups = df[df["RestaurantName"] == dup_name]
    assert len(dups) > 1
    opts = [format_branch_option(r) for _, r in dups.iterrows()]
    assert len(set(opts)) == len(dups)
