"""RFM analysis -> ``customer_rfm``.

See ``docs/ANALYTICS_METHODOLOGY.md`` for the scoring and segment rules.
"""
from __future__ import annotations

import duckdb

from ci.analytics.db import analysis_date, build_table


def build(con: duckdb.DuckDBPyConnection) -> int:
    ad = analysis_date(con)
    return build_table(con, "customer_rfm", "001_customer_rfm.sql", analysis_date=ad)


def segment_distribution(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Return (segment_label, customers, share_pct) for purchasers."""
    return con.execute("""
        SELECT segment_label,
               COUNT(*) AS customers,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
        FROM customer_rfm
        WHERE is_purchaser
        GROUP BY 1
        ORDER BY customers DESC
    """).fetchall()