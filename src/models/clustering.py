"""Unsupervised ML pipeline: PCA, K-Means, Ward Hierarchical, DBSCAN, and IQR-scaled naming (docs/05_Analytics.md)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score
from sklearn.neighbors import NearestNeighbors

from src.models.evaluation import (
    assess_separation_quality,
    compute_ari_pair,
    evaluate_partition,
    select_best_candidate,
)
from src.models.preprocessing import FEATURE_VARIANTS, compute_redundancy_pairs, fit_transform

# Friendly names for IQR-scaled cluster departure naming
METRIC_LABEL_MAP: dict[str, tuple[str, str]] = {
    "orders": ("High-Volume", "Low-Volume"),
    "growth_rate": ("High-Growth", "Low-Growth"),
    "margin": ("High-Margin", "Low-Margin"),
    "cost_burden": ("High-Cost", "Low-Cost"),
    "agg_all": ("Platform-Heavy", "Direct-Led"),
    "AOV": ("Premium-Ticket", "Value-Ticket"),
    "DeliveryRadiusKM": ("Wide-Radius", "Compact-Radius"),
    "DeliveryCostOrder": ("High-Delivery-Cost", "Low-Delivery-Cost"),
    "in_store_frac": ("Dine-In-Led", "Delivery-Led"),
}

MAX_WARD_ROWS: int = 3000  # Avoid excessive memory for O(n^2) Ward linkage matrix
MAX_DENDROGRAM_LEAVES: int = 60  # Keep JSON dendrogram readable & compact


@dataclass
class ClusteringResult:
    """Complete output of PCA + candidate clustering + selection."""

    assignments: pd.DataFrame  # RestaurantID, pc1, pc2, cluster_id, cluster_label, dbscan_label
    pca_variance: pd.DataFrame
    loadings: pd.DataFrame
    candidates: pd.DataFrame
    selected_model: dict[str, Any]
    numeric_only_comparison: dict[str, Any]
    dendrogram_data: dict[str, Any]
    dbscan_summary: dict[str, Any]
    preprocessing_metadata: dict[str, Any]
    redundancy_pairs: list[dict[str, Any]]
    warnings: list[str] = field(default_factory=list)
    available: bool = True
    unavailable_reason: str | None = None
    _bundle: dict[str, Any] = field(default_factory=dict, repr=False)


def _fit_pca_retain(x_mat: np.ndarray, variance_target: float) -> tuple[PCA, np.ndarray, int]:
    """Fit full-SVD PCA and retain minimum components reaching variance_target (at least 2)."""
    n_samples, n_features = x_mat.shape
    max_comps = min(n_samples, n_features)
    pca_full = PCA(n_components=max_comps, svd_solver="full")
    coords_full = pca_full.fit_transform(x_mat)
    cum_var = np.cumsum(pca_full.explained_variance_ratio_)
    reached = np.where(cum_var >= variance_target)[0]
    if len(reached) > 0:
        n_retain = int(reached[0]) + 1
    else:
        n_retain = max_comps
    n_retain = max(2, min(n_retain, max_comps))
    return pca_full, coords_full[:, :n_retain], n_retain


def _generate_cluster_names(
    features_df: pd.DataFrame,
    labels: np.ndarray,
) -> dict[int, str]:
    """Name each cluster using the two strongest median departures scaled by nonzero portfolio IQR.

    Per docs/05_Analytics.md: transparent, data-derived naming — never hardcoded archetypes.
    """
    metrics = [m for m in METRIC_LABEL_MAP if m in features_df.columns]
    portfolio_stats: dict[str, tuple[float, float]] = {}
    for m in metrics:
        s = pd.to_numeric(features_df[m], errors="coerce").dropna()
        if len(s) >= 2:
            med = float(s.median())
            iqr = float(s.quantile(0.75) - s.quantile(0.25))
            if iqr > 1e-12:
                portfolio_stats[m] = (med, iqr)

    unique_ids = sorted(int(c) for c in np.unique(labels))
    names: dict[int, str] = {}
    used_names: dict[str, int] = {}

    for cid in unique_ids:
        mask = labels == cid
        grp = features_df.loc[mask]
        departures: list[tuple[float, str, str]] = []
        for m, (p_med, p_iqr) in portfolio_stats.items():
            s = pd.to_numeric(grp[m], errors="coerce").dropna()
            if s.empty:
                continue
            z_iqr = (float(s.median()) - p_med) / p_iqr
            high_lbl, low_lbl = METRIC_LABEL_MAP[m]
            chosen = high_lbl if z_iqr >= 0 else low_lbl
            departures.append((abs(z_iqr), chosen, m))

        departures.sort(key=lambda t: t[0], reverse=True)
        strong = [d for d in departures if d[0] >= 0.25]
        if len(strong) >= 2:
            base = f"{strong[0][1]} & {strong[1][1]}"
        elif len(strong) == 1:
            base = f"{strong[0][1]} Operators"
        else:
            base = f"Balanced Profile Group {cid + 1}"

        count = used_names.get(base, 0)
        used_names[base] = count + 1
        names[cid] = f"{base} ({cid + 1})" if count > 0 else base

    return names


def _build_dendrogram_payload(
    z_matrix: np.ndarray,
    leaf_labels: list[str],
    ids: list[str],
) -> dict[str, Any]:
    """Serialize Ward linkage tree for interactive Plotly/Matplotlib dendrogram rendering."""
    n = len(ids)
    if n < 2:
        return {"available": False, "reason": "Fewer than 2 observations."}
    if n > MAX_DENDROGRAM_LEAVES:
        return {
            "available": True,
            "truncated": True,
            "n_total": n,
            "max_leaves": MAX_DENDROGRAM_LEAVES,
            "linkage": z_matrix.tolist(),
            "leaf_labels": leaf_labels,
            "ids": ids,
        }
    return {
        "available": True,
        "truncated": False,
        "n_total": n,
        "linkage": z_matrix.tolist(),
        "leaf_labels": leaf_labels,
        "ids": ids,
    }


def _run_dbscan_check(x_pcs: np.ndarray, min_cluster: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Optional DBSCAN robustness check using k-distance heuristic (median + 75th pct eps candidates)."""
    n = len(x_pcs)
    min_samples = max(3, min_cluster)
    if n < min_samples + 2:
        return np.full(n, -1, dtype=int), {
            "available": False,
            "reason": "Too few branches for DBSCAN robustness check.",
        }

    k_nn = min(min_samples, n - 1)
    nn = NearestNeighbors(n_neighbors=k_nn)
    nn.fit(x_pcs)
    dists, _ = nn.kneighbors(x_pcs)
    kth = np.sort(dists[:, -1])

    candidate_eps = sorted(
        {
            round(float(np.quantile(kth, q)), 4)
            for q in (0.50, 0.65, 0.75, 0.85, 0.90)
            if np.quantile(kth, q) > 1e-6
        }
    )
    if not candidate_eps:
        return np.full(n, -1, dtype=int), {
            "available": False,
            "reason": "Degenerate distances (identical points) prevented DBSCAN.",
        }

    trials: list[dict[str, Any]] = []
    best_labels = np.full(n, -1, dtype=int)
    best_score = -2.0
    best_eps = candidate_eps[0]

    for eps in candidate_eps:
        labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(x_pcs)
        noise_count = int((labels == -1).sum())
        non_noise_mask = labels != -1
        unique_non_noise = np.unique(labels[non_noise_mask]) if non_noise_mask.any() else np.array([])
        n_found = int(len(unique_non_noise))
        sil = float("nan")
        if n_found >= 2 and non_noise_mask.sum() > n_found:
            from sklearn.metrics import silhouette_score

            sil = float(silhouette_score(x_pcs[non_noise_mask], labels[non_noise_mask]))
        trials.append(
            {
                "eps": eps,
                "min_samples": min_samples,
                "clusters_found": n_found,
                "noise_count": noise_count,
                "noise_share": round(noise_count / n, 4),
                "silhouette_non_noise": round(sil, 4) if np.isfinite(sil) else None,
            }
        )
        score = sil if np.isfinite(sil) else -1.5
        if score > best_score:
            best_score = score
            best_labels = labels
            best_eps = eps

    return best_labels, {
        "available": True,
        "selected_eps": best_eps,
        "min_samples": min_samples,
        "clusters_found": int(len(np.unique(best_labels[best_labels != -1]))),
        "noise_count": int((best_labels == -1).sum()),
        "trials": trials,
    }


