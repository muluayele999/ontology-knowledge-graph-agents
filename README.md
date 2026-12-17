# Ontology Knowledge Graph (KG) Agents

An enterprise ontology and knowledge graph that agent answers are grounded in, built end to end and measured in three business domains. Metadata scattered across Snowflake, Databricks Unity Catalog, Informatica IDMC, Confluence and a domain reference extract is mapped into a curated OWL ontology with SHACL shapes, resolved into one business glossary, loaded into a SPARQL store (Oxigraph on a laptop, Amazon Neptune on AWS), projected to a property graph, exported as JSON-LD, and served to an agent that answers only from graph evidence and has every answer checked claim by claim before it is returned. The AWS tier deploys Neptune, an Amazon Bedrock AgentCore gateway and managed agent harness, and the Lambda tool between them.

One engine runs every domain. A domain is a pack: an ontology module, SHACL shapes, mapping specifications, a synthetic source catalog and its competency questions. The engine code does not change between domains.

| Domain pack | Sources | What it adds to the core |
|---|---|---|
| Pharma research and development | Snowflake, IDMC, Confluence, CTMS reference extract | Studies, compounds, indications, investigator sites |
| Insurance policy, claims and dental benefits | Snowflake (policy, underwriting, dental eligibility, finance) and a Databricks claims lakehouse under Unity Catalog, IDMC, Confluence, policy and claims extract | Lines of business, products, coverages, policies, claims, and the claim triage decision with the rule behind each routing |
| Consumer and commercial lending | Snowflake (origination, servicing, risk), IDMC, Confluence, loan servicing extract | Portfolios, loan products, applications, loans, risk grades, delinquency statuses; loan classes aligned to FIBO |

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC, https://healthmedprecisionai.com. Contact: muluayele@gmail.com.

Copyright (c) 2026 Mulu Ayele, HealthMed Precision AI LLC. All rights reserved. See `LICENSE` for the terms of use; reuse requires written permission.

## Results

Every figure below is written by the pipeline (`docs/generated_results/cross_domain_summary.md`), with the offline deterministic provider and the local Oxigraph store.

| Measure | Pharma | Insurance | Lending |
|---|---|---|---|
| Ontology terms declared (core plus domain module), undeclared uses | 72, 0 | 87, 0 | 77, 0 |
| Quads in the source named graphs | 2,591 | 3,905 | 2,942 |
| Canonical glossary terms, resolution precision and recall | 13, 1.0 and 1.0 | 16, 1.0 and 1.0 | 16, 1.0 and 1.0 |
| SHACL findings (the seeded defects) | 1 violation, 4 warnings | 1 violation, 4 warnings | 1 violation, 4 warnings |
| Troubleshooting cases reproduced, fixed and verified | 8 of 8 | 8 of 8 | 8 of 8 |
| Quads loaded in the graph store | 3,448 | 5,065 | 3,950 |
| Property graph nodes and edges; openCypher answers equal to SPARQL | 436 and 723; 25 of 25 | 606 and 1,070; 29 of 29 | 413 and 933; 29 of 29 |
| JSON-LD exports that read back to the same triples | 2 of 2 | 2 of 2 | 2 of 2 |
| Competency questions answered exactly; answers passing the groundedness check | 43 of 43; 100 percent | 47 of 47; 100 percent | 47 of 47; 100 percent |
| Vector retrieval over the same sources, exact match | 0.233 | 0.340 | 0.298 |
| Fabricated claims rejected by the checker; correct answers wrongly rejected | 33 of 33; 0 | 38 of 38; 0 | 35 of 35; 0 |

The pharma column is the version 1 domain. Version 2 reproduces its published results figure for figure, and its source exports and assembled graph are byte identical to version 1.

## What the repository shows

