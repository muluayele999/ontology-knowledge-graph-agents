# Presentation talk track (about ten minutes)

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track)

## 1. The question an agent gets wrong (1 minute)

Open with one question: "Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes?" The answer crosses three databases and four integration tasks, and lands on a safety data product nobody in research owns. Put it to the agent CLI and show the answer, then the seven evidence quads underneath it. Each quad names IDMC or the rule set as its source.

## 2. Four sources, one meaning (1.5 minutes)

Show the four exports in `input_data/source_exports`. Point at the three ways a subject identifier is named, and at the two definitions of "Enrolled Subject": the clinical page requires randomization and the safety page does not. Then show the steward review queue: the status and the count of subjects score 0.871 on similarity and a steward rejected the merge. Rules decide, similarity ranks, and the steward approves.

## 3. The ontology and the contracts (1.5 minutes)

Open `ontology/core_enterprise_metadata_ontology.ttl`: DCAT, PROV-O, SKOS and DPROD reused, local classes only where they stop. Then the shapes. Run stage 5 and read its five findings: DP-04 has no steward, two tables sit on a lineage cycle, and two terms conflict. OWL could not have reported the missing steward; troubleshooting case TC03 shows the reasoner passing it.

## 4. The casebook (2 minutes)

Pick three of the eight cases in `docs/troubleshooting_casebook.md`:
- TC01: the clinical and preclinical STUDY tables collapsed into one node when IRIs were minted from the table name.
- TC02: concatenating load files merged two blank nodes, so one definition carried two texts.
- TC08: the phase stored as a string silently returned zero phase 3 studies.
Each case was reproduced on this data, fixed, and measured again.

## 5. Grounding (2 minutes)

Walk one transcript from `sample_transcripts_deterministic.md`: the routed template, the linked IRIs, the evidence, the claims, and the verdict. Then the checker sensitivity: 33 fabricated claims and 33 fabricated mentions or quotations, all rejected, and no correct answer rejected. State the limit plainly: unquoted free text that names no entity would pass, which is why answers carry their facts as claims.

## 6. Trade-offs, measured (1.5 minutes)

Open `docs/evaluation_results.md`. On the same 43 questions the curated graph scores 1.000 and vector retrieval scores 0.233, with zeros on lineage, impact, personal data and phase filters. Text-to-SPARQL and managed GraphRAG are wired in and report "not run" until a model or a knowledge base is configured. Open ADR-003 and ADR-004 for the reasons, and ADR-007 for why the agent tier is AgentCore: Bedrock Agents closed to new customers on July 30, 2026.

## 7. On AWS (30 seconds)

Neptune in private subnets, a bulk load from S3 started through the Lambda tool, the AgentCore gateway exposing that tool over MCP with IAM, and the managed harness calling it. The stack synthesizes in the test suite; the deploy commands are in the README.
