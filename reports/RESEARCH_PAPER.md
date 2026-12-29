# Restaurant Growth Potential Modeling & Strategic Classification System (DineIQ)

**Unified Mentor · SkyCity Auckland Restaurants & Bars | Verified Run:** `real_f6171c0062ed` | **Mode:** `REAL` | **Policy:** `v1.0-proposed`

## Abstract

This report presents **DineIQ**, a reproducible, modular analytics and unsupervised machine learning system analyzing **1,696 restaurant branches** from `SkyCity Auckland Restaurants & Bars.csv`. The architecture separates three decision questions: (1) operational peer discovery via PCA and unsupervised clustering, (2) readiness scoring via a transparent 0–100 **Growth Potential Index (GPI)**, and (3) priority action assignment via ordered risk-override rules. All **1,696 source records** passed schema and financial reconciliation (`0` exclusions, `0` duplicates collapsed), generating **2,019,134 monthly orders**, **NZD 77,739,306.80** total revenue, and **NZD 7,866,306.13** net profit (revenue-weighted portfolio margin **10.1188%**). After eliminating deterministic feature redundancy and regional growth constants (`no_geo_growth` feature variant), **K-Means (`k=2`)** on **6 principal components** (91.72% variance) achieved the strongest validated structure (**silhouette = 0.3216**, **CH = 759.91**, **DB = 1.2691**, **median ARI stability = 1.000**), separating high-cost loss-making full-service operators (`n=452`) from higher-margin delivery-led concepts (`n=1,244`).

## 1. Decision Question & Business Context

Multi-branch hospitality portfolios frequently show rising order counts alongside sharply diverging profitability driven by third-party aggregator commissions, operating overhead, and direct delivery unit economics. DineIQ answers:
1. *Which branches operate similarly?* (Descriptive peer clusters)
2. *How prepared is this branch for growth relative to the portfolio?* (Cohort-frozen 0–100 GPI)
3. *What action warrants investigation first?* (Ordered priority rules with financial risk overrides)

## 2. Dataset Provenance, Schema Mapping & Audit

- **Source file:** `SkyCity Auckland Restaurants & Bars.csv` (SHA-256: `002005b8df80444b…`)
- **Dimensions:** `1,696` rows × `30` columns · **Missing values:** `0` · **Exact duplicates:** `0`.
- **Unique identifiers:** `1,696` unique `RestaurantID`s vs **`256` unique `RestaurantName`s** (`1,686` rows share repeated names — IDs are strictly used for joins and disambiguation).
- **Column alias mappings resolved:** `InStoreOrders → InStoreOrdersCount`, `UberEatsOrders → UberEatsOrdersCount`, `DoorDashOrders → DoorDashOrdersCount`, `SelfDeliveryOrders → SelfDeliveryOrdersCount`, `DeliveryCostPerOrder → DeliveryCostOrder`.
- **Accounting identity:** Raw `1,696` = Accepted `1,696` + Excluded `0` + Collapsed duplicates `0` (balanced: `True`).
- **Source `InStoreShare` denominator difference:** `1,582` rows contain a source `InStoreShare` computed over `TotalDeliveryOrders` (`InStoreOrders / TotalDeliveryOrders`) rather than `MonthlyOrders`. DineIQ preserves the raw value as `source_InStoreShare`, flags `SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR`, and recomputes canonical `InStoreShare = InStoreOrders / MonthlyOrders` without rejecting valid records.
- **Currency & period status:** `NZD` (unconfirmed — inferred from Auckland context, verify against source) · Period: `Snapshot (period unconfirmed)`.

## 3. Financial Reconciliation & Channel Profitability

- **Total Monthly Orders:** `2,019,134` (`0` order-count mismatches)
- **Total Revenue (NZD):** `77,739,306.80` (`max |TotalRev − AOV×Orders| < 1e-10`)
- **Total Net Profit (NZD):** `7,866,306.13` (`0` channel profit mismatches beyond rounding tolerance)
- **Portfolio Margin (`ΣP / ΣR`):** **`10.1188%`** (branch median: **13.50%**)
- **Overall loss-making branches:** **`408`** of `1,696` (`24.1%`)

| Channel | Orders | Revenue (NZD) | Net Profit (NZD) | Channel Margin | Loss-Making Branches |
|---|---|---|---|---|---|
| InStore | 371,391 | 14,284,378.07 | 3,828,417.36 | 26.80% | 0 |
| UberEats | 800,353 | 30,816,371.49 | 258,488.08 | 0.84% | 538 |
| DoorDash | 436,135 | 16,789,380.95 | 151,122.25 | 0.90% | 538 |
| SelfDelivery | 411,255 | 15,849,176.29 | 3,628,278.44 | 22.89% | 90 |

