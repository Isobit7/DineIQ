"""Standalone verification script checking artifact integrity and active dataset totals."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.paths import ARTIFACTS_DIR
from src.data.loader import load_verified_run


def main() -> int:
    """Verify SHA-256 checksums and print dynamic summary statistics for the active run."""
    run = load_verified_run(ARTIFACTS_DIR)
    if not run.ok:
        print(f"ERROR: {run.error_message}", file=sys.stderr)
        return 1

    df = run.restaurants
    total_rev = float(df["total_revenue"].sum())
    total_profit = float(df["total_profit"].sum())
    margin_pct = (total_profit / total_rev * 100.0) if total_rev else 0.0
    loss_count = int((df["total_profit"] < 0).sum())

    print(f"Run ID:           {run.run_id}")
    print(f"Mode:             {run.manifest.get('mode')}")
    print(f"Policy version:   {run.manifest.get('policy_version')}")
    print(f"Restaurants:      {len(df):,}")
    print(f"Unique IDs:       {df['RestaurantID'].nunique():,}")
    print(f"Monthly orders:   {int(df['orders'].sum()):,}")
    print(f"Total revenue:    {total_rev:,.2f}")
    print(f"Total net profit: {total_profit:,.2f}")
    print(f"Profit margin:    {margin_pct:.4f}%")
    print(f"Loss-making:      {loss_count:,}")
    print(f"Clusters:         {df.groupby(['cluster_id', 'cluster_label']).size().to_dict()}")
    print("Checksum & integrity check: PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
