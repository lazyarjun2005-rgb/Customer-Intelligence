"""Temporal churn dataset tests: labels, leakage guards, chronological split."""
from __future__ import annotations

import pytest

from ci.analytics.temporal import (
    FEATURE_COLUMNS, ID_COLUMNS, LABEL_COLUMN, LABEL_DAYS, OBS_DAYS,
)

CORE_FEATURES = (
    "tenure_days", "orders_180d", "net_value_180d", "items_180d", "categories_180d",
    "products_180d", "returned_items_180d", "return_rate_180d", "recency_days",
    "lifetime_orders", "lifetime_net_value", "lifetime_items", "lifetime_categories",
    "lifetime_products", "days_since_first_purchase", "avg_order_value",
)


def test_label_is_binary(analytics_con):
    bad = analytics_con.execute(f"""
        SELECT COUNT(*) FROM churn_training_features
        WHERE {LABEL_COLUMN} NOT IN (0, 1) OR {LABEL_COLUMN} IS NULL
    """).fetchone()[0]
    assert bad == 0


def test_observation_end_equals_cutoff(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM churn_training_features WHERE observation_end <> cutoff
    """).fetchone()[0]
    assert bad == 0


def test_label_end_equals_cutoff_plus_label_days(analytics_con):
    bad = analytics_con.execute(f"""
        SELECT COUNT(*) FROM churn_training_features
        WHERE label_end <> cutoff + ({LABEL_DAYS} * INTERVAL 1 DAY)
    """).fetchone()[0]
    assert bad == 0


def test_label_windows_fully_observed(analytics_con):
    bad = analytics_con.execute("""
        SELECT COUNT(*) FROM churn_training_features
        WHERE label_end > (SELECT MAX(created_at)::DATE FROM orders)
    """).fetchone()[0]
    assert bad == 0


def test_eligibility_holds_on_sample(analytics_con):
    bad = analytics_con.execute(f"""
        SELECT COUNT(*) FROM churn_training_features f
        WHERE hash(f.user_id, f.cutoff) % 97 = 0
          AND NOT EXISTS (
            SELECT 1 FROM orders o
            WHERE o.user_id = f.user_id AND o.status <> 'Cancelled'
              AND o.created_at::DATE BETWEEN f.cutoff - ({OBS_DAYS} * INTERVAL 1 DAY) AND f.cutoff)
    """).fetchone()[0]
    assert bad == 0


def test_labels_are_correct_on_sample(analytics_con):
    """Independently recompute the label for ~1% of rows."""
    bad = analytics_con.execute(f"""
        WITH s AS (
            SELECT user_id, cutoff, {LABEL_COLUMN} AS lab
            FROM churn_training_features
            WHERE hash(user_id, cutoff) % 97 = 0
        )
        SELECT COUNT(*) FROM s
        WHERE lab <> CASE WHEN EXISTS (
            SELECT 1 FROM orders o
            WHERE o.user_id = s.user_id AND o.status <> 'Cancelled'
              AND o.created_at::DATE > s.cutoff
              AND o.created_at::DATE <= s.cutoff + ({LABEL_DAYS} * INTERVAL 1 DAY)
        ) THEN 0 ELSE 1 END
    """).fetchone()[0]
    assert bad == 0


def test_no_future_information_in_features_on_sample(analytics_con):
    """recency_days and orders_180d must be derivable from data <= cutoff only."""
    bad = analytics_con.execute(f"""
        WITH s AS (
            SELECT user_id, cutoff, recency_days, orders_180d
            FROM churn_training_features
            WHERE hash(user_id, cutoff) % 97 = 0
        )
        SELECT COUNT(*) FROM s
        WHERE recency_days <> (
                SELECT DATE_DIFF('day', MAX(o.created_at::DATE), s.cutoff)
                FROM orders o
                WHERE o.user_id = s.user_id AND o.status <> 'Cancelled'
                  AND o.created_at::DATE <= s.cutoff)
           OR orders_180d <> (
                SELECT COUNT(DISTINCT o.order_id)
                FROM orders o
                WHERE o.user_id = s.user_id AND o.status <> 'Cancelled'
                  AND o.created_at::DATE BETWEEN s.cutoff - ({OBS_DAYS} * INTERVAL 1 DAY) AND s.cutoff)
    """).fetchone()[0]
    assert bad == 0


def test_recency_non_negative(analytics_con):
    bad = analytics_con.execute(
        "SELECT COUNT(*) FROM churn_training_features WHERE recency_days < 0"
    ).fetchone()[0]
    assert bad == 0


def test_core_features_have_no_nulls(analytics_con):
    expr = " OR ".join(f"{c} IS NULL" for c in CORE_FEATURES) + f" OR {LABEL_COLUMN} IS NULL"
    bad = analytics_con.execute(
        f"SELECT COUNT(*) FROM churn_training_features WHERE {expr}"
    ).fetchone()[0]
    assert bad == 0


def test_ids_and_label_are_not_features():
    assert set(ID_COLUMNS).isdisjoint(FEATURE_COLUMNS)
    assert LABEL_COLUMN not in FEATURE_COLUMNS
    assert "user_id" not in FEATURE_COLUMNS


def test_expected_columns_present(analytics_con):
    cols = {r[0] for r in analytics_con.execute(
        "DESCRIBE churn_training_features").fetchall()}
    assert set(FEATURE_COLUMNS).issubset(cols)
    assert set(ID_COLUMNS).issubset(cols)
    assert LABEL_COLUMN in cols


def test_multiple_rolling_cutoffs(analytics_con):
    n = analytics_con.execute(
        "SELECT COUNT(DISTINCT cutoff) FROM churn_training_features").fetchone()[0]
    assert n > 1


def test_both_classes_present(analytics_con):
    churned, active = analytics_con.execute(f"""
        SELECT SUM({LABEL_COLUMN}), SUM(1 - {LABEL_COLUMN})
        FROM churn_training_features
    """).fetchone()
    assert churned > 0 and active > 0


def test_chronological_split_has_no_temporal_overlap(analytics_con):
    train_max_label_end, holdout_min_cutoff = analytics_con.execute("""
        SELECT
            (SELECT MAX(label_end)::DATE FROM churn_training_features WHERE split='train'),
            (SELECT MIN(cutoff)::DATE    FROM churn_training_features WHERE split='holdout')
    """).fetchone()
    assert train_max_label_end < holdout_min_cutoff


def test_split_is_ordered(analytics_con):
    bounds = dict((s, (lo, hi)) for s, lo, hi in analytics_con.execute("""
        SELECT split, MIN(cutoff)::DATE, MAX(cutoff)::DATE
        FROM churn_training_features GROUP BY 1
    """).fetchall())
    assert "train" in bounds and "holdout" in bounds
    assert bounds["train"][1] < bounds["holdout"][0]
    if "embargo" in bounds:
        assert bounds["train"][1] < bounds["embargo"][0]
        assert bounds["embargo"][1] < bounds["holdout"][0]


def test_metadata_records_windows(analytics_con):
    row = analytics_con.execute("""
        SELECT observation_days, label_days, first_cutoff, last_cutoff, total_rows
        FROM churn_dataset_metadata
    """).fetchone()
    assert row is not None
    obs_days, label_days, first_cutoff, last_cutoff, total_rows = row
    assert obs_days == OBS_DAYS and label_days == LABEL_DAYS
    assert first_cutoff <= last_cutoff
    assert total_rows == analytics_con.execute(
        "SELECT COUNT(*) FROM churn_training_features").fetchone()[0]