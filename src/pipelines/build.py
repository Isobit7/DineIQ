"""Batch pipeline orchestrator with deterministic run IDs, staging, verification, and atomic publish (docs/03_Architecture.md)."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src import __version__
from src.analytics.policy import load_policy
from src.analytics.recommendations import recommend
from src.analytics.scoring import score, sensitivity_analysis
from src.data.ingest import compute_sha256, load, load_mapping
from src.data.loader import CURRENT_RUN_POINTER, verify_run_directory
from src.data.validation import audit
from src.features.engineering import compute_portfolio_summary, derive
from src.models.clustering import fit_groups
from src.models.evaluation import summarize_clusters


def _compute_run_id(
    source_sha256: str,
    policy: dict[str, Any],
    mapping: dict[str, Any],
    mode: str,
    feature_variant: str = "baseline_full",
) -> str:
    payload = json.dumps(
        {
            "source_sha256": source_sha256,
            "policy": policy,
            "mapping": mapping,
            "code_version": __version__,
            "mode": mode,
            "feature_variant": feature_variant,
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return f"{mode}_{digest}"


def _compute_deterministic_audit(df: pd.DataFrame) -> dict[str, Any]:
    """Dynamically detect deterministic relationships and repeated branch names."""
    if df.empty:
        return {}
    # 1. GrowthFactor determined by Subregion?
    gf_nunique_by_sub = df.groupby("Subregion")["GrowthFactor"].nunique()
    gf_by_sub = {
        str(sub): sorted(float(v) for v in vals)
        for sub, vals in df.groupby("Subregion")["GrowthFactor"].unique().items()
    }
    gf_determined_by_subregion = bool((gf_nunique_by_sub == 1).all())

    # 2. DeliveryCostOrder vs DeliveryRadiusKM linear relationship
    rad = pd.to_numeric(df["DeliveryRadiusKM"], errors="coerce")
    cost = pd.to_numeric(df["DeliveryCostOrder"], errors="coerce")
    rad_cost_corr = float(rad.corr(cost)) if rad.nunique() > 1 and cost.nunique() > 1 else None
    max_lin_resid = None
    slope = None
    intercept = None
    if rad_cost_corr is not None and np.isfinite(rad_cost_corr):
        m, b = np.polyfit(rad.to_numpy(float), cost.to_numpy(float), 1)
        slope = round(float(m), 6)
        intercept = round(float(b), 6)
        max_lin_resid = round(float(np.max(np.abs(cost.to_numpy(float) - (m * rad.to_numpy(float) + b)))), 6)

    # 3. Cuisine-fixed delivery share ratios? (Check both exact constancy and within integer-rounding tolerance 0.005)
    share_fixed = False
    share_spread_max = None
    if {"UE_share", "DD_share", "SD_share"}.issubset(df.columns):
        spans = df.groupby("CuisineType")[["UE_share", "DD_share", "SD_share"]].agg(lambda s: float(s.max() - s.min()))
        share_spread_max = round(float(spans.max().max()), 6)
        share_fixed = bool(share_spread_max <= 0.005)

    return {
        "unique_restaurant_ids": int(df["RestaurantID"].nunique()),
        "unique_restaurant_names": int(df["RestaurantName"].nunique()),
        "rows_sharing_duplicate_name": int(df["RestaurantName"].duplicated(keep=False).sum()),
        "top_repeated_names": {
            str(k): int(v) for k, v in df["RestaurantName"].value_counts().head(5).items()
        },
        "growth_factor_determined_by_subregion": gf_determined_by_subregion,
        "growth_factor_by_subregion": gf_by_sub,
        "delivery_cost_radius_corr": round(rad_cost_corr, 7) if rad_cost_corr is not None and np.isfinite(rad_cost_corr) else None,
        "delivery_cost_radius_slope": slope,
        "delivery_cost_radius_intercept": intercept,
        "delivery_cost_radius_max_abs_resid": max_lin_resid,
        "unique_radius_count": int(rad.nunique()),
        "unique_radius_cost_pairs": int(len(df[["DeliveryRadiusKM", "DeliveryCostOrder"]].drop_duplicates())),
        "delivery_shares_fixed_within_cuisine": share_fixed,
        "delivery_shares_max_cuisine_spread": share_spread_max,
    }


def _compute_policy_review(combined: pd.DataFrame, policy: dict[str, Any]) -> dict[str, Any]:
    """Compare approved HOLD rule vs branch-evidence alternative and quantify regional growth impact."""
    from scipy.stats import rankdata, spearmanr

    if combined.empty or "gpi" not in combined.columns or combined["gpi"].isna().all():
        return {"available": False}

    margin_floor = float(policy["margin_floor"])
    exposure_min = float(policy["exposure_min"])
    expand_min = float(policy["expand_min"])
    hold_below = float(policy["hold_below"])
    weights = policy["weights"]

    def _alt_action(r: pd.Series) -> str:
        gpi = float(r["gpi"])
        m = float(r["margin"])
        gr = float(r["growth_rate"])
        exp = float(r["agg_all"])
        po = float(r["platform_orders"])
        pp = float(r["platform_profit"])
        if m <= 0.0 or gpi < hold_below or (gr < 0.0 and m < margin_floor):
            return "HOLD"
        if exp >= exposure_min and (m < margin_floor or (po > 0.0 and pp <= 0.0)):
            return "REBALANCE"
        if gpi >= expand_min and gr > 0.0 and m >= margin_floor:
            return "REVIEW_EXPANSION"
        return "OPTIMIZE"

    alt_actions = combined.apply(_alt_action, axis=1)
    approved_counts = {str(k): int(v) for k, v in combined["action_code"].value_counts().items()}
    alt_counts = {str(k): int(v) for k, v in alt_actions.value_counts().items()}
    flips_mask = alt_actions != combined["action_code"]

    # Regional breakdown of approved vs alternative
    by_sub: list[dict[str, Any]] = []
    for sub, grp in combined.groupby("Subregion", sort=True):
        sub_alt = alt_actions.loc[grp.index]
        neg_growth = bool((grp["growth_rate"] < 0).all())
        by_sub.append(
            {
                "Subregion": str(sub),
                "count": int(len(grp)),
                "growth_factor_min": round(float(grp["GrowthFactor"].min()), 4),
                "growth_factor_max": round(float(grp["GrowthFactor"].max()), 4),
                "all_negative_growth": neg_growth,
                "loss_making_count": int((grp["margin"] <= 0).sum()),
                "profitable_count": int((grp["margin"] > 0).sum()),
                "profitable_above_floor_count": int((grp["margin"] >= margin_floor).sum()),
                "median_margin": round(float(grp["margin"].median()), 6),
                "approved_hold": int((grp["action_code"] == "HOLD").sum()),
                "alt_hold": int((sub_alt == "HOLD").sum()),
                "approved_optimize": int((grp["action_code"] == "OPTIMIZE").sum()),
                "alt_optimize": int((sub_alt == "OPTIMIZE").sum()),
                "approved_rebalance": int((grp["action_code"] == "REBALANCE").sum()),
                "alt_rebalance": int((sub_alt == "REBALANCE").sum()),
                "approved_expand": int((grp["action_code"] == "REVIEW_EXPANSION").sum()),
                "alt_expand": int((sub_alt == "REVIEW_EXPANSION").sum()),
            }
        )

    # Neutralized regional growth GPI diagnostic (Q(growth_rate)=50, Q(orders) only for scale)
    n = len(combined)
    q_orders = (
        100.0 * (rankdata(combined["orders"].to_numpy(float), method="average") - 1.0) / (n - 1.0)
        if n > 1
        else np.full(n, 50.0)
    )
    gpi_neutral = (
        float(weights["growth"]) * (0.5 * 50.0 + 0.5 * q_orders)
        + float(weights["cost"]) * combined["comp_cost"].to_numpy(float)
        + float(weights["quality"]) * combined["comp_quality"].to_numpy(float)
        + float(weights["balance"]) * combined["comp_balance"].to_numpy(float)
        + float(weights["logistics"]) * combined["comp_logistics"].to_numpy(float)
    )
    rho = float(spearmanr(combined["gpi"].to_numpy(float), gpi_neutral).statistic)
    diffs = gpi_neutral - combined["gpi"].to_numpy(float)

    mean_gpi_by_sub: dict[str, dict[str, float]] = {}
    tmp = pd.DataFrame({"Subregion": combined["Subregion"], "base": combined["gpi"], "neutral": gpi_neutral})
    for sub, g in tmp.groupby("Subregion", sort=True):
        mean_gpi_by_sub[str(sub)] = {
            "baseline_mean_gpi": round(float(g["base"].mean()), 2),
            "neutralized_mean_gpi": round(float(g["neutral"].mean()), 2),
            "shift": round(float(g["neutral"].mean() - g["base"].mean()), 2),
        }

    return {
        "available": True,
        "approved_rule_summary": f"HOLD if margin <= 0 OR growth_rate < 0 OR GPI < {hold_below:.0f}",
        "alternative_rule_summary": (
            f"HOLD if margin <= 0 OR GPI < {hold_below:.0f} OR (growth_rate < 0 AND margin < {margin_floor*100:.0f}%)"
        ),
        "note": (
            "Approved policy.json rule remains active for production action_code outputs. "
            "The alternative rule is calculated strictly as a diagnostic comparison."
        ),
        "approved_action_counts": approved_counts,
        "alternative_action_counts": alt_counts,
        "branches_changing_action": int(flips_mask.sum()),
        "branches_changing_pct": round(100.0 * float(flips_mask.sum()) / n, 2),
        "by_subregion": by_sub,
        "regional_growth_neutralized_gpi": {
            "spearman_rho": round(rho, 4),
            "mean_abs_gpi_shift": round(float(np.mean(np.abs(diffs))), 3),
            "max_abs_gpi_shift": round(float(np.max(np.abs(diffs))), 3),
            "by_subregion": mean_gpi_by_sub,
        },
    }


def _build_eda_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Precompute summary statistics for EDA tables, notebooks, and reports."""
    if df.empty:
        return {"available": False, "n": 0}

    def _dist(col: str) -> dict[str, float | None]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.empty:
            return {"count": 0, "mean": None, "median": None, "std": None, "min": None, "q25": None, "q75": None, "max": None}
        return {
            "count": int(len(s)),
            "mean": round(float(s.mean()), 4),
            "median": round(float(s.median()), 4),
            "std": round(float(s.std(ddof=1)), 4) if len(s) > 1 else 0.0,
            "min": round(float(s.min()), 4),
            "q25": round(float(s.quantile(0.25)), 4),
            "q75": round(float(s.quantile(0.75)), 4),
            "max": round(float(s.max()), 4),
        }

    def _group_table(group_col: str) -> list[dict[str, Any]]:
        rows = []
        for gval, grp in df.groupby(group_col, sort=True):
            rev = float(grp["total_revenue"].sum())
            prof = float(grp["total_profit"].sum())
            rows.append(
                {
                    group_col: str(gval),
                    "count": int(len(grp)),
                    "total_orders": int(round(float(grp["orders"].sum()))),
                    "total_revenue": round(rev, 2),
                    "total_profit": round(prof, 2),
                    "portfolio_margin": round(prof / rev, 6) if rev != 0 else None,
                    "median_margin": round(float(grp["margin"].median()), 6) if grp["margin"].notna().any() else None,
                    "median_growth_rate": round(float(grp["growth_rate"].median()), 6) if grp["growth_rate"].notna().any() else None,
                    "median_agg_all": round(float(grp["agg_all"].median()), 6) if grp["agg_all"].notna().any() else None,
                    "median_gpi": round(float(grp["gpi"].median()), 4) if "gpi" in grp.columns and grp["gpi"].notna().any() else None,
                }
            )
        rows.sort(key=lambda r: r["total_revenue"], reverse=True)
        return rows

    channel_totals = {
        "InStore": {
            "orders": int(round(float(df["InStoreOrdersCount"].sum()))),
            "revenue": round(float(df["InStoreRevenue"].sum()), 2),
            "profit": round(float(df["InStoreNetProfit"].sum()), 2),
            "loss_making_branches": int((df["InStoreNetProfit"] < 0).sum()),
        },
        "UberEats": {
            "orders": int(round(float(df["UberEatsOrdersCount"].sum()))),
            "revenue": round(float(df["UberEatsRevenue"].sum()), 2),
            "profit": round(float(df["UberEatsNetProfit"].sum()), 2),
            "loss_making_branches": int((df["UberEatsNetProfit"] < 0).sum()),
        },
        "DoorDash": {
            "orders": int(round(float(df["DoorDashOrdersCount"].sum()))),
            "revenue": round(float(df["DoorDashRevenue"].sum()), 2),
            "profit": round(float(df["DoorDashNetProfit"].sum()), 2),
            "loss_making_branches": int((df["DoorDashNetProfit"] < 0).sum()),
        },
        "SelfDelivery": {
            "orders": int(round(float(df["SelfDeliveryOrdersCount"].sum()))),
            "revenue": round(float(df["SelfDeliveryRevenue"].sum()), 2),
            "profit": round(float(df["SelfDeliveryNetProfit"].sum()), 2),
            "loss_making_branches": int((df["SelfDeliveryNetProfit"] < 0).sum()),
        },
    }
    for ch, stats in channel_totals.items():
        stats["margin"] = round(stats["profit"] / stats["revenue"], 6) if stats["revenue"] > 0 else None

    corr_cols = [
        "orders",
        "total_revenue",
        "total_profit",
        "margin",
        "growth_rate",
        "AOV",
        "cost_burden",
        "COGSRate",
        "OPEXRate",
        "CommissionRate",
        "agg_all",
        "DeliveryRadiusKM",
        "DeliveryCostOrder",
    ]
    avail_corr = [c for c in corr_cols if c in df.columns and df[c].nunique(dropna=True) > 1]
    corr_matrix = (
        df[avail_corr].apply(pd.to_numeric, errors="coerce").corr().round(4).to_dict()
        if len(avail_corr) >= 2
        else {}
    )

    action_counts = (
        {str(k): int(v) for k, v in df["action_code"].value_counts().items()}
        if "action_code" in df.columns
        else {}
    )

    # Outlier counts via 1.5*IQR rule (reported, never deleted!)
    outliers: dict[str, int] = {}
    for col in ("orders", "total_revenue", "total_profit", "margin", "growth_rate", "AOV", "cost_burden"):
        if col in df.columns:
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(s) >= 4:
                q1, q3 = s.quantile(0.25), s.quantile(0.75)
                iqr = q3 - q1
                lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                outliers[col] = int(((s < lo) | (s > hi)).sum())

    return {
        "available": True,
        "n": int(len(df)),
        "portfolio": compute_portfolio_summary(df),
        "distributions": {
            col: _dist(col)
            for col in (
                "total_revenue",
                "total_profit",
                "margin",
                "orders",
                "growth_rate",
                "AOV",
                "cost_burden",
                "agg_all",
                "agg_delivery",
                "DeliveryRadiusKM",
                "DeliveryCostOrder",
                "gpi",
            )
            if col in df.columns
        },
        "by_subregion": _group_table("Subregion"),
        "by_cuisine": _group_table("CuisineType"),
        "by_segment": _group_table("Segment"),
        "channel_totals": channel_totals,
        "correlations": corr_matrix,
        "action_counts": action_counts,
        "iqr_outlier_counts": outliers,
    }


