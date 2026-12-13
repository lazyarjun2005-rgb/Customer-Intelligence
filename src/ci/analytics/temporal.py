"""Leakage-safe temporal churn dataset.

Builds:
* ``churn_training_features`` -- one row per (customer, cutoff); target
  ``future_90d_inactive``.
* ``churn_cutoffs``            -- per-cutoff eligible / churned counts + split.
* ``churn_dataset_metadata``   -- bounds, windows, split boundaries, row counts.

Design (see ``docs/CHURN_LABEL_DEFINITION.md`` and ``docs/FEATURE_DICTIONARY.md``)::

    observation_start ─────── cutoff ─────── label_end
          (features: <= cutoff)  |  (label: only (cutoff, cutoff+90d])

* eligibility  : >= 1 qualifying purchase in the 180 days before cutoff
* features     : ONLY data with order_date <= cutoff
* label        : purchases strictly after cutoff and <= cutoff+90d
* cutoffs      : monthly, bounded so that BOTH windows are fully observed
* split        : chronological train / embargo / holdout (no random split)

Run::

    python -m ci.analytics.temporal
"""
from __future__ import annotations

import sys
from calendar import monthrange
from datetime import date, timedelta

import duckdb

from ci.analytics.db import build_table, build_table_sql, open_connection

OBS_DAYS = 180
LABEL_DAYS = 90
EMBARGO_DAYS = 90
HOLDOUT_MONTHS = 6

# Column contract for the churn dataset.
# Identifiers are kept for traceability but are NOT model features.
ID_COLUMNS: tuple[str, ...] = ("user_id", "cutoff")
LABEL_COLUMN: str = "future_90d_inactive"
FEATURE_COLUMNS: tuple[str, ...] = (
    "age", "gender", "country", "traffic_source", "tenure_days",
    "orders_180d", "net_value_180d", "items_180d", "categories_180d",
    "products_180d", "returned_items_180d", "return_rate_180d", "recency_days",
    "lifetime_orders", "lifetime_net_value", "lifetime_items",
    "lifetime_categories", "lifetime_products", "days_since_first_purchase",
    "avg_order_value",
)
METADATA_COLUMNS: tuple[str, ...] = (
    "observation_start", "observation_end", "label_end",
    "observation_days", "label_days", "split", "future_orders_90d",
)


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------
def _add_months(d: date, months: int) -> date:
    month_index = (d.year * 12 + (d.month - 1)) + months
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    day = min(d.day, monthrange(year, month)[1])
    return date(year, month, day)


def _first_of_month_on_or_after(d: date) -> date:
    first = d.replace(day=1)
    return first if first >= d else _add_months(first, 1)


def _first_of_month_on_or_before(d: date) -> date:
    return d.replace(day=1)


