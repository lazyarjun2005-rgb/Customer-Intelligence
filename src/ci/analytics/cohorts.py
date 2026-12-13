"""Cohort retention analytics -> ``cohort_retention``."""
from __future__ import annotations

import duckdb

from ci.analytics.db import build_table


def build(con: duckdb.DuckDBPyConnection) -> int:
    return build_table(con, "cohort_retention", "003_cohort_retention.sql")


def retention_matrix(con: duckdb.DuckDBPyConnection, max_offset: int = 12) -> list[tuple]:
    """Wide retention percentages for offset 0..max_offset (for display/tests)."""
    return con.execute(f"""
        SELECT cohort_month, cohort_size,
               MAX(CASE WHEN month_offset = 0 THEN retention_pct END) AS m0,
               MAX(CASE WHEN month_offset = 1 THEN retention_pct END) AS m1,
               MAX(CASE WHEN month_offset = 2 THEN retention_pct END) AS m2,
               MAX(CASE WHEN month_offset = 3 THEN retention_pct END) AS m3
        FROM cohort_retention
        WHERE month_offset <= {max_offset}
        GROUP BY 1, 2
        ORDER BY 1
    """).fetchall()