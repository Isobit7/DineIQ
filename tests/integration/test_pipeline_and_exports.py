"""Clustering guardrails, reproducibility, atomic build integrity, and export safety (T05, T06, T12, T14)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.metrics import adjusted_rand_score

from src.data.loader import load_verified_run
from src.data.validation import audit
from src.features.engineering import derive
from src.models.clustering import fit_groups
from src.pipelines.build import run_build
from src.services.export_service import export_filtered_csv_bytes, sanitize_formula_cell


def test_t05_small_cohort_and_constant_features_graceful(
    demo_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    aud = audit(demo_raw, policy=policy, mapping=mapping)
    feat = derive(aud.accepted).iloc[:9].copy()
    res = fit_groups(feat, policy=policy, n_stability_repeats=2)
    assert res.available is False
    assert (res.assignments["cluster_label"] == "Unclassified").all()

    # Constant features on >=10 rows
    const_feat = derive(aud.accepted).iloc[:12].copy().reset_index(drop=True)
    for col in (
        "orders",
        "growth_rate",
        "AOV",
        "in_store_frac",
        "ue_frac",
        "dd_frac",
        "COGSRate",
        "OPEXRate",
        "CommissionRate",
        "DeliveryRadiusKM",
        "DeliveryCostOrder",
        "margin",
    ):
        const_feat[col] = 1.0 if col in ("orders", "AOV", "DeliveryRadiusKM") else 0.1
    const_feat["CuisineType"] = "Pizza"
    const_feat["Segment"] = "QSR"
    const_feat["Subregion"] = "Demo North"
    res_const = fit_groups(const_feat, policy=policy, n_stability_repeats=2)
    assert res_const.available is False


def test_t06_reproducible_clustering_and_scores(
    demo_raw: pd.DataFrame, policy: dict, mapping: dict
) -> None:
    aud = audit(demo_raw, policy=policy, mapping=mapping)
    feat = derive(aud.accepted)
    r1 = fit_groups(feat, policy=policy, n_stability_repeats=4)
    r2 = fit_groups(feat, policy=policy, n_stability_repeats=4)
    assert r1.available and r2.available
    assert r1.selected_model["algorithm"] == r2.selected_model["algorithm"]
    assert r1.selected_model["k"] == r2.selected_model["k"]
    ari = adjusted_rand_score(r1.assignments["cluster_id"], r2.assignments["cluster_id"])
    assert ari == 1.0


def test_t14_interrupted_rebuild_and_corrupted_checksum(tmp_path: Path, repo_root: Path) -> None:
    art_dir = tmp_path / "artifacts"
    proc_dir = tmp_path / "processed"
    demo_file = repo_root / "data" / "demo" / "synthetic_restaurants_demo.csv"

    # First good build
    m1 = run_build(
        input_path=demo_file,
        policy_path=repo_root / "policy.json",
        mapping_path=repo_root / "config" / "column_mapping.json",
        artifacts_dir=art_dir,
        processed_dir=proc_dir,
        mode="demo",
        n_stability_repeats=2,
    )
    loaded1 = load_verified_run(art_dir)
    assert loaded1.ok is True
    assert loaded1.run_id == m1["run_id"]

    # Simulated interrupted rebuild preserves previous verified run with warning
    try:
        run_build(
            input_path=demo_file,
            policy_path=repo_root / "policy.json",
            mapping_path=repo_root / "config" / "column_mapping.json",
            artifacts_dir=art_dir,
            processed_dir=proc_dir,
            mode="demo",
            n_stability_repeats=2,
            simulate_interrupt=True,
        )
        raise AssertionError("Expected RuntimeError on simulated interrupt")
    except RuntimeError:
        pass

    loaded_after = load_verified_run(art_dir)
    assert loaded_after.ok is True
    assert loaded_after.run_id == m1["run_id"]
    assert loaded_after.stale_warning is not None

    # Corrupting restaurants.csv triggers checksum rejection
    target_csv = art_dir / "runs" / m1["run_id"] / "restaurants.csv"
    target_csv.write_text(target_csv.read_text(encoding="utf-8") + "\n#corrupt", encoding="utf-8")
    loaded_bad = load_verified_run(art_dir)
    assert loaded_bad.ok is False
    assert "Checksum mismatch" in (loaded_bad.error_message or "")


def test_export_formula_injection_escaped() -> None:
    assert sanitize_formula_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_formula_cell("+cmd|'/c calc'!A0") == "'+cmd|'/c calc'!A0"
    assert sanitize_formula_cell("@danger") == "'@danger"
    assert sanitize_formula_cell(-12.5) == -12.5

    df = pd.DataFrame(
        {
            "RestaurantID": ["0001"],
            "RestaurantName": ["=EVIL()"],
            "total_profit": [-500.0],
            "gpi": [42.1234],
            "run_id": ["demo_test"],
            "mode": ["demo"],
        }
    )
    csv_text = export_filtered_csv_bytes(df).decode("utf-8-sig")
    assert "'=EVIL()" in csv_text
    assert "-500.0" in csv_text
