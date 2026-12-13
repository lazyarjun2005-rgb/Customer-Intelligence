"""Customer analytics.

Builds:
* ``customer_analytics``            -- per-customer summary (spend decile, freq bucket)
* ``customer_acquisition_monthly``  -- new vs returning customers per month
* ``geographic_analytics``          -- customers / orders / net sales by country
* ``traffic_source_analytics``      -- acquisition source performance

All aggregations are done in DuckDB. Per-user revenue is pre-aggregated to one
row per user before joining to ``users`` so dimension joins never multiply facts.
"""
from __future__ import annotations

import duckdb

from ci.analytics.db import analysis_date, build_table, build_table_sql

_ACQUISITION_SQL = """
WITH first_purchase AS (
    SELECT user_id, CAST(DATE_TRUNC('month', MIN(created_at)) AS DATE) AS cohort_month
    FROM orders WHERE status <> 'Cancelled' GROUP BY user_id
),
activity AS (
    SELECT DISTINCT user_id, CAST(DATE_TRUNC('month', created_at) AS DATE) AS activity_month
    FROM orders WHERE status <> 'Cancelled'
)
SELECT
    a.activity_month AS month,
    COUNT(DISTINCT CASE WHEN f.cohort_month =  a.activity_month THEN a.user_id END) AS new_customers,
    COUNT(DISTINCT CASE WHEN f.cohort_month <  a.activity_month THEN a.user_id END) AS returning_customers,
    COUNT(DISTINCT a.user_id)                                                      AS active_customers
FROM activity a
JOIN first_purchase f USING (user_id)
GROUP BY 1
ORDER BY 1
"""

_GEO_SQL = """
WITH per_user AS (
    SELECT
        o.user_id,
        COUNT(DISTINCT o.order_id) AS orders,
        SUM(CASE WHEN oi.status NOT IN ('Cancelled','Returned') THEN oi.sale_price ELSE 0 END) AS net_sales
    FROM orders o
    JOIN order_items oi USING (order_id)
    WHERE o.status <> 'Cancelled'
    GROUP BY o.user_id
)
SELECT
    u.country,
    COUNT(*)                                                        AS customers,
    SUM(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END)         AS purchasers,
    SUM(COALESCE(p.orders, 0))                                     AS orders,
    ROUND(SUM(COALESCE(p.net_sales, 0)), 2)                        AS net_sales,
    ROUND(SUM(COALESCE(p.net_sales, 0)) / NULLIF(SUM(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END),0), 2) AS net_sales_per_purchaser
FROM users u
LEFT JOIN per_user p ON p.user_id = u.id
GROUP BY u.country
ORDER BY net_sales DESC
"""

_TRAFFIC_SQL = """
WITH per_user AS (
    SELECT
        o.user_id,
        COUNT(DISTINCT o.order_id) AS orders,
        SUM(CASE WHEN oi.status NOT IN ('Cancelled','Returned') THEN oi.sale_price ELSE 0 END) AS net_sales
    FROM orders o
    JOIN order_items oi USING (order_id)
    WHERE o.status <> 'Cancelled'
    GROUP BY o.user_id
)
SELECT
    u.traffic_source,
    COUNT(*)                                                        AS customers,
    SUM(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END)         AS purchasers,
    SUM(COALESCE(p.orders, 0))                                     AS orders,
    ROUND(SUM(COALESCE(p.net_sales, 0)), 2)                        AS net_sales,
    ROUND(SUM(CASE WHEN COALESCE(p.orders,0) >= 2 THEN 1 ELSE 0 END)::DOUBLE
          / NULLIF(SUM(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END),0), 4) AS repeat_purchase_rate
FROM users u
LEFT JOIN per_user p ON p.user_id = u.id
GROUP BY u.traffic_source
ORDER BY net_sales DESC
"""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    ad = analysis_date(con)
    return {
        "customer_analytics": build_table(con, "customer_analytics",
                                          "005_customer_metrics.sql", analysis_date=ad),
        "customer_acquisition_monthly": build_table_sql(
            con, "customer_acquisition_monthly", _ACQUISITION_SQL),
        "geographic_analytics": build_table_sql(con, "geographic_analytics", _GEO_SQL),
        "traffic_source_analytics": build_table_sql(
            con, "traffic_source_analytics", _TRAFFIC_SQL),
    }