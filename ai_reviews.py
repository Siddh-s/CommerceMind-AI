# Databricks notebook source
# REVIEW_CLEANER
import json,os,uuid
from pyspark.sql import functions as F
ns='workspace.commercemind.'
expected=json.loads(dbutils.widgets.get('profile'))
source=spark.table(ns+'silver_order_reviews').select('review_id','order_id','review_comment_title','review_comment_message')
facts=spark.table(ns+'fact_reviews').select('review_id','order_id','review_score','review_date_key')
orders=spark.table(ns+'fact_orders').select('order_id')
joined=source.join(facts,['review_id','order_id']).join(orders,'order_id')
# COMMAND ----------
@F.udf('struct<text:string,status:string,masked:boolean>')
def preprocess(a,b):
    return prepare(a,b)

ready=(joined.withColumn('clean',preprocess('review_comment_title','review_comment_message'))
       .where("clean.status='ready'")
       .select(F.sha2(F.concat_ws(':','review_id','order_id'),256).alias('document_id'),
               F.sha2('clean.text',256).alias('text_id'),'review_id','order_id','review_score','review_date_key',
               F.col('clean.text').alias('review_text'),F.col('clean.masked').alias('masked'),
               F.lit('olist_v1').alias('prep_version')))
ready.createOrReplaceTempView('review_input_v1')
# COMMAND ----------
def verify(df):
    r=df.agg(F.count('*'),F.countDistinct('document_id'),F.countDistinct('text_id'),
             F.sum(F.col('masked').cast('int')),
             F.sha2(F.concat_ws('\n',F.sort_array(F.collect_list(F.concat_ws(':','document_id',F.sha2('review_text',256))))),256)).first()
    assert list(r)==[expected[k] for k in ('ready','ready','unique_texts','masked_ready','digest')],list(r)
verify(ready)
spark.sql(f'CREATE TABLE IF NOT EXISTS {ns}ai_review_documents USING DELTA AS SELECT * FROM review_input_v1')
docs=spark.table(ns+'ai_review_documents')
verify(docs)
spark.sql(f"""CREATE TABLE IF NOT EXISTS {ns}ai_review_texts USING DELTA AS
 SELECT text_id,review_text,count(*) AS document_count FROM {ns}ai_review_documents GROUP BY text_id,review_text""")
texts=spark.table(ns+'ai_review_texts')
assert texts.count()==expected['unique_texts']
assert docs.join(texts,['text_id','review_text'],'left_anti').count()==0
assert texts.agg(F.sum('document_count')).first()[0]==expected['ready']
dbutils.notebook.exit(json.dumps(expected))