![Portfolio Distributions Across Key Financial and Operational Metrics](fig_eda_distributions.png)

![Channel Revenue vs Net Profit and Platform Exposure vs Margin](fig_eda_channels_exposure.png)

## 4. Exploratory Performance by Segment & Subregion

| Segment | Branches (n) | Orders | Revenue (NZD) | Portfolio Margin | Median Margin | Median GPI |
|---|---|---|---|---|---|---|
| QSR | 543 | 615,598 | 23,871,097.27 | 15.14% | 14.81% | 59.30 |
| Cafe | 504 | 601,725 | 23,247,488.68 | 16.22% | 15.90% | 60.65 |
| Full-service | 452 | 593,042 | 22,589,867.07 | -5.76% | -6.04% | 41.60 |
| Ghost Kitchen | 197 | 208,769 | 8,030,853.78 | 22.20% | 21.90% | 71.26 |

| Subregion | Branches (n) | Orders | Portfolio Margin | Median Margin | Med. Plat. Exp. | Median GPI |
|---|---|---|---|---|---|---|
| West Auckland | 462 | 552,503 | 10.5% | 13.8% | 64.8% | 58.07 |
| South Auckland | 441 | 529,249 | 10.2% | 13.3% | 65.2% | 62.23 |
| North Shore | 383 | 463,406 | 10.1% | 13.5% | 63.8% | 53.90 |
| CBD | 410 | 473,976 | 9.5% | 13.4% | 64.8% | 49.60 |

![Pearson Correlation Matrix of Operational and Financial Metrics](fig_eda_correlations.png)

## 5. Deterministic Feature Relationships & Redundancy Audit

Independent auditing revealed three structural relationships embedded in the supplied dataset:
1. **Regional `GrowthFactor`:** Completely determined by `Subregion` (`CBD: 0.99`, `North Shore: 1.03`, `West Auckland: 1.04`, `South Auckland: 1.05`).
2. **Linear delivery cost:** `DeliveryCostPerOrder` correlates with `DeliveryRadiusKM` at **`r = 0.9999983`** (slope `0.294974`, max residual `0.002725` — only `16` unique pairs for `16` unique radii).
3. **Cuisine-fixed delivery ratios:** Within each `CuisineType`, raw `UE_share`, `DD_share`, and `SD_share` are fixed constants (max recomputed integer-rounding spread `0.002336`).
4. **Derived revenues:** Channel revenues equal `ChannelOrders × AOV` exactly; therefore total/channel revenues are excluded from clustering.

To prevent redundant feature weighting and geographic distortion, five standardized clustering variants were compared empirically:

| Variant | Dims | PCs | Var. | Best k | Silhouette | CH | DB | ARI vs Primary | ARI vs Segment |
|---|---|---|---|---|---|---|---|---|---|
| baseline_full | 28 | 7 | 91.6% | 2 | 0.2584 | 530.0 | 1.532 | 0.995 | 0.391 |
| numeric_only | 12 | 7 | 94.1% | 2 | 0.2545 | 521.9 | 1.552 | 0.983 | 0.388 |
| reduced_redundancy | 26 | 7 | 91.5% | 2 | 0.2909 | 643.9 | 1.388 | 1.000 | 0.392 |
| no_geo_growth | 21 | 6 | 91.7% | 2 | 0.3216 | 759.9 | 1.269 | 1.000 | 0.392 |
| pure_operational | 9 | 6 | 93.8% | 2 | 0.3167 | 742.2 | 1.284 | 1.000 | 0.392 |

All five variants converge on virtually the **identical `k=2` partition** (`ARI = 0.983–1.000`). Removing deterministic duplicates and regional constants (`no_geo_growth`) increases silhouette cleanly from **`0.2584`** (`baseline_full`) to **`0.3216`**, justifying its selection as the primary feature set.

## 6. Dimensionality Reduction (PCA) & Clustering Evaluation

Full-SVD PCA on the `no_geo_growth` feature matrix retained **6 of 21** components explaining **91.72%** of variance (PC1: `34.95%`, PC2: `15.38%`).

![PCA Explained Variance Scree Plot and PC1 Feature Loadings](fig_ml_pca.png)

K-Means (`n_init=20`, seed `42`) and Ward hierarchical clustering were evaluated across `k = 2..8`:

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

**Selection rationale:** Selected KMEANS with k=2 (silhouette=0.3216, max available=0.3216, median ARI stability=1.000, min cluster size=452). Tie-breaking applied per policy: within 0.02 of peak silhouette -> highest median ARI -> smaller k -> K-Means.

**Honest quality disclosure:** `MODERATE_SEPARATION: silhouette (0.322) indicates moderate structure with partial overlap.`. Optional DBSCAN check returned `8` clusters and `77` noise points (`eps=1.2168`).

