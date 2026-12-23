"""Independently reconcile the 2017 top-three hybrid example against the CSVs."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from review_clean import prepare, fingerprint
from validate_gold_qa import rows
import agent

QUESTION="What are the top 3 categories by sales in 2017 and what did customers complain about?"


def verify(result):
    orders={r['order_id'] for r in rows('olist_orders_dataset.csv')
            if r['order_purchase_timestamp'].startswith('2017-')}
    names={r['product_category_name']:r['product_category_name_english']
           for r in rows('product_category_name_translation.csv')}
    products={r['product_id']:r['product_category_name'] for r in rows('olist_products_dataset.csv')}
    groups=defaultdict(set)
    totals=Counter()
    for r in rows('olist_order_items_dataset.csv'):
        if r['order_id'] in orders:
            cat=products[r['product_id']]
            group=names.get(cat,cat or 'Unknown')
            groups[r['order_id']].add(group)
            totals[group]+=Decimal(r['price'])
    scores=defaultdict(list)
    docs=defaultdict(dict)
    for r in rows('olist_order_reviews_dataset.csv'):
        categories=groups.get(r['order_id'],set())
        if len(categories)!=1:
            continue
        cat=next(iter(categories))
        score=int(r['review_score'])
        scores[cat].append(score)
        text,status,_=prepare(r['review_comment_title'],r['review_comment_message'])
        if score<=2 and status=='ready':
            docs[cat][fingerprint(r['review_id']+':'+r['order_id'])]=(score,text)
    summary=[]
    assert len(result['categories'])==3
    for (cat,total),section in zip(totals.most_common(3),result['categories']):
        m=section['stats']
        values=scores[cat]
        assert cat==m['category_group'] and Decimal(m['merchandise_brl'])==total
        assert int(m['reviews'])==len(values)
        assert int(m['low_reviews'])==sum(x<=2 for x in values)
        assert Decimal(m['mean_rating'])==(Decimal(sum(values))/len(values)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        assert m['written_low_reviews']==len(docs[cat])
        for finding in section['findings']:
            s=finding['source']
            assert docs[cat][s['document_id']]==(s['stars'],s['text'])
            assert fingerprint(s['text'])==s['text_id']
        summary.append(dict(**m,citations_checked=len(section['findings'])))
    return summary


if __name__=='__main__':
    result=agent.ask(QUESTION,True)
    report=verify(result)
    print(json.dumps(report,indent=2))
