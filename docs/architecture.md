# Architecture

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

## Problem

Enterprise metadata sits in several systems that each know part of the story. The warehouses (Snowflake, and in the insurance domain a Databricks lakehouse under Unity Catalog) know tables, columns and tags. IDMC knows lineage, business terms, data quality rules and data products. Confluence holds the glossary and the prose that stewards actually maintain, including older page versions that still circulate. A reference extract from the operational system knows which domain entities exist: studies and compounds, policies and claims, or loans and portfolios. An agent asked "which data products break if the claims extract changes" or "how do we define days past due" needs all of these joined, with the source of every fact attached, and it must say so when the graph does not hold the answer.

The same problem recurs in every industry. Version 2 therefore separates the engine, which is the same for every business, from the domain pack, which carries what differs.

## Engine and domain packs

```mermaid
flowchart TB
    subgraph Engine["Engine (domain neutral, knowledge_graph_library/)"]
        GEN[Export writers] --> MAP[Declarative mapping engine]
        MAP --> ER[Entity resolution]
        ER --> VAL[Materialization rules and SHACL]
        VAL --> STORE[Graph store adapters, projection, JSON-LD]
        STORE --> AGENT[Grounded agent and checker]
        AGENT --> EVAL[Evaluation and comparison arms]
    end
    subgraph Pack["Domain pack (one per business)"]
        CAT[Source catalog: tables, tasks, terms, glossary pages, people]
        REF[Reference extract of domain entities]
        ONT[Ontology module and SHACL shapes]
        MAPS[Mapping specifications]
        CQ[Domain competency templates, routing rules, gold answer functions]
        CASE[Casebook settings]
    end
    CORE[Core ontology and core shapes] --> VAL
    Pack --> Engine
```

| Part | Shared by every domain | Supplied by the pack |
|---|---|---|
| Ontology | `ontology/core_enterprise_metadata_ontology.ttl`: systems, databases, tables, columns, data products, lineage, glossary, definitions, page versions | `ontology/domain_modules/<module>.ttl`: the domain entities and one bridge property from data products to them |
| Shapes | `ontology/shacl_shapes/enterprise_metadata_shapes.ttl` | `ontology/shacl_shapes/domain_modules/<shapes>.ttl` |
| Mappings | The mapping engine and its template language | `mappings/<domain>/*.yaml` |
| Competency questions | CQ01 to CQ06, CQ08, CQ10 and CQ11 (metadata questions) | CQ07, CQ09 and CQ12 (domain questions), routing rules, answer wording, gold answer functions |
| Troubleshooting | The eight cases and their measurements | The tables, terms and wording each case uses |
| Agent, checker, evaluation | All of it | Nothing |

The contract is `knowledge_graph_library/domain_pack_contract.py`. `docs/domain_pack_authoring_guide.md` lists what a new domain needs. ADR-010 records the choice.

## Domains in this repository

| Domain | Warehouses | Reference extract | Domain questions | Seeded defects |
|---|---|---|---|---|
| Pharma research and development | Snowflake | CTMS: compounds, indications, studies, sites | Studies of a compound in a phase; data products covering an indication | DP-04 without steward; visit backfill writeback cycle; Enrolled Subject and Randomization Date conflict; two STUDY tables |
| Insurance policy, claims and dental benefits | Snowflake and Databricks Unity Catalog | Lines of business, products, coverage types, policies, policy coverages, claims, work queues, triage rules | Policies of a product in a policy year; data products covering a line of business; claims routed to a work queue with the rule behind each | DP-06 without steward; reserve true-up writeback cycle in the lakehouse; Date of Loss and Loss Ratio conflict; two POLICY tables |
| Consumer and commercial lending | Snowflake | Portfolios, loan products, applications, loans, risk grades, delinquency statuses | Loans of a product originated in a year; data products covering a portfolio; loans in a delinquency status | DP-05 without steward; charge-off reversal writeback cycle; Days Past Due and Origination Date conflict; two LOAN tables |

## Data flow for one domain

