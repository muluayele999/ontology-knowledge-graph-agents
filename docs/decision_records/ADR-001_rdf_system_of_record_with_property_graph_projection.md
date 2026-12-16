# ADR-001 RDF and SPARQL as the system of record, with an openCypher projection

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Neptune Database supports RDF with SPARQL and labeled property graphs with openCypher and Gremlin. The two data models do not share data inside one cluster, so the choice decides which tools, standards and query language every consumer gets.

## Options

**RDF with SPARQL.**
For: OWL and SKOS give shared meaning, and DCAT, PROV-O and DPROD can be reused without translation. SHACL gives closed world contracts. Named graphs carry per source provenance on every quad, which the agent's evidence needs. IRIs give global identity across systems.
Against: Fewer engineers know SPARQL than Cypher. Path queries with complex filters are wordier. Reasoning has to be scoped by hand (ADR-006).

**Property graph with openCypher.**
For: Wide familiarity, compact traversal queries, and good fit for path analytics.
Against: No standard ontology or shape language. Provenance per edge has to be modeled as properties. Multi typing collapses to one label. Glossary standards (SKOS) have no native home.

**Both, kept in sync.**
For: Each consumer gets its preferred model.
Against: Two loads, two sets of tests and drift risk, unless one is generated from the other.

## Decision

RDF is the system of record. A property graph projection is generated from it (`property_graph_projection.py`) in the Neptune openCypher bulk load format, for consumers who want traversal in Cypher. Stage 6 runs the openCypher form of six competency questions on Kuzu, loaded from the same CSV, and requires the answers to match SPARQL; they match on 25 of 25 questions.

## Consequences

The projection drops named graph provenance per edge, secondary types and the inverse properties materialized for RDF consumers. Those losses are why the agent queries RDF. If a team commits to Cypher only, the projection already shows what the load and the queries would be.
