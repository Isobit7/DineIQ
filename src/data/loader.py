"""Read-only verified run loader for Streamlit dashboard, notebooks, and reports."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.ingest import compute_sha256

from config.paths import ARTIFACTS_DIR, CURRENT_RUN_POINTER_NAME

DEFAULT_ARTIFACTS_DIR = ARTIFACTS_DIR
CURRENT_RUN_POINTER = CURRENT_RUN_POINTER_NAME


@dataclass
class LoadedRun:
    """Validated read-only bundle of artifacts for one verified build run."""

    ok: bool
    run_id: str | None = None
    run_dir: Path | None = None
    manifest: dict[str, Any] = field(default_factory=dict)
    audit: dict[str, Any] = field(default_factory=dict)
    restaurants: pd.DataFrame = field(default_factory=pd.DataFrame)
    exclusions: pd.DataFrame = field(default_factory=pd.DataFrame)
    profiles: pd.DataFrame = field(default_factory=pd.DataFrame)
    candidates: pd.DataFrame = field(default_factory=pd.DataFrame)
    loadings: pd.DataFrame = field(default_factory=pd.DataFrame)
    pca_variance: pd.DataFrame = field(default_factory=pd.DataFrame)
    sensitivity: pd.DataFrame = field(default_factory=pd.DataFrame)
    reference: dict[str, Any] = field(default_factory=dict)
    model_metadata: dict[str, Any] = field(default_factory=dict)
    dendrogram: dict[str, Any] = field(default_factory=dict)
    dbscan: dict[str, Any] = field(default_factory=dict)
    eda_summary: dict[str, Any] = field(default_factory=dict)
    policy_review: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None
    stale_warning: str | None = None


def verify_run_directory(run_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
    """Verify manifest existence, schema, and SHA-256 checksums for every artifact file (T14)."""
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        return False, f"Missing manifest.json in {run_dir}.", {}

    try:
        with manifest_path.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    except Exception as exc:
        return False, f"Corrupted manifest.json: {exc}", {}

    required_manifest_keys = {"run_id", "mode", "files", "policy_version", "counts"}
    missing = required_manifest_keys - set(manifest.keys())
    if missing:
        return False, f"Incomplete manifest.json; missing keys: {sorted(missing)}.", {}

    file_hashes: dict[str, str] = manifest.get("files", {})
    if "restaurants.csv" not in file_hashes:
        return False, "manifest.json does not list restaurants.csv.", {}

    for rel_name, expected_sha in file_hashes.items():
        fp = run_dir / rel_name
        if not fp.is_file():
            return False, f"Missing artifact file '{rel_name}' listed in manifest.", {}
        actual_sha = compute_sha256(fp)
        if actual_sha != expected_sha:
            return (
                False,
                f"Checksum mismatch for '{rel_name}' (expected {expected_sha[:12]}..., got {actual_sha[:12]}...).",
                {},
            )

    return True, None, manifest


def _read_csv_safe(path: Path, preserve_id: bool = False) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    if preserve_id:
        df = pd.read_csv(path, dtype={"RestaurantID": str}, keep_default_na=True)
        if "RestaurantID" in df.columns:
            df["RestaurantID"] = df["RestaurantID"].astype(str)
        return df
    return pd.read_csv(path)


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_verified_run(
    artifacts_dir: str | Path = DEFAULT_ARTIFACTS_DIR,
    run_id: str | None = None,
) -> LoadedRun:
    """Load the active verified run pointed to by current_run.json (or an explicit run_id).

    Never silently falls back to demo data if missing or corrupted.
    """
    base = Path(artifacts_dir)
    pointer_path = base / CURRENT_RUN_POINTER
    stale_warning: str | None = None

    if run_id is None:
        if not pointer_path.is_file():
            return LoadedRun(
                ok=False,
                error_message=(
                    "No verified build run found (`artifacts/current_run.json` does not exist). "
                    "Run `python -m src.pipelines.build --input \"data/raw/<file>.csv\" --policy policy.json` "
                    "or explicitly build the demo fixture with `--mode demo`."
                ),
            )
        try:
            pointer = _read_json_safe(pointer_path)
            target_id = pointer.get("run_id")
            if pointer.get("last_build_failed"):
                stale_warning = (
                    f"Most recent rebuild failed ({pointer.get('last_build_error', 'unknown error')}); "
                    f"showing last verified run `{target_id}`."
                )
        except Exception as exc:
            return LoadedRun(ok=False, error_message=f"Failed reading current_run.json: {exc}")
    else:
        target_id = run_id

    if not target_id:
        return LoadedRun(ok=False, error_message="current_run.json does not specify a run_id.")

    run_dir = base / "runs" / str(target_id)
    if not run_dir.is_dir():
        return LoadedRun(ok=False, error_message=f"Run directory not found: {run_dir}")

    valid, err, manifest = verify_run_directory(run_dir)
    if not valid:
        return LoadedRun(ok=False, run_id=str(target_id), run_dir=run_dir, error_message=err)

    restaurants = pd.DataFrame()
    pq_path = run_dir / "restaurants.parquet"
    if pq_path.is_file():
        try:
            pq_df = pd.read_parquet(pq_path)
            if "RestaurantID" in pq_df.columns:
                pq_df["RestaurantID"] = pq_df["RestaurantID"].astype(str)
            restaurants = pq_df
        except Exception:
            restaurants = pd.DataFrame()
    if restaurants.empty:
        restaurants = _read_csv_safe(run_dir / "restaurants.csv", preserve_id=True)

    return LoadedRun(
        ok=True,
        run_id=str(manifest["run_id"]),
        run_dir=run_dir,
        manifest=manifest,
        audit=_read_json_safe(run_dir / "audit.json"),
        restaurants=restaurants,
        exclusions=_read_csv_safe(run_dir / "exclusions.csv", preserve_id=True),
        profiles=_read_csv_safe(run_dir / "profiles.csv"),
        candidates=_read_csv_safe(run_dir / "candidates.csv"),
        loadings=_read_csv_safe(run_dir / "loadings.csv"),
        pca_variance=_read_csv_safe(run_dir / "pca_variance.csv"),
        sensitivity=_read_csv_safe(run_dir / "sensitivity.csv"),
        reference=_read_json_safe(run_dir / "reference.json"),
        model_metadata=_read_json_safe(run_dir / "model_metadata.json"),
        dendrogram=_read_json_safe(run_dir / "dendrogram.json"),
        dbscan=_read_json_safe(run_dir / "dbscan.json"),
        eda_summary=_read_json_safe(run_dir / "eda_summary.json"),
        policy_review=_read_json_safe(run_dir / "policy_review.json"),
        stale_warning=stale_warning,
    )
