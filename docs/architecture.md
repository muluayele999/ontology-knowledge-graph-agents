# Architecture

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track)

## Problem

Enterprise metadata sits in several systems that each know part of the story. Snowflake knows tables, columns and tags. IDMC knows lineage, business terms, data quality rules and data products. Confluence holds the glossary and the prose that stewards actually maintain, including older page versions that still circulate. The CTMS reference extract knows which studies, compounds and indications exist. An agent asked "which data products break if the compound master changes" or "how do we define an enrolled subject" needs all four joined, with the source of every fact attached, and it must say so when the graph does not hold the answer.

## Data flow

```mermaid
flowchart LR
    subgraph Sources
        SF[Snowflake INFORMATION_SCHEMA and TAG_REFERENCES]
        IDMC[IDMC catalog and lineage export]
        CONF[Confluence pages, storage format, all versions]
        CTMS[CTMS reference extract]
    end
    SF --> MAP[Declarative mappings, YAML]
    IDMC --> MAP
    CTMS --> MAP
    CONF --> PARSE[Storage format parser] --> MAP
    MAP --> NG[One named graph per source plus provenance graph]
    NG --> ER[Entity resolution: rules, similarity ranking, steward log]
    ER --> RES[entity_resolution graph]
    NG --> RULES[Materialization rules]
    RES --> RULES
    RULES --> INF[inferred graph]
    NG --> SHACL[SHACL validation]
    INF --> SHACL
    NG --> STORE[(SPARQL store: Oxigraph or Neptune)]
    RES --> STORE
    INF --> STORE
    STORE --> LPG[openCypher CSV projection]
    STORE --> AGENT[Grounded answer agent]
    AGENT --> CHECK[Groundedness checker]
    CHECK --> OUT[Answer with evidence and verdict]
```

## Stages

| Stage | Script | Produces |
|---|---|---|
| 0 (optional) | `stage_00_pull_live_confluence_pages.py` | Live Confluence pages and versions in the export layout |
| 1 | `stage_01_generate_synthetic_sources.py` | Source exports, steward log, ground truth for scoring, 43 evaluation questions with gold answers computed from the raw exports |
| 2 | `stage_02_check_ontology_and_coverage.py` | Ontology named graphs; check that mappings and queries only use declared terms |
| 3 | `stage_03_map_sources_to_named_graphs.py` | Parsed Confluence JSON; source named graphs; provenance graph |
| 4 | `stage_04_resolve_business_terms.py` | Canonical terms, crosswalk, review queue, conflict report, resolution metrics |
| 5 | `stage_05_validate_reason_and_troubleshoot.py` | inferred graph, SHACL report, troubleshooting casebook |
| 6 | `stage_06_load_graph_store_and_project.py` | Loaded store, Neptune RDF bulk load file, openCypher CSV, Kuzu database, parity report, knowledge base documents |
| 7 | `stage_07_run_grounded_agent.py` | Transcripts and scores for the configured model provider |
| 8 | `stage_08_compare_grounding_approaches.py` | Comparison across four approaches, checker sensitivity |

## Named graphs

| Named graph | Content | Written by |
|---|---|---|
| `graph/ontology/core`, `graph/ontology/pharma` | T-box only | stage 2 |
| `graph/snowflake` | databases, schemas, tables, columns, classification tags | stage 3 |
| `graph/idmc` | people, systems, integration tasks, column mappings, business terms and definitions, data quality rules, data products | stage 3 |
| `graph/ctms_reference` | compounds, indications, studies, sites, enrollment by site | stage 3 |
| `graph/confluence` | page versions, glossary terms per page version, definition statements | stage 3 |
| `graph/provenance` | which file and source system each named graph came from | stage 3 |
| `graph/entity_resolution` | canonical terms and their `skos:exactMatch` links with the resolution method | stage 4 |
| `graph/inferred` | lineage (`okg:feeds`), inverses, superclass typing, PROV derivations | stage 5 |

A reload of one source replaces one named graph. Derived facts never mix into a source graph, so every evidence quad the agent returns names a source system or the rule set.

## IRI policy

Instance IRIs live under `https://data.example.org/okga/`. Tables and columns are minted from the fully qualified name `DATABASE.SCHEMA.TABLE[.COLUMN]` in every mapping that refers to them, so IDMC lineage and Confluence physical column references land on the Snowflake nodes without a join step. Glossary terms are minted per source and per page version; the canonical term is a separate node. No blank nodes are produced, which keeps Neptune bulk loads safe (troubleshooting case TC02).

## Where AI, ML and deterministic code sit

| Step | Method | Why |
|---|---|---|
| Source mapping, parsing, IRI minting | Deterministic | Must be repeatable and reviewable as configuration |
| Term merge decisions | Deterministic rules | A merge changes what every downstream answer means |
| Candidate term pairs | ML (TF-IDF character n-gram similarity) | Ranks pairs for a steward; never merges alone |
| Accepting a candidate merge | Human steward, recorded in the adjudication log | Accountability for glossary meaning |
| Lineage, impact, completeness, conflicts | Deterministic SPARQL, rules and SHACL | Exact answers exist; a model adds risk and no value |
| Question routing | Language model when configured, rules otherwise; invalid output falls back to rules | Natural language variation is where a model helps |
| Entity linking | Deterministic label index built from the graph | Slot values must be graph IRIs, never free text |
| Fact retrieval | Deterministic template SPARQL | The facts an answer rests on must not depend on generation |
| Answer phrasing | Language model when configured, template renderer otherwise | Phrasing is low risk once claims are checked |
| Groundedness check | Deterministic | The check cannot share failure modes with the thing it checks |
| Harmonized definition drafts | Language model, written to a review file only | Useful starting text for a steward, never asserted |

## Grounding contract

An answer is returned only if every claim it makes is matched by a quad in the evidence bundle (directly, along a property path, or through a chain of properties), every answer label belongs to a supported claim, every graph entity named in the text is in the evidence, and every quoted definition equals a supported literal. A language model answer that fails is discarded and the deterministic rendering of the same evidence is returned, with the rejection kept in the transcript. A question with no matching template, or with an entity that cannot be linked, is declined with the reason. The known limit is stated in `knowledge_graph_library/groundedness_checker.py`: an invented statement that names no graph entity and is not quoted would pass, which is why answers must carry their facts as claims.

## Local and AWS mapping

| Concern | Local | AWS |
|---|---|---|
| SPARQL store | Oxigraph (embedded) | Amazon Neptune Database, IAM authentication, private subnets |
| Bulk load | `pyoxigraph` bulk load of the same N-Quads file | Neptune bulk loader from S3, started through the Lambda tool |
| Property graph | Kuzu loaded from the Neptune openCypher CSV | Neptune openCypher bulk load of the same CSV, when a property graph consumer needs it |
| Agent tool | Python call | Lambda behind an Amazon Bedrock AgentCore Gateway target (MCP, IAM) |
| Agent loop | `agent_interface/ask_the_knowledge_graph.py` | AgentCore managed harness with a Bedrock model and the gateway tool |
| Language model | Deterministic stand-in or Ollama | Bedrock Converse with a forced tool call |
| Managed GraphRAG comparison | not available | Bedrock Knowledge Base on Neptune Analytics over the exported documents |
