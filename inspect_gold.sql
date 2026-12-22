-- 1. Payment amounts grouped by purchase month, across all order statuses.
-- No payment timestamp is available. This is not recognized revenue.
SELECT d.year_month, count(*) AS orders, count_if(o.payment_count=0) AS missing_payments,
       sum(o.paid_brl) AS recorded_payments_brl
FROM workspace.commercemind.fact_orders o
JOIN workspace.commercemind.dim_date d ON o.purchase_date_key=d.date_key
GROUP BY d.year_month ORDER BY d.year_month;

-- 2. A star query. Each order line matches one row in each dimension.
SELECT d.calendar_year, s.seller_state, c.latest_state AS buyer_latest_state,
       coalesce(p.product_category_name_english,p.product_category_name,'Unknown') AS category,
       count(*) AS items, sum(i.merchandise_brl) AS item_value_brl
FROM workspace.commercemind.fact_order_items i
JOIN workspace.commercemind.dim_date d ON i.purchase_date_key=d.date_key
JOIN workspace.commercemind.dim_customers c ON i.customer_key=c.customer_key
JOIN workspace.commercemind.dim_products p ON i.product_key=p.product_key
JOIN workspace.commercemind.dim_sellers s ON i.seller_key=s.seller_key
GROUP BY 1,2,3,4 ORDER BY item_value_brl DESC LIMIT 20;

-- 3. Average score by review month, including ratings without written comments.
SELECT d.year_month, count(*) AS reviews, round(avg(r.review_score),2) AS avg_rating
FROM workspace.commercemind.fact_reviews r
JOIN workspace.commercemind.dim_date d ON r.review_date_key=d.date_key
GROUP BY d.year_month ORDER BY d.year_month;

-- 4. Recorded payments by method.
SELECT payment_type, count(*) AS payments, sum(paid_brl) AS amount_brl
FROM workspace.commercemind.fact_payments GROUP BY payment_type ORDER BY amount_brl DESC;
