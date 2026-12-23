"""Route a CommerceMind question to Gold SQL, local review RAG or both."""
import argparse
import json
import re
import subprocess

import ask_gold as gold
import rag
from relevance import route as topic


def route(q):
    if not 1 <= len(q.strip()) <= 400:
        raise ValueError("Ask a question of 1 to 400 characters.")
    feedback = re.search(r'complain|complaint|feedback|dissatisf|unhappy|negative|why|what (?:do|did) (?:customers|buyers)|what .*report',q,re.I)
    numbers = re.search(r'\b(how many|how much|count|total|sales|selling|revenue|average|rate|top|rank|most|highest|percentage|by year|by month)\b',q,re.I)
    category = re.search(r'\bcategor(?:y|ies)\b',q,re.I)
    if category and feedback:
        if re.search(r'\b(sales|selling)\b',q,re.I):
            return 'hybrid'
        raise ValueError("For category feedback, ask for top categories by sales and complaints.")
    if feedback and (numbers or re.search(r'\b\d{4}\b',q)):
        raise ValueError("Use a top-selling category question to combine sales and feedback.")
    if re.search(r'\b(orders?|payments?|sales|reviews?|ratings?|revenue|buyers?|freight)\b',q,re.I) and not feedback and not topic(q)[1]:
        return 'sql'
    if not numbers and (feedback or topic(q)[0]):
        return 'reviews'
    return 'sql'


def hybrid_sql(q):
    year,top=gold.filters(q)
    if top and top>5:
        raise ValueError("Choose one to five categories for hybrid search.")
    if re.search(r'\b(profit|highest rated|positive|best rated|monthly|yearly|state|seller|payment|city|weekly|stars?)\b',q,re.I):
        raise ValueError("Use top categories by merchandise sales, optional year, and low-rated complaints.")
    # Use the same category definition and item-level aggregation as Phase 5.
    ranking=gold.compile_sql(q,{'metric':'sales','group':'category'})
    ranking=ranking.rsplit('LIMIT ',1)[0]+f'LIMIT {top or 3}'
    period=f'WHERE year(f.purchase_date_key)={year}' if year else ''
    return f"""WITH ranked AS (
{ranking}
), eligible AS (
 SELECT f.order_id, min({gold.GROUPS['category']}) AS category_group
 FROM {gold.NS}fact_order_items f
 JOIN {gold.NS}dim_products p ON f.product_key=p.product_key
 {period}
 GROUP BY f.order_id
 HAVING count(distinct {gold.GROUPS['category']})=1
), ratings AS (
 SELECT e.category_group, count(*) AS reviews, count_if(r.review_score<=2) AS low_reviews,
 round(avg(r.review_score),2) AS mean_rating,
 to_json(collect_list(CASE WHEN a.document_id IS NOT NULL THEN
 named_struct('doc',a.document_id,'text',a.text_id,'score',r.review_score) END)) AS evidence
 FROM eligible e JOIN ranked t ON t.category_group=e.category_group
 JOIN {gold.NS}fact_reviews r ON r.order_id=e.order_id
 LEFT JOIN {gold.NS}ai_review_documents a ON a.order_id=r.order_id
 AND a.review_id=r.review_id AND r.review_score<=2 AND a.review_score=r.review_score
 GROUP BY e.category_group
)
SELECT t.category_group,t.merchandise_brl,coalesce(r.reviews,0) AS reviews,
 coalesce(r.low_reviews,0) AS low_reviews,r.mean_rating,coalesce(r.evidence,'[]') AS evidence
FROM ranked t LEFT JOIN ratings r ON t.category_group=r.category_group
ORDER BY t.merchandise_brl DESC,t.category_group
LIMIT {top or 3}"""


def allowed_docs(rows):
    eligible={}
    for row in sorted(rows,key=lambda r:r['doc']):
        if row['score'] not in (1,2):
            raise ValueError("Unexpected rating in evidence")
        eligible.setdefault(row['text'],row)
    return eligible