```mermaid
flowchart LR
    subgraph Sources
        SF[Snowflake INFORMATION_SCHEMA and TAG_REFERENCES]
        DBX[Databricks Unity Catalog information_schema and column_tags]
        IDMC[IDMC catalog and lineage export]
        CONF[Confluence pages, storage format, all versions]
        REFX[Domain reference extract]
    end
    SF --> MAP[Declarative mappings, YAML]
    DBX --> MAP
    IDMC --> MAP
    REFX --> MAP
    CONF --> PARSE[Storage format parser] --> MAP
    MAP --> NG[One named graph per source plus provenance graph]
    NG --> ER[Entity resolution: rules, similarity ranking, steward log]
    ER --> RES[entity_resolution graph]
    NG --> RULES[Materialization rules]
    RES --> RULES
    RULES --> INF[inferred graph]
    NG --> SHACL[SHACL validation, core and domain shapes]
    INF --> SHACL
    NG --> STORE[(SPARQL store: Oxigraph or Neptune)]
    RES --> STORE
    INF --> STORE
    STORE --> LPG[openCypher CSV projection]
    STORE --> JSONLD[JSON-LD exports]
    STORE --> AGENT[Grounded answer agent]
    AGENT --> CHECK[Groundedness checker]
    CHECK --> OUT[Answer with evidence and verdict]
```

## Stages

Every stage takes `--domain pharma | insurance | lending` and reads and writes only that domain's workspace, `domain_runs/<domain>/`.

| Stage | Script | Produces |
|---|---|---|
| 0 (optional) | `stage_00_pull_live_confluence_pages.py` | Live Confluence pages and versions in the export layout |
| 1 | `stage_01_generate_synthetic_sources.py` | Source exports, steward log, ground truth for scoring, evaluation questions with gold answers computed from the raw exports |
| 2 | `stage_02_check_ontology_and_coverage.py` | Ontology named graphs; check that mappings and queries only use declared terms |
| 3 | `stage_03_map_sources_to_named_graphs.py` | Parsed Confluence JSON; source named graphs; provenance graph |
| 4 | `stage_04_resolve_business_terms.py` | Canonical terms, crosswalk, review queue, conflict report, resolution metrics |
| 5 | `stage_05_validate_reason_and_troubleshoot.py` | inferred graph, SHACL report, troubleshooting casebook |
| 6 | `stage_06_load_graph_store_and_project.py` | Loaded store, Neptune RDF bulk load file, openCypher CSV, Kuzu database, parity report, JSON-LD exports, knowledge base documents |
| 7 | `stage_07_run_grounded_agent.py` | Transcripts and scores for the configured model provider |
| 8 | `stage_08_compare_grounding_approaches.py` | Comparison across four approaches, checker sensitivity, evaluation summary |

`run_all_pipeline_stages.py --domain all` runs the eight stages for each domain in turn and writes `docs/generated_results/cross_domain_summary.md`.

## Named graphs

| Named graph | Content | Written by |
|---|---|---|
| `graph/ontology/core`, `graph/ontology/<domain>` | T-box only | stage 2 |
| `graph/snowflake` | databases, schemas, tables, columns, classification tags held in Snowflake | stage 3 |
| `graph/databricks_unity_catalog` (insurance) | catalogs, schemas, tables, columns, column tags held in Unity Catalog | stage 3 |
| `graph/idmc` | people, systems, integration tasks, column mappings, business terms and definitions, data quality rules, data products | stage 3 |
| `graph/<reference extract>` | the domain entities: `ctms_reference`, `policy_and_claims_reference` or `loan_servicing_reference` | stage 3 |
| `graph/confluence` | page versions, glossary terms per page version, definition statements | stage 3 |
| `graph/provenance` | which file and source system each named graph came from | stage 3 |
| `graph/entity_resolution` | canonical terms and their `skos:exactMatch` links with the resolution method | stage 4 |
| `graph/inferred` | lineage (`okg:feeds`), inverses, superclass typing, PROV derivations | stage 5 |

A reload of one source replaces one named graph. Derived facts never mix into a source graph, so every evidence quad the agent returns names a source system or the rule set.

## IRI policy

Instance IRIs live under `https://data.example.org/okga/`. Tables and columns are minted from the fully qualified name `DATABASE.SCHEMA.TABLE[.COLUMN]` in every mapping that refers to them, so IDMC lineage and Confluence physical column references land on the warehouse nodes without a join step.

The insurance and lending packs mint tables under the platform neutral path `warehouse/`, and record the platform as the database's `okg:hostedIn` system. A claims table in Databricks and a finance table in Snowflake therefore join through IDMC lineage with no platform specific code, and a table keeps its IRI if it migrates between platforms. Catalog names must be unique across platforms. The pharma pack keeps its version 1 path `snowflake/` so its published results reproduce exactly. ADR-011 records the choice.

