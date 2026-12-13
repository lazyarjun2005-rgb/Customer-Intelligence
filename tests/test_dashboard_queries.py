"""Dashboard query correctness, reconciliation and read-only guarantees."""
from __future__ import annotations

import pytest

from ci.dashboard import queries


def run(con, spec):
    sql, params = spec
    return con.execute(sql, list(params)).df()


def test_duckdb_connectivity(con):
    assert con.execute("SELECT 1").fetchone()[0] == 1


def test_overview_kpis(con):
    k = run(con, queries.overview_kpis()).iloc[0]
    assert k["total_orders"] == 106_617
    assert k["purchasing_customers"] == 72_123
    assert k["total_customers"] == 100_000
    assert k["net_revenue"] == pytest.approx(8_127_336.71, abs=1.0)
    assert k["gross_revenue"] == pytest.approx(9_224_643.45, abs=1.0)
    assert 0.0 < k["repeat_rate"] < 1.0


def test_revenue_reconciliation(con):
    sql = ("SELECT SUM(gross_sales) g, SUM(returned_value) r, SUM(net_sales) n "
           "FROM monthly_revenue")
    g, r, n = con.execute(sql).fetchone()
    assert n == pytest.approx(g - r, abs=0.01)


def test_month_bounds(con):
    b = run(con, queries.month_bounds()).iloc[0]
    assert b["min_month"].year == 2019
    assert b["max_month"].year == 2024


def test_monthly_revenue_range_is_filtered(con):
    from datetime import date
    df = run(con, queries.monthly_revenue("2021-01-01", "2021-06-30"))
    assert 1 <= len(df) <= 6
    assert df["month"].min().date() >= date(2021, 1, 1)


def test_revenue_kpis_match_monthly_subset(con):
    start, end = "2022-01-01", "2022-12-31"
    k = run(con, queries.revenue_kpis(start, end)).iloc[0]
    sub = run(con, queries.monthly_revenue(start, end))
    assert k["net_sales"] == pytest.approx(sub["net_sales"].sum(), abs=0.01)
    assert k["orders"] == sub["orders"].sum()


def test_rfm_segments_sum_to_purchasers(con):
    df = run(con, queries.rfm_segments())
    purchasers = con.execute(
        "SELECT COUNT(*) FROM customer_rfm WHERE is_purchaser").fetchone()[0]
    assert int(df["customers"].sum()) == purchasers


def test_frequency_distribution_sums(con):
    df = run(con, queries.frequency_distribution())
    purchasers = con.execute(
        "SELECT COUNT(*) FROM customer_analytics WHERE is_purchaser").fetchone()[0]
    assert int(df["customers"].sum()) == purchasers


def test_cohort_month_zero_is_100(con):
    cm = run(con, queries.cohort_matrix(12))
    m0 = cm[cm["month_offset"] == 0]
    assert len(m0) > 0
    assert (m0["retention_pct"] == 100.0).all()


def test_retention_curve_bounds(con):
    curve = run(con, queries.retention_curve(12))
    assert curve.iloc[0]["month_offset"] == 0
    assert curve["avg_retention"].between(0, 100).all()


def test_product_queries(con):
    top = run(con, queries.top_products(5))
    assert 0 < len(top) <= 5
    assert top["net_sales"].is_monotonic_decreasing
    dept = run(con, queries.department_performance())
    cat = run(con, queries.category_performance())
    assert dept["net_sales"].sum() == pytest.approx(cat["net_sales"].sum(), abs=0.01)


def test_country_and_traffic(con):
    assert len(run(con, queries.country_performance())) == 16
    tp = run(con, queries.traffic_performance())
    assert len(tp) == 5
    assert tp["net_sales"].sum() > 0


def test_dataset_date_range(con):
    from datetime import date
    import pandas as pd
    dr = run(con, queries.dataset_date_range()).iloc[0]
    assert pd.Timestamp(dr["min_date"]).date() == date(2019, 1, 6)
    assert pd.Timestamp(dr["max_date"]).date() == date(2024, 1, 17)


def test_source_row_counts(con):
    df = run(con, queries.source_row_counts()).set_index("table_name")["rows"]
    assert df["users"] == 100_000
    assert df["orders"] == 125_226
    assert df["order_items"] == 181_759
    assert df["products"] == 29_120
    assert df["inventory_items"] == 490_705
    assert df["distribution_centers"] == 10


def test_churn_cutoff_splits(con):
    df = run(con, queries.churn_cutoff_summary())
    assert set(df["split"]) == {"train", "embargo", "holdout"}


def test_connection_is_read_only(con):
    with pytest.raises(Exception):
        con.execute("CREATE TABLE _should_fail AS SELECT 1")


def test_source_tables_not_modified(con):
    before = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("users", "orders", "order_items")}
    run(con, queries.overview_kpis())
    run(con, queries.monthly_revenue("2020-01-01", "2020-12-31"))
    after = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("users", "orders", "order_items")}
    assert before == after