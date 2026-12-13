-- 005_customer_metrics.sql
-- Purpose : per-customer summary used for spending distribution, frequency
--           analysis and behaviour, with spend deciles and frequency buckets.
-- Produces: customer_analytics
-- Tokens  : {{analysis_date}}
--
-- Definitions:
--   orders        = qualifying (non-cancelled) orders, lifetime
--   net_value     = SUM(sale_price) over non-cancelled, non-returned items
--   gross_value   = SUM(sale_price) over non-cancelled items (includes returns)
--   aov           = net_value / orders
--   monetary_decile = NTILE(10) among purchasers by net_value (10 = top spenders)
--   frequency_bucket = 1 / 2 / 3-4 / 5+ qualifying orders

WITH qualifying_orders AS (
    SELECT order_id, user_id, created_at
    FROM orders
    WHERE status <> 'Cancelled'
),
ord AS (
    SELECT user_id, COUNT(*) AS orders, MIN(created_at) AS first_at, MAX(created_at) AS last_at
    FROM qualifying_orders
    GROUP BY user_id
),
val AS (
    SELECT
        user_id,
        SUM(CASE WHEN status <> 'Returned' THEN sale_price ELSE 0 END) AS net_value,
        SUM(sale_price)                                               AS gross_value
    FROM order_items
    WHERE status <> 'Cancelled'
    GROUP BY user_id
),
base AS (
    SELECT
        u.id                                AS user_id,
        u.age,
        u.gender,
        u.country,
        u.state,
        u.traffic_source,
        CAST(u.created_at AS DATE)          AS signup_date,
        (o.user_id IS NOT NULL)             AS is_purchaser,
        o.orders,
        CAST(o.first_at AS DATE)            AS first_purchase_date,
        CAST(o.last_at  AS DATE)            AS last_purchase_date,
        COALESCE(v.net_value, 0)            AS net_value,
        COALESCE(v.gross_value, 0)          AS gross_value,
        CASE WHEN o.user_id IS NOT NULL
             THEN DATE_DIFF('day', CAST(o.last_at AS DATE), DATE '{{analysis_date}}') END AS recency_days,
        DATE_DIFF('day', CAST(u.created_at AS DATE), DATE '{{analysis_date}}')           AS tenure_days
    FROM users u
    LEFT JOIN ord o ON o.user_id = u.id
    LEFT JOIN val v ON v.user_id = u.id
)
SELECT
    *,
    CASE WHEN orders > 0 THEN ROUND(net_value / orders, 2) ELSE 0 END AS avg_order_value,
    CASE WHEN is_purchaser
         THEN NTILE(10) OVER (PARTITION BY is_purchaser ORDER BY net_value ASC) END AS monetary_decile,
    CASE WHEN orders IS NULL      THEN 'Never Purchased'
         WHEN orders  = 1         THEN '1'
         WHEN orders  = 2         THEN '2'
         WHEN orders BETWEEN 3 AND 4 THEN '3-4'
         ELSE '5+'
    END AS frequency_bucket
FROM base