# DineIQ — Application User Guide

## Launching DineIQ
- **One-click Windows launcher:** Double-click `START.bat` at the project root.
- **Manual launch:**
  ```powershell
  conda activate dineiq
  python -m streamlit run app.py
  ```

## Navigating the Four Views (`run_id`: `real_f6171c0062ed`, `1,696` branches)
1. **Overview:** Portfolio KPIs, strategy & regional charts, searchable branch explorer (ID + Name disambiguated for repeated names such as *Lotus House*), formula-escaped CSV export, and instant `Open Scorecard`.
2. **Clusters:** Interactive PCA map (`PC1 vs PC2`), accessible branch dropdown, cluster median profile heatmap, and expandable **Technical Methodology** (5-variant feature redundancy table, deterministic relationships, elbow/silhouette, truncated Ward dendrogram, PCA variance & loadings, DBSCAN, GPI weight sensitivity, regional `HOLD` diagnostic, and audit log).
3. **Scorecard:** Single-branch GPI radar vs fixed cohort median, exact numeric component table, channel profit chart, risk overrides, downloadable `.md`/`.json` brief, plus **Peer Benchmarking** and isolated **What-If Simulator** tabs.
4. **Compare:** Side-by-side comparison of any two distinct branch IDs (including cross-cluster pairs), `Swap` & `Clear` buttons, dual radar, channel net profits, and aligned `Branch A − Branch B` deltas (`pp` for rates).