def _stability_ari(
    features_df: pd.DataFrame,
    full_labels: np.ndarray,
    algorithm: str,
    k: int,
    variance_target: float,
    seed: int,
    include_categoricals: bool,
    n_repeats: int = 10,
    numeric_features: tuple[str, ...] | None = None,
    categorical_features: tuple[str, ...] | None = None,
) -> tuple[float, float, int]:
    """Ten seeded 80% refits INCLUDING preprocessing and PCA per docs/05_Analytics.md."""
    n = len(features_df)
    sub_n = int(np.floor(0.8 * n))
    if sub_n < max(k + 1, 5):
        return float("nan"), float("nan"), n_repeats

    rng = np.random.default_rng(seed)
    aris: list[float] = []
    failures = 0

    for rep in range(n_repeats):
        try:
            idx = np.sort(rng.choice(n, size=sub_n, replace=False))
            sub_df = features_df.iloc[idx].reset_index(drop=True)
            x_sub, _ = fit_transform(
                sub_df,
                include_categoricals=include_categoricals,
                numeric_features=numeric_features,
                categorical_features=categorical_features,
            )
            if x_sub.shape[1] < 2:
                failures += 1
                continue
            _, x_sub_pcs, _ = _fit_pca_retain(x_sub, variance_target)
            if len(np.unique(x_sub_pcs, axis=0)) < k:
                failures += 1
                continue
            if algorithm == "kmeans":
                sub_labels = KMeans(n_clusters=k, n_init=20, random_state=seed + rep).fit_predict(x_sub_pcs)
            else:
                sub_labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(x_sub_pcs)
            ari = compute_ari_pair(full_labels[idx], sub_labels)
            if np.isfinite(ari):
                aris.append(ari)
            else:
                failures += 1
        except Exception:
            failures += 1

    if not aris:
        return float("nan"), float("nan"), failures
    return float(np.median(aris)), float(np.min(aris)), failures


