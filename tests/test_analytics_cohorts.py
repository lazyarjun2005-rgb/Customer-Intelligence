"""Cohort retention tests."""
from __future__ import annotations


def test_month_zero_is_100_percent(analytics_con):
    lo, hi, n = analytics_con.execute("""
        SELECT MIN(retention_pct), MAX(retention_pct), COUNT(*)
        FROM cohort_retention WHERE month_offset = 0
    """).fetchone()
    assert n > 0
    assert lo == 100.0 and hi == 100.0


def test_retention_bounds(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM cohort_retention
        WHERE retention_pct < 0 OR retention_pct > 100
    """).fetchone()[0]
    assert bad == 0


def test_active_not_exceed_cohort_size(analytics_con):
    bad = analytics_con.execute(
        "SELECT COUNT(*) FROM cohort_retention WHERE active_customers > cohort_size"
    ).fetchone()[0]
    assert bad == 0


def test_offsets_non_negative(analytics_con):
    bad = analytics_con.execute(
        "SELECT COUNT(*) FROM cohort_retention WHERE month_offset < 0").fetchone()[0]
    assert bad == 0


def test_cohort_sizes_sum_to_purchasers(analytics_con):
    total = analytics_con.execute("""
        SELECT SUM(cohort_size) FROM (
            SELECT DISTINCT cohort_month, cohort_size FROM cohort_retention)
    """).fetchone()[0]
    purchasers = analytics_con.execute(
        "SELECT COUNT(DISTINCT user_id) FROM orders WHERE status <> 'Cancelled'"
    ).fetchone()[0]
    assert total == purchasers


def test_specific_cohort_size_matches_source(analytics_con):
    cohort_month, size = analytics_con.execute("""
        SELECT cohort_month, cohort_size FROM cohort_retention
        ORDER BY cohort_size DESC LIMIT 1
    """).fetchone()
    expected = analytics_con.execute("""
        WITH first_purchase AS (
            SELECT user_id, DATE_TRUNC('month', MIN(created_at))::DATE AS m
            FROM orders WHERE status <> 'Cancelled' GROUP BY user_id)
        SELECT COUNT(*) FROM first_purchase WHERE m = ?
    """, [cohort_month]).fetchone()[0]
    assert size == expected