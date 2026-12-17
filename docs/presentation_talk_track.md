# Presentation talk track (about ten minutes)

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

Lead with the domain closest to the audience. The script below leads with insurance; for a life sciences audience, swap in the pharma questions from the README.

## 1. The question an agent gets wrong (1 minute)

Ask the agent CLI: "Which data products are affected if claims_lakehouse.bronze.claim_center_extract changes?" The extract sits in a Databricks lakehouse. The answer includes the Loss Ratio by Product mart in Snowflake, three integration tasks away. Show the evidence quads under the answer: each names IDMC or the rule set as its source, and none depends on which platform a table lives on.

## 2. Five sources, one meaning (1.5 minutes)

Show the insurance exports in `domain_runs/insurance/input_data/source_exports`: Snowflake, Unity Catalog, IDMC, Confluence, and the policy and claims extract. Ask "How do our sources define Date of Loss?" and read the two current definitions: the claims glossary and IDMC say the date of the event, the actuarial page says the report date. The agent returns both with their pages. Then the steward review queue: "Incurred Losses" and "Incurred Loss" accepted, "Member" and "Member Count" rejected, two pairs left pending. Rules decide, similarity ranks, the steward approves.

## 3. The ontology and the contracts (1.5 minutes)

Open the core ontology and the insurance module: DCAT, PROV-O, SKOS and DPROD reused; local classes only where they stop. Run stage 5 for insurance and read its findings: Provider Network Adequacy has no steward, two lakehouse tables sit on a cycle closed by the reserve true-up writeback, and two terms conflict. Point at the domain shapes that pass: every claim's line of business agrees with its policy's product, and every routed claim names the rule that routed it.

## 4. A decision with its reason (1 minute)

Ask "Which claims are routed to the Special Investigations Unit work queue?" The answer lists the claims and the evidence shows "Late reported claim" as the rule behind each. Open ADR-014: an operational decision is two facts, the outcome and the reason, and a routing without a reason fails validation.

## 5. The casebook (1.5 minutes)

Pick three of the eight cases in `docs/generated_results/insurance/troubleshooting_casebook.md`:
- TC01: the P&C and dental POLICY tables collapsed into one node when IRIs were minted from the table name.
- TC03: OWL reasoning passed the product with no steward; the SHACL shape caught it.
- TC08: the policy year stored as a string silently returned zero 2025 policies.
Each case was reproduced on this data, fixed, and measured again, and the same eight cases run in pharma and lending.

## 6. Grounding and the measured trade-off (2 minutes)

Walk one transcript from `sample_transcripts_deterministic.md`: the routed template, the linked IRIs, the evidence, the claims, the verdict. Then `docs/generated_results/cross_domain_summary.md`: across 137 questions in three domains the curated graph answers every one exactly and every answer passes the checker; vector retrieval over the same sources scores 0.23 to 0.34. The checker rejected 106 of 106 fabricated claims and no correct answer. State the limit plainly: unquoted free text that names no entity would pass, which is why answers carry their facts as claims.

## 7. One engine, three domains, and the path to production (1.5 minutes)

Open ADR-010 and the domain pack authoring guide: insurance and lending were added without changing the agent, the checker or the mapping engine, and the pharma results from version 1 reproduce byte for byte. Close on `docs/semantic_layer_target_state_architecture.md`: the target state, who owns what, and the phased plan from competency questions to a grounded agent on AgentCore and Neptune. The stack synthesizes in the test suite; deploying it for a domain is `cdk deploy -c domain=insurance`.
