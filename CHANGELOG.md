# CommerceMind AI change history

## Initial portfolio snapshot

- Built a synthetic order replay demo and a separate Olist snapshot pipeline using S3 and Databricks.
- Added Bronze, Silver and Gold transformations with row-count, key and monetary checks. See the [runbook](RUNBOOK.md) for commands and assumptions.
- Prepared customer reviews for multilingual search. Added offline embedding generation, checkpoint recovery, input validation and a separate Ollama example.
- Verified the historical runs using the reports linked in the [README](README.md). Local tests cover the demo and text cleaning. Cloud workloads require separate credentials and compute.
