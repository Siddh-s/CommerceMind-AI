# Databricks notebook source
# Supply a fresh private link through run_bronze.py.
import base64, hashlib, io, json, os, zipfile
import requests
from pyspark.sql import functions as F

manifest=json.loads(dbutils.widgets.get('manifest'))
scope=dbutils.widgets.get('scope')
folder='/Volumes/workspace/commercemind/landing/olist/v1'
os.makedirs(folder,exist_ok=True)
def sha(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode()

def verified(name,meta):
    path=folder+'/'+name
    if not os.path.exists(path): return False
    with open(path,'rb') as f: return sha(f.read())==meta['sha']

if not all(verified(k,v) for k,v in manifest['files'].items()):
    try:
        response=requests.get(dbutils.secrets.get(scope=scope,key='link').strip(),timeout=90,allow_redirects=False)
    except Exception as exc:
        raise RuntimeError(type(exc).__name__) from None
    assert response.status_code==200, response.status_code
    assert sha(response.content)==manifest['archive']
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        for name,meta in manifest['files'].items():
            data=archive.read(name)
            assert sha(data)==meta['sha']
            path=folder+'/'+name
            if not os.path.exists(path):
                with open(path,'wb') as target: target.write(data)
            with open(path,'rb') as saved: assert sha(saved.read())==meta['sha']
    del response

# COMMAND ----------
tables={}
for name,meta in manifest['files'].items():
    suffix=name.removeprefix('olist_').removesuffix('.csv').removesuffix('_dataset')
    table='workspace.commercemind.bronze_'+suffix
    source='s3://'+manifest['bucket']+'/'+manifest['prefix']+name
    frame=(spark.read.options(header=True,multiLine=True,escape='"',mode='FAILFAST',
                              inferSchema=False, nullValue='__NULL_NOT_IN_SOURCE__')
           .csv(folder+'/'+name))
    assert frame.columns==meta['fields'],name
    raw=(frame.withColumn('_source_file',F.lit(source))
         .withColumn('_source_sha256',F.lit(meta['sha']))
         .withColumn('_ingested_at',F.current_timestamp()))
    if not spark.catalog.tableExists(table):
        raw.createOrReplaceTempView("olist_bronze_input")
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} USING DELTA AS SELECT * FROM olist_bronze_input")
    saved=spark.table(table)
    assert saved.columns==raw.columns,table
    tables[table]=meta
# COMMAND ----------
checks=[]
for table,meta in tables.items():
    checks.append("SELECT '"+table+"' AS tbl, count(*) AS n, count_if(_source_sha256 = '"+meta['sha']+"') AS matched FROM "+table)
counts={}
for row in spark.sql(' UNION ALL '.join(checks)).collect():
    assert row.n==row.matched==tables[row.tbl]['rows'], (row.tbl,row.n,row.matched)
    counts[row.tbl]=row.n
dbutils.notebook.exit(json.dumps(counts))
