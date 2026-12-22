# Databricks notebook source
import json
from pyspark.sql import functions as F
spark.conf.set("spark.sql.session.timeZone","UTC")
profile=json.loads(dbutils.widgets.get('profile'))
tables=profile['tables']
ns='workspace.commercemind.'
def bronze(t):
    return spark.table(ns+'bronze_'+t)

# Check the live snapshot before creating any tables.
queries=[]
for t,m in tables.items():
    keys=m['key'] if m['key']!='*' else ','.join(m['missing'])
    queries.append(f"SELECT '{t}' AS tbl,count(*) AS n,count(distinct struct({keys})) AS unique_keys FROM {ns}bronze_{t}")
for r in spark.sql(' UNION ALL '.join(queries)).collect():
    m=tables[r.tbl]
    assert r.n==m['rows'] and r.n-r.unique_keys==m['extra_key_rows'],(r.tbl,r.n,r.unique_keys)
# COMMAND ----------
def clean(t):
    df=bronze(t)
    if t=='geolocation':
        df=df.dropDuplicates(list(tables[t]['missing']))
    expr=[]
    for col in df.columns:
        c=F.col(col)
        if col.startswith('_'):
            expr.append(c)
            continue
        c=F.when(F.length(F.trim(c))>0,c if col.startswith('review_comment_') else F.trim(c))
        if col.endswith(('_timestamp','_date','_at')):
            c=c.cast('timestamp_ntz')
        elif col in ('payment_value','price','freight_value'):
            c=c.cast('decimal(14,2)')
        elif col in ('geolocation_lat','geolocation_lng'):
            c=c.cast('double')
        elif col in ('order_item_id','review_score','payment_sequential','payment_installments') or (col.startswith('product_') and col.endswith(('_lenght','_qty','_g','_cm'))):
            c=c.cast('int')
        elif col.endswith('_state'):
            c=F.upper(c)
        elif col.endswith('_city') or col in ('order_status','payment_type'):
            c=F.lower(c)
        expr.append(c.alias(col.replace('lenght','length')))
    df=df.select(*expr)
    if t=='orders':
        for child,label in [('order_items','items'),('order_payments','payments'),('order_reviews','reviews')]:
            field='has_'+label
            lookup=bronze(child).select('order_id').distinct().withColumn(field,F.lit(True))
            df=df.join(lookup,'order_id','left').fillna({field:False})
        df=df.withColumn('delivery_before_carrier',F.expr('coalesce(order_delivered_customer_date < order_delivered_carrier_date,false)')).withColumn('delivered_missing_date',F.expr("order_status='delivered' and order_delivered_customer_date is null"))
    if t=='order_payments':
        df=df.withColumn('zero_payment',F.col('payment_value')==0).withColumn('zero_installments',F.col('payment_installments')==0)
    if t=='products':
        df=df.join(bronze('product_category_name_translation').select('product_category_name','product_category_name_english'),'product_category_name','left')
    return df

for t in tables:
    target=ns+'silver_'+t
    if not spark.catalog.tableExists(target):
        clean(t).createOrReplaceTempView('silver_input')
        spark.sql(f'CREATE TABLE IF NOT EXISTS {target} USING DELTA AS SELECT * FROM silver_input')
# COMMAND ----------
extra={'orders':'count_if(delivery_before_carrier), count_if(delivered_missing_date), count_if(not has_items),count_if(not has_payments),count_if(not has_reviews)',
       'order_payments':'count_if(zero_payment),count_if(zero_installments),cast(sum(payment_value)*100 as bigint)',
       'products':'count_if(product_category_name is null),count_if(product_category_name is not null and product_category_name_english is null)',
       'order_reviews':'count_if(review_comment_message is null), count_if(review_score not between 1 and 5)'}
counts={}
for t,m in tables.items():
    target=ns+'silver_'+t
    checks=','+extra[t] if t in extra else ''
    row=list(spark.sql(f'SELECT count(*){checks} FROM {target}').first())
    assert row[0]==m['rows']-m['duplicate_rows'],(t,row)
    counts[t]=row
dbutils.notebook.exit(json.dumps(counts))
