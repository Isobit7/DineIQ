# DineIQ — Restaurant Growth Intelligence Platform

**Discover Patterns. Measure Potential. Drive Growth.**

*Unified Mentor Internship Project · SkyCity Auckland Restaurants & Bars*  
Official title: **Restaurant Growth Potential Modeling & Strategic Classification System**

---

## Status & Active Production Run

> **Production Run Active:** Integrated with the original supplied Unified Mentor dataset (`data/raw/SkyCity Auckland Restaurants & Bars.csv`, **1,696 eligible restaurants**, 0 excluded, `mode = "real"`).  
> Run ID: `real_f6171c0062ed` · Feature variant: `no_geo_growth` · Policy: `v1.0-proposed`.  
> Currency (`NZD`) and reporting period are marked *unconfirmed* because the raw CSV contains plain numbers without currency symbols or date columns. Synthetic demo fixtures remain isolated in `data/demo/` strictly for automated pytest verification.

| Baseline Metric | Verified Active Value |
|---|---|
| Eligible Restaurants | **1,696** (1,696 unique IDs) |
| Total Monthly Orders | **2,019,134** |
| Total Monthly Revenue | **77,739,306.80** (NZD, assumed) |
| Total Monthly Net Profit | **7,866,306.13** (NZD, assumed) |
| Portfolio Net Profit Margin | **10.1188%** |
| Loss-Making Restaurants | **408** (24.1%) |
| Discovered Groups (`k = 2`) | High-Cost (`452`) · Delivery-Focused (`1,244`) |

---

## Architecture & Data Flow

DineIQ uses a clean layered modular monolith with offline batch ML training so the Streamlit UI stays fast, read-only, and deterministic:

```mermaid
flowchart LR
    Raw["Raw CSV<br/>(data/raw/)"] --> Ingest["Ingest & Fingerprint<br/>(src/data/ingest.py)"]
    Ingest --> Val["Validation & Audit<br/>(src/data/validation.py)"]
    Val --> Feat["Feature Engineering<br/>(src/features/engineering.py)"]
    Feat --> ML["PCA & Clustering<br/>(src/models/)"]
    Feat --> Score["GPI Scoring & Rules<br/>(src/analytics/)"]
    ML --> Store["Verified Artifacts<br/>(artifacts/runs/)"]
    Score --> Store
    Store --> Loader["Parquet-First Loader<br/>(src/data/loader.py)"]
    Loader --> UI["Streamlit Dashboard<br/>(ui/views/, ui/charts/)"]
```

- **Backend independence:** `src/` has zero imports from `ui/` or `streamlit` (enforced by `tests/integration/test_architecture_imports.py`).
- **Single source of truth:** `policy.json` controls scoring weights, thresholds, tolerances, and random seed.
- **No silent fallbacks:** If verified artifacts are missing or corrupted, DineIQ stops with a setup message rather than displaying synthetic data.

---

## Features & Pages

1. **Dashboard (`ui/views/dashboard.py`)** — Four KPI tiles, regional comparison columns (`Revenue` / `Net profit` / `Profit margin`), profit-and-loss donut with `View losses →`, searchable food-photo restaurant list with pagination and scoped CSV export, growth score histogram, and stacked recommendations.
2. **Restaurant groups (`ui/views/restaurant_groups.py`)** — Business-friendly group summary cards, **4 clear tabs**: `Group comparison` (range-and-dot 25th–75th percentile & median chart with 0% break-even line + dynamic loss banner), `Cuisines` (treemap with count & share percentages + detailed table), `Strengths` (0–100 median heatmap), and `Distribution` (2D density heatmap replacing overlapping scatter dots). The bubble scatter and PCA cluster map remain preserved inside `Model details`.
3. **Restaurant details (`ui/views/restaurant_details.py`)** — Circular cuisine photo hero with growth score gauge, financial KPIs, radar chart, next-step recommendation card, sales-to-profit waterfall bridge (with `Other` balancing residual), order mix donut, zero-baseline channel profitability bars, peer comparison, and interactive **`What if?`** simulator.
4. **Compare (`ui/views/compare.py`)** — Two restaurant pickers with `Swap sides`, identity cards, key differences strip, dumbbell gap plot, grouped revenue/profit columns, dual radar, grouped channel profit bars, and exact values table.

---

## Quick Start (Windows)

### 1. Create Dedicated Environment (once)
```powershell
conda create -n dineiq python=3.12 -y
conda activate dineiq
python -m pip install -r requirements.txt
# Optional dev/test/lint/notebook tools:
python -m pip install -r requirements-dev.txt
```

### 2. Launch the Dashboard
Double-click **`START.bat`** or run:
```powershell
python -m streamlit run app.py
```