def compute_cutoff_bounds(con: duckdb.DuckDBPyConnection, *, obs_days: int,
                          label_days: int) -> tuple[date, date]:
    """Return (first_cutoff, last_cutoff) such that both windows are complete."""
    min_d, max_d = con.execute(
        "SELECT MIN(created_at)::DATE, MAX(created_at)::DATE FROM orders"
    ).fetchone()
    if min_d is None or max_d is None:
        raise RuntimeError("orders table is empty")
    earliest_ok = min_d + timedelta(days=obs_days)
    latest_ok = max_d - timedelta(days=label_days)
    first_cutoff = _first_of_month_on_or_after(earliest_ok)
    last_cutoff = _first_of_month_on_or_before(latest_ok)
    if first_cutoff > last_cutoff:
        raise RuntimeError(
            f"insufficient history for temporal churn: first_cutoff={first_cutoff} "
            f"> last_cutoff={last_cutoff}"
        )
    return first_cutoff, last_cutoff


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build(con: duckdb.DuckDBPyConnection, *, obs_days: int = OBS_DAYS,
          label_days: int = LABEL_DAYS, embargo_days: int = EMBARGO_DAYS,
          holdout_months: int = HOLDOUT_MONTHS) -> dict:
    first_cutoff, last_cutoff = compute_cutoff_bounds(
        con, obs_days=obs_days, label_days=label_days)
    holdout_start = _add_months(last_cutoff, -(holdout_months - 1))

    n_features = build_table(
        con, "churn_training_features", "006_churn_temporal.sql",
        first_cutoff=first_cutoff.isoformat(),
        last_cutoff=last_cutoff.isoformat(),
        obs_days=obs_days,
        label_days=label_days,
        embargo_days=embargo_days,
        holdout_start=holdout_start.isoformat(),
    )

    build_table_sql(con, "churn_cutoffs", """
        SELECT
            cutoff,
            split,
            COUNT(*)                                   AS eligible_customers,
            SUM(future_90d_inactive)                   AS churned,
            ROUND(AVG(future_90d_inactive), 4)         AS churn_rate
        FROM churn_training_features
        GROUP BY 1, 2
        ORDER BY 1
    """)

    min_d, max_d = con.execute(
        "SELECT MIN(created_at)::DATE, MAX(created_at)::DATE FROM orders"
    ).fetchone()
    split_counts = dict(con.execute(
        "SELECT split, COUNT(*) FROM churn_training_features GROUP BY 1"
    ).fetchall())

    build_table_sql(con, "churn_dataset_metadata", f"""
        SELECT
            DATE '{first_cutoff.isoformat()}'              AS first_cutoff,
            DATE '{last_cutoff.isoformat()}'               AS last_cutoff,
            {obs_days}                                     AS observation_days,
            {label_days}                                   AS label_days,
            {embargo_days}                                 AS embargo_days,
            DATE '{holdout_start.isoformat()}'             AS holdout_start,
            DATE '{min_d.isoformat()}'                     AS data_min_order_date,
            DATE '{max_d.isoformat()}'                     AS data_max_order_date,
            {n_features}                                   AS total_rows,
            {split_counts.get('train', 0)}                 AS train_rows,
            {split_counts.get('embargo', 0)}               AS embargo_rows,
            {split_counts.get('holdout', 0)}               AS holdout_rows,
            'qualifying purchase = orders.status <> ''Cancelled''' AS qualifying_definition,
            'no qualifying purchase in (cutoff, cutoff+90d]' AS target_definition
    """)

    return {
        "rows": n_features,
        "first_cutoff": first_cutoff,
        "last_cutoff": last_cutoff,
        "holdout_start": holdout_start,
        "splits": split_counts,
    }


# ---------------------------------------------------------------------------
# Diagnostics
# ---------------------------------------------------------------------------
def dataset_summary(con: duckdb.DuckDBPyConnection) -> dict:
    """Class distribution and temporal-overlap diagnostics.

    The decisive chronological guarantee is that every **train label window ends
    before the first holdout cutoff**: ``max(train label_end) < min(holdout
    cutoff)``. A holdout row's 180-day *feature* lookback may legitimately reach
    back into calendar dates also present in train label windows -- that is not
    leak age, because holdout labels are never used in training. We report both.
    """
    total, churned = con.execute(
        "SELECT COUNT(*), SUM(future_90d_inactive) FROM churn_training_features"
    ).fetchone()
    per_split = con.execute("""
        SELECT split, COUNT(*) n, SUM(future_90d_inactive) churned
        FROM churn_training_features GROUP BY 1 ORDER BY 1
    """).fetchall()
    train_max_label_end = con.execute(
        "SELECT MAX(label_end)::DATE FROM churn_training_features WHERE split = 'train'"
    ).fetchone()[0]
    train_max_cutoff = con.execute(
        "SELECT MAX(cutoff)::DATE FROM churn_training_features WHERE split = 'train'"
    ).fetchone()[0]
    holdout_min_cutoff = con.execute(
        "SELECT MIN(cutoff)::DATE FROM churn_training_features WHERE split = 'holdout'"
    ).fetchone()[0]
    holdout_min_start = con.execute(
        "SELECT MIN(observation_start)::DATE FROM churn_training_features WHERE split = 'holdout'"
    ).fetchone()[0]

    # entity overlap: customers present in both train and holdout (expected in panel data)
    entity_overlap = con.execute("""
        WITH t AS (SELECT DISTINCT user_id FROM churn_training_features WHERE split='train'),
             h AS (SELECT DISTINCT user_id FROM churn_training_features WHERE split='holdout')
        SELECT COUNT(*) FROM t JOIN h USING (user_id)
    """).fetchone()[0]

    return {
        "total_rows": total,
        "churned": churned,
        "churn_rate": round(churned / total, 4) if total else None,
        "per_split": per_split,
        "train_max_cutoff": train_max_cutoff,
        "train_max_label_end": train_max_label_end,
        "holdout_min_cutoff": holdout_min_cutoff,
        "holdout_min_observation_start": holdout_min_start,
        # chronological overlap = train labels reach into/after the holdout period
        "temporal_overlap": bool(
            train_max_label_end is not None and holdout_min_cutoff is not None
            and train_max_label_end >= holdout_min_cutoff
        ),
        "holdout_feature_lookback_overlap": bool(
            train_max_label_end is not None and holdout_min_start is not None
            and holdout_min_start <= train_max_label_end
        ),
        "entity_overlap_customers": entity_overlap,
    }


