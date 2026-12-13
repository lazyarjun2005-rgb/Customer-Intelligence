"""Reproducibility tests for the analytics layer.

The rebuild test runs against a **temporary copy** of the warehouse so it never
contends for the lock held by the session's read-only connection, and never
mutates the real warehouse.
"""
from __future__ import annotations

import shutil

import pytest

from ci.analytics.build import build_all, verify
from ci.analytics.db import ANALYTICS_TABLES, table_exists
from ci.config import DB_PATH
from ci.data.warehouse import connect


def test_all_analytics_tables_exist(analytics_con):
    for name in ANALYTICS_TABLES:
        assert table_exists(analytics_con, name), name


def test_rebuild_is_reproducible_on_copy(tmp_path):
    if not DB_PATH.exists():
        pytest.skip("warehouse missing -- run: python -m ci.pipeline")
    db_copy = tmp_path / "warehouse_copy.duckdb"
    shutil.copy2(DB_PATH, db_copy)

    con = connect(db_copy)  # read-write on the copy
    try:
        before = verify(con)
        counts = build_all(con)
        after = verify(con)
    finally:
        con.close()

    assert before == after, "rebuilding analytics changed row counts"
    # build_all's reported counts must agree with a fresh verify()
    for name, n in counts.items():
        if name in after:
            assert after[name] == n


def test_counts_stable_across_reopen(analytics_con):
    first = {t: analytics_con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ANALYTICS_TABLES}
    second_con = connect(DB_PATH, read_only=True)
    try:
        second = {t: second_con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ANALYTICS_TABLES}
    finally:
        second_con.close()
    assert first == second


def test_raw_data_unchanged(analytics_con, manifest):
    """Analytics must not have altered any source row count."""
    by_name = {t["table"]: t["rows"] for t in manifest["tables"]}
    for table, expected in by_name.items():
        if expected is None:
            continue
        actual = analytics_con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert actual == expected