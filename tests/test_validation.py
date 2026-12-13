"""Validation tests: the check battery runs and core integrity holds."""
from __future__ import annotations

from ci.data.validation import run_checks


def test_checks_run(con):
    results = run_checks(con)
    assert results, "no checks produced"
    assert all({"id", "area", "table", "status"} <= r.keys() for r in results)


def test_no_primary_key_failures(con):
    fails = [r for r in run_checks(con) if r["area"] == "Primary key" and r["status"] == "FAIL"]
    assert not fails, fails


def test_no_foreign_key_failures(con):
    fails = [r for r in run_checks(con)
             if r["area"] == "Referential integrity" and r["status"] == "FAIL"]
    assert not fails, fails
