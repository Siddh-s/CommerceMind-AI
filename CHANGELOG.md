# CommerceMind AI change history

## Phase 10 — Community Cloud demo

Added a separate six-page public app, offline review examples, SQLite queries and tests. The full agent remains local.

## Phase 9 — Evaluation and monitoring

- Added a local benchmark, separate citation and relevance grading, and an aggregate results snapshot. Three alternate phrasings exposed routing errors, now covered by regression tests.
- Added persistent request metrics and a Streamlit monitoring screen with timing, error and evidence checks. Raw review evidence stays local.
- [Run the checks and interpret results](RUNBOOK.md#phase-9--ai-evaluation-and-monitoring).

## Phase 8 — Streamlit dashboard

- Added six screens, connected all five FastAPI endpoints and separated historical reporting from optional live Databricks calls.
- Checked aggregate totals against Gold, added dashboard tests and exercised the local interface in Chrome. See [setup and usage](RUNBOOK.md#phase-8--streamlit-dashboard).

## Phase 7 — FastAPI backend

- Exposed automatic routing, analytics, hybrid questions, review search and local health checks. Cloud execution is opt-in per request.
- Reused model and index resources between questions. Added input validation, a single-request limit for heavy work and request IDs for troubleshooting.
- Added HTTP contract tests and a [local setup guide](RUNBOOK.md#phase-7--local-fastapi-backend).

## Phase 6 — Hybrid agent

- Combined SQL, review retrieval and category-specific evidence in one CLI. Keep sales separate from review joins and exclude mixed-category orders from satisfaction measures.
- Checked three categories and nine citations against the original files. Only aggregate results are published. See the [runbook](RUNBOOK.md#phase-6--hybrid-review-and-sales-agent) for the scope of the checks.

## Phase 5 — Constrained text-to-SQL

- Added a local Qwen3 question planner, SQL preview, bounded read-only Databricks execution and JSON results.
- Tested top categories, order counts, payments by method and average ratings against independent CSV calculations. Added regression checks for unsafe input, ranking and year filters.
- See the [runbook](RUNBOOK.md#phase-5--ask-gold-tables-in-english) for limits and execution costs.

## Phase 4 — Local retrieval-augmented generation

- Added an English question CLI with Portuguese evidence, stable text IDs, rating filters and JSON output.
- Added topic checks after semantic search retrieved on-time reviews for a delay question. Rechecked delay, damage and unrelated queries. Added tests for citation handling, empty results and duplicates.
- See the [runbook](RUNBOOK.md#phase-4--local-review-questions) for setup, example commands and limitations.

## Phase 3 — Local ChromaDB search

- Stored precomputed E5 vectors in a persistent collection. Stable text IDs allow interrupted imports to be repeated without appending duplicates.
- Added one- to five-star filters with counts per text and a full read-back check. See the [runbook](RUNBOOK.md#phase-3--search-with-chromadb) for usage.
- Verified 36,936 records after reopening the database and tested three English queries. Relevance still needs evaluation. The database and review data remain local.

## Initial portfolio snapshot

- Built a synthetic order replay demo and a separate Olist snapshot pipeline using S3 and Databricks.
- Added Bronze, Silver and Gold transformations with row-count, key and monetary checks. See the [runbook](RUNBOOK.md) for commands and assumptions.
- Prepared customer reviews for multilingual search. Added offline embedding generation, checkpoint recovery, input validation and a separate Ollama example.
- Verified the historical runs using the reports linked in the [README](README.md). Local tests cover the demo and text cleaning. Cloud workloads require separate credentials and compute.
