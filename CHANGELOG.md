# CommerceMind AI change history

## Phase 3 — Local ChromaDB search

- Stored precomputed E5 vectors in a persistent collection. Stable text IDs allow interrupted imports to be repeated without appending duplicates.
- Added one- to five-star filters with counts per text and a full read-back check. See the [runbook](RUNBOOK.md#phase-3--search-with-chromadb) for usage.
- Verified 36,936 records after reopening the database and tested three English queries. Relevance still needs evaluation. The database and review data remain local.

## Initial portfolio snapshot

- Built a synthetic order replay demo and a separate Olist snapshot pipeline using S3 and Databricks.
- Added Bronze, Silver and Gold transformations with row-count, key and monetary checks. See the [runbook](RUNBOOK.md) for commands and assumptions.
- Prepared customer reviews for multilingual search. Added offline embedding generation, checkpoint recovery, input validation and a separate Ollama example.
- Verified the historical runs using the reports linked in the [README](README.md). Local tests cover the demo and text cleaning. Cloud workloads require separate credentials and compute.
