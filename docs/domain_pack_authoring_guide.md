# Domain pack authoring guide

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

A domain pack is everything that differs from one business to another. The engine does not change. This guide lists what a new pack needs, in the order it is built, using the insurance pack as the worked example.

## 1. Competency questions first

Write the domain questions before any modeling: which entities the business asks about, and which question would be wrong without a graph. The insurance pack chose three: policies of a product in a policy year (CQ07), data products covering a line of business (CQ09), and claims routed to a work queue with the rule behind each (CQ12). The metadata questions (CQ01 to CQ06, CQ08, CQ10, CQ11) come for free.

## 2. Files to add

| File | Insurance example | What it holds |
|---|---|---|
| `ontology/domain_modules/<module>.ttl` | `insurance_policy_claims_and_dental_benefits_module.ttl` | Domain classes and properties, one bridge property from `okg:DataProduct` to the main domain entity, typed integer properties for anything a question filters on |
| `ontology/shacl_shapes/domain_modules/<shapes>.ttl` | `insurance_module_shapes.ttl` | Completeness and typing per class, cross-entity agreement, decision provenance |
| `mappings/<folder>/` | `insurance_policy_claims_and_dental_benefits/` | One YAML per source system: warehouse exports, IDMC, the reference extract, Confluence |
| `knowledge_graph_library/domain_packs/<package>/source_catalog.py` | people, tables per platform, ingestion jobs, mapping tasks, business terms, data quality rules, glossary pages, ground truth groups, steward adjudications, the reference extract writer | The synthetic source catalog with seeded defects |
| `knowledge_graph_library/domain_packs/<package>/competency_questions.py` | three templates, routing rules, the policy year reader, answer wording, gold answer functions, retrieval cards, casebook settings | The question side of the pack |
| `knowledge_graph_library/domain_packs/<package>/__init__.py` | `DOMAIN_PACK = DomainPack(...)` | Assembles the pack |

Then add one line to `DOMAIN_PACK_MODULES` in `knowledge_graph_library/domain_packs/__init__.py`, and one namespace with its prefix in `knowledge_graph_library/namespaces.py` (the prefix also goes into `PROJECT_TERM_PATTERN`).

## 3. Seed the four defects

Every pack seeds the same four kinds of defect so the validation and casebook have something real to find: one data product without a steward, one writeback task that closes a lineage cycle, two business terms whose current definitions disagree across sources, and two tables in different databases that share a name. Add one historical glossary page version whose definitions must not appear in current answers.

## 4. Rules for writing a pack

- Answer wording must not name a graph entity that is not in the evidence. The first insurance run had "Policy year 2025 policies of ..." rejected by the checker, because Policy Year is also a glossary term; the wording became "Policies of ... written for 2025".
- Entity labels must not be common words that appear in answer text. A delinquency status labeled "Current" would match "Current definition of ..." in definition answers, so the lending pack labels it "Performing".
- Routing rules for domain templates go after the generic rules, and every refusal question must match no rule. Test both in `tests/test_deterministic_routing.py`.
- Give each domain question one case whose correct answer is empty, so a template that returns everything is caught.
- Put every numeric field a question filters on through `datatype: xsd:integer` in the mapping, and a `sh:datatype` in the shapes; troubleshooting case TC08 shows what a string does.
- Check the steward review queue after the first run. Pairs the similarity ranking surfaces that the rules did not merge need an adjudication row or stay pending by design.

## 5. Done means

Run `python pipeline_stages/run_all_pipeline_stages.py --domain <new domain>` and the tests. A pack is done when stage 2 reports no problems, SHACL reports exactly the seeded defects, all eight casebook cases verify, openCypher parity and JSON-LD round trips pass, and the agent answers every competency question exactly with a groundedness pass rate of 1.0. Then add the domain's expected defects and a gateway question to `tests/test_pipeline_outputs.py`.
