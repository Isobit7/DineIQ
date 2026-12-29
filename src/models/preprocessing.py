"""Feature preprocessing for PCA & clustering (docs/05_Analytics.md)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Exact 12 numeric clustering features per docs/05_Analytics.md (remaining SD fraction is implied)
CLUSTERING_NUMERIC_FEATURES: tuple[str, ...] = (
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
)

# Reduced-redundancy operational feature set (removes DeliveryCostOrder ≈ f(Radius) and cuisine-fixed UE/DD shares -> agg_all)
REDUCED_NUMERIC_FEATURES: tuple[str, ...] = (
    "orders",
    "growth_rate",
    "AOV",
    "in_store_frac",
    "agg_all",
    "COGSRate",
    "OPEXRate",
    "CommissionRate",
    "DeliveryRadiusKM",
    "margin",
)

# Reduced-redundancy without regional growth_rate (pure branch-level operational signals)
NO_GEO_NUMERIC_FEATURES: tuple[str, ...] = (
    "orders",
    "AOV",
    "in_store_frac",
    "agg_all",
    "COGSRate",
    "OPEXRate",
    "CommissionRate",
    "DeliveryRadiusKM",
    "margin",
)

CLUSTERING_CATEGORICAL_FEATURES: tuple[str, ...] = (
    "CuisineType",
    "Segment",
    "Subregion",
)

NO_GEO_CATEGORICAL_FEATURES: tuple[str, ...] = (
    "CuisineType",
    "Segment",
)

FEATURE_VARIANTS: dict[str, tuple[tuple[str, ...], tuple[str, ...], bool]] = {
    "baseline_full": (CLUSTERING_NUMERIC_FEATURES, CLUSTERING_CATEGORICAL_FEATURES, True),
    "numeric_only": (CLUSTERING_NUMERIC_FEATURES, (), False),
    "reduced_redundancy": (REDUCED_NUMERIC_FEATURES, CLUSTERING_CATEGORICAL_FEATURES, True),
    "no_geo_growth": (NO_GEO_NUMERIC_FEATURES, NO_GEO_CATEGORICAL_FEATURES, True),
    "pure_operational": (NO_GEO_NUMERIC_FEATURES, (), False),
}

# Nonnegative volume feature always eligible for log1p; money/cost features eligible when skew > 1.0
VOLUME_FEATURES: frozenset[str] = frozenset({"orders"})
SKEW_CHECK_NONNEG_FEATURES: frozenset[str] = frozenset(
    {"AOV", "DeliveryRadiusKM", "DeliveryCostOrder"}
)
SIGNED_PRESERVE_FEATURES: frozenset[str] = frozenset({"margin", "growth_rate"})


@dataclass
class FittedPreprocessor:
    """Self-contained fitted preprocessing state (JSON-serializable parameters)."""

    numeric_features_kept: list[str]
    numeric_features_dropped_constant: list[str]
    log1p_features: list[str]
    scaler_mean: list[float]
    scaler_scale: list[float]
    categorical_features_used: list[str]
    ohe_categories: list[list[str]]
    block_scales: list[float]
    output_feature_names: list[str]
    include_categoricals: bool
    feature_skewness: dict[str, float] = field(default_factory=dict)
    _scaler: StandardScaler | None = field(default=None, repr=False)
    _ohe: OneHotEncoder | None = field(default=None, repr=False)

    def to_metadata(self) -> dict[str, Any]:
        return {
            "numeric_features_kept": self.numeric_features_kept,
            "numeric_features_dropped_constant": self.numeric_features_dropped_constant,
            "log1p_features": self.log1p_features,
            "scaler_mean": [round(float(x), 8) for x in self.scaler_mean],
            "scaler_scale": [round(float(x), 8) for x in self.scaler_scale],
            "categorical_features_used": self.categorical_features_used,
            "ohe_categories": {
                col: cats for col, cats in zip(self.categorical_features_used, self.ohe_categories)
            },
            "block_scales": [round(float(x), 8) for x in self.block_scales],
            "output_feature_names": self.output_feature_names,
            "include_categoricals": self.include_categoricals,
            "feature_skewness": {
                k: round(float(v), 6) for k, v in self.feature_skewness.items()
            },
        }


def compute_redundancy_pairs(df: pd.DataFrame, threshold: float = 0.85) -> list[dict[str, Any]]:
    """Flag highly correlated numeric clustering features (|r| >= threshold)."""
    cols = [c for c in CLUSTERING_NUMERIC_FEATURES if c in df.columns]
    if len(cols) < 2 or len(df) < 3:
        return []
    sub = df[cols].apply(pd.to_numeric, errors="coerce")
    valid_cols = [c for c in cols if sub[c].nunique(dropna=True) > 1]
    if len(valid_cols) < 2:
        return []
    corr = sub[valid_cols].corr()
    pairs: list[dict[str, Any]] = []
    for i, c1 in enumerate(valid_cols):
        for c2 in valid_cols[i + 1 :]:
            val = float(corr.loc[c1, c2])
            if np.isfinite(val) and abs(val) >= threshold:
                pairs.append(
                    {
                        "feature_a": c1,
                        "feature_b": c2,
                        "pearson_r": round(val, 4),
                    }
                )
    pairs.sort(key=lambda x: abs(x["pearson_r"]), reverse=True)
    return pairs


def fit_transform(
    features_df: pd.DataFrame,
    include_categoricals: bool = True,
    numeric_features: tuple[str, ...] | None = None,
    categorical_features: tuple[str, ...] | None = None,
) -> tuple[np.ndarray, FittedPreprocessor]:
    """Fit preprocessing on the eligible cohort and return (matrix, fitted_state).

    Rules per docs/05_Analytics.md:
    - Apply log1p to nonnegative volume (`orders`) and skewed nonnegative money/scale features (skew > 1).
    - Preserve signed margins and growth rates on their original scale.
    - Remove constant columns (std == 0).
    - Standardize numeric features via StandardScaler.
    - One-hot encode selected categoricals, dividing each block by sqrt(block_col_count).
    """
    num_cols_spec = numeric_features if numeric_features is not None else CLUSTERING_NUMERIC_FEATURES
    cat_cols_spec = categorical_features if categorical_features is not None else CLUSTERING_CATEGORICAL_FEATURES

    num_df = features_df[list(num_cols_spec)].apply(
        pd.to_numeric, errors="coerce"
    ).copy()

    log1p_features: list[str] = []
    skew_map: dict[str, float] = {}

    for col in num_cols_spec:
        s = num_df[col].dropna()
        skew_val = float(s.skew()) if len(s) >= 3 and s.nunique() > 1 else 0.0
        if not np.isfinite(skew_val):
            skew_val = 0.0
        skew_map[col] = skew_val

        is_nonneg = bool(len(s) > 0 and (s >= 0.0).all())
        if col in SIGNED_PRESERVE_FEATURES:
            continue
        if col in VOLUME_FEATURES and is_nonneg:
            num_df[col] = np.log1p(num_df[col])
            log1p_features.append(col)
        elif col in SKEW_CHECK_NONNEG_FEATURES and is_nonneg and skew_val > 1.0:
            num_df[col] = np.log1p(num_df[col])
            log1p_features.append(col)

    kept_num: list[str] = []
    dropped_num: list[str] = []
    for col in num_cols_spec:
        s = num_df[col]
        if s.isna().any() or s.nunique(dropna=True) <= 1 or float(np.std(s.values, ddof=0)) <= 1e-12:
            dropped_num.append(col)
        else:
            kept_num.append(col)

    scaler = StandardScaler()
    if kept_num:
        x_num = scaler.fit_transform(num_df[kept_num].to_numpy(dtype=float))
        scaler_mean = scaler.mean_.tolist()
        scaler_scale = scaler.scale_.tolist()
    else:
        x_num = np.empty((len(features_df), 0), dtype=float)
        scaler_mean = []
        scaler_scale = []

    out_names: list[str] = [f"num:{c}" for c in kept_num]
    blocks: list[np.ndarray] = [x_num] if kept_num else []

    cat_used: list[str] = []
    ohe_cats: list[list[str]] = []
    block_scales: list[float] = []
    ohe_fitted: OneHotEncoder | None = None

    if include_categoricals and cat_cols_spec:
        for col in cat_cols_spec:
            if col in features_df.columns:
                vals = features_df[col].fillna("Unknown").astype(str)
                if vals.nunique() > 1:
                    cat_used.append(col)

        if cat_used:
            ohe = OneHotEncoder(
                sparse_output=False,
                handle_unknown="ignore",
                dtype=float,
            )
            cat_matrix = ohe.fit_transform(
                features_df[cat_used].fillna("Unknown").astype(str)
            )
            offset = 0
            for col, cats in zip(cat_used, ohe.categories_):
                n_cols = len(cats)
                scale_factor = float(np.sqrt(n_cols))
                block = cat_matrix[:, offset : offset + n_cols] / scale_factor
                blocks.append(block)
                ohe_cats.append([str(c) for c in cats])
                block_scales.append(scale_factor)
                out_names.extend([f"{col}={c}" for c in cats])
                offset += n_cols
            ohe_fitted = ohe

    if blocks:
        x_final = np.hstack(blocks)
    else:
        x_final = np.empty((len(features_df), 0), dtype=float)

    state = FittedPreprocessor(
        numeric_features_kept=kept_num,
        numeric_features_dropped_constant=dropped_num,
        log1p_features=log1p_features,
        scaler_mean=scaler_mean,
        scaler_scale=scaler_scale,
        categorical_features_used=cat_used,
        ohe_categories=ohe_cats,
        block_scales=block_scales,
        output_feature_names=out_names,
        include_categoricals=include_categoricals,
        feature_skewness=skew_map,
        _scaler=scaler if kept_num else None,
        _ohe=ohe_fitted,
    )
    return x_final, state
