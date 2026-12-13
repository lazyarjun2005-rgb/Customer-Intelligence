-- 006_churn_temporal.sql
-- Purpose : leakage-safe temporal churn dataset. One row per (customer, cutoff)
--           for customers eligible at that cutoff.
-- Produces: churn_training_features
-- Tokens  : {{first_cutoff}} {{last_cutoff}} {{obs_days}} {{label_days}}
--           {{holdout_start}} {{embargo_days}}
--
-- Target: future_90d_inactive (1 = no qualifying purchase in the 90 days AFTER cutoff)
--
-- Leakage controls (see docs/CHURN_LABEL_DEFINITION.md):
--   * eligibility : customer has >= 1 qualifying purchase in [cutoff-180d, cutoff]
--   * all FEATURES use order_items joined to orders with order_date <= cutoff only
--   * the LABEL uses order_date strictly in (cutoff, cutoff+90d] only
--   * user_id is retained for traceability but is NOT a feature
--   * the same qualifying-order definition (orders.status <> 'Cancelled') is used
--     for features, eligibility and the label
--
-- Qualifying order = orders.status <> 'Cancelled'.
-- Net value        = SUM(sale_price) over items not 'Cancelled' and not 'Returned'.

WITH cutoffs AS (
    SELECT unnest(
        generate_series(DATE '{{first_cutoff}}', DATE '{{last_cutoff}}', INTERVAL 1 MONTH)
    )::DATE AS cutoff
),
qual_orders AS (
    SELECT o.order_id, o.user_id, CAST(o.created_at AS DATE) AS order_date
    FROM orders o
    WHERE o.status <> 'Cancelled'
),
fact AS (
    SELECT
        o.order_id,
        o.user_id,
        CAST(o.created_at AS DATE) AS order_date,
        oi.status                  AS item_status,
        oi.sale_price,
        oi.product_id,
        p.category
    FROM order_items oi
    JOIN orders o USING (order_id)
    LEFT JOIN products p ON p.id = oi.product_id
    WHERE o.status <> 'Cancelled'
),
-- Observation-window features (strictly <= cutoff)
obs AS (
    SELECT
        c.cutoff,
        f.user_id,
        COUNT(DISTINCT f.order_id)                                        AS obs_orders,
        SUM(CASE WHEN f.item_status <> 'Returned' THEN f.sale_price ELSE 0 END) AS obs_net_value,
        SUM(CASE WHEN f.item_status = 'Returned' THEN f.sale_price ELSE 0 END)  AS obs_returned_value,
        COUNT(*)                                                          AS obs_items,
        SUM(CASE WHEN f.item_status = 'Returned' THEN 1 ELSE 0 END)       AS obs_returned_items,
        COUNT(DISTINCT f.category)                                        AS obs_categories,
        COUNT(DISTINCT f.product_id)                                      AS obs_products,
        MAX(f.order_date)                                                 AS last_purchase_date
    FROM cutoffs c
    JOIN fact f
      ON f.order_date BETWEEN c.cutoff - INTERVAL {{obs_days}} DAY AND c.cutoff
    GROUP BY 1, 2
),
-- Lifetime-to-cutoff features (strictly <= cutoff)
life AS (
    SELECT
        c.cutoff,
        f.user_id,
        COUNT(DISTINCT f.order_id)                                        AS lifetime_orders,
        SUM(CASE WHEN f.item_status <> 'Returned' THEN f.sale_price ELSE 0 END) AS lifetime_net_value,
        COUNT(*)                                                          AS lifetime_items,
        SUM(CASE WHEN f.item_status = 'Returned' THEN 1 ELSE 0 END)       AS lifetime_returned_items,
        COUNT(DISTINCT f.category)                                        AS lifetime_categories,
        COUNT(DISTINCT f.product_id)                                      AS lifetime_products,
        MIN(f.order_date)                                                 AS first_purchase_date
    FROM cutoffs c
    JOIN fact f
      ON f.order_date <= c.cutoff
    GROUP BY 1, 2
),
-- Label: purchases strictly after cutoff and within the label window
future AS (
    SELECT
        c.cutoff,
        q.user_id,
        COUNT(*) AS future_orders
    FROM cutoffs c
    JOIN qual_orders q
      ON q.order_date > c.cutoff
     AND q.order_date <= c.cutoff + INTERVAL {{label_days}} DAY
    GROUP BY 1, 2
)
SELECT
    o.user_id,
    o.cutoff,
    o.cutoff - INTERVAL {{obs_days}} DAY            AS observation_start,
    o.cutoff                                        AS observation_end,
    o.cutoff + INTERVAL {{label_days}} DAY          AS label_end,
    {{obs_days}}::INT                               AS observation_days,
    {{label_days}}::INT                             AS label_days,

    -- ---- static customer attributes (as of cutoff; no future info) ----
    u.age,
    u.gender,
    u.country,
    u.traffic_source,
    DATE_DIFF('day', CAST(u.created_at AS DATE), o.cutoff) AS tenure_days,

    -- ---- observation-window behavioural features ----
    o.obs_orders                                    AS orders_180d,
    ROUND(o.obs_net_value, 2)                       AS net_value_180d,
    o.obs_items                                     AS items_180d,
    o.obs_categories                                AS categories_180d,
    o.obs_products                                  AS products_180d,
    o.obs_returned_items                            AS returned_items_180d,
    CASE WHEN o.obs_items > 0
         THEN ROUND(o.obs_returned_items::DOUBLE / o.obs_items, 4) ELSE 0 END AS return_rate_180d,
    DATE_DIFF('day', o.last_purchase_date, o.cutoff) AS recency_days,

    -- ---- lifetime-to-cutoff features ----
    l.lifetime_orders,
    ROUND(l.lifetime_net_value, 2)                  AS lifetime_net_value,
    l.lifetime_items,
    l.lifetime_categories,
    l.lifetime_products,
    DATE_DIFF('day', l.first_purchase_date, o.cutoff) AS days_since_first_purchase,
    CASE WHEN l.lifetime_orders > 0
         THEN ROUND(l.lifetime_net_value / l.lifetime_orders, 2) ELSE 0 END AS avg_order_value,

    -- ---- label (future window only) ----
    CASE WHEN COALESCE(fu.future_orders, 0) > 0 THEN 0 ELSE 1 END AS future_90d_inactive,
    COALESCE(fu.future_orders, 0)                   AS future_orders_90d,

    -- ---- chronological split tag ----
    CASE
        WHEN o.cutoff >= DATE '{{holdout_start}}'                                  THEN 'holdout'
        WHEN o.cutoff >= DATE '{{holdout_start}}' - INTERVAL {{embargo_days}} DAY  THEN 'embargo'
        ELSE 'train'
    END AS split

FROM obs o
JOIN life  l ON l.cutoff = o.cutoff AND l.user_id = o.user_id
JOIN users u ON u.id = o.user_id
LEFT JOIN future fu ON fu.cutoff = o.cutoff AND fu.user_id = o.user_id
ORDER BY o.cutoff, o.user_id