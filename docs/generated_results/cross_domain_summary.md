# Cross domain summary

Written by pipeline_stages/run_all_pipeline_stages.py from each domain's generated outputs (deterministic provider, Oxigraph store). One engine, one core ontology, one set of mapping, validation and agent code; each column is a different domain pack.

| Measure | Pharma research and development | Insurance policy, claims and dental benefits | Consumer and commercial lending |
|---|---|---|---|
| declared terms | 72 | 87 | 77 |
| source quads | 2591 | 3905 | 2942 |
| canonical terms | 13 | 16 | 16 |
| resolution precision / recall | 1.0 / 1.0 | 1.0 / 1.0 | 1.0 / 1.0 |
| SHACL violations / warnings | 1 / 4 | 1 / 4 | 1 / 4 |
| casebook verified | 8 of 8 | 8 of 8 | 8 of 8 |
| loaded quads | 3448 | 5065 | 3950 |
| property graph nodes / edges | 436 / 723 | 606 / 1070 | 413 / 933 |
| SPARQL vs openCypher | 25 of 25 | 29 of 29 | 29 of 29 |
| JSON-LD round trips | 2 of 2 | 2 of 2 | 2 of 2 |
| questions | 43 | 47 | 47 |
| curated graph exact match | 1.0 | 1.0 | 1.0 |
| groundedness pass rate | 1.0 | 1.0 | 1.0 |
| vector retrieval exact match | 0.2326 | 0.3404 | 0.2979 |
| fabrications caught | 33 of 33 claims, 33 of 33 mentions | 38 of 38 claims, 38 of 38 mentions | 35 of 35 claims, 35 of 35 mentions |
| false rejections | 0 | 0 | 0 |
