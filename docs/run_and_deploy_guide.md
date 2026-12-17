# Run and deploy guide

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

All commands referred to here are listed in the README under Commands. Run them from the repository home unless the README says otherwise.

## Local Mac

Requirements: Python 3.11 or later. Node.js is only needed for the CDK synth test and for deploying; without it, `tests/test_cloud_infrastructure_synth.py` fails and the other tests still run.

1. Create a virtual environment and install `requirements.txt`.
2. Run `pipeline_stages/run_all_pipeline_stages.py --domain all`. All three domains take about half a minute on a laptop. Each stage prints its counts; stage 5 exits with an error if any troubleshooting case fails to verify, and stage 6 exits with an error if openCypher and SPARQL answers differ or a JSON-LD export does not read back to the same triples.
3. Run the tests. The end to end tests run for every domain whose workspace exists and skip the others.
4. Ask questions with `agent_interface/ask_the_knowledge_graph.py`, adding `--domain insurance` or `--domain lending` for those domains.

Each domain has its own workspace, `domain_runs/<domain>/`, holding `input_data/` and `generated_outputs/`. Deleting a workspace and rerunning that domain rebuilds it from the fixed seed.

Outputs to look at first:
- `docs/generated_results/cross_domain_summary.md`
- `docs/generated_results/<domain>/evaluation_results.md`
- `docs/generated_results/<domain>/troubleshooting_casebook.md`
- `domain_runs/<domain>/generated_outputs/stage_07_agent/sample_transcripts_deterministic.md`
- `domain_runs/<domain>/generated_outputs/stage_05_validation/shacl_validation_report.txt`
- `domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/steward_review_queue.csv`
- `domain_runs/<domain>/generated_outputs/stage_06_graph_store/jsonld_export/`

### Ollama

Start the Ollama application, pull the model, set `OKGA_LANGUAGE_MODEL_PROVIDER=ollama`, and rerun stages 7 and 8 (stage 4 also drafts harmonized definitions when a model is configured). Stage 8 then runs the text-to-SPARQL arm and the language model reader in the vector arm. A model that ignores the structured output schema shows up as rejected answers in `agent_scores_ollama.json` and as rejected queries in `per_question_results.csv`.

### Bedrock from the laptop

Set `OKGA_LANGUAGE_MODEL_PROVIDER=bedrock`, the Region and the model or inference profile id. The adapter calls the Converse API and forces a tool call so the reply must match a JSON schema. The graph store stays local unless `OKGA_GRAPH_STORE_BACKEND=neptune` is set, which only works from inside the VPC (see below).

## AWS

### What the stack creates

`aws_infrastructure/knowledge_graph_infrastructure_stack.py`:
- VPC with two isolated private subnets and an S3 gateway endpoint, no NAT gateway
- Neptune Database cluster (IAM authentication, encrypted) and one `db.t4g.medium` instance
- Neptune bulk loader role associated with the cluster
- S3 bucket for N-Quads loads and knowledge base documents
- Lambda function in the VPC: the grounded agent with the deterministic router for the deployed domain (`OKGA_DOMAIN`), used as the gateway tool and for starting bulk loads
- Amazon Bedrock AgentCore Gateway (MCP protocol, IAM inbound auth) with the Lambda as a tool target exposing `answer_from_knowledge_graph` and `list_competency_templates`
- AgentCore managed agent harness using the Bedrock model in `cdk.json` and the gateway tool

The agent tier uses AgentCore because Amazon Bedrock Agents, now called Agents Classic, closed to new customers on July 30, 2026 (ADR-007).

### Deploy

1. Install the CDK command line with npm and confirm AWS credentials with the AWS CLI.
2. In `aws_infrastructure/cdk.json`, set `foundation_model_id` to a model or inference profile your account can use in the target Region.
3. From `aws_infrastructure`, run `cdk bootstrap` once per account and Region, then `cdk deploy -c domain=<domain>`. The domain sets the Lambda's `OKGA_DOMAIN` and the scope sentence in the harness instructions; pharma is used when it is omitted. The CDK app installs `rdflib` and `requests` into the Lambda package with pip, so Docker is not needed.
4. Note the stack outputs.

### Load and query Neptune

Neptune has no public endpoint. The Lambda sits in the same VPC, so loads and test questions go through it:
1. Copy the domain's `all_named_graphs.nq` (under `domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/`) to the bucket. Load the same domain the stack was deployed for.
2. Invoke the Lambda with `bulk_load`, then poll with `load_status` until the status is `LOAD_COMPLETED`.
3. Invoke the Lambda with `ask` and compare the answer with the local agent's answer to the same question.
4. Open the harness in the AgentCore console and use its test window to put questions to the agent loop.

To run stages 7 and 8 with `OKGA_GRAPH_STORE_BACKEND=neptune`, run them from a machine inside the VPC (for example a SageMaker notebook or an EC2 instance in the private subnets, reached through Session Manager). The laptop cannot reach the cluster directly, by design.

### Managed GraphRAG comparison arm

1. Sync `bedrock_knowledge_base_documents` to the bucket under `knowledge-base-documents/`.
2. In the Bedrock console create a knowledge base, choose Amazon Neptune Analytics (GraphRAG) as the vector store with the quick create option, and point the S3 data source at that prefix. Sync the data source.
3. Set `OKGA_BEDROCK_KNOWLEDGE_BASE_ID` and run stage 8 with the Bedrock provider.

When the comparison is done, delete the knowledge base first and then the Neptune Analytics graph; deleting the knowledge base does not delete the graph, and the graph keeps billing.

### Cost and teardown

Neptune bills for the instance whenever it runs, idle or not. The AgentCore harness, gateway, Lambda and Bedrock calls bill per use. Check current pricing pages before deploying, set a billing alarm, and run `cdk destroy` when finished. The bucket is set to delete its objects on stack deletion.

## Azure, GCP and Databricks

None of these is built in this repository. The notes below say what would change.

**Azure.** There is no managed RDF store. The RDF system of record would run as GraphDB or Stardog on AKS or from the marketplace, reached through a new store adapter (both speak SPARQL 1.1 over HTTP, so the adapter is small). Azure Cosmos DB for Apache Gremlin could hold the property graph projection, but it speaks Gremlin, so the openCypher templates would need Gremlin equivalents. An Azure OpenAI adapter would implement `structured_call` in `language_model_adapters.py`.

**GCP.** Spanner Graph holds property graphs queried with GQL, so it fits the projection, not the RDF record. The RDF store would again be GraphDB or Stardog on GKE. A Vertex AI adapter would implement `structured_call`.

**Databricks.** The insurance pack already reads Unity Catalog `information_schema` tables and `column_tags` through `mappings/insurance_policy_claims_and_dental_benefits/databricks_unity_catalog_mapping.yaml`, so Databricks as a metadata source is covered. To run the pipeline itself on Databricks: stages 1 to 8 are plain Python and run as a Databricks job, with each domain workspace on a Unity Catalog volume, and the exports read from `system.information_schema` with a SQL warehouse instead of from files. The graph store stays external (Neptune or a SPARQL server), and a Databricks model serving adapter would implement `structured_call`.
