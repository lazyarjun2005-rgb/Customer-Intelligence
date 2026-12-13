-- 001_customer_rfm.sql
-- Purpose : one row per customer with Recency / Frequency / Monetary + RFM scores
--           and a rule-based segment label.
-- Produces: customer_rfm
-- Tokens  : {{analysis_date}}  (injected by ci.analytics.rfm)
--
-- Definitions (see docs/ANALYTICS_METHODOLOGY.md):
--   * qualifying order  = orders.status <> 'Cancelled'   (activity / recency / frequency)
--   * net value          = order_items.sale_price summed over items whose status
--                          is NOT 'Cancelled' and NOT 'Returned'  (revenue)
--   * monetary           = net value (returns are reversed using sale_price as the
--                          value proxy; there is no refund-amount field in the data)
--   * recency_days       = analysis_date - last qualifying purchase date
--   * tenure_days        = analysis_date - account creation date (users.created_at)
--   * r/f/m scores       = NTILE(5) among purchasers only (5 = best)
--
-- Customers with no qualifying purchase are kept (is_purchaser = false) with NULL
-- scores and segment 'Never Purchased'.

WITH qualifying_orders AS (
    SELECT order_id, user_id, created_at
    FROM orders
    WHERE status <> 'Cancelled'
),
order_agg AS (
    SELECT
        user_id,
        COUNT(*)            AS frequency,
        MIN(created_at)     AS first_purchase_at,
        MAX(created_at)     AS last_purchase_at
    FROM qualifying_orders
    GROUP BY user_id
),
item_agg AS (
    SELECT
        user_id,
        SUM(sale_price)                                                       AS gross_value,
        SUM(CASE WHEN status = 'Returned' THEN sale_price ELSE 0 END)         AS returned_value,
        COUNT(*)                                                              AS total_items,
        SUM(CASE WHEN status = 'Returned' THEN 1 ELSE 0 END)                  AS returned_items,
        COUNT(DISTINCT product_id)                                            AS distinct_products
    FROM order_items
    WHERE status <> 'Cancelled'
    GROUP BY user_id
),
base AS (
    SELECT
        u.id                                                       AS user_id,
        u.age,
        u.gender,
        u.country,
        u.state,
        u.traffic_source,
        CAST(u.created_at AS DATE)                                 AS signup_date,
        (oa.user_id IS NOT NULL)                                   AS is_purchaser,
        oa.frequency,
        CAST(oa.first_purchase_at AS DATE)                         AS first_purchase_date,
        CAST(oa.last_purchase_at  AS DATE)                         AS last_purchase_date,
        CASE WHEN oa.user_id IS NOT NULL
             THEN DATE_DIFF('day', CAST(oa.last_purchase_at AS DATE),
                            DATE '{{analysis_date}}') END           AS recency_days,
        DATE_DIFF('day', CAST(u.created_at AS DATE),
                  DATE '{{analysis_date}}')                         AS tenure_days,
        CASE WHEN oa.first_purchase_at IS NOT NULL
             THEN DATE_DIFF('day', CAST(oa.first_purchase_at AS DATE),
                            DATE '{{analysis_date}}') END           AS days_since_first_purchase,
        COALESCE(ia.gross_value, 0)                                AS gross_value,
        COALESCE(ia.returned_value, 0)                             AS returned_value,
        COALESCE(ia.gross_value, 0) - COALESCE(ia.returned_value, 0) AS monetary,
        COALESCE(ia.total_items, 0)                                AS total_items,
        COALESCE(ia.returned_items, 0)                             AS returned_items,
        COALESCE(ia.distinct_products, 0)                         AS distinct_products
    FROM users u
    LEFT JOIN order_agg oa ON oa.user_id = u.id
    LEFT JOIN item_agg  ia ON ia.user_id = u.id
),
scored AS (
    SELECT
        *,
        CASE WHEN is_purchaser
             THEN NTILE(5) OVER (PARTITION BY is_purchaser ORDER BY recency_days DESC) END AS r_score,
        CASE WHEN is_purchaser
             THEN NTILE(5) OVER (PARTITION BY is_purchaser ORDER BY frequency    ASC ) END AS f_score,
        CASE WHEN is_purchaser
             THEN NTILE(5) OVER (PARTITION BY is_purchaser ORDER BY monetary     ASC ) END AS m_score
    FROM base
)
SELECT
    s.*,
    CASE WHEN NOT is_purchaser THEN 'Never Purchased'
         WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4            THEN 'Champions'
         WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3            THEN 'Loyal Customers'
         WHEN r_score <= 2 AND f_score >= 4 AND m_score >= 4            THEN 'Cant Lose Them'
         WHEN r_score >= 4 AND f_score >= 3                             THEN 'Potential Loyalists'
         WHEN r_score >= 4 AND f_score  = 1                             THEN 'New Customers'
         WHEN r_score >= 3 AND f_score <= 2                             THEN 'Promising'
         WHEN r_score  = 1 AND f_score <= 2                             THEN 'Lost'
         WHEN r_score <= 2 AND f_score >= 4                             THEN 'At Risk'
         WHEN r_score <= 2 AND f_score <= 2                             THEN 'Hibernating'
         ELSE                                                                'Need Attention'
    END AS segment_label,
    ROUND(r_score::DOUBLE + f_score::DOUBLE + m_score::DOUBLE, 1)      AS rfm_score,
    CASE WHEN frequency > 0 THEN ROUND(monetary / frequency, 2) ELSE 0 END AS avg_order_value,
    CASE WHEN total_items > 0 THEN ROUND(returned_items::DOUBLE / total_items, 4) ELSE 0 END AS return_rate
FROM scored s
