"""Aggregate-only queries for the public portfolio. No remote clients."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

BASE=Path(__file__).resolve().parent


def load(name):
    return json.loads((BASE/name).read_text())


def query(question):
    """Compile a single question to a bounded query over in-memory summaries."""
    q=question.lower()
    years=re.findall(r'\b\d{4}\b',q)
    if len(years)>1 or any(x not in ('2016','2017','2018') for x in years):
        raise ValueError('Choose one year between 2016 and 2018.')
    if re.search(r';|--|\b(drop|delete|insert|update|only|excluding|after|before|quarter|profit|forecast|last|yesterday|today|net|customer state|seller|city|status)\b',q):
        raise ValueError('Try a sales, order count or rating question from the examples.')
    year=years[0] if years else None
    group='month' if 'month' in q else 'year' if re.search('by year|annual|yearly|per year',q) else ''
    rank=re.search(r'\btop\s+(\d+|one|two|three|four|five|ten)\b',q)
    words=dict(one=1,two=2,three=3,four=4,five=5,ten=10)
    n=int(words.get(rank[1],rank[1])) if rank else 5
    if not 1<=n<=20:
        raise ValueError('Choose a ranking between 1 and 20.')
    if 'categor' in q and not group and not re.search('order|rating|review',q):
        sql="""SELECT category, round(sum(cents)/100.0,2) AS sales_brl
FROM categories"""
        suffix=' GROUP BY category ORDER BY sales_brl DESC, category LIMIT '+str(n)
    else:
        if 'categor' in q or rank:
            raise ValueError('Category rankings are available for sales by purchase year.')
        if 'rating' in q or 'review' in q:
            if group=='month':
                raise ValueError('Rating breakdowns are available by year.')
            table='ratings'
            expr='round(sum(stars*n)*1.0/sum(n),2) AS mean_rating, sum(n) AS reviews, round(100.0*sum(CASE WHEN stars<=2 THEN n ELSE 0 END)/sum(n),2) AS low_pct'
        elif re.search(r'orders?|sales|merchandise|revenue',q):
            table='monthly'
            expr='sum(orders) AS orders, round(sum(cents)/100.0,2) AS sales_brl'
        else:
            raise ValueError('Try monthly sales, total orders, average ratings or top categories.')
        sql='SELECT '+(group+', ' if group else '')+expr+'\nFROM '+table
        suffix=' GROUP BY '+group+' ORDER BY '+group if group else ''
    sql+=(' WHERE year = ?' if year else '')+suffix
    data=load('dashboard_snapshot.json')
    with closing(sqlite3.connect(':memory:')) as db:
        db.row_factory=sqlite3.Row
        db.executescript('CREATE TABLE monthly(year,month,orders,cents); CREATE TABLE categories(year,category,cents); CREATE TABLE ratings(year,stars,n);')
        db.executemany('INSERT INTO monthly VALUES (?,?,?,?)',[(r['month'][:4],r['month'],r['orders'],r['sales']) for r in data['months']])
        db.executemany('INSERT INTO categories VALUES (?,?,?)',[(y,c,v) for y,d in data['categories'].items() for c,v in d.items()])
        db.executemany('INSERT INTO ratings VALUES (?,?,?)',[(y,int(k),v) for y,d in data['ratings'].items() for k,v in d.items()])
        db.execute('PRAGMA query_only=ON')
        return sql,year,[dict(r) for r in db.execute(sql,(year,) if year else ())]


# Authored examples, not copied customer comments.
EXAMPLES=[
 ('Late delivery',2,'O pacote chegou cinco dias depois do prazo.','The package arrived five days late.'),
 ('Damaged product',1,'A caixa estava aberta e a tela veio quebrada.','The box was open and the screen was broken.'),
 ('Missing order',1,'O rastreio mostra entregue, mas não recebi a compra.','Tracking says delivered, but the order never arrived.'),
 ('Wrong item',2,'Pedi uma camiseta azul e recebi uma verde.','I ordered a blue shirt and received a green one.'),
 ('Fast delivery',5,'Minha compra chegou dois dias antes da data prevista.','My order arrived two days early.'),
 ('Customer service',1,'Enviei três mensagens e ainda não tive resposta.','I sent three messages and still have no reply.'),
 ('Refund',2,'Devolvi a compra e continuo esperando o reembolso.','I returned my purchase and am still waiting for a refund.'),
 ('Product quality',5,'A mochila é resistente e o acabamento é excelente.','The backpack is sturdy and the finish is excellent.')]
