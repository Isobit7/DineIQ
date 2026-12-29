"""Centralized application settings and navigation metadata for DineIQ."""

from __future__ import annotations

APP_NAME: str = "DineIQ"
APP_TITLE: str = "DineIQ — Restaurant Growth Intelligence"
APP_TAGLINE: str = "Discover Patterns. Measure Potential. Drive Growth."
APP_VERSION: str = "1.0.0"

DEFAULT_CURRENCY: str = "NZD"
DEFAULT_PORT: int = 8501

# Pagination defaults on the Dashboard restaurant list
DEFAULT_PAGE_SIZE: int = 6
PAGE_SIZE_OPTIONS: tuple[int, ...] = (6, 50)

# Navigation identifiers mapped to plain-English sidebar labels
NAV_PAGES: tuple[str, ...] = ("Overview", "Clusters", "Scorecard", "Compare")
NAV_LABELS: dict[str, str] = {
    "Overview": "Dashboard",
    "Clusters": "Restaurant groups",
    "Scorecard": "Restaurant details",
    "Compare": "Compare",
}

DEFAULT_LOG_LEVEL: str = "INFO"
DEFAULT_PAGE_SUBTITLE_REGION: str = "Auckland"
