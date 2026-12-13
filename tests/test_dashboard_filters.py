"""Dashboard filter behaviour and formatting edge cases."""
from __future__ import annotations

import pytest

from ci.dashboard import formatting, queries


def run(con, spec):
    sql, params = spec
    return con.execute(sql, list(params)).df()


def test_date_filter_narrows_results(con):
    full = run(con, queries.monthly_revenue("2019-01-01", "2024-01-31"))
    part = run(con, queries.monthly_revenue("2022-01-01", "2022-12-31"))
    assert len(part) < len(full)
    assert part["net_sales"].sum() <= full["net_sales"].sum()


def test_single_month_kpi_equals_row(con):
    row = run(con, queries.monthly_revenue("2023-06-01", "2023-06-30")).iloc[0]
    k = run(con, queries.revenue_kpis("2023-06-01", "2023-06-30")).iloc[0]
    assert k["gross_sales"] == pytest.approx(row["gross_sales"], abs=0.01)
    assert k["net_sales"] == pytest.approx(row["net_sales"], abs=0.01)


def test_empty_date_range_returns_no_rows(con):
    df = run(con, queries.monthly_revenue("2030-01-01", "2030-12-31"))
    assert df.empty
    k = run(con, queries.revenue_kpis("2030-01-01", "2030-12-31")).iloc[0]
    assert k["net_sales"] is None or k["net_sales"] != k["net_sales"]  # NaN/None


def test_category_filter_on_products(con):
    cats = run(con, queries.category_options())["category"].tolist()
    chosen = cats[0]
    df = run(con, queries.top_products(50, category=chosen))
    assert (df["category"] == chosen).all()


def test_country_filter_in_frame(con):
    cp = run(con, queries.country_performance())
    one = cp.iloc[[0]]
    assert len(one) == 1 and one["net_sales"].iloc[0] > 0


def test_formatting_none_and_values():
    assert formatting.money(None) == "—"
    assert formatting.number(None) == "—"
    assert formatting.percent_fraction(None) == "—"
    assert formatting.percent_fraction(0.3372) == "33.7%"
    assert formatting.percent_value(100.0) == "100.0%"
    assert formatting.money(1500000, compact=True) == "$1.50M"