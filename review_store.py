"""Persistent, local Chroma index over the verified Olist E5 snapshot."""
import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

os.environ.update(ANONYMIZED_TELEMETRY="False", HF_HUB_OFFLINE="1",
                  HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
import chromadb
import numpy as np
from review_clean import prepare, fingerprint

ROOT = Path("local")
DB = ROOT / "chroma"
NAME = "olist_reviews_e5_v1"
MODEL = "intfloat/multilingual-e5-small"
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
SIZE = 36936


def snapshot():
    with np.load(ROOT / "review_embeddings.npz", allow_pickle=False) as data:
        ids = data["text_ids"].astype(str).tolist()
        vectors = data["vectors"]
        assert data["revision"].item() == REV
    assert len(ids) == len(set(ids)) == SIZE and vectors.shape == (SIZE, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    texts, counts, pairs = {}, defaultdict(Counter), []
    with (ROOT / "olist/olist_order_reviews_dataset.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            text, status, _ = prepare(row["review_comment_title"], row["review_comment_message"])
            if status != "ready":
                continue
            key = fingerprint(text)
            texts[key] = text
            score = int(row["review_score"])
            assert 1 <= score <= 5
            counts[key][score] += 1
            pairs.append(fingerprint(row["review_id"] + ":" + row["order_id"]) + ":" + key)
    expected = json.loads(Path("ai_reviews_counts.json").read_text())
    assert fingerprint("\n".join(sorted(pairs))) == expected["digest"]
    assert set(texts) == set(ids)
    meta = {key: {"review_count": sum(c.values()), **{f"stars_{s}": c[s] for s in range(1,6)}}
            for key,c in counts.items()}
    return ids, vectors, texts, meta


def collection(create=False):
    client = chromadb.PersistentClient(path=str(DB))
    if create:
        client.get_or_create_collection(NAME, embedding_function=None,
            metadata={"encoder":MODEL,"revision":REV},
            configuration={"hnsw":{"space":"cosine","ef_search":150}})
    col = client.get_collection(NAME, embedding_function=None)
    if col.metadata.get("revision") != REV or col.configuration["hnsw"]["space"] != "cosine":
        raise ValueError("Unexpected model or distance metric")
    return col


def process(build):
    ids, vectors, texts, meta = snapshot()
    col = collection(build)
    offsets = {key:i for i,key in enumerate(ids)}
    for start in range(0,SIZE,512):
        keys = ids[start:start+512]
        if build:
            col.upsert(ids=keys, embeddings=vectors[start:start+len(keys)],
                       documents=[texts[k] for k in keys], metadatas=[meta[k] for k in keys])
        else:
            got = col.get(ids=keys, include=["documents","embeddings","metadatas"])
            assert set(got["ids"]) == set(keys)
            for j,k in enumerate(got["ids"]):
                assert got["documents"][j] == texts[k] and got["metadatas"][j] == meta[k]
            assert np.allclose(got["embeddings"], vectors[[offsets[k] for k in got["ids"]]], atol=1e-6)
        if start % 8192 == 0:
            print("Processed", start+len(keys), flush=True)
    assert col.count() == SIZE
    if not build:
        report = dict(collection=NAME, chromadb=chromadb.__version__, model=MODEL,
                      texts_checked=SIZE, dimensions=384, metric="cosine",
                      reviews=sum(m["review_count"] for m in meta.values()),
                      ratings={s:sum(m[f"stars_{s}"] for m in meta.values()) for s in range(1,6)})
        assert report["reviews"] == 42406
        Path("chroma_validation.json").write_text(json.dumps(report,indent=2)+"\n")
        print(report)
    print("Stored",col.count())


def search(questions, stars, limit):
    from sentence_transformers import SentenceTransformer
    path = Path((ROOT/"e5_path.txt").read_text().strip())
    assert path.name == REV
    model = SentenceTransformer(str(path), local_files_only=True)
    col = collection()
    assert col.count() == SIZE
    queries = model.encode(["query: "+q for q in questions],normalize_embeddings=True)
    where = {f"stars_{stars}":{"$gt":0}} if stars else None
    result = col.query(query_embeddings=queries,n_results=limit,where=where,
                       include=["documents","metadatas","distances"])
    for i,q in enumerate(questions):
        print(q)
        for j,key in enumerate(result["ids"][i]):
            m = result["metadatas"][i][j]
            if stars:
                assert m[f"stars_{stars}"] > 0
            print(round(1-result["distances"][i][j],4),key,result["documents"][i][j])


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    actions=parser.add_subparsers(dest="action",required=True)
    actions.add_parser("build")
    actions.add_parser("verify")
    query=actions.add_parser("search")
    query.add_argument("questions",nargs="+")
    query.add_argument("--stars",type=int,choices=range(1,6))
    query.add_argument("--limit",type=int,default=3,choices=range(1,51))
    args=parser.parse_args()
    if args.action=="search":
        search(args.questions,args.stars,args.limit)
    else:
        process(args.action=="build")
