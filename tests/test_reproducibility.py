"""Reproducibility tests: loaded counts agree with the recorded manifest."""
from __future__ import annotations

import pytest

from ci.config import LOAD_ORDER


def test_loaded_counts_match_manifest(con, manifest):
    by_name = {t["table"]: t for t in manifest["tables"]}
    for table in LOAD_ORDER:
        recorded = by_name[table].get("rows")
        if recorded is None:
            continue
        actual = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert actual == recorded, f"{table}: {actual} != manifest {recorded}"


def test_warehouse_is_deterministic_across_reopen():
    """Reopening the warehouse must not change any table count."""
    from ci.config import DB_PATH
    from ci.data.warehouse import connect

    if not DB_PATH.exists():
        pytest.skip("warehouse missing -- run: python -m ci.pipeline")

    first = connect(read_only=True)
    try:
        a = {t: first.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in LOAD_ORDER}
    finally:
        first.close()
    second = connect(DB_PATH, read_only=True)
    try:
        b = {t: second.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in LOAD_ORDER}
    finally:
        second.close()
    assert a == b
