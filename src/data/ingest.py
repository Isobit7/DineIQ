"""Source ingestion with explicit alias mapping, SHA-256 fingerprinting, and ID preservation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

CANONICAL_COLUMNS: tuple[str, ...] = (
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
)

TEXT_ID_COLUMNS: tuple[str, ...] = ("RestaurantID", "RestaurantName")
CATEGORY_COLUMNS: tuple[str, ...] = ("CuisineType", "Segment", "Subregion")

DATE_COLUMN_CANDIDATES: tuple[str, ...] = (
    "Month",
    "Period",
    "Date",
    "ReportMonth",
    "SnapshotDate",
    "OrderMonth",
)


class IngestionError(ValueError):
    """Raised when source file cannot be safely loaded or has conflicting column mappings."""


def compute_sha256(path: str | Path) -> str:
    """Compute SHA-256 hex digest of a file without modifying it."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mapping(mapping_path: str | Path | None = None) -> dict[str, Any]:
    """Load explicit column alias and unit configuration JSON."""
    if mapping_path is None:
        return {
            "sheet_name": None,
            "currency": "NZD",
            "currency_confirmed": False,
            "period_label": "Snapshot (period unconfirmed)",
            "percent_columns": [],
            "aliases": {col: [col] for col in CANONICAL_COLUMNS},
        }
    p = Path(mapping_path)
    if not p.is_file():
        raise FileNotFoundError(f"Mapping file not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise IngestionError("Column mapping file must be a JSON object.")
    return data


def _build_alias_lookup(raw_columns: list[str], mapping: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    """Map raw column names to canonical names, failing on conflicting mappings."""
    aliases_cfg: dict[str, list[str]] = mapping.get("aliases", {})
    raw_stripped = {col: col.strip() for col in raw_columns}
    lower_to_raw: dict[str, list[str]] = {}
    for raw_col, stripped in raw_stripped.items():
        lower_to_raw.setdefault(stripped.lower(), []).append(raw_col)

    rename_map: dict[str, str] = {}
    resolved_from: dict[str, str] = {}
    for canonical in CANONICAL_COLUMNS:
        candidates = aliases_cfg.get(canonical, [canonical])
        if canonical not in candidates:
            candidates = [canonical, *candidates]
        matched_raws: list[str] = []
        seen_raw: set[str] = set()
        for cand in candidates:
            for raw_col in lower_to_raw.get(cand.strip().lower(), []):
                if raw_col not in seen_raw:
                    matched_raws.append(raw_col)
                    seen_raw.add(raw_col)
        if len(matched_raws) > 1:
            raise IngestionError(
                f"Conflicting columns map to canonical field '{canonical}': {matched_raws}"
            )
        if len(matched_raws) == 1:
            raw_col = matched_raws[0]
            if raw_col in rename_map and rename_map[raw_col] != canonical:
                raise IngestionError(
                    f"Source column '{raw_col}' maps to multiple canonical fields."
                )
            rename_map[raw_col] = canonical
            resolved_from[canonical] = raw_col

    return rename_map, resolved_from


def load(
    path: str | Path,
    mapping: dict[str, Any] | str | Path | None = None,
    sheet_name: str | int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load CSV or XLSX source read-only, preserve ID leading zeros, and record metadata.

    Returns
    -------
    (raw_frame, metadata)
        `raw_frame` includes `_source_row` (1-indexed data row matching Excel/CSV row numbers,
        starting at 2 after the header) and canonicalized column names where matched.
    """
    source_path = Path(path)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source file not found: {source_path}")

    cfg = load_mapping(mapping) if not isinstance(mapping, dict) else mapping
    selected_sheet = sheet_name if sheet_name is not None else cfg.get("sheet_name")
    suffix = source_path.suffix.lower()

    if suffix == ".csv":
        # Read all columns as strings first so leading zeros in IDs and formatting cues survive
        raw_df = pd.read_csv(
            source_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
        used_sheet = None
        available_sheets: list[str] = []
    elif suffix in {".xlsx", ".xls", ".xlsm"}:
        excel = pd.ExcelFile(source_path)
        available_sheets = list(excel.sheet_names)
        if selected_sheet is None:
            if len(available_sheets) > 1:
                raise IngestionError(
                    f"Workbook has multiple sheets ({available_sheets}); specify --sheet explicitly."
                )
            used_sheet = available_sheets[0]
        else:
            used_sheet = selected_sheet
        raw_df = pd.read_excel(
            source_path,
            sheet_name=used_sheet,
            dtype=str,
            keep_default_na=False,
        )
    else:
        raise IngestionError(
            f"Unsupported file format '{suffix}'. Supported formats: .csv, .xlsx, .xls, .xlsm"
        )

    original_columns = [str(c) for c in raw_df.columns]
    raw_df.columns = original_columns

    rename_map, resolved_from = _build_alias_lookup(original_columns, cfg)
    df = raw_df.rename(columns=rename_map).copy()

    # Preserve exact 1-indexed file row number (header = row 1, first data row = row 2)
    df["_source_row"] = range(2, len(df) + 2)

    missing_required = [col for col in CANONICAL_COLUMNS if col not in df.columns]
    extra_columns = [col for col in original_columns if col not in rename_map]
    detected_date_cols = [
        col for col in extra_columns if col.strip() in DATE_COLUMN_CANDIDATES
    ]

    metadata: dict[str, Any] = {
        "source_file": source_path.name,
        "source_path": str(source_path.as_posix()),
        "file_size_bytes": source_path.stat().st_size,
        "sha256": compute_sha256(source_path),
        "format": suffix.lstrip("."),
        "available_sheets": available_sheets,
        "sheet_name": used_sheet,
        "row_count_raw": int(len(df)),
        "column_count_raw": int(len(original_columns)),
        "original_columns": original_columns,
        "mapped_columns": resolved_from,
        "missing_required_columns": missing_required,
        "extra_columns": extra_columns,
        "detected_date_columns": detected_date_cols,
        "currency": str(cfg.get("currency", "NZD")),
        "currency_confirmed": bool(cfg.get("currency_confirmed", False)),
        "period_label": str(cfg.get("period_label", "Snapshot (period unconfirmed)")),
        "percent_columns": list(cfg.get("percent_columns", [])),
    }

    return df, metadata
