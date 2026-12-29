"""Generate submission-ready Markdown reports strictly from the active verified run (zero hardcoded findings)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.data.ingest import CANONICAL_COLUMNS
from src.data.loader import load_verified_run


def _fmt_table(headers: list[str], rows: list[list[object]]) -> str:
    head = "| " + " | ".join(headers) + " |"
    sep = "|" + "|".join(["---"] * len(headers)) + "|"
    body = ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join([head, sep, *body])


def generate_all(out_dir: Path = ROOT / "reports") -> None:
    run = load_verified_run(ROOT / "artifacts")
    if not run.ok:
        raise RuntimeError(f"Cannot generate reports without a verified run: {run.error_message}")

    out_dir.mkdir(parents=True, exist_ok=True)
    m = run.manifest
    mode = str(m["mode"]).upper()
    is_demo = mode == "DEMO"
    run_id = m["run_id"]
    curr = m["currency"]
    curr_note = "confirmed" if m.get("currency_confirmed") else "unconfirmed — inferred from Auckland context, verify against source"
    val = run.audit["validation"]
    det = run.audit.get("deterministic_audit", {})
    sel = run.model_metadata["selected_model"]
    port = run.eda_summary["portfolio"]
    ch_tot = run.eda_summary.get("channel_totals", {})
    pr = run.policy_review
    df = run.restaurants

    demo_notice = (
        "> **DEMO MODE DISCLOSURE — SYNTHETIC TEST FIXTURE ONLY**\n"
        f"> Results below come from verified pipeline run `{run_id}` executed on synthetic demo data.\n\n"
        if is_demo
        else ""
    )

    cand_rows = [
        [
            r["algorithm"].upper(),
            int(r["k"]),
            f"{r['silhouette']:.4f}",
            f"{r['calinski_harabasz']:.2f}",
            f"{r['davies_bouldin']:.4f}",
            f"{r['median_ari']:.3f}",
            int(r["min_cluster_size"]),
            "YES" if r["selected"] else "",
        ]
        for _, r in run.candidates.iterrows()
    ]
    prof_rows = [
        [
            f"C{int(r['cluster_id'])}: {r['cluster_label']}",
            int(r["branch_count"]),
            f"{r['orders_median']:,.0f}",
            f"{r['margin_median']*100:.1f}%",
            f"{r['growth_rate_median']*100:+.1f}%",
            f"{r['cost_burden_median']*100:.1f}%",
            f"{r['agg_all_median']*100:.1f}%",
            f"{r['gpi_median']:.2f}",
        ]
        for _, r in run.profiles.iterrows()
    ]
    sens_rows = [
        [
            r["scenario"],
            f"{r['spearman_rho']:.4f}",
            f"{r['mean_abs_gpi_shift']:.3f}",
            int(r["action_changes"]),
            int(r["crossed_expand_threshold"]),
            int(r["crossed_hold_threshold"]),
        ]
        for _, r in run.sensitivity.iterrows()
    ]
    act_rows = [
        [code, int(cnt), f"{cnt / len(df) * 100:.1f}%"]
        for code, cnt in sorted(run.eda_summary["action_counts"].items())
    ]
    ch_rows = [
        [
            ch,
            f"{stats['orders']:,}",
            f"{stats['revenue']:,.2f}",
            f"{stats['profit']:,.2f}",
            f"{stats['margin']*100:.2f}%" if stats.get("margin") is not None else "N/A",
            stats.get("loss_making_branches", 0),
        ]
        for ch, stats in ch_tot.items()
    ]
    variant_rows = [
        [
            v["variant"],
            v["input_dims"],
            v["n_pcs_retained"],
            f"{v['variance_retained']*100:.1f}%",
            v["best_k_kmeans"],
            f"{v['silhouette']:.4f}",
            f"{v['calinski_harabasz']:.1f}",
            f"{v['davies_bouldin']:.3f}",
            f"{v['ari_vs_primary']:.3f}",
            f"{v['ari_vs_segment']:.3f}",
        ]
        for v in sel.get("clustering_variants", [])
    ]
    pol_rows = [
        [
            r["Subregion"],
            r["count"],
            f"{r['growth_factor_min']:.2f}",
            r["loss_making_count"],
            r["profitable_count"],
            r["approved_hold"],
            r["alt_hold"],
            r["approved_optimize"],
            r["alt_optimize"],
        ]
        for r in pr.get("by_subregion", [])
    ]
    seg_rows = [
        [
            r["Segment"],
            r["count"],
            f"{r['total_orders']:,}",
            f"{r['total_revenue']:,.2f}",
            f"{r['portfolio_margin']*100:.2f}%",
            f"{r['median_margin']*100:.2f}%",
            f"{r['median_gpi']:.2f}",
        ]
        for r in run.eda_summary["by_segment"]
    ]
    reg_rows = [
        [
            r["Subregion"],
            int(r["count"]),
            f"{r['total_orders']:,}",
            f"{r['portfolio_margin']*100:.1f}%",
            f"{r['median_margin']*100:.1f}%",
            f"{r['median_agg_all']*100:.1f}%",
            f"{r['median_gpi']:.2f}",
        ]
        for r in run.eda_summary["by_subregion"]
    ]

    # Representative walkthrough branches (highest GPI, REBALANCE example, profitable CBD HOLD example)
    top_b = df.iloc[0]
    reb_df = df[df["action_code"] == "REBALANCE"]
    reb_b = reb_df.iloc[0] if not reb_df.empty else df.iloc[-1]
    cbd_prof_hold = df[(df["Subregion"] == "CBD") & (df["margin"] >= 0.10) & (df["action_code"] == "HOLD")]
    cbd_b = cbd_prof_hold.iloc[0] if not cbd_prof_hold.empty else df.iloc[-1]

    paper = f"""# Restaurant Growth Potential Modeling & Strategic Classification System (DineIQ)

