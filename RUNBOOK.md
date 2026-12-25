# CommerceMind AI setup and operation

## Phase 10 — Streamlit Community Cloud

1. Test with `python -m pip install -r requirements.txt` in a clean Python 3.13 environment and `streamlit run streamlit_app.py --server.address 127.0.0.1`.
2. In Community Cloud select public GitHub repository `Siddh-s/CommerceMind-AI`, branch `main`, file `streamlit_app.py`. Leave secrets empty and click Deploy.
3. Open the public URL in a signed-out browser. Check Overview, ask for average rating by year and try a sample review search.
4. Updates to main refresh the app. Review aggregate snapshots before committing. Keep credentials, raw reviews and model files local. For the private dashboard always bind to 127.0.0.1.

## Local demo

Run from this folder with Python 3.10+ and a modern SQLite build.

    python3 -m unittest -v
    python3 pipeline.py

The demo stores the latest order state in local/demo.db. Input assumes UTC timestamps in the same ISO format, an integer amount in cents and one state per order per timestamp. Missing IDs and negative amounts are skipped. Five events yield three orders, 4600 delivered cents and one rejected row per batch. Running again should leave totals unchanged.

## Cloud sign-in

Use a personal sandbox account. For a new AWS profile in Sydney, run the following in Terminal and approve the browser sign-in. This AWS project requires Sydney.

    aws login --profile commercemind --region ap-southeast-2
    databricks auth login --host https://YOUR-WORKSPACE-HOST --profile commercemind
    sh check.sh

Replace YOUR-WORKSPACE-HOST with your workspace hostname. The check expects the commercemind profile in Sydney. Keep credentials outside this repository. The checks verify identities only. They do not create storage, start compute or grant Databricks access to S3.

## Prerequisites for the cloud pipeline

Use Python 3.13 for the full project. Install AWS CLI and Databricks CLI. Use a private Sydney S3 bucket with all public access blocks enabled and a name starting with `commercemind-orders-`. Save its name in `local/bucket`. In Unity Catalog, provision schema `workspace.commercemind` and a managed volume named `landing`. The job runners need permission to create notebooks, run serverless jobs and create tables. Cloud runs can incur charges. The demo transfer and IAM experiments are optional. Go directly to **Olist Bronze snapshot v1** for the real data pipeline.

## Private S3 storage

The Sydney bucket name is stored in local/bucket, outside Git. Run `sh upload.sh` to check public access settings, upload the synthetic sample to `raw/orders/batch=001/orders.csv` and verify its checksum. Existing objects are never overwritten. A repeat upload can report PreconditionFailed before verifying the existing copy. S3 storage and requests can incur charges. No billing alerts were configured.

The first read-back matched the original 230 bytes. Five rows represent three valid orders, one status update and one rejected negative amount. The raw file keeps all rows for later auditing.

## S3 to Databricks

Run `sh transfer.sh 001` on this Mac with both profiles signed in. The script reads raw/orders/batch=001/orders.csv from the bucket recorded in local/bucket, copies it through a temporary local folder and verifies the bytes in /Volumes/workspace/commercemind/landing/raw/orders/batch=001/orders.csv. It removes temporary files on exit. Use a new numeric batch ID for new files. This runs on demand only.

The persistent Unity Catalog role connection is incomplete. AWS role CommerceMindOrdersReader, Unity Catalog credential commercemind_orders_reader and read-only external location commercemind_orders exist. The location was registered without validation for diagnosis. Direct AssumeRole validation failed (403). The optional connect.py experiment reads the Unity Catalog role ARN from the ignored local/uc_role_arn file. Never commit environment-specific role identifiers. Do not rerun connect.py against existing resources. The working transfer uses the two separate CLI sessions and the managed landing volume instead.

## Direct file read from Sydney S3

Run `python3 direct.py` from this directory with both CLI sessions active. This starts a short serverless job and may use compute credits. Your Mac requests a five-minute signed link for batch 001 and passes it via a private secret to a new notebook in your user folder. Databricks downloads the bytes directly from S3, checks the SHA-256 supplied by S3 and verifies the stored copy at /Volumes/workspace/commercemind/landing/direct/batch=001/orders.csv. The temporary secret scope is removed on normal completion. The notebook stays for review and needs a fresh link to run again. The existing file is never overwritten.