| Capability | Where it lives | Evidence produced by a run |
|---|---|---|
| Ontology design: OWL core plus pluggable domain modules, reusing DCAT, PROV-O, SKOS and DPROD, with the lending module aligned to FIBO | `ontology/` | Stage 2 checks every mapping and query term against the ontology in each domain |
| Closed world data contracts | `ontology/shacl_shapes/` | Each domain's seeded defects surface: a data product with no steward, two tables on a lineage cycle, two terms with conflicting definitions. Domain shapes also check decision provenance (a routed claim must cite the rule that routed it) and cross-entity agreement (a loan's portfolio must match its product's) |
| Declarative source mapping (R2RML/RML style, YAML) | `mappings/<domain>/`, `knowledge_graph_library/declarative_mapping_engine.py` | One named graph per source system plus a provenance graph |
| Platform neutral semantic layer over two warehouses | `mappings/insurance_policy_claims_and_dental_benefits/` | Lineage that starts in the Databricks claims lakehouse and ends in a Snowflake finance mart resolves to one node per table; the loss ratio data product's upstream tables span both platforms |
| Business glossary entity resolution with a steward in the loop | `knowledge_graph_library/entity_resolution.py` | Precision and recall 1.0 in all three domains; near matches such as "Member" and "Member Count" are rejected by a steward, plural forms accepted, undecided pairs left separate |
| Rule materialization kept apart from source facts | `ontology/materialization_rules.yaml` | 463, 677 and 556 derived triples in the named graph `inferred` |
| Troubleshooting of real implementation problems | `knowledge_graph_library/troubleshooting_casebook.py` | 8 of 8 cases per domain (`docs/generated_results/<domain>/troubleshooting_casebook.md`) |
| Graph store portability | `knowledge_graph_library/graph_store_adapters.py` | Local store loaded; Neptune bulk load bundle and SigV4 SPARQL client |
| RDF and property graph side by side | `knowledge_graph_library/property_graph_projection.py` | Neptune openCypher CSV and an embedded Kuzu database; parity with SPARQL on every question that has an openCypher form |
| Standard exchange format | stage 6 | JSON-LD of the ontology modules and of the data product catalog (DPROD shape), each read back and compared |
| Grounded agent with a deterministic groundedness check | `knowledge_graph_library/grounded_answer_agent.py`, `groundedness_checker.py` | 137 competency questions across three domains answered exactly; unanswerable questions declined |
| Measured comparison of grounding approaches | `pipeline_stages/stage_08_compare_grounding_approaches.py` | Curated graph 1.000 against 0.233 to 0.340 for vector retrieval over the same sources (`docs/generated_results/<domain>/evaluation_results.md`) |
| Target state architecture and phased delivery | `docs/semantic_layer_target_state_architecture.md` | Layers, governance model and a phased roadmap for an enterprise semantic layer |
| Implementation choices written down with pros and cons | `docs/decision_records/` | Fourteen decision records |

## What runs now and what needs an account

Runs on a MacBook with no keys or network services, from one command: stages 1 to 8 for all three domains, the tests, the agent CLI, the troubleshooting casebooks, the openCypher parity checks, the JSON-LD exports, and the synthesis of the AWS CDK stack. The language model in this mode is a deterministic stand-in: rule based routing, and the agent's own template renderer for answer text.

Needs something outside the laptop:
- Real model routing and answer phrasing: a local Ollama server, or Amazon Bedrock model access.
- The text-to-SPARQL comparison arm: Ollama or Bedrock. It reports "not run" until one is configured.
- The managed GraphRAG comparison arm: a Bedrock Knowledge Base on Neptune Analytics. Reports "not run" until its id is set.
- Neptune, the AgentCore gateway and harness, and the Lambda tool: an AWS account and `cdk deploy`. The stack synthesizes and is tested here; it has not been deployed from this repository's test runs, so the first deploy is the first live check of the AgentCore and Neptune property values.
- Live Confluence: an Atlassian site and API token.
- Live Snowflake, Databricks or IDMC: not connected. The exports are generated in the layouts those systems produce.

The data is synthetic and generated by code (`knowledge_graph_library/domain_packs/`). It is shaped like real exports and carries seeded defects, but nothing here has been run against a client's Snowflake account, Databricks workspace, IDMC tenant or Confluence space. The insurance concepts follow common industry usage and reproduce no ACORD content; dental procedure codes are represented by their pattern only. The lending module aligns two classes to FIBO by `skos:closeMatch` and does not import FIBO.

## Repository layout

```
configuration/            pipeline_settings.yaml (every value has an OKGA_* environment override)
ontology/                 core OWL module, domain_modules/, shacl_shapes/ (core and domain_modules/), materialization rules
mappings/                 one folder per domain, one YAML mapping specification per source system
knowledge_graph_library/  the engine the stages call; domain_packs/ holds one package per domain
pipeline_stages/          stage_00 (optional live Confluence) and stages 01 to 08, plus run_all_pipeline_stages.py
agent_interface/          ask_the_knowledge_graph.py command line interface
aws_infrastructure/       CDK app and stack, AgentCore gateway tool schema, Lambda tool handler
tests/                    unit tests, adapter request shape tests, end to end checks per domain, CDK synth test
docs/                     architecture, target state, run and deploy guide, talk track, decision records, generated results
domain_runs/              written by the stages: one workspace per domain with input_data/ and generated_outputs/
```