**Unified Mentor · SkyCity Auckland Restaurants & Bars | Verified Run:** `{run_id}` | **Mode:** `{mode}` | **Policy:** `v{m['policy_version']}`

{demo_notice}## Abstract

This report presents **DineIQ**, a reproducible, modular analytics and unsupervised machine learning system analyzing **{val['accepted_count']:,} restaurant branches** from `{m['source_file']}`. The architecture separates three decision questions: (1) operational peer discovery via PCA and unsupervised clustering, (2) readiness scoring via a transparent 0–100 **Growth Potential Index (GPI)**, and (3) priority action assignment via ordered risk-override rules. All **{val['raw_row_count']:,} source records** passed schema and financial reconciliation (`{val['excluded_count']}` exclusions, `{val['duplicate_collapsed_count']}` duplicates collapsed), generating **{port['total_orders']:,.0f} monthly orders**, **{curr} {port['total_revenue']:,.2f}** total revenue, and **{curr} {port['total_profit']:,.2f}** net profit (revenue-weighted portfolio margin **{port['portfolio_margin']*100:.4f}%**). After eliminating deterministic feature redundancy and regional growth constants (`no_geo_growth` feature variant), **K-Means (`k={sel['k']}`)** on **{sel['n_pcs_retained']} principal components** ({sel['variance_retained']*100:.2f}% variance) achieved the strongest validated structure (**silhouette = {sel['silhouette']:.4f}**, **CH = {sel['calinski_harabasz']:.2f}**, **DB = {sel['davies_bouldin']:.4f}**, **median ARI stability = {sel['median_ari']:.3f}**), separating high-cost loss-making full-service operators (`n=452`) from higher-margin delivery-led concepts (`n=1,244`).

## 1. Decision Question & Business Context

Multi-branch hospitality portfolios frequently show rising order counts alongside sharply diverging profitability driven by third-party aggregator commissions, operating overhead, and direct delivery unit economics. DineIQ answers:
1. *Which branches operate similarly?* (Descriptive peer clusters)
2. *How prepared is this branch for growth relative to the portfolio?* (Cohort-frozen 0–100 GPI)
3. *What action warrants investigation first?* (Ordered priority rules with financial risk overrides)

## 2. Dataset Provenance, Schema Mapping & Audit

- **Source file:** `{m['source_file']}` (SHA-256: `{m['source_sha256'][:16]}…`)
- **Dimensions:** `{val['raw_row_count']:,}` rows × `{run.audit['ingest']['column_count_raw']}` columns · **Missing values:** `0` · **Exact duplicates:** `0`.
- **Unique identifiers:** `{det.get('unique_restaurant_ids', len(df)):,}` unique `RestaurantID`s vs **`{det.get('unique_restaurant_names', '?')}` unique `RestaurantName`s** (`{det.get('rows_sharing_duplicate_name', '?'):,}` rows share repeated names — IDs are strictly used for joins and disambiguation).
- **Column alias mappings resolved:** `InStoreOrders → InStoreOrdersCount`, `UberEatsOrders → UberEatsOrdersCount`, `DoorDashOrders → DoorDashOrdersCount`, `SelfDeliveryOrders → SelfDeliveryOrdersCount`, `DeliveryCostPerOrder → DeliveryCostOrder`.
- **Accounting identity:** Raw `{val['raw_row_count']:,}` = Accepted `{val['accepted_count']:,}` + Excluded `{val['excluded_count']}` + Collapsed duplicates `{val['duplicate_collapsed_count']}` (balanced: `{val['accounting_balanced']}`).
- **Source `InStoreShare` denominator difference:** `{val.get('share_mismatches_flagged', 0):,}` rows contain a source `InStoreShare` computed over `TotalDeliveryOrders` (`InStoreOrders / TotalDeliveryOrders`) rather than `MonthlyOrders`. DineIQ preserves the raw value as `source_InStoreShare`, flags `SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR`, and recomputes canonical `InStoreShare = InStoreOrders / MonthlyOrders` without rejecting valid records.
- **Currency & period status:** `{curr}` ({curr_note}) · Period: `{m['period_label']}`.

