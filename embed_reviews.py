"""Offline English-to-Portuguese retrieval with E5. Run from CommerceMind-AI."""
import hashlib,json,os,time,sys
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

root=Path('local')
path=Path((root/'e5_path.txt').read_text())
device='mps' if torch.backends.mps.is_available() else 'cpu'
torch.set_num_threads(4)
print('device',device,flush=True)
model=SentenceTransformer(str(path),device=device,local_files_only=True)
rows=[json.loads(s) for s in (root/'embedding_input.jsonl').read_text().splitlines()]
rows.sort(key=lambda r:(len(r['review_text']),r['text_id']))
ids=[r['text_id'] for r in rows]
assert len(set(ids))==len(rows)==36936
assert all(hashlib.sha256(r['review_text'].encode()).hexdigest()==r['text_id'] for r in rows)
key=hashlib.sha256(('passage: '+path.name+''.join(ids)).encode()).hexdigest()
cache=root/'e5_chunks'/key
cache.mkdir(exist_ok=True,parents=True)
out=root/'review_embeddings.npz'

def encode(seq):
    a=model.encode(seq,batch_size=128,normalize_embeddings=True,show_progress_bar=False,convert_to_numpy=True).astype('float32')
    assert a.shape==(len(seq),384) and np.isfinite(a).all()
    assert np.allclose(np.linalg.norm(a,axis=1),1,atol=1e-4)
    return a

def run():
    start=time.monotonic()
    texts=['passage: '+r['review_text'] for r in rows]
    probe=encode([texts[i] for i in (0,16000,-1)])
    print('Sample passed',probe.shape,flush=True)
    parts=[]
    for i in range(0,len(rows),1024):
        p=cache/f'{i}.npy'
        if not p.exists():
            block=encode(texts[i:i+1024])
            np.save(cache/'partial.npy',block)
            (cache/'partial.npy').replace(p)
        parts.append(np.load(p,allow_pickle=False))
        print(min(i+1024,len(rows)),round(time.monotonic()-start,1),flush=True)
    vectors=np.vstack(parts)
    assert np.all((probe*vectors[[0,16000,-1]]).sum(axis=1)>.999)
    np.savez(root/'pending.npz',text_ids=np.array(ids,dtype='S64'),vectors=vectors,revision=path.name)
    (root/'pending.npz').replace(out)

if __name__=='__main__':
    if len(sys.argv)==1: run()
    with np.load(out,allow_pickle=False) as f:
        assert f['revision'].item()==path.name and f['text_ids'].astype(str).tolist()==ids
        mat=f['vectors']
    assert mat.shape==(len(ids),384) and np.isfinite(mat).all()
    assert np.allclose(np.linalg.norm(mat,axis=1),1,atol=1e-4)
    queries=sys.argv[1:] or ['My order arrived late','The product arrived broken','Delivery was faster than expected']
    for q,vec in zip(queries,encode(['query: '+q for q in queries])):
        print(q)
        for i in np.argsort(-(mat@vec))[:3]:
            print(rows[i]['review_text'][:150])
