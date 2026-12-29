"""Shared numeric and currency display formatting helpers (eliminates view duplication)."""

from __future__ import annotations

import math


def format_compact(val: float | None, currency: str = "NZD") -> str:
    """Format monetary values compactly (e.g., 77.74M, 67.8K, NZD 1,234.00)."""
    if val is None or not math.isfinite(float(val)):
        return "N/A"
    fval = float(val)
    sign = "-" if fval < 0 else ""
    av = abs(fval)
    if av >= 1_000_000:
        return f"{sign}{av / 1_000_000:.2f}M"
    if av >= 10_000:
        return f"{sign}{av / 1_000:.1f}K"
    return f"{sign}{currency} {av:,.2f}"


def format_compact_with_currency(val: float | None, currency: str = "NZD") -> str:
    """Format monetary values compactly while always displaying the currency prefix."""
    if val is None or not math.isfinite(float(val)):
        return "N/A"
    fval = float(val)
    sign = "-" if fval < 0 else ""
    av = abs(fval)
    if av >= 1_000_000:
        return f"{sign}{currency} {av / 1_000_000:.2f}M"
    if av >= 10_000:
        return f"{sign}{currency} {av / 1_000:.1f}K"
    return f"{sign}{currency} {av:,.0f}"
