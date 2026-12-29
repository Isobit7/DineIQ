# DineIQ — Data Dictionary (30 Canonical Fields + Source Aliases + Derived KPIs)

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
