"""Helpers for the analytics layer.

Every analytics module builds its results **inside DuckDB** (SQL aggregation),
never by pulling whole tables into pandas. This keeps memory bounded on the
8 GB / 2-core target machine.
"""
from __future__ import annotations

from pathlib import Path

import duckdb

from ci.data.warehouse import connect as _connect
from ci.data.warehouse import derive_analysis_date

SQL_DIR: Path = Path(__file__).resolve().parent / "sql"

# All analytics tables materialised by the analytics build.
ANALYTICS_TABLES: tuple[str, ...] = (
    "customer_rfm",
    "monthly_revenue",
    "cohort_retention",
    "product_analytics",
    "category_analytics",
    "customer_analytics",
    "customer_acquisition_monthly",
    "geographic_analytics",
    "traffic_source_analytics",
    "churn_training_features",
    "churn_cutoffs",
    "churn_dataset_metadata",
)


def open_connection(*, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open the warehouse with the low-memory settings from the data layer."""
    return _connect(read_only=read_only)


def analysis_date(con: duckdb.DuckDBPyConnection) -> str:
    """Return the derived ANALYSIS_DATE (YYYY-MM-DD) from the data."""
    return derive_analysis_date(con)


def read_sql(name: str) -> str:
    path = SQL_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"SQL file not found: {path}")
    return path.read_text()


def substitute(sql: str, **tokens: object) -> str:
    """Replace ``{{token}}`` placeholders with values (string replacement, no
    str.format, so literal braces in SQL are safe)."""
    for key, value in tokens.items():
        sql = sql.replace(f"{{{{{key}}}}}", str(value))
    return sql.strip().rstrip(";")


def build_table(con: duckdb.DuckDBPyConnection, name: str, sql_file: str,
                **tokens: object) -> int:
    """Materialise ``name`` from a SQL file and return its row count."""
    sql = substitute(read_sql(sql_file), **tokens)
    return build_table_sql(con, name, sql)


def build_table_sql(con: duckdb.DuckDBPyConnection, name: str, sql: str) -> int:
    """Materialise ``name`` from a raw SELECT statement and return its row count."""
    con.execute(f"CREATE OR REPLACE TABLE {name} AS\n{sql.strip().rstrip(';')}")
    return table_count(con, name)


def table_count(con: duckdb.DuckDBPyConnection, name: str) -> int:
    return con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]


def table_exists(con: duckdb.DuckDBPyConnection, name: str) -> bool:
    return con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [name]
    ).fetchone()[0] > 0