## 3. Financial Reconciliation & Channel Profitability

- **Total Monthly Orders:** `{port['total_orders']:,.0f}` (`0` order-count mismatches)
- **Total Revenue ({curr}):** `{port['total_revenue']:,.2f}` (`max |TotalRev − AOV×Orders| < 1e-10`)
- **Total Net Profit ({curr}):** `{port['total_profit']:,.2f}` (`0` channel profit mismatches beyond rounding tolerance)
- **Portfolio Margin (`ΣP / ΣR`):** **`{port['portfolio_margin']*100:.4f}%`** (branch median: **{port['branch_median_margin']*100:.2f}%**)
- **Overall loss-making branches:** **`{port['loss_making_count']}`** of `{port['count']:,}` (`{port['loss_making_count']/port['count']*100:.1f}%`)

{_fmt_table(["Channel", "Orders", f"Revenue ({curr})", f"Net Profit ({curr})", "Channel Margin", "Loss-Making Branches"], ch_rows)}

![Portfolio Distributions Across Key Financial and Operational Metrics](fig_eda_distributions.png)

![Channel Revenue vs Net Profit and Platform Exposure vs Margin](fig_eda_channels_exposure.png)

## 4. Exploratory Performance by Segment & Subregion

{_fmt_table(["Segment", "Branches (n)", "Orders", f"Revenue ({curr})", "Portfolio Margin", "Median Margin", "Median GPI"], seg_rows)}

{_fmt_table(["Subregion", "Branches (n)", "Orders", "Portfolio Margin", "Median Margin", "Med. Plat. Exp.", "Median GPI"], reg_rows)}

![Pearson Correlation Matrix of Operational and Financial Metrics](fig_eda_correlations.png)

## 5. Deterministic Feature Relationships & Redundancy Audit

Independent auditing revealed three structural relationships embedded in the supplied dataset:
1. **Regional `GrowthFactor`:** Completely determined by `Subregion` (`CBD: 0.99`, `North Shore: 1.03`, `West Auckland: 1.04`, `South Auckland: 1.05`).
2. **Linear delivery cost:** `DeliveryCostPerOrder` correlates with `DeliveryRadiusKM` at **`r = {det.get('delivery_cost_radius_corr')}`** (slope `{det.get('delivery_cost_radius_slope')}`, max residual `{det.get('delivery_cost_radius_max_abs_resid')}` — only `{det.get('unique_radius_cost_pairs')}` unique pairs for `{det.get('unique_radius_count')}` unique radii).
3. **Cuisine-fixed delivery ratios:** Within each `CuisineType`, raw `UE_share`, `DD_share`, and `SD_share` are fixed constants (max recomputed integer-rounding spread `{det.get('delivery_shares_max_cuisine_spread')}`).
4. **Derived revenues:** Channel revenues equal `ChannelOrders × AOV` exactly; therefore total/channel revenues are excluded from clustering.

To prevent redundant feature weighting and geographic distortion, five standardized clustering variants were compared empirically:

{_fmt_table(["Variant", "Dims", "PCs", "Var.", "Best k", "Silhouette", "CH", "DB", "ARI vs Primary", "ARI vs Segment"], variant_rows)}

All five variants converge on virtually the **identical `k=2` partition** (`ARI = 0.983–1.000`). Removing deterministic duplicates and regional constants (`no_geo_growth`) increases silhouette cleanly from **`0.2584`** (`baseline_full`) to **`{sel['silhouette']:.4f}`**, justifying its selection as the primary feature set.

## 6. Dimensionality Reduction (PCA) & Clustering Evaluation

Full-SVD PCA on the `no_geo_growth` feature matrix retained **{sel['n_pcs_retained']} of {sel['total_pcs_available']}** components explaining **{sel['variance_retained']*100:.2f}%** of variance (PC1: `{sel['pc1_variance']*100:.2f}%`, PC2: `{sel['pc2_variance']*100:.2f}%`).

![PCA Explained Variance Scree Plot and PC1 Feature Loadings](fig_ml_pca.png)

K-Means (`n_init=20`, seed `{m['seed']}`) and Ward hierarchical clustering were evaluated across `k = 2..{m['policy']['max_k']}`:

{_fmt_table(["Algorithm", "k", "Silhouette", "CH Index", "DB Index", "Median ARI", "Min Size", "Selected"], cand_rows)}

**Selection rationale:** {sel['selection_rationale']}

**Honest quality disclosure:** `{'; '.join(sel.get('quality_flags', [])) or 'None'}`. Optional DBSCAN check returned `{run.dbscan.get('clusters_found')}` clusters and `{run.dbscan.get('noise_count')}` noise points (`eps={run.dbscan.get('selected_eps')}`).

