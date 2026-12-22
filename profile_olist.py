import csv,json,sqlite3
from pathlib import Path
root=Path('local/olist')
db=sqlite3.connect(':memory:')
def n(query):
    return db.execute('select '+query).fetchone()[0]
profile={}
for name,meta in json.loads((root/'manifest.json').read_text())['files'].items():
    t=name.removeprefix('olist_').removesuffix('_dataset.csv').removesuffix('.csv')
    cols=meta['fields']
    db.execute(f"create table {t} ({','.join(cols)})")
    with (root/name).open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f);assert next(r)==cols
        db.executemany(f"insert into {t} values ({','.join('?' for c in cols)})",r)
    keys=dict(order_items='order_id,order_item_id',order_reviews='review_id,order_id',order_payments='order_id,payment_sequential',geolocation='*').get(t,cols[0])
    count=n('count(*) from '+t)
    assert count==meta['rows']
    blank=dict(zip(cols,db.execute('select '+','.join(f"sum(trim({c})='')" for c in cols)+' from '+t).fetchone()))
    d=profile[t]=dict(rows=count,missing=blank,duplicate_rows=count-n(f'count(*) from (select distinct * from {t})'),key=keys,extra_key_rows=count-n(f'count(*) from (select distinct {keys} from {t})'))
    print(t,d['duplicate_rows'],d['extra_key_rows'],{k:v for k,v in blank.items() if v},flush=True)
checks={}
for child,parent,key in [('orders','customers','customer_id'),('order_items','orders','order_id'),('order_items','products','product_id'),('order_items','sellers','seller_id'),('order_reviews','orders','order_id'),('order_payments','orders','order_id'),('orders','order_items','order_id'),('orders','order_payments','order_id'),('orders','order_reviews','order_id'),('products','product_category_name_translation','product_category_name')]:
    checks[child+'_without_'+parent]=n(f"count(*) from {child} where {key}!='' and {key} not in (select {key} from {parent})")
for label,t,cond in [
('negative_payment','order_payments','cast(payment_value as real)<0'),('zero_payment','order_payments','cast(payment_value as real)=0'),('zero_installments','order_payments','cast(payment_installments as int)=0'),('negative_item','order_items','cast(price as real)<0 or cast(freight_value as real)<0'),('early_delivery','orders',"order_delivered_customer_date!='' and order_delivered_customer_date<order_purchase_timestamp"),('delivery_before_carrier','orders',"order_delivered_customer_date!='' and order_delivered_customer_date<order_delivered_carrier_date"),('delivered_missing_date','orders',"order_status='delivered' and order_delivered_customer_date=''"),('invalid_rating','order_reviews','cast(review_score as int) not between 1 and 5'),('invalid_coords','geolocation','abs(geolocation_lat)>90 or abs(geolocation_lng)>180')]:
    checks[label]=n(f'count(*) from {t} where {cond}')
checks['payment_cents']=n('sum(round(100*payment_value)) from order_payments')
print(checks)
Path('profile.json').write_text(json.dumps(dict(tables=profile,checks=checks),indent=2))
