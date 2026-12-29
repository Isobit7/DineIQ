"""Filter, disambiguation, and comparison helper tests (T10, T11)."""

from __future__ import annotations

import pytest

from src.analytics.filters import apply_global_filters, build_comparison_table, format_branch_option
from src.data.loader import load_verified_run
from src.pipelines.build import run_build


def test_t10_t11_filters_disambiguation_and_comparison_swap(tmp_path, repo_root) -> None:
    demo_file = repo_root / "data" / "demo" / "synthetic_restaurants_demo.csv"
    art_dir = tmp_path / "artifacts"
    run_build(
        input_path=demo_file,
        policy_path=repo_root / "policy.json",
        mapping_path=repo_root / "config" / "column_mapping.json",
        artifacts_dir=art_dir,
        processed_dir=tmp_path / "processed",
        mode="demo",
        n_stability_repeats=2,
    )
    run = load_verified_run(art_dir)
    df = run.restaurants

    # Duplicate display name must be disambiguated by RestaurantID
    dups = df[df["RestaurantName"] == "Demo Bistro Duplicate Name"]
    assert len(dups) == 2
    labels = [format_branch_option(r) for _, r in dups.iterrows()]
    assert len(set(labels)) == 2

    # Filtering changes visible cohort without changing a restaurant's fixed GPI
    target_id = str(df.iloc[0]["RestaurantID"])
    target_sub = str(df.iloc[0]["Subregion"])
    orig_gpi = float(df.iloc[0]["gpi"])

    filt = apply_global_filters(df, subregions=[target_sub])
    assert len(filt) < len(df)
    filt_gpi = float(filt.loc[filt["RestaurantID"] == target_id, "gpi"].iloc[0])
    assert filt_gpi == pytest.approx(orig_gpi, abs=1e-12)

    # Empty filter result
    empty = apply_global_filters(df, subregions=["NonExistentSubregion"])
    assert empty.empty

    # Comparison table swap reverses deltas exactly
    a = df.iloc[0].to_dict()
    b = df.iloc[1].to_dict()
    cmp_ab = build_comparison_table(a, b, currency="NZD")
    cmp_ba = build_comparison_table(b, a, currency="NZD")

    m_ab = cmp_ab.loc[cmp_ab["key"] == "margin", "Diff_raw"].iloc[0]
    m_ba = cmp_ba.loc[cmp_ba["key"] == "margin", "Diff_raw"].iloc[0]
    assert m_ab == pytest.approx(-m_ba, abs=1e-12)
    assert "pp" in cmp_ab.loc[cmp_ab["key"] == "margin", "A − B"].iloc[0]
