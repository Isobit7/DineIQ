"""Centralized filesystem paths for DineIQ (relative to repository root)."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR: Path = Path(__file__).resolve().parents[1]

CONFIG_DIR: Path = ROOT_DIR / "config"
POLICY_FILE: Path = ROOT_DIR / "policy.json"
COLUMN_MAPPING_FILE: Path = CONFIG_DIR / "column_mapping.json"

DATA_DIR: Path = ROOT_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
DEMO_DATA_DIR: Path = DATA_DIR / "demo"
DEMO_FIXTURE_FILE: Path = DEMO_DATA_DIR / "synthetic_restaurants_demo.csv"
FICTIONAL_BRANCH_FILE: Path = ROOT_DIR / "fictional_branch.csv"

ARTIFACTS_DIR: Path = ROOT_DIR / "artifacts"
CURRENT_RUN_POINTER_NAME: str = "current_run.json"
CURRENT_RUN_FILE: Path = ARTIFACTS_DIR / CURRENT_RUN_POINTER_NAME
RUNS_DIR: Path = ARTIFACTS_DIR / "runs"

ASSETS_DIR: Path = ROOT_DIR / "assets"
BRANDING_DIR: Path = ASSETS_DIR / "branding"
FAVICON_FILE: Path = BRANDING_DIR / "favicon.png"
SIDEBAR_ICON_FILE: Path = BRANDING_DIR / "dineiq_icon.svg"
CUISINE_IMAGES_DIR: Path = ASSETS_DIR / "images" / "cuisines"
STYLES_DIR: Path = ASSETS_DIR / "styles"

REPORTS_DIR: Path = ROOT_DIR / "reports"
NOTEBOOKS_DIR: Path = ROOT_DIR / "notebooks"
LOGS_DIR: Path = ROOT_DIR / "logs"
