"""Loopback-only Streamlit client for CommerceMind FastAPI."""
import json
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import altair as alt
import pandas as pd
import streamlit as st
from dashboard_data import aggregate

API='http://127.0.0.1:8000'
st.set_page_config(page_title='CommerceMind AI',page_icon=':material/insights:',layout='wide')
st.html("""<style>
.stMainBlockContainer{padding-top:2rem;max-width:1480px;padding-bottom:3rem}
header[data-testid=stHeader]{background:transparent;height:2.3rem}
[data-testid=stSidebar] {min-width:242px;max-width:258px}
[data-testid=stSidebarUserContent]{padding-top:2rem}
[data-testid=stSidebar] button[kind=secondary]{border:0;background:transparent;justify-content:flex-start;color:#d0e1e6}
[data-testid=stSidebar] button[kind=primary]{background:#23505a;color:#86f2d1;justify-content:flex-start;border-color:#23505a}
[data-testid=stSidebar] button:hover{background:#274a57}
[data-testid=stSidebar] button p{font-weight:550}
[data-testid=stSidebar] [data-testid=stVerticalBlock]{gap:.42rem}
[data-testid=stVerticalBlockBorderWrapper], [data-testid=stVerticalBlock][data-border=true]{background:#fff}
[data-testid=stMain] h1{font-size:2.05rem;letter-spacing:-1.1px;padding:0;margin:0}
[data-testid=stMain] h3{font-size:1.12rem;letter-spacing:-.35px;padding:0}
.eyebrow{color:#147668;letter-spacing:1.8px;font-size:11px;font-weight:750;margin-bottom:7px}
[data-testid=stSidebar] button>div{justify-content:flex-start!important;width:100%}
[data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding-top:0}
[data-testid=stMain] [data-testid=stVerticalBlock]:has(>div>div>div>h3){background:white}
[data-testid=stAppDeployButton]{display:none}
.brand{font-weight:710;font-size:21px;letter-spacing:-.7px;display:flex;align-items:center;gap:10px;margin-bottom:26px}
.brand b{color:#74edc6}
.navlabel{color:#97b7bf;font-size:10px;font-weight:700;letter-spacing:1.7px;margin:22px 0 7px}
.sub{font-size:14px;color:#57707b;margin-top:5px}
.kpi{background:white;border:1px solid #dce5e6;border-radius:14px;padding:17px 18px;min-height:127px}
.kpi strong{display:block;font-size:clamp(23px,2.25vw,35px);letter-spacing:-1.2px;line-height:1.55}
.kpi small{color:#58717a;font-size:12px}
.kpi span{color:#45636b;font-size:13px;font-weight:600}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px}
.bar{height:8px;background:#edf2f2;border-radius:8px;margin:6px 0 12px;overflow:hidden}
.bar div{height:100%;border-radius:8px}
.barlabel{font-size:13px;display:flex;justify-content:space-between;gap:8px}
@media(max-width:760px){.stMainBlockContainer{padding-top:3.5rem}.kpi{min-height:0}}
</style>""")


def request(path,payload=None):
    body=json.dumps(payload).encode() if payload is not None else None
    req=Request(API+path,body,{'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=5 if body is None else 900) as resp:
            return json.load(resp)
    except HTTPError as exc:
        try:
            detail=json.load(exc).get('detail')
        except ValueError:
            detail=None
        raise RuntimeError(detail if isinstance(detail,str) else 'Check the question and filters, then try again.') from None
    except (OSError,ValueError):
        raise RuntimeError('FastAPI did not respond. Check System health before retrying.') from None


def submit(path,body):
    with st.spinner('Waiting for CommerceMind…'):
        try:
            return request(path,body)
        except RuntimeError as exc:
            st.error(str(exc))


def title(label,name,sub):
    st.html(f'<div class="eyebrow">{label}</div><h1>{name}</h1><div class="sub">{sub}</div>')


def cards(items):
    for col,(name,value,caption,color) in zip(st.columns(len(items)),items):
        col.html(f'<div class="kpi"><span><i class="dot" style="background:{color}"></i>{name}</span><strong>{value}</strong><small>{caption}</small></div>')


def category(name):
    return {'health_beauty':'Health & Beauty','watches_gifts':'Watches & Gifts','bed_bath_table':'Bed, Bath & Table','sports_leisure':'Sports & Leisure','computers_accessories':'Computers & Accessories'}.get(name,name.replace('_',' ').title())


def bar(label,value,fraction,color):
    st.html(f'<div class="barlabel"><span>{escape(label)}</span><b>{value}</b></div><div class="bar"><div style="background:{color};width:{fraction*100:.3f}%"></div></div>')


def evidence(s):
    st.text(s['text'])
    st.caption(f"Similarity {s['similarity']:.3f}"+(f" · {s['stars']} stars" if s.get('stars') else ''))
    st.code(s.get('document_id') or s['text_id'],language=None)


def findings(entries):
    if not entries:
        st.info('No supporting reviews found. Try a delivery or product damage question.')
    for entry in entries:
        st.text(entry['finding'])
        with st.expander(f"Portuguese source · {entry['source']['id']}"):
            evidence(entry['source'])


def render(r):
    st.caption({'sql':'Gold analytics','hybrid':'Sales and complaints','reviews':'Review assistant'}[r['mode']])
    if r.get('scope'):
        st.caption(r['scope'])
    if 'rows' in r:
        st.dataframe(r['rows'],hide_index=True,width='stretch')
    if 'findings' in r:
        findings(r['findings'])
    for section in r.get('categories',[]):
        m=section['stats']
        st.subheader(category(m['category_group']))
        st.write(f"R$ {float(m['merchandise_brl']):,.2f} in sales · {m['low_reviews']} of {m['reviews']} ratings at 1–2 stars")
        findings(section['findings'])
    if 'sql' in r:
        if not r['executed_sql']:
            st.info('Preview only. No Databricks query ran.')
        with st.expander('Generated SQL',expanded=not r['executed_sql']):
            st.code(r['sql'],language='sql')


pages={'Overview':'dashboard','Ask CommerceMind':'forum','Customer insights':'groups','Review search':'search','SQL explorer':'terminal','AI monitoring':'query_stats','System health':'monitor_heart'}
state=st.session_state
state.setdefault('page','Overview')
state.setdefault('history',[])
try:
    health=request('/health')
except RuntimeError:
    health={}
with st.sidebar:
    st.html("""<div class="brand"><span style="background:#65e4c2;color:#102f3b;border-radius:9px;padding:1px 8px;font-size:22px">↗</span><span>CommerceMind <b>AI</b></span></div>""")
    for name,icon in pages.items():
        if name in ('Overview','Review search'):
            st.html('<div class="navlabel">'+('WORKSPACE' if name=='Overview' else 'TOOLS')+'</div>')
        if st.button(name,icon=f':material/{icon}:',width='stretch',type='primary' if name==state.page else 'secondary'):
            state.page=name
            st.rerun()
    st.divider()
    status=health.get('status','offline')
    st.html(f"""<div style="font-size:13px"><i class="dot" style="background:{'#63e4b7' if status=='ok' else '#ffbd69'}"></i>FastAPI · {status}</div>""")
    st.caption('Local workspace  /  Olist Brazil')
    st.link_button('API documentation',API+'/docs',icon=':material/open_in_new:')

page=state.page
teal,blue,gold,rose='#078476','#5267c5','#db922c','#cf6072'
if page=='Overview':
    left,right=st.columns([4,1])
    with left:
        title('OLIST BRAZIL &nbsp; / &nbsp; HISTORICAL SNAPSHOT','Commerce overview','Merchandise sales in Brazilian reais, excluding freight · All order statuses')
    period=right.selectbox('Purchase year',['All years','2018','2017','2016'])
    data=aggregate(json.loads(Path('dashboard_snapshot.json').read_text()),period)
    cards([('Merchandise sales',f"R$ {data['sales']/1e6:.2f}M" if data['sales']>=1e6 else f"R$ {data['sales']:,.0f}",'Product value',teal),
           ('Orders',f"{data['orders']:,}",'Distinct orders',blue),
           ('Average rating',f"{data['rating']:.2f} / 5",f"{data['reviews']:,} ratings",gold),
           ('Low ratings',f"{data['low']:.1f}%",'Share rated 1 or 2 stars',rose)])
    a,b=st.columns([1.75,1])
    with a,st.container(border=True):
        st.subheader('Monthly performance')
        field=st.segmented_control('Measure',['Sales','Orders'],default='Sales',label_visibility='collapsed') or 'Sales'
        df=pd.DataFrame(data['months'])
        df['month']=pd.to_datetime(df.month+'-01')
        df['value']=df.sales/100 if field=='Sales' else df.orders
        base=alt.Chart(df).encode(x=alt.X('month:T',title=None,axis=alt.Axis(format='%b %y',tickCount=6)),
            y=alt.Y('value:Q',title=None,axis=alt.Axis(format='~s')),
            tooltip=[alt.Tooltip('month:T',format='%b %Y',title='Purchase month'),alt.Tooltip('value:Q',title='Sales (R$)' if field=='Sales' else field,format=',.2f' if field=='Sales' else ',')])
        area=base.mark_area(color=alt.Gradient(gradient='linear',x1=0,x2=0,y1=0,y2=1,stops=[alt.GradientStop(color='#8ce1cb',offset=0),alt.GradientStop(color='#f5fcfb',offset=1)]))
        chart=(area+base.mark_line(color=teal,strokeWidth=3,point=True)).properties(height=302).configure_axis(gridColor='#e9eff0',domain=False,labelColor='#536d77')
        st.altair_chart(chart,width='stretch',theme=None)
    with b,st.container(border=True):
        st.subheader('Top categories')
        st.caption('Ranked by merchandise sales')
        top=data['categories'].most_common(5)
        for name,n in top:
            bar(category(name),f'R$ {n/100:,.0f}',n/top[0][1],teal)
    st.caption('Local CSV snapshot checked against Gold totals. Coverage is partial in 2016 and 2018. Only months with orders are shown.')
    if st.button('Ask about sales and complaints',icon=':material/arrow_forward:'):
        state.page='Customer insights'
        st.rerun()

elif page=='AI monitoring':
    title('TOOLS','AI monitoring','Compare the latest evaluation with recent API activity on this Mac.')
    report_file=Path('local/evaluation/report.json')
    if not report_file.exists():
        report_file=Path('evaluation_snapshot.json')
    if report_file.exists():
        report=json.loads(report_file.read_text())
        checks=report['checks']
        st.subheader('Evaluation · '+report['timestamp'][:10])
        scores=[]
        for key,label,caption,color in [
            ('routing','Correct route','Fixed question set',teal),
            ('sql_exact','SQL match','Prior verified SQL',blue),
            ('precision_at_3','Relevant results','Top 3 per search',gold),
            ('supported_findings','Supported findings','Compared with source',teal)]:
            pair=checks.get(key)
            scores.append((label,f'{pair[0]} / {pair[1]}' if pair else 'Pending',caption,color))
        cards(scores)
        st.caption('Small regression sample. Relevance and support require separate grading. SQL is previewed locally.')
        if 'paraphrase_routing' in checks:
            good,total=checks['paraphrase_routing']
            st.caption(f'Alternate wording · {good} of {total} routes matched. This checks tool selection only.')
            if report.get('route_misses'):
                with st.expander('Routing mismatches'):
                    st.dataframe(report['route_misses'],hide_index=True)
        if report['failed_cases']:
            st.warning('Unexpected HTTP results for '+', '.join(report['failed_cases']))
        with st.expander('Evidence checks and benchmark timing'):
            st.json(checks)
            st.dataframe([{'Test':k,'Elapsed (ms)':v} for k,v in report['timings_ms'].items()],hide_index=True,width='stretch')
    else:
        st.info('Run python evaluate.py to create a local report.')
    st.divider()
    st.subheader('API activity')
    a,b,c=st.columns([2,2,1])
    stream=a.segmented_control('Traffic',['App','Benchmark'],default='App')
    hours=b.selectbox('Time window',[24,168,720],format_func=lambda h:f'Last {h//24} days' if h>24 else 'Last 24 hours')
    c.button('Refresh',icon=':material/refresh:')
    try:
        m=request(f"/metrics?hours={hours}&benchmark={str(stream=='Benchmark').lower()}")
    except RuntimeError as e:
        st.warning(str(e))
    else:
        if not m['requests']:
            st.info('No requests in this window. Switch traffic or ask a question.')
        else:
            cards([('Requests',m['requests'],f"{m['sql_runs']} SQL executions",teal),
                   ('Median time',f"{m['p50_ms']/1000:.2f}s",'Half finished by this time',blue),
                   ('95th percentile',f"{m['p95_ms']/1000:.2f}s",'Includes model loading',gold),
                   ('Server errors',m['server_errors'],f"{m['client_errors']} client errors",rose)])
            st.caption(f"{m['empty_evidence']} responses with no evidence · Health checks excluded · Latest 20 requests below")
            if m['server_errors']:
                st.warning('Server failures detected. Check System health and the FastAPI log.')
            if m['p95_ms']>60000:
                st.warning('Some requests took over a minute. Check local model load and warehouse startup.')
            recent=pd.DataFrame(m['recent'])
            recent['ts']=pd.to_datetime(recent.ts,unit='s',utc=True).dt.strftime('%b %d · %H:%M:%S')
            st.dataframe(recent[['ts','mode','endpoint','status','ms','sources']].rename(columns={'ts':'Time (UTC)'}),hide_index=True,width='stretch')

elif page=='System health':
    title('TOOLS','System health','Local dependency checks do not start cloud compute.')
    if st.button('Refresh status',icon=':material/refresh:'):
        st.rerun()
    if not health:
        st.error('Start FastAPI on port 8000.')
    else:
        for key,label in [('ollama_qwen3','Ollama · Qwen3 4B'),('encoder_file','Multilingual E5 model file'),('chroma_file','ChromaDB file')]:
            st.write(('🟢  ' if health['checks'][key] else '🔴  ')+label)
        st.write('Agent busy' if health['busy'] else 'Agent available')
        st.caption('Databricks login and live index contents are not checked here.')
    st.code('python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log',language='bash')

elif page=='Review search':
    title('TOOLS','Review search','Search Portuguese feedback in English with the local embedding model.')
    with st.form('search'):
        q=st.text_input('Search phrase','What damage did customers report?',max_chars=400)
        a,b=st.columns(2)
        stars=a.selectbox('Rating',['All ratings',1,2,3,4,5])
        limit=b.slider('Maximum matches',1,8,4)
        if st.form_submit_button('Search reviews',type='primary'):
            state.matches=submit('/reviews/search',dict(question=q,stars=stars if isinstance(stars,int) else None,limit=limit))
    if state.get('matches'):
        matches=state.matches['sources']
        st.caption(f'{len(matches)} results · Similarity measures closeness in meaning, not confidence.')
        for s in matches:
            with st.container(border=True):
                evidence(s)

elif page=='Ask CommerceMind':
    title('WORKSPACE','Ask CommerceMind','Ask about customer feedback, sales or both. Each question is independent.')
    live=st.toggle('Allow live Databricks queries · may use credits',value=False,key='chat_live')
    if st.button('Clear conversation'):
        state.history=[]
    st.caption('Try “What damage did customers report?” or “How many orders were placed in 2018?”')
    for q,r in state.history:
        with st.chat_message('user'):
            st.text(q)
        with st.chat_message('assistant'):
            render(r)
    if q:=st.chat_input('Ask a question about Olist…',max_chars=400):
        with st.chat_message('user'):
            st.text(q)
        result=submit('/ask',dict(question=q,run=live))
        if result:
            state.history=(state.history+[(q,result)])[-8:]
            with st.chat_message('assistant'):
                render(result)

else:
    hybrid=page=='Customer insights'
    title('WORKSPACE' if hybrid else 'TOOLS',page,'Connect category sales to low-rated feedback.' if hybrid else 'Turn one business question into read-only Databricks SQL.')
    if hybrid:
        st.subheader('2017 · Top categories by sales')
        st.caption('Saved validation results · Ratings cover single-category orders. Low ratings are one or two stars.')
        for r in json.loads(Path('hybrid_validation.json').read_text())['results']:
            bar(category(r['category_group']),f"{r['low_pct']}% low · {r['low_reviews']} of {r['reviews']}",r['low_pct']/100,rose)
    sample='What are the top 3 categories by sales in 2017 and what did customers complain about?' if hybrid else 'What were the top five product categories by sales in 2017?'
    with st.form(page):
        q=st.text_input('Business question',sample,max_chars=400)
        st.caption('Preview is local. Run on Databricks can start the warehouse and use credits.')
        a,b=st.columns(2)
        preview=a.form_submit_button('Preview SQL',type='primary',width='stretch')
        execute=b.form_submit_button('Run on Databricks',width='stretch')
    if preview or execute:
        state[page+'_result']=(q,submit('/hybrid' if hybrid else '/analytics',dict(question=q,run=execute)))
    if page+'_result' in state:
        question,result=state[page+'_result']
        if result:
            st.text('Result for '+question)
            render(result)
