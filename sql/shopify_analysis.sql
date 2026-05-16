- ────────────────────────────────────────────────────────────
-- 1. REVENUE OVERVIEW
-- ────────────────────────────────────────────────────────────

-- Monthly revenue & order volume (completed orders only)
SELECT
    strftime('%Y-%m', order_date)   AS month,
    COUNT(*)                        AS total_orders,
    ROUND(SUM(total), 2)            AS gross_revenue,
    ROUND(AVG(total), 2)            AS avg_order_value,
    ROUND(SUM(subtotal), 2)         AS product_revenue,
    ROUND(SUM(shipping), 2)         AS shipping_revenue
FROM   orders
WHERE  status = 'completed'
GROUP BY 1
ORDER BY 1;


-- Year-over-year revenue comparison
SELECT
    strftime('%Y', order_date)      AS year,
    COUNT(*)                        AS orders,
    ROUND(SUM(total), 2)            AS revenue,
    ROUND(AVG(total), 2)            AS aov
FROM   orders
WHERE  status = 'completed'
GROUP BY 1
ORDER BY 1;


-- ────────────────────────────────────────────────────────────
-- 2. PRODUCT PERFORMANCE
-- ────────────────────────────────────────────────────────────

-- Top 10 products by revenue
SELECT
    p.product_name,
    p.category,
    SUM(li.quantity)                        AS units_sold,
    ROUND(SUM(li.line_total), 2)            AS total_revenue,
    ROUND(AVG(li.unit_price), 2)            AS avg_selling_price,
    ROUND(AVG(li.discount_pct), 1)          AS avg_discount_pct
FROM   line_items li
JOIN   orders     o  ON li.order_id    = o.order_id
JOIN   products   p  ON li.product_id  = p.product_id
WHERE  o.status = 'completed'
GROUP BY p.product_id
ORDER BY total_revenue DESC
LIMIT 10;


-- Revenue & margin by category
SELECT
    p.category,
    COUNT(DISTINCT o.order_id)              AS orders,
    SUM(li.quantity)                        AS units_sold,
    ROUND(SUM(li.line_total), 2)            AS revenue,
    ROUND(SUM(li.quantity * p.cost), 2)     AS cogs,
    ROUND(SUM(li.line_total)
          - SUM(li.quantity * p.cost), 2)   AS gross_profit,
    ROUND((SUM(li.line_total)
          - SUM(li.quantity * p.cost))
          / SUM(li.line_total) * 100, 1)    AS gross_margin_pct
FROM   line_items li
JOIN   orders     o  ON li.order_id   = o.order_id
JOIN   products   p  ON li.product_id = p.product_id
WHERE  o.status = 'completed'
GROUP BY p.category
ORDER BY revenue DESC;


-- ────────────────────────────────────────────────────────────
-- 3. CUSTOMER SEGMENTATION  (RFM)
-- ────────────────────────────────────────────────────────────

-- Step 1: compute raw RFM metrics (reference date = 2025-01-01)
WITH rfm_raw AS (
    SELECT
        c.customer_id,
        c.first_name || ' ' || c.last_name   AS customer_name,
        c.region,
        c.channel,
        CAST(julianday('2025-01-01')
             - julianday(MAX(o.order_date))
             AS INTEGER)                       AS recency_days,
        COUNT(DISTINCT o.order_id)             AS frequency,
        ROUND(SUM(o.total), 2)                 AS monetary
    FROM   customers c
    JOIN   orders    o ON c.customer_id = o.customer_id
    WHERE  o.status = 'completed'
    GROUP BY c.customer_id
),
-- Step 2: score each dimension 1-5 using NTILE
rfm_scores AS (
    SELECT *,
        NTILE(5) OVER (ORDER BY recency_days  DESC) AS r_score,  -- lower recency = better
        NTILE(5) OVER (ORDER BY frequency     ASC)  AS f_score,
        NTILE(5) OVER (ORDER BY monetary      ASC)  AS m_score
    FROM rfm_raw
),
-- Step 3: label segments
rfm_labeled AS (
    SELECT *,
        (r_score + f_score + m_score)               AS rfm_total,
        CASE
            WHEN r_score >= 4 AND f_score >= 4       THEN 'Champions'
            WHEN r_score >= 3 AND f_score >= 3       THEN 'Loyal Customers'
            WHEN r_score >= 4 AND f_score <= 2       THEN 'Recent Customers'
            WHEN r_score <= 2 AND f_score >= 3       THEN 'At-Risk'
            WHEN r_score <= 2 AND f_score <= 2
             AND m_score >= 4                        THEN 'Cant Lose Them'
            WHEN r_score = 1                         THEN 'Lost'
            ELSE 'Potential Loyalists'
        END AS segment
    FROM rfm_scores
)
SELECT
    segment,
    COUNT(*)                          AS customers,
    ROUND(AVG(recency_days), 0)       AS avg_recency_days,
    ROUND(AVG(frequency), 1)          AS avg_orders,
    ROUND(AVG(monetary), 2)           AS avg_ltv,
    ROUND(SUM(monetary), 2)           AS total_revenue
