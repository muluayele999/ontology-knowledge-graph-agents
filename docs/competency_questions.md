# Competency questions

Author: Mulu Ayele, PhD (Statistical Genetics/Genomics; MSc Computer Science, AI/ML track)

The competency questions were written before the ontology. Each one has a SPARQL template in `knowledge_graph_library/competency_query_templates.py`, gold answers in `input_data/evaluation/competency_question_set.json` computed from the raw exports without the graph, and, where a property graph consumer would ask it, an openCypher form checked for parity in stage 6.

| Id | Question | Example | What makes it hard without the graph | openCypher form |
|---|---|---|---|---|
| CQ01 | Steward of a data product | Who is the steward of the Study Enrollment Summary data product? | DP-04 has no steward; the right answer is that none is recorded | yes |
| CQ02 | Tables upstream of a data product or table | Which tables are upstream of the Compound Potency Panel data product? | Multi hop lineage across databases, with a cycle | yes |
| CQ03 | Data products affected by a change to a table | Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes? | Impact crosses from research into clinical and safety data products | yes |
| CQ04 | Current definitions of a business term | What is the definition of Enrolled Subject? | Sources disagree; historical page versions must be excluded; the question may use a synonym such as DOB | no |
| CQ05 | Personal data columns exposed by a data product | List the PII columns exposed by the Subject Visit Timeline data product. | Joins product, output table, columns and Snowflake tags | yes |
| CQ06 | Physical columns that implement a business term | Where is SAE stored? | Columns are linked to different source terms that only entity resolution connects | no |
| CQ07 | Studies of a compound in a phase | List the phase 2 studies of Borelizumab. | Typed phase value; an empty answer for phase 4 | yes |
| CQ08 | Data quality rules on a table | Which data quality rules apply to CLINICAL_DB.CURATED.SUBJECT? | Rules attach to columns, not tables; RESEARCH_DB.CURATED.STUDY shares a name with the clinical table | no |
| CQ09 | Data products covering an indication | Which data products cover Narcolepsy studies? | Product coverage, study and indication are in three different systems | yes |
| CQ10 | Terms with conflicting current definitions | Which business terms have conflicting definitions across sources? | Aggregation across sources and page versions | no |
| CQ11 | Questions the graph cannot answer | What was the total budget approved for STUDY-1004? | The correct behavior is to decline | not applicable |

Coverage of ontology terms per template is written by stage 2 to `generated_outputs/stage_02_ontology/competency_question_coverage.md`.