## Commands

Every command below runs from the repository home. These are the only commands the documentation relies on.

### Set up and run locally

The repository needs Python 3.11 or later. If `python3 --version` reports 3.10 or lower and conda is installed, build the virtual environment from a conda Python 3.12:

```
conda create -y -n okga_python312 python=3.12
conda activate okga_python312
python -m venv .venv
conda deactivate
source .venv/bin/activate
python --version
pip install -r requirements.txt
```

Otherwise:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run every domain, then the tests:

```
python pipeline_stages/run_all_pipeline_stages.py --domain all
python -m pytest tests -q
```

Run one domain:

```
python pipeline_stages/run_all_pipeline_stages.py --domain pharma
python pipeline_stages/run_all_pipeline_stages.py --domain insurance
python pipeline_stages/run_all_pipeline_stages.py --domain lending
```

Run one stage at a time for a domain:

```
python pipeline_stages/stage_01_generate_synthetic_sources.py --domain insurance
python pipeline_stages/stage_02_check_ontology_and_coverage.py --domain insurance
python pipeline_stages/stage_03_map_sources_to_named_graphs.py --domain insurance
python pipeline_stages/stage_04_resolve_business_terms.py --domain insurance
python pipeline_stages/stage_05_validate_reason_and_troubleshoot.py --domain insurance
python pipeline_stages/stage_06_load_graph_store_and_project.py --domain insurance
python pipeline_stages/stage_07_run_grounded_agent.py --domain insurance
python pipeline_stages/stage_08_compare_grounding_approaches.py --domain insurance
```

Without `--domain`, a stage uses `OKGA_DOMAIN` if it is set, then the `domain` value in `configuration/pipeline_settings.yaml` (pharma).

### Ask the agent

Pharma:

```
python agent_interface/ask_the_knowledge_graph.py "Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes?"
python agent_interface/ask_the_knowledge_graph.py "What is the definition of Enrolled Subject?"
python agent_interface/ask_the_knowledge_graph.py --json "List the PII columns exposed by the Subject Visit Timeline data product."
python agent_interface/ask_the_knowledge_graph.py "Who is the steward of the Compound Potency Panel data product?"
python agent_interface/ask_the_knowledge_graph.py "Which tables are upstream of the Subject Visit Timeline data product?"
python agent_interface/ask_the_knowledge_graph.py "Where is DOB stored? List the physical columns."
python agent_interface/ask_the_knowledge_graph.py "Who approved the Snowflake license?"
```

Insurance:

```
python agent_interface/ask_the_knowledge_graph.py --domain insurance "Which data products are affected if claims_lakehouse.bronze.claim_center_extract changes?"
python agent_interface/ask_the_knowledge_graph.py --domain insurance "Which tables are upstream of the Loss Ratio by Product data product?"
python agent_interface/ask_the_knowledge_graph.py --domain insurance "How do our sources define Date of Loss?"
python agent_interface/ask_the_knowledge_graph.py --domain insurance "Which claims are routed to the Special Investigations Unit work queue?"
python agent_interface/ask_the_knowledge_graph.py --domain insurance "Who is the steward of the Provider Network Adequacy data product?"
```

Lending:

```
python agent_interface/ask_the_knowledge_graph.py --domain lending "What is the definition of Days Past Due?"
python agent_interface/ask_the_knowledge_graph.py --domain lending "Which loans are in the 90 Days Past Due status?"
python agent_interface/ask_the_knowledge_graph.py --domain lending "Which data products are affected if RISK_DB.CURATED.CHARGE_OFF changes?"
python agent_interface/ask_the_knowledge_graph.py --domain lending "What interest rate does the bank charge on a new auto loan today?"
```

What some of these show: an impact question that starts in the Databricks lakehouse and ends in a Snowflake finance mart; a term whose two current definitions come from different departments, each with its source page; a routing decision returned with the triage rule behind every claim; a correct empty answer where no steward is recorded; and a question the graph cannot answer being declined.

### Use a local model through Ollama

Install Ollama from ollama.com, then:

```
ollama pull qwen2.5:14b-instruct
export OKGA_LANGUAGE_MODEL_PROVIDER=ollama
python pipeline_stages/stage_07_run_grounded_agent.py --domain insurance
python pipeline_stages/stage_08_compare_grounding_approaches.py --domain insurance
```

