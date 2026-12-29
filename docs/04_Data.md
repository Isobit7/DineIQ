# 04 · Data contract and KPI dictionary

## Source audit before modeling

All 30 names below come from the brief. Inspect actual headers and sample values. Save explicit mappings for aliases. Stop the affected build on missing required columns, ambiguous units or conflicting mappings. Preserve extra columns for audit only.

| Fields | Expected meaning and checks |
|---|---|
| RestaurantID, RestaurantName | Preserve leading zeros. Reject blank ID. Display ID if name is missing. |
| CuisineType, Segment, Subregion | Trim whitespace, log category merges, use Unknown for blanks. |
| GrowthFactor, AOV, MonthlyOrders | Positive multiplier, positive order value and nonnegative integer volume. Confirm multiplier vs percentage. |
| InStoreOrdersCount, UberEatsOrdersCount, DoorDashOrdersCount, SelfDeliveryOrdersCount | Nonnegative integers summing exactly to MonthlyOrders. |
| InStoreRevenue, UberEatsRevenue, DoorDashRevenue, SelfDeliveryRevenue | Nonnegative amounts in one confirmed currency and period. Investigate refunds separately. |
| COGSRate, OPEXRate, CommissionRate | Fractions in [0,1] after verified conversion. Combined costs may exceed revenue. |
| DeliveryRadiusKM, DeliveryCostOrder, SD_DeliveryTotalCost | Nonnegative distance and costs. Check total against self-delivery count times unit cost. |
| InStoreNetProfit, UberEatsNetProfit, DoorDashNetProfit, SelfDeliveryNetProfit | Signed amounts. Preserve losses. Reconcile before interpreting. |
| InStoreShare, UE_share, DD_share, SD_share | First uses all orders. Last three use delivery orders per brief. Verify against counts. Flag alternative denominators. |

Detect units per column from formatting, documentation and reconciliation. Never divide isolated rows by 100 just because a value exceeds one. Check the stated source ranges as warnings. Confirm currency before using NZD. Log nulls, extremes, impossible values and row numbers. Never remove valid outliers to improve model metrics.

**Grain** — Expect one branch per snapshot. Log and collapse exact duplicates. Quarantine conflicting duplicates for the same key. If dates exist, inspect coverage, choose the latest confirmed complete common month and document absent branches. Keep prior months separately. Never combine different months as peers. If coverage cannot be verified, defer period-dependent analysis.

**Reconciliation** — For channel revenue R, expected profit is R × (1 − COGSRate − OPEXRate), less R × CommissionRate for either platform, or less SD_DeliveryTotalCost for self-delivery. Check total revenue against AOV × orders. Proposed monetary tolerance is max(0.02, 0.005 × absolute expected amount). Share tolerance is 0.005 absolute. Flag mismatches and inspect rounding or accounting definitions. Quarantine unresolved material financial conflicts. Recompute shares from verified counts and retain original share discrepancies as warnings.

Missing essential numeric inputs, invalid counts, zero orders or zero total revenue exclude a row from the scored cohort. Report these separately, including inactive branches. Allow missing delivery-only shares when delivery count is zero. No silent zero filling. If a mandatory scoring metric is unavailable across the dataset, block scoring pending a documented policy revision.

## Derived quantities

Let N be monthly orders, U and D the two platform counts, S self-delivery orders, T = U + D + S, R total revenue and P total net profit across four channels. Store ratios as fractions. Any undefined division returns null.

| Metric | Definition | Interpretation |
|---|---|---|
| Scale | N × GrowthFactor | Demand adjusted by the supplied multiplier |
| Growth rate | GrowthFactor − 1 | Supplied growth signal |
| Margin | P / R | Net profit per revenue unit |
| Cost burden | COGSRate + OPEXRate | Lower means more room before channel expenses |
| Aggregator dependence | (U + D) / T | Platform share of deliveries, undefined for T = 0 |
| Platform exposure | (U + D) / N | Platform share of the whole business |
| Headroom proxy | T / max(DeliveryRadiusKM, 1) | Delivery demand per km of reach. Check capacity before expansion. |
| Revenue quality proxy | AOV × margin | Estimated profit per average order |
| Portfolio margin | Sum P / sum R | Revenue-weighted result for visible branches |

A snapshot cannot establish cost stability or margin consistency. Display cost burden and revenue quality as proxies. If consecutive months exist, separately report within-branch standard deviations of burden and margin over at least three comparable months with observation counts. Demand per km does not measure unmet demand, geographic area or spare capacity.
