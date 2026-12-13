"""RFM analytics tests, including a hand-calculated customer example."""
from __future__ import annotations

from datetime import date

import pytest

from ci.data.warehouse import derive_analysis_date

ALLOWED_SEGMENTS = {
    "Champions", "Loyal Customers", "Cant Lose Them", "Potential Loyalists",
    "New Customers", "Promising", "Lost", "At Risk", "Hibernating",
    "Need Attention", "Never Purchased",
}


def test_one_row_per_user(analytics_con):
    users = analytics_con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    rfm = analytics_con.execute("SELECT COUNT(*) FROM customer_rfm").fetchone()[0]
    assert rfm == users


def test_hand_calculated_customer(analytics_con):
    """Customer 11 has two qualifying orders (one Returned, one Shipped)."""
    row = analytics_con.execute("""
        SELECT frequency, monetary, gross_value, returned_value,
               recency_days, avg_order_value, first_purchase_date, last_purchase_date
        FROM customer_rfm WHERE user_id = 11
    """).fetchone()
    assert row is not None, "expected customer 11 in the dataset"
    freq, monetary, gross, returned, recency, aov, first, last = row

    # Two non-cancelled orders; one item returned (value 132.00), one shipped (45.35).
    assert freq == 2
    assert gross == pytest.approx(177.35, abs=0.01)
    assert returned == pytest.approx(132.00, abs=0.01)
    assert monetary == pytest.approx(45.35, abs=0.01)          # net value
    assert monetary == pytest.approx(gross - returned, abs=1e-6)
    assert aov == pytest.approx(monetary / freq, abs=0.01)

    # recency must equal analysis_date - last purchase date
    ad = date.fromisoformat(derive_analysis_date(analytics_con))
    assert recency == (ad - last).days
    assert first <= last


def test_scores_are_in_range(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM customer_rfm
        WHERE is_purchaser AND NOT (
            r_score BETWEEN 1 AND 5 AND f_score BETWEEN 1 AND 5 AND m_score BETWEEN 1 AND 5)
    """).fetchone()[0]
    assert bad == 0


def test_non_purchasers_have_null_scores_and_label(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM customer_rfm
        WHERE NOT is_purchaser
          AND (r_score IS NOT NULL OR f_score IS NOT NULL OR m_score IS NOT NULL
               OR segment_label <> 'Never Purchased'
               OR frequency IS NOT NULL OR monetary <> 0)
    """).fetchone()[0]
    assert bad == 0


def test_segment_labels_are_valid(analytics_con):
    labels = {r[0] for r in analytics_con.execute(
        "SELECT DISTINCT segment_label FROM customer_rfm").fetchall()}
    assert labels.issubset(ALLOWED_SEGMENTS), labels - ALLOWED_SEGMENTS


def test_monetary_identity_all_rows(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM customer_rfm
        WHERE is_purchaser AND ABS(monetary - (gross_value - returned_value)) > 0.01
    """).fetchone()[0]
    assert bad == 0


def test_recency_non_negative(analytics_con):
    bad = analytics_con.execute(
        "SELECT COUNT(*) FROM customer_rfm WHERE recency_days < 0").fetchone()[0]
    assert bad == 0


def test_purchaser_count_matches_orders(analytics_con):
    purchasers = analytics_con.execute(
        "SELECT SUM(CASE WHEN is_purchaser THEN 1 ELSE 0 END) FROM customer_rfm").fetchone()[0]
    distinct_buyers = analytics_con.execute(
        "SELECT COUNT(DISTINCT user_id) FROM orders WHERE status <> 'Cancelled'").fetchone()[0]
    assert purchasers == distinct_buyers


def test_segment_distribution_sums_to_purchasers(analytics_con):
    total = analytics_con.execute("""
        SELECT SUM(customers) FROM (
            SELECT COUNT(*) AS customers FROM customer_rfm
            WHERE is_purchaser GROUP BY segment_label)
    """).fetchone()[0]
    purchasers = analytics_con.execute(
        "SELECT COUNT(*) FROM customer_rfm WHERE is_purchaser").fetchone()[0]
    assert total == purchasers