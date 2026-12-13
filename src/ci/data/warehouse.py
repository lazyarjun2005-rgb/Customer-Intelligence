"""Warehouse construction: raw CSV -> Parquet -> DuckDB.

Pipeline
--------
1. For each raw CSV, DuckDB infers a typed schema and writes a **Parquet** file
   (``data/parquet/thelook/<table>.parquet``) -- the standardized, portable,
   columnar representation of the data.
2. Each Parquet file is loaded into a DuckDB table in
   ``warehouse/ecommerce.duckdb`` -- the analytical store used by the rest of
   the application.

The raw CSV (``data/raw/``) is never modified; Parquet is a lossless, typed
serialization, not a "cleaned" duplicate (there is no hand-edited variant).

The build is deterministic and idempotent: tables are created with
``CREATE OR REPLACE``, so re-running reproduces the same warehouse.

Run::

    python -m ci.data.warehouse            # build Parquet + DuckDB warehouse
    python -m ci.data.warehouse --force    # rebuild even if it looks current
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ci.config import (
    DB_PATH,
    DUCKDB_MEMORY_LIMIT,
    DUCKDB_TEMP_DIR,
    DUCKDB_THREADS,
    LOAD_ORDER,
    PARQUET_COMPRESSION,
    PARQUET_DIR,
    RAW_DIR,
    SOURCE_FILES,
    SCHEMA_DOC_PATH,
    ensure_dirs,
)
from ci.data.ingestion import load_manifest, update_manifest_rows

# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
def connect(db_path: Path | None = None, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection tuned for a low-memory 2-core machine."""
    ensure_dirs()
    con = duckdb.connect(str(db_path or DB_PATH), read_only=read_only)
    if not read_only:
        con.execute(f"SET memory_limit = '{DUCKDB_MEMORY_LIMIT}'")
        con.execute(f"SET threads = {DUCKDB_THREADS}")
        con.execute(f"SET temp_directory = '{DUCKDB_TEMP_DIR}'")
    con.execute("SET TimeZone = 'UTC'")
    return con


def _sqlpath(path: Path) -> str:
    """Quote a filesystem path for use inside DuckDB SQL string literals."""
    return str(path).replace("'", "''")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def _typed_select(con: duckdb.DuckDBPyConnection, csv_path: Path) -> str:
    """Build a SELECT that normalises timestamps to naive UTC.

    The raw CSVs carry UTC offsets (e.g. ``2022-10-20 10:03:00+00:00``), so
    DuckDB infers some columns as ``TIMESTAMP WITH TIME ZONE`` and others as
    plain ``TIMESTAMP`` (depending on the sampled values). We cast every
    tz-aware column to naive ``TIMESTAMP`` in the UTC session, which yields a
    consistent, dependency-free (no ``pytz``) schema across all tables.
    """
    base = (
        f"SELECT * FROM read_csv_auto('{_sqlpath(csv_path)}', "
        f"header = true, sample_size = -1)"
    )
    exprs: list[str] = []
    for col in con.execute(f"DESCRIBE ({base})").fetchall():
        col_name, col_type = col[0], col[1]
        if "WITH TIME ZONE" in col_type.upper():
            exprs.append(f'CAST("{col_name}" AS TIMESTAMP) AS "{col_name}"')
        else:
            exprs.append(f'"{col_name}"')
    return f"SELECT {', '.join(exprs)} FROM ({base})"


def build_parquet(con: duckdb.DuckDBPyConnection, *, verbose: bool = True) -> dict[str, Path]:
    """Convert each raw CSV to a typed Parquet file. Returns {table: path}."""
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    for name in LOAD_ORDER:
        csv_path = RAW_DIR / SOURCE_FILES[name].filename
        if not csv_path.exists():
            raise FileNotFoundError(
                f"raw file missing: {csv_path}. Run: python -m ci.data.ingestion"
            )
        pq_path = PARQUET_DIR / f"{name}.parquet"
        con.execute(
            f"COPY ({_typed_select(con, csv_path)}) TO '{_sqlpath(pq_path)}' "
            f"(FORMAT PARQUET, COMPRESSION {PARQUET_COMPRESSION});"
        )
        out[name] = pq_path
        if verbose:
            mb = pq_path.stat().st_size / 1e6
            print(f"  [parquet] {name:<22} {mb:6.1f} MB")
    return out


