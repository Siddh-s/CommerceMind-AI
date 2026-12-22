SHOW TABLES IN workspace.commercemind LIKE 'silver_*';

-- Inspect both types of delivery issue without editing the records.
SELECT order_id, order_status, order_purchase_timestamp, order_delivered_carrier_date,
       order_delivered_customer_date, delivery_before_carrier, delivered_missing_date
FROM workspace.commercemind.silver_orders
WHERE delivery_before_carrier OR delivered_missing_date
ORDER BY order_purchase_timestamp;

-- Multiple payments can belong to one order.
SELECT payment_type, count(*) AS payments, sum(payment_value) AS total_brl
FROM workspace.commercemind.silver_order_payments
GROUP BY payment_type ORDER BY total_brl DESC;

-- Check which orders have no items, grouped by status.
SELECT order_status, count(*) AS orders_without_items
FROM workspace.commercemind.silver_orders
WHERE NOT has_items GROUP BY order_status ORDER BY orders_without_items DESC;
