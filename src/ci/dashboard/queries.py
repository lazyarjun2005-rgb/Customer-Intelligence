"""SQL builders and artifact loaders for the dashboard.

Every SQL function returns ``(sql, params)``. Pages pass the pair to
``database.query`` (cached). Keeping SQL here means pages contain no raw SQL and
the queries can be unit-tested against a plain DuckDB connection.

Fact-table aggregation only — no full raw tables are pulled into pandas.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ci.config import DOCS_DIR
from ci.dashboard.config import DATASET_TABLE_ORDER, MODELS_DIR, REPORTS_DIR

_SOURCE_TABLES = DATASET_TABLE_ORDER
_ANALYTICS_TABLES = [
    "customer_rfm", "monthly_revenue", "cohort_retention", "product_analytics",
    "category_analytics", "customer_analytics", "customer_acquisition_monthly",
    "geographic_analytics", "traffic_source_analytics", "churn_training_features",
    "churn_cutoffs", "churn_dataset_metadata",
]


def _spec(sql: str, params: tuple = ()) -> tuple[str, tuple]:
    return sql.strip(), tuple(params)


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
def overview_kpis() -> tuple[str, tuple]:
    return _spec("""
        SELECT
            (SELECT SUM(gross_sales) FROM monthly_revenue)                         AS gross_revenue,
            (SELECT SUM(net_sales)   FROM monthly_revenue)                         AS net_revenue,
            (SELECT COUNT(*)         FROM customer_analytics)                      AS total_customers,
            (SELECT SUM(CASE WHEN is_purchaser THEN 1 ELSE 0 END)
               FROM customer_analytics)                                            AS purchasing_customers,
            (SELECT SUM(orders)      FROM monthly_revenue)                         AS total_orders,
            (SELECT SUM(net_sales) / NULLIF(SUM(orders), 0) FROM monthly_revenue)  AS avg_order_value,
            (SELECT AVG(CASE WHEN orders >= 2 THEN 1.0 ELSE 0 END)
               FROM customer_analytics WHERE is_purchaser)                         AS repeat_rate
    """)


def month_bounds() -> tuple[str, tuple]:
    return _spec("""
        SELECT MIN(month)::DATE AS min_month, MAX(month)::DATE AS max_month
        FROM monthly_revenue
    """)


# ---------------------------------------------------------------------------
# Revenue
# ---------------------------------------------------------------------------
def monthly_revenue(start: str, end: str) -> tuple[str, tuple]:
    return _spec("""
        SELECT month::DATE AS month, orders, gross_sales, returned_value,
               cancelled_value, net_sales, avg_order_value, revenue_growth_pct
        FROM monthly_revenue
        WHERE month::DATE BETWEEN ?::DATE AND ?::DATE
        ORDER BY month
    """, (start, end))


def revenue_kpis(start: str, end: str) -> tuple[str, tuple]:
    return _spec("""
        SELECT SUM(gross_sales) AS gross_sales, SUM(returned_value) AS returned_value,
               SUM(cancelled_value) AS cancelled_value, SUM(net_sales) AS net_sales,
               SUM(orders) AS orders,
               SUM(net_sales) / NULLIF(SUM(orders), 0) AS avg_order_value,
               SUM(returned_value) / NULLIF(SUM(gross_sales), 0) AS return_rate
        FROM monthly_revenue
        WHERE month::DATE BETWEEN ?::DATE AND ?::DATE
    """, (start, end))


def revenue_by_category() -> tuple[str, tuple]:
    return _spec("""
        SELECT category, department, net_sales, net_units, gross_margin_pct, return_rate
        FROM category_analytics
        ORDER BY net_sales DESC
    """)


# ---------------------------------------------------------------------------
# Customers / RFM
# ---------------------------------------------------------------------------
def customer_kpis() -> tuple[str, tuple]:
    return _spec("""
        SELECT SUM(CASE WHEN is_purchaser THEN 1 ELSE 0 END) AS purchasers,
               AVG(CASE WHEN is_purchaser THEN monetary END)        AS avg_monetary,
               AVG(CASE WHEN is_purchaser THEN frequency END)       AS avg_frequency,
               AVG(CASE WHEN is_purchaser THEN recency_days END)    AS avg_recency_days,
               AVG(CASE WHEN is_purchaser THEN avg_order_value END) AS avg_order_value
        FROM customer_rfm
    """)


def rfm_segments() -> tuple[str, tuple]:
    return _spec("""
        SELECT segment_label, COUNT(*) AS customers
        FROM customer_rfm WHERE is_purchaser
        GROUP BY 1 ORDER BY customers DESC
    """)


def rfm_segment_summary() -> tuple[str, tuple]:
    return _spec("""
        SELECT segment_label,
               COUNT(*)                          AS customers,
               ROUND(AVG(recency_days), 1)       AS avg_recency_days,
               ROUND(AVG(frequency), 2)          AS avg_frequency,
               ROUND(AVG(monetary), 2)           AS avg_monetary,
               ROUND(SUM(monetary), 2)           AS total_monetary
        FROM customer_rfm WHERE is_purchaser
        GROUP BY 1 ORDER BY customers DESC
    """)


def frequency_distribution() -> tuple[str, tuple]:
    return _spec("""
        SELECT frequency_bucket, COUNT(*) AS customers, ord FROM (
            SELECT frequency_bucket,
                   CASE frequency_bucket WHEN '1' THEN 1 WHEN '2' THEN 2
                        WHEN '3-4' THEN 3 ELSE 4 END AS ord
            FROM customer_analytics WHERE is_purchaser
        ) GROUP BY 1, 3 ORDER BY 3
    """)


def recency_distribution() -> tuple[str, tuple]:
    return _spec("""
        SELECT bucket, COUNT(*) AS customers, ord FROM (
            SELECT CASE
                     WHEN recency_days <= 30  THEN '0-30'
                     WHEN recency_days <= 90  THEN '31-90'
                     WHEN recency_days <= 180 THEN '91-180'
                     WHEN recency_days <= 365 THEN '181-365'
                     ELSE '365+' END AS bucket,
                   CASE
                     WHEN recency_days <= 30  THEN 1
                     WHEN recency_days <= 90  THEN 2
                     WHEN recency_days <= 180 THEN 3
                     WHEN recency_days <= 365 THEN 4
                     ELSE 5 END AS ord
            FROM customer_rfm WHERE is_purchaser
        ) GROUP BY 1, 3 ORDER BY 3
    """)


def ltv_deciles() -> tuple[str, tuple]:
    return _spec("""
        SELECT monetary_decile,
               COUNT(*)                     AS customers,
               ROUND(AVG(net_value), 2)     AS avg_value,
               ROUND(SUM(net_value), 2)     AS total_value
        FROM customer_analytics
        WHERE is_purchaser AND monetary_decile IS NOT NULL
        GROUP BY 1 ORDER BY 1
    """)


# ---------------------------------------------------------------------------
# Retention / cohorts
# ---------------------------------------------------------------------------
def retention_kpis() -> tuple[str, tuple]:
    return _spec("""
        SELECT COUNT(DISTINCT cohort_month) AS cohorts,
               (SELECT AVG(retention_pct) FROM cohort_retention WHERE month_offset = 1) AS m1_retention,
               (SELECT AVG(retention_pct) FROM cohort_retention WHERE month_offset = 3) AS m3_retention,
               (SELECT AVG(cohort_size) FROM
                   (SELECT DISTINCT cohort_month, cohort_size FROM cohort_retention)) AS avg_cohort_size
        FROM cohort_retention
    """)


def acquisition_trend(start: str, end: str) -> tuple[str, tuple]:
    return _spec("""
        SELECT month::DATE AS month, new_customers, returning_customers, active_customers
        FROM customer_acquisition_monthly
        WHERE month::DATE BETWEEN ?::DATE AND ?::DATE
        ORDER BY month
    """, (start, end))


def cohort_matrix(max_offset: int = 12) -> tuple[str, tuple]:
    return _spec("""
        SELECT cohort_month::DATE AS cohort_month, cohort_size,
               month_offset, retention_pct
        FROM cohort_retention
        WHERE month_offset <= ?
        ORDER BY cohort_month, month_offset
    """, (int(max_offset),))


def retention_curve(max_offset: int = 12) -> tuple[str, tuple]:
    return _spec("""
        SELECT month_offset, ROUND(AVG(retention_pct), 2) AS avg_retention
        FROM cohort_retention WHERE month_offset <= ?
        GROUP BY 1 ORDER BY 1
    """, (int(max_offset),))


def orders_distribution() -> tuple[str, tuple]:
    return _spec("""
        SELECT orders AS n_orders, COUNT(*) AS customers
        FROM customer_analytics WHERE is_purchaser
        GROUP BY 1 ORDER BY 1
    """)


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
def top_products(limit: int = 20, category: str | None = None,
                 department: str | None = None) -> tuple[str, tuple]:
    where, params = [], []
    if category:
        where.append("category = ?")
        params.append(category)
    if department:
        where.append("department = ?")
        params.append(department)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    sql = f"""
        SELECT product_name, category, department, net_sales, net_units,
               gross_margin_pct, return_rate
        FROM product_analytics{clause}
        ORDER BY net_sales DESC
        LIMIT ?
    """
    return _spec(sql, (*params, int(limit)))


def category_performance() -> tuple[str, tuple]:
    return _spec("""
        SELECT category, department, products, net_units, net_sales,
               gross_margin_pct, return_rate
        FROM category_analytics ORDER BY net_sales DESC
    """)


def department_performance() -> tuple[str, tuple]:
    return _spec("""
        SELECT department, COUNT(*) AS products, SUM(net_units) AS net_units,
               ROUND(SUM(net_sales), 2) AS net_sales,
               ROUND(SUM(gross_margin), 2) AS gross_margin,
               ROUND(100.0 * SUM(gross_margin) / NULLIF(SUM(net_sales), 0), 2) AS gross_margin_pct
        FROM category_analytics GROUP BY 1 ORDER BY net_sales DESC
    """)


def product_kpis() -> tuple[str, tuple]:
    return _spec("""
        SELECT COUNT(*) AS products_with_sales, SUM(net_units) AS net_units,
               ROUND(SUM(net_sales), 2) AS net_sales,
               ROUND(SUM(gross_margin), 2) AS gross_margin,
               ROUND(AVG(gross_margin_pct), 2) AS avg_margin_pct,
               ROUND(AVG(return_rate), 4) AS avg_return_rate
        FROM product_analytics
    """)


def category_options() -> tuple[str, tuple]:
    return _spec("SELECT DISTINCT category FROM category_analytics ORDER BY category")


def department_options() -> tuple[str, tuple]:
    return _spec("SELECT DISTINCT department FROM category_analytics ORDER BY department")


# ---------------------------------------------------------------------------
# Geography / acquisition
# ---------------------------------------------------------------------------
def country_performance() -> tuple[str, tuple]:
    return _spec("""
        SELECT country, customers, purchasers, orders, net_sales, net_sales_per_purchaser
        FROM geographic_analytics ORDER BY net_sales DESC
    """)


def traffic_performance() -> tuple[str, tuple]:
    return _spec("""
        SELECT traffic_source, customers, purchasers, orders, net_sales, repeat_purchase_rate
        FROM traffic_source_analytics ORDER BY net_sales DESC
    """)


def country_options() -> tuple[str, tuple]:
    return _spec("SELECT country FROM geographic_analytics ORDER BY net_sales DESC")


def traffic_options() -> tuple[str, tuple]:
    return _spec("SELECT traffic_source FROM traffic_source_analytics ORDER BY net_sales DESC")


# ---------------------------------------------------------------------------
# Data quality / provenance
# ---------------------------------------------------------------------------
def dataset_date_range() -> tuple[str, tuple]:
    return _spec("""
        SELECT MIN(created_at)::DATE AS min_date, MAX(created_at)::DATE AS max_date,
               COUNT(*) AS order_rows
        FROM orders
    """)


def source_row_counts() -> tuple[str, tuple]:
    parts = [f"SELECT '{t}' AS table_name, COUNT(*) AS rows FROM {t}"
             for t in _SOURCE_TABLES]
    return _spec(" UNION ALL ".join(parts))


def analytics_row_counts() -> tuple[str, tuple]:
    parts = [f"SELECT '{t}' AS table_name, COUNT(*) AS rows FROM {t}"
             for t in _ANALYTICS_TABLES]
    return _spec(" UNION ALL ".join(parts))


def churn_cutoff_summary() -> tuple[str, tuple]:
    return _spec("""
        SELECT split, COUNT(DISTINCT cutoff) AS cutoffs, COUNT(*) AS rows,
               SUM(future_90d_inactive) AS churned,
               ROUND(AVG(future_90d_inactive), 4) AS churn_rate,
               MIN(cutoff)::DATE AS first_cutoff, MAX(cutoff)::DATE AS last_cutoff
        FROM churn_training_features GROUP BY 1 ORDER BY first_cutoff
    """)


# ---------------------------------------------------------------------------
# Markdown / JSON artifact loading (reports, model card)
# ---------------------------------------------------------------------------
def load_text(path: Path) -> str:
    return path.read_text() if Path(path).exists() else ""


def load_churn_metadata() -> dict:
    path = MODELS_DIR / "churn_model_metadata.json"
    return json.loads(path.read_text()) if path.exists() else {}


def load_quality_summary() -> dict:
    """Parse the PASS/WARN/FAIL/INFO summary table from the quality report."""
    text = load_text(DOCS_DIR / "data_quality_report.md")
    summary = {}
    for table in parse_markdown_tables(text):
        if table["headers"][:2] == ["status", "checks"]:
            for row in table["rows"]:
                label = row["status"].replace("✅", "").replace("⚠️", "").replace("❌", "").replace("ℹ️", "").strip()
                try:
                    summary[label] = int(row["checks"])
                except (KeyError, ValueError):
                    continue
    return summary


def _is_separator(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|"):
        return False
    body = s.strip("|").replace(" ", "")
    return bool(body) and set(body) <= set("-:|")


def parse_markdown_tables(text: str) -> list[dict]:
    """Parse GitHub-style markdown tables into [{headers, rows:[dict]}]."""
    lines = text.splitlines()
    tables: list[dict] = []
    i = 0
    while i < len(lines) - 1:
        line = lines[i]
        if line.strip().startswith("|") and _is_separator(lines[i + 1]):
            headers = [h.strip() for h in line.strip().strip("|").split("|")]
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if len(cells) == len(headers):
                    rows.append(dict(zip(headers, cells)))
                j += 1
            tables.append({"headers": headers, "rows": rows})
            i = j
        else:
            i += 1
    return tables


def find_table(tables: list[dict], *required: str) -> dict | None:
    for t in tables:
        headers = t["headers"]
        if all(any(req.lower() in h.lower() for h in headers) for req in required):
            return t
    return None


def load_churn_artifacts() -> dict:
    """Load the model card and the existing reports (no retraining)."""
    return {
        "metadata": load_churn_metadata(),
        "evaluation": parse_markdown_tables(load_text(REPORTS_DIR / "MODEL_EVALUATION.md")),
        "holdout": parse_markdown_tables(load_text(REPORTS_DIR / "HOLDOUT_RESULTS.md")),
        "importance": parse_markdown_tables(load_text(REPORTS_DIR / "MODEL_FEATURE_IMPORTANCE.md")),
        "evaluation_md": load_text(REPORTS_DIR / "MODEL_EVALUATION.md"),
        "holdout_md": load_text(REPORTS_DIR / "HOLDOUT_RESULTS.md"),
        "importance_md": load_text(REPORTS_DIR / "MODEL_FEATURE_IMPORTANCE.md"),
    }