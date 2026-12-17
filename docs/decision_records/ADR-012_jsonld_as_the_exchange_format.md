# ADR-012 JSON-LD as the exchange format, N-Quads as the load format

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Consumers outside the graph team (catalog tools, application developers, data product portals) need the ontology and the data product catalog in a form they can read without an RDF library. The graph store needs a format that keeps named graphs for bulk loading.

## Options

**N-Quads only.** Exact and loadable, but unfamiliar outside RDF tooling.

**A custom JSON export.** Easy to read, but the meaning of each field lives in documentation, not in the file, and it cannot be loaded back as RDF.

**JSON-LD with a prefix context, alongside N-Quads.** Plain JSON to a web developer, RDF to a graph tool, and the format the DPROD data product specification publishes in.

## Decision

Stage 6 writes `ontology_core_and_domain_module.jsonld` and `data_product_catalog.jsonld` (each data product with its steward, output port tables and covered domain entities) for every domain, reads each file back, and fails the stage unless the result is isomorphic to the graph it was written from. N-Quads remains the system of record and bulk load format, because JSON-LD exports here are per graph and do not carry named graph provenance per triple.

## Consequences

Two JSON-LD files per domain, all round trip identical. A consumer gets semantic interoperability without a triple store. The exports are snapshots; a consumer that needs current state queries the store.