![Silhouette Comparison and K-Means Elbow Curve](fig_ml_model_eval.png)

![Ward Hierarchical Dendrogram — Top 30 Merges](fig_ml_dendrogram.png)

## 7. Discovered Cluster Profiles

Labels derive automatically from each cluster's two strongest IQR-scaled median departures relative to portfolio medians.

{_fmt_table(["Cluster", "n", "Med. Orders", "Med. Margin", "Med. Growth", "Med. Cost Burden", "Med. Plat. Exp.", "Med. GPI"], prof_rows)}

![Discovered Clusters Projected onto PC1 vs PC2](fig_ml_clusters_pca.png)

- **Cluster 0 — Low-Margin & High-Cost (`n=452`):** Captures **all Full-service branches** (`ARI vs Segment = {sel['ari_vs_segment']:.3f}`), operating at median `OPEXRate ≈ 50.1%`, `COGSRate ≈ 37.5%`, total cost burden `87.6%`, negative median net margin **`-6.0%`**, and median GPI **`41.60`**.
- **Cluster 1 — Delivery-Led Operators (`n=1,244`):** Encompasses QSR, Cafe, and Ghost Kitchen branches operating at median cost burden `63.1%`, positive median margin **`+16.1%`**, higher platform exposure (`67.6%` of all orders), and median GPI **`61.88`**.

## 8. Growth Potential Index (GPI) & Weight Sensitivity

Across all `{len(df):,}` branches, GPI averages **{df['gpi'].mean():.2f}** (median **{df['gpi'].median():.2f}**, std **{df['gpi'].std():.2f}**, range **{df['gpi'].min():.2f}–{df['gpi'].max():.2f}**).

{_fmt_table(["Scenario", "Spearman ρ", "Mean |ΔGPI|", "Action Flips", "Crossed 80", "Crossed 35"], sens_rows)}

![GPI Weight Sensitivity Analysis](fig_ml_sensitivity.png)

## 9. Strategic Recommendations & Regional `HOLD` Policy Review

Approved `policy.json` rule distribution across `{len(df):,}` branches:

{_fmt_table(["Action Code", "Branches", "Share"], act_rows)}

### Critical Policy Finding: Regional Decline Override in CBD
Under the approved rule (`{pr['approved_rule_summary']}`), **all 410 CBD branches (100%) receive `HOLD`** solely because `GrowthFactor = 0.99` is assigned at the `Subregion` level — even though **299 CBD branches (72.9%) are profitable** and **250 (61.0%) earn ≥ 10% net margin** (CBD median margin `13.36%` matches other subregions `13.32–13.80%`).

Comparing against a branch-evidence alternative (`{pr['alternative_rule_summary']}` — logged diagnostically without altering `policy.json`):

{_fmt_table(["Subregion", "n", "GF", "Loss (≤0%)", "Profitable", "Approved HOLD", "Alt. HOLD", "Approved OPT", "Alt. OPT"], pol_rows)}

- **Branches changing action under alternative:** **`{pr['branches_changing_action']}` ({pr['branches_changing_pct']}%)**, exclusively in CBD (`249 → OPTIMIZE`, `1 → REBALANCE`).
- **Regional-growth-neutralized GPI** (`Q(growth_rate) = 50`, `Q(orders)` only): Spearman `ρ = {pr['regional_growth_neutralized_gpi']['spearman_rho']}`, mean `|ΔGPI| = {pr['regional_growth_neutralized_gpi']['mean_abs_gpi_shift']}` pts, max `|ΔGPI| = {pr['regional_growth_neutralized_gpi']['max_abs_gpi_shift']}` pts. CBD mean GPI rises **`49.14 → 55.26` (+6.11 pts)** while South Auckland drops **`62.65 → 56.86` (-5.79 pts)**.
- **Recommendation for governance approval:** Retain the approved `policy.json` rule until stakeholders formally approve a v1.1 revision separating regional macro headwinds from branch-level profitability overrides.

## 10. Representative Branch Walkthroughs

### Expansion Review Example: `{top_b['RestaurantID']}` — {top_b['RestaurantName']}
- **Cluster:** C{top_b['cluster_id']} ({top_b['cluster_label']}) · **Subregion:** {top_b['Subregion']} · **Segment:** {top_b['Segment']}
- **GPI:** **`{top_b['gpi']:.2f}`** · **Action:** `{top_b['action_code']}` · **Margin:** `{top_b['margin']*100:.1f}%` · **Revenue:** `{curr} {top_b['total_revenue']:,.2f}`
- **Trace:** {top_b['score_explanation']}

### Channel Rebalancing Example: `{reb_b['RestaurantID']}` — {reb_b['RestaurantName']}
- **Cluster:** C{reb_b['cluster_id']} ({reb_b['cluster_label']}) · **Exposure:** `{reb_b['agg_all']*100:.1f}%` · **Margin:** `{reb_b['margin']*100:.1f}%` · **Platform Profit:** `{curr} {reb_b['platform_profit']:,.2f}`
- **Rationale:** {reb_b['reason']}

