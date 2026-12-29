"""Schema validation, unit verification, duplicate resolution, and financial reconciliation (docs/04_Data.md)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from src.data.ingest import CANONICAL_COLUMNS, CATEGORY_COLUMNS

COUNT_COLUMNS: tuple[str, ...] = (
    "MonthlyOrders",
    "InStoreOrdersCount",
    "UberEatsOrdersCount",
    "DoorDashOrdersCount",
    "SelfDeliveryOrdersCount",
)

REVENUE_COLUMNS: tuple[str, ...] = (
    "InStoreRevenue",
    "UberEatsRevenue",
    "DoorDashRevenue",
    "SelfDeliveryRevenue",
)

PROFIT_COLUMNS: tuple[str, ...] = (
    "InStoreNetProfit",
    "UberEatsNetProfit",
    "DoorDashNetProfit",
    "SelfDeliveryNetProfit",
)

RATE_COLUMNS: tuple[str, ...] = (
    "COGSRate",
    "OPEXRate",
    "CommissionRate",
)

SHARE_COLUMNS: tuple[str, ...] = (
    "InStoreShare",
    "UE_share",
    "DD_share",
    "SD_share",
)

NONNEG_FLOAT_COLUMNS: tuple[str, ...] = (
    "DeliveryRadiusKM",
    "DeliveryCostOrder",
    "SD_DeliveryTotalCost",
)

NUMERIC_COLUMNS: tuple[str, ...] = (
    "GrowthFactor",
    "AOV",
    *COUNT_COLUMNS,
    *REVENUE_COLUMNS,
    *RATE_COLUMNS,
    *NONNEG_FLOAT_COLUMNS,
    *PROFIT_COLUMNS,
    *SHARE_COLUMNS,
)

# Columns required to have finite numeric values for a branch to enter the scored cohort.
# Share columns are recomputed from verified counts; raw share mismatches become warnings.
ESSENTIAL_NUMERIC_COLUMNS: tuple[str, ...] = (
    "GrowthFactor",
    "AOV",
    *COUNT_COLUMNS,
    *REVENUE_COLUMNS,
    *RATE_COLUMNS,
    *NONNEG_FLOAT_COLUMNS,
    *PROFIT_COLUMNS,
)

NULL_TOKENS: frozenset[str] = frozenset({"", "na", "n/a", "null", "none", "nan", "-"})


@dataclass
class AuditResult:
    """Structured output of dataset validation and reconciliation."""

    accepted: pd.DataFrame
    excluded: pd.DataFrame
    duplicates_collapsed: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)
    blocked: bool = False
    block_reason: str | None = None


def _clean_text(val: object) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    return str(val).strip()


def _parse_number(raw: object) -> tuple[float | None, bool, bool]:
    """Parse a raw string cell into (float_or_none, had_percent_sign, parse_error).

    Handles comma separators, currency symbols ($, NZ$), whitespace, and trailing %.
    """
    s = _clean_text(raw)
    if s.lower() in NULL_TOKENS:
        return None, False, False

    had_percent = False
    if s.endswith("%"):
        had_percent = True
        s = s[:-1].strip()

    # Strip common currency prefixes while preserving leading minus sign
    s_clean = re.sub(r"^(?:NZD|NZ\$|USD|AUD|US\$|\$)\s*", "", s, flags=re.IGNORECASE)
    s_clean = s_clean.replace(",", "").strip()
    if s_clean.startswith("(") and s_clean.endswith(")"):
        s_clean = "-" + s_clean[1:-1].strip()

    try:
        val = float(s_clean)
    except ValueError:
        return None, had_percent, True

    if not np.isfinite(val):
        return None, had_percent, True
    return val, had_percent, False


def _detect_and_convert_rate_column(
    raw_series: pd.Series,
    col_name: str,
    documented_percent_cols: set[str],
) -> tuple[pd.Series, pd.Series, dict[str, Any], list[str], bool]:
    """Parse and unit-normalize a rate/share column strictly at column level.

    Per docs/04_Data.md: never divide isolated rows by 100 just because a value exceeds 1.
    """
    parsed_vals: list[float] = []
    parse_errors: list[bool] = []
    pct_signs: list[bool] = []

    for raw in raw_series:
        v, had_pct, err = _parse_number(raw)
        parsed_vals.append(np.nan if v is None else v)
        parse_errors.append(err)
        pct_signs.append(had_pct)

    arr = pd.Series(parsed_vals, index=raw_series.index, dtype=float)
    err_s = pd.Series(parse_errors, index=raw_series.index, dtype=bool)
    pct_s = pd.Series(pct_signs, index=raw_series.index, dtype=bool)

    valid = arr.dropna()
    warnings: list[str] = []
    ambiguous = False
    conversion = "fraction_as_is"

    n_pct_signs = int(pct_s.sum())
    n_valid = int(len(valid))

    if col_name in documented_percent_cols:
        arr = arr / 100.0
        conversion = "documented_percent_divided_by_100"
        if n_valid > 0 and (valid.abs().max() <= 1.0) and n_pct_signs == 0:
            warnings.append(
                f"Column '{col_name}' is listed as percent_columns, yet all values are <= 1.0 without '%' signs; verify units."
            )
    elif n_pct_signs > 0 and n_pct_signs == n_valid:
        arr = arr / 100.0
        conversion = "all_cells_percent_sign_divided_by_100"
    elif 0 < n_pct_signs < n_valid:
        ambiguous = True
        conversion = "ambiguous_mixed_percent_signs"
        warnings.append(
            f"Column '{col_name}' mixes '%' formatted values ({n_pct_signs}) and plain numbers ({n_valid - n_pct_signs}); review units."
        )
    elif n_valid > 0:
        n_gt1 = int((valid > 1.0).sum())
        n_le1 = int(((valid >= 0.0) & (valid <= 1.0)).sum())
        if n_gt1 > 0 and n_le1 > 0 and valid.max() > 1.5:
            # Mixed values both inside [0,1] and >1.5 could be mixed fraction/percent units
            ambiguous = True
            conversion = "ambiguous_mixed_scale"
            warnings.append(
                f"Column '{col_name}' contains both values in [0, 1] ({n_le1}) and values > 1.5 ({n_gt1}); verify whether units are mixed."
            )
        elif n_gt1 > 0 and n_le1 == 0 and valid.max() <= 100.0:
            # Entire column looks like percentages (e.g., 30, 35, 25) without config declaration
            ambiguous = True
            conversion = "suspected_percent_undeclared"
            warnings.append(
                f"Column '{col_name}' has all values > 1 (min={valid.min():.2f}, max={valid.max():.2f}); "
                "add it to mapping.percent_columns to confirm dividing by 100."
            )

    info = {
        "column": col_name,
        "conversion": conversion,
        "valid_count": n_valid,
        "percent_sign_count": n_pct_signs,
        "parse_error_count": int(err_s.sum()),
        "ambiguous": ambiguous,
        "min_after": float(arr.min()) if arr.notna().any() else None,
        "max_after": float(arr.max()) if arr.notna().any() else None,
    }
    return arr, err_s, info, warnings, ambiguous


def _money_tol(expected: float, money_abs: float, money_rel: float) -> float:
    return max(money_abs, money_rel * abs(expected))


def audit(
    raw_df: pd.DataFrame,
    policy: dict[str, Any],
    mapping: dict[str, Any] | None = None,
) -> AuditResult:
    """Validate canonical 30-field frame, reconcile financials, and separate exclusions."""
    money_abs = float(policy["money_abs"])
    money_rel = float(policy["money_rel"])
    share_abs = float(policy["share_abs"])

    documented_pct = set((mapping or {}).get("percent_columns", []))
    warnings: list[str] = []
    errors: list[str] = []

    missing_cols = [c for c in CANONICAL_COLUMNS if c not in raw_df.columns]
    if missing_cols:
        msg = f"Missing required canonical column(s): {', '.join(missing_cols)}"
        errors.append(msg)
        return AuditResult(
            accepted=pd.DataFrame(),
            excluded=pd.DataFrame(),
            duplicates_collapsed=pd.DataFrame(),
            warnings=warnings,
            errors=errors,
            summary={
                "raw_row_count": int(len(raw_df)),
                "accepted_count": 0,
                "excluded_count": 0,
                "duplicate_collapsed_count": 0,
                "missing_required_columns": missing_cols,
            },
            blocked=True,
            block_reason=msg,
        )

    df = raw_df.copy()
    if "_source_row" not in df.columns:
        df["_source_row"] = range(2, len(df) + 2)

    # Preserve leading zeros in RestaurantID and trim text fields
    df["RestaurantID"] = df["RestaurantID"].map(_clean_text)
    df["RestaurantName"] = df["RestaurantName"].map(_clean_text)

    category_merges: dict[str, list[str]] = {}
    for cat_col in CATEGORY_COLUMNS:
        raw_vals = df[cat_col].map(_clean_text)
        blank_count = int((raw_vals == "").sum())
        if blank_count > 0:
            warnings.append(f"{cat_col}: replaced {blank_count} blank value(s) with 'Unknown'.")
        cleaned = raw_vals.replace("", "Unknown")
        # Detect case-only category variants and normalize to most frequent casing
        lower_counts: dict[str, Counter[str]] = {}
        for v in cleaned:
            lower_counts.setdefault(v.lower(), Counter())[v] += 1
        norm_map: dict[str, str] = {}
        merges: list[str] = []
        for low, cnt in lower_counts.items():
            if len(cnt) > 1:
                chosen = cnt.most_common(1)[0][0]
                for variant in cnt:
                    if variant != chosen:
                        norm_map[variant] = chosen
                        merges.append(f"{variant} -> {chosen}")
        if merges:
            cleaned = cleaned.replace(norm_map)
            category_merges[cat_col] = sorted(merges)
            warnings.append(f"{cat_col}: merged case variants {sorted(merges)}.")
        df[cat_col] = cleaned

    # Missingness report before numeric coercion
    missingness: dict[str, int] = {}
    for col in CANONICAL_COLUMNS:
        miss = int(df[col].map(lambda x: _clean_text(x).lower() in NULL_TOKENS).sum())
        missingness[col] = miss

    # Parse numeric columns
    parse_error_flags = pd.DataFrame(index=df.index)
    unit_audit: list[dict[str, Any]] = []
    ambiguous_unit_cols: list[str] = []

    for col in NUMERIC_COLUMNS:
        if col in RATE_COLUMNS or col in SHARE_COLUMNS:
            parsed_s, err_s, info, col_warns, amb = _detect_and_convert_rate_column(
                df[col], col, documented_pct
            )
            df[col] = parsed_s
            parse_error_flags[col] = err_s
            unit_audit.append(info)
            warnings.extend(col_warns)
            if amb:
                ambiguous_unit_cols.append(col)
        else:
            vals: list[float] = []
            errs: list[bool] = []
            for raw in df[col]:
                v, _, err = _parse_number(raw)
                vals.append(np.nan if v is None else v)
                errs.append(err)
            df[col] = pd.Series(vals, index=df.index, dtype=float)
            parse_error_flags[col] = pd.Series(errs, index=df.index, dtype=bool)

    if ambiguous_unit_cols:
        msg = (
            f"Ambiguous unit detection in column(s): {', '.join(ambiguous_unit_cols)}. "
            "Confirm percent_columns in config/column_mapping.json before proceeding."
        )
        warnings.append(msg)

    # Fallback display name to ID if RestaurantName is blank
    blank_names = df["RestaurantName"] == ""
    if blank_names.any():
        warnings.append(
            f"RestaurantName blank for {int(blank_names.sum())} row(s); using RestaurantID for display."
        )
        df.loc[blank_names, "RestaurantName"] = df.loc[blank_names, "RestaurantID"]

    # Step 1: Identify exact duplicates (ignoring _source_row) & conflicting IDs
    compare_cols = [c for c in CANONICAL_COLUMNS]
    excluded_records: list[dict[str, Any]] = []
    collapsed_records: list[dict[str, Any]] = []
    row_status: dict[int, str] = {}  # idx -> 'ok' | 'dup_collapsed' | 'excluded'

    # First quarantine blank IDs immediately
    blank_id_mask = df["RestaurantID"] == ""
    for idx in df.index[blank_id_mask]:
        row_status[idx] = "excluded"
        rec = df.loc[idx].to_dict()
        rec["exclusion_reason"] = "BLANK_ID"
        rec["exclusion_detail"] = "RestaurantID is blank."
        excluded_records.append(rec)

    # Evaluate duplicates on non-blank IDs
    nonblank_df = df.loc[~blank_id_mask]
    for rid, group in nonblank_df.groupby("RestaurantID", sort=False):
        if len(group) == 1:
            continue
        # Compare canonical signature (treat NaN == NaN)
        sigs = [
            tuple(
                ("__NA__" if pd.isna(v) else (round(float(v), 10) if isinstance(v, (float, np.floating)) else v))
                for v in group.loc[idx, compare_cols]
            )
            for idx in group.index
        ]
        if len(set(sigs)) == 1:
            # Exact duplicate: retain first, log remaining as collapsed
            first_idx = group.index[0]
            for dup_idx in group.index[1:]:
                row_status[dup_idx] = "dup_collapsed"
                rec = df.loc[dup_idx].to_dict()
                rec["exclusion_reason"] = "EXACT_DUPLICATE"
                rec["exclusion_detail"] = (
                    f"Identical duplicate of source row {int(df.loc[first_idx, '_source_row'])} "
                    f"(RestaurantID={rid}); retained first occurrence."
                )
                collapsed_records.append(rec)
            warnings.append(
                f"Collapsed {len(group) - 1} exact duplicate row(s) for RestaurantID '{rid}'."
            )
        else:
            # Conflicting duplicate records: quarantine ALL rows for that ID
            src_rows = [int(df.loc[i, "_source_row"]) for i in group.index]
            for idx in group.index:
                row_status[idx] = "excluded"
                rec = df.loc[idx].to_dict()
                rec["exclusion_reason"] = "CONFLICTING_DUPLICATE"
                rec["exclusion_detail"] = (
                    f"Conflicting records share RestaurantID '{rid}' across source rows {src_rows}."
                )
                excluded_records.append(rec)
            warnings.append(
                f"Quarantined {len(group)} conflicting duplicate row(s) for RestaurantID '{rid}' (rows {src_rows})."
            )

    # Step 2: Row-level validation & financial reconciliation on remaining rows
    accepted_indices: list[int] = []
    row_flags_map: dict[int, list[str]] = {}
    share_mismatch_count = 0
    raw_warning_count = 0

    for idx in df.index:
        if row_status.get(idx) in {"excluded", "dup_collapsed"}:
            continue

        row = df.loc[idx]
        reasons: list[tuple[str, str]] = []
        flags: list[str] = []

        # Parse errors on essential numeric columns
        bad_parse = [col for col in ESSENTIAL_NUMERIC_COLUMNS if bool(parse_error_flags.loc[idx, col])]
        if bad_parse:
            reasons.append(("PARSE_ERROR", f"Non-numeric value(s) in: {', '.join(bad_parse)}."))

        # Missing essential numeric inputs (no silent zero-filling)
        missing_num = [col for col in ESSENTIAL_NUMERIC_COLUMNS if pd.isna(row[col])]
        if missing_num:
            reasons.append(("MISSING_REQUIRED_NUMERIC", f"Missing numeric field(s): {', '.join(missing_num)}."))

        if reasons:
            row_status[idx] = "excluded"
            rec = row.to_dict()
            rec["exclusion_reason"] = ";".join(r[0] for r in reasons)
            rec["exclusion_detail"] = " | ".join(r[1] for r in reasons)
            excluded_records.append(rec)
            continue

        # Domain checks on positive / nonnegative / integer fields
        if row["GrowthFactor"] <= 0:
            reasons.append(("INVALID_GROWTH_FACTOR", f"GrowthFactor must be > 0 (got {row['GrowthFactor']})."))
        if row["AOV"] <= 0:
            reasons.append(("INVALID_AOV", f"AOV must be > 0 (got {row['AOV']})."))

        for c in COUNT_COLUMNS:
            val = float(row[c])
            if val < 0:
                reasons.append(("NEGATIVE_COUNT", f"{c} must be >= 0 (got {val})."))
            elif abs(val - round(val)) > 1e-6:
                reasons.append(("NON_INTEGER_COUNT", f"{c} must be an integer (got {val})."))

        for c in REVENUE_COLUMNS:
            if float(row[c]) < 0:
                reasons.append(("NEGATIVE_REVENUE", f"{c} must be >= 0 (got {row[c]})."))

        for c in NONNEG_FLOAT_COLUMNS:
            if float(row[c]) < 0:
                reasons.append(("NEGATIVE_VALUE", f"{c} must be >= 0 (got {row[c]})."))

        for c in RATE_COLUMNS:
            val = float(row[c])
            if val < 0 or val > 1:
                reasons.append(("INVALID_RATE", f"{c} must be in [0, 1] after unit conversion (got {val})."))

        # Orders count reconciliation
        n_orders = float(row["MonthlyOrders"])
        ch_sum = (
            float(row["InStoreOrdersCount"])
            + float(row["UberEatsOrdersCount"])
            + float(row["DoorDashOrdersCount"])
            + float(row["SelfDeliveryOrdersCount"])
        )
        if abs(ch_sum - n_orders) > 1e-6:
            reasons.append(
                (
                    "ORDER_COUNT_MISMATCH",
                    f"Channel orders sum ({ch_sum:.0f}) != MonthlyOrders ({n_orders:.0f}) at source row {int(row['_source_row'])}.",
                )
            )

        if n_orders <= 0:
            reasons.append(("ZERO_ORDERS", "MonthlyOrders is zero (inactive branch excluded from scored cohort)."))

        total_rev = (
            float(row["InStoreRevenue"])
            + float(row["UberEatsRevenue"])
            + float(row["DoorDashRevenue"])
            + float(row["SelfDeliveryRevenue"])
        )
        if total_rev <= 0:
            reasons.append(("ZERO_REVENUE", "Total revenue across all four channels is zero."))

        # If any hard domain error exists, exclude before reconciliation checks
        if reasons:
            row_status[idx] = "excluded"
            rec = row.to_dict()
            rec["exclusion_reason"] = ";".join(r[0] for r in reasons)
            rec["exclusion_detail"] = " | ".join(r[1] for r in reasons)
            excluded_records.append(rec)
            continue

        # Financial reconciliation per docs/04_Data.md
        cogs = float(row["COGSRate"])
        opex = float(row["OPEXRate"])
        comm = float(row["CommissionRate"])
        sd_orders = float(row["SelfDeliveryOrdersCount"])
        sd_unit_cost = float(row["DeliveryCostOrder"])
        sd_total_cost = float(row["SD_DeliveryTotalCost"])
        aov = float(row["AOV"])

        if (cogs + opex) > 1.0:
            flags.append("COMBINED_COST_EXCEEDS_REVENUE")

        # 1. Total revenue vs AOV * orders
        exp_total_rev = aov * n_orders
        if abs(total_rev - exp_total_rev) > _money_tol(exp_total_rev, money_abs, money_rel):
            reasons.append(
                (
                    "REVENUE_AOV_MISMATCH",
                    f"TotalRevenue ({total_rev:.2f}) != AOV*Orders ({exp_total_rev:.2f}).",
                )
            )

        # 2. Self-delivery total cost vs unit cost * self-delivery orders
        exp_sd_cost = sd_orders * sd_unit_cost
        if abs(sd_total_cost - exp_sd_cost) > _money_tol(exp_sd_cost, money_abs, money_rel):
            reasons.append(
                (
                    "SD_COST_MISMATCH",
                    f"SD_DeliveryTotalCost ({sd_total_cost:.2f}) != SD_Orders*DeliveryCostOrder ({exp_sd_cost:.2f}).",
                )
            )

        # 3. Channel net profits
        in_exp = float(row["InStoreRevenue"]) * (1.0 - cogs - opex)
        ue_exp = float(row["UberEatsRevenue"]) * (1.0 - cogs - opex - comm)
        dd_exp = float(row["DoorDashRevenue"]) * (1.0 - cogs - opex - comm)
        sd_exp = float(row["SelfDeliveryRevenue"]) * (1.0 - cogs - opex) - sd_total_cost

        for label, actual, expected in (
            ("InStoreNetProfit", float(row["InStoreNetProfit"]), in_exp),
            ("UberEatsNetProfit", float(row["UberEatsNetProfit"]), ue_exp),
            ("DoorDashNetProfit", float(row["DoorDashNetProfit"]), dd_exp),
            ("SelfDeliveryNetProfit", float(row["SelfDeliveryNetProfit"]), sd_exp),
        ):
            if abs(actual - expected) > _money_tol(expected, money_abs, money_rel):
                reasons.append(
                    (
                        "PROFIT_RECON_MISMATCH",
                        f"{label} ({actual:.2f}) != expected ({expected:.2f}).",
                    )
                )

        if reasons:
            row_status[idx] = "excluded"
            rec = row.to_dict()
            rec["exclusion_reason"] = ";".join(r[0] for r in reasons)
            rec["exclusion_detail"] = " | ".join(r[1] for r in reasons)
            excluded_records.append(rec)
            continue

        # Share reconciliation -> warning flag (recompute from verified counts per docs/04_Data.md)
        in_ord = float(row["InStoreOrdersCount"])
        ue_ord = float(row["UberEatsOrdersCount"])
        dd_ord = float(row["DoorDashOrdersCount"])
        deliv_ord = ue_ord + dd_ord + sd_orders

        # Preserve original source InStoreShare before canonical recomputation
        raw_in_share = row["InStoreShare"]
        df.loc[idx, "source_InStoreShare"] = float(raw_in_share) if pd.notna(raw_in_share) else np.nan

        if pd.notna(raw_in_share):
            exp_in_share = in_ord / n_orders
            if abs(float(raw_in_share) - exp_in_share) > share_abs:
                # Explicitly detect known source denominator difference: InStoreOrders / TotalDeliveryOrders
                if deliv_ord > 0 and abs(float(raw_in_share) - (in_ord / deliv_ord)) <= share_abs:
                    flags.append("SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR")
                else:
                    flags.append("RAW_INSTORE_SHARE_MISMATCH")
                share_mismatch_count += 1

        if deliv_ord > 0:
            for col, count_val in (
                ("UE_share", ue_ord),
                ("DD_share", dd_ord),
                ("SD_share", sd_orders),
            ):
                if pd.notna(row[col]):
                    exp_s = count_val / deliv_ord
                    if abs(float(row[col]) - exp_s) > share_abs:
                        flags.append(f"RAW_{col.upper()}_MISMATCH")
                        share_mismatch_count += 1
        else:
            flags.append("ZERO_DELIVERY_ORDERS")
            # Ensure delivery-only shares are null when delivery count is zero
            for col in ("UE_share", "DD_share", "SD_share"):
                if pd.notna(row[col]) and float(row[col]) != 0.0:
                    flags.append(f"NONZERO_{col.upper()}_WITH_ZERO_DELIVERY")
                    share_mismatch_count += 1

        # Recompute canonical shares cleanly from verified counts
        df.loc[idx, "InStoreShare"] = in_ord / n_orders
        if deliv_ord > 0:
            df.loc[idx, "UE_share"] = ue_ord / deliv_ord
            df.loc[idx, "DD_share"] = dd_ord / deliv_ord
            df.loc[idx, "SD_share"] = sd_orders / deliv_ord
        else:
            df.loc[idx, "UE_share"] = np.nan
            df.loc[idx, "DD_share"] = np.nan
            df.loc[idx, "SD_share"] = np.nan

        if flags:
            raw_warning_count += 1
        row_flags_map[idx] = flags
        accepted_indices.append(idx)

    if share_mismatch_count > 0:
        deliv_denom_n = sum(
            "SOURCE_INSTORE_SHARE_DELIVERY_DENOMINATOR" in f for f in row_flags_map.values()
        )
        if deliv_denom_n > 0:
            warnings.append(
                f"Detected {deliv_denom_n} row(s) where source InStoreShare used TotalDeliveryOrders "
                "as denominator (InStoreOrders / TotalDeliveryOrders) rather than MonthlyOrders. "
                "Preserved as 'source_InStoreShare' and recomputed canonical InStoreShare = InStoreOrders / MonthlyOrders; no valid rows rejected."
            )
        warnings.append(
            f"Detected {share_mismatch_count} raw share mismatch(es) beyond tolerance {share_abs}; "
            "canonical shares recomputed from verified order counts and flagged."
        )

    accepted = df.loc[accepted_indices].copy()
    if not accepted.empty:
        accepted["audit_flags"] = [
            ";".join(row_flags_map.get(i, [])) for i in accepted.index
        ]
        # Clean integer types where exact
        for c in COUNT_COLUMNS:
            accepted[c] = accepted[c].round().astype("int64")
        accepted = accepted.reset_index(drop=True)
    else:
        accepted["audit_flags"] = pd.Series(dtype=str)

    excluded = pd.DataFrame(excluded_records)
    if not excluded.empty:
        excluded = excluded.reset_index(drop=True)
    collapsed = pd.DataFrame(collapsed_records)
    if not collapsed.empty:
        collapsed = collapsed.reset_index(drop=True)

    # Reason counts
    reason_counts: Counter[str] = Counter()
    if not excluded.empty and "exclusion_reason" in excluded.columns:
        for val in excluded["exclusion_reason"].astype(str):
            for part in val.split(";"):
                if part:
                    reason_counts[part] += 1

    # Accounting identity: raw_row_count == accepted + excluded + exact_duplicates_collapsed
    raw_n = int(len(raw_df))
    acc_n = int(len(accepted))
    exc_n = int(len(excluded))
    dup_n = int(len(collapsed))

    # Distribution summary of missingness & unique counts
    cat_summary: dict[str, dict[str, int]] = {}
    if not accepted.empty:
        for cat_col in CATEGORY_COLUMNS:
            vc = accepted[cat_col].value_counts()
            cat_summary[cat_col] = {str(k): int(v) for k, v in vc.items()}

    summary: dict[str, Any] = {
        "raw_row_count": raw_n,
        "accepted_count": acc_n,
        "excluded_count": exc_n,
        "duplicate_collapsed_count": dup_n,
        "accounting_balanced": (raw_n == acc_n + exc_n + dup_n),
        "rows_with_warnings": raw_warning_count,
        "share_mismatches_flagged": share_mismatch_count,
        "exclusion_reason_counts": dict(reason_counts),
        "missingness_raw": missingness,
        "unit_audit": unit_audit,
        "ambiguous_unit_columns": ambiguous_unit_cols,
        "category_merges": category_merges,
        "category_distributions_accepted": cat_summary,
        "tolerances": {
            "money_abs": money_abs,
            "money_rel": money_rel,
            "share_abs": share_abs,
        },
    }

    blocked = bool(ambiguous_unit_cols)
    block_reason = (
        f"Ambiguous units detected in: {', '.join(ambiguous_unit_cols)}"
        if blocked
        else None
    )

    return AuditResult(
        accepted=accepted,
        excluded=excluded,
        duplicates_collapsed=collapsed,
        warnings=warnings,
        errors=errors,
        summary=summary,
        blocked=blocked,
        block_reason=block_reason,
    )
