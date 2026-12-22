# Databricks notebook source
"""Olist v1. Shared dimensions, four fact tables. No changes to Silver."""
import json
ns='workspace.commercemind.'
def create(name,query):
    spark.sql(f"CREATE TABLE IF NOT EXISTS {ns}{name} USING DELTA AS "+query.replace('@',ns))

create('dim_customers',"""
SELECT customer_unique_id AS customer_key, customer_city AS latest_city,
 customer_state AS latest_state, customer_zip_code_prefix AS latest_zip_prefix
FROM @silver_customers JOIN @silver_orders USING(customer_id)
QUALIFY row_number() OVER (PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp DESC, order_id DESC)=1""")
create('dim_products',"""
SELECT product_id AS product_key,product_category_name,product_category_name_english,
 product_name_length,product_description_length,product_photos_qty,product_weight_g,
 product_length_cm,product_height_cm,product_width_cm FROM @silver_products""")
create('dim_sellers',"""
SELECT seller_id AS seller_key,seller_city,seller_state,seller_zip_code_prefix FROM @silver_sellers""")
create('dim_date',"""
WITH dates AS (SELECT explode(sequence(DATE'2016-01-01',DATE'2018-12-31',INTERVAL 1 DAY)) AS d)
SELECT d AS date_key,year(d) AS calendar_year,quarter(d) AS calendar_quarter,
 month(d) AS month_number,date_format(d,'yyyy-MM') AS year_month,
 date_format(d,'EEEE') AS weekday_name,dayofweek(d) IN (1,7) AS is_weekend FROM dates""")
# COMMAND ----------
create('fact_orders',"""
WITH items AS (SELECT order_id,count(*) AS item_count,sum(price) AS merchandise_brl,
 sum(freight_value) AS freight_brl FROM @silver_order_items GROUP BY order_id),
payments AS (SELECT order_id,count(*) AS payment_count,sum(payment_value) AS paid_brl
 FROM @silver_order_payments GROUP BY order_id)
SELECT o.order_id,c.customer_unique_id AS customer_key,c.customer_city AS purchase_city,
 c.customer_state AS purchase_state,c.customer_zip_code_prefix AS purchase_zip_prefix,
 o.order_status,o.order_purchase_timestamp,date(o.order_purchase_timestamp) AS purchase_date_key,
 date(o.order_delivered_customer_date) AS delivery_date_key,date(o.order_estimated_delivery_date) AS estimated_date_key,
 o.delivery_before_carrier,o.delivered_missing_date,o.has_reviews,
 coalesce(i.item_count,0) AS item_count,i.merchandise_brl,i.freight_brl,
 coalesce(p.payment_count,0) AS payment_count,p.paid_brl,
 CASE WHEN o.order_status='delivered' AND NOT o.delivery_before_carrier
 THEN datediff(o.order_delivered_customer_date,o.order_purchase_timestamp) END AS delivery_days,
 CASE WHEN o.order_status='delivered' AND NOT o.delivery_before_carrier
 THEN date(o.order_delivered_customer_date)>date(o.order_estimated_delivery_date) END AS is_late
FROM @silver_orders o JOIN @silver_customers c USING(customer_id)
LEFT JOIN items i USING(order_id) LEFT JOIN payments p USING(order_id)""")
create('fact_order_items',"""
SELECT i.order_id,i.order_item_id,o.customer_key,o.purchase_date_key,
 i.product_id AS product_key,i.seller_id AS seller_key,i.price AS merchandise_brl,
 i.freight_value AS freight_brl,i.shipping_limit_date
FROM @silver_order_items i JOIN @fact_orders o USING(order_id)""")
create('fact_payments',"""
SELECT p.order_id,p.payment_sequential,o.customer_key,o.purchase_date_key,
 p.payment_type,p.payment_installments,p.payment_value AS paid_brl,p.zero_payment,p.zero_installments
FROM @silver_order_payments p JOIN @fact_orders o USING(order_id)""")
create('fact_reviews',"""
SELECT r.order_id,r.review_id,o.customer_key,o.purchase_date_key,
 date(r.review_creation_date) AS review_date_key,r.review_score,
 r.review_comment_message IS NOT NULL AS has_comment,r.review_answer_timestamp
FROM @silver_order_reviews r JOIN @fact_orders o USING(order_id)""")
# COMMAND ----------
spec={
'dim_customers':('customer_key',96096),'dim_products':('product_key',32951),
'dim_sellers':('seller_key',3095),'dim_date':('date_key',1096),
'fact_orders':('order_id',99441),'fact_order_items':('order_id,order_item_id',112650),
'fact_payments':('order_id,payment_sequential',103886),'fact_reviews':('order_id,review_id',99224)}
report={}
for t,(keys,expected) in spec.items():
    joins=''
    if t.startswith('fact'):
        joins=' JOIN @dim_customers c ON c.customer_key=f.customer_key JOIN @dim_date d ON d.date_key=f.purchase_date_key'
        if t=='fact_order_items':
            joins+=' JOIN @dim_sellers s ON f.seller_key=s.seller_key JOIN @dim_products p ON f.product_key=p.product_key'
    where=' AND '.join('f.'+k+' IS NOT NULL' for k in keys.split(','))
    query=f"SELECT count(*),count(distinct struct({keys})) FROM @{t} f {joins} WHERE {where}"
    row=spark.sql(query.replace('@',ns)).first()
    assert row[0]==row[1]==expected,(t,row)
    report[t]=row[0]
for t,key in [('fact_orders','delivery_date_key'),('fact_orders','estimated_date_key'),('fact_reviews','review_date_key')]:
    assert spark.sql(f'SELECT count(*) FROM {ns}{t} f LEFT ANTI JOIN {ns}dim_date d ON f.{key}=d.date_key WHERE f.{key} IS NOT NULL').first()[0]==0
for name,field,expected in [('fact_orders','paid_brl',1600887212),('fact_payments','paid_brl',1600887212),
 ('fact_orders','merchandise_brl',1359164370),('fact_order_items','merchandise_brl',1359164370),
 ('fact_orders','freight_brl',225190954),('fact_order_items','freight_brl',225190954)]:
    cents=spark.sql(f'SELECT sum({field})*100 FROM {ns}{name}').first()[0]
    assert cents==expected,(name,field,cents)
    report[name+'.'+field+'_cents']=int(cents)
dbutils.notebook.exit(json.dumps(report))