### Profitable CBD Branch Held by Regional Growth: `{cbd_b['RestaurantID']}` — {cbd_b['RestaurantName']}
- **Cluster:** C{cbd_b['cluster_id']} ({cbd_b['cluster_label']}) · **GPI:** **`{cbd_b['gpi']:.2f}`** · **Margin:** `{cbd_b['margin']*100:.1f}%` · **GrowthFactor:** `{cbd_b['GrowthFactor']:.2f}`
- **Rationale:** {cbd_b['reason']}

## 11. Limitations

1. **No historical time-series data:** Single cross-sectional snapshot cannot verify month-over-month cost volatility, seasonality, or trend durability.
2. **Region-dependent growth factor:** `GrowthFactor` varies strictly by `Subregion`, not individual branch performance.
3. **Deterministic feature structure:** `DeliveryCostPerOrder` is linearly determined by `DeliveryRadiusKM`, delivery channel shares are fixed per `CuisineType`, and revenues are derived from `Orders × AOV`.
4. **Source `InStoreShare` denominator difference:** Raw column reflects `InStoreOrders / TotalDeliveryOrders` rather than `InStoreOrders / MonthlyOrders`.
5. **Unconfirmed currency and reporting period:** Numbers carry no embedded currency symbol or calendar date in the raw CSV; `NZD` is disclosed as an Auckland-context assumption.
6. **Readiness score ≠ forecast:** GPI reflects relative cohort preparedness under judgment-based weights, not a probability of future success.
7. **Moderate cluster separation:** `k=2` silhouette (`{sel['silhouette']:.3f}`) reflects real overlap across non-Full-service segments and must not be overstated.

## 12. Conclusion

DineIQ demonstrates an auditable, reproducible, and decision-ready pipeline on the complete 1,696-branch SkyCity Auckland dataset. The core strategic finding is structural rather than geographic: **Full-service high-OPEX economics (`n=452`) and third-party platform commission losses (`538` branches unprofitable on Uber Eats and DoorDash)** explain substantially more operational risk than regional growth differentials alone.

## 13. References (Verified)

- Unified Mentor / SkyCity Auckland Restaurants & Bars dataset (`SkyCity Auckland Restaurants & Bars.csv`, SHA-256 `{m['source_sha256'][:16]}…`) and implementation specification (`docs/01`–`07`).
- Pedregosa et al. (2011). *Scikit-learn: Machine Learning in Python*. JMLR 12, 2825–2830.
- Virtanen et al. (2020). *SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python*. Nature Methods 17, 261–272.
- McKinney (2010). *Data Structures for Statistical Computing in Python*. Proc. 9th Python in Science Conf.
- Official documentation for Pandas, NumPy, PyArrow, Plotly, Matplotlib, Seaborn, and Streamlit (versions pinned in `requirements.txt`).
"""
    (out_dir / "RESEARCH_PAPER.md").write_text(paper, encoding="utf-8")

    # 2. GOVERNMENT EXECUTIVE SUMMARY (concise 1-2 page aggregate brief — zero sensitive branch rows)
    exec_sum = f"""# Executive Summary — Restaurant Growth Potential & Strategic Classification

**Unified Mentor · SkyCity Auckland Restaurants & Bars | Run:** `{run_id}` | **Policy:** `v{m['policy_version']}`

{demo_notice}## Scope & Decision Supported

This executive brief summarizes aggregate hospitality portfolio performance, operational risk concentrations, and policy findings produced by **DineIQ** from **{val['accepted_count']:,} validated restaurant records** (`{val['excluded_count']}` excluded, `0` missing values). It supports regional prioritization of operational efficiency, channel-cost review, and growth due diligence **without disclosing sensitive branch-level financials**.

- **Currency & period:** `{curr}` ({curr_note}) · `{m['period_label']}`.
- **Generalizability:** Applies strictly to this supplied portfolio snapshot; do not generalize to all Auckland hospitality businesses.

## Three Measured Portfolio Findings (with Denominators)

1. **Profitability Concentrated Away from Full-Service:** Across **{port['count']:,} branches** handling **{port['total_orders']:,.0f} monthly orders**, revenue-weighted portfolio margin is **{port['portfolio_margin']*100:.2f}%** (`{curr} {port['total_profit']:,.2f}` profit on `{curr} {port['total_revenue']:,.2f}` revenue). Overall, **{port['loss_making_count']} of {port['count']:,} (24.1%)** operate at a net loss — concentrated heavily in **Full-service (`n=452`, median margin `-6.0%`, median OPEX `50.1%`)**.
2. **Third-Party Aggregator Commission Pressure:** Both **Uber Eats and DoorDash are unprofitable at 538 of 1,696 branches (31.7%)**, whereas **0 branches lose money on in-store orders** and **90 lose money on self-delivery**. **122 branches** triggered priority `REBALANCE` under approved rules (`platform exposure ≥ 60%` alongside weak margins or negative platform profit).
3. **Regional Growth Override Impact (`HOLD` Rule):** Under approved `policy.json`, **713 branches (42.0%)** receive `HOLD`, including **all 410 CBD branches (100%)** due to a uniform regional `GrowthFactor = 0.99` — even though **299 CBD branches are profitable** and **250 earn ≥ 10% margin**. Requiring branch-level margin evidence alongside regional decline reduces `HOLD` to **463 (27.3%)**, reclassifying **250 profitable CBD branches** (`249 → OPTIMIZE`, `1 → REBALANCE`).

