# 05 · Modeling, scoring and action policy

## Discover groups

1. Profile distributions, missingness, skew, correlations, demand by region and cuisine, and profit by channel. Show sample sizes. Compare aggregate margin with branch median. Do not infer causation from associations.
2. Start with monthly orders, growth rate, AOV, in-store fraction, Uber Eats and DoorDash fractions of all orders, COGS, OPEX, commission rate, radius, self-delivery unit cost and net margin. The remaining order fraction is implied. Exclude identifiers, names, GPI and actions. Use channel revenues and total logistics cost in reconciliation, EDA and profiles. Check redundancy before adding those totals to clustering.
3. Apply log1p to nonnegative volume and skewed nonnegative money features with sample skew above 1. Preserve signed margins. Standardize numeric features, remove constants and one-hot encode cuisine, segment and subregion. Divide each categorical block by its square root of column count. Compare with a numeric-only run to check category dominance.
4. Fit full-SVD PCA on the eligible reference cohort. Retain the smallest number reaching 90% cumulative variance, with at least two if available. Plot the first two only. Report variance retained and largest absolute loadings with signs. Use business names for components only where supported.
5. For at least 10 eligible rows and two usable dimensions, try k from 2 through min(8, floor(n/3), distinct transformed rows). Fit K-Means with 20 initializations and seed 42 and Ward hierarchical clustering with Euclidean distance on the same retained PCs. Check memory before Ward. If infeasible report the limitation and evaluate both methods on the same documented sample for comparison.
6. Reject collapsed solutions and groups below three rows. Record silhouette and Calinski–Harabasz (higher preferred), Davies–Bouldin (lower), sizes and K-Means inertia. Inspect elbow and a labelled dendrogram. Check stability via adjusted Rand index on common IDs between the full solution and ten seeded 80% refits, including preprocessing. Record failures. Prefer highest silhouette, breaking differences within 0.02 by higher median stability then smaller k then K-Means. Flag weak or unstable separation. If no valid full solution exists show Unclassified and explain. Never invent full labels from a sample.
7. Profile groups with medians, quartiles and counts. Name each using the two strongest median departures from portfolio medians scaled by nonzero portfolio IQR. Review labels against actual numbers. Cluster IDs only apply within a run. Optional DBSCAN noise remains explicitly labelled.

## Compute readiness independently

Use all eligible reference branches before filtering. For n ≥ 10, define Q(x) = 100 × (average ascending rank of x − 1) / (n − 1). Ties receive their mean rank. A constant feature gives 50. Freeze the reference for the run. For smaller cohorts show raw KPIs and Insufficient data, suppress scores and automated actions.

| Component | Formula | Weight |
|---|---|---:|
| Growth | Mean of Q(growth rate) and Q(scale) | 30% |
| Cost | 100 − Q(cost burden) | 25% |
| Quality | Q(revenue quality proxy) | 20% |
| Balance | 100 × (1 − sum of squared all-order fractions across four channels) / 0.75 | 15% |
| Logistics | Q(headroom proxy) | 10% |

Multiply each component by its decimal weight and sum the five points. Reject nonfinite or out-of-range results beyond floating point tolerance. Apply rules before display rounding. A zero-delivery branch has a zero headroom proxy and undefined delivery dependence. Flag limited applicability. Balanced channels can penalize successful dine-in specialists. Show the segment comparison and this limitation.

## Select one priority action

First matching rule wins. Show additional risk flags separately. The brief lists optimize, rebalance and hold. Expansion review is a proposed fourth action requiring management judgment.

| Order | Condition | Action and follow-up |
|---|---|---|
| 1 | Margin ≤ 0, growth rate < 0 or GPI < 35 | HOLD. Stabilize and review the triggering metric next month. |
| 2 | Platform exposure ≥ 60% and either margin < 10% or combined platform profit ≤ 0 | REBALANCE. Compare direct fulfilment costs against platform commissions. Track profit per delivery. |
| 3 | GPI ≥ 80, growth rate > 0 and margin ≥ 10% | REVIEW_EXPANSION. Check staffing, capacity and local demand before a pilot. Track incremental profit. |
| 4 | All remaining eligible branches | OPTIMIZE. Investigate the largest weighted gap to 100. Break ties in table order. |

For OPTIMIZE map growth to repeat-order analysis, cost to ingredient and overhead review, quality to item profitability, balance to channel economics and logistics to route utilization. Track the respective raw driver. Include the actual value and threshold in each explanation.

## Challenge the policy

Shift each weight individually by ±5 percentage points and proportionally rescale the others to total one. Report rank correlation, action changes and branches crossing thresholds. Check results by segment and subregion. Use a no-logistics variant to expose proxy sensitivity. These weights encode judgment. A score of 80 does not imply an 80% success probability.
