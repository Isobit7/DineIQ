"""Shared pure-Python display constants and palette tokens (free of Streamlit/UI imports)."""

from __future__ import annotations

# Brand & status palette (shared by charts, theme CSS tokens, and badges)
PRIMARY_COLOR: str = "#FF513F"
PRIMARY_HOVER_COLOR: str = "#E94332"
SIDEBAR_BG_COLOR: str = "#19191D"
CANVAS_BG_COLOR: str = "#F4F5F7"
SURFACE_COLOR: str = "#FFFFFF"
TEXT_PRIMARY_COLOR: str = "#151518"
TEXT_SECONDARY_COLOR: str = "#55565C"
BORDER_COLOR: str = "#DFE1E5"
ICON_BG_COLOR: str = "#FFE9E7"
ICON_FG_COLOR: str = "#AC3027"
POSITIVE_COLOR: str = "#16804B"
NEGATIVE_COLOR: str = "#C93636"
CHARCOAL_COLOR: str = "#1E1E22"
BLUE_COLOR: str = "#596FC0"
AMBER_COLOR: str = "#B67415"

# Shared owner-friendly labels (stored model/export codes remain unchanged)
COMPONENT_LABELS: dict[str, str] = {
    "growth": "Demand and orders",
    "cost": "Cost Control",
    "quality": "Profit per order",
    "balance": "Order mix",
    "logistics": "Delivery Potential",
}

COMPONENT_HINTS: dict[str, str] = {
    "growth": "Regional demand trend & monthly order volume",
    "cost": "How well food & operating costs stay under control",
    "quality": "Net profit earned on each order after costs",
    "balance": "Healthy mix across in-store, own delivery & apps",
    "logistics": "Delivery orders per kilometre of reach",
}

ACTION_LABELS: dict[str, str] = {
    "REVIEW_EXPANSION": "Consider expanding",
    "OPTIMIZE": "Improve operations",
    "REBALANCE": "Adjust sales channels",
    "HOLD": "Stabilize first",
    "INSUFFICIENT_DATA": "More data needed",
}

ACTION_HINTS: dict[str, str] = {
    "REVIEW_EXPANSION": "Profitable and well-positioned to pilot careful growth.",
    "OPTIMIZE": "Healthy base; trim costs or boost order value to lift profit.",
    "REBALANCE": "Heavy app reliance or unprofitable delivery channel is squeezing profit.",
    "HOLD": "Fix losses, high costs, or regional decline before expanding.",
    "INSUFFICIENT_DATA": "Required financial fields are missing to make a recommendation.",
}


def action_name(code: object) -> str:
    """Map an internal recommendation code to a plain-English label."""
    return ACTION_LABELS.get(str(code), "More data needed")


METRICS: dict[str, str] = {
    "Growth Potential Index (GPI)": "Growth Score",
    "Growth Rate (GrowthFactor − 1)": "Regional Growth Factor",
    "Scale (Orders × GrowthFactor)": "Growth-Adjusted Orders",
    "Cost Burden (COGS + OPEX)": "Food & Operating Costs",
    "COGS Rate": "Food Costs Rate",
    "OPEX Rate": "Operating Expenses Rate",
    "Commission Rate": "Delivery App Commission",
    "Platform Exposure (All Orders)": "App Share of All Orders",
    "Aggregator Dependence (Delivery)": "Delivery App Dependency",
    "In-Store Order Share (All Orders)": "In-Store Order Share",
    "Self-Delivery Order Share (All Orders)": "Self-Delivery Order Share",
    "Headroom Proxy (Del / eff. km)": "Deliveries per Effective km",
    "Revenue Quality Proxy (NZD)": "Profit per order (NZD)",
    "Delivery Radius (km)": "Delivery Radius (km)",
    "Self-Delivery Cost / Order (NZD)": "Self-Delivery Cost / Order (NZD)",
    "Component: Cost Resilience": "Score · Cost Control",
    "Component: Revenue Quality": "Score · Profit per order",
    "Component: Growth & Demand": "Score · Demand and orders",
    "Component: Channel Balance": "Score · Order mix",
    "Component: Logistics Scalability": "Score · Delivery demand",
}

TERMINOLOGY_GLOSSARY: list[tuple[str, str]] = [
    ("Growth Potential Index (GPI)", "Growth Score"),
    ("Aggregator Dependence", "Delivery App Dependency"),
    ("Platform Exposure", "App Share of All Orders"),
    ("Cost Resilience", "Cost Control"),
    ("Revenue Quality", "Profit per order"),
    ("Channel Balance", "Order mix"),
    ("Logistics Scalability", "Delivery Potential"),
    ("Restaurant Archetypes / Clusters", "Restaurant Groups"),
    ("Strategic Classification", "Recommended Action"),
    ("COGS", "Food Costs"),
    ("OPEX", "Operating Expenses"),
    ("AOV", "Average Order Value"),
    ("Cohort", "Comparison Group"),
    ("GPI Contribution", "Score Contribution"),
    ("Sensitivity Analysis", "Effect of Changing Score Weights"),
]