This is an on-demand file transfer. The AWS permission simulation allowed the role and object checks in Sydney and explicitly denied them in Ohio, the Databricks metastore region. The exact failing AWS request was unavailable. A permanent Unity Catalog connection still requires investigation with the AWS organization administrator.

## Olist Bronze snapshot v1

Source: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). This project uses the original CSVs for portfolio learning. See the source page for license terms. The data is separate from the synthetic demo.

From this directory, with Python 3.11+, both CLI profiles and the existing private bucket and managed landing volume:

    mkdir -p local/olist
    curl -fsSL https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce -o local/olist/data.zip
    python3 stage_olist.py --upload
    python3 run_bronze.py

The first script counts CSV records, including multiline reviews, and checks SHA-256 for every uploaded object under raw/olist/v1/. Existing S3 objects cannot be replaced by this script. The second submits a one-time Databricks serverless job with a 15-minute timeout. It creates a private notebook copy, uses an expiring link to download the ZIP directly from S3 and removes the link from the secret store when finished. Compute, storage and inter-region transfers may incur costs.

The notebook verifies the source files in /Volumes/workspace/commercemind/landing/olist/v1, then writes managed Delta tables in workspace.commercemind. Business fields remain strings. The three additional columns track file origin, SHA-256 and load time. Existing tables are checked instead of appended or overwritten. A different snapshot requires a new version and separate loading plan. Use inspect_bronze.sql to explore the orders. No recurring schedule is installed.

## Silver snapshot v1

Run these in sequence from the project directory after the Bronze load. The Databricks job uses serverless compute and can consume credits.

    python3 profile_olist.py
    python3 run_silver.py
    python3 verify_silver.py

The local profiler checks the nine original CSV files in local/olist using Python and SQLite. It counts missing values, exact duplicates, repeated keys, unmatched records and business anomalies. The live PySpark notebook compares Bronze row counts and key uniqueness with the CSV results before writing. It creates missing tables only. Repeating the job checks existing tables without refreshing them. For new source data, design an incremental update before rerunning.

The Silver tables preserve Bronze file metadata. The ingestion time refers to the original Bronze load. Timestamps retain the source clock time without assuming a time zone. Currency uses decimal values with two places. Postal prefixes remain text. Reviews retain written content and ratings even when the comment is blank. Products gain English category names where known. Two misspelled product length field names are corrected. Exact duplicate geolocation records are removed before numeric conversion. A postal prefix can still have multiple points, so aggregate by prefix before joining it to customers.

Inspect profile.json for the source measurements, silver_validation.json for labeled comparisons and inspect_silver.sql for example queries. Payment totals include all statuses. Aggregate payments and order items separately by order before joining them to avoid counting money multiple times.

## Gold snapshot v1

Run `python3 run_gold.py` with the Databricks commercemind profile after the Silver snapshot has passed validation. The serverless job creates missing managed Delta tables in workspace.commercemind and checks existing ones. It does not refresh changed data. The expected counts and monetary values in gold.py apply only to this Olist snapshot. See inspect_gold.sql for example queries.

Four stars share dimensions. Relationships use matching column values in SQL. No foreign key constraints are enforced.

| Fact | One row per | Shared dimensions |
|---|---|---|
| fact_orders | order_id | customer, purchase date, delivery date, estimated date |
| fact_order_items | order_id + order_item_id | customer, purchase date, product, seller |
| fact_payments | order_id + payment_sequential | customer, purchase date |
| fact_reviews | order_id + review_id | customer, purchase date, review date |

Each customer_key is the Olist customer_unique_id. dim_customers shows the latest observed customer location by purchase time. Use fact_orders.purchase_state for historical geography. dim_date covers every day of 2016–2018. The payment data contains no payment timestamp. Grouping payments by purchase date describes the order cohort. Amounts cover all statuses and are not net revenue. Missing payment or item amounts remain null, while corresponding event counts are zero. Delivery days and late flags exclude inconsistent carrier dates and undelivered orders.

Use one fact at a time or aggregate each fact to a common level before joining. For example, joining two order lines directly to three payments for the same order would yield six rows. fact_orders already contains payment, item and freight totals at order level. Do not add these totals to their detail tables.

## AI phase 1

