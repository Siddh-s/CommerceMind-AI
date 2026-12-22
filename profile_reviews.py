import collections,csv,json
from pathlib import Path
from review_clean import prepare,fingerprint
with open('local/olist/olist_order_reviews_dataset.csv',encoding='utf-8-sig',newline='') as f:
    data=list(csv.DictReader(f))
keys=set()
stats=collections.Counter()
texts=set()
rows=[]
for r in data:
    key=r['review_id']+':'+r['order_id']
    assert key not in keys
    keys.add(key)
    text,status,masked=prepare(r['review_comment_title'],r['review_comment_message'])
    stats[status]+=1
    if status=='ready':
        texts.add(text)
        stats['masked_ready']+=int(masked)
        rows.append(fingerprint(key)+':'+fingerprint(text))
stats['unique_texts']=len(texts)
stats['total']=len(data)
stats['digest']=fingerprint('\n'.join(sorted(rows)))
print(stats)
Path('review_profile.json').write_text(json.dumps(stats,indent=2)+'\n')
