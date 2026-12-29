# Decisions & Deviations Log

Recorded per `AGENTS.md` rule 1 & rule 5. All material configuration choices, document conflicts, missing-data disclosures, and policy decisions are tracked here with rationale and affected tests.

---

## D01 · Original supplied dataset absent at build time (2026-12-26)
- **Observation:** Recursive workspace inspection found `fictional_branch.csv` (1 single demo row, `0001 Demo Kitchen`) and no supplied real SkyCity Auckland dataset under the repository root or `data/raw/`.
- **Action:** Per `START_AGENT.md` and `AGENTS.md` rule 4:
  - Kept `fictional_branch.csv` completely unmodified as the exact worked-example accounting test fixture (`docs/06_Verification.md`).
  - Created an isolated, clearly labelled synthetic fixture at `data/demo/synthetic_restaurants_demo.csv` (never inside `data/raw/`) strictly to exercise the full ingestion, validation, feature engineering, PCA, clustering, GPI scoring, recommendation, dashboard, notebook, and reporting pipeline.
  - Every artifact, dashboard view, CSV export, and report explicitly stamps `mode = "demo"` whenever run on synthetic data.
  - `src/build.py` never silently falls back to demo data. Demo runs require explicit `--mode demo` flag.
- **Blocked outputs:** Real SkyCity Auckland empirical findings, actual cohort size, actual cluster profiles, actual optimal `k`, real executive-summary findings, and verified external citations remain blocked until the real source file is placed in `data/raw/` and built via `python -m src.build --input "data/raw/<file>.csv" --policy policy.json`.
- **Affected tests:** `tests/test_validation.py`, `tests/test_features.py`, `tests/test_integration.py`.

## D02 · Conflict resolution: What-If Simulator & Benchmarking scope (2026-12-26)
- **Conflict:** `docs/01_PRD.md` lists a simulator as outside the first release, whereas the project implementation prompt explicitly requests a What-If Simulator, Restaurant Benchmarking, Explainable Analytics, and Report Export integrated without crowding the four core views.
- **Resolution:** Implement the four core views (`Overview`, `Clusters`, `Scorecard`, `Compare`) strictly per `docs/02_Design.md`. Place the What-If Simulator and peer Benchmarking inside clearly labelled tabs/expanders within `Scorecard` so the primary decision flow remains uncluttered. Simulated values are computed in memory only, never persisted to run artifacts, never overwrite observed data, and carry explicit assumption warnings.
- **Affected tests:** `tests/test_simulator.py`, `tests/test_dashboard_helpers.py`.

## D03 · Policy parameters kept at `policy.json` defaults (2026-12-26)
- **Decision:** Keep `policy.json` version `1.0-proposed` unchanged:
  - `seed`: `42`
  - `weights`: growth `0.30`, cost `0.25`, quality `0.20`, balance `0.15`, logistics `0.10` (sum = `1.00`)
  - `expand_min`: `80`, `hold_below`: `35`, `exposure_min`: `0.60`, `margin_floor`: `0.10`
  - `min_cohort`: `10`, `min_cluster`: `3`, `max_k`: `8`, `pca_variance`: `0.90`
  - `money_abs`: `0.02`, `money_rel`: `0.005`, `share_abs`: `0.005`
- **Validation:** `src/policy.py` strictly rejects unknown keys, missing required keys, negative weights, non-unit weight sums (tolerance `1e-9`), and out-of-range thresholds.
- **Affected tests:** `tests/test_policy.py`.

## D04 · Currency and period labelling (2026-12-26)
- **Decision:** Project brief names *SkyCity Auckland Restaurants & Bars*, implying New Zealand Dollars (`NZD`), but `docs/04_Data.md` and `docs/07_Delivery.md` require confirming currency and period from the actual dataset before finalizing. `config/column_mapping.json` sets `"currency": "NZD"` with `"currency_confirmed": false` so UI and reports explicitly display `NZD (unconfirmed — verify against source)` in demo mode and propagate the confirmation status into `manifest.json`.
- **Affected tests:** `tests/test_build.py`.

## D05 · Python environment selection (2026-12-26)
- **Observation:** Existing Conda environment `C:\Dev\envs\conda\ml` contains Python 3.12.16 and all required scientific/UI libraries.
- **Decision:** Create/verify a dedicated `dineiq` environment without modifying `base` or `ml`. Keep `requirements.txt` pinned cleanly to compatible ranges and record exact tested versions in the build completion report and `README.md`.
- **Affected tests:** Full pytest suite run inside the project environment.