Run `python3 profile_reviews.py`, `python3 run_ai_reviews.py` (serverless compute), then `python3 export_ai_texts.py`. The runner embeds review_clean.py in the Databricks notebook. The snapshot job creates missing tables and validates existing ones. A new dataset or new rules need a versioned refresh.

ai_review_documents stores one row per eligible review and order pair. Join it to fact_reviews on both IDs, or to fact_orders on order_id. ai_review_texts stores one row per exact cleaned text. Join on text_id to recover all source documents. Use the document table for frequencies. Do not attribute a review to a specific item in a multi-item order without additional evidence.

The cleaner preserves accents, negation and punctuation, combines titles and messages, and masks some common contact patterns. After masking it requires at least two distinct case-insensitive letters. Short reactions and emoji-only feedback may be missed. No guarantee of anonymization. The local file local/embedding_input.jsonl is derived from the CSV and verified against the document/text digest checked in Databricks. Keep it private. No model is invoked.

## Local multilingual embeddings

The project uses Python 3.13 and Sentence Transformers in local/embed-env. No Ollama or cloud connection is needed for search after the encoder download. Run commands from this directory.

    local/embed-env/bin/python embed_reviews.py "My order arrived late"

For a fresh environment, create the virtual environment and install the pinned requirements before running the download and full job:

    python3.13 -m venv local/embed-env
    local/embed-env/bin/python -m pip install -r requirements-embeddings.txt
    local/embed-env/bin/python download_encoder.py
    local/embed-env/bin/python embed_reviews.py

The encoder is intfloat/multilingual-e5-small. The input is local/embedding_input.jsonl. The file local/review_embeddings.npz contains text_ids (ASCII SHA-256), vectors (float32, 384 numbers per row), and revision. Row order is sorted by length for speed. Join by text_id, never by the original line number. Each normalized vector represents the cleaned text with a "passage: " prefix. For search, encode the question with "query: " and the same model revision. A larger dot product means a closer match. This script searches directly in memory, without a database.

The job reuses local/e5_chunks checkpoints for the same input and model revision. Keep review text and embeddings private. The local directory is ignored by Git.

## Phase 3 — Search with ChromaDB

The persistent database lives in `local/chroma/` on the machine that runs the commands. It needs no database server or API key. Keep that folder private because it contains review text. The Git repository includes only the code and aggregate validation report.

Use the Python 3.13 environment from the embedding step. The dependency lock below includes both the encoder and ChromaDB. You need the original Olist review CSV, Phase 1 profile and Phase 2 NPZ for building. Search needs only the local collection and cached E5 model with its path file.

```sh
source local/embed-env/bin/activate
python -m pip install -r requirements-chroma.txt
python -m pip check
python review_store.py build
python review_store.py verify
python review_store.py search "My order arrived late" --stars 1 --limit 3
python review_store.py search "Fast delivery"
```

1. **Match by ID.** Rebuild the rating counts using the same cleaner as the AI tables. Check the document and text fingerprints against the validated snapshot. This avoids relying on the order of CSV or vector rows.
2. **Store once.** Each batch writes up to 512 existing vectors with their cleaned text, text ID, number of reviews and five rating counts. Repeating the build updates matching IDs. It does not remove obsolete records. Use a new collection for a changed snapshot or encoder.
3. **Verify after reopening.** Run verify as a separate command. It compares all stored vectors within floating-point tolerance and checks every text and rating histogram. The report goes to chroma_validation.json. Run with standard Python settings because checks use assertions.
4. **Search.** E5 embeds the question locally. Chroma uses an approximate index with cosine distance. The command prints similarity (one minus distance), text_id and text. Higher is closer. Scores are not probabilities. A one-star filter means at least one reviewer used that wording with a one-star rating. It can also appear with other ratings.
5. **Trace results.** Match text_id to workspace.commercemind.ai_review_documents to recover individual orders. Apply the same score filter there before attributing comments to customers.

Smoke tests retrieved delayed delivery, damage and fast delivery for the corresponding English queries. One secondary damage result described non-delivery, and punctuation variants can appear separately. These examples check functionality only. A labeled evaluation is still needed before relying on relevance scores.

## Phase 4 — Local review questions

Use the Phase 3 environment, cached E5 encoder and verified Chroma collection. Install Ollama if needed. Start it with `ollama serve` in a separate terminal if it is stopped. Run `ollama pull qwen3:4b` once to download the model. After setup the CLI works offline.

