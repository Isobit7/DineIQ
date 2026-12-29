# DineIQ — Model Evaluation & Selection Report

**Run ID:** `real_f6171c0062ed` | **Mode:** `REAL` | **Feature Variant:** `no_geo_growth` | **Seed:** `42`

## Selected Model Summary
- **Algorithm:** `KMEANS` | **k:** `2`
- **PCA Components Retained:** `6` of `21` (`91.72%` variance)
- **Silhouette:** `0.3216` | **Calinski-Harabasz:** `759.91` | **Davies-Bouldin:** `1.2691`
- **Median 80%-Subsample ARI Stability:** `1.0000` (min `1.0000`)
- **ARI vs Subregion:** `0.0005` | **ARI vs Cuisine:** `0.0005` | **ARI vs Segment:** `0.3918`
- **Selection Rationale:** Selected KMEANS with k=2 (silhouette=0.3216, max available=0.3216, median ARI stability=1.000, min cluster size=452). Tie-breaking applied per policy: within 0.02 of peak silhouette -> highest median ARI -> smaller k -> K-Means.
- **Quality Flags:** `['MODERATE_SEPARATION: silhouette (0.322) indicates moderate structure with partial overlap.']`

## 5-Variant Feature-Redundancy & Geography Comparison
| Variant | Dims | PCs | Var. | Best k | Silhouette | CH | DB | ARI vs Primary | ARI vs Segment |
|---|---|---|---|---|---|---|---|---|---|
| baseline_full | 28 | 7 | 91.6% | 2 | 0.2584 | 530.0 | 1.532 | 0.995 | 0.391 |
| numeric_only | 12 | 7 | 94.1% | 2 | 0.2545 | 521.9 | 1.552 | 0.983 | 0.388 |
| reduced_redundancy | 26 | 7 | 91.5% | 2 | 0.2909 | 643.9 | 1.388 | 1.000 | 0.392 |
| no_geo_growth | 21 | 6 | 91.7% | 2 | 0.3216 | 759.9 | 1.269 | 1.000 | 0.392 |
| pure_operational | 9 | 6 | 93.8% | 2 | 0.3167 | 742.2 | 1.284 | 1.000 | 0.392 |

## Full Candidate Comparison Table (Active Variant)
| Algorithm | k | Silhouette | CH Index | DB Index | Median ARI | Min Size | Selected |
|---|---|---|---|---|---|---|---|
| KMEANS | 2 | 0.3216 | 759.91 | 1.2691 | 1.000 | 452 | YES |
| WARD | 2 | 0.3216 | 759.91 | 1.2691 | 1.000 | 452 |  |
| KMEANS | 3 | 0.2351 | 623.65 | 1.6102 | 0.989 | 452 |  |
| WARD | 3 | 0.2259 | 608.15 | 1.6550 | 0.893 | 452 |  |
| KMEANS | 4 | 0.2001 | 496.34 | 1.7904 | 0.969 | 395 |  |
| WARD | 4 | 0.1808 | 466.18 | 1.9380 | 0.675 | 289 |  |
| KMEANS | 5 | 0.1686 | 424.64 | 1.9681 | 0.968 | 212 |  |
| WARD | 5 | 0.1431 | 391.47 | 2.1059 | 0.617 | 156 |  |
| KMEANS | 6 | 0.1613 | 382.11 | 1.8381 | 0.783 | 211 |  |
| WARD | 6 | 0.1332 | 346.82 | 1.9796 | 0.643 | 156 |  |
| KMEANS | 7 | 0.1547 | 348.93 | 1.9311 | 0.719 | 213 |  |
| WARD | 7 | 0.1175 | 310.27 | 2.2268 | 0.494 | 156 |  |
| KMEANS | 8 | 0.1558 | 324.45 | 1.8408 | 0.631 | 199 |  |
| WARD | 8 | 0.1125 | 285.07 | 2.1415 | 0.507 | 123 |  |

## Optional DBSCAN Robustness Check
`{
  "available": true,
  "selected_eps": 1.2168,
  "min_samples": 3,
  "clusters_found": 8,
  "noise_count": 77
}`

## Cluster Profiles
| Cluster | n | Med. Orders | Med. Margin | Med. Growth | Med. Cost Burden | Med. Plat. Exp. | Med. GPI |
|---|---|---|---|---|---|---|---|
| C0: Low-Margin & High-Cost | 452 | 1,316 | -6.0% | +4.0% | 87.6% | 59.5% | 41.60 |
| C1: Delivery-Led Operators | 1244 | 1,145 | 16.1% | +4.0% | 63.1% | 67.6% | 61.88 |