def _unavailable_result(features_df: pd.DataFrame, reason: str) -> ClusteringResult:
    assign = pd.DataFrame(
        {
            "RestaurantID": features_df["RestaurantID"].astype(str).values,
            "pc1": np.nan,
            "pc2": np.nan,
            "cluster_id": pd.Series([pd.NA] * len(features_df), dtype="Int64"),
            "cluster_label": "Unclassified",
            "dbscan_label": pd.Series([pd.NA] * len(features_df), dtype="Int64"),
        }
    )
    return ClusteringResult(
        assignments=assign,
        pca_variance=pd.DataFrame(),
        loadings=pd.DataFrame(),
        candidates=pd.DataFrame(),
        selected_model={
            "algorithm": None,
            "k": None,
            "silhouette": None,
            "median_ari": None,
            "selection_rationale": reason,
            "quality_flags": [f"UNAVAILABLE: {reason}"],
        },
        numeric_only_comparison={"available": False, "reason": reason},
        dendrogram_data={"available": False, "reason": reason},
        dbscan_summary={"available": False, "reason": reason},
        preprocessing_metadata={},
        redundancy_pairs=[],
        warnings=[reason],
        available=False,
        unavailable_reason=reason,
    )


def _compare_clustering_variants(
    features_df: pd.DataFrame,
    primary_labels: np.ndarray,
    variance_target: float,
    min_cluster: int,
    max_k_cfg: int,
    seed: int,
) -> list[dict[str, Any]]:
    """Run standardized comparison across all feature-redundancy & geographic sensitivity variants."""
    results: list[dict[str, Any]] = []
    n = len(features_df)
    for var_name, (num_cols, cat_cols, inc_cat) in FEATURE_VARIANTS.items():
        try:
            x_v, _ = fit_transform(
                features_df,
                include_categoricals=inc_cat,
                numeric_features=num_cols,
                categorical_features=cat_cols,
            )
            if x_v.shape[1] < 2:
                continue
            pca_v, z_v, n_pcs_v = _fit_pca_retain(x_v, variance_target)
            cum_v = float(np.sum(pca_v.explained_variance_ratio_[:n_pcs_v]))
            k_hi = min(max_k_cfg, n // min_cluster, int(len(np.unique(np.round(z_v, 10), axis=0))))
            best_sil = -2.0
            best_k = 2
            best_ch = float("nan")
            best_db = float("nan")
            best_lbl = None
            for k in range(2, max(2, k_hi) + 1):
                km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(z_v)
                ev = evaluate_partition(z_v, km.labels_, min_cluster)
                if ev["valid"] and np.isfinite(ev["silhouette"]) and ev["silhouette"] > best_sil:
                    best_sil = float(ev["silhouette"])
                    best_k = k
                    best_ch = float(ev["calinski_harabasz"])
                    best_db = float(ev["davies_bouldin"])
                    best_lbl = km.labels_
            if best_lbl is None:
                continue
            results.append(
                {
                    "variant": var_name,
                    "input_dims": int(x_v.shape[1]),
                    "numeric_count": len(num_cols),
                    "categorical_blocks": ", ".join(cat_cols) if inc_cat and cat_cols else "None",
                    "n_pcs_retained": int(n_pcs_v),
                    "variance_retained": round(cum_v, 4),
                    "pc1_variance": round(float(pca_v.explained_variance_ratio_[0]), 4),
                    "pc2_variance": round(float(pca_v.explained_variance_ratio_[1]), 4),
                    "best_k_kmeans": int(best_k),
                    "silhouette": round(best_sil, 4),
                    "calinski_harabasz": round(best_ch, 2),
                    "davies_bouldin": round(best_db, 4),
                    "ari_vs_primary": round(float(adjusted_rand_score(primary_labels, best_lbl)), 4),
                    "ari_vs_subregion": round(float(adjusted_rand_score(features_df["Subregion"].astype(str), best_lbl)), 4),
                    "ari_vs_cuisine": round(float(adjusted_rand_score(features_df["CuisineType"].astype(str), best_lbl)), 4),
                    "ari_vs_segment": round(float(adjusted_rand_score(features_df["Segment"].astype(str), best_lbl)), 4),
                }
            )
        except Exception:
            continue
    return results


def fit_groups(
    features_df: pd.DataFrame,
    policy: dict[str, Any],
    include_categoricals: bool = True,
    n_stability_repeats: int = 10,
    feature_variant: str = "baseline_full",
) -> ClusteringResult:
    """Run preprocessing, PCA, K-Means, Ward, DBSCAN robustness, and select best cluster solution."""
    if feature_variant not in FEATURE_VARIANTS:
        raise ValueError(f"Unknown feature_variant '{feature_variant}'. Choose from {sorted(FEATURE_VARIANTS)}.")
    num_spec, cat_spec, variant_inc_cat = FEATURE_VARIANTS[feature_variant]
    effective_inc_cat = include_categoricals and variant_inc_cat

    min_cohort = int(policy["min_cohort"])
    min_cluster = int(policy["min_cluster"])
    max_k_cfg = int(policy["max_k"])
    variance_target = float(policy["pca_variance"])
    seed = int(policy["seed"])

    n = len(features_df)
    if n < min_cohort:
        return _unavailable_result(
            features_df,
            f"Eligible cohort size ({n}) is below minimum required for clustering (min_cohort={min_cohort}).",
        )

    redundancy = compute_redundancy_pairs(features_df, threshold=0.85)
    x_mat, prep_state = fit_transform(
        features_df,
        include_categoricals=effective_inc_cat,
        numeric_features=num_spec,
        categorical_features=cat_spec,
    )

    if x_mat.shape[1] < 2:
        return _unavailable_result(
            features_df,
            "Fewer than 2 usable non-constant dimensions remain after preprocessing.",
        )

    distinct_rows = int(len(np.unique(np.round(x_mat, 10), axis=0)))
    if distinct_rows < max(min_cluster * 2, 2):
        return _unavailable_result(
            features_df,
            f"Only {distinct_rows} distinct transformed feature profile(s); insufficient variation for clustering.",
        )

    pca_full, x_pcs, n_retain = _fit_pca_retain(x_mat, variance_target)
    evr = pca_full.explained_variance_ratio_
    cum_evr = np.cumsum(evr)

    pca_var_df = pd.DataFrame(
        {
            "component": [f"PC{i + 1}" for i in range(len(evr))],
            "explained_variance_ratio": evr,
            "cumulative_variance_ratio": cum_evr,
            "retained": [i < n_retain for i in range(len(evr))],
        }
    )

    # Loadings table (sorted by magnitude within each PC)
    loading_rows: list[dict[str, Any]] = []
    for pc_idx in range(min(n_retain, len(evr))):
        pc_name = f"PC{pc_idx + 1}"
        vec = pca_full.components_[pc_idx]
        for fname, val in zip(prep_state.output_feature_names, vec):
            loading_rows.append(
                {
                    "component": pc_name,
                    "feature": fname,
                    "loading": float(val),
                    "abs_loading": float(abs(val)),
                }
            )
    loadings_df = pd.DataFrame(loading_rows).sort_values(
        by=["component", "abs_loading"], ascending=[True, False]
    ).reset_index(drop=True)

    # Determine valid k range per docs/05_Analytics.md
    distinct_pc_rows = int(len(np.unique(np.round(x_pcs, 10), axis=0)))
    k_upper = min(max_k_cfg, n // min_cluster, distinct_pc_rows)
    if k_upper < 2:
        return _unavailable_result(
            features_df,
            f"Maximum feasible k ({k_upper}) is < 2 for n={n} and min_cluster={min_cluster}.",
        )

    warnings: list[str] = []
    ward_possible = n <= MAX_WARD_ROWS
    if not ward_possible:
        warnings.append(
            f"Ward hierarchical linkage skipped on full n={n} (> {MAX_WARD_ROWS} memory guard)."
        )

    cand_rows: list[dict[str, Any]] = []
    label_store: dict[int, np.ndarray] = {}
    model_store: dict[int, Any] = {}

    for k in range(2, k_upper + 1):
        # 1. K-Means (20 initializations, deterministic seed)
        km = KMeans(n_clusters=k, n_init=20, random_state=seed)
        km_labels = km.fit_predict(x_pcs)
        km_eval = evaluate_partition(x_pcs, km_labels, min_cluster)
        med_ari, min_ari, n_fail = _stability_ari(
            features_df,
            km_labels,
            algorithm="kmeans",
            k=k,
            variance_target=variance_target,
            seed=seed,
            include_categoricals=effective_inc_cat,
            n_repeats=n_stability_repeats,
            numeric_features=num_spec,
            categorical_features=cat_spec,
        )
        row_idx = len(cand_rows)
        label_store[row_idx] = km_labels
        model_store[row_idx] = km
        cand_rows.append(
            {
                "algorithm": "kmeans",
                "k": k,
                "inertia": float(km.inertia_),
                "silhouette": km_eval["silhouette"],
                "calinski_harabasz": km_eval["calinski_harabasz"],
                "davies_bouldin": km_eval["davies_bouldin"],
                "median_ari": med_ari,
                "min_ari": min_ari,
                "stability_failures": n_fail,
                "n_clusters_found": km_eval["n_clusters_found"],
                "min_cluster_size": km_eval["min_cluster_size"],
                "max_cluster_size": km_eval["max_cluster_size"],
                "cluster_sizes_json": json.dumps(km_eval["cluster_sizes"]),
                "valid": km_eval["valid"],
            }
        )

        # 2. Ward hierarchical clustering (Euclidean on retained PCs)
        if ward_possible:
            ward = AgglomerativeClustering(n_clusters=k, linkage="ward")
            w_labels = ward.fit_predict(x_pcs)
            w_eval = evaluate_partition(x_pcs, w_labels, min_cluster)
            w_med_ari, w_min_ari, w_fail = _stability_ari(
                features_df,
                w_labels,
                algorithm="ward",
                k=k,
                variance_target=variance_target,
                seed=seed,
                include_categoricals=effective_inc_cat,
                n_repeats=n_stability_repeats,
                numeric_features=num_spec,
                categorical_features=cat_spec,
            )
            w_idx = len(cand_rows)
            label_store[w_idx] = w_labels
            model_store[w_idx] = ward
            cand_rows.append(
                {
                    "algorithm": "ward",
                    "k": k,
                    "inertia": np.nan,
                    "silhouette": w_eval["silhouette"],
                    "calinski_harabasz": w_eval["calinski_harabasz"],
                    "davies_bouldin": w_eval["davies_bouldin"],
                    "median_ari": w_med_ari,
                    "min_ari": w_min_ari,
                    "stability_failures": w_fail,
                    "n_clusters_found": w_eval["n_clusters_found"],
                    "min_cluster_size": w_eval["min_cluster_size"],
                    "max_cluster_size": w_eval["max_cluster_size"],
                    "cluster_sizes_json": json.dumps(w_eval["cluster_sizes"]),
                    "valid": w_eval["valid"],
                }
            )

    candidates_df = pd.DataFrame(cand_rows)
    winner_idx, rationale = select_best_candidate(candidates_df)
    candidates_df["selected"] = [i == winner_idx for i in range(len(candidates_df))]

    # Dendrogram payload from Ward linkage on retained PCs
    dendro_payload: dict[str, Any] = {"available": False, "reason": "Ward skipped due to memory guard."}
    if ward_possible:
        z_link = linkage(x_pcs, method="ward", metric="euclidean")
        leaf_labels = [
            f"{rid} ({str(name)[:18]})"
            for rid, name in zip(
                features_df["RestaurantID"].astype(str),
                features_df["RestaurantName"].astype(str),
            )
        ]
        dendro_payload = _build_dendrogram_payload(
            z_link, leaf_labels, features_df["RestaurantID"].astype(str).tolist()
        )

    # Optional DBSCAN robustness check
    db_labels, db_summary = _run_dbscan_check(x_pcs, min_cluster)

    if winner_idx is None:
        return ClusteringResult(
            assignments=pd.DataFrame(
                {
                    "RestaurantID": features_df["RestaurantID"].astype(str).values,
                    "pc1": x_pcs[:, 0],
                    "pc2": x_pcs[:, 1],
                    "cluster_id": pd.Series([pd.NA] * n, dtype="Int64"),
                    "cluster_label": "Unclassified",
                    "dbscan_label": db_labels,
                }
            ),
            pca_variance=pca_var_df,
            loadings=loadings_df,
            candidates=candidates_df,
            selected_model={
                "algorithm": None,
                "k": None,
                "n_pcs_retained": n_retain,
                "variance_retained": float(cum_evr[n_retain - 1]),
                "silhouette": None,
                "median_ari": None,
                "selection_rationale": rationale,
                "quality_flags": [f"NO_VALID_SOLUTION: {rationale}"],
            },
            numeric_only_comparison={"available": False, "reason": "No primary valid solution."},
            dendrogram_data=dendro_payload,
            dbscan_summary=db_summary,
            preprocessing_metadata=prep_state.to_metadata(),
            redundancy_pairs=redundancy,
            warnings=[*warnings, rationale],
            available=False,
            unavailable_reason=rationale,
        )

    best_row = candidates_df.loc[winner_idx]
    raw_labels = label_store[winner_idx]

    # Deterministic relabelling by descending cluster mean PC1 (keeps IDs tidy within a run)
    order_map = {
        int(old_lbl): new_lbl
        for new_lbl, old_lbl in enumerate(
            sorted(
                np.unique(raw_labels),
                key=lambda c: float(x_pcs[raw_labels == c, 0].mean()),
                reverse=True,
            )
        )
    }
    clean_labels = np.array([order_map[int(c)] for c in raw_labels], dtype=int)
    cluster_names = _generate_cluster_names(features_df, clean_labels)

    sil_best = float(best_row["silhouette"]) if pd.notna(best_row["silhouette"]) else None
    ari_best = float(best_row["median_ari"]) if pd.notna(best_row["median_ari"]) else None
    quality_flags = assess_separation_quality(sil_best, ari_best)
    warnings.extend(quality_flags)

    # Numeric-only sensitivity comparison to check category dominance (docs/05_Analytics.md step 3)
    num_comp: dict[str, Any] = {"available": False}
    if effective_inc_cat and prep_state.categorical_features_used:
        x_num_only, _ = fit_transform(
            features_df,
            include_categoricals=False,
            numeric_features=num_spec,
            categorical_features=(),
        )
        if x_num_only.shape[1] >= 2:
            _, x_num_pcs, num_n_pcs = _fit_pca_retain(x_num_only, variance_target)
            k_best = int(best_row["k"])
            if len(np.unique(np.round(x_num_pcs, 10), axis=0)) >= k_best:
                if best_row["algorithm"] == "kmeans":
                    num_labels = KMeans(n_clusters=k_best, n_init=20, random_state=seed).fit_predict(x_num_pcs)
                else:
                    num_labels = AgglomerativeClustering(n_clusters=k_best, linkage="ward").fit_predict(x_num_pcs)
                num_eval = evaluate_partition(x_num_pcs, num_labels, min_cluster)
                ari_vs_full = float(adjusted_rand_score(clean_labels, num_labels))
                num_comp = {
                    "available": True,
                    "n_pcs_retained": num_n_pcs,
                    "k": k_best,
                    "algorithm": str(best_row["algorithm"]),
                    "silhouette_numeric_only": round(num_eval["silhouette"], 4)
                    if np.isfinite(num_eval["silhouette"])
                    else None,
                    "ari_vs_full_model": round(ari_vs_full, 4),
                    "note": (
                        "High ARI (>0.7) means numeric performance drives clusters; "
                        "low ARI (<0.4) warns that categorical attributes heavily shape boundaries."
                    ),
                }

    assignments = pd.DataFrame(
        {
            "RestaurantID": features_df["RestaurantID"].astype(str).values,
            "pc1": x_pcs[:, 0],
            "pc2": x_pcs[:, 1],
            "cluster_id": clean_labels,
            "cluster_label": [cluster_names[int(c)] for c in clean_labels],
            "dbscan_label": db_labels,
        }
    )

    selected_model = {
        "algorithm": str(best_row["algorithm"]),
        "k": int(best_row["k"]),
        "n_pcs_retained": n_retain,
        "total_pcs_available": int(len(evr)),
        "variance_retained": round(float(cum_evr[n_retain - 1]), 6),
        "pc1_variance": round(float(evr[0]), 6),
        "pc2_variance": round(float(evr[1]), 6) if len(evr) > 1 else 0.0,
        "silhouette": round(sil_best, 6) if sil_best is not None else None,
        "calinski_harabasz": round(float(best_row["calinski_harabasz"]), 6)
        if pd.notna(best_row["calinski_harabasz"])
        else None,
        "davies_bouldin": round(float(best_row["davies_bouldin"]), 6)
        if pd.notna(best_row["davies_bouldin"])
        else None,
        "median_ari": round(ari_best, 6) if ari_best is not None else None,
        "min_ari": round(float(best_row["min_ari"]), 6) if pd.notna(best_row["min_ari"]) else None,
        "cluster_names": {str(k): v for k, v in cluster_names.items()},
        "feature_variant": feature_variant,
        "include_categoricals": effective_inc_cat,
        "ari_vs_subregion": round(float(adjusted_rand_score(features_df["Subregion"].astype(str), clean_labels)), 4),
        "ari_vs_cuisine": round(float(adjusted_rand_score(features_df["CuisineType"].astype(str), clean_labels)), 4),
        "ari_vs_segment": round(float(adjusted_rand_score(features_df["Segment"].astype(str), clean_labels)), 4),
        "selection_rationale": rationale,
        "quality_flags": quality_flags,
        "clustering_variants": _compare_clustering_variants(
            features_df, clean_labels, variance_target, min_cluster, max_k_cfg, seed
        ),
    }

    return ClusteringResult(
        assignments=assignments,
        pca_variance=pca_var_df,
        loadings=loadings_df,
        candidates=candidates_df,
        selected_model=selected_model,
        numeric_only_comparison=num_comp,
        dendrogram_data=dendro_payload,
        dbscan_summary=db_summary,
        preprocessing_metadata=prep_state.to_metadata(),
        redundancy_pairs=redundancy,
        warnings=warnings,
        available=True,
        _bundle={
            "pca": pca_full,
            "n_pcs_retained": n_retain,
            "model": model_store[winner_idx],
            "order_map": order_map,
            "cluster_names": cluster_names,
            "preprocessing": prep_state.to_metadata(),
        },
    )
