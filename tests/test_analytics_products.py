"""Product / category analytics tests (units, margin, join cardinality)."""
from __future__ import annotations

import pytest


def test_units_are_consistent(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM product_analytics
        WHERE net_units > gross_units OR returned_units > gross_units
           OR net_units < 0 OR gross_units < 0 OR returned_units < 0
    """).fetchone()[0]
    assert bad == 0


def test_no_negative_revenue(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM product_analytics WHERE net_sales < 0 OR gross_sales < 0
    """).fetchone()[0]
    assert bad == 0


def test_product_rows_not_more_than_catalogue(analytics_con):
    products = analytics_con.execute("SELECT COUNT(*) FROM product_analytics").fetchone()[0]
    catalogue = analytics_con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    assert 0 < products <= catalogue


def test_category_totals_reconcile(analytics_con):
    product = analytics_con.execute("SELECT SUM(net_sales) FROM product_analytics").fetchone()[0]
    category = analytics_con.execute("SELECT SUM(net_sales) FROM category_analytics").fetchone()[0]
    assert category == pytest.approx(product, abs=0.01)


def test_category_return_rate_recomputed(analytics_con):
    """return_rate must equal returned_units / gross_units within the same row.

    ``category_analytics`` is at (category, department) grain.
    """
    category, department, gross, returned, rate = analytics_con.execute("""
        SELECT category, department, gross_units, returned_units, return_rate
        FROM category_analytics ORDER BY net_sales DESC LIMIT 1
    """).fetchone()
    assert gross > 0
    assert rate == pytest.approx(returned / gross, abs=1e-4)


def test_margin_pct_bounds(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM product_analytics
        WHERE gross_margin_pct IS NOT NULL AND (gross_margin_pct < -100 OR gross_margin_pct > 100)
    """).fetchone()[0]
    assert bad == 0


def test_cogs_missing_cost_is_tracked(analytics_con):
    # informational: every net unit should ideally have a cost; the column exists
    total = analytics_con.execute(
        "SELECT SUM(net_units_missing_cost) FROM product_analytics").fetchone()[0]
    assert total is not None and total >= 0