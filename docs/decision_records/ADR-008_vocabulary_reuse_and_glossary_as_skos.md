# ADR-008 Reuse DCAT, PROV-O, SKOS and DPROD; model glossary terms as SKOS concepts

Status: accepted. Author: Mulu Ayele, PhD.

## Context

An enterprise ontology can be written from scratch or anchored in published vocabularies. Glossary terms can be modeled as OWL classes or as SKOS concepts.

## Options

**Bespoke vocabulary only.** Full control, but every consumer has to learn it, and catalog tools that read DCAT or PROV-O get nothing.

**Reuse standards for the parts they cover and add local classes where they stop.** Data products extend DPROD, tables extend `dcat:Dataset`, lineage and definition sources extend `prov:wasDerivedFrom`, glossary terms extend `skos:Concept`. Local classes cover what the standards do not: columns, integration tasks, classification tags, definition statements, canonical terms.

**Glossary terms as OWL classes.** Tempting when terms form hierarchies, but columns then point at classes as if they were individuals (punning), and term navigation through `skos:broader` finds nothing (troubleshooting case TC04).

## Decision

Reuse with local extension, and glossary terms as SKOS concepts. Definitions are separate `okg:DefinitionStatement` nodes, so conflicting definitions coexist with their page versions instead of overwriting each other (troubleshooting case TC06).

## Consequences

The ontology imports nothing at run time. The external classes are declared minimally, so the ontology loads offline and in Neptune without pulling remote files.
