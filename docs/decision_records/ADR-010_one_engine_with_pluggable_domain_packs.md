# ADR-010 One engine with pluggable domain packs

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Version 1 served one domain, pharma research and development. The same enterprise questions (who stewards this, where does it flow, what does it mean, what breaks if it changes) come up in insurance and lending, with different entities underneath. A second domain could be added by copying the repository, by branching the code on a domain flag, or by separating what is common from what is not.

## Options

**Copy the repository per domain.** Fast to start. Every fix to mapping, validation or grounding then has to be made in each copy, and the copies drift.

**Branch on a domain flag inside the engine.** One codebase, but domain conditionals spread through mapping, templates, gold answers and the casebook, and each new domain touches all of them.

**Split the engine from domain packs behind a written contract.** The engine handles exports, mapping, entity resolution, rules, SHACL, the graph store, projection, the agent, the checker and evaluation. A pack supplies the source catalog, the reference extract, the ontology module, shapes, mappings, domain templates with their routing rules and gold answer functions, and casebook settings (`knowledge_graph_library/domain_pack_contract.py`).

## Decision

The third option. Each domain runs in its own workspace, `domain_runs/<domain>/`, and every stage takes `--domain`. Generic templates (CQ01 to CQ06, CQ08, CQ10) are defined once and take only the personal data tag IRI from the pack; a pack may add templates but may not redefine a generic one.

## Consequences

Insurance and lending were added without changing the agent, the checker, the mapping engine or the entity resolution code. The pharma pack holds the version 1 values unchanged, and its source exports and assembled graph are byte identical to version 1, which is the regression test for the refactor. The cost is one more layer of indirection: a reader looking for "the CQ07 query" has to look in the pack, not in the template module.
