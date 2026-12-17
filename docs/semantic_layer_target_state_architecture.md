# Semantic layer target state architecture

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

This document describes the target state an enterprise semantic layer in this repository's pattern would reach, the governance model that keeps it correct, and a phased plan to get there. Every component named here exists in the repository and runs on synthetic data; the plan says where client data, client systems and client people take over.

## 1. What the semantic layer is for

Three groups need the same thing from different directions.

| Consumer | Question they ask | What they need from the layer |
|---|---|---|
| Business and executive users | What does this measure mean, which number is right, who owns it | One governed definition per term, with the disagreements visible and owned |
| Data engineering and platform teams | What breaks if I change this table, what personal data does this product expose | Lineage and classification across warehouses, at table and column level |
| AI applications and agents | What can I say, and from what evidence | Facts with sources, a fixed query surface, and a check before anything is returned |

The layer is the meaning and the metadata. The data itself stays in Snowflake, Databricks and the operational systems (ADR-005).

## 2. Target state

```mermaid
flowchart TB
    subgraph Sources["Systems of record (unchanged)"]
        W1[Snowflake]
        W2[Databricks Unity Catalog]
        CAT[IDMC catalog and lineage]
        WIKI[Confluence glossary pages]
        OPS[Operational systems: policy admin, claims, servicing, CTMS]
    end
    subgraph Semantic["Semantic layer"]
        ONT[Core ontology and domain modules]
        SH[SHACL data contracts]
        MAPS[Declarative mappings]
        KG[(Knowledge graph: RDF system of record, named graph per source)]
        GL[Resolved business glossary]
        PG[Property graph projection]
        JL[JSON-LD exports]
    end
    subgraph Serving["Serving"]
        API[Template query API and MCP tool]
        AG[Grounded agents]
        BI[Catalog and BI integrations]
    end
    Sources --> MAPS --> KG
    ONT --> KG
    SH --> KG
    KG --> GL
    KG --> PG
    KG --> JL
    KG --> API --> AG
    JL --> BI
    PG --> BI
```

### Layers and their rules

| Layer | Holds | Rule that keeps it correct | In this repository |
|---|---|---|---|
| Ontology | Classes and properties: a core for enterprise metadata, one module per business domain | Every term a mapping or query uses must be declared; checked before any data is built | `ontology/`, stage 2 |
| Data contracts | SHACL shapes: completeness, typing, cardinality, cross-entity agreement, decision provenance | Run after every load; violations block release, warnings route to an owner | `ontology/shacl_shapes/`, stage 5 |
| Mappings | One YAML specification per source system | A change to how a source is represented is a reviewed configuration change, not code | `mappings/<domain>/`, stage 3 |
| Knowledge graph | One named graph per source, plus provenance, entity resolution and inferred graphs | Derived facts never enter a source graph; a reload replaces one graph | stages 3 to 6 |
| Glossary | Canonical terms linked to every source term, with every current definition kept | Rules decide merges, similarity ranks candidates, a steward approves | stage 4, ADR-009 |
| Projections and exports | openCypher property graph, JSON-LD | Each projection is checked against the graph: answer parity, round trip identity | stage 6 |
| Serving | Template SPARQL behind an API and an MCP tool; agents that phrase answers | No fact reaches a user without evidence; answers are checked claim by claim | stages 7 and 8, `aws_infrastructure/` |

### Design principles

1. Meaning is modeled once and reused. Warehouses, catalogs and agents read the same ontology; none keeps its own copy of what a term means.
2. Platform neutral identifiers. A table is identified by its fully qualified name, not by the platform that hosts it (ADR-011). Migration between Snowflake and Databricks does not change meaning.
3. Disagreement is data. Conflicting definitions are kept with their sources and surfaced as warnings for an owner, never silently collapsed (troubleshooting case TC06).
4. Closed world checks for completeness, open world reasoning for meaning (TC03).
5. Decisions carry their reasons. Where the layer records an operational decision, it records the rule that made it, and validates the pair (ADR-014).
6. AI at the edges. Models route questions and phrase answers; facts come from deterministic queries; a deterministic checker has the last word (ADR-004, ADR-007).
7. Industry ontologies are aligned per class, not imported wholesale (ADR-013).

