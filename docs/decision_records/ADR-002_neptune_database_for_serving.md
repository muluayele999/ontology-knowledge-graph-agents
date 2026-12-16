# ADR-002 Neptune Database for serving, Neptune Analytics only for the managed GraphRAG comparison

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Amazon offers Neptune Database (a transactional graph database) and Neptune Analytics (an in memory analytics engine that also backs the Bedrock Knowledge Bases GraphRAG feature).

## Options

**Neptune Database.**
For: SPARQL 1.1 and named graphs for the RDF record, IAM authentication, a bulk loader from S3, durable storage.
Against: It bills by instance hours whether queried or not. It has no built in vector search for RAG.

**Neptune Analytics.**
For: Graph algorithms in memory, vector similarity, and native use by Bedrock Knowledge Bases GraphRAG.
Against: Sized and billed as an in memory analytics engine rather than a durable record store. When Bedrock builds the graph for a knowledge base, the graph's shape is decided by Bedrock, not by the ontology.

## Decision

Neptune Database holds the curated RDF graph and serves the agent. Neptune Analytics appears only inside the managed GraphRAG comparison arm, which Bedrock builds from the exported documents.

## Consequences

A deployment that later needs graph algorithms (centrality of data products, community detection in lineage) can load the openCypher projection from ADR-001 into Neptune Analytics without changing the record.