```sh
source local/embed-env/bin/activate
python rag.py "What do customers say about late deliveries?"
python rag.py "What damage did customers report?" --stars 1
python rag.py "What do customers say about fast delivery?" --json
python -m unittest -v
```

1. The topic rules in relevance.py recognize common shopping questions and use a short E5 search phrase for delays, damaged goods, missing deliveries or fast delivery. Other recognized shopping queries use the original question. Unsupported topics return no evidence.
2. Chroma ranks Portuguese review texts by cosine similarity. The default retrieves up to 72 candidates and keeps at most six after removing punctuation variants and applying a provisional 0.78 threshold. Specific topics also require matching Portuguese words. Use --limit 1 through 8 to adjust the evidence count. A star filter means at least one source review gave that rating.
3. The CLI sends the original question and selected texts to Qwen3 at 127.0.0.1:11434. It requests up to three English findings. Empty retrieval skips generation. The CLI rejects unknown citation numbers and repeated wording, then prints the corresponding source text from Chroma.
4. Local citation numbers are specific to each question. Match text_id against ai_review_documents in Databricks to look up the underlying review-order pairs. Do not commit JSON output, which includes review text.

A first smoke test returned on-time deliveries for a delay query and evidence for an unrelated astronomy question. After adding topic checks, the delay and damage queries returned relevant examples and the astronomy query returned no evidence. These checks do not establish accuracy across all questions. Rule-based matching can miss synonyms, overlook negation or select the wrong topic in compound questions. Similarity is not a probability. Review examples cannot establish complaint frequencies, causes or revenue. Use Gold SQL for totals. Review the original evidence before relying on a paraphrase.

## Phase 5 — Ask Gold tables in English

Use Python 3.13, local Ollama with qwen3:4b, and the Databricks CLI for live results. Preview needs no warehouse. For live queries use a signed-in commercemind profile with SELECT on the Gold tables and access to Serverless Starter Warehouse. The compiler restricts this app to aggregate SELECTs. It does not change your underlying account permissions.

```sh
python3 ask_gold.py "What were the top five product categories by sales in 2017?"
python3 ask_gold.py "How many orders were placed in 2018?" --run
python3 ask_gold.py "What was the average review rating by year?" --run --json
python3 -m unittest -v
```

1. Qwen3 chooses one metric and one grouping from a fixed list on your Mac. Python extracts a single purchase year and an optional top 1–50 ranking. Preview and live requests each plan the question independently.
2. Python checks the choices and constructs SQL from fixed expressions. Questions and model prose never become SQL. Item measures use the item fact for categories and seller states. Order counts use distinct order IDs. Group totals of distinct buyers or orders may overlap.
3. With --run, only the generated SQL goes to the Databricks Statement Execution API. Results are capped at 50 rows, with cancellation requested after 50 seconds. The CLI prints returned values directly. Live calls can start compute and leave it running until stopped or auto-stop. Check SQL Warehouses after use.

Supported measures include merchandise sales, payments, orders, distinct buyers, items, freight, average rating, reviews, mean delivery days and late percentage. Breakdowns include purchase month or year, category, seller state, purchase state, order status and payment method where compatible. Late percentage excludes unknown late flags. Sales exclude freight. All statuses are included. Payments and reviews are grouped by purchase date. Coverage is partial in 2016 and 2018.

Ask one question at a time. Unsupported filters, comparisons and complex requests can be rejected or misunderstood. Inspect SQL before relying on the output. This tool cannot calculate profit or net revenue. For written feedback use rag.py separately.

To reproduce four live checks with the original CSVs under local/olist, run `python3 validate_gold_qa.py`. This consumes compute and updates gold_qa_validation.json. The reference code aggregates the source files independently, using decimal arithmetic for money. Do not disable Python assertions during validation.

## Phase 6 — Hybrid review and sales agent

Activate the local embedding environment, start Ollama with qwen3:4b available and use the existing Chroma collection. Live analytics also need the Phase 5 warehouse and SELECT access to workspace.commercemind.ai_review_documents. Use the same Olist snapshot throughout.

```sh
source local/embed-env/bin/activate
python agent.py "How many orders were placed in 2018?"
python agent.py "What damage did customers report?"
python agent.py "What are the top 3 categories by sales in 2017 and what did customers complain about?" --run
```

