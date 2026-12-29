# 03 · System architecture

Use one Python repository with a batch analysis command and a read-only Streamlit app. The batch job fits models once per validated snapshot. A dashboard interaction only queries the selected run. This keeps comparisons consistent and avoids training on every click.

```mermaid
flowchart TD
 A[Source file] --> B[Schema and reconciliation]
 B --> C[Audit and rejected rows]
 B --> D[Validated snapshot]
 D --> E[Business KPIs]
 E --> F[Transforms and PCA]
 F --> G[Candidate models and profiles]
 E --> H[Reference ranks and GPI]
 H --> I[Priority rules]
 G --> J[Join by branch ID]
 I --> J
 J --> K[Verified run directory]
 K --> L[Streamlit views]
 K --> M[Paper and summary tables]
```

## Proposed interfaces

| Location | Responsibility and return value |
|---|---|
| src/ingest.py | load(path, mapping) returns raw frame and fingerprint. Support CSV and XLSX with explicit sheet selection. |
| src/validate.py | audit(frame, policy) returns canonical snapshot, rejected records and reason counts. |
| src/features.py | derive(snapshot) returns one keyed row of KPIs per branch. Preserve source columns. |
| src/models.py | fit_groups(features, policy) returns PCA coordinates, loadings, labels, candidate metrics and fitted preprocessing metadata. |
| src/scoring.py | score(features, reference, policy) returns normalized components, contributions and GPI. Save the reference distributions. |
| src/strategy.py | recommend(row, policy) returns action code, trigger, numeric evidence and next measure. |
| src/build.py | Orchestrate, enforce one-to-one joins, verify output counts and publish a complete run. |
| app.py and views/ | Read validated artifacts with pandas, render Plotly and Streamlit widgets. Cache by run ID. |
| tests/ and reports/ | Automated checks, reproducible report tables and submission documents. |

## Persistence and failure handling

Compute run ID from the source SHA-256, mapping, policy, code version and dependency lock. Write under artifacts/runs/<run_id>/ in a staging folder. Include manifest.json, audit.json, exclusions.csv, restaurants.csv, profiles.csv, candidates.csv, loadings.csv and reference.json. Manifest records units, cohort period, row counts, feature order, seed, file checksums and build time.

Check schemas, hashes and ID sets before atomically switching the current-run pointer. A failed rebuild leaves the previous complete run available with a visible stale-run warning. Never mix artifacts across builds. The app needs no executable model deserialization. Rebuild to handle new input.

## Output contract

restaurants.csv includes RestaurantID as text, RestaurantName, Subregion, CuisineType, Segment, period when known, orders, total_revenue, total_profit, margin, growth_rate, scale, cost_burden, agg_all, agg_delivery, headroom_proxy, quality_proxy, pc1, pc2, cluster_id, cluster_label, five named component scores and corresponding weighted points, gpi, action_code, reason, next_measure, flags, run_id and mode. Use empty cells for undefined metrics and documented reason codes. Export the filtered subset with stable headers and escaped spreadsheet formula prefixes in untrusted text fields.
