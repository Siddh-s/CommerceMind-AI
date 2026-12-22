"""Validate the saved model input/output pairing without loading the encoder."""
import json,hashlib
from pathlib import Path
import numpy as np

root=Path('local')
source=[json.loads(line) for line in (root/'embedding_input.jsonl').read_text().splitlines()]
archive=root/'review_embeddings.npz'
with np.load(archive,allow_pickle=False) as f:
    x=f['vectors']
    ids=f['text_ids'].astype(str).tolist()
    revision=f['revision'].item()
assert len(source)==len(ids)==len(set(ids))==36936
assert set(ids)=={hashlib.sha256(t['review_text'].encode()).hexdigest() for t in source}
assert x.shape==(36936,384) and x.dtype==np.float32 and np.isfinite(x).all()
norms=np.linalg.norm(x,axis=1)
assert np.allclose(norms,1,atol=1e-4)
with archive.open('rb') as fh:
    digest=hashlib.file_digest(fh,'sha256').hexdigest()
report=dict(model='intfloat/multilingual-e5-small',revision=revision,shape=list(x.shape),
            unique_text_ids=len(set(ids)),max_norm_error=float(abs(norms-1).max()),
            bytes=archive.stat().st_size,sha256=digest)
Path('embedding_validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
