# ADR-005 Materialize metadata in the graph, leave row level data in Snowflake

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Snowflake holds both metadata (tables, columns, tags) and the rows. A knowledge graph could copy either, or reach Snowflake at query time.

## Options

**Materialize metadata only.**
For: Metadata is small, changes at the pace of releases, and is what lineage, impact, ownership and definition questions need. Snapshots can be validated with SHACL before load.
Against: Questions about values (counts, distributions) cannot be answered from the graph.

**Materialize rows as well.**
For: One place to query.
Against: Duplicates governed data outside Snowflake's access controls and masking policies. Volume and freshness problems follow, and personal data ends up in a second store.

**Virtualize through query federation.**
For: Fresh values with no copy.
Against: Ties agent latency and availability to the warehouse and needs a mapping layer such as an OBDA engine. Access control then has to be enforced in two places.

## Decision

The graph holds metadata and the domain reference entities (studies, compounds, indications). Value questions are declined (CQ11) or, in a later extension, answered by a governed SQL tool whose query is chosen by the graph (table and column IRIs map one to one to Snowflake names).

## Consequences

The IRI policy (fully qualified names) is what makes the later SQL tool safe to add: the graph can hand it exact object names.