## D06 · Channel share denominators (2026-12-26)
- **Decision:** Verified directly against `fictional_branch.csv`:
  - `InStoreShare` = `InStoreOrdersCount / MonthlyOrders` (`400 / 1000 = 0.40`).
  - `UE_share`, `DD_share`, `SD_share` = platform/self-delivery count ÷ total **delivery** orders (`300/600 = 0.50`, `200/600 = 0.3333...`, `100/600 = 0.1667...`).
  - Policy rebalancing rule (`exposure_min = 0.60`) uses **platform exposure** `(U + D) / MonthlyOrders`, NOT delivery-only aggregator dependence `(U + D) / (U + D + S)`.
- **Affected tests:** `tests/test_features.py`, `tests/test_strategy.py`.

## D07 · Optional `REVIEW_EXPANSION` action included (2026-12-26)
- **Decision:** Included per `docs/05_Analytics.md` and user prompt as priority rule 3 (`GPI >= 80`, `growth_rate > 0`, `margin >= 10%`, provided rules 1 and 2 do not trigger). Clearly noted in docs that expansion review is a human-judgment gate requiring staffing, capacity, and local demand verification.
- **Affected tests:** `tests/test_strategy.py`.

## D08 · Run artifacts and zero executable deserialization in UI (2026-12-26)
- **Decision:** Per `docs/03_Architecture.md`, Streamlit reads only validated tabular/JSON/Parquet artifacts from `artifacts/runs/<run_id>/` pointed to by `artifacts/current_run.json`. Optional fitted preprocessing metadata is saved as transparent JSON parameters (means, scales, encoder categories, PCA components, centroids) plus optional trusted `joblib` model bundle inside the run directory for reproducible offline inspection/scoring scripts. The dashboard itself never unpickles executables.
- **Affected tests:** `tests/test_build.py`.

## D09 · Formula injection protection on exports (2026-12-26)
- **Decision:** All downloadable CSV exports escape untrusted text values starting with `=`, `+`, `-`, `@`, `\t`, or `\r` by prefixing a single quote `'`, while preserving numeric columns strictly numeric (`docs/03_Architecture.md`).
- **Affected tests:** `tests/test_exports.py`.

---

## D10 · Original Unified Mentor dataset integrated (2026-12-26)
- **Observation:** `data/raw/SkyCity Auckland Restaurants & Bars.csv` arrived (`1,696` rows, `30` columns, `0` missing values, `0` exact duplicates, `1,696` unique `RestaurantID`s, `256` unique `RestaurantName`s).
- **Financial reconciliation verified exactly:** `2,019,134` monthly orders, `77,739,306.80` total revenue, `7,866,306.13` total net profit, `10.1188%` portfolio margin, `408` overall loss-making, `538` Uber Eats loss-making, `538` DoorDash loss-making, `90` self-delivery loss-making, `0` in-store loss-making.
- **Status:** Active production run switched to `mode = "real"`. Synthetic demo fixture remains isolated in `data/demo/` strictly for automated unit/regression tests.
- **Affected tests:** `tests/test_real_dataset_regression.py`.

## D11 · Source column alias mappings updated (2026-12-26)
- **Decision:** Added `DeliveryCostPerOrder -> DeliveryCostOrder` alongside existing `InStoreOrders`, `UberEatsOrders`, `DoorDashOrders`, and `SelfDeliveryOrders` aliases inside `config/column_mapping.json`. Preserved full compatibility with `fictional_branch.csv` and synthetic fixtures.
- **Affected tests:** `tests/test_validation.py`, `tests/test_real_dataset_regression.py`.

## D12 · Source `InStoreShare` denominator mismatch preserved & flagged (2026-12-26)
- **Observation:** Raw `InStoreShare` matches `InStoreOrders / TotalDeliveryOrders` (`r = 0.999994`, max diff `0.00245`) rather than documented `InStoreOrders / MonthlyOrders` (max diff `0.1955`).
- **Decision:** Preserve raw values in `source_InStoreShare`, flag `SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR` (`1,582` rows beyond tolerance `0.005`), and recompute canonical `InStoreShare = InStoreOrders / MonthlyOrders` without rejecting any valid branch records.
- **Affected tests:** `tests/test_real_dataset_regression.py`.