Any Ollama model that supports structured output works; set `OKGA_OLLAMA_MODEL_NAME` to change it.

### Use Amazon Bedrock models

```
export OKGA_LANGUAGE_MODEL_PROVIDER=bedrock
export OKGA_BEDROCK_REGION=us-east-1
export OKGA_BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0
python pipeline_stages/stage_07_run_grounded_agent.py --domain insurance
python pipeline_stages/stage_08_compare_grounding_approaches.py --domain insurance
```

AWS credentials come from the standard chain (for example `aws configure sso`). Check that the model or inference profile is enabled for your account in that Region.

### Pull glossary pages from a live Confluence space

```
export OKGA_CONFLUENCE_BASE_URL=https://your-site.atlassian.net
export OKGA_CONFLUENCE_SPACE_KEY=DATAGOV
export OKGA_CONFLUENCE_USER_EMAIL=you@example.com
export OKGA_CONFLUENCE_API_TOKEN=your-token
python pipeline_stages/stage_00_pull_live_confluence_pages.py --domain insurance
export OKGA_CONFLUENCE_SOURCE=live
python pipeline_stages/run_all_pipeline_stages.py --domain insurance
```

Glossary pages need a table with the header row Term, Definition, Synonyms, Steward, Physical columns. Stage 1 still writes the synthetic exports for the other systems.

### Deploy to AWS

Needs Node.js, the AWS CLI v2 and AWS credentials. Full notes, costs and teardown are in `docs/run_and_deploy_guide.md`. The stack serves one domain; `-c domain=` chooses it (pharma when omitted).

```
npm install -g aws-cdk
cd aws_infrastructure
cdk bootstrap
cdk deploy -c domain=insurance
cd ..
```

Load the graph into Neptune. Replace the placeholders with the stack outputs `GraphLoadBucketName` and `GroundedAgentFunctionName`:

```
aws s3 cp domain_runs/insurance/generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/all_named_graphs.nq s3://BUCKET_NAME/bulk-load/all_named_graphs.nq
aws lambda invoke --function-name FUNCTION_NAME --cli-binary-format raw-in-base64-out --payload '{"operation": "bulk_load", "s3_uri": "s3://BUCKET_NAME/bulk-load/all_named_graphs.nq"}' bulk_load_response.json
aws lambda invoke --function-name FUNCTION_NAME --cli-binary-format raw-in-base64-out --payload '{"operation": "load_status", "load_id": "LOAD_ID_FROM_RESPONSE"}' load_status_response.json
aws lambda invoke --function-name FUNCTION_NAME --cli-binary-format raw-in-base64-out --payload '{"operation": "ask", "question": "Who is the steward of the Claim Triage Queue data product?"}' answer_response.json
```

Upload the knowledge base documents for the managed GraphRAG comparison arm:

```
aws s3 sync domain_runs/insurance/generated_outputs/stage_06_graph_store/bedrock_knowledge_base_documents s3://BUCKET_NAME/knowledge-base-documents/
```

Tear down:

```
cd aws_infrastructure
cdk destroy
cd ..
```

## Related work

The insurance pack models claims, coverage and eligibility at the metadata and semantic layer. The analysis of patient level claims data, across heterogeneous commercial claims layouts with enrollment spans, medical and pharmacy benefits and inpatient cost, is in a separate repository: https://github.com/muluayele999/rwe-rwd-analytics (the `rareNeurologyClaimsEpidemiology` and `respiratoryAndLupusComparativeEffectiveness` projects).

## Documentation

- `docs/architecture.md`: components, data flow, domain packs, named graphs, IRI policy, where AI, ML and deterministic code sit
- `docs/semantic_layer_target_state_architecture.md`: target state, governance operating model and phased roadmap for an enterprise semantic layer
- `docs/domain_pack_authoring_guide.md`: what a new domain needs, file by file
- `docs/run_and_deploy_guide.md`: local Mac, AWS, and notes for Azure, GCP and Databricks
- `docs/presentation_talk_track.md`: a ten minute walkthrough
- `docs/competency_questions.md`: the competency questions of every domain and how each is answered
- `docs/decision_records/`: ADR-001 to ADR-014
- `docs/generated_results/`: the cross domain summary, and per domain the troubleshooting casebook and evaluation results, written by stages 5 and 8 and by the run-all script

## License

Copyright (c) 2026 Mulu Ayele, HealthMed Precision AI LLC. All rights reserved. The code is published for viewing and evaluation only; any other use needs written permission. See `LICENSE`.