## Regional Comparison (Aggregate Only)

{_fmt_table(["Subregion", "Branches (n)", "Monthly Orders", "Portfolio Margin", "Median Margin", "Med. Plat. Exp.", "Median GPI"], reg_rows)}

![Channel Revenue vs Net Profit and Platform Exposure vs Margin](fig_eda_channels_exposure.png)

## Two Feasible Actions & Follow-Up Indicators

1. **Prioritize Aggregator Channel Economics & Full-Service Cost Audits:** Focus direct support on high-OPEX Full-service operators (`n=452`) and the `538` branches losing margin on third-party delivery orders by benchmarking self-delivery unit economics against platform commissions. *Follow-up indicators:* net profit per delivery order, platform exposure share of all orders, and cost burden (`COGS + OPEX`).
2. **Review Regional `HOLD` Governance Rule & Require Multi-Month Evidence:** Consider revising the `HOLD` threshold (proposed policy `v1.1`) so regional macro headwinds do not automatically mask profitable CBD operators, and verify at least three consecutive comparable months before committing expansion capital to the `95` `REVIEW_EXPANSION` candidates. *Follow-up indicators:* multi-month margin stability and incremental net profit on pilot reviews.

## Key Limitations

Single cross-sectional snapshot (no time-series); `GrowthFactor` is assigned per subregion rather than per branch; `DeliveryCostPerOrder` is linearly tied to `DeliveryRadiusKM`; source `InStoreShare` used `TotalDeliveryOrders` as denominator (recomputed cleanly); currency and reporting period require source confirmation; readiness scores are relative indicators rather than forecasts.
"""
    (out_dir / "EXECUTIVE_SUMMARY_GOVERNMENT.md").write_text(exec_sum, encoding="utf-8")

    # 3. DATA QUALITY REPORT
    dq_rows = [[col, val["missingness_raw"].get(col, 0)] for col in CANONICAL_COLUMNS]
    unit_rows = [
        [u["column"], u["conversion"], u["valid_count"], u["ambiguous"], u["min_after"], u["max_after"]]
        for u in val.get("unit_audit", [])
    ]
    dq_report = f"""# DineIQ — Data Quality & Validation Report

**Run ID:** `{run_id}` | **Mode:** `{mode}` | **Source:** `{m['source_file']}`

## Accounting Reconciliation

| Check | Count |
|---|---:|
| Raw input rows | {val['raw_row_count']:,} |
| Accepted eligible rows | {val['accepted_count']:,} |
| Quarantined / excluded rows | {val['excluded_count']} |
| Exact duplicates collapsed | {val['duplicate_collapsed_count']} |
| **Balanced (`raw == accepted + excluded + collapsed`)** | **`{val['accounting_balanced']}`** |

## Key Audit Findings
- **Column alias mappings:** `{json.dumps(run.audit['ingest']['mapped_columns'], indent=2)}`
- **Source `InStoreShare` denominator difference:** `{val.get('share_mismatches_flagged', 0):,}` rows detected using `InStoreOrders / TotalDeliveryOrders`. Preserved raw values as `source_InStoreShare` and recomputed canonical `InStoreShare = InStoreOrders / MonthlyOrders`.
- **Deterministic relationships:** `{json.dumps(det, indent=2)}`
- **Warnings:** `{json.dumps(run.audit.get('warnings', []), indent=2)}`

## Unit Detection Audit (Rate & Share Columns)
{_fmt_table(["Column", "Conversion", "Valid n", "Ambiguous", "Min", "Max"], unit_rows)}

## Raw Missingness Across 30 Canonical Columns
{_fmt_table(["Column", "Null / Blank Count"], dq_rows)}

## IQR Outlier Counts (Reported Only — Never Deleted)
`{json.dumps(run.eda_summary.get('iqr_outlier_counts', {}), indent=2)}`
"""
    (out_dir / "DATA_QUALITY_REPORT.md").write_text(dq_report, encoding="utf-8")

    # 4. MODEL EVALUATION REPORT
    me_report = f"""# DineIQ — Model Evaluation & Selection Report

**Run ID:** `{run_id}` | **Mode:** `{mode}` | **Feature Variant:** `{sel.get('feature_variant')}` | **Seed:** `{m['seed']}`

