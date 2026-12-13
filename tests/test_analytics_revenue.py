"""Revenue analytics tests: identities, totals, return/cancel handling."""
from __future__ import annotations

import pytest


def test_net_equals_gross_minus_returned(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM monthly_revenue
        WHERE ABS(net_sales - (gross_sales - returned_value)) > 0.01
    """).fetchone()[0]
    assert bad == 0


def test_gross_not_below_net(analytics_con):
    bad = analytics_con.execute(
        "SELECT COUNT(*) FROM monthly_revenue WHERE gross_sales < net_sales - 0.01"
    ).fetchone()[0]
    assert bad == 0


def test_order_total_matches_source(analytics_con):
    """Sum of monthly orders must equal distinct non-cancelled orders."""
    monthly = analytics_con.execute("SELECT SUM(orders) FROM monthly_revenue").fetchone()[0]
    source = analytics_con.execute(
        "SELECT COUNT(DISTINCT order_id) FROM orders WHERE status <> 'Cancelled'"
    ).fetchone()[0]
    assert monthly == source


def test_first_month_growth_is_null(analytics_con):
    first_growth = analytics_con.execute(
        "SELECT revenue_growth_pct FROM monthly_revenue ORDER BY month LIMIT 1"
    ).fetchone()[0]
    assert first_growth is None


def test_month_count(analytics_con):
    months = analytics_con.execute("SELECT COUNT(*) FROM monthly_revenue").fetchone()[0]
    distinct = analytics_con.execute(
        "SELECT COUNT(DISTINCT DATE_TRUNC('month', created_at)) FROM orders").fetchone()[0]
    assert months == distinct


def test_cancelled_value_is_distinct_and_non_negative(analytics_con):
    row = analytics_con.execute("""
        SELECT SUM(cancelled_value), SUM(returned_value), SUM(gross_sales)
        FROM monthly_revenue
    """).fetchone()
    cancelled, returned, gross = row
    assert cancelled >= 0 and returned >= 0 and gross >= 0
    # cancelled is NOT part of gross (gross excludes cancelled items)
    assert gross >= returned


def test_revenue_reconciles_across_tables(analytics_con):
    """monthly net == product net == category net (no double counting anywhere)."""
    monthly = analytics_con.execute("SELECT SUM(net_sales) FROM monthly_revenue").fetchone()[0]
    product = analytics_con.execute("SELECT SUM(net_sales) FROM product_analytics").fetchone()[0]
    category = analytics_con.execute("SELECT SUM(net_sales) FROM category_analytics").fetchone()[0]
    assert product == pytest.approx(monthly, abs=0.01)
    assert category == pytest.approx(monthly, abs=0.01)