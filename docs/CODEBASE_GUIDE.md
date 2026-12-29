# DineIQ — Codebase Management Guide

A plain-English guide to navigating, understanding, editing, testing, and debugging the reorganized DineIQ project.

---

## 1. Folder Structure Overview

```text
DineIQ/
├── app.py                        # Streamlit entrypoint — theme, loading, routing only
├── START.bat                     # Portable Windows launcher (auto-finds dineiq Conda env)
├── README.md                     # Project overview, architecture, quick start & results
├── AGENTS.md                     # Coding & data governance rules
├── DECISIONS.md                  # Material design, data & architecture decisions log
├── policy.json                   # Single approved source of truth (weights, thresholds, seed)
├── requirements.txt              # Runtime dependencies (lean, pinned compatible ranges)
├── requirements-dev.txt          # Development dependencies (pytest, ruff, Jupyter)
├── pyproject.toml                # Ruff, pytest, and Python metadata configuration
├── fictional_branch.csv          # Read-only worked-example fixture (0001 Demo Kitchen)
├── .streamlit/config.toml        # Streamlit server & theme configuration
│
├── config/                       # Centralized app configuration (no UI/src imports)
│   ├── settings.py               # App name, version, currency, pagination, navigation labels
│   ├── paths.py                  # All relative pathlib file & folder paths
│   ├── constants.py              # Shared brand palette hex codes & owner-friendly wording
│   └── column_mapping.json       # Raw CSV column aliases & currency/period settings
│
├── src/                          # Backend & analytics (100% independent of Streamlit & ui/)
│   ├── data/
│   │   ├── ingest.py             # CSV/XLSX reading, alias mapping, SHA-256 fingerprinting
│   │   ├── validation.py         # 30-field audit, duplicate handling, financial reconciliation
│   │   └── loader.py             # Read-only Parquet-first verified artifact loader
│   ├── features/
│   │   └── engineering.py        # Derived KPIs, portfolio summary, peer benchmarks
│   ├── models/
│   │   ├── preprocessing.py      # log1p, StandardScaler, block-scaled OneHotEncoder
│   │   ├── clustering.py         # Full-SVD PCA, K-Means, Ward, DBSCAN, IQR naming
│   │   └── evaluation.py         # Silhouette, CH, DB, 10x ARI stability, profiles
│   ├── analytics/
│   │   ├── policy.py             # Strict policy.json schema & weight validation
│   │   ├── scoring.py            # Q(x) rank GPI scoring & sensitivity analysis
│   │   ├── recommendations.py    # Ordered rule engine & isolated What-If simulator
│   │   ├── insights.py           # Plain-English dynamic chart & comparison explanations
│   │   └── filters.py            # Global filtering, branch labels & A−B table builder
│   ├── services/
│   │   └── export_service.py     # Formula-escaped CSV, Markdown & JSON report exports
│   ├── pipelines/
│   │   └── build.py              # Atomic staged batch orchestrator & manifest publisher
│   └── utils/
│       ├── exceptions.py         # Domain exception hierarchy (PolicyError, ArtifactError, etc.)
│       ├── formatting.py         # Shared compact monetary display formatting
│       └── logging.py            # Standardized logging helper (optional logs/dineiq.log)
│
├── ui/                           # Presentation layer (Streamlit pages, charts & components)
│   ├── views/
│   │   ├── dashboard.py          # Page 1: Dashboard (KPIs, region bars, donut, table, histogram)
│   │   ├── restaurant_groups.py  # Page 2: Restaurant groups (bubbles, treemap, heatmap, PCA)
│   │   ├── restaurant_details.py # Page 3: Restaurant details (gauge, radar, waterfall, What if?)
│   │   └── compare.py            # Page 4: Compare (cards, dumbbell gaps, dual radar, table)
│   ├── components/
│   │   ├── sidebar.py            # Left charcoal sidebar navigation & filter multiselects
│   │   ├── cards.py              # KPI tiles, badges, donuts, progress bars, paired bars
│   │   ├── layouts.py            # Theme injection, banners, headings, empty state, footer
│   │   ├── icons.py              # Lucide-style outline SVG icon helper
│   │   ├── cuisine_images.py     # Cached deterministic WebP food photo loader
│   │   └── restaurant_table/     # Custom interactive HTML/JS restaurant list component
│   ├── charts/
│   │   ├── chart_theme.py        # Shared Plotly frame/styling, palettes & grouped columns
│   │   ├── dashboard_charts.py   # Regional columns, score histogram, stacked action bar
│   │   ├── cluster_charts.py     # Bubble plot, cuisine treemap, heatmap, PCA scatter
│   │   ├── restaurant_charts.py  # Gauge arc, waterfall bridge, order mix donut, radar, channels
│   │   ├── comparison_charts.py  # Dumbbell gap chart & paired channel profit bars
│   │   └── model_charts.py       # Candidates, elbow, dendrogram, PCA variance/loadings, sensitivity
│   └── theme/
│       ├── colors.py             # Brand palette re-exported from config/constants.py
│       ├── labels.py             # Plain-English labels re-exported from config/constants.py
│       └── styles.py             # Process-cached CSS compiler reading assets/styles/*.css
│
├── assets/
│   ├── branding/                 # DineIQ fork-arrow SVGs & favicon.png
│   ├── images/cuisines/          # Local WebP food photographs (8 cuisines, offline-ready)
│   └── styles/                   # Modular stylesheets (exact cascade order)
│       ├── global.css            # Typography, canvas, headers, buttons, focus, footer
│       ├── sidebar.css           # Charcoal sidebar, brand mark, nav buttons, dark selects
│       ├── cards.css             # White cards, KPI tiles, badges, avatars, meaning box
│       ├── charts.css            # Progress bars, paired bars, donuts, stacked bar, gauge arc
│       ├── tables.css            # Search input & responsive channel table
│       └── responsive.css        # Tablet & mobile breakpoints
│
├── data/
│   ├── raw/                      # Original read-only SkyCity Auckland CSV (gitignored)
│   ├── processed/                # Active processed parquet/csv/manifest (gitignored)
│   └── demo/                     # Isolated synthetic fixture strictly for automated tests
│
├── artifacts/
│   ├── current_run.json          # Points to active verified run (gitignored)
│   └── runs/real_f6171c0062ed/   # Verified production artifacts & trained model bundle
│
├── notebooks/                    # 01_EDA.ipynb & 02_Machine_Learning.ipynb
├── reports/                      # Research paper, exec summary (MD & PDF), figures, docs
├── scripts/
│   ├── build_pipeline.py         # CLI wrapper for src.pipelines.build
│   ├── verify_data.py            # Checksum + dynamic dataset reconciliation check
│   ├── check_ui.py               # Automated Streamlit AppTest smoke check (4 pages)
│   ├── build_notebooks.py        # Rebuilds & executes Jupyter notebooks
│   ├── generate_demo_fixture.py  # Generates isolated synthetic test data
│   ├── generate_reports.py       # Generates Markdown reports & static figures
│   └── generate_pdfs.py          # Renders PDF research paper & executive summary
│
├── tests/
│   ├── conftest.py               # Shared pytest fixtures
│   ├── unit/                     # Fast isolated unit tests (policy, scoring, charts, etc.)
│   └── integration/              # Pipeline, exports, real-dataset regression & boundary tests
│
├── docs/                         # Original specification docs (00–07), CODEBASE_GUIDE, TROUBLESHOOTING
└── logs/                         # Optional pipeline log output (gitignored *.log)
```