## 3. Governance operating model

| Role | Owns | Acts on |
|---|---|---|
| Semantic architect | Core ontology, IRI policy, module boundaries, decision records | Stage 2 problems, new module requests |
| Domain ontology owner (one per domain) | Domain module, domain shapes, competency questions | Domain SHACL results, alignment decisions to FIBO, ACORD or other standards |
| Data steward (per term family) | Definitions and merge decisions | The steward review queue and the conflicting definitions report |
| Data product owner | A data product, its output ports and its steward assignment | Missing steward violations, impact reports before upstream changes |
| Platform engineering | Pipelines, graph store, serving tier, deployments | Load failures, parity failures, round trip failures |

Cadence that fits the pipeline outputs: the review queue and the conflicting definitions report go to stewards every load; SHACL violations block a release; warnings are triaged weekly; the competency question set is rerun on every change, and an exact match below 1.0 or a groundedness pass rate below 1.0 blocks a release of the serving tier.

## 4. Phased delivery

Each phase ends with something running that a business user can question, and with measures taken from the pipeline outputs, not from opinion.

| Phase | Weeks | Scope | Exit evidence |
|---|---|---|---|
| 0. Frame | 1 to 2 | Pick one domain and one decision the business cares about. Write 10 to 15 competency questions with the business, before any modeling. Inventory the sources that hold the answers | Signed off competency questions; source inventory; IRI policy decision record |
| 1. Foundation | 3 to 6 | Core ontology and the first domain module; mappings for the warehouse and catalog exports; SHACL contracts for stewardship, typing and lineage; first load into the graph store | Stage 2 reports no undeclared terms; seeded or real defects surface in SHACL; lineage and impact questions answered with evidence |
| 2. Meaning | 7 to 9 | Glossary pages and catalog terms resolved into canonical terms; steward review loop running; conflicting definitions reported to owners | Resolution precision and recall measured on a steward labeled sample; review queue and conflict report in the stewards' hands |
| 3. Serving | 10 to 12 | Template query API and MCP tool; grounded agent in the managed harness; comparison with vector retrieval on the same questions | Exact match and groundedness on the competency set; measured gap to vector retrieval; declined questions listed for the next iteration |
| 4. Scale | after 12 | Second domain as a new pack on the same engine; property graph and JSON-LD consumers onboarded; operational decisions with provenance | Second domain at the same measures without engine changes |

This repository runs phases 1 to 3 end to end for three domains on synthetic data. In an engagement, the work that the repository cannot do for the client is the work of phase 0 and of every steward decision: choosing the questions, confirming definitions, and owning conflicts.

## 5. Measures

| Measure | Where it comes from | Target |
|---|---|---|
| Undeclared ontology terms in mappings and queries | stage 2 report | 0 |
| SHACL violations at release | stage 5 report | 0 |
| Conflicting definitions without an owner | stage 4 conflict report against the steward roster | 0 |
| Competency questions answered exactly | stage 7 scores | 1.0 on the agreed set |
| Answers passing the groundedness check | stage 7 scores | 1.0 |
| Fabricated claims caught in the sensitivity test | stage 8 | all |
| openCypher and SPARQL parity, JSON-LD round trip | stage 6 | all |

## 6. Risks and how the design answers them

| Risk | Answer in the design |
|---|---|
| The ontology grows into a model of everything | Competency questions first; stage 2 lists classes no mapping or query uses |
| Definitions drift between departments | Every current definition is kept with its source; conflicts are warnings with an owner |
| An agent states something the data does not hold | Template retrieval, claim level groundedness check, decline when no template fits |
| Lineage loops or breaks after a writeback job | Property path queries with set semantics; a SHACL warning names the tables on a cycle (TC07) |
| A warehouse migration breaks identifiers | Platform neutral IRIs (ADR-011) |
| Industry standard alignment stalls delivery | Align per class with closeMatch; import only when a consumer needs it (ADR-013) |
| A managed GraphRAG service is proposed as a shortcut | Measured on the same questions in stage 8 before any decision (ADR-003) |