**Routing.** The CLI uses explicit rules. Numeric questions go to the Phase 5 Ollama planner and restricted SQL compiler. Feedback questions use local RAG. Category sales plus complaints use a fixed extension of the Gold category ranking. Use a single purchase year or omit it. Ask for one to five categories, with three as the default. Complex filters and other mixed questions can be misunderstood or rejected. Only use the documented question patterns.

**Execution.** Without --run the two SQL routes preview SQL. The reviews route runs locally. Live hybrid requests make one bounded Databricks query and ask local Qwen3 to summarize each category separately. Live commands may start compute and leave it running until stopped or idle timeout. Use --json for structured output. Keep the output private because quotes may contain personal details.

**How the evidence is selected.** Sales include all items across order statuses, excluding freight. Calculate the ranking before any review join. Match reviews to orders with a single category, including multiple items of that category. Count all eligible ratings, even without comments. Divide the number rated one or two by all these reviews. Match written feedback on both order ID and review ID. Search only the returned text IDs in ChromaDB and attach an eligible document ID to each quote. Repeated wording contributes one search candidate. Look up document_id in ai_review_documents to inspect the order. A single-category order can still include several products or sellers.

**Checks and limitations.** Run `python3 -m unittest` locally. Run `python check_hybrid.py` to repeat the paid live comparison with local CSVs. The checker verifies the ranking, totals, rating counts, averages, eligible text counts and source links. It does not test whether every English paraphrase is accurate. An observed paraphrase added an unsupported wrong-item detail to a refund report. Review the original text. Search hits illustrate issues and do not establish frequency or causes.

## Phase 7 — Local FastAPI backend

Complete Phases 3–6 first. Start Ollama with Qwen3 4B available. From the project directory on the Mac:

```sh
source local/embed-env/bin/activate
python -m pip install -r requirements-api.txt
python -m unittest
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use one worker. Open [interactive docs](http://127.0.0.1:8000/docs), expand an endpoint, choose **Try it out**, edit the JSON and select **Execute**. The docs page uses browser assets from a CDN. The API itself can run locally. Stop a foreground server with Ctrl+C. If the port is already serving the app, use the existing instance.

| Method and path | Behavior |
|---|---|
| GET /health | Checks the Ollama model listing and presence of encoder and index files. Reports busy status. Does not validate Chroma contents or Databricks credentials. |
| POST /ask | Uses the Phase 6 router. Review answers include findings and source IDs. SQL and hybrid requests default to preview. |
| POST /analytics | Accepts supported numeric questions. Returns SQL and, on execution, rows as returned by Databricks. |
| POST /hybrid | Accepts category sales and complaint questions. Execution returns category statistics and cited examples. |
| POST /reviews/search | Returns matching texts and similarity scores without generating an answer. Optional stars 1–5 and limit 1–8. |

Try in a second terminal:

```sh
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What damage did customers report?"}'
curl -s http://127.0.0.1:8000/reviews/search -H 'Content-Type: application/json' \
  -d '{"question":"Late delivery","stars":1,"limit":3}'
curl -s http://127.0.0.1:8000/analytics -H 'Content-Type: application/json' \
  -d '{"question":"How many orders were placed in 2018?"}'
curl -s http://127.0.0.1:8000/hybrid -H 'Content-Type: application/json' \
  -d '{"question":"What are the top 3 categories by sales in 2017 and what did customers complain about?","run":false}'