## D13 · Clustering feature redundancy resolved via `no_geo_growth` primary variant (2026-12-26)
- **Observation:** `GrowthFactor` is determined solely by `Subregion` (`CBD=0.99`, `North Shore=1.03`, `West Auckland=1.04`, `South Auckland=1.05`); `DeliveryCostPerOrder` is linearly determined by `DeliveryRadiusKM` (`r = 0.9999983`, slope `0.295`); raw delivery shares are fixed constants within `CuisineType`.
- **Empirical evidence:** Five standardized variants (`numeric_only`, `baseline_full`, `reduced_redundancy`, `no_geo_growth`, `pure_operational`) all converge on the same `k=2` split (`452` Full-service vs `1,244` QSR/Cafe/Ghost Kitchen, pairwise `ARI = 0.983–1.000`). Removing deterministic duplicates and regional constants (`no_geo_growth`) lifts silhouette cleanly from `0.2584` to `0.3216` (CH `530.0 → 759.9`, DB `1.532 → 1.269`, median ARI `1.000`).
- **Decision:** Adopt `no_geo_growth` as the primary production feature set while publishing all 5 variants transparently inside `model_metadata.json`, `Clusters`, and reports. Keep `k=2` (never force 5 clusters) and explicitly disclose moderate separation (`silhouette = 0.322`).
- **Affected tests:** `tests/test_real_dataset_regression.py`.

## D14 · Regional `HOLD` policy consequence documented (no silent change to `policy.json`) (2026-12-26)
- **Observation:** Approved `policy.json` rule (`margin <= 0 OR growth_rate < 0 OR GPI < 35 => HOLD`) assigns `HOLD` to **100% of CBD (`410/410`)** solely because regional `GrowthFactor = 0.99`, even though `299` CBD branches are profitable and `250` earn `≥ 10%` net margin. Neutralizing regional `GrowthFactor` in GPI (`Q(growth_rate)=50`) yields Spearman `ρ = 0.9547` and shifts CBD mean GPI `+6.11 pts` (`49.14 → 55.26`) and South Auckland `-5.79 pts` (`62.65 → 56.86`).
- **Decision:** Keep approved `policy.json` **unchanged** for production `action_code` outputs. Record a diagnostic comparison against `HOLD if margin <= 0 OR GPI < 35 OR (growth_rate < 0 AND margin < 10%)` (`250` CBD branches flip: `249 → OPTIMIZE`, `1 → REBALANCE`) inside `policy_review.json`, the dashboard, and reports for formal stakeholder governance review.
- **Affected tests:** `tests/test_real_dataset_regression.py`.

## D15 · Dashboard refresh
Compact responsive navigation, one filter menu, business labels and fixed 100-point score bars. Reviewed with pytest, Streamlit AppTest and Chromium. See review/redesign. No model or scoring changes.

## UI readability review · 28 December 2026

Group cards and comparisons use visible branches only, retaining original group assignments. Signed bars share zero. The group and restaurant comparison screens separate exact values from visual comparisons. Responsive channel rows and a single mobile order summary keep content legible. The restaurant picker uses the click timestamp to distinguish repeated visits. See review/updated for verification.

## Dashboard polish and export scope

Keep the sidebar filters as the portfolio scope. Search, next step and View losses narrow the table. When scopes differ, offer separate downloads with counts. Defer CSV serialization until download and build selectors from ID, name and location to reduce work on reruns. Preserve the current list on return from details. Use coral to identify losses in the donut and retain Delivery Potential to match the score explanation. No change to scores or policy. See review/final/README.md for verification.

## Final visual pass

Removed the sidebar help control and its CSS. Data source and currency assumptions stay in the footer. Optional model diagnostics remain in Restaurant groups. Group share and growth score bars use a fixed 0–100 scale. Comparison highlights escape restaurant names and preserve bold numeric differences. Simplified the next-step panel by removing repeated numbers and internal rule codes. The checks in scripts/check_ui.py now guard against the removed popover returning. The current visual references are in review/final.

## Visual comparison release

