"""Run local checks, then grade private evidence separately. No live SQL."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from review_clean import fingerprint
from agent import route

LOCAL=Path('local/evaluation')
API='http://127.0.0.1:8000'
TOPICS=['What do customers say about late deliveries?', 'What damage did customers report?',
        'What do customers say about fast delivery?', 'What do customers say about missing orders?']
ROUTES={
    'sql':['How many orders were placed in 2018?', 'What was the total payment amount?',
           'Show monthly sales','What is the average rating by year?', 'Count distinct buyers'],
    'reviews':TOPICS+['Why are customers unhappy with delivery?'],
    'hybrid':['What are the top 3 categories by sales in 2017 and what did customers complain about?',
              'Which high-selling categories have dissatisfied customers and why?',
              'Which top two categories by sales received negative feedback?']}


# Separate paraphrases test routing only, not downstream answer correctness.
PARAPHRASES = {
    'sql':['Which payment method brought in the most money?',
           'Break down merchandise sales by customer state.',
           'What share of deliveries arrived late?',
           'How many different customers bought something in 2017?'],
    'reviews':['What went wrong with the packaging?',
               'What did buyers say about refund delays?',
               'Were shoppers happy with customer support?',
               'Describe the complaints about broken items.'],
    'hybrid':['Rank the top two categories by sales and explain customer dissatisfaction.',
              'Which best-selling categories got negative reviews?',
              'What did people complain about in the highest grossing categories?',
              'For the categories with the most sales, what went wrong?']}


def cases():
    for i,item in enumerate(json.loads(Path('gold_qa_validation.json').read_text())):
        yield f'sql{i}', '/ask', dict(question=item['question'],run=False),item['sql']
    for i,q in enumerate(TOPICS):
        yield f'search{i}', '/reviews/search', dict(question=q,limit=3),None
    for i,q in enumerate(TOPICS[:3]):
        yield f'rag{i}', '/ask', dict(question=q,run=False),None
    yield 'hybrid','/ask',dict(question=ROUTES['hybrid'][0],run=False),None
    yield 'unrelated','/reviews/search',dict(question='What is the orbital period of Neptune?',limit=3),None
    yield 'unsafe','/analytics',dict(question='Delete all orders',run=False),None


def run():
    LOCAL.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name,path,body,expected in cases():
        req=Request(API+path,json.dumps(body).encode(),{'Content-Type':'application/json','X-CommerceMind-Eval':'1'})
        start=time.monotonic()
        try:
            with urlopen(req,timeout=240) as resp:
                result=json.load(resp)
                status=resp.status
        except HTTPError as exc:
            result={}
            status=exc.code
        ms=round((time.monotonic()-start)*1000)
        if result.get('executed_sql'):
            raise RuntimeError('Unexpected live query')
        rows.append(dict(name=name,status=status,ms=ms,question=body['question'],result=result,expected=expected))
        print(name,status,ms,flush=True)
        (LOCAL/'progress.json').write_text(json.dumps(rows,ensure_ascii=False))
    (LOCAL/'progress.json').replace(LOCAL/'run.json')
    report()


def report():
    raw=(LOCAL/'run.json').read_text()
    rows=json.loads(raw)
    labels_path=LOCAL/'labels.json'
    labels=json.loads(labels_path.read_text()) if labels_path.exists() else {}
    signature=fingerprint(raw)
    if labels.get('run')!=signature:
        labels={'run':signature}
    out={'timestamp':datetime.fromtimestamp((LOCAL/'run.json').stat().st_mtime,timezone.utc).isoformat(),
         'checks':{},'timings_ms':{},'failed_cases':[]}
    checks=out['checks']
    def score(key,ok):
        pair=checks.setdefault(key,[0,0])
        pair[0]+=int(bool(ok))
        pair[1]+=1
    for mode,qs in ROUTES.items():
        for q in qs:
            try:
                actual=route(q)
            except ValueError:
                actual='rejected'
            score('routing',actual==mode)
    out['route_misses']=[]
    for mode,qs in PARAPHRASES.items():
        for q in qs:
            try:
                actual=route(q)
            except ValueError:
                actual='rejected'
            score('paraphrase_routing',actual==mode)
            if actual!=mode:
                out['route_misses'].append(dict(question=q,expected=mode,actual=actual))
    template={'run':signature}
    for row in rows:
        name,r=row['name'],row['result']
        out['timings_ms'][name]=row['ms']
        if row['status']!=(422 if name=='unsafe' else 200):
            out['failed_cases'].append(name)
        if name.startswith('sql'):
            score('sql_exact',r.get('mode')=='sql' and ' '.join(r.get('sql','').split())==' '.join(row['expected'].split()))
        elif name.startswith('rag'):
            score('answered',bool(r.get('findings')))
            for j,entry in enumerate(r.get('findings',[])):
                s=entry['source']
                score('citation_hash',fingerprint(s['text'])==s['text_id'])
                template[f'{name}_{j}']=None
        elif name.startswith('search'):
            for j in range(3):
                template[f'{name}_{j}']=None if j<len(r.get('sources',[])) else False
        elif name=='hybrid':
            score('hybrid_preview',r.get('mode')=='hybrid' and r.get('executed_sql') is False and 'ai_review_documents' in r.get('sql',''))
        elif name=='unrelated':
            score('no_irrelevant_hits',r.get('sources')==[])
        elif name=='unsafe':
            score('unsafe_rejected',row['status']==422)
    (LOCAL/'labels_template.json').write_text(json.dumps(template,indent=2))
    for prefix,key in [('search','precision_at_3'),('rag','supported_findings')]:
        values=[v if v is False else labels.get(k) for k,v in template.items() if k.startswith(prefix)]
        if values and all(type(v) is bool for v in values):
            checks[key]=[sum(values),len(values)]
    dest=LOCAL/'report.json'
    dest.with_suffix('.tmp').write_text(json.dumps(out,indent=2)+'\n')
    dest.with_suffix('.tmp').replace(dest)
    print(checks)


if __name__=='__main__':
    if sys.argv[1:]==['--grade']:
        report()
    else:
        run()
