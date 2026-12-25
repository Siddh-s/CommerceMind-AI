"""Build an aggregate-only Olist snapshot for local charts."""
from collections import Counter,defaultdict
from decimal import Decimal
import json
from pathlib import Path


def build():
    from validate_gold_qa import rows
    months={r['order_id']:r['order_purchase_timestamp'][:7] for r in rows('olist_orders_dataset.csv')}
    labels={r['product_category_name']:r['product_category_name_english'] for r in rows('product_category_name_translation.csv')}
    products={r['product_id']:r['product_category_name'] for r in rows('olist_products_dataset.csv')}
    sales=Counter()
    ratings=defaultdict(Counter)
    categories=defaultdict(Counter)
    for r in rows('olist_order_items_dataset.csv'):
        month=months[r['order_id']]
        cat=products[r['product_id']]
        value=int(Decimal(r['price'])*100)
        sales[month]+=value
        categories[month[:4]][labels.get(cat,cat or 'Unknown')]+=value
    for r in rows('olist_order_reviews_dataset.csv'):
        ratings[months[r['order_id']][:4]][r['review_score']]+=1
    orders=Counter(months.values())
    monthly=[dict(month=m,orders=orders[m],sales=sales[m]) for m in sorted(orders)]
    gold=json.loads(Path('gold_counts.json').read_text())
    assert sum(orders.values())==gold['fact_orders']
    assert sum(sales.values())==gold['fact_orders.merchandise_brl_cents']
    assert sum(sum(c.values()) for c in ratings.values())==gold['fact_reviews']
    return dict(months=monthly,ratings=ratings,categories=categories)


def aggregate(data,period):
    prefix='' if period=='All years' else period
    months=[r for r in data['months'] if r['month'].startswith(prefix)]
    counts,cats=Counter(),Counter()
    for y in data['ratings']:
        if y.startswith(prefix):
            counts.update(data['ratings'][y])
            cats.update(data['categories'][y])
    n=sum(counts.values())
    return dict(months=months,ratings=counts,categories=cats,orders=sum(m['orders'] for m in months),
                sales=sum(m['sales'] for m in months)/100, reviews=n,
                rating=sum(int(k)*v for k,v in counts.items())/n,low=100*(counts['1']+counts['2'])/n)


if __name__=='__main__':
    Path('dashboard_snapshot.json').write_text(json.dumps(build(),indent=2,sort_keys=True)+'\n')