def _record_failed_rebuild(artifacts_dir: Path, error_msg: str) -> None:
    """Keep previous verified run intact while recording the failure warning in current_run.json."""
    pointer_path = artifacts_dir / CURRENT_RUN_POINTER
    if pointer_path.is_file():
        try:
            with pointer_path.open("r", encoding="utf-8") as fh:
                pointer = json.load(fh)
            pointer["last_build_failed"] = True
            pointer["last_build_error"] = error_msg
            pointer["last_build_attempt_utc"] = datetime.now(timezone.utc).isoformat()
            with pointer_path.open("w", encoding="utf-8") as fh:
                json.dump(pointer, fh, indent=2)
        except Exception:
            pass


def _write_json(path: Path, payload: Any) -> None:
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)


def run_build(
    input_path: str | Path,
    policy_path: str | Path = "policy.json",
    mapping_path: str | Path = "config/column_mapping.json",
    artifacts_dir: str | Path = "artifacts",
    processed_dir: str | Path = "data/processed",
    mode: str = "real",
    sheet_name: str | int | None = None,
    include_categoricals: bool = True,
    feature_variant: str = "baseline_full",
    n_stability_repeats: int = 10,
    simulate_interrupt: bool = False,
) -> dict[str, Any]:
    """Execute end-to-end batch pipeline and atomically publish a verified run."""
    t0 = time.perf_counter()
    if mode not in {"real", "demo"}:
        raise ValueError(f"Invalid mode '{mode}'. Use 'real' or 'demo'.")

    artifacts_root = Path(artifacts_dir)
    runs_root = artifacts_root / "runs"
    staging_root = artifacts_root / "staging"
    runs_root.mkdir(parents=True, exist_ok=True)
    staging_root.mkdir(parents=True, exist_ok=True)

    try:
        policy = load_policy(policy_path)
        mapping = load_mapping(mapping_path) if Path(mapping_path).is_file() else load_mapping(None)
        raw_df, ingest_meta = load(input_path, mapping=mapping, sheet_name=sheet_name)

        # Safety guard: prevent accidental demo file masquerading as real run
        if mode == "real" and ("demo" in Path(input_path).name.lower() or "fictional" in Path(input_path).name.lower()):
            raise ValueError(
                f"Refusing to run '{input_path}' in mode='real'. Pass --mode demo explicitly for synthetic/demo fixtures."
            )

        audit_res = audit(raw_df, policy=policy, mapping=mapping)
        run_id = _compute_run_id(ingest_meta["sha256"], policy, mapping, mode, feature_variant=feature_variant)

        if audit_res.blocked:
            err_msg = f"Validation blocked build: {audit_res.block_reason}"
            _record_failed_rebuild(artifacts_root, err_msg)
            raise RuntimeError(err_msg)

        accepted_df = audit_res.accepted
        features_df = derive(accepted_df) if not accepted_df.empty else pd.DataFrame()

        if features_df.empty:
            err_msg = "Zero eligible branches remained after validation; cannot build analytical outputs."
            _record_failed_rebuild(artifacts_root, err_msg)
            raise RuntimeError(err_msg)

        # Scoring & reference distribution (independent of clustering)
        scores_df, reference_dict, scoring_ok = score(features_df, policy=policy, reference=None)

        # Clustering & PCA
        cluster_res = fit_groups(
            features_df,
            policy=policy,
            include_categoricals=include_categoricals,
            n_stability_repeats=n_stability_repeats,
            feature_variant=feature_variant,
        )

        # Enforce strict one-to-one joins by RestaurantID
        base_ids = features_df["RestaurantID"].astype(str).tolist()
        if len(base_ids) != len(set(base_ids)):
            raise RuntimeError("Duplicate RestaurantID detected in derived features prior to join.")
        if scores_df["RestaurantID"].astype(str).tolist() != base_ids:
            scores_df = scores_df.set_index("RestaurantID").loc[base_ids].reset_index()
        if cluster_res.assignments["RestaurantID"].astype(str).tolist() != base_ids:
            cluster_res.assignments = (
                cluster_res.assignments.set_index("RestaurantID").loc[base_ids].reset_index()
            )

        # Combine into single authoritative table
        score_cols_add = [c for c in scores_df.columns if c != "RestaurantID"]
        cluster_cols_add = [c for c in cluster_res.assignments.columns if c != "RestaurantID"]
        combined = features_df.merge(
            scores_df[["RestaurantID", *score_cols_add]], on="RestaurantID", how="inner", validate="one_to_one"
        ).merge(
            cluster_res.assignments[["RestaurantID", *cluster_cols_add]], on="RestaurantID", how="inner", validate="one_to_one"
        )

        assert len(combined) == len(features_df), "Join changed eligible branch count!"

        # Priority action engine
        rec_rows = [recommend(r, policy) for _, r in combined.iterrows()]
        combined["action_code"] = [r["action_code"] for r in rec_rows]
        combined["trigger"] = [r["trigger"] for r in rec_rows]
        combined["reason"] = [r["reason"] for r in rec_rows]
        combined["evidence"] = [r["evidence"] for r in rec_rows]
        combined["next_measure"] = [r["next_measure"] for r in rec_rows]
        combined["risk_override"] = [bool(r["risk_override"]) for r in rec_rows]

        combined_flags: list[str] = []
        for idx, rec in enumerate(rec_rows):
            parts: list[str] = []
            af = str(combined.loc[idx, "audit_flags"]) if "audit_flags" in combined.columns else ""
            if af:
                parts.extend([p for p in af.split(";") if p])
            parts.extend(rec["risk_flags"])
            # Preserve order while deduplicating
            combined_flags.append(";".join(dict.fromkeys(parts)))
        combined["flags"] = combined_flags
        combined["run_id"] = run_id
        combined["mode"] = mode
        combined["period"] = ingest_meta["period_label"]

        # Sort canonically by GPI descending (NaNs last), then RestaurantID ascending
        combined = combined.sort_values(
            by=["gpi", "RestaurantID"], ascending=[False, True], na_position="last"
        ).reset_index(drop=True)

        # Profiles & sensitivity analysis
        profiles_df = (
            summarize_clusters(combined, cluster_col="cluster_id")
            if cluster_res.available
            else pd.DataFrame()
        )
        sens_df = (
            sensitivity_analysis(combined, policy=policy, recommend_fn=recommend, delta=0.05)
            if scoring_ok
            else pd.DataFrame()
        )
        eda_dict = _build_eda_summary(combined)
        det_audit = _compute_deterministic_audit(combined)
        policy_review_dict = _compute_policy_review(combined, policy)

        # Write to staging folder first (atomic publish!)
        stage_dir = staging_root / f"{run_id}_{int(time.time() * 1000)}"
        stage_dir.mkdir(parents=True, exist_ok=True)

        # Save core artifacts
        combined.to_csv(stage_dir / "restaurants.csv", index=False, encoding="utf-8")
        combined.to_parquet(stage_dir / "restaurants.parquet", index=False)

        if not audit_res.excluded.empty:
            audit_res.excluded.to_csv(stage_dir / "exclusions.csv", index=False, encoding="utf-8")
        else:
            pd.DataFrame(columns=["_source_row", "RestaurantID", "exclusion_reason", "exclusion_detail"]).to_csv(
                stage_dir / "exclusions.csv", index=False, encoding="utf-8"
            )

        if not audit_res.duplicates_collapsed.empty:
            audit_res.duplicates_collapsed.to_csv(
                stage_dir / "duplicates_collapsed.csv", index=False, encoding="utf-8"
            )

        profiles_df.to_csv(stage_dir / "profiles.csv", index=False, encoding="utf-8")
        cluster_res.candidates.to_csv(stage_dir / "candidates.csv", index=False, encoding="utf-8")
        cluster_res.loadings.to_csv(stage_dir / "loadings.csv", index=False, encoding="utf-8")
        cluster_res.pca_variance.to_csv(stage_dir / "pca_variance.csv", index=False, encoding="utf-8")
        sens_df.to_csv(stage_dir / "sensitivity.csv", index=False, encoding="utf-8")

        _write_json(
            stage_dir / "audit.json",
            {
                "ingest": ingest_meta,
                "validation": audit_res.summary,
                "deterministic_audit": det_audit,
                "warnings": audit_res.warnings,
                "errors": audit_res.errors,
            },
        )
        _write_json(stage_dir / "policy_review.json", policy_review_dict)
        _write_json(stage_dir / "reference.json", reference_dict)
        _write_json(
            stage_dir / "model_metadata.json",
            {
                "selected_model": cluster_res.selected_model,
                "clustering_available": cluster_res.available,
                "unavailable_reason": cluster_res.unavailable_reason,
                "preprocessing": cluster_res.preprocessing_metadata,
                "numeric_only_comparison": cluster_res.numeric_only_comparison,
                "redundancy_pairs": cluster_res.redundancy_pairs,
                "warnings": cluster_res.warnings,
            },
        )
        _write_json(stage_dir / "dendrogram.json", cluster_res.dendrogram_data)
        _write_json(stage_dir / "dbscan.json", cluster_res.dbscan_summary)
        _write_json(stage_dir / "eda_summary.json", eda_dict)

        # Save optional trusted joblib artifact for offline audit/inspection (never loaded by UI)
        if cluster_res.available and cluster_res._bundle:
            joblib.dump(cluster_res._bundle, stage_dir / "model_bundle.joblib")

        # Simulated interruption hook for T14 fault-injection verification
        if simulate_interrupt:
            shutil.rmtree(stage_dir, ignore_errors=True)
            raise RuntimeError("Simulated build interruption prior to manifest finalization.")

        # Compute SHA-256 manifest for every file in the staged run
        files_hashes: dict[str, str] = {}
        for item in sorted(stage_dir.iterdir()):
            if item.is_file() and item.name != "manifest.json":
                files_hashes[item.name] = compute_sha256(item)

        duration_sec = round(time.perf_counter() - t0, 3)
        manifest = {
            "run_id": run_id,
            "mode": mode,
            "code_version": __version__,
            "policy_version": policy["version"],
            "policy": policy,
            "seed": policy["seed"],
            "build_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "build_duration_seconds": duration_sec,
            "source_file": ingest_meta["source_file"],
            "source_sha256": ingest_meta["sha256"],
            "currency": ingest_meta["currency"],
            "currency_confirmed": ingest_meta["currency_confirmed"],
            "period_label": ingest_meta["period_label"],
            "scoring_available": scoring_ok,
            "clustering_available": cluster_res.available,
            "selected_algorithm": cluster_res.selected_model.get("algorithm"),
            "selected_k": cluster_res.selected_model.get("k"),
            "counts": {
                "raw": audit_res.summary["raw_row_count"],
                "accepted": audit_res.summary["accepted_count"],
                "excluded": audit_res.summary["excluded_count"],
                "duplicates_collapsed": audit_res.summary["duplicate_collapsed_count"],
                "accounting_balanced": audit_res.summary["accounting_balanced"],
            },
            "feature_order": cluster_res.preprocessing_metadata.get("output_feature_names", []),
            "files": files_hashes,
        }
        _write_json(stage_dir / "manifest.json", manifest)

        # Verify staged run integrity BEFORE switching pointer
        ok, verify_err, _ = verify_run_directory(stage_dir)
        if not ok:
            shutil.rmtree(stage_dir, ignore_errors=True)
            raise RuntimeError(f"Staged run verification failed: {verify_err}")

        # Move staging -> artifacts/runs/<run_id>
        final_dir = runs_root / run_id
        if final_dir.exists():
            shutil.rmtree(final_dir)
        shutil.move(str(stage_dir), str(final_dir))

        # Mirror processed outputs cleanly into data/processed/
        proc_path = Path(processed_dir)
        proc_path.mkdir(parents=True, exist_ok=True)
        shutil.copy2(final_dir / "restaurants.csv", proc_path / "restaurants.csv")
        shutil.copy2(final_dir / "restaurants.parquet", proc_path / "restaurants.parquet")
        shutil.copy2(final_dir / "exclusions.csv", proc_path / "exclusions.csv")
        shutil.copy2(final_dir / "profiles.csv", proc_path / "profiles.csv")
        shutil.copy2(final_dir / "manifest.json", proc_path / "manifest.json")

        # Atomically switch current_run.json via temp file replace
        pointer_tmp = artifacts_root / f"{CURRENT_RUN_POINTER}.tmp"
        _write_json(
            pointer_tmp,
            {
                "run_id": run_id,
                "mode": mode,
                "updated_utc": datetime.now(timezone.utc).isoformat(),
                "last_build_failed": False,
                "last_build_error": None,
            },
        )
        pointer_tmp.replace(artifacts_root / CURRENT_RUN_POINTER)

        return manifest

    except Exception as exc:
        _record_failed_rebuild(artifacts_root, str(exc))
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="DineIQ batch analytics & ML pipeline builder."
    )
    parser.add_argument("--input", required=True, help="Path to source CSV/XLSX dataset.")
    parser.add_argument("--policy", default="policy.json", help="Path to versioned policy.json.")
    parser.add_argument(
        "--mapping",
        default="config/column_mapping.json",
        help="Path to column alias & unit configuration JSON.",
    )
    parser.add_argument(
        "--mode",
        choices=["real", "demo"],
        default="real",
        help="Explicitly declare 'real' or 'demo' run mode (never silently falls back).",
    )
    parser.add_argument("--sheet", default=None, help="Excel sheet name (if XLSX has multiple sheets).")
    parser.add_argument(
        "--numeric-only",
        action="store_true",
        help="Fit primary clustering on numeric features only (exclude one-hot categoricals).",
    )
    parser.add_argument(
        "--feature-variant",
        choices=["baseline_full", "numeric_only", "reduced_redundancy", "no_geo_growth", "pure_operational"],
        default="baseline_full",
        help="Select clustering feature set (all variants are still evaluated in model_metadata.json).",
    )
    parser.add_argument(
        "--artifacts-dir",
        default="artifacts",
        help="Root directory for versioned run artifacts.",
    )
    args = parser.parse_args(argv)

    try:
        manifest = run_build(
            input_path=args.input,
            policy_path=args.policy,
            mapping_path=args.mapping,
            artifacts_dir=args.artifacts_dir,
            mode=args.mode,
            sheet_name=args.sheet,
            include_categoricals=not args.numeric_only,
            feature_variant=args.feature_variant,
        )
    except Exception as exc:
        print(f"[DineIQ BUILD FAILED] {exc}", file=sys.stderr)
        return 1

    counts = manifest["counts"]
    print(
        f"[DineIQ BUILD OK] run_id={manifest['run_id']} mode={manifest['mode']} "
        f"raw={counts['raw']} accepted={counts['accepted']} excluded={counts['excluded']} "
        f"dups={counts['duplicates_collapsed']} model={manifest['selected_algorithm']} "
        f"k={manifest['selected_k']} duration={manifest['build_duration_seconds']}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
