"""Generate isolated, clearly labelled synthetic demo fixture (data/demo/synthetic_restaurants_demo.csv).

IMPORTANT: Never place output in data/raw/ and never present demo records as real findings.
All financial values strictly obey the reconciliation rules in docs/04_Data.md.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

HEADERS = [
    "RestaurantID",
    "RestaurantName",
    "CuisineType",
    "Segment",
    "Subregion",
    "GrowthFactor",
    "AOV",
    "MonthlyOrders",
    "InStoreOrdersCount",
    "UberEatsOrdersCount",
    "DoorDashOrdersCount",
    "SelfDeliveryOrdersCount",
    "InStoreRevenue",
    "UberEatsRevenue",
    "DoorDashRevenue",
    "SelfDeliveryRevenue",
    "COGSRate",
    "OPEXRate",
    "CommissionRate",
    "DeliveryRadiusKM",
    "DeliveryCostOrder",
    "SD_DeliveryTotalCost",
    "InStoreNetProfit",
    "UberEatsNetProfit",
    "DoorDashNetProfit",
    "SelfDeliveryNetProfit",
    "InStoreShare",
    "UE_share",
    "DD_share",
    "SD_share",
]


def _make_row(
    rid: str,
    name: str,
    cuisine: str,
    segment: str,
    subregion: str,
    gf: float,
    aov: float,
    orders: int,
    fracs: tuple[float, float, float, float],
    cogs: float,
    opex: float,
    comm: float,
    radius: float,
    sd_unit_cost: float,
) -> dict[str, object]:
    # Round input rates/prices BEFORE computing downstream revenues & profits for exact reconciliation
    gf = round(gf, 4)
    aov = round(aov, 2)
    cogs = round(cogs, 4)
    opex = round(opex, 4)
    comm = round(comm, 4)
    radius = round(radius, 2)
    sd_unit_cost = round(sd_unit_cost, 2)

    in_f, ue_f, dd_f, _ = fracs
    in_ord = int(round(orders * in_f))
    ue_ord = int(round(orders * ue_f))
    dd_ord = int(round(orders * dd_f))
    sd_ord = orders - in_ord - ue_ord - dd_ord
    if sd_ord < 0:
        in_ord += sd_ord
        sd_ord = 0

    in_rev = round(in_ord * aov, 2)
    ue_rev = round(ue_ord * aov, 2)
    dd_rev = round(dd_ord * aov, 2)
    sd_rev = round(sd_ord * aov, 2)
    sd_tot_cost = round(sd_ord * sd_unit_cost, 2)

    in_prof = round(in_rev * (1.0 - cogs - opex), 2)
    ue_prof = round(ue_rev * (1.0 - cogs - opex - comm), 2)
    dd_prof = round(dd_rev * (1.0 - cogs - opex - comm), 2)
    sd_prof = round(sd_rev * (1.0 - cogs - opex) - sd_tot_cost, 2)

    deliv_ord = ue_ord + dd_ord + sd_ord
    in_share = round(in_ord / orders, 10) if orders > 0 else ""
    ue_share = round(ue_ord / deliv_ord, 10) if deliv_ord > 0 else ""
    dd_share = round(dd_ord / deliv_ord, 10) if deliv_ord > 0 else ""
    sd_share = round(sd_ord / deliv_ord, 10) if deliv_ord > 0 else ""

    return {
        "RestaurantID": rid,
        "RestaurantName": name,
        "CuisineType": cuisine,
        "Segment": segment,
        "Subregion": subregion,
        "GrowthFactor": gf,
        "AOV": aov,
        "MonthlyOrders": orders,
        "InStoreOrdersCount": in_ord,
        "UberEatsOrdersCount": ue_ord,
        "DoorDashOrdersCount": dd_ord,
        "SelfDeliveryOrdersCount": sd_ord,
        "InStoreRevenue": in_rev,
        "UberEatsRevenue": ue_rev,
        "DoorDashRevenue": dd_rev,
        "SelfDeliveryRevenue": sd_rev,
        "COGSRate": cogs,
        "OPEXRate": opex,
        "CommissionRate": comm,
        "DeliveryRadiusKM": radius,
        "DeliveryCostOrder": sd_unit_cost,
        "SD_DeliveryTotalCost": sd_tot_cost,
        "InStoreNetProfit": in_prof,
        "UberEatsNetProfit": ue_prof,
        "DoorDashNetProfit": dd_prof,
        "SelfDeliveryNetProfit": sd_prof,
        "InStoreShare": in_share,
        "UE_share": ue_share,
        "DD_share": dd_share,
        "SD_share": sd_share,
    }


def generate(output_path: str | Path = "data/demo/synthetic_restaurants_demo.csv") -> Path:
    rng = np.random.default_rng(42)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    cuisines = ["Contemporary NZ", "Asian Fusion", "Pizza", "Seafood", "Burger", "Cafe", "Grill", "Bakery"]
    subregions = ["Demo Central", "Demo North", "Demo West", "Demo South", "Demo Waterfront"]
    rows: list[dict[str, object]] = []

    idx = 1

    def next_id() -> str:
        nonlocal idx
        rid = f"{idx:04d}"
        idx += 1
        return rid

    # Archetype A (14): Scalable Self-Delivery / High-Growth Efficient Leaders -> likely REVIEW_EXPANSION / OPTIMIZE
    for i in range(14):
        rows.append(
            _make_row(
                rid=next_id(),
                name=f"Demo Harbour Kitchen {i+1}",
                cuisine=str(rng.choice(["Contemporary NZ", "Pizza", "Asian Fusion", "Grill"])),
                segment=str(rng.choice(["Fast Casual", "QSR"])),
                subregion=str(rng.choice(["Demo Central", "Demo Waterfront", "Demo North"])),
                gf=float(rng.uniform(1.07, 1.18)),
                aov=float(rng.uniform(44, 66)),
                orders=int(rng.integers(1400, 2600)),
                fracs=(
                    float(rng.uniform(0.32, 0.44)),
                    float(rng.uniform(0.14, 0.22)),
                    float(rng.uniform(0.10, 0.16)),
                    0.0,
                ),
                cogs=float(rng.uniform(0.24, 0.30)),
                opex=float(rng.uniform(0.26, 0.33)),
                comm=float(rng.uniform(0.18, 0.23)),
                radius=float(rng.uniform(4.5, 8.0)),
                sd_unit_cost=float(rng.uniform(2.2, 3.8)),
            )
        )

    # Archetype B (14): Aggregator-Dependent Low-Margin -> triggers REBALANCE (exposure >= 60%, margin < 10% or plat loss)
    for i in range(14):
        rows.append(
            _make_row(
                rid=next_id(),
                name=f"Demo Express Eats {i+1}",
                cuisine=str(rng.choice(["Burger", "Pizza", "Asian Fusion"])),
                segment="QSR",
                subregion=str(rng.choice(["Demo West", "Demo South", "Demo Central"])),
                gf=float(rng.uniform(1.01, 1.10)),
                aov=float(rng.uniform(24, 34)),
                orders=int(rng.integers(900, 1900)),
                fracs=(
                    float(rng.uniform(0.16, 0.28)),
                    float(rng.uniform(0.36, 0.46)),
                    float(rng.uniform(0.26, 0.34)),
                    0.0,
                ),
                cogs=float(rng.uniform(0.33, 0.38)),
                opex=float(rng.uniform(0.33, 0.39)),
                comm=float(rng.uniform(0.26, 0.31)),
                radius=float(rng.uniform(8.0, 14.0)),
                sd_unit_cost=float(rng.uniform(5.0, 7.5)),
            )
        )

    # Archetype C (12): Stable Dine-In Specialists (including 3 zero-delivery branches!)
    for i in range(12):
        zero_del = i < 3
        fracs = (1.0, 0.0, 0.0, 0.0) if zero_del else (
            float(rng.uniform(0.76, 0.90)),
            float(rng.uniform(0.04, 0.12)),
            float(rng.uniform(0.02, 0.08)),
            0.0,
        )
        # Intentionally reuse one display name to verify ID disambiguation (T11)
        branch_name = "Demo Bistro Duplicate Name" if i in (0, 1) else f"Demo Bistro Table {i+1}"
        rows.append(
            _make_row(
                rid=next_id(),
                name=branch_name,
                cuisine=str(rng.choice(["Contemporary NZ", "Seafood", "Grill", "Cafe"])),
                segment=str(rng.choice(["Casual Dining", "Fine Dining"])),
                subregion=str(rng.choice(["Demo Waterfront", "Demo North", "Demo Central"])),
                gf=float(rng.uniform(1.00, 1.05)),
                aov=float(rng.uniform(58, 95)),
                orders=int(rng.integers(450, 980)),
                fracs=fracs,
                cogs=float(rng.uniform(0.27, 0.33)),
                opex=float(rng.uniform(0.31, 0.37)),
                comm=float(rng.uniform(0.22, 0.27)),
                radius=0.0 if zero_del else float(rng.uniform(3.0, 6.0)),
                sd_unit_cost=0.0 if zero_del else float(rng.uniform(3.0, 4.8)),
            )
        )

    # Archetype D (10): Balanced Mid-Market Operators -> OPTIMIZE
    for i in range(10):
        rows.append(
            _make_row(
                rid=next_id(),
                name=f"Demo Corner Cafe {i+1}",
                cuisine=str(rng.choice(cuisines)),
                segment=str(rng.choice(["Fast Casual", "Casual Dining", "Cafe"])),
                subregion=str(rng.choice(subregions)),
                gf=float(rng.uniform(1.01, 1.07)),
                aov=float(rng.uniform(30, 48)),
                orders=int(rng.integers(750, 1450)),
                fracs=(
                    float(rng.uniform(0.42, 0.56)),
                    float(rng.uniform(0.18, 0.26)),
                    float(rng.uniform(0.12, 0.20)),
                    0.0,
                ),
                cogs=float(rng.uniform(0.30, 0.35)),
                opex=float(rng.uniform(0.31, 0.36)),
                comm=float(rng.uniform(0.22, 0.27)),
                radius=float(rng.uniform(5.0, 9.5)),
                sd_unit_cost=float(rng.uniform(3.2, 5.2)),
            )
        )

    # Archetype E (10): Struggling / Declining / Loss-Making -> triggers HOLD (margin <= 0 or growth < 0)
    for i in range(10):
        is_loss = i < 6
        rows.append(
            _make_row(
                rid=next_id(),
                name=f"Demo Struggling Grill {i+1}",
                cuisine=str(rng.choice(["Burger", "Grill", "Bakery", "Seafood"])),
                segment=str(rng.choice(["QSR", "Casual Dining"])),
                subregion=str(rng.choice(["Demo South", "Demo West"])),
                gf=float(rng.uniform(0.88, 0.98)) if not is_loss else float(rng.uniform(0.92, 1.06)),
                aov=float(rng.uniform(22, 38)),
                orders=int(rng.integers(320, 760)),
                fracs=(
                    float(rng.uniform(0.28, 0.42)),
                    float(rng.uniform(0.28, 0.38)),
                    float(rng.uniform(0.18, 0.26)),
                    0.0,
                ),
                cogs=float(rng.uniform(0.39, 0.46)) if is_loss else float(rng.uniform(0.36, 0.41)),
                opex=float(rng.uniform(0.42, 0.49)) if is_loss else float(rng.uniform(0.37, 0.42)),
                comm=float(rng.uniform(0.27, 0.32)),
                radius=float(rng.uniform(10.0, 18.0)),
                sd_unit_cost=float(rng.uniform(6.0, 9.0)),
            )
        )

    # Add 4 explicit audit test records so exclusions & duplicates are showcased transparently:
    # 1) Exact duplicate of row 0001
    rows.append(dict(rows[0]))

    # 2) Conflicting duplicate ID 9001 (both rows must be quarantined)
    conf_a = _make_row(
        "9001", "Demo Conflict Branch", "Pizza", "QSR", "Demo Central",
        1.03, 35.0, 500, (0.5, 0.25, 0.15, 0.1), 0.30, 0.35, 0.25, 6.0, 3.0,
    )
    conf_b = dict(conf_a)
    conf_b["OPEXRate"] = 0.38
    conf_b["InStoreNetProfit"] = round(conf_b["InStoreRevenue"] * (1.0 - 0.30 - 0.38), 2)
    rows.append(conf_a)
    rows.append(conf_b)

    # 3) Order count mismatch ID 9002 (excluded)
    bad_cnt = _make_row(
        "9002", "Demo Bad Count", "Cafe", "Cafe", "Demo North",
        1.02, 20.0, 400, (0.5, 0.2, 0.2, 0.1), 0.30, 0.35, 0.25, 4.0, 2.5,
    )
    bad_cnt["MonthlyOrders"] = 399
    rows.append(bad_cnt)

    # 4) Inactive zero-order branch ID 9003 (excluded)
    zero_row = {h: 0 for h in HEADERS}
    zero_row.update(
        {
            "RestaurantID": "9003",
            "RestaurantName": "Demo Closed Branch",
            "CuisineType": "Bakery",
            "Segment": "Cafe",
            "Subregion": "Demo South",
            "GrowthFactor": 1.0,
            "AOV": 18.0,
            "InStoreShare": "",
            "UE_share": "",
            "DD_share": "",
            "SD_share": "",
        }
    )
    rows.append(zero_row)

    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADERS)
        writer.writeheader()
        writer.writerows(rows)

    return out


if __name__ == "__main__":
    p = generate()
    print(f"Wrote synthetic demo fixture to {p}")
