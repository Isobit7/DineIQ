# DineIQ — Data Quality & Validation Report

**Run ID:** `real_f6171c0062ed` | **Mode:** `REAL` | **Source:** `SkyCity Auckland Restaurants & Bars.csv`

## Accounting Reconciliation

| Check | Count |
|---|---:|
| Raw input rows | 1,696 |
| Accepted eligible rows | 1,696 |
| Quarantined / excluded rows | 0 |
| Exact duplicates collapsed | 0 |
| **Balanced (`raw == accepted + excluded + collapsed`)** | **`True`** |

## Key Audit Findings
- **Column alias mappings:** `{
  "RestaurantID": "RestaurantID",
  "RestaurantName": "RestaurantName",
  "CuisineType": "CuisineType",
  "Segment": "Segment",
  "Subregion": "Subregion",
  "GrowthFactor": "GrowthFactor",
  "AOV": "AOV",
  "MonthlyOrders": "MonthlyOrders",
  "InStoreOrdersCount": "InStoreOrders",
  "UberEatsOrdersCount": "UberEatsOrders",
  "DoorDashOrdersCount": "DoorDashOrders",
  "SelfDeliveryOrdersCount": "SelfDeliveryOrders",
  "InStoreRevenue": "InStoreRevenue",
  "UberEatsRevenue": "UberEatsRevenue",
  "DoorDashRevenue": "DoorDashRevenue",
  "SelfDeliveryRevenue": "SelfDeliveryRevenue",
  "COGSRate": "COGSRate",
  "OPEXRate": "OPEXRate",
  "CommissionRate": "CommissionRate",
  "DeliveryRadiusKM": "DeliveryRadiusKM",
  "DeliveryCostOrder": "DeliveryCostPerOrder",
  "SD_DeliveryTotalCost": "SD_DeliveryTotalCost",
  "InStoreNetProfit": "InStoreNetProfit",
  "UberEatsNetProfit": "UberEatsNetProfit",
  "DoorDashNetProfit": "DoorDashNetProfit",
  "SelfDeliveryNetProfit": "SelfDeliveryNetProfit",
  "InStoreShare": "InStoreShare",
  "UE_share": "UE_share",
  "DD_share": "DD_share",
  "SD_share": "SD_share"
}`
- **Source `InStoreShare` denominator difference:** `1,582` rows detected using `InStoreOrders / TotalDeliveryOrders`. Preserved raw values as `source_InStoreShare` and recomputed canonical `InStoreShare = InStoreOrders / MonthlyOrders`.
- **Deterministic relationships:** `{
  "unique_restaurant_ids": 1696,
  "unique_restaurant_names": 256,
  "rows_sharing_duplicate_name": 1686,
  "top_repeated_names": {
    "Lotus Eatery": 18,
    "Lotus House": 18,
    "Spice Bistro": 16,
    "Classic Burgers Tavern": 16,
    "Golden Bistro": 15
  },
  "growth_factor_determined_by_subregion": true,
  "growth_factor_by_subregion": {
    "CBD": [
      0.99
    ],
    "North Shore": [
      1.03
    ],
    "South Auckland": [
      1.05
    ],
    "West Auckland": [
      1.04
    ]
  },
  "delivery_cost_radius_corr": 0.9999983,
  "delivery_cost_radius_slope": 0.294974,
  "delivery_cost_radius_intercept": 0.002828,
  "delivery_cost_radius_max_abs_resid": 0.002725,
  "unique_radius_count": 16,
  "unique_radius_cost_pairs": 16,
  "delivery_shares_fixed_within_cuisine": true,
  "delivery_shares_max_cuisine_spread": 0.002336
}`
- **Warnings:** `[
  "Detected 1582 row(s) where source InStoreShare used TotalDeliveryOrders as denominator (InStoreOrders / TotalDeliveryOrders) rather than MonthlyOrders. Preserved as 'source_InStoreShare' and recomputed canonical InStoreShare = InStoreOrders / MonthlyOrders; no valid rows rejected.",
  "Detected 1582 raw share mismatch(es) beyond tolerance 0.005; canonical shares recomputed from verified order counts and flagged."
]`

## Unit Detection Audit (Rate & Share Columns)
| Column | Conversion | Valid n | Ambiguous | Min | Max |
|---|---|---|---|---|---|
| COGSRate | fraction_as_is | 1696 | False | 0.200368717927486 | 0.399825813563075 |
| OPEXRate | fraction_as_is | 1696 | False | 0.200301467615645 | 0.549688297254033 |
| CommissionRate | fraction_as_is | 1696 | False | 0.27 | 0.33 |
| InStoreShare | fraction_as_is | 1696 | False | 0.03 | 0.55 |
| UE_share | fraction_as_is | 1696 | False | 0.35 | 0.6 |
| DD_share | fraction_as_is | 1696 | False | 0.2 | 0.3 |
| SD_share | fraction_as_is | 1696 | False | 0.15 | 0.45 |

## Raw Missingness Across 30 Canonical Columns
| Column | Null / Blank Count |
|---|---|
| RestaurantID | 0 |
| RestaurantName | 0 |
| CuisineType | 0 |
| Segment | 0 |
| Subregion | 0 |
| GrowthFactor | 0 |
| AOV | 0 |
| MonthlyOrders | 0 |
| InStoreOrdersCount | 0 |
| UberEatsOrdersCount | 0 |
| DoorDashOrdersCount | 0 |
| SelfDeliveryOrdersCount | 0 |
| InStoreRevenue | 0 |
| UberEatsRevenue | 0 |
| DoorDashRevenue | 0 |
| SelfDeliveryRevenue | 0 |
| COGSRate | 0 |
| OPEXRate | 0 |
| CommissionRate | 0 |
| DeliveryRadiusKM | 0 |
| DeliveryCostOrder | 0 |
| SD_DeliveryTotalCost | 0 |
| InStoreNetProfit | 0 |
| UberEatsNetProfit | 0 |
| DoorDashNetProfit | 0 |
| SelfDeliveryNetProfit | 0 |
| InStoreShare | 0 |
| UE_share | 0 |
| DD_share | 0 |
| SD_share | 0 |

## IQR Outlier Counts (Reported Only — Never Deleted)
`{
  "orders": 0,
  "total_revenue": 1,
  "total_profit": 9,
  "margin": 0,
  "growth_rate": 410,
  "AOV": 0,
  "cost_burden": 0
}`