Use regional columns, a histogram and a stacked recommendation bar on Dashboard. Show orders as bubble area, cuisine counts as treemap area and median component scores as heatmap cells on Restaurant groups. Keep the PCA projection separate. Restaurant details now elevates the radar and shows a 0–100 gauge, order mix and a profit waterfall. Other is the difference between the reported net profit and the profit implied by estimated costs. Compare uses connected dots for common-scale scores and grouped columns for money. Existing policy, training and source data stay unchanged. See review/visuals for current captures and checks.


## Comprehensive Codebase Restructuring & Standardization (2026-12-29)

- **Decision:** Reorganized the flat repository layout into clean layered packages (`config/`, `src/{data,features,models,analytics,services,pipelines,utils}/`, `ui/{views,components,charts,theme}/`, `assets/styles/*.css`, `scripts/`, `tests/{unit,integration}/`, `logs/`) while keeping `policy.json`, `data/raw/`, `data/processed/`, `artifacts/current_run.json`, and `artifacts/runs/real_f6171c0062ed/` completely intact.
- **Rationale:** Eliminate oversized monolithic files (`components/dineiq_theme.py` at 1,080 lines, `components/charts.py` at 634 lines), decouple `src/analytics/insights.py` from `components.labels` via `config/constants.py`, deduplicate currency formatters (`src/utils/formatting.py`), separate runtime (`requirements.txt`) from dev (`requirements-dev.txt`) dependencies, and enforce clean backend/UI separation (`tests/integration/test_architecture_imports.py`).
- **Performance optimizations (measured):**
  - Switched `src/data/loader.py` to Parquet-first loading (skipping redundant 3.6 MB CSV parse when SHA-256-verified Parquet exists): avg cold load improved **`136.88 ms` → `72.83 ms`**.
  - Cached compiled modular CSS once per process via `lru_cache(maxsize=1)` in `ui/theme/styles.py`: warm rerun CSS cost **`0.0011 ms`**.
- **Cleanup & bug fixes:**
  - Moved obsolete clutter (`DineIQ_Visuals.zip`, `design_reference/`, `review/`, `.agent/`, `START_AGENT.md`, unused branding export HTML/JS/ZIP, unused `assets/styles/dineiq.css` & `refresh.css`, unused `components/tables.py`) out of the active project after creating external backup `C:\Projects\DineIQ_Backup_20261229_PreRefactor`.
  - Fixed `START.bat` console warnings (`'tlocal'` / `'EM'` not recognized) and updated its build hint to `src.pipelines.build`.
  - Removed no-op session-state loop in `app.py` and dead variable `branch_comps` in `ui/views/restaurant_details.py`.
  - Added `pyproject.toml` (`ruff` + `pytest` config), `scripts/build_pipeline.py`, `scripts/verify_data.py`, `docs/CODEBASE_GUIDE.md`, and `docs/TROUBLESHOOTING.md`.
- **Verification:** `ruff check .` passed (0 errors), `pytest -q` passed (`49 passed`), `scripts.check_ui` passed (`13/13`), `scripts/verify_data.py` confirmed exact baseline numbers & checksums, and snapshot equality check matched 100% (`SNAPSHOT_EXACT_MATCH: True`).


## Restaurant Groups Range-and-Dot & 2D Density Visualization Upgrade (2026-12-29)

- **Decision:** Replaced the primary overlapping 1,696-circle bubble scatter plot on `Restaurant groups` with a responsive horizontal range-and-dot comparison (25th–75th percentile IQR range + circular median marker + visible `0%` margin break-even line + dynamic headline and loss insight banner). Reorganized primary analytics into 4 clear tabs (`Group comparison`, `Cuisines`, `Strengths`, `Distribution` 2D density heatmap) and moved both the bubble scatter plot and PCA cluster map into the expandable `Model details` section.
- **Rationale:** Eliminate visual crowding for non-technical restaurant owners while preserving every technical/academic ML visualization for internship evaluation.
- **Verification:** Dynamic unfiltered stats match exactly (`High-Cost: 452, -6.0%, 41.6, 1,316, 408/452 = 90.3%`; `Delivery-Focused: 1,244, 16.1%, 61.9, 1,145, 0 losses`), `ruff check .` passed (0 errors), `pytest -q` passed (`55 passed`), `scripts.check_ui` passed (`13/13`), and live Edge CDP verification confirmed all 4 tabs + vertical mobile stacking across `1920×1080`, `1440×900`, `1366×768`, `1280×800`, and `390×844` with zero horizontal overflow or errors.
