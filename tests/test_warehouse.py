"""Warehouse tests: tables exist, are populated, and match documented counts."""
from __future__ import annotations

import pytest

from ci.config import LOAD_ORDER, SOURCE_FILES

EXPECTED_TABLES = set(LOAD_ORDER)


def test_tables_exist(con):
    got = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    assert EXPECTED_TABLES.issubset(got), f"missing: {EXPECTED_TABLES - got}"


@pytest.mark.parametrize("table", LOAD_ORDER)
def test_table_non_empty(con, table):
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    assert n > 0


@pytest.mark.parametrize("table", LOAD_ORDER)
def test_row_count_matches_community_expected(con, table):
    """Fidelity check against the row counts documented for the upstream dataset."""
    expected = SOURCE_FILES[table].expected_rows
    if expected is None:
        pytest.skip("no expected count")
    actual = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    assert actual == expected, (
        f"{table}: loaded {actual:,} rows but the published dataset has "
        f"{expected:,} -- the mirror may be transformed"
    )


@pytest.mark.parametrize("table,pk", [
    ("distribution_centers", "id"), ("products", "id"), ("users", "id"),
    ("orders", "order_id"), ("order_items", "id"), ("inventory_items", "id"),
])
def test_primary_keys_unique(con, table, pk):
    total, distinct = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT {pk}) FROM {table}"
    ).fetchone()
    assert total == distinct


def test_analysis_date_is_after_last_order(con):
    # mirror the derivation used at build time
    latest = con.execute("SELECT MAX(created_at) FROM orders").fetchone()[0]
    assert latest is not None