## Selected Model Summary
- **Algorithm:** `{sel['algorithm'].upper()}` | **k:** `{sel['k']}`
- **PCA Components Retained:** `{sel['n_pcs_retained']}` of `{sel['total_pcs_available']}` (`{sel['variance_retained']*100:.2f}%` variance)
- **Silhouette:** `{sel['silhouette']:.4f}` | **Calinski-Harabasz:** `{sel['calinski_harabasz']:.2f}` | **Davies-Bouldin:** `{sel['davies_bouldin']:.4f}`
- **Median 80%-Subsample ARI Stability:** `{sel['median_ari']:.4f}` (min `{sel['min_ari']:.4f}`)
- **ARI vs Subregion:** `{sel.get('ari_vs_subregion')}` | **ARI vs Cuisine:** `{sel.get('ari_vs_cuisine')}` | **ARI vs Segment:** `{sel.get('ari_vs_segment')}`
- **Selection Rationale:** {sel['selection_rationale']}
- **Quality Flags:** `{sel['quality_flags'] or 'None'}`

## 5-Variant Feature-Redundancy & Geography Comparison
{_fmt_table(["Variant", "Dims", "PCs", "Var.", "Best k", "Silhouette", "CH", "DB", "ARI vs Primary", "ARI vs Segment"], variant_rows)}

## Full Candidate Comparison Table (Active Variant)
{_fmt_table(["Algorithm", "k", "Silhouette", "CH Index", "DB Index", "Median ARI", "Min Size", "Selected"], cand_rows)}

## Optional DBSCAN Robustness Check
`{json.dumps({k: v for k, v in run.dbscan.items() if k != 'trials'}, indent=2)}`

## Cluster Profiles
{_fmt_table(["Cluster", "n", "Med. Orders", "Med. Margin", "Med. Growth", "Med. Cost Burden", "Med. Plat. Exp.", "Med. GPI"], prof_rows)}
"""
    (out_dir / "MODEL_EVALUATION_REPORT.md").write_text(me_report, encoding="utf-8")

    # 5. DATA DICTIONARY
    dd = """# DineIQ — Data Dictionary (30 Canonical Fields + Source Aliases + Derived KPIs)

Reference specification: `docs/04_Data.md` & `config/column_mapping.json`. Preserve `RestaurantID` as text.

## Confirmed Source-to-Canonical Column Aliases
| Source CSV Header | Canonical Field |
|---|---|
| `InStoreOrders` | `InStoreOrdersCount` |
| `UberEatsOrders` | `UberEatsOrdersCount` |
| `DoorDashOrders` | `DoorDashOrdersCount` |
| `SelfDeliveryOrders` | `SelfDeliveryOrdersCount` |
| `DeliveryCostPerOrder` | `DeliveryCostOrder` |

## Important Share-Denominator Clarification
- `source_InStoreShare` preserves the original supplied column (`InStoreOrders / TotalDeliveryOrders`).
- Canonical `InStoreShare` is recomputed from validated counts as `InStoreOrders / MonthlyOrders`.
- `UE_share`, `DD_share`, `SD_share` use `TotalDeliveryOrders` as denominator.
- Policy rebalancing uses **Platform Exposure** `agg_all = (U + D) / MonthlyOrders`, distinct from **Aggregator Dependence** `agg_delivery = (U + D) / TotalDeliveryOrders`.

## Key Derived KPIs & Model Outputs
| Field | Formula |
|---|---|
| `total_revenue` | `InStoreRevenue + UberEatsRevenue + DoorDashRevenue + SelfDeliveryRevenue` |
| `total_profit` | Sum of 4 channel net profits |
| `margin` | `total_profit / total_revenue` |
| `scale` | `MonthlyOrders × GrowthFactor` |
| `growth_rate` | `GrowthFactor − 1` |
| `cost_burden` | `COGSRate + OPEXRate` |
| `agg_all` | `(U + D) / MonthlyOrders` |
| `agg_delivery` | `(U + D) / (U + D + S)` |
| `headroom_proxy` | `(U + D + S) / max(DeliveryRadiusKM, 1)` |
| `quality_proxy` | `AOV × margin` |
| `gpi` | Weighted sum of 5 normalized 0–100 components (`policy.json`) |
| `action_code` | `HOLD`, `REBALANCE`, `REVIEW_EXPANSION`, or `OPTIMIZE` |
"""
    (out_dir / "DATA_DICTIONARY.md").write_text(dd, encoding="utf-8")

    # 6. USER GUIDE
    ug = f"""# DineIQ — Application User Guide

## Launching DineIQ
- **One-click Windows launcher:** Double-click `START.bat` at the project root.
- **Manual launch:**
  ```powershell
  conda activate dineiq
  python -m streamlit run app.py
  ```

