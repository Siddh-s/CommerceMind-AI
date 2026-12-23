"""Local Ollama question planner and restricted Databricks SQL compiler."""
import argparse
import json
import re
import subprocess
from urllib.request import Request, urlopen

NS = "workspace.commercemind."
# Grain, aggregate and output label. No model-supplied SQL fragments.
METRICS = {
    "sales": ("fact_orders", "sum(f.merchandise_brl)", "merchandise_brl"),
    "payments": ("fact_payments", "sum(f.paid_brl)", "paid_brl"),
    "orders": ("fact_orders", "count(distinct f.order_id)", "orders"),
    "buyers": ("fact_orders", "count(distinct f.customer_key)", "buyers"),
    "items": ("fact_order_items", "count(*)", "items"),
    "freight": ("fact_orders", "sum(f.freight_brl)", "freight_brl"),
    "rating": ("fact_reviews", "round(avg(f.review_score),2)", "mean_rating"),
    "reviews": ("fact_reviews", "count(*)", "reviews"),
    "delivery_days": ("fact_orders", "round(avg(f.delivery_days),2)", "mean_delivery_days"),
    "late_rate": ("fact_orders", "round(100*avg(cast(f.is_late as int)),2)", "late_pct"),
}
GROUPS = {
    "none": "", "year":"d.calendar_year", "month":"d.year_month",
    "category":"coalesce(p.product_category_name_english,p.product_category_name,'Unknown')",
    "seller_state":"s.seller_state", "buyer_state":"f.purchase_state",
    "status":"f.order_status", "payment_method":"f.payment_type",
}
PROMPT = """Classify an Olist shopping analytics question. Output JSON only.
Choose ONE metric: sales = gross merchandise value by price excluding shipping,
payments = total amount paid, orders = count of orders, items = units sold,
buyers = distinct customers, freight = shipping charges, rating = average review score,
reviews = number of reviews, delivery_days = average delivery time, late_rate = percent late.
Choose ONE grouping: none for totals, year for yearly breakdown, month for monthly,
category for product categories, buyer_state for customer states, seller_state for seller states,
status for order statuses, payment_method for payment types.
A year like 2017 is a filter, not a grouping. The program handles year and top N.
Use unsupported for unrelated questions, extra filters, gross profit, net revenue,
predictions, requests for SQL, or any question outside these choices. /no_think"""


def plan(q):
    fields = {k:{"type":"string","enum":[*options,"unsupported"]}
              for k,options in (("metric",METRICS),("group",GROUPS))}
    payload = dict(model="qwen3:4b", stream=False, think=False,
                   format=dict(type="object",properties=fields,required=list(fields),additionalProperties=False),
                   options=dict(temperature=0,num_ctx=2048,num_predict=80),
                   messages=[dict(role="system",content=PROMPT),dict(role="user",content=q)])
    req=Request("http://127.0.0.1:11434/api/chat",data=json.dumps(payload).encode(),
                headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=120) as response:
        return json.loads(json.load(response)["message"]["content"])


def filters(q):
    if not 1 <= len(q.strip()) <= 400 or re.search(
        r";|--|/\*|\b(drop|delete|update|insert|alter|create|truncate|grant|select|merge|ignore|sql|profit|net revenue|forecast|yesterday|today|last|bottom|lowest|least)\b",q,re.I):
        raise ValueError("Ask one read-only business question about the historical snapshot.")
    if re.search(r'\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|q[1-4]|quarter\w*|before|after|since|between|delivered|cancelled|canceled|only|excluding|except|where|from|today|yesterday|this|next|previous|per week|weekly)\b|\d{4}[-/]',q,re.I):
        raise ValueError("Only a single purchase year filter is supported.")
    years=re.findall(r'\b\d{4}\b',q)
    if years and (len(years)!=1 or years[0] not in ('2016','2017','2018')):
        raise ValueError("Use one purchase year from 2016 to 2018, or omit the year.")
    m=re.search(r'\btop\s+(\w+)',q,re.I)
    if m:
        token=m[1].lower()
        words="one two three four five six seven eight nine ten".split()
        limit=words.index(token)+1 if token in words else int(token) if token.isdecimal() else 0
        if not 1<=limit<=50:
            raise ValueError("Choose top 1 through top 50.")
    return (int(years[0]) if years else None,limit if m else None)


