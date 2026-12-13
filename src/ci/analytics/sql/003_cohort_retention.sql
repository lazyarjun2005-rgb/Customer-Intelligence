-- 003_cohort_retention.sql
-- Purpose : acquisition-month cohorts and month-over-month retention matrix.
-- Produces: cohort_retention
--
-- Definitions (see docs/ANALYTICS_METHODOLOGY.md):
--   cohort_month    = month of the customer's FIRST qualifying purchase
--                     (orders.status <> 'Cancelled')
--   activity_month  = any month in which the customer placed a qualifying purchase
--   month_offset    = whole months between cohort_month and activity_month
--   retention_pct   = active_customers in offset / cohort_size * 100
--   month_offset 0  = acquisition month itself (retention is 100% by construction)
--
-- Cohort month and activity month both use the SAME definition of a qualifying
-- order (non-cancelled) and the same date basis (orders.created_at), so the
-- matrix is internally consistent.

WITH first_purchase AS (
    SELECT
        user_id,
        CAST(DATE_TRUNC('month', MIN(created_at)) AS DATE) AS cohort_month
    FROM orders
    WHERE status <> 'Cancelled'
    GROUP BY user_id
),
activity AS (
    SELECT DISTINCT
        user_id,
        CAST(DATE_TRUNC('month', created_at) AS DATE) AS activity_month
    FROM orders
    WHERE status <> 'Cancelled'
),
cohort_sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT
    f.cohort_month,
    s.cohort_size,
    a.activity_month,
    DATE_DIFF('month', f.cohort_month, a.activity_month) AS month_offset,
    COUNT(DISTINCT f.user_id)                             AS active_customers,
    ROUND(100.0 * COUNT(DISTINCT f.user_id) / s.cohort_size, 2) AS retention_pct
FROM first_purchase f
JOIN activity a  USING (user_id)
JOIN cohort_sizes s USING (cohort_month)
GROUP BY 1, 2, 3, 4
ORDER BY 1, 4