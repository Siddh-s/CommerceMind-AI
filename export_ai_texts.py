"""Local model input. Only publish the cache after matching the Databricks validation digest."""
import json,csv
from pathlib import Path
from review_clean import prepare,fingerprint
root=Path('local')
expected=json.loads(Path('ai_reviews_counts.json').read_text())
texts={}
keys=[]
with (root/'olist/olist_order_reviews_dataset.csv').open(encoding='utf-8-sig',newline='') as f:
    for r in csv.DictReader(f):
        text,status,_=prepare(r['review_comment_title'],r['review_comment_message'])
        if status!='ready': continue
        doc=fingerprint(r['review_id']+':'+r['order_id'])
        tid=fingerprint(text)
        texts[tid]=text
        keys.append(doc+':'+tid)
assert len(texts)==expected['unique_texts'] and fingerprint('\n'.join(sorted(keys)))==expected['digest']
with (root/'embedding_input.jsonl').open('w') as f:
    for tid,text in sorted(texts.items()):
        f.write(json.dumps(dict(text_id=tid,review_text=text),ensure_ascii=False)+'\n')
print(len(texts))
