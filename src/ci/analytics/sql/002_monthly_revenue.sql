-- 002_monthly_revenue.sql
-- Purpose : monthly revenue and order KPIs with distinct gross / returned /
--           cancelled / net figures and month-over-month growth.
-- Produces: monthly_revenue
--
-- Revenue definitions (see docs/ANALYTICS_METHODOLOGY.md):
--   gross_sales      = SUM(sale_price) for items in non-cancelled orders
--                      (i.e. includes items later returned -- gross before returns)
--   returned_value   = SUM(sale_price) for items whose status = 'Returned'
--   cancelled_value  = SUM(sale_price) for items whose status = 'Cancelled'
--   net_sales        = gross_sales - returned_value
--   orders           = distinct non-cancelled orders
--   active_customers = distinct customers with a non-cancelled order in the month
-- Month is taken from orders.created_at (the canonical order date), not from
-- order_items.created_at (which has synthetic inversions).
--
-- No refund amounts are invented: the value of a returned item is proxied by its
-- sale_price because the dataset has no refund field.

WITH fact AS (
    SELECT
        o.order_id,
        o.user_id,
        o.status                       AS order_status,
        CAST(o.created_at AS DATE)     AS order_date,
        oi.status                      AS item_status,
        oi.sale_price
    FROM orders o
    JOIN order_items oi USING (order_id)
),
monthly AS (
    SELECT
        DATE_TRUNC('month', order_date)                                        AS month,
        COUNT(DISTINCT CASE WHEN order_status <> 'Cancelled' THEN order_id END) AS orders,
        COUNT(DISTINCT CASE WHEN order_status <> 'Cancelled' THEN user_id END)  AS active_customers,
        SUM(CASE WHEN item_status <> 'Cancelled' THEN sale_price ELSE 0 END)    AS gross_sales,
        SUM(CASE WHEN item_status  = 'Returned'  THEN sale_price ELSE 0 END)    AS returned_value,
        SUM(CASE WHEN item_status  = 'Cancelled' THEN sale_price ELSE 0 END)    AS cancelled_value,
        SUM(CASE WHEN item_status <> 'Cancelled' THEN sale_price ELSE 0 END)
          - SUM(CASE WHEN item_status = 'Returned' THEN sale_price ELSE 0 END)  AS net_sales
    FROM fact
    GROUP BY 1
)
SELECT
    month,
    orders,
    active_customers,
    ROUND(gross_sales, 2)                                     AS gross_sales,
    ROUND(returned_value, 2)                                  AS returned_value,
    ROUND(cancelled_value, 2)                                 AS cancelled_value,
    ROUND(net_sales, 2)                                       AS net_sales,
    CASE WHEN orders > 0 THEN ROUND(net_sales / orders, 2) END AS avg_order_value,
    ROUND(100.0 * (net_sales - LAG(net_sales) OVER (ORDER BY month))
          / NULLIF(LAG(net_sales) OVER (ORDER BY month), 0), 2) AS revenue_growth_pct
FROM monthly
ORDER BY month