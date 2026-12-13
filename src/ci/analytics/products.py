"""Product & category analytics -> ``product_analytics``, ``category_analytics``.

The category roll-up is computed from the product-grain table by summing
*measures* (units, values, cost). ``orders`` is deliberately NOT summed across
products because one order can contain several products of the same category.
"""
from __future__ import annotations

import duckdb

from ci.analytics.db import build_table, build_table_sql

_CATEGORY_SQL = """
SELECT
    category,
    department,
    COUNT(*)                          AS products,
    SUM(gross_units)                  AS gross_units,
    SUM(net_units)                    AS net_units,
    SUM(returned_units)               AS returned_units,
    ROUND(SUM(gross_sales), 2)        AS gross_sales,
    ROUND(SUM(net_sales), 2)          AS net_sales,
    ROUND(SUM(cogs), 2)               AS cogs,
    ROUND(SUM(net_sales) - SUM(cogs), 2) AS gross_margin,
    CASE WHEN SUM(net_sales) > 0
         THEN ROUND(100.0 * (SUM(net_sales) - SUM(cogs)) / SUM(net_sales), 2) END AS gross_margin_pct,
    CASE WHEN SUM(gross_units) > 0
         THEN ROUND(SUM(returned_units)::DOUBLE / SUM(gross_units), 4) END AS return_rate,
    RANK() OVER (ORDER BY SUM(net_sales) DESC) AS revenue_rank
FROM product_analytics
GROUP BY category, department
ORDER BY net_sales DESC
"""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    products = build_table(con, "product_analytics", "004_product_analytics.sql")
    categories = build_table_sql(con, "category_analytics", _CATEGORY_SQL)
    return {"product_analytics": products, "category_analytics": categories}