![Silhouette Comparison and K-Means Elbow Curve](fig_ml_model_eval.png)

![Ward Hierarchical Dendrogram — Top 30 Merges](fig_ml_dendrogram.png)

## 7. Discovered Cluster Profiles

Labels derive automatically from each cluster's two strongest IQR-scaled median departures relative to portfolio medians.

| Cluster | n | Med. Orders | Med. Margin | Med. Growth | Med. Cost Burden | Med. Plat. Exp. | Med. GPI |
|---|---|---|---|---|---|---|---|
| C0: Low-Margin & High-Cost | 452 | 1,316 | -6.0% | +4.0% | 87.6% | 59.5% | 41.60 |
| C1: Delivery-Led Operators | 1244 | 1,145 | 16.1% | +4.0% | 63.1% | 67.6% | 61.88 |

![Discovered Clusters Projected onto PC1 vs PC2](fig_ml_clusters_pca.png)

- **Cluster 0 — Low-Margin & High-Cost (`n=452`):** Captures **all Full-service branches** (`ARI vs Segment = 0.392`), operating at median `OPEXRate ≈ 50.1%`, `COGSRate ≈ 37.5%`, total cost burden `87.6%`, negative median net margin **`-6.0%`**, and median GPI **`41.60`**.
- **Cluster 1 — Delivery-Led Operators (`n=1,244`):** Encompasses QSR, Cafe, and Ghost Kitchen branches operating at median cost burden `63.1%`, positive median margin **`+16.1%`**, higher platform exposure (`67.6%` of all orders), and median GPI **`61.88`**.

## 8. Growth Potential Index (GPI) & Weight Sensitivity

Across all `1,696` branches, GPI averages **56.47** (median **56.26**, std **14.63**, range **17.12–92.11**).

| Scenario | Spearman ρ | Mean |ΔGPI| | Action Flips | Crossed 80 | Crossed 35 |
|---|---|---|---|---|---|
| Growth & Demand +5pp | 0.9953 | 1.180 | 22 | 20 | 14 |
| Growth & Demand -5pp | 0.9959 | 1.180 | 12 | 12 | 19 |
| Cost Resilience +5pp | 0.9968 | 1.138 | 13 | 11 | 27 |
| Cost Resilience -5pp | 0.9962 | 1.138 | 8 | 8 | 22 |
| Revenue Quality +5pp | 0.9978 | 1.007 | 10 | 9 | 24 |
| Revenue Quality -5pp | 0.9973 | 1.007 | 17 | 17 | 21 |
| Channel Balance +5pp | 0.9998 | 2.157 | 19 | 13 | 65 |
| Channel Balance -5pp | 0.9999 | 2.157 | 24 | 16 | 73 |
| Logistics Scalability +5pp | 0.9943 | 1.285 | 14 | 12 | 21 |
| Logistics Scalability -5pp | 0.9949 | 1.285 | 28 | 23 | 29 |
| No-Logistics Variant (0% logistics) | 0.9812 | 2.569 | 52 | 46 | 58 |

![GPI Weight Sensitivity Analysis](fig_ml_sensitivity.png)

## 9. Strategic Recommendations & Regional `HOLD` Policy Review

Approved `policy.json` rule distribution across `1,696` branches:

| Action Code | Branches | Share |
|---|---|---|
| HOLD | 713 | 42.0% |
| OPTIMIZE | 766 | 45.2% |
| REBALANCE | 122 | 7.2% |
| REVIEW_EXPANSION | 95 | 5.6% |

### Critical Policy Finding: Regional Decline Override in CBD
Under the approved rule (`HOLD if margin <= 0 OR growth_rate < 0 OR GPI < 35`), **all 410 CBD branches (100%) receive `HOLD`** solely because `GrowthFactor = 0.99` is assigned at the `Subregion` level — even though **299 CBD branches (72.9%) are profitable** and **250 (61.0%) earn ≥ 10% net margin** (CBD median margin `13.36%` matches other subregions `13.32–13.80%`).

Comparing against a branch-evidence alternative (`HOLD if margin <= 0 OR GPI < 35 OR (growth_rate < 0 AND margin < 10%)` — logged diagnostically without altering `policy.json`):

| Subregion | n | GF | Loss (≤0%) | Profitable | Approved HOLD | Alt. HOLD | Approved OPT | Alt. OPT |
|---|---|---|---|---|---|---|---|---|
| CBD | 410 | 0.99 | 111 | 299 | 410 | 160 | 0 | 249 |
| North Shore | 383 | 1.03 | 93 | 290 | 99 | 99 | 238 | 238 |
| South Auckland | 441 | 1.05 | 104 | 337 | 104 | 104 | 242 | 242 |
| West Auckland | 462 | 1.04 | 100 | 362 | 100 | 100 | 286 | 286 |

