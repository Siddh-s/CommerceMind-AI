"""Compare four live query outputs with independent raw CSV aggregations."""
import csv
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from ask_gold import compile_sql, execute, plan, warehouse

QUESTIONS = [
    'What were the top five product categories by sales in 2017?',
    'How many orders were placed in 2018?',
    'What was the total payment amount by payment method?',
    'What was the average review rating by year?',
]


def rows(name):
    with (Path('local/olist')/name).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def source_results():
    years={r['order_id']:r['order_purchase_timestamp'][:4] for r in rows('olist_orders_dataset.csv')}
    labels={r['product_category_name']:r['product_category_name_english'] for r in rows('product_category_name_translation.csv')}
    products={r['product_id']:r['product_category_name'] for r in rows('olist_products_dataset.csv')}
    sales,payments,scores,counts=Counter(),Counter(),Counter(),Counter()
    for r in rows('olist_order_items_dataset.csv'):
        if years[r['order_id']]=='2017':
            cat=products[r['product_id']]
            sales[labels.get(cat,cat or 'Unknown')]+=Decimal(r['price'])
    for r in rows('olist_order_payments_dataset.csv'):
        payments[r['payment_type']]+=Decimal(r['payment_value'])
    for r in rows('olist_order_reviews_dataset.csv'):
        year=years[r['order_id']]
        scores[year]+=int(r['review_score'])
        counts[year]+=1
    return [sales.most_common(5),[(sum(y=='2018' for y in years.values()),)],
            payments.most_common(),[(y,(Decimal(scores[y])/counts[y]).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) for y in sorted(scores)]]


def validate(plans):
    expected=source_results()
    wh=warehouse()
    checks=[]
    for q,values in zip(QUESTIONS,expected):
        choice=plans[q]
        data=execute(q,choice,wh['id'])
        assert len(data)==len(values),(q,data)
        for row,ref in zip(data,values):
            assert len(row)==len(ref) and all(str(x)==v if isinstance(x,str) else Decimal(v)==x for v,x in zip(row.values(),ref)),(row,ref)
        checks.append(dict(question=q,sql=compile_sql(q,choice),rows=data))
        print(q,data,flush=True)
    Path('gold_qa_validation.json').write_text(json.dumps(checks,indent=2)+'\n')


if __name__=='__main__':
    validate({q:plan(q) for q in QUESTIONS})