---

## 2. How the Application Works

### Startup Sequence
1. `START.bat` locates the `dineiq` Conda environment, checks required imports, confirms `artifacts/current_run.json` exists, finds a free port (`8501–8510`), opens your browser, and runs `python -m streamlit run app.py`.
2. `app.py` configures the page icon/title, calls `inject_css()` (compiled once per process via `lru_cache`), and loads the active run via `_cached_load_run()` keyed to `current_run.json`'s modification time and size.
3. `src/data/loader.py` verifies every artifact file's SHA-256 checksum against `manifest.json`, then reads **`restaurants.parquet` directly** (falling back to `restaurants.csv` only if Parquet is absent).
4. `ui/components/sidebar.py` renders navigation and Region / Cuisine / Type multiselect filters.
5. `src/analytics/filters.py` applies filters to a copy of the dataframe, then `app.py` dispatches to the active view module under `ui/views/`.

### Data & ML Workflow (Offline Batch Pipeline)
Streamlit **never trains models**. Model fitting and scoring happen strictly offline:

```text
Raw CSV (data/raw/)
  → src/data/ingest.py        (load, alias map, SHA-256 fingerprint)
  → src/data/validation.py    (30-field audit, reconciliation)
  → src/features/engineering.py (KPIs, shares, cost resilience, proxies)
  → src/models/preprocessing.py (log1p, StandardScaler, block-scaled OHE)
  → src/models/clustering.py & evaluation.py (PCA, K-Means vs Ward, ARI, IQR names)
  → src/analytics/scoring.py  (Q(x) rank GPI + sensitivity analysis)
  → src/analytics/recommendations.py (ordered policy rules)
  → artifacts/runs/<run_id>/  (verified bundle + manifest checksums + model_bundle.joblib)
```