def linked_sources(db,vector,allowed,pattern):
    if not allowed:
        return []
    hits=db.query(ids=list(allowed),query_embeddings=[vector.tolist()],
                  n_results=min(48,len(allowed)),include=['documents','distances','metadatas'])
    if not set(hits['ids'][0]).issubset(allowed):
        raise ValueError("Category mismatch in Chroma results")
    sources=rag.select(hits,6,None,pattern)
    for s in sources:
        ref=allowed[s['text_id']]
        s.update(document_id=ref['doc'],stars=ref['score'])
    return sources


def combine(q,rows):
    from pathlib import Path
    from review_store import ROOT,REV,SIZE,collection
    from sentence_transformers import SentenceTransformer
    path=Path((ROOT/'e5_path.txt').read_text().strip())
    db=collection()
    if db.count()!=SIZE or path.name!=REV:
        raise ValueError("Verify the Chroma snapshot and encoder.")
    encoder=SentenceTransformer(str(path),local_files_only=True)
    hint,pattern=topic(q)
    if not pattern:
        hint="Customers complain about product quality, delivery problems or poor service"
    vector=encoder.encode(['query: '+hint],normalize_embeddings=True)[0]
    for row in rows:
        docs=json.loads(row['evidence'])
        sources=linked_sources(db,vector,allowed_docs(docs),pattern)
        findings=rag.answer("Which specific complaints are reported? "+(hint if pattern else ""),sources)
        stats={k:v for k,v in row.items() if k!='evidence'}
        count=int(stats['reviews'])
        stats['low_pct']=round(100*int(stats['low_reviews'])/count,2) if count else None
        stats['written_low_reviews']=len(docs)
        yield dict(stats=stats,findings=findings)


def ask(q,run=False):
    mode=route(q)
    if mode=='reviews':
        return dict(mode=mode,findings=rag.answer(q,next(rag.retrieve([q],None,6))))
    gold.filters(q)
    if mode=='sql':
        choice=gold.plan(q)
        result=dict(mode=mode,sql=gold.compile_sql(q,choice))
        if run:
            result['rows']=gold.execute(q,choice,gold.warehouse()['id'])
        return result
    result=dict(mode=mode,sql=hybrid_sql(q),scope=(
        'Ranked by merchandise BRL across all statuses. Ratings cover single-category orders only. '
        'Low = 1 or 2 stars. Quotes are examples, not frequency estimates.'))
    if run:
        rows=gold._execute_compiled(result['sql'],gold.warehouse()['id'])
        result['categories']=list(combine(q,rows))
    return result


def display_findings(findings):
    if not findings:
        print(rag.EMPTY)
    for entry in findings:
        s=entry['source']
        print(f"  [{s['id']}] {entry['finding']}\n      {s['text']}")
        print('      '+(f"{s['stars']} stars · document_id={s['document_id']}" if 'document_id' in s else 'text_id='+s['text_id']))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('question')
    p.add_argument('--run',action='store_true',help='Allow a Databricks warehouse query')
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    r=ask(args.question,args.run)
    if args.json:
        print(json.dumps(r,ensure_ascii=False))
        return
    print('Route:',r['mode'])
    if 'scope' in r:
        print(r['scope'])
    if 'sql' in r and not args.run:
        print(r['sql'],'\nPreview only. Add --run to use Databricks.')
    for row in r.get('rows',[]):
        print(' | '.join(f'{k}={v}' for k,v in row.items()))
    if 'findings' in r:
        display_findings(r['findings'])
    for item in r.get('categories',[]):
        m=item['stats']
        rate=f"{m['low_pct']:.2f}%" if m['low_pct'] is not None else 'n/a'
        print(f"\n{m['category_group']} | R$ {float(m['merchandise_brl']):,.2f} | "
              f"mean rating {m['mean_rating']} | {m['low_reviews']}/{m['reviews']} low ({rate}) | "
              f"{m['written_low_reviews']} written low reviews")
        display_findings(item['findings'])


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,KeyError,subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc))
