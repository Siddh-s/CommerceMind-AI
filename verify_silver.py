"""Check live Silver aggregates against independent CSV profiling results."""
import json
from pathlib import Path
p=json.loads(Path('profile.json').read_text())
stats=json.loads(Path('silver_counts.json').read_text())
labels={
'orders':['delivery_before_carrier','delivered_missing_date','orders_without_order_items','orders_without_order_payments','orders_without_order_reviews'],
'order_payments':['zero_payment','zero_installments','payment_cents'],
'products':['missing_category','products_without_product_category_name_translation'],
'order_reviews':['missing_message','invalid_rating']}
expected=dict(p['checks'],missing_category=p['tables']['products']['missing']['product_category_name'],missing_message=p['tables']['order_reviews']['missing']['review_comment_message'])
assert stats.keys()==p['tables'].keys()
summary={}
for t,m in p['tables'].items():
    row=stats[t]
    keys=labels.get(t,[])
    assert row==[m['rows']-m['duplicate_rows']]+[expected[k] for k in keys],(t,row)
    summary[t]=dict(bronze=m['rows'],silver=row[0],**dict(zip(keys,row[1:])))
print(sum(r['silver'] for r in summary.values()))
Path('silver_validation.json').write_text(json.dumps(summary,indent=2)+'\n')
