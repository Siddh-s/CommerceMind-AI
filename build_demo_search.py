"""Offline build only. Project original, fictional examples onto E5 search topics."""
import json
import os
from pathlib import Path
from public_demo import EXAMPLES
os.environ['HF_HUB_OFFLINE']='1'
from sentence_transformers import SentenceTransformer
model=SentenceTransformer(Path('local/e5_path.txt').read_text().strip(),local_files_only=True)
questions=['My order arrived late','The item arrived broken','I never received my order',
           'I received the wrong item','Fast delivery before the deadline',
           'Customer support did not respond','Still waiting for a refund','Great product quality']
texts=['query: '+s for s in questions]+['passage: '+x[2] for x in EXAMPLES]
vectors=model.encode(texts,normalize_embeddings=True)
scores=vectors[:len(questions)]@vectors[len(questions):].T
Path('demo_scores.json').write_text(json.dumps({q:[round(float(x),4) for x in row] for q,row in zip(questions,scores)},indent=2)+'\n')
