"""Build every analytical table in one transaction.

Order matters (dependencies): RFM and customer metrics feed nothing else;
product/category and revenue are independent; the temporal churn dataset is
built last. All writes happen inside a single transaction, so a failure leaves
the warehouse unchanged.

Run::

    python -m ci.analytics.build
"""
from __future__ import annotations

import sys

import duckdb

from ci.analytics import cohorts, customers, products, revenue, rfm, temporal
from ci.analytics.db import ANALYTICS_TABLES, open_connection, table_count


def build_all(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Materialise all analytics tables. Returns {table: row_count}."""
    counts: dict[str, int] = {}
    con.execute("BEGIN TRANSACTION")
    try:
        counts["customer_rfm"] = rfm.build(con)
        counts["monthly_revenue"] = revenue.build(con)
        counts["cohort_retention"] = cohorts.build(con)
        counts.update(products.build(con))
        counts.update(customers.build(con))
        t = temporal.build(con)
        counts["churn_training_features"] = t["rows"]
        counts["churn_cutoffs"] = table_count(con, "churn_cutoffs")
        counts["churn_dataset_metadata"] = table_count(con, "churn_dataset_metadata")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return counts


def verify(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Return row counts for every expected analytics table (raises if missing)."""
    out: dict[str, int] = {}
    for name in ANALYTICS_TABLES:
        out[name] = table_count(con, name)  # raises if the table is absent
    return out


def main(argv: list[str] | None = None) -> int:
    con = open_connection()
    try:
        counts = build_all(con)
        print("Analytics tables materialised:")
        for name in ANALYTICS_TABLES:
            print(f"  {name:<30} {counts.get(name, table_count(con, name)):>10,} rows")
        missing = set(ANALYTICS_TABLES) - set(counts) - {
            "category_analytics", "customer_acquisition_monthly",
            "geographic_analytics", "traffic_source_analytics",
        }
        # category/acquisition/geo/traffic are produced inside products/customers;
        # verify() is the authoritative completeness check.
        verify(con)
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())