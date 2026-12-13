"""One-command pipeline.

Runs, in order:

1. ``ci.data.ingestion``   -- download + hash-verify the raw CSVs (immutable)
2. ``ci.data.warehouse``   -- CSV -> Parquet -> DuckDB warehouse + schema doc
3. ``ci.data.validation``  -- data-quality checks + quality report
4. ``ci.analytics.build``  -- RFM, revenue, cohorts, products, customers,
                              and the temporal churn dataset

Every step is idempotent, so this is safe to re-run.

Run::

    python -m ci.pipeline
"""
from __future__ import annotations

import sys

from ci.analytics import build as analytics_build
from ci.data import ingestion, validation, warehouse


def main() -> int:
    print("=" * 72)
    print("STEP 1/4  Ingest (download + verify raw CSVs)")
    print("=" * 72)
    rc = ingestion.main([])
    if rc:
        return rc

    print("\n" + "=" * 72)
    print("STEP 2/4  Build warehouse (Parquet + DuckDB)")
    print("=" * 72)
    rc = warehouse.main([])
    if rc:
        return rc

    print("\n" + "=" * 72)
    print("STEP 3/4  Validate (data-quality report)")
    print("=" * 72)
    # validation returns 1 if any hard check fails; report regardless.
    validation.main([])

    print("\n" + "=" * 72)
    print("STEP 4/4  Build analytics + temporal churn dataset")
    print("=" * 72)
    analytics_build.main([])

    print("\nDone. See docs/ANALYTICS_METHODOLOGY.md and docs/data_quality_report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
