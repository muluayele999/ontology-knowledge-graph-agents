# Competency questions

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track). HealthMed Precision AI LLC.

The competency questions were written before the ontology modules. Each one has a SPARQL template, gold answers in `domain_runs/<domain>/input_data/evaluation/competency_question_set.json` computed from the raw exports without the graph, and, where a property graph consumer would ask it, an openCypher form checked for parity in stage 6. Templates CQ01 to CQ06, CQ08 and CQ10 ask about enterprise metadata and are the same in every domain (`knowledge_graph_library/competency_query_templates.py`). CQ07, CQ09 and CQ12 reach into a domain module and live in the domain pack.

## Metadata questions, asked in every domain

| Id | Question | Pharma example | Insurance example | Lending example | openCypher form |
|---|---|---|---|---|---|
| CQ01 | Steward of a data product | Who is the steward of the Compound Potency Panel data product? (none recorded) | Who is the steward of the Provider Network Adequacy data product? (none recorded) | Who is the steward of the Portfolio Risk Summary data product? (none recorded) | yes |
| CQ02 | Tables upstream of a data product or table | Which tables are upstream of the Subject Visit Timeline data product? | Which tables are upstream of the Loss Ratio by Product data product? (Snowflake and Databricks) | Which tables are upstream of the Credit Loss Forecast data product? | yes |
| CQ03 | Data products affected by a change to a table | Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes? | Which data products are affected if claims_lakehouse.bronze.claim_center_extract changes? | Which data products are affected if RISK_DB.CURATED.CHARGE_OFF changes? | yes |
| CQ04 | Current definitions of a business term | What is the definition of Enrolled Subject? (two) | How do our sources define Date of Loss? (two) | What is the definition of Days Past Due? (two) | no |
| CQ05 | Personal data columns exposed by a data product | List the PII columns exposed by the Subject Visit Timeline data product. | List the PII columns exposed by the Claims Experience data product. (none) | List the PII columns exposed by the Collections Worklist data product. | yes |
| CQ06 | Physical columns that implement a business term | Where is SAE stored? | Which physical columns implement the business term Incurred Losses? (merge approved by a steward) | Where is DPD stored? | no |
| CQ08 | Data quality rules on a table | Which data quality rules apply to CLINICAL_DB.CURATED.SUBJECT? | What validation rules are defined on the columns of DENTAL_DB.CURATED.POLICY? (none; shares a name with the P&C policy table) | Which data quality rules apply to SERVICING_DB.CURATED.LOAN? | no |
| CQ10 | Terms with conflicting current definitions | Enrolled Subject, Randomization Date | Date of Loss, Loss Ratio | Days Past Due, Origination Date | no |
| CQ11 | Questions the graph cannot answer | What was the total budget approved for STUDY-1004? | How many claims did the Special Investigations Unit refer to law enforcement? | What interest rate does the bank charge on a new auto loan today? | not applicable |

## Domain questions

| Domain | Id | Question | Example | What makes it hard without the graph | openCypher form |
|---|---|---|---|---|---|
| Pharma | CQ07 | Studies of a compound in a phase | List the phase 2 studies of Borelizumab. | Typed phase value; an empty answer for phase 4 | yes |
| Pharma | CQ09 | Data products covering an indication | Which data products cover Narcolepsy studies? | Product coverage, study and indication are in three different systems | yes |
| Insurance | CQ07 | Policies of a product in a policy year | Which Homeowners HO-3 policies have policy year 2025? | Typed policy year; Commercial Auto Fleet has no 2024 policies | yes |
| Insurance | CQ09 | Data products covering a line of business | Which data products cover Group Dental claims? | Coverage is declared per claim; Commercial Auto has policies but no claims | yes |
| Insurance | CQ12 | Claims routed to a work queue, with the rule behind each | Which claims are routed to the Special Investigations Unit work queue? | The answer must carry the routing rule as evidence, and a shape rejects a routing with no rule | yes |
| Lending | CQ07 | Loans of a product originated in a year | List the loans originated in 2023 under Used Auto Loan. | Typed origination year; no 30 Year Fixed Mortgage was originated in 2025 | yes |
| Lending | CQ09 | Data products covering a portfolio | Which data products cover the Small Business Lending portfolio? | Student Lending has a product but no loans | yes |
| Lending | CQ12 | Loans in a delinquency status | Which loans are in the 90 Days Past Due status? | Status labels must resolve to one status node, not to glossary terms with similar words | yes |

Coverage of ontology terms per template is written by stage 2 to `domain_runs/<domain>/generated_outputs/stage_02_ontology/competency_question_coverage.md`.
