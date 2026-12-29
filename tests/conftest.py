"""Shared fixtures for DineIQ pytest suite."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.analytics.policy import load_policy
from src.data.ingest import load, load_mapping

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo_root() -> Path:
    return ROOT


@pytest.fixture
def policy() -> dict:
    return load_policy(ROOT / "policy.json")


@pytest.fixture
def mapping() -> dict:
    return load_mapping(ROOT / "config" / "column_mapping.json")


@pytest.fixture
def fictional_raw(mapping: dict) -> pd.DataFrame:
    df, _ = load(ROOT / "fictional_branch.csv", mapping=mapping)
    return df


@pytest.fixture
def demo_raw(mapping: dict) -> pd.DataFrame:
    path = ROOT / "data" / "demo" / "synthetic_restaurants_demo.csv"
    if not path.is_file():
        from scripts.generate_demo_fixture import generate

        generate(path)
    df, _ = load(path, mapping=mapping)
    return df