def build_tables(con: duckdb.DuckDBPyConnection, parquet: dict[str, Path], *,
                 verbose: bool = True) -> dict[str, int]:
    """Load the Parquet files into DuckDB tables. Returns {table: row_count}."""
    counts: dict[str, int] = {}
    for name in LOAD_ORDER:
        pq = parquet[name]
        con.execute(
            f"CREATE OR REPLACE TABLE {name} AS "
            f"SELECT * FROM read_parquet('{_sqlpath(pq)}');"
        )
        counts[name] = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        if verbose:
            print(f"  [duckdb]  {name:<22} {counts[name]:>10,} rows")
    return counts


def derive_analysis_date(con: duckdb.DuckDBPyConnection) -> str:
    """Compute the analysis anchor date from the data (never hard-coded).

    Defined as the day after the latest observed timestamp across the
    transactional tables, so every recency/cohort calculation is stable and
    reproducible regardless of when the pipeline is run.
    """
    from datetime import timedelta

    latest = con.execute("""
        SELECT MAX(ts) FROM (
            SELECT MAX(created_at) AS ts FROM orders
            UNION ALL SELECT MAX(created_at) FROM order_items
            UNION ALL SELECT MAX(created_at) FROM inventory_items
            UNION ALL SELECT MAX(created_at) FROM users
        )
    """).fetchone()[0]
    return (latest + timedelta(days=1)).date().isoformat()


# ---------------------------------------------------------------------------
# Schema documentation
# ---------------------------------------------------------------------------
def write_schema_doc(con: duckdb.DuckDBPyConnection, analysis_date: str,
                     counts: dict[str, int]) -> None:
    lines: list[str] = []
    lines.append("# Dataset Schema (as loaded into DuckDB)\n")
    lines.append("> **Auto-generated** by `python -m ci.data.warehouse` from the "
                 "actual warehouse tables. Do not edit by hand.\n")
    lines.append(f"- Source dataset: `bigquery-public-data.thelook_ecommerce` "
                 f"(synthetic; see `docs/DATA_DICTIONARY.md`)")
    lines.append(f"- Warehouse: `warehouse/ecommerce.duckdb`")
    lines.append(f"- Derived `ANALYSIS_DATE`: **{analysis_date}** "
                 f"(day after the latest observed timestamp)")
    lines.append(f"- Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n")
    lines.append("## Row counts\n")
    lines.append("| table | rows |")
    lines.append("|---|---:|")
    for name in LOAD_ORDER:
        lines.append(f"| `{name}` | {counts[name]:,} |")
    lines.append("")

    for name in LOAD_ORDER:
        lines.append(f"## `{name}`\n")
        desc = con.execute(f"DESCRIBE {name}").fetchall()
        # DESCRIBE returns (column_name, column_type, null, key, default, extra);
        # the third field is "whether the column is nullable", not a null count.
        lines.append("| column | type | nullable |")
        lines.append("|---|---|---|")
        for row in desc:
            col_name, col_type, nullable = row[0], row[1], row[2]
            lines.append(f"| `{col_name}` | `{col_type}` | {nullable} |")
        lines.append("")

    SCHEMA_DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_DOC_PATH.write_text("\n".join(lines) + "\n")
    print(f"\nSchema doc written -> {SCHEMA_DOC_PATH}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the DuckDB warehouse.")
    parser.add_argument("--force", action="store_true", help="rebuild unconditionally")
    args = parser.parse_args(argv)

    ensure_dirs()
    con = connect()
    try:
        print("Building Parquet ...")
        parquet = build_parquet(con)
        print("\nLoading DuckDB tables ...")
        counts = build_tables(con, parquet)
        analysis_date = derive_analysis_date(con)
        print(f"\nDerived ANALYSIS_DATE = {analysis_date}")
        write_schema_doc(con, analysis_date, counts)
    finally:
        con.close()

    try:
        update_manifest_rows(counts)
        print(f"Manifest row counts updated -> data/manifest.json")
    except FileNotFoundError:
        print("(manifest not found; run ci.data.ingestion to create it)")

    total = sum(counts.values())
    print(f"\nWarehouse ready: {DB_PATH}")
    print(f"Total rows across {len(counts)} tables: {total:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
