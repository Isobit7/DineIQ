# 06 · Acceptance tests

## Worked example from fictional_branch.csv

Demo Kitchen has 1,000 orders. Of 600 deliveries, 500 go through platforms. Platform dependence is 83.33% of deliveries, while exposure is 50% of all orders. Rebalancing uses the latter. Its four channel profits sum to 8,700 on revenue of 40,000, giving 21.75% margin. The self-delivery calculation is 4,000 × 0.35 − 300 = 1,100.

Expect scale 1,040, growth 4%, cost burden 65%, headroom 60 deliveries per km, quality 8.70 and balance 93.3333. Preserve ID 0001. This single row tests accounting only. It must not generate a real cohort score.

## Test matrix

| Test | Input or action | Expected behaviour |
|---|---|---|
| T01 / R1 | Change MonthlyOrders to 999 | Exclude with count mismatch and source row |
| T02 / R1 | Duplicate the row, then separately test conflicting IDs | Log identical duplicate once. Quarantine conflicting records. |
| T03 / R1 | All orders in store with consistent financials | Delivery dependence null, exposure zero, no divide-by-zero error |
| T04 / R2 | Two rows with revenue 100 and 900 and profit 50 and 90 | Portfolio margin 14%, branch median margin 30% |
| T05 / R3 | Nine eligible branches or constant features | Explain unavailable groups. Never force five labels. |
| T06 / R3 | Repeat the same complete input and seed | Same partitions up to label permutation, same scores and recorded transforms |
| T07 / R4 | Inject components 90, 80, 85, 60, 70 in order | Points 27, 20, 17, 9, 7 sum to 80 |
| T08 / R7 | GPI 80, margin 10%, growth 1%, exposure 20% | REVIEW_EXPANSION. At 79.999 choose OPTIMIZE. |
| T09 / R7 | GPI 90, margin 8%, exposure 60%, growth 1% | REBALANCE. Changing margin to zero overrides to HOLD. |
| T10 / R5–6 | Choose two groups, compare, swap, filter one away, reset | Correct IDs, reversed differences, cleared invalid selection and stable reference scores |
| T11 / R5–6 | Empty selection result or duplicated display names | Reset available. IDs distinguish branches. No stale charts. |
| T12 / R8 | Compare manifest, dashboard, export and both reports | Same run, denominator, currency and rounding for matching scope |
| T13 / R4 | Ten equal values for a ranked feature | All receive 50 on that feature |
| T14 / R8 | Interrupt a rebuild or corrupt a checksum | Reject incomplete run and identify last verified run |
| T15 / R1 | Input rate 30 in a documented percent column | Convert to 0.30 once. Ambiguous mixed units trigger review. |

Use approximate numerical assertions with absolute tolerance 0.0001 for the worked example. Test the action function with injected scores independently of rank calculation. Add synthetic multi-branch integration tests with ties, losses, no delivery and repeated names. Keep synthetic files out of production builds.
