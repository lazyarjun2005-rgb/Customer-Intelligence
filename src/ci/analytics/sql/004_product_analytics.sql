-- 004_product_analytics.sql
-- Purpose : product-level sales, units, cost / margin and return rates.
-- Produces: product_analytics   (category roll-up is built from this in Python)
--
-- Join safety (see docs/ANALYTICS_METHODOLOGY.md):
--   order_items -> orders            : many-to-one on order_id (no multiplication)
--   order_items -> products          : many-to-one on product_id (no multiplication)
--   order_items -> inventory_items   : many-to-one on inventory_item_id (PK, no multiplication)
-- All revenue is computed from order_items (the fact grain). No pre-aggregated
-- table is re-joined, so units and values are not double counted.
--
-- Definitions:
--   gross_units   = items in non-cancelled orders
--   net_units     = items not cancelled and not returned
--   returned_units= items with status 'Returned'
--   gross_sales   = SUM(sale_price) over gross_units
--   net_sales     = SUM(sale_price) over net_units   (gross_sales - returned_value)
--   cogs          = SUM(inventory_items.cost) over net_units
--   gross_margin  = net_sales - cogs
--   return_rate   = returned_units / gross_units

WITH item_fact AS (
    SELECT
        oi.id                AS order_item_id,
        oi.order_id,
        oi.product_id,
        oi.status            AS item_status,
        oi.sale_price,
        ii.cost              AS unit_cost
    FROM order_items oi
    LEFT JOIN inventory_items ii ON ii.id = oi.inventory_item_id
),
agg AS (
    SELECT
        f.product_id,
        COUNT(DISTINCT f.order_id)                                              AS orders,
        SUM(CASE WHEN f.item_status <> 'Cancelled' THEN 1 ELSE 0 END)           AS gross_units,
        SUM(CASE WHEN f.item_status NOT IN ('Cancelled','Returned') THEN 1 ELSE 0 END) AS net_units,
        SUM(CASE WHEN f.item_status = 'Returned' THEN 1 ELSE 0 END)             AS returned_units,
        SUM(CASE WHEN f.item_status <> 'Cancelled' THEN f.sale_price ELSE 0 END) AS gross_sales,
        SUM(CASE WHEN f.item_status NOT IN ('Cancelled','Returned') THEN f.sale_price ELSE 0 END) AS net_sales,
        SUM(CASE WHEN f.item_status = 'Returned' THEN f.sale_price ELSE 0 END)  AS returned_value,
        SUM(CASE WHEN f.item_status NOT IN ('Cancelled','Returned') THEN f.unit_cost ELSE 0 END) AS cogs,
        SUM(CASE WHEN f.item_status NOT IN ('Cancelled','Returned') AND f.unit_cost IS NULL THEN 1 ELSE 0 END) AS net_units_missing_cost
    FROM item_fact f
    GROUP BY f.product_id
)
SELECT
    a.product_id,
    p.name        AS product_name,
    p.category,
    p.department,
    p.brand,
    p.retail_price,
    a.orders,
    a.gross_units,
    a.net_units,
    a.returned_units,
    a.net_units_missing_cost,
    ROUND(a.gross_sales, 2)    AS gross_sales,
    ROUND(a.net_sales, 2)      AS net_sales,
    ROUND(a.returned_value, 2) AS returned_value,
    ROUND(a.cogs, 2)           AS cogs,
    ROUND(a.net_sales - a.cogs, 2) AS gross_margin,
    CASE WHEN a.net_sales > 0 THEN ROUND(100.0 * (a.net_sales - a.cogs) / a.net_sales, 2) END AS gross_margin_pct,
    CASE WHEN a.gross_units > 0 THEN ROUND(a.returned_units::DOUBLE / a.gross_units, 4) END AS return_rate
FROM agg a
JOIN products p ON p.id = a.product_id
ORDER BY a.net_sales DESC