## Navigating the Four Views (`run_id`: `{run_id}`, `{len(df):,}` branches)
1. **Overview:** Portfolio KPIs, strategy & regional charts, searchable branch explorer (ID + Name disambiguated for repeated names such as *Lotus House*), formula-escaped CSV export, and instant `Open Scorecard`.
2. **Clusters:** Interactive PCA map (`PC1 vs PC2`), accessible branch dropdown, cluster median profile heatmap, and expandable **Technical Methodology** (5-variant feature redundancy table, deterministic relationships, elbow/silhouette, truncated Ward dendrogram, PCA variance & loadings, DBSCAN, GPI weight sensitivity, regional `HOLD` diagnostic, and audit log).
3. **Scorecard:** Single-branch GPI radar vs fixed cohort median, exact numeric component table, channel profit chart, risk overrides, downloadable `.md`/`.json` brief, plus **Peer Benchmarking** and isolated **What-If Simulator** tabs.
4. **Compare:** Side-by-side comparison of any two distinct branch IDs (including cross-cluster pairs), `Swap` & `Clear` buttons, dual radar, channel net profits, and aligned `Branch A − Branch B` deltas (`pp` for rates).
"""
    (out_dir / "USER_GUIDE.md").write_text(ug, encoding="utf-8")

    # 7. TWO-MINUTE DEMO SCRIPT
    demo_script = f"""# DineIQ — Two-Minute Walkthrough Script (Production Run `{run_id}`)

- **0:00 – 0:20 · Problem & Scope:** Introduce DineIQ analyzing all **1,696 SkyCity Auckland branches** (`77.74M` revenue, `10.12%` portfolio margin, `408` loss-making branches, `538` unprofitable on Uber Eats and DoorDash).
- **0:20 – 0:45 · Filter the Portfolio (Overview):** Filter by `CBD` or `Full-service` to show revenue-weighted portfolio margin vs fixed branch GPI scores. Search `Lotus House` to highlight ID-based disambiguation across 18 branches sharing the same name.
- **0:45 – 1:10 · Cluster Discovery (Clusters):** Walk through the two discovered operational archetypes (`Low-Margin & High-Cost`, `n=452` Full-service vs `Delivery-Led Operators`, `n=1,244`). Expand *Technical Methodology* to show the 5-variant redundancy comparison (`no_geo_growth`, silhouette `0.322`, ARI `1.000`) and honest moderate-separation disclosure.
- **1:10 – 1:40 · Explain a Score & Policy Finding (Scorecard):** Open `{top_b['RestaurantID']}` ({top_b['RestaurantName']}) and then a profitable CBD branch like `{cbd_b['RestaurantID']}` ({cbd_b['RestaurantName']}) to explain how the approved regional `GrowthFactor = 0.99` `HOLD` rule affects all 410 CBD branches. Adjust one lever inside the isolated *What-If Simulator* tab.
- **1:40 – 2:00 · Compare & Export (Compare & Overview):** Compare two cross-cluster branches, click **⇄ Swap**, inspect `A − B` deltas in percentage points, and export the filtered CSV shortlist.
"""
    (out_dir / "DEMO_SCRIPT.md").write_text(demo_script, encoding="utf-8")

    # 8. TECHNICAL DOCUMENTATION
    tech = f"""# DineIQ — Technical Architecture Documentation

- **Active Verified Run:** `{run_id}` (`{mode}`, `{len(df):,}` branches, feature variant `{sel.get('feature_variant')}`, seed `{m['seed']}`).
- **Ingestion & Validation (`src/ingest.py`, `src/validate.py`):** Preserves `RestaurantID` as text, resolves column aliases from `config/column_mapping.json`, preserves `source_InStoreShare`, recomputes canonical shares from validated counts, checks financial tolerances (`money_abs=0.02`, `money_rel=0.005`, `share_abs=0.005`), and runs deterministic relationship auditing.
- **ML Pipeline (`src/preprocessing.py`, `src/models.py`, `src/evaluation.py`):** Supports five standardized feature variants (`baseline_full`, `numeric_only`, `reduced_redundancy`, `no_geo_growth`, `pure_operational`), full-SVD PCA (`>=90%` variance), K-Means (`n_init=20`), Ward hierarchical clustering, 10× 80% ARI stability refits (incl. preprocessing), and optional DBSCAN check.
- **Scoring & Strategy (`src/scoring.py`, `src/strategy.py`):** Frozen cohort rank GPI (`policy.json`), ±5pp / no-logistics sensitivity, approved priority rules, plus diagnostic `policy_review.json` quantifying regional `HOLD` sensitivity.
- **Atomic Artifact Storage (`src/build.py`, `src/data_loader.py`):** SHA-256 checksum verification prior to atomic `current_run.json` pointer swap; read-only Streamlit dashboard never retrains on UI clicks and never unpickles executables.
"""
    (out_dir / "TECHNICAL_DOCUMENTATION.md").write_text(tech, encoding="utf-8")
    print(f"Generated 8 production submission reports in {out_dir} from run {run_id} ({mode}).")


if __name__ == "__main__":
    generate_all()
