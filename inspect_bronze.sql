-- Run in the Databricks SQL editor.
SHOW TABLES IN workspace.commercemind LIKE 'bronze_*';

SELECT order_status, count(*) AS orders
FROM workspace.commercemind.bronze_orders
GROUP BY order_status
ORDER BY orders DESC;

SELECT order_id, order_status, order_purchase_timestamp, _source_file, _ingested_at
FROM workspace.commercemind.bronze_orders
ORDER BY order_purchase_timestamp
LIMIT 10;
