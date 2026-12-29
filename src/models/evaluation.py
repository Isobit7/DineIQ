"""Clustering metrics, ARI stability evaluation, and candidate selection (docs/05_Analytics.md)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)


def evaluate_partition(
    x_space: np.ndarray,
    labels: np.ndarray,
    min_cluster: int,
) -> dict[str, Any]:
    """Compute validity flags and internal cluster quality indices."""
    unique_labels, counts = np.unique(labels, return_counts=True)
    size_map = {int(lbl): int(cnt) for lbl, cnt in zip(unique_labels, counts)}
    min_size = int(counts.min()) if len(counts) > 0 else 0
    max_size = int(counts.max()) if len(counts) > 0 else 0
    n_clusters_found = int(len(unique_labels))
    valid = (n_clusters_found >= 2) and (min_size >= min_cluster)

    if n_clusters_found >= 2 and n_clusters_found < len(x_space):
        sil = float(silhouette_score(x_space, labels))
        ch = float(calinski_harabasz_score(x_space, labels))
        db = float(davies_bouldin_score(x_space, labels))
    else:
        sil = float("nan")
        ch = float("nan")
        db = float("nan")

    return {
        "n_clusters_found": n_clusters_found,
        "min_cluster_size": min_size,
        "max_cluster_size": max_size,
        "cluster_sizes": size_map,
        "valid": valid,
        "silhouette": sil,
        "calinski_harabasz": ch,
        "davies_bouldin": db,
    }


def select_best_candidate(candidates_df: pd.DataFrame) -> tuple[int | None, str]:
    """Select optimal model/k strictly per docs/05_Analytics.md tie-breaking rules:

    1. Filter to valid solutions (not collapsed, min cluster size >= min_cluster).
    2. Identify highest silhouette.
    3. Within 0.02 of highest silhouette, prefer:
       - higher median ARI stability (NaN treated as -inf)
       - smaller k
       - K-Means over Ward
    """
    if candidates_df.empty:
        return None, "No candidate clustering models were evaluated."

    valid_df = candidates_df[candidates_df["valid"].astype(bool)].copy()
    valid_df = valid_df[valid_df["silhouette"].notna()]
    if valid_df.empty:
        return None, "No valid clustering solution met the minimum cluster size requirement."

    max_sil = float(valid_df["silhouette"].max())
    near_best = valid_df[valid_df["silhouette"] >= (max_sil - 0.02)].copy()
    near_best["_ari_sort"] = near_best["median_ari"].fillna(-999.0)
    near_best["_algo_rank"] = near_best["algorithm"].map({"kmeans": 0, "ward": 1}).fillna(2)

    ordered = near_best.sort_values(
        by=["_ari_sort", "k", "_algo_rank", "silhouette"],
        ascending=[False, True, True, False],
    )
    winner_idx = int(ordered.index[0])
    w = ordered.loc[winner_idx]

    ari_val = w.get("median_ari")
    ari_txt = f"{float(ari_val):.3f}" if pd.notna(ari_val) else "N/A"
    rationale = (
        f"Selected {w['algorithm'].upper()} with k={int(w['k'])} "
        f"(silhouette={float(w['silhouette']):.4f}, max available={max_sil:.4f}, "
        f"median ARI stability={ari_txt}, min cluster size={int(w['min_cluster_size'])}). "
        "Tie-breaking applied per policy: within 0.02 of peak silhouette -> highest median ARI -> smaller k -> K-Means."
    )
    return winner_idx, rationale


def assess_separation_quality(silhouette: float | None, median_ari: float | None) -> list[str]:
    """Flag weak or unstable cluster separation honestly without hiding poor results."""
    flags: list[str] = []
    if silhouette is not None and np.isfinite(silhouette):
        if silhouette < 0.25:
            flags.append(
                f"WEAK_SEPARATION: silhouette ({silhouette:.3f}) < 0.25 indicates overlapping operational profiles."
            )
        elif silhouette < 0.40:
            flags.append(
                f"MODERATE_SEPARATION: silhouette ({silhouette:.3f}) indicates moderate structure with partial overlap."
            )
    if median_ari is not None and np.isfinite(median_ari):
        if median_ari < 0.60:
            flags.append(
                f"UNSTABLE_CLUSTERS: median 80%-subsample ARI ({median_ari:.3f}) < 0.60 indicates sensitivity to sample composition."
            )
    return flags


def compute_ari_pair(full_labels_common: np.ndarray, sub_labels: np.ndarray) -> float:
    """Wrapper for adjusted Rand index returning float."""
    if len(full_labels_common) < 2:
        return float("nan")
    return float(adjusted_rand_score(full_labels_common, sub_labels))


def summarize_clusters(
    df: pd.DataFrame,
    cluster_col: str = "cluster_id",
) -> pd.DataFrame:
    """Build cluster profile table with medians, IQRs, counts, and action mix."""
    if df.empty or cluster_col not in df.columns:
        return pd.DataFrame()

    profile_metrics = [
        "orders",
        "total_revenue",
        "total_profit",
        "margin",
        "growth_rate",
        "AOV",
        "cost_burden",
        "agg_all",
        "agg_delivery",
        "headroom_proxy",
        "quality_proxy",
        "DeliveryRadiusKM",
        "DeliveryCostOrder",
        "in_store_frac",
        "sd_frac",
        "gpi",
    ]
    available = [m for m in profile_metrics if m in df.columns]

    rows: list[dict[str, Any]] = []
    total_n = len(df)
    for cid, grp in df.groupby(cluster_col, sort=True):
        label = str(grp["cluster_label"].iloc[0]) if "cluster_label" in grp.columns else f"Cluster {cid}"
        rec: dict[str, Any] = {
            "cluster_id": cid,
            "cluster_label": label,
            "branch_count": int(len(grp)),
            "branch_share": float(len(grp) / total_n) if total_n > 0 else 0.0,
        }
        if "total_revenue" in grp.columns and "total_profit" in grp.columns:
            c_rev = float(pd.to_numeric(grp["total_revenue"], errors="coerce").sum())
            c_prof = float(pd.to_numeric(grp["total_profit"], errors="coerce").sum())
            rec["cluster_total_revenue"] = c_rev
            rec["cluster_total_profit"] = c_prof
            rec["cluster_portfolio_margin"] = (c_prof / c_rev) if c_rev != 0 else np.nan
        for m in available:
            s = pd.to_numeric(grp[m], errors="coerce").dropna()
            rec[f"{m}_median"] = float(s.median()) if not s.empty else np.nan
            rec[f"{m}_q25"] = float(s.quantile(0.25)) if not s.empty else np.nan
            rec[f"{m}_q75"] = float(s.quantile(0.75)) if not s.empty else np.nan
        if "action_code" in grp.columns:
            ac = grp["action_code"].value_counts()
            for code in ("HOLD", "REBALANCE", "REVIEW_EXPANSION", "OPTIMIZE"):
                rec[f"action_{code}_count"] = int(ac.get(code, 0))
        rows.append(rec)

    return pd.DataFrame(rows)