Glossary terms are minted per source and per page version; the canonical term is a separate node. No blank nodes are produced, which keeps Neptune bulk loads safe (troubleshooting case TC02).

## Operational decisions as graph facts

The insurance pack models one operational decision: routing an open claim to a work queue. The routing and the rule that made it are both loaded as facts (`ins:routedToWorkQueue`, `ins:routedByTriageRule`), and a SHACL shape requires that every routed claim names a rule targeting the same queue. The agent can then answer "which claims are in the Special Investigations Unit queue, and why" from evidence, and a routing without a reason is a validation failure rather than an unexplained row. ADR-014 records the choice.

## Exchange formats

Stage 6 writes the T-box modules and the data product catalog as JSON-LD with a prefix context, and reads each file back to confirm it holds the same triples. JSON-LD is the format DPROD publishes in and the one most catalog and API consumers accept without an RDF library. The N-Quads file remains the bulk load and system of record format. ADR-012 records the choice.

## Where AI, ML and deterministic code sit

| Step | Method | Why |
|---|---|---|
| Source mapping, parsing, IRI minting | Deterministic | Must be repeatable and reviewable as configuration |
| Term merge decisions | Deterministic rules | A merge changes what every downstream answer means |
| Candidate term pairs | ML (TF-IDF character n-gram similarity) | Ranks pairs for a steward; never merges alone |
| Accepting a candidate merge | Human steward, recorded in the adjudication log | Accountability for glossary meaning |
| Lineage, impact, completeness, conflicts, decision provenance | Deterministic SPARQL, rules and SHACL | Exact answers exist; a model adds risk and no value |
| Claim triage routing | Deterministic rules in priority order | An operational decision must be reproducible and explainable |
| Question routing | Language model when configured, rules otherwise; invalid output falls back to rules | Natural language variation is where a model helps |
| Entity linking | Deterministic label index built from the graph | Slot values must be graph IRIs, never free text |
| Fact retrieval | Deterministic template SPARQL | The facts an answer rests on must not depend on generation |
| Answer phrasing | Language model when configured, template renderer otherwise | Phrasing is low risk once claims are checked |
| Groundedness check | Deterministic | The check cannot share failure modes with the thing it checks |
| Harmonized definition drafts | Language model, written to a review file only | Useful starting text for a steward, never asserted |

## Grounding contract

An answer is returned only if every claim it makes is matched by a quad in the evidence bundle (directly, along a property path, or through a chain of properties), every answer label belongs to a supported claim, every graph entity named in the text is in the evidence, and every quoted definition equals a supported literal. A language model answer that fails is discarded and the deterministic rendering of the same evidence is returned, with the rejection kept in the transcript. A question with no matching template, or with an entity that cannot be linked, is declined with the reason. The known limit is stated in `knowledge_graph_library/groundedness_checker.py`: an invented statement that names no graph entity and is not quoted would pass, which is why answers must carry their facts as claims.

The mention rule applies to the template renderer too. While building the insurance pack, the first wording of the CQ07 answer ("Policy year 2025 policies of ...") was rejected because "Policy Year" is also a glossary term that was not in the evidence; the wording was changed, not the checker.

## Local and AWS mapping

| Concern | Local | AWS |
|---|---|---|
| SPARQL store | Oxigraph (embedded) | Amazon Neptune Database, IAM authentication, private subnets |
| Bulk load | `pyoxigraph` bulk load of the same N-Quads file | Neptune bulk loader from S3, started through the Lambda tool |
| Property graph | Kuzu loaded from the Neptune openCypher CSV | Neptune openCypher bulk load of the same CSV, when a property graph consumer needs it |
| Agent tool | Python call | Lambda behind an Amazon Bedrock AgentCore Gateway target (MCP, IAM), serving the domain chosen at deploy time |
| Agent loop | `agent_interface/ask_the_knowledge_graph.py` | AgentCore managed harness with a Bedrock model and the gateway tool |
| Language model | Deterministic stand-in or Ollama | Bedrock Converse with a forced tool call |
| Managed GraphRAG comparison | not available | Bedrock Knowledge Base on Neptune Analytics over the exported documents |
