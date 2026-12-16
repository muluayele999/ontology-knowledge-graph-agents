# ADR-006 Separate schema from data, one named graph per source, rule materialization into its own graph

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Reloads, provenance and reasoning all depend on where triples live.

## Options considered

**One default graph for everything.** Simple, but a reload of one source cannot be done without touching the rest, and evidence cannot name its source.

**Named graph per source, with derived facts mixed back in.** Provenance survives until the first inference, after which derived triples look like source facts.

**Named graph per source, a separate graph for derived facts, the ontology in its own graphs.** Reloads replace one graph. Evidence names the source system. Derived facts are traceable to the rule file.

For reasoning, full OWL RL closure was compared with targeted SPARQL CONSTRUCT rules. Full closure adds reflexive sameAs, owl:Thing typing and other triples no consumer asks for, and still cannot report missing data (troubleshooting case TC03). Targeted rules add only what queries use.

## Decision

The last option, with five rules in `ontology/materialization_rules.yaml` (463 derived triples) and SHACL shapes for completeness. `okg:feeds` is deliberately not transitive; transitive questions use property paths, which keep direct edges distinguishable and terminate on cycles (troubleshooting case TC07).

## Consequences

Every evidence quad returned by the agent names its graph, and the provenance graph maps each graph to a source system and export file.