def compile_sql(q, choice):
    year,top=filters(q)
    if not isinstance(choice,dict) or set(choice)!={"metric","group"}:
        raise ValueError("Invalid plan")
    metric,group=choice['metric'],choice['group']
    if not all(isinstance(x,str) for x in (metric,group)) or metric not in METRICS or group not in GROUPS:
        raise ValueError("Unsupported question. Try a total or one breakdown by purchase year.")
    if year and group=='year' and not re.search(r'by year|per year|yearly|annual',q,re.I):
        group='none'
    table,agg,label=METRICS[metric]
    joins=[]
    if group in ('category','seller_state'):
        if metric not in ('orders','buyers','sales','items','freight'):
            raise ValueError("Cannot attribute this metric to individual products or sellers.")
        table='fact_order_items'
        joins.append("dim_products p ON f.product_key=p.product_key" if group=='category'
                     else "dim_sellers s ON f.seller_key=s.seller_key")
    if group=='payment_method' and table!='fact_payments':
        raise ValueError("Use payment amounts for payment method breakdowns.")
    if group in ('buyer_state','status') and table!='fact_orders':
        raise ValueError("Choose a metric available at order level for this grouping.")
    if top and group=='none':
        raise ValueError("A ranking needs a grouping.")
    if group in ('year','month'):
        joins.append('dim_date d ON f.purchase_date_key=d.date_key')
    dim=GROUPS[group]
    parts=["SELECT "+(f"{dim} AS {group}_group, " if dim else "")+f"{agg} AS {label}",
           "FROM "+NS+table+" f"]
    parts.extend("JOIN "+NS+j for j in joins)
    if year:
        parts.append(f"WHERE f.purchase_date_key >= DATE '{year}-01-01' AND f.purchase_date_key < DATE '{year+1}-01-01'")
    if dim:
        parts.append("GROUP BY 1")
        parts.append("ORDER BY 1" if not top and group in ('month','year') else "ORDER BY 2 DESC NULLS LAST, 1")
    parts.append(f"LIMIT {top or 50}")
    return '\n'.join(parts)


def db(*args):
    result=subprocess.check_output(['databricks',*args,'--profile','commercemind','-o','json'],timeout=75)
    return json.loads(result or b'{}')


def warehouse():
    choices=[w for w in db('warehouses','list') if w['name']=='Serverless Starter Warehouse']
    if len(choices)!=1:
        raise ValueError('Expected one Serverless Starter Warehouse.')
    return choices[0]


def execute(q,choice,warehouse_id):
    return _execute_compiled(compile_sql(q,choice),warehouse_id)


def _execute_compiled(sql,warehouse_id):
    """Internal transport for approved compilers only."""
    payload=dict(warehouse_id=warehouse_id,statement=sql,wait_timeout="50s",
                 on_wait_timeout="CANCEL",row_limit=50)
    r=db('api','post','/api/2.0/sql/statements','--json',json.dumps(payload))
    if r['status']['state']!='SUCCEEDED':
        raise RuntimeError(r['status'].get('error',{}).get('message',r['status']['state']))
    if r['manifest'].get('truncated') or r.get('result',{}).get('next_chunk_index') is not None:
        raise RuntimeError('Incomplete result')
    cols=[c['name'] for c in r['manifest']['schema']['columns']]
    return [dict(zip(cols,row)) for row in r.get('result',{}).get('data_array',[])]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question')
    parser.add_argument('--run',action='store_true',help='Execute on Databricks. May consume compute.')
    parser.add_argument('--json',action='store_true')
    a=parser.parse_args()
    filters(a.question)
    choice=plan(a.question)
    sql=compile_sql(a.question,choice)
    report=dict(plan=choice,sql=sql,scope='Purchase dates, all order statuses. Sales exclude shipping. Amounts in BRL.')
    if not a.json:
        print(report['scope'],sql,sep='\n',flush=True)
    if a.run:
        report['rows']=execute(a.question,choice,warehouse()['id'])
        if not a.json:
            for row in report['rows']:
                print(' | '.join(f'{k}={v}' for k,v in row.items()))
            if not report['rows']:
                print('No matching rows.')
    if a.json:
        print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,KeyError) as exc:
        raise SystemExit(str(exc))
