"""Olist v1 text preparation shared by local tests and the Databricks notebook."""
import re, unicodedata, html, hashlib

def prepare(title,body):
    def clean(s):
        s=unicodedata.normalize('NFC',html.unescape(s or ''))
        s=re.sub(r'(?i)<br\s*/?>|[\u200b\ufeff]', ' ',s)
        s=' '.join(s.split())
        return s
    a,b=clean(title),clean(body)
    text='\n'.join(x for x in [a if a.casefold()!=b.casefold() else '',b] if x)
    if not text: return ('','rating_only',False)
    rules=[
        (r'(?i)\b[\w.+-]+@[\w.-]+\.\w+','[email]'),
        (r'(?i)(?:https?://|www\.)\S+','[link]'),
        (r'(?<!\d)(?:\+?55[ .-]?)?(?:\(?\d{2}\)?[ .-]?)?\d{4,5}[ .-]?\d{4}(?!\d)','[number]'),
        (r'\d{3}\.\d{3}\.\d{3}-\d{2}|\d{5}-\d{3}|\d{7,}','[number]')]
    masked=False
    for pattern,replacement in rules:
        text,n=re.subn(pattern,replacement,text)
        masked=masked or n>0
    letters=''.join(c for c in re.sub(r'\[(email|link|number)\]','',text) if c.isalpha())
    status='ready' if len(letters)>=2 and len(set(letters.casefold()))>=2 else 'low_signal'
    return text,status,masked

def fingerprint(s):
    return hashlib.sha256(s.encode()).hexdigest()
