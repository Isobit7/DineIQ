# Executive Summary — Restaurant Growth Potential & Strategic Classification

**Unified Mentor · SkyCity Auckland Restaurants & Bars | Run:** `real_f6171c0062ed` | **Policy:** `v1.0-proposed`

## Scope & Decision Supported

This executive brief summarizes aggregate hospitality portfolio performance, operational risk concentrations, and policy findings produced by **DineIQ** from **1,696 validated restaurant records** (`0` excluded, `0` missing values). It supports regional prioritization of operational efficiency, channel-cost review, and growth due diligence **without disclosing sensitive branch-level financials**.

- **Currency & period:** `NZD` (unconfirmed — inferred from Auckland context, verify against source) · `Snapshot (period unconfirmed)`.
- **Generalizability:** Applies strictly to this supplied portfolio snapshot; do not generalize to all Auckland hospitality businesses.

## Three Measured Portfolio Findings (with Denominators)

1. **Profitability Concentrated Away from Full-Service:** Across **1,696 branches** handling **2,019,134 monthly orders**, revenue-weighted portfolio margin is **10.12%** (`NZD 7,866,306.13` profit on `NZD 77,739,306.80` revenue). Overall, **408 of 1,696 (24.1%)** operate at a net loss — concentrated heavily in **Full-service (`n=452`, median margin `-6.0%`, median OPEX `50.1%`)**.
2. **Third-Party Aggregator Commission Pressure:** Both **Uber Eats and DoorDash are unprofitable at 538 of 1,696 branches (31.7%)**, whereas **0 branches lose money on in-store orders** and **90 lose money on self-delivery**. **122 branches** triggered priority `REBALANCE` under approved rules (`platform exposure ≥ 60%` alongside weak margins or negative platform profit).
3. **Regional Growth Override Impact (`HOLD` Rule):** Under approved `policy.json`, **713 branches (42.0%)** receive `HOLD`, including **all 410 CBD branches (100%)** due to a uniform regional `GrowthFactor = 0.99` — even though **299 CBD branches are profitable** and **250 earn ≥ 10% margin**. Requiring branch-level margin evidence alongside regional decline reduces `HOLD` to **463 (27.3%)**, reclassifying **250 profitable CBD branches** (`249 → OPTIMIZE`, `1 → REBALANCE`).

## Regional Comparison (Aggregate Only)

| Subregion | Branches (n) | Monthly Orders | Portfolio Margin | Median Margin | Med. Plat. Exp. | Median GPI |
|---|---|---|---|---|---|---|
| West Auckland | 462 | 552,503 | 10.5% | 13.8% | 64.8% | 58.07 |
| South Auckland | 441 | 529,249 | 10.2% | 13.3% | 65.2% | 62.23 |
| North Shore | 383 | 463,406 | 10.1% | 13.5% | 63.8% | 53.90 |
| CBD | 410 | 473,976 | 9.5% | 13.4% | 64.8% | 49.60 |

![Channel Revenue vs Net Profit and Platform Exposure vs Margin](fig_eda_channels_exposure.png)

## Two Feasible Actions & Follow-Up Indicators

1. **Prioritize Aggregator Channel Economics & Full-Service Cost Audits:** Focus direct support on high-OPEX Full-service operators (`n=452`) and the `538` branches losing margin on third-party delivery orders by benchmarking self-delivery unit economics against platform commissions. *Follow-up indicators:* net profit per delivery order, platform exposure share of all orders, and cost burden (`COGS + OPEX`).
2. **Review Regional `HOLD` Governance Rule & Require Multi-Month Evidence:** Consider revising the `HOLD` threshold (proposed policy `v1.1`) so regional macro headwinds do not automatically mask profitable CBD operators, and verify at least three consecutive comparable months before committing expansion capital to the `95` `REVIEW_EXPANSION` candidates. *Follow-up indicators:* multi-month margin stability and incremental net profit on pilot reviews.

## Key Limitations

Single cross-sectional snapshot (no time-series); `GrowthFactor` is assigned per subregion rather than per branch; `DeliveryCostPerOrder` is linearly tied to `DeliveryRadiusKM`; source `InStoreShare` used `TotalDeliveryOrders` as denominator (recomputed cleanly); currency and reporting period require source confirmation; readiness scores are relative indicators rather than forecasts.