def leakage_checks(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Checks that features contain no future information and keys are clean."""
    checks: list[dict] = []

    def add(name, value, ok, detail=""):
        checks.append({"check": name, "value": value,
                       "status": "PASS" if ok else "FAIL", "detail": detail})

    # 1. recency_days must be non-negative (last purchase <= cutoff)
    bad = con.execute(
        "SELECT COUNT(*) FROM churn_training_features WHERE recency_days < 0"
    ).fetchone()[0]
    add("recency_days >= 0", bad, bad == 0)

    # 2. observation_end must equal cutoff
    bad = con.execute(
        "SELECT COUNT(*) FROM churn_training_features WHERE observation_end <> cutoff"
    ).fetchone()[0]
    add("observation_end == cutoff", bad, bad == 0)

    # 3. label_end must be cutoff + label_days
    bad = con.execute("""
        SELECT COUNT(*) FROM churn_training_features
        WHERE label_end <> cutoff + (label_days * INTERVAL 1 DAY)
    """).fetchone()[0]
    add("label_end == cutoff + label_days", bad, bad == 0)

    # 4. label window complete: every label_end <= max order date
    bad = con.execute("""
        SELECT COUNT(*) FROM churn_training_features
        WHERE label_end > (SELECT MAX(created_at)::DATE FROM orders)
    """).fetchone()[0]
    add("label window fully observed", bad, bad == 0)

    # 5. eligibility: exactly the users with >=1 purchase in the obs window
    #    (spot check that no eligible row has 0 orders in the window)
    bad = con.execute(
        "SELECT COUNT(*) FROM churn_training_features WHERE orders_180d < 1"
    ).fetchone()[0]
    add("eligible rows have >=1 window order", bad, bad == 0)

    # 6. no null key features
    nulls = con.execute("""
        SELECT COUNT(*) FROM churn_training_features
        WHERE tenure_days IS NULL OR recency_days IS NULL
           OR net_value_180d IS NULL OR lifetime_net_value IS NULL
           OR future_90d_inactive IS NULL
    """).fetchone()[0]
    add("no null key features", nulls, nulls == 0)

    # 7. chronological split integrity: train labels end before holdout begins
    summary = dataset_summary(con)
    add("train labels end before holdout cutoffs",
        summary["temporal_overlap"], not summary["temporal_overlap"],
        f"train_max_label_end={summary['train_max_label_end']} "
        f"holdout_min_cutoff={summary['holdout_min_cutoff']}")

    return checks


def main(argv: list[str] | None = None) -> int:
    con = open_connection()
    try:
        stats = build(con)
        summary = dataset_summary(con)
        checks = leakage_checks(con)
        print(f"Cutoffs: {stats['first_cutoff']} .. {stats['last_cutoff']} "
              f"(holdout from {stats['holdout_start']})")
        print(f"Rows: {stats['rows']:,}  splits={stats['splits']}")
        print(f"Churn rate: {summary['churn_rate']:.2%} "
              f"({summary['churned']:,}/{summary['total_rows']:,})")
        for c in checks:
            print(f"  [{c['status']}] {c['check']}  ({c['value']}) {c['detail']}")
        fails = [c for c in checks if c["status"] == "FAIL"]
        return 1 if fails else 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())