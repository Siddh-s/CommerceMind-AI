"""Community Cloud demo. Aggregate files only, no secrets or live services."""
import streamlit as st
import altair as alt
import pandas as pd
from html import escape
from dashboard_data import aggregate
from public_demo import EXAMPLES, load, query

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


def title(label,name,sub):
    st.html(f'<div class="eyebrow">{label}</div><h1>{name}</h1><div class="sub">{sub}</div>')


def cards(items):
    for col,(name,value,caption,color) in zip(st.columns(len(items)),items):
        col.html(f'<div class="kpi"><span><i class="dot" style="background:{color}"></i>{name}</span><strong>{value}</strong><small>{caption}</small></div>')


def category(name):
    return {'health_beauty':'Health & Beauty','watches_gifts':'Watches & Gifts','bed_bath_table':'Bed, Bath & Table','sports_leisure':'Sports & Leisure','computers_accessories':'Computers & Accessories'}.get(name,name.replace('_',' ').title())


def bar(label,value,fraction,color):
    st.html(f'<div class="barlabel"><span>{escape(label)}</span><b>{value}</b></div><div class="bar"><div style="background:{color};width:{fraction*100:.3f}%"></div></div>')



pages={'Overview':'dashboard','Ask CommerceMind':'forum','Customer insights':'groups','Review search':'search','SQL explorer':'terminal','AI evaluation':'query_stats'}
state=st.session_state
state.setdefault('page','Overview')
with st.sidebar:
    st.html("""<div class="brand"><span style="background:#65e4c2;color:#102f3b;border-radius:9px;padding:1px 8px;font-size:22px">↗</span><span>CommerceMind <b>AI</b></span></div>""")
    for name,icon in pages.items():
        if name in ('Overview','Review search'):
            st.html('<div class="navlabel">'+('WORKSPACE' if name=='Overview' else 'TOOLS')+'</div>')
        if st.button(name,icon=f':material/{icon}:',width='stretch',type='primary' if name==state.page else 'secondary'):
            state.page=name
            st.rerun()
    st.divider()

    st.caption('Portfolio demo · Saved Olist aggregates')
    st.link_button('View source on GitHub','https://github.com/Siddh-s/CommerceMind-AI',icon=':material/open_in_new:')
    st.markdown('[Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)')
page=state.page
teal,blue,gold,rose='#078476','#5267c5','#db922c','#cf6072'
if page=='Overview':
    left,right=st.columns([4,1])
    with left:
        title('OLIST BRAZIL &nbsp; / &nbsp; HISTORICAL SNAPSHOT','Commerce overview','Merchandise sales in Brazilian reais, excluding freight · All order statuses')
    period=right.selectbox('Purchase year',['All years','2018','2017','2016'])
    data=aggregate(load('dashboard_snapshot.json'),period)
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
    st.caption('Historical CSV snapshot checked against Gold totals. Coverage is partial in 2016 and 2018. Only months with orders are shown.')
    if st.button('Ask about sales and complaints',icon=':material/arrow_forward:'):
        state.page='Customer insights'
        st.rerun()

elif page=='Customer insights':
    title('2017 / CATEGORY ANALYSIS','Customer insights','The three largest merchandise categories by sales. Low ratings are one or two stars.')
    examples=['Incorrect items and delayed delivery','Non-delivery and products differing from their listing','Incorrect brands and difficulty reaching support']
    for r,example in zip(load('hybrid_validation.json')['results'],examples):
        with st.container(border=True):
            st.subheader(category(r['category_group']))
            st.write(f"R$ {float(r['merchandise_brl']):,.2f} sales · {r['reviews']} ratings · {r['mean_rating']} / 5")
            bar('Low ratings',f"{r['low_reviews']} · {r['low_pct']}%",r['low_pct']/100,rose)
            st.write('Examples from the saved analysis — '+example)
    st.caption('Databricks results from the 2017 validation run. Ratings exclude mixed-category orders. Examples do not establish complaint frequency.')

elif page=='Review search':
    title('MULTILINGUAL E5 / DEMO','Review search','Compare English questions with eight fictional Portuguese reviews. Similarity scores were calculated offline.')
    scores=load('demo_scores.json')
    topic=st.selectbox('Search example',list(scores),index=1)
    stars=st.selectbox('Rating',['All ratings',1,2,3,4,5])
    st.caption('Higher similarity means a closer match. The model can confuse opposing opinions.')
    for i in sorted(range(len(EXAMPLES)),key=lambda i:-scores[topic][i]):
        label,n,pt,en=EXAMPLES[i]
        if isinstance(stars,int) and n!=stars:
            continue
        with st.container(border=True):
            bar(label,f"{scores[topic][i]:.3f} similarity",scores[topic][i],teal)
            st.write(pt)
            st.caption(f'{n} / 5 · {en}')
elif page=='AI evaluation':
    title('VERIFIED SNAPSHOT','AI evaluation','Saved regression checks from the full local application.')
    report=load('evaluation_snapshot.json')
    cards([(label,' / '.join(map(str,report['checks'][key])),note,color) for key,label,note,color in [
        ('routing','Routing','Standard examples',teal),('sql_exact','SQL match','Verified query text',blue),
        ('precision_at_3','Relevant results','Four search topics',gold),('supported_findings','Cited findings','Three questions',rose)]])
    st.write('The alternate question set improved from 9/12 to 12/12 after tuning. This small regression set does not establish accuracy on new questions.')
    st.subheader('Response time on the original Mac')
    st.bar_chart(pd.Series(report['timings_ms'],name='Milliseconds'),color=teal)
    st.caption('The first review search includes model loading. No live cloud queries were used for these timings.')
else:
    title('PORTFOLIO DEMO',page,'Ask about orders, ratings, top categories or monthly sales. This free version uses rules and SQLite over historical totals.')
    examples=['What were the top 5 categories by sales in 2017?','How many orders were placed in 2018?','Show monthly sales in 2017','Average rating by year']
    if page=='SQL explorer':
        q=st.selectbox('Choose a question',examples)
    else:
        q=st.text_input('Business question',examples[0],max_chars=200)
        st.caption('Try “Average rating by year” or “Show monthly sales in 2017”. The full Ollama chat runs separately on a Mac.')
    try:
        sql,year,rows=query(q)
    except ValueError as exc:
        st.info(str(exc))
    else:
        st.subheader('Results · '+(year or 'All years'))
        if rows and 'category' in rows[0]:
            st.write(f"{category(rows[0]['category'])} led with R$ {rows[0]['sales_brl']:,.2f} in merchandise sales.")
        if rows and len(rows)==1 and 'orders' in rows[0]:
            st.write(f"{rows[0]['orders']:,} orders · R$ {rows[0]['sales_brl']:,.2f} merchandise sales")
        st.dataframe(rows,hide_index=True,width='stretch')
        with st.expander('Executed SQLite query',expanded=page=='SQL explorer'):
            st.code(sql,language='sql')
            if year:
                st.caption('Bound purchase year · '+year)
        st.caption('All statuses · Sales exclude shipping. Source data covers parts of 2016 and 2018.')
st.divider()
st.caption('Public preview · No live warehouse or external AI API. The full local edition includes Ollama, ChromaDB, FastAPI and Databricks.')