```

Set run to the JSON boolean true only for a live cloud query. This can start the SQL warehouse and consume credits. Check the warehouse after testing. Normal requests leave shutdown to the user or warehouse idle timeout. The executed_sql flag distinguishes live results from previews. Questions are limited to 400 characters. Unknown fields and invalid inputs return 422. A busy worker returns 429 with Retry-After. Dependency errors may return 502, 503 or 504. Use X-Request-ID to correlate responses with request logs. The API logs routes, status and timing without recording question bodies. Keep responses private.

This is an unauthenticated loopback development server. Keep it on 127.0.0.1. Local clients can invoke queries with your Databricks permissions. Do not expose it through a public tunnel. One heavy request runs at a time, and the embedding model and Chroma handle are reused. Restart after swapping models or rebuilding the index.

## Phase 8 — Streamlit dashboard

The overview uses the included aggregate snapshot and works without Databricks or a local model. For the interactive tools, complete Phase 7 and start FastAPI on port 8000. In another terminal, from this directory:

```sh
source local/embed-env/bin/activate
python -m pip install -r requirements-ui.txt
python -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open [CommerceMind](http://127.0.0.1:8501). Both services are local and unauthenticated. Do not expose either port publicly. Stop a foreground process with Ctrl+C.

| Screen | What happens |
|---|---|
| Overview | Choose a purchase year and switch between sales and orders. The historical totals include all statuses. The snapshot includes partial years in 2016 and 2018. Very low final months reflect incomplete coverage. |
| Ask CommerceMind | Send questions to /ask. Expand the Portuguese sources for review answers. The last eight exchanges stay in the session. Each prompt is independent. Live SQL defaults off. |
| Customer insights | Compare low-rating percentages in the saved 2017 validation example. Preview or run a new /hybrid question separately. Examples are not a ranking of complaint frequencies. |
| Review search | Search /reviews/search by topic and rating. Similarity is not a probability. |
| SQL explorer | Preview /analytics SQL locally or submit a live request. The planner runs again for a live request and can produce a different query. |
| System health | Inspect /health without starting cloud compute. |

The chat toggle stays active while on that screen. Run on Databricks and live chat requests can consume credits. Check the warehouse after use. Raw feedback can contain personal data. Avoid sharing screenshots of individual reviews.

To rebuild dashboard_snapshot.json run `python3 dashboard_data.py` with the original files in local/olist. It checks total sales, order and review counts against gold_counts.json. Amounts in the JSON are integer cents. Run `python -m unittest` in the UI environment. The browser smoke test covered all six screens including local search, cited chat, the year selector and both SQL previews.

## Phase 9 — AI evaluation and monitoring

Start FastAPI and Streamlit as above. Open **AI monitoring**. Choose App for ordinary requests or Benchmark for calls marked with the X-CommerceMind-Eval header set to 1. Choose 24 hours, 7 days or 30 days and refresh. A 422 from the deliberate unsafe question is expected in benchmark traffic.

**Operational checks.** GET /metrics?hours=24&benchmark=false reads a local SQLite file. Only /ask, /analytics, /hybrid and /reviews/search are counted. The API stores UTC time, endpoint, route, HTTP status, elapsed milliseconds, traffic group, successful SQL execution flag and evidence count. It does not store question bodies, raw SQL or review text in the metrics database. Old rows are pruned on the next write after 30 days. Health polling does not inflate the counts. A restart preserves the measurements. Traffic labels are for convenience, not access control.

Median and p95 use nearest-rank request times across the selected traffic, including failures and cold starts. Empty evidence counts successful searches or generated responses with no sources. A zero can be appropriate for unrelated questions. The screen warns about server errors and p95 over 60 seconds. These are on-screen warnings, not external notifications.

**Repeat the benchmark.** With Ollama, ChromaDB and FastAPI running, use the project environment:

```sh
python evaluate.py
python -m unittest
```

Four SQL previews are compared with the saved Phase 5 queries, ignoring whitespace. Exact matches do not test fresh warehouse results. The other HTTP tests cover four top-three review searches, three RAG questions, one hybrid preview, an unrelated search and a rejected write request. No test sets run to true. The router is also tested directly on 13 standard and 12 alternate questions. The alternate set initially matched 9/12. After fixes for share, grossing and went wrong, the same questions passed 12/12. These are regression cases rather than unseen evaluation data.

**Grade the text privately.** The benchmark saves the latest responses in local/evaluation/run.json. These files can contain personal information. Keep them local and remove them when no longer needed. Copy labels_template.json in that folder to labels.json. Compare each search result to its question and each English finding to its own Portuguese citation. Set each zero-based searchN_J or ragN_J key to true or false, keeping the run fingerprint unchanged. A relevant search result addresses the topic. Mark a finding false if any material claim is unsupported. Missing search slots count as misses. Run:

```sh
python evaluate.py --grade
```

The dashboard reads local/evaluation/report.json, falling back to evaluation_snapshot.json on a new checkout. Scores are [passed, total]. New responses invalidate old labels. A text hash verifies identity, not meaning. The published text grades came from assistant review, not independent human annotation. The small sample does not provide an overall hallucination rate. Live conversations are never automatically graded.
