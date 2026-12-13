"""Monthly revenue analytics -> ``monthly_revenue``."""
from __future__ import annotations

import duckdb

from ci.analytics.db import build_table


def build(con: duckdb.DuckDBPyConnection) -> int:
    return build_table(con, "monthly_revenue", "002_monthly_revenue.sql")