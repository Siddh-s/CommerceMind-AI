# CommerceMind AI

[**Open the live CommerceMind AI demo ↗**](https://siddh-s-commercemind-ai-streamlit-app-ivu5fn.streamlit.app/)

## Free Community Cloud demo

Run `streamlit run streamlit_app.py` after installing `requirements.txt`. Visitors explore saved Olist totals and evaluation results. Supported questions select predefined SQL queries that run in memory with SQLite. Review search uses eight fictional reviews and similarity scores computed in advance by the multilingual model. Rebuild the scores locally with `build_demo_search.py` in the embedding environment.

The public demo makes no calls to AWS, Databricks, FastAPI or Ollama. The full hybrid agent runs locally via `dashboard.py`. See [deployment instructions](RUNBOOK.md).

Explore Brazilian e-commerce orders in SQL and search Portuguese customer reviews with English questions. This portfolio project uses AWS S3, Databricks, PySpark, Delta Lake and a local multilingual search model.

## Streamlit dashboard

![CommerceMind overview with monthly sales and top product categories](docs/overview.png)

The [dashboard](dashboard.py) combines a historical Olist overview with FastAPI chat, review search, category insights, SQL preview and system health. The overview uses saved aggregates. Cloud analytics are opt-in. Follow the [launch guide](RUNBOOK.md#phase-8--streamlit-dashboard).

## Evaluation and monitoring

The **AI monitoring** screen separates ordinary requests from benchmarks. It shows response times, failed requests, empty evidence and local evaluation results. See [the latest aggregate snapshot](evaluation_snapshot.json), [evaluation script](evaluate.py) and [grading guide](RUNBOOK.md#phase-9--ai-evaluation-and-monitoring).

Four SQL previews matched earlier verified SQL. In a small assistant-reviewed sample, 12 of 12 search results were relevant and 8 of 8 findings were supported by their quotes. Alternate phrasing initially caused three routing errors in 12 cases. All 12 passed after tuning on those cases. These figures describe a regression suite, not accuracy on new questions.

## Local API

[FastAPI](api.py) exposes the agent through six routes. After [setup](RUNBOOK.md#phase-7--local-fastapi-backend), open [interactive API docs](http://127.0.0.1:8000/docs). Try a review question locally or preview a SQL request before enabling cloud compute.

```sh
curl -s http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What damage did customers report?"}'
```

The local development server has no login. Keep it bound to 127.0.0.1. Setting `run` to true on analytics or combined questions can use Databricks credits.

## Which high-selling categories drew complaints?

[One CLI](agent.py) routes questions to SQL, review search, or a combined analysis. With the [Phase 6 setup](RUNBOOK.md#phase-6--hybrid-review-and-sales-agent), try this live query:

```sh
python agent.py "What are the top 3 categories by sales in 2017 and what did customers complain about?" --run
```

In the [checked 2017 example](hybrid_validation.json), bed, bath and table led with R$498,440.43 in merchandise sales. Of 4,426 reviews linked to orders containing just that category, 703 were rated one or two stars (15.88%). Examples included late deliveries and incorrect items. The CLI shows Portuguese sources beside the English summaries. Omit --run to preview SQL without starting compute.

## How the data moves

```mermaid
flowchart TD
    A[Olist · 9 CSV files] --> B[Private S3 bucket]
    B -->|Short-lived signed link| C[Databricks volume]
    C --> D[Bronze · 9 raw tables]
    D --> E[Silver · 9 cleaned tables]
    E --> F[Gold · 4 facts and 4 dimensions]
    Q[English question] --> R[Local Qwen3 metric selection]
    R --> S[Restricted SQL compiler]
    S --> T[Databricks SQL results]
    F --> T
    E --> G[Review preparation]
    F --> G
    G --> H[2 AI tables]
    A --> I[Local copy of the cleaned texts]
    H -. Verify matching text fingerprints .-> I
    I --> J[Multilingual E5 · 384 numbers per text]
    J --> K[ChromaDB · persistent cosine index]
    K --> L[Local semantic search with rating filters]
    L --> M[Ollama · Qwen3 4B]
    M --> N[English findings with Portuguese citations]
    T --> O[Category analysis]
    T -->|Eligible review IDs| K
    N --> O
```

## Results from the Olist snapshot

| Stage | What changed | Evidence |
|---|---|---|
| Bronze | Loaded 1,550,922 rows. Kept the source name, checksum and import time. | [Table counts](bronze_counts.json) |
| Silver | Removed 261,831 exact location duplicates. Flagged 23 deliveries recorded before carrier handoff. | [Quality checks](silver_validation.json) |
| Gold | Modeled 99,441 orders from 96,096 buyers. Recorded payments reconcile to R$16,008,872.12 across all statuses. | [Financial checks in cents](gold_counts.json) |
| Review preparation | Retained 42,406 review records. Identical wording shares a single embedding. | [Review profile](review_profile.json) |
| Local search | Generated 36,936 vectors and verified every text ID. | [Embedding checks](embedding_validation.json) |
| ChromaDB | Reopened and verified 36,936 vectors, texts and rating counts representing 42,406 reviews. | [Storage checks](chroma_validation.json) |

## Ask Gold tables in English

```sh
python3 ask_gold.py "What were the top five product categories by sales in 2017?"
```

Preview SQL locally or add `--run` to query Databricks. The [compiler](ask_gold.py) uses approved read-only aggregates. Merchandise sales exclude shipping and include all statuses. Four live results matched independent calculations from the source CSVs. See [verified results](gold_qa_validation.json) and [supported questions and compute costs](RUNBOOK.md#phase-5--ask-gold-tables-in-english).

## Ask a question locally

After [setting up local RAG](RUNBOOK.md#phase-4--local-review-questions), try:

```sh
python rag.py "What damage did customers report?" --stars 1
```

The [CLI](rag.py) uses Sentence Transformers to search ChromaDB and asks Ollama to paraphrase selected reviews in English. Each finding includes the original Portuguese text and its stable text ID. Unsupported questions can return no evidence. Citation checks verify the reference, not the meaning of the model's paraphrase.

## Search customer feedback

After [local setup](RUNBOOK.md#phase-3--search-with-chromadb), try the [search tool](review_store.py):

```sh
python review_store.py search "My order arrived late" --stars 1 --limit 3
```

The filter selects texts used by at least one one-star reviewer. The database stores the full rating distribution for each text, so different scores for identical wording are preserved.

## Design decisions

- **Avoid inflated totals.** An order with two items and three payments would produce six rows in a direct join. [Gold](gold.py) sums each side by order before combining them.
- **Keep legitimate missing values.** A rating without a written review still counts toward customer satisfaction. [Silver](silver.py) keeps those records, while [text preparation](review_clean.py) selects searchable feedback.
- **Preserve meaning across languages.** Search uses [multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) with Portuguese accents and negation intact. An English search for late deliveries retrieved “Entrega atrasada.” Similarity can also return related but incorrect results. Retrieval accuracy has not been benchmarked.

## Try it locally

Python 3.13 runs the synthetic demo and unit tests without cloud accounts or model downloads.

```sh
python3 -m unittest -v
python3 pipeline.py
python3 pipeline.py
```

Both runs should report three orders, 4,600 delivered cents and one rejected input row. The second run shows that replaying a batch keeps the same totals.

## Explore the implementation

| Goal | Start here |
|---|---|
| Reproduce the pipeline | [Setup, costs, commands and validation](RUNBOOK.md) |
| Inspect data quality | [Profiler](profile_olist.py) · [Results](profile.json) · [Silver SQL](inspect_silver.sql) |
| Explore sales and reviews | [Gold SQL examples](inspect_gold.sql) · [Star schema](RUNBOOK.md#gold-snapshot-v1) |
| Understand local inference | [Search code](embed_reviews.py) · [Ollama smoke test](test_ollama_local.py) |
| Follow changes | [Changelog](CHANGELOG.md) |

## Scope and data use

This is a manually triggered historical snapshot. The cloud loaders create missing tables and validate existing ones. The permanent AWS role integration remains unresolved. The working ingestion path uses an expiring S3 link. Automated incremental updates remain future work.

Source data comes from the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Follow its license terms. Original records, local model weights, embeddings and credentials are excluded from Git. The small orders.csv file is synthetic.