- **Branches changing action under alternative:** **`250` (14.74%)**, exclusively in CBD (`249 → OPTIMIZE`, `1 → REBALANCE`).
- **Regional-growth-neutralized GPI** (`Q(growth_rate) = 50`, `Q(orders)` only): Spearman `ρ = 0.9547`, mean `|ΔGPI| = 3.931` pts, max `|ΔGPI| = 6.438` pts. CBD mean GPI rises **`49.14 → 55.26` (+6.11 pts)** while South Auckland drops **`62.65 → 56.86` (-5.79 pts)**.
- **Recommendation for governance approval:** Retain the approved `policy.json` rule until stakeholders formally approve a v1.1 revision separating regional macro headwinds from branch-level profitability overrides.

## 10. Representative Branch Walkthroughs

### Expansion Review Example: `26053` — Lotus Corner
- **Cluster:** C1 (Delivery-Led Operators) · **Subregion:** South Auckland · **Segment:** Ghost Kitchen
- **GPI:** **`92.11`** · **Action:** `REVIEW_EXPANSION` · **Margin:** `24.6%` · **Revenue:** `NZD 67,800.51`
- **Trace:** GPI 92.11 = Growth & Demand: 26.01 pts (86.7 × 30%) + Cost Resilience: 24.06 pts (96.2 × 25%) + Revenue Quality: 18.95 pts (94.7 × 20%) + Channel Balance: 13.26 pts (88.4 × 15%) + Logistics Scalability: 9.83 pts (98.3 × 10%).

### Channel Rebalancing Example: `26435` — Greek House
- **Cluster:** C1 (Delivery-Led Operators) · **Exposure:** `78.7%` · **Margin:** `8.4%` · **Platform Profit:** `NZD 847.30`
- **Rationale:** Priority Rule 2 (REBALANCE) triggered by: platform exposure 78.7% ≥ 60% and net margin 8.4% < 10.0% floor. Heavy third-party aggregator reliance is compressing profitability.

### Profitable CBD Branch Held by Regional Growth: `25028` — Urban Burgers Kitchen
- **Cluster:** C1 (Delivery-Led Operators) · **GPI:** **`78.58`** · **Margin:** `24.1%` · **GrowthFactor:** `0.99`
- **Rationale:** Priority Rule 1 (HOLD) triggered by: growth rate -1.0% < 0.0%. Financial/growth risk overrides the otherwise strong GPI score.

## 11. Limitations

1. **No historical time-series data:** Single cross-sectional snapshot cannot verify month-over-month cost volatility, seasonality, or trend durability.
2. **Region-dependent growth factor:** `GrowthFactor` varies strictly by `Subregion`, not individual branch performance.
3. **Deterministic feature structure:** `DeliveryCostPerOrder` is linearly determined by `DeliveryRadiusKM`, delivery channel shares are fixed per `CuisineType`, and revenues are derived from `Orders × AOV`.
4. **Source `InStoreShare` denominator difference:** Raw column reflects `InStoreOrders / TotalDeliveryOrders` rather than `InStoreOrders / MonthlyOrders`.
5. **Unconfirmed currency and reporting period:** Numbers carry no embedded currency symbol or calendar date in the raw CSV; `NZD` is disclosed as an Auckland-context assumption.
6. **Readiness score ≠ forecast:** GPI reflects relative cohort preparedness under judgment-based weights, not a probability of future success.
7. **Moderate cluster separation:** `k=2` silhouette (`0.322`) reflects real overlap across non-Full-service segments and must not be overstated.

## 12. Conclusion

DineIQ demonstrates an auditable, reproducible, and decision-ready pipeline on the complete 1,696-branch SkyCity Auckland dataset. The core strategic finding is structural rather than geographic: **Full-service high-OPEX economics (`n=452`) and third-party platform commission losses (`538` branches unprofitable on Uber Eats and DoorDash)** explain substantially more operational risk than regional growth differentials alone.

## 13. References (Verified)

- Unified Mentor / SkyCity Auckland Restaurants & Bars dataset (`SkyCity Auckland Restaurants & Bars.csv`, SHA-256 `002005b8df80444b…`) and implementation specification (`docs/01`–`07`).
- Pedregosa et al. (2011). *Scikit-learn: Machine Learning in Python*. JMLR 12, 2825–2830.
- Virtanen et al. (2020). *SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python*. Nature Methods 17, 261–272.
- McKinney (2010). *Data Structures for Statistical Computing in Python*. Proc. 9th Python in Science Conf.
- Official documentation for Pandas, NumPy, PyArrow, Plotly, Matplotlib, Seaborn, and Streamlit (versions pinned in `requirements.txt`).
