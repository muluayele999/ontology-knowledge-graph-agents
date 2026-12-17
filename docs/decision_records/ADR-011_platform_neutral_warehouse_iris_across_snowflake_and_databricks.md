# ADR-011 Platform neutral warehouse IRIs across Snowflake and Databricks

Status: accepted. Author: Mulu Ayele, PhD.

## Context

In the insurance domain, policy, underwriting, dental eligibility and finance data sit in Snowflake, and claims sit in a Databricks lakehouse under Unity Catalog. IDMC tasks read from one platform and write to the other: the claim header conforms a Databricks bronze extract with the Snowflake policy table, and the Snowflake loss ratio mart reads the Databricks claims experience table. Lineage and impact questions have to cross that boundary.

## Options

**Put the platform in the IRI (`snowflake/table/...`, `databricks/table/...`).** The identifier says where the table lives. IDMC lineage names objects by fully qualified name only, so every lineage mapping would need a platform lookup, and a table that migrates changes identity.

**Platform neutral IRIs (`warehouse/table/<fully qualified name>`), platform as a property.** Every mapping mints the same IRI from the same name. The platform is the `okg:hostedIn` system of the table's database.

## Decision

The second option for the insurance and lending packs. The Snowflake and Unity Catalog mappings both mint `warehouse/` IRIs and differ only in the export layout they read (upper case `INFORMATION_SCHEMA` columns and `TAG_REFERENCES` against lower case `information_schema` columns and `column_tags`, no row counts in Unity Catalog). Catalog and database names must be unique across platforms; that is a naming rule to enforce in the catalog, and troubleshooting case TC01 shows what a collision does. The pharma pack keeps its version 1 `snowflake/` paths so its published results reproduce.

## Consequences

The upstream question for the Loss Ratio by Product data product returns Snowflake and Databricks tables in one answer from one SPARQL property path, with no platform branch anywhere. A migration from one platform to the other changes one `okg:hostedIn` triple per database. The cost is that the IRI alone no longer tells a reader the platform.