FROM rfm_labeled
GROUP BY segment
ORDER BY total_revenue DESC;


-- ────────────────────────────────────────────────────────────
-- 4. COHORT RETENTION ANALYSIS
-- ────────────────────────────────────────────────────────────

WITH first_order AS (
    SELECT
        customer_id,
        MIN(strftime('%Y-%m', order_date))  AS cohort_month
    FROM   orders
    WHERE  status = 'completed'
    GROUP BY customer_id
),
orders_with_cohort AS (
    SELECT
        o.customer_id,
        fo.cohort_month,
        strftime('%Y-%m', o.order_date)     AS order_month
    FROM   orders o
    JOIN   first_order fo ON o.customer_id = fo.customer_id
    WHERE  o.status = 'completed'
),
cohort_data AS (
    SELECT
        cohort_month,
        order_month,
        COUNT(DISTINCT customer_id)          AS active_customers
    FROM   orders_with_cohort
    GROUP BY 1, 2
),
cohort_sizes AS (
    SELECT cohort_month, active_customers AS cohort_size
    FROM   cohort_data
    WHERE  cohort_month = order_month
)
SELECT
    cd.cohort_month,
    cs.cohort_size,
    cd.order_month,
    cd.active_customers,
    ROUND(cd.active_customers * 100.0 / cs.cohort_size, 1) AS retention_pct
FROM   cohort_data cd
JOIN   cohort_sizes cs ON cd.cohort_month = cs.cohort_month
ORDER BY cd.cohort_month, cd.order_month
LIMIT 200;


-- ────────────────────────────────────────────────────────────
-- 5. ACQUISITION CHANNEL PERFORMANCE
-- ────────────────────────────────────────────────────────────

SELECT
    c.channel,
    COUNT(DISTINCT c.customer_id)           AS customers_acquired,
    COUNT(DISTINCT o.order_id)              AS total_orders,
    ROUND(SUM(o.total), 2)                  AS total_revenue,
    ROUND(SUM(o.total)
          / COUNT(DISTINCT c.customer_id), 2)  AS revenue_per_customer,
    ROUND(COUNT(DISTINCT o.order_id) * 1.0
          / COUNT(DISTINCT c.customer_id), 2)  AS orders_per_customer
FROM   customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
                   AND o.status = 'completed'
GROUP BY c.channel
ORDER BY revenue_per_customer DESC;


-- ────────────────────────────────────────────────────────────
-- 6. REGIONAL SALES BREAKDOWN
-- ────────────────────────────────────────────────────────────

SELECT
    c.region,
    COUNT(DISTINCT c.customer_id)   AS customers,
    COUNT(DISTINCT o.order_id)      AS orders,
    ROUND(SUM(o.total), 2)          AS revenue,
    ROUND(AVG(o.total), 2)          AS aov,
    ROUND(SUM(o.total)
          / COUNT(DISTINCT c.customer_id), 2) AS revenue_per_customer
FROM   customers c
JOIN   orders    o ON c.customer_id = o.customer_id
WHERE  o.status = 'completed'
GROUP BY c.region
ORDER BY revenue DESC;


-- ────────────────────────────────────────────────────────────
-- 7. REFUND ANALYSIS
-- ────────────────────────────────────────────────────────────

SELECT
    p.category,
    COUNT(CASE WHEN o.status = 'refunded' THEN 1 END)   AS refunded_orders,
    COUNT(*)                                             AS total_orders,
    ROUND(COUNT(CASE WHEN o.status = 'refunded' THEN 1 END) * 100.0
          / COUNT(*), 1)                                 AS refund_rate_pct,
    ROUND(SUM(CASE WHEN o.status = 'refunded'
                   THEN o.total ELSE 0 END), 2)          AS refund_value
FROM   orders    o
JOIN   line_items li ON o.order_id   = li.order_id
JOIN   products   p  ON li.product_id = p.product_id
GROUP BY p.category
ORDER BY refund_rate_pct DESC;
