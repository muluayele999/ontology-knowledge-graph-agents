# ADR-003 A curated ontology graph rather than managed GraphRAG for grounding

Status: accepted, with the managed option kept as a measured comparison arm. Author: Mulu Ayele, PhD.

## Context

Bedrock Knowledge Bases can build a graph from documents in S3 and use it for retrieval (GraphRAG on Neptune Analytics) with no ontology work. The goal here is agent answers grounded in enterprise knowledge graph content.

## Options

**Managed GraphRAG over documents.**
For: Fast to set up and no modeling effort. Works on prose that has no structured source.
Against: The graph build cannot be configured. The entities and relations are whatever extraction finds, so there is no closed world check, no steward owned glossary, no typed values and no exact lineage. It only takes S3 as a data source, so structured metadata has to be flattened to text first. Answers come back as generated text that cannot be checked claim by claim against named facts.

**Curated ontology graph with template queries.**
For: Exact answers to multi hop questions, typed values, provenance per fact, and a deterministic groundedness check. Steward decisions are recorded.
Against: Modeling and mapping work up front. Questions outside the templates are declined rather than attempted.

## Decision

Ground the agent in the curated graph. Keep managed GraphRAG as a comparison arm in stage 8 so the trade-off is measured on the same questions instead of argued.

## Evidence

On 43 questions, the curated graph arm scores 1.000 exact match. The vector retrieval arm, built over a text corpus of the same sources, scores 0.233, and 0.0 on lineage, impact, personal data columns, term to column, phase filter and indication coverage. The managed GraphRAG arm runs once a knowledge base id is configured (README, Deploy to AWS).

## Consequences

Coverage grows by adding competency questions and templates, which is deliberate: each new question type gets a gold answer set and a parity check before the agent may answer it.