### Frontend ↔ Backend Boundary
- `ui/` imports from `config/` and `src/`.
- `src/` **never** imports from `ui/` or `streamlit` (enforced automatically by `tests/integration/test_architecture_imports.py`).
- `config/` stays pure Python with zero imports from `src/` or `ui/`.

---

## 3. Where to Change What

| Task | Exact File Path |
|---|---|
| Change application name, title, version, or default port | `config/settings.py` |
| Change logo SVG or browser favicon | `assets/branding/dineiq_icon.svg` and `assets/branding/favicon.png` (paths in `config/paths.py`) |
| Change brand colours (coral, charcoal, green, red, etc.) | `config/constants.py` and `assets/styles/global.css` |
| Change fonts | `assets/styles/global.css` (and `.streamlit/config.toml`) |
| Change sidebar layout, logo block, or filter widgets | `ui/components/sidebar.py` and `assets/styles/sidebar.css` |
| Change navigation pages or labels | `config/settings.py` (`NAV_PAGES`, `NAV_LABELS`) and `app.py` (`routes`) |
| Change Dashboard layout | `ui/views/dashboard.py` |
| Change restaurant food images | `assets/images/cuisines/` and `ui/components/cuisine_images.py` |
| Change KPI cards, badges, donut, or progress bars | `ui/components/cards.py` and `assets/styles/cards.css` / `assets/styles/charts.css` |
| Change shared Plotly chart theme or palettes | `ui/charts/chart_theme.py` |
| Add a new chart | Add function in the relevant `ui/charts/*.py` file and call it from `ui/views/*.py` |
| Change global filter behavior | `src/analytics/filters.py` and `ui/components/sidebar.py` |
| Change Restaurant details layout or What if? panel | `ui/views/restaurant_details.py` |
| Change Compare page layout or swap logic | `ui/views/compare.py` |
| Change scoring weights or thresholds | `policy.json` (then rebuild with `python scripts/build_pipeline.py`) |
| Change recommendation rules or What-If math | `src/analytics/recommendations.py` |
| Change clustering features or PCA settings | `src/models/clustering.py` and `src/models/preprocessing.py` |
| Change dataset source or raw column aliases | `config/column_mapping.json` and `config/paths.py` |
| Update static report or PDF generation | `scripts/generate_reports.py` and `scripts/generate_pdfs.py` |
| Fix CSV/Markdown/JSON downloads | `src/services/export_service.py` |
| Fix Windows application startup | `START.bat` |
| Run all tests & quality checks | `python -m pytest -q`, `python -m scripts.check_ui`, `python -m ruff check .` |

---

## 4. Common Commands

```powershell
# Activate dedicated environment
conda activate dineiq

# Launch dashboard
.\START.bat
# or directly: python -m streamlit run app.py

# Verify artifact checksums & active dataset numbers
python scripts/verify_data.py

# Run unit + integration tests
python -m pytest -q

# Run 4-page Streamlit AppTest smoke check
python -m scripts.check_ui

# Check code style & imports
python -m ruff check .

# Check dependency health
python -m pip check

# Rebuild pipeline from raw CSV (only when policy or source data changes)
python scripts/build_pipeline.py --input "data/raw/SkyCity Auckland Restaurants & Bars.csv" --policy policy.json --mode real --feature-variant no_geo_growth
```

---

## 5. Adding a New Feature Safely
1. **Calculations first:** Put math inside `src/analytics/` or `src/features/` with zero Streamlit imports.
2. **Test it:** Add a unit test under `tests/unit/` and verify with `python -m pytest -q`.
3. **Visualize cleanly:** Add a chart builder in `ui/charts/` taking prepared data only (no business formulas inside charts).
4. **Wire into the view:** Call the chart and helper from `ui/views/*.py`.
5. **Verify:** Run `python -m ruff check .`, `python -m pytest -q`, and `python -m scripts.check_ui`.
6. **Document:** Record material business or metric decisions in `DECISIONS.md`.

---

## 6. Safely Updating Dependencies
1. Edit `requirements.txt` (runtime only) or `requirements-dev.txt` (test/lint/notebook tools).
2. Install **only inside `dineiq`**: `python -m pip install -r requirements-dev.txt`.
3. Run `python -m pip check`, `python -m pytest -q`, and `python -m scripts.check_ui`.
4. Never install project packages globally or into shared environments.