### 3. Verify Data, Tests & Code Quality
```powershell
python scripts/verify_data.py
python -m pytest -q
python -m scripts.check_ui
python -m ruff check .
python -m pip check
```

### 4. Rebuild Pipeline (only when source data or `policy.json` changes)
```powershell
python scripts/build_pipeline.py --input "data/raw/SkyCity Auckland Restaurants & Bars.csv" --policy policy.json --mode real --feature-variant no_geo_growth
```

---

## Project Structure

See **[docs/CODEBASE_GUIDE.md](docs/CODEBASE_GUIDE.md)** for the full directory tree, startup sequence, and practical *Where to Change What* table.

```text
DineIQ/
├── app.py                     # Thin Streamlit entrypoint
├── START.bat                  # Portable Windows launcher
├── policy.json                # Single versioned policy config
├── requirements.txt           # Runtime dependencies
├── requirements-dev.txt       # Dev, testing, linting & notebook tools
├── pyproject.toml             # Ruff, pytest & project metadata
├── config/                    # settings.py, paths.py, constants.py, column_mapping.json
├── src/                       # data/, features/, models/, analytics/, services/, pipelines/, utils/
├── ui/                        # views/, components/, charts/, theme/
├── assets/                    # branding/, images/cuisines/, styles/ (6 modular CSS files)
├── data/                      # raw/ (gitignored), processed/ (gitignored), demo/
├── artifacts/                 # current_run.json & versioned runs/
├── notebooks/                 # 01_EDA.ipynb & 02_Machine_Learning.ipynb
├── reports/                   # Research paper, exec summary (MD + PDF) & figures
├── scripts/                   # build_pipeline.py, verify_data.py, check_ui.py, report/notebook tools
├── tests/                     # unit/ & integration/ (incl. architecture boundary tests)
├── docs/                      # Specs (00–07), CODEBASE_GUIDE.md, TROUBLESHOOTING.md
└── logs/                      # Optional runtime logs (gitignored)
```

---

## Machine Learning Methodology & Limitations

- **Preprocessing:** `log1p` skewness reduction on volume features, `StandardScaler`, block-scaled `OneHotEncoder`.
- **Feature Selection:** Active production run uses `no_geo_growth` to avoid deterministic regional dominance (`GrowthFactor` is fixed by `Subregion`).
- **Model Selection:** Full-SVD PCA + K-Means vs Ward Hierarchical clustering evaluated with Silhouette, Calinski-Harabasz, Davies-Bouldin, and 10× bootstrap ARI stability (`k = 2` selected).
- **Known Limitations:**
  - Single-month snapshot (no historical time-series trends).
  - `GrowthFactor` is determined solely by `Subregion` in the supplied CSV.
  - `DeliveryCostPerOrder` is linearly tied to `DeliveryRadiusKM`, and delivery shares are fixed within cuisine types.
  - Currency (`NZD`) and reporting period are unconfirmed in the raw file.
  - Source `InStoreShare` uses a different denominator (`InStoreOrders / TotalDeliveryOrders`); DineIQ recalculates canonical `InStoreOrders / MonthlyOrders`.
  - GPI scores measure relative readiness across the cohort, not future success probabilities.

---

## Tested Environment Versions

- **Python:** `3.12.16` (dedicated Conda env `dineiq`)
- **Runtime:** `numpy 2.5.5`, `pandas 2.3.3`, `pyarrow 26.0.1`, `scipy 1.18.1`, `scikit-learn 1.10.0`, `joblib 1.6.0`, `openpyxl 3.1.5`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `plotly 7.3.0`, `streamlit 1.69.0`
- **Dev / QA:** `pytest 9.2.0`, `ruff 0.17.8`, `nbformat 5.11.1`, `nbconvert 7.18.0`, `ipykernel 7.4.0`

---

## Documentation & Deliverables Index

- [Codebase Management Guide](docs/CODEBASE_GUIDE.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)
- [Decisions & Deviations Log](DECISIONS.md)
- [Research Paper (Markdown)](reports/RESEARCH_PAPER.md) · [PDF](reports/RESEARCH_PAPER.pdf)
- [Executive Summary (Markdown)](reports/EXECUTIVE_SUMMARY_GOVERNMENT.md) · [PDF](reports/EXECUTIVE_SUMMARY_GOVERNMENT.pdf)
- [Data Quality & Validation Report](reports/DATA_QUALITY_REPORT.md)
- [Model Evaluation Report](reports/MODEL_EVALUATION_REPORT.md)
- [Data Dictionary](reports/DATA_DICTIONARY.md)
- [Technical Documentation](reports/TECHNICAL_DOCUMENTATION.md)
