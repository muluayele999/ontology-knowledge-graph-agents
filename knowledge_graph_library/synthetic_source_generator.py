"""
synthetic_source_generator.py

Generates the synthetic enterprise source exports that the pipeline maps into the
knowledge graph. Everything is produced by code from a fixed random seed, so two runs
give byte identical files.

Sources imitated:
    Snowflake INFORMATION_SCHEMA tables and columns, plus a TAG_REFERENCES export
    Informatica IDMC catalog export: users, connections, ingestion jobs, mapping tasks with
        column mappings, business terms, data quality rules and data products
    CTMS reference extract: compounds, indications, studies, sites, study site enrollment
    Confluence pages in storage format: three glossary pages (one with a historical
        version), four data product pages and one archived notes page
    Steward adjudication log for entity resolution review items
    Ground truth term equivalence used only for scoring entity resolution and building gold answers

Seeded defects that later stages must catch:
    Data product DP-04 has no steward
    Integration task T14 writes back from a curated table into a raw table, creating a lineage cycle
    Two canonical terms carry conflicting current definitions across sources
    RESEARCH_DB.CURATED.STUDY and CLINICAL_DB.CURATED.STUDY share a table name

EXPECTED INPUTS
    Random seed from configuration/pipeline_settings.yaml.

EXPECTED OUTPUTS
    input_data/source_exports/snowflake/*.csv
    input_data/source_exports/idmc/idmc_catalog_export.json
    input_data/source_exports/ctms_reference/*.csv
    input_data/source_exports/confluence/page_index.json and pages/*.xml
    input_data/steward_inputs/steward_adjudication_log.csv
    input_data/steward_inputs/ground_truth_term_equivalence.json

HOW TO RUN
    Called by pipeline_stages/stage_01_generate_synthetic_sources.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from knowledge_graph_library.paths_and_settings import RepositoryPaths

PERSONAL_DATA_TAG = ("DATA_CLASSIFICATION", "PERSONAL_DATA")
CONFIDENTIAL_TAG = ("DATA_CLASSIFICATION", "CONFIDENTIAL")

PEOPLE = [
    {"person_id": "P01", "full_name": "Dana Whitfield", "email": "dana.whitfield@example-pharma.com",
     "department": "Clinical Data Governance", "confluence_account_id": "acc-001"},
    {"person_id": "P02", "full_name": "Rafael Ortega", "email": "rafael.ortega@example-pharma.com",
     "department": "Clinical Operations Data", "confluence_account_id": "acc-002"},
    {"person_id": "P03", "full_name": "Mei Lin Chen", "email": "meilin.chen@example-pharma.com",
     "department": "Pharmacovigilance Data", "confluence_account_id": "acc-003"},
    {"person_id": "P04", "full_name": "Samuel Okafor", "email": "samuel.okafor@example-pharma.com",
     "department": "Research Informatics", "confluence_account_id": "acc-004"},
    {"person_id": "P05", "full_name": "Priya Natarajan", "email": "priya.natarajan@example-pharma.com",
     "department": "Enterprise Data Architecture", "confluence_account_id": "acc-005"},
    {"person_id": "P06", "full_name": "Jonas Becker", "email": "jonas.becker@example-pharma.com",
     "department": "Biostatistics Programming", "confluence_account_id": "acc-006"},
    {"person_id": "P07", "full_name": "Amara Tesfaye", "email": "amara.tesfaye@example-pharma.com",
     "department": "Safety Science", "confluence_account_id": "acc-007"},
    {"person_id": "P08", "full_name": "Laura Kim", "email": "laura.kim@example-pharma.com",
     "department": "Data Engineering Platform", "confluence_account_id": "acc-008"},
]

COMPOUNDS = [
    ("CMP-101", "Alderinib", "small molecule"),
    ("CMP-102", "Borelizumab", "monoclonal antibody"),
    ("CMP-103", "Cendaprant", "small molecule"),
    ("CMP-104", "Doxivalant", "small molecule"),
    ("CMP-105", "Elmarsetron", "small molecule"),
    ("CMP-106", "Fenquizumab", "monoclonal antibody"),
    ("CMP-107", "Galantrex", "peptide"),
    ("CMP-108", "Hiloparib", "small molecule"),
]

INDICATIONS = [
    ("IND-01", "Non-small cell lung cancer"),
    ("IND-02", "Chronic obstructive pulmonary disease"),
    ("IND-03", "Systemic lupus erythematosus"),
    ("IND-04", "Narcolepsy"),
    ("IND-05", "Rheumatoid arthritis"),
    ("IND-06", "Type 2 diabetes mellitus"),
    ("IND-07", "Severe asthma"),
    ("IND-08", "Relapsing multiple sclerosis"),
]

PRIMARY_INDICATION_BY_COMPOUND = {
    "CMP-101": "IND-01", "CMP-102": "IND-03", "CMP-103": "IND-04", "CMP-104": "IND-02",
    "CMP-105": "IND-06", "CMP-106": "IND-07", "CMP-107": "IND-08", "CMP-108": "IND-01",
}
SECOND_INDICATION_BY_COMPOUND = {
    "CMP-101": "IND-02", "CMP-102": "IND-05", "CMP-103": "IND-08", "CMP-104": "IND-07",
    "CMP-105": "IND-05", "CMP-106": "IND-02", "CMP-107": "IND-03", "CMP-108": "IND-06",
}

SITES = [
    ("SITE-001", "Boston Clinical Research Center", "US"),
    ("SITE-002", "Raleigh Oncology Associates", "US"),
    ("SITE-003", "Houston Pulmonary Institute", "US"),
    ("SITE-004", "Charite Clinical Trials Unit", "DE"),
    ("SITE-005", "Munich Immunology Clinic", "DE"),
    ("SITE-006", "Osaka University Trials Office", "JP"),
    ("SITE-007", "Tokyo Respiratory Center", "JP"),
    ("SITE-008", "Sao Paulo Research Hospital", "BR"),
    ("SITE-009", "Addis Ababa Clinical Research Site", "ET"),
    ("SITE-010", "London Neuroscience Unit", "GB"),
    ("SITE-011", "Manchester Rheumatology Centre", "GB"),
    ("SITE-012", "Toronto Metabolic Clinic", "CA"),
    ("SITE-013", "Madrid Hospital Trials Unit", "ES"),
    ("SITE-014", "Barcelona Oncology Network", "ES"),
    ("SITE-015", "Seattle Neurology Research", "US"),
    ("SITE-016", "Vancouver Lung Health", "CA"),
]

STATUS_CYCLE = ["Completed", "Recruiting", "Active, not recruiting", "Planned"]


def _column(name, data_type, comment, tags=(), nullable="YES"):
    return {"name": name, "data_type": data_type, "comment": comment, "tags": list(tags), "nullable": nullable}


TABLE_SPECIFICATIONS = [
    # CLINICAL_DB.RAW
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "CTMS_STUDY_EXTRACT",
     "comment": "Daily extract of study master records from the clinical trial management system.",
     "columns": [_column("STUDY_CODE", "VARCHAR", "Study identifier as held in CTMS"),
                 _column("PROTOCOL_TITLE", "VARCHAR", "Protocol title"),
                 _column("PHASE_TEXT", "VARCHAR", "Study phase as free text"),
                 _column("STATUS_TEXT", "VARCHAR", "Study status as free text"),
                 _column("COMPOUND_REF", "VARCHAR", "Compound reference code"),
                 _column("INDICATION_REF", "VARCHAR", "Indication reference code"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "CTMS_SITE_EXTRACT",
     "comment": "Daily extract of investigator site records from CTMS.",
     "columns": [_column("SITE_CODE", "VARCHAR", "Site identifier as held in CTMS"),
                 _column("SITE_NAME", "VARCHAR", "Site name"),
                 _column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 _column("PRINCIPAL_INVESTIGATOR", "VARCHAR", "Name of the principal investigator", [PERSONAL_DATA_TAG]),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "EDC_SUBJECT_EXTRACT",
     "comment": "Subject demography and disposition extract from the electronic data capture system.",
     "columns": [_column("SUBJID", "VARCHAR", "Subject ID as captured in EDC"),
                 _column("STUDY_CODE", "VARCHAR", "Study identifier"),
                 _column("SITE_CODE", "VARCHAR", "Site identifier"),
                 _column("BRTHDTC", "DATE", "Date of birth (DOB)", [PERSONAL_DATA_TAG]),
                 _column("SEX", "VARCHAR", "Sex of subject", [PERSONAL_DATA_TAG]),
                 _column("ICDTC", "DATE", "Informed consent date"),
                 _column("RANDDTC", "DATE", "Randomisation date"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "EDC_VISIT_EXTRACT",
     "comment": "Subject visit extract from EDC.",
     "columns": [_column("SUBJID", "VARCHAR", "Subject ID as captured in EDC"),
                 _column("VISIT_NAME", "VARCHAR", "Visit name"),
                 _column("VISIT_DATE", "DATE", "Visit date"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    # CLINICAL_DB.CURATED
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "STUDY",
     "comment": "Conformed clinical study dimension enriched with the compound master.",
     "columns": [_column("STUDY_ID", "VARCHAR", "Study identifier", nullable="NO"),
                 _column("STUDY_TITLE", "VARCHAR", "Study title"),
                 _column("PHASE_NUMBER", "NUMBER", "Study phase as a number"),
                 _column("STUDY_STATUS", "VARCHAR", "Study status"),
                 _column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 _column("INDICATION_CODE", "VARCHAR", "Indication code")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "SITE",
     "comment": "Conformed investigator site dimension.",
     "columns": [_column("SITE_ID", "VARCHAR", "Site identifier", nullable="NO"),
                 _column("SITE_NAME", "VARCHAR", "Site name"),
                 _column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 _column("INVESTIGATOR_NAME", "VARCHAR", "Principal investigator name", [PERSONAL_DATA_TAG])]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "SUBJECT",
     "comment": "Conformed subject table with consent and randomization dates.",
     "columns": [_column("SUBJECT_ID", "VARCHAR", "Subject identifier", nullable="NO"),
                 _column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("SITE_ID", "VARCHAR", "Site identifier"),
                 _column("DATE_OF_BIRTH", "DATE", "Date of birth", [PERSONAL_DATA_TAG]),
                 _column("SEX", "VARCHAR", "Sex of subject", [PERSONAL_DATA_TAG]),
                 _column("INFORMED_CONSENT_DATE", "DATE", "Informed consent date"),
                 _column("RANDOMIZATION_DATE", "DATE", "Randomization date"),
                 _column("ENROLLMENT_FLAG", "BOOLEAN", "Enrolled subject flag")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "VISIT",
     "comment": "Conformed subject visit table.",
     "columns": [_column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 _column("VISIT_NAME", "VARCHAR", "Visit name"),
                 _column("VISIT_DATE", "DATE", "Visit date")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "STUDY_SITE_ENROLLMENT",
     "comment": "Enrolled subject counts by study and site.",
     "columns": [_column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("SITE_ID", "VARCHAR", "Site identifier"),
                 _column("ENROLLED_SUBJECT_COUNT", "NUMBER", "Count of enrolled subjects")]},
    # CLINICAL_DB.PRODUCT
    {"database": "CLINICAL_DB", "schema": "PRODUCT", "table": "STUDY_ENROLLMENT_SUMMARY",
     "comment": "Output port of the Study Enrollment Summary data product.",
     "columns": [_column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("PHASE_NUMBER", "NUMBER", "Study phase as a number"),
                 _column("INDICATION_CODE", "VARCHAR", "Indication code"),
                 _column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 _column("ENROLLED_SUBJECT_COUNT", "NUMBER", "Count of enrolled subjects"),
                 _column("INVESTIGATOR_NAME", "VARCHAR", "Principal investigator name", [PERSONAL_DATA_TAG])]},
    {"database": "CLINICAL_DB", "schema": "PRODUCT", "table": "SUBJECT_VISIT_TIMELINE",
     "comment": "Output port of the Subject Visit Timeline data product.",
     "columns": [_column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 _column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("VISIT_NAME", "VARCHAR", "Visit name"),
                 _column("VISIT_DATE", "DATE", "Visit date"),
                 _column("DATE_OF_BIRTH", "DATE", "Date of birth", [PERSONAL_DATA_TAG]),
                 _column("RANDOMIZATION_DATE", "DATE", "Randomization date")]},
    # SAFETY_DB
    {"database": "SAFETY_DB", "schema": "RAW", "table": "ARGUS_CASE_EXTRACT",
     "comment": "Case header extract from the safety database.",
     "columns": [_column("CASE_NUM", "VARCHAR", "Safety case number"),
                 _column("STUDY_CODE", "VARCHAR", "Study identifier"),
                 _column("SUBJID", "VARCHAR", "Subject ID"),
                 _column("PATIENT_INITIALS", "VARCHAR", "Patient initials", [PERSONAL_DATA_TAG]),
                 _column("RECEIPT_DATE", "DATE", "Case receipt date"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "SAFETY_DB", "schema": "RAW", "table": "ARGUS_EVENT_EXTRACT",
     "comment": "Event level extract from the safety database.",
     "columns": [_column("CASE_NUM", "VARCHAR", "Safety case number"),
                 _column("EVENT_TERM", "VARCHAR", "Reported event term"),
                 _column("SERIOUSNESS_FLAG", "VARCHAR", "Seriousness flag"),
                 _column("ONSET_DATE", "DATE", "Event onset date"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "SAFETY_DB", "schema": "CURATED", "table": "SAFETY_CASE",
     "comment": "Conformed safety case table.",
     "columns": [_column("CASE_ID", "VARCHAR", "Safety case identifier", nullable="NO"),
                 _column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 _column("PATIENT_INITIALS", "VARCHAR", "Patient initials", [PERSONAL_DATA_TAG]),
                 _column("RECEIPT_DATE", "DATE", "Case receipt date")]},
    {"database": "SAFETY_DB", "schema": "CURATED", "table": "ADVERSE_EVENT",
     "comment": "Conformed adverse event table.",
     "columns": [_column("CASE_ID", "VARCHAR", "Safety case identifier"),
                 _column("AE_TERM", "VARCHAR", "Adverse event term"),
                 _column("SERIOUS_AE_FLAG", "BOOLEAN", "Serious adverse event flag"),
                 _column("ONSET_DATE", "DATE", "Event onset date")]},
    {"database": "SAFETY_DB", "schema": "PRODUCT", "table": "AE_SIGNAL_INPUT",
     "comment": "Output port of the Adverse Event Signal Input data product.",
     "columns": [_column("STUDY_ID", "VARCHAR", "Study identifier"),
                 _column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 _column("AE_TERM", "VARCHAR", "Adverse event term"),
                 _column("SERIOUS_AE_FLAG", "BOOLEAN", "Serious adverse event flag"),
                 _column("CASE_COUNT", "NUMBER", "Number of cases", [CONFIDENTIAL_TAG])]},
    # RESEARCH_DB
    {"database": "RESEARCH_DB", "schema": "RAW", "table": "LIMS_SAMPLE_EXTRACT",
     "comment": "Sample registration extract from the laboratory information management system.",
     "columns": [_column("SAMPLE_BARCODE", "VARCHAR", "Sample barcode"),
                 _column("COMPOUND_REF", "VARCHAR", "Compound reference code"),
                 _column("STUDY_REF", "VARCHAR", "Preclinical study reference"),
                 _column("PREP_DATE", "DATE", "Preparation date"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "RESEARCH_DB", "schema": "RAW", "table": "LIMS_ASSAY_RESULT_EXTRACT",
     "comment": "Assay result extract from LIMS.",
     "columns": [_column("SAMPLE_BARCODE", "VARCHAR", "Sample barcode"),
                 _column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 _column("RESULT_VALUE", "FLOAT", "Raw result value"),
                 _column("RESULT_UNIT", "VARCHAR", "Result unit"),
                 _column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "STUDY",
     "comment": "Preclinical study register. Same table name as the clinical study table in CLINICAL_DB.",
     "columns": [_column("PRECLINICAL_STUDY_ID", "VARCHAR", "Preclinical study identifier", nullable="NO"),
                 _column("STUDY_TITLE", "VARCHAR", "Preclinical study title"),
                 _column("COMPOUND_CODE", "VARCHAR", "Compound code")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "COMPOUND",
     "comment": "Compound master maintained by research informatics.",
     "columns": [_column("COMPOUND_CODE", "VARCHAR", "Compound code", nullable="NO"),
                 _column("COMPOUND_NAME", "VARCHAR", "Compound name"),
                 _column("MODALITY", "VARCHAR", "Therapeutic modality")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "SAMPLE",
     "comment": "Conformed sample table.",
     "columns": [_column("SAMPLE_ID", "VARCHAR", "Sample identifier", nullable="NO"),
                 _column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 _column("PRECLINICAL_STUDY_ID", "VARCHAR", "Preclinical study identifier"),
                 _column("PREPARATION_DATE", "DATE", "Preparation date")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "ASSAY_RESULT",
     "comment": "Conformed potency assay results.",
     "columns": [_column("SAMPLE_ID", "VARCHAR", "Sample identifier"),
                 _column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 _column("IC50_NM", "FLOAT", "Half maximal inhibitory concentration (IC50) in nM"),
                 _column("RESULT_UNIT", "VARCHAR", "Result unit")]},
    {"database": "RESEARCH_DB", "schema": "PRODUCT", "table": "COMPOUND_POTENCY_PANEL",
     "comment": "Output port of the Compound Potency Panel data product.",
     "columns": [_column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 _column("COMPOUND_NAME", "VARCHAR", "Compound name"),
                 _column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 _column("MEDIAN_IC50_NM", "FLOAT", "Median IC50 in nM")]},
]

C = "CLINICAL_DB"
S = "SAFETY_DB"
R = "RESEARCH_DB"

INGESTION_JOBS = [
    ("J01", "CTMS", f"{C}.RAW.CTMS_STUDY_EXTRACT"),
    ("J02", "CTMS", f"{C}.RAW.CTMS_SITE_EXTRACT"),
    ("J03", "EDC", f"{C}.RAW.EDC_SUBJECT_EXTRACT"),
    ("J04", "EDC", f"{C}.RAW.EDC_VISIT_EXTRACT"),
    ("J05", "ARGUS", f"{S}.RAW.ARGUS_CASE_EXTRACT"),
    ("J06", "ARGUS", f"{S}.RAW.ARGUS_EVENT_EXTRACT"),
    ("J07", "LIMS", f"{R}.RAW.LIMS_SAMPLE_EXTRACT"),
    ("J08", "LIMS", f"{R}.RAW.LIMS_ASSAY_RESULT_EXTRACT"),
]

MAPPING_TASKS = [
    {"task_id": "T01", "name": "Conform clinical study with compound master",
     "sources": [f"{C}.RAW.CTMS_STUDY_EXTRACT", f"{R}.CURATED.COMPOUND"], "target": f"{C}.CURATED.STUDY",
     "column_mappings": [("CTMS_STUDY_EXTRACT.STUDY_CODE", "STUDY_ID", "TRIM(STUDY_CODE)"),
                         ("CTMS_STUDY_EXTRACT.PHASE_TEXT", "PHASE_NUMBER", "PARSE_PHASE(PHASE_TEXT)"),
                         ("COMPOUND.COMPOUND_CODE", "COMPOUND_CODE", "COMPOUND_CODE")]},
    {"task_id": "T02", "name": "Conform investigator sites",
     "sources": [f"{C}.RAW.CTMS_SITE_EXTRACT"], "target": f"{C}.CURATED.SITE",
     "column_mappings": [("CTMS_SITE_EXTRACT.SITE_CODE", "SITE_ID", "TRIM(SITE_CODE)"),
                         ("CTMS_SITE_EXTRACT.PRINCIPAL_INVESTIGATOR", "INVESTIGATOR_NAME", "INITCAP(PRINCIPAL_INVESTIGATOR)")]},
    {"task_id": "T03", "name": "Conform subjects",
     "sources": [f"{C}.RAW.EDC_SUBJECT_EXTRACT"], "target": f"{C}.CURATED.SUBJECT",
     "column_mappings": [("EDC_SUBJECT_EXTRACT.SUBJID", "SUBJECT_ID", "UPPER(SUBJID)"),
                         ("EDC_SUBJECT_EXTRACT.BRTHDTC", "DATE_OF_BIRTH", "TO_DATE(BRTHDTC)"),
                         ("EDC_SUBJECT_EXTRACT.ICDTC", "INFORMED_CONSENT_DATE", "TO_DATE(ICDTC)"),
                         ("EDC_SUBJECT_EXTRACT.RANDDTC", "RANDOMIZATION_DATE", "TO_DATE(RANDDTC)")]},
    {"task_id": "T04", "name": "Conform visits",
     "sources": [f"{C}.RAW.EDC_VISIT_EXTRACT"], "target": f"{C}.CURATED.VISIT",
     "column_mappings": [("EDC_VISIT_EXTRACT.SUBJID", "SUBJECT_ID", "UPPER(SUBJID)"),
                         ("EDC_VISIT_EXTRACT.VISIT_DATE", "VISIT_DATE", "VISIT_DATE")]},
    {"task_id": "T05", "name": "Aggregate enrollment by study and site",
     "sources": [f"{C}.CURATED.SUBJECT", f"{C}.CURATED.SITE"], "target": f"{C}.CURATED.STUDY_SITE_ENROLLMENT",
     "column_mappings": [("SUBJECT.STUDY_ID", "STUDY_ID", "STUDY_ID"),
                         ("SUBJECT.ENROLLMENT_FLAG", "ENROLLED_SUBJECT_COUNT", "COUNT_IF(ENROLLMENT_FLAG)")]},
    {"task_id": "T06", "name": "Publish study enrollment summary",
     "sources": [f"{C}.CURATED.STUDY", f"{C}.CURATED.STUDY_SITE_ENROLLMENT", f"{C}.CURATED.SITE"],
     "target": f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY",
     "column_mappings": [("STUDY.PHASE_NUMBER", "PHASE_NUMBER", "PHASE_NUMBER"),
                         ("SITE.INVESTIGATOR_NAME", "INVESTIGATOR_NAME", "INVESTIGATOR_NAME")]},
    {"task_id": "T07", "name": "Publish subject visit timeline",
     "sources": [f"{C}.CURATED.SUBJECT", f"{C}.CURATED.VISIT"], "target": f"{C}.PRODUCT.SUBJECT_VISIT_TIMELINE",
     "column_mappings": [("SUBJECT.DATE_OF_BIRTH", "DATE_OF_BIRTH", "DATE_OF_BIRTH"),
                         ("VISIT.VISIT_DATE", "VISIT_DATE", "VISIT_DATE")]},
    {"task_id": "T08", "name": "Conform safety cases",
     "sources": [f"{S}.RAW.ARGUS_CASE_EXTRACT"], "target": f"{S}.CURATED.SAFETY_CASE",
     "column_mappings": [("ARGUS_CASE_EXTRACT.CASE_NUM", "CASE_ID", "CASE_NUM")]},
    {"task_id": "T09", "name": "Conform adverse events",
     "sources": [f"{S}.RAW.ARGUS_EVENT_EXTRACT"], "target": f"{S}.CURATED.ADVERSE_EVENT",
     "column_mappings": [("ARGUS_EVENT_EXTRACT.EVENT_TERM", "AE_TERM", "EVENT_TERM"),
                         ("ARGUS_EVENT_EXTRACT.SERIOUSNESS_FLAG", "SERIOUS_AE_FLAG", "SERIOUSNESS_FLAG = 'Y'")]},
    {"task_id": "T10", "name": "Publish adverse event signal input",
     "sources": [f"{S}.CURATED.SAFETY_CASE", f"{S}.CURATED.ADVERSE_EVENT", f"{C}.CURATED.STUDY"],
     "target": f"{S}.PRODUCT.AE_SIGNAL_INPUT",
     "column_mappings": [("ADVERSE_EVENT.AE_TERM", "AE_TERM", "AE_TERM")]},
    {"task_id": "T11", "name": "Conform samples",
     "sources": [f"{R}.RAW.LIMS_SAMPLE_EXTRACT"], "target": f"{R}.CURATED.SAMPLE",
     "column_mappings": [("LIMS_SAMPLE_EXTRACT.SAMPLE_BARCODE", "SAMPLE_ID", "SAMPLE_BARCODE")]},
    {"task_id": "T12", "name": "Conform assay results",
     "sources": [f"{R}.RAW.LIMS_ASSAY_RESULT_EXTRACT", f"{R}.CURATED.SAMPLE"], "target": f"{R}.CURATED.ASSAY_RESULT",
     "column_mappings": [("LIMS_ASSAY_RESULT_EXTRACT.RESULT_VALUE", "IC50_NM", "RESULT_VALUE")]},
    {"task_id": "T13", "name": "Publish compound potency panel",
     "sources": [f"{R}.CURATED.ASSAY_RESULT", f"{R}.CURATED.COMPOUND"], "target": f"{R}.PRODUCT.COMPOUND_POTENCY_PANEL",
     "column_mappings": [("ASSAY_RESULT.IC50_NM", "MEDIAN_IC50_NM", "MEDIAN(IC50_NM)")]},
    {"task_id": "T14", "name": "Visit backfill writeback",
     "sources": [f"{C}.CURATED.VISIT"], "target": f"{C}.RAW.EDC_VISIT_EXTRACT",
     "column_mappings": [("VISIT.VISIT_DATE", "VISIT_DATE", "VISIT_DATE")]},
    {"task_id": "T15", "name": "Register preclinical studies",
     "sources": [f"{R}.RAW.LIMS_SAMPLE_EXTRACT"], "target": f"{R}.CURATED.STUDY",
     "column_mappings": [("LIMS_SAMPLE_EXTRACT.STUDY_REF", "PRECLINICAL_STUDY_ID", "STUDY_REF")]},
]

BUSINESS_TERMS = [
    ("BT-001", "Subject Identifier", "Clinical",
     "Unique identifier assigned to a trial participant within a study.",
     [f"{C}.CURATED.SUBJECT.SUBJECT_ID", f"{C}.PRODUCT.SUBJECT_VISIT_TIMELINE.SUBJECT_ID",
      f"{S}.CURATED.SAFETY_CASE.SUBJECT_ID", f"{C}.RAW.EDC_SUBJECT_EXTRACT.SUBJID"]),
    ("BT-002", "Study Identifier", "Clinical",
     "Sponsor assigned code that uniquely identifies a clinical study protocol.",
     [f"{C}.CURATED.STUDY.STUDY_ID", f"{C}.CURATED.SUBJECT.STUDY_ID",
      f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY.STUDY_ID", f"{S}.PRODUCT.AE_SIGNAL_INPUT.STUDY_ID"]),
    ("BT-003", "Date of Birth", "Clinical",
     "Calendar date on which the participant was born.",
     [f"{C}.CURATED.SUBJECT.DATE_OF_BIRTH", f"{C}.PRODUCT.SUBJECT_VISIT_TIMELINE.DATE_OF_BIRTH",
      f"{C}.RAW.EDC_SUBJECT_EXTRACT.BRTHDTC"]),
    ("BT-004", "Randomization Date", "Clinical",
     "Date of randomization as recorded in the interactive response technology system.",
     [f"{C}.CURATED.SUBJECT.RANDOMIZATION_DATE", f"{C}.PRODUCT.SUBJECT_VISIT_TIMELINE.RANDOMIZATION_DATE"]),
    ("BT-005", "Enrolled Subject", "Clinical",
     "A subject who has signed informed consent and has been randomized to a treatment arm.",
     [f"{C}.CURATED.SUBJECT.ENROLLMENT_FLAG"]),
    ("BT-006", "Adverse Event", "Safety",
     "Any untoward medical occurrence in a participant administered a study treatment, whether or not related to treatment.",
     [f"{S}.CURATED.ADVERSE_EVENT.AE_TERM", f"{S}.PRODUCT.AE_SIGNAL_INPUT.AE_TERM"]),
    ("BT-007", "Serious Adverse Event", "Safety",
     "An adverse event that results in death, is life threatening, requires hospitalization, or causes persistent disability.",
     [f"{S}.CURATED.ADVERSE_EVENT.SERIOUS_AE_FLAG", f"{S}.PRODUCT.AE_SIGNAL_INPUT.SERIOUS_AE_FLAG"]),
    ("BT-008", "Study Phase", "Clinical",
     "Stage of clinical development of a study, expressed as phase 1 to phase 4.",
     [f"{C}.CURATED.STUDY.PHASE_NUMBER", f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY.PHASE_NUMBER"]),
    ("BT-009", "Compound Code", "Research",
     "Internal code that identifies a drug substance across research and development.",
     [f"{R}.CURATED.COMPOUND.COMPOUND_CODE", f"{C}.CURATED.STUDY.COMPOUND_CODE",
      f"{R}.PRODUCT.COMPOUND_POTENCY_PANEL.COMPOUND_CODE", f"{S}.PRODUCT.AE_SIGNAL_INPUT.COMPOUND_CODE"]),
    ("BT-010", "Half Maximal Inhibitory Concentration", "Research",
     "Concentration of a compound that reduces a measured biological activity by half.",
     [f"{R}.CURATED.ASSAY_RESULT.IC50_NM", f"{R}.PRODUCT.COMPOUND_POTENCY_PANEL.MEDIAN_IC50_NM"]),
    ("BT-011", "Enrolled Subject Count", "Clinical",
     "Number of enrolled subjects for a study, optionally broken down by site.",
     [f"{C}.CURATED.STUDY_SITE_ENROLLMENT.ENROLLED_SUBJECT_COUNT",
      f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY.ENROLLED_SUBJECT_COUNT"]),
    ("BT-012", "Principal Investigator", "Clinical",
     "Physician responsible for the conduct of a study at an investigator site.",
     [f"{C}.CURATED.SITE.INVESTIGATOR_NAME", f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY.INVESTIGATOR_NAME"]),
]

DATA_QUALITY_RULES = [
    ("DQ-001", "Subject identifier is never null", "completeness", "SUBJECT_ID IS NOT NULL",
     [f"{C}.CURATED.SUBJECT.SUBJECT_ID"]),
    ("DQ-002", "Date of birth within plausible range", "validity", "DATE_OF_BIRTH BETWEEN '1900-01-01' AND CURRENT_DATE",
     [f"{C}.CURATED.SUBJECT.DATE_OF_BIRTH"]),
    ("DQ-003", "Randomization follows informed consent", "consistency", "RANDOMIZATION_DATE >= INFORMED_CONSENT_DATE",
     [f"{C}.CURATED.SUBJECT.RANDOMIZATION_DATE", f"{C}.CURATED.SUBJECT.INFORMED_CONSENT_DATE"]),
    ("DQ-004", "Study phase in allowed set", "validity", "PHASE_NUMBER IN (1, 2, 3, 4)",
     [f"{C}.CURATED.STUDY.PHASE_NUMBER"]),
    ("DQ-005", "Enrolled count is non negative", "validity", "ENROLLED_SUBJECT_COUNT >= 0",
     [f"{C}.CURATED.STUDY_SITE_ENROLLMENT.ENROLLED_SUBJECT_COUNT",
      f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY.ENROLLED_SUBJECT_COUNT"]),
    ("DQ-006", "Seriousness flag has valid values", "validity", "SERIOUS_AE_FLAG IN (TRUE, FALSE)",
     [f"{S}.CURATED.ADVERSE_EVENT.SERIOUS_AE_FLAG"]),
    ("DQ-007", "IC50 is positive", "validity", "IC50_NM > 0",
     [f"{R}.CURATED.ASSAY_RESULT.IC50_NM"]),
    ("DQ-008", "Compound code follows CMP pattern", "validity", "COMPOUND_CODE RLIKE '^CMP-[0-9]{3}$'",
     [f"{R}.CURATED.COMPOUND.COMPOUND_CODE", f"{C}.CURATED.STUDY.COMPOUND_CODE"]),
    ("DQ-009", "Visit date is not in the future", "timeliness", "VISIT_DATE <= CURRENT_DATE",
     [f"{C}.CURATED.VISIT.VISIT_DATE"]),
    ("DQ-010", "Study identifier is unique", "uniqueness", "COUNT(*) = COUNT(DISTINCT STUDY_ID)",
     [f"{C}.CURATED.STUDY.STUDY_ID"]),
]

# Confluence glossary rows: term, definition, synonyms, steward account, physical columns
CLINICAL_GLOSSARY_CURRENT = [
    ("Subject ID", "Unique identifier assigned to a trial participant within a study.",
     "Subject Identifier; SUBJID", "acc-001", f"{C}.CURATED.SUBJECT.SUBJECT_ID"),
    ("Study ID", "Sponsor assigned code that uniquely identifies a clinical study protocol.",
     "Study Identifier; Protocol Number", "acc-001", f"{C}.CURATED.STUDY.STUDY_ID"),
    ("DOB", "Calendar date on which the participant was born.",
     "Date of Birth; Birth Date", "acc-001", f"{C}.CURATED.SUBJECT.DATE_OF_BIRTH"),
    ("Randomisation Date", "Date the subject was randomized to a treatment arm.",
     "", "acc-002", f"{C}.CURATED.SUBJECT.RANDOMIZATION_DATE"),
    ("Enrolled Subject", "A subject who has signed informed consent and has been randomized to a treatment arm.",
     "", "acc-001", f"{C}.CURATED.SUBJECT.ENROLLMENT_FLAG"),
    ("Enrolment Count", "Number of enrolled subjects for a study, optionally broken down by site.",
     "", "acc-002", f"{C}.CURATED.STUDY_SITE_ENROLLMENT.ENROLLED_SUBJECT_COUNT"),
    ("Study Phase", "Stage of clinical development of a study, expressed as phase 1 to phase 4.",
     "Trial Phase", "acc-001", f"{C}.CURATED.STUDY.PHASE_NUMBER"),
    ("PI", "Physician responsible for the conduct of a study at an investigator site.",
     "Principal Investigator; Site Investigator", "acc-002", f"{C}.CURATED.SITE.INVESTIGATOR_NAME"),
]
CLINICAL_GLOSSARY_HISTORICAL = [
    ("Subject ID", "Identifier of a patient in the EDC system.", "", "acc-001", ""),
    ("Enrolled Subject", "A subject who has completed screening.", "", "acc-001", ""),
]
SAFETY_GLOSSARY_CURRENT = [
    ("Adverse Event", "Any untoward medical occurrence in a participant administered a study treatment, whether or not related to treatment.",
     "AE", "acc-003", f"{S}.CURATED.ADVERSE_EVENT.AE_TERM"),
    ("SAE", "An adverse event that results in death, is life threatening, requires hospitalization, or causes persistent disability.",
     "Serious Adverse Event", "acc-003", f"{S}.CURATED.ADVERSE_EVENT.SERIOUS_AE_FLAG"),
    ("Enrolled Subject", "A subject who has signed informed consent.",
     "", "acc-007", ""),
    ("Subject Identifier", "Unique identifier assigned to a trial participant within a study.",
     "", "acc-003", f"{S}.CURATED.SAFETY_CASE.SUBJECT_ID"),
]
RESEARCH_GLOSSARY_CURRENT = [
    ("Compound Code", "Internal code that identifies a drug substance across research and development.",
     "Compound ID", "acc-004", f"{R}.CURATED.COMPOUND.COMPOUND_CODE"),
    ("IC50", "Concentration of a compound that reduces a measured biological activity by half.",
     "Half Maximal Inhibitory Concentration", "acc-004", f"{R}.CURATED.ASSAY_RESULT.IC50_NM"),
    ("Preclinical Study ID", "Identifier of a nonclinical study registered by research informatics.",
     "", "acc-004", f"{R}.CURATED.STUDY.PRECLINICAL_STUDY_ID"),
]

GROUND_TRUTH_TERM_GROUPS = {
    "subject-identifier": ["idmc:BT-001", "confluence:1001:Subject ID", "confluence:1002:Subject Identifier",
                           "confluence:1001v2:Subject ID"],
    "study-identifier": ["idmc:BT-002", "confluence:1001:Study ID"],
    "date-of-birth": ["idmc:BT-003", "confluence:1001:DOB"],
    "randomization-date": ["idmc:BT-004", "confluence:1001:Randomisation Date"],
    "enrolled-subject": ["idmc:BT-005", "confluence:1001:Enrolled Subject", "confluence:1002:Enrolled Subject",
                         "confluence:1001v2:Enrolled Subject"],
    "adverse-event": ["idmc:BT-006", "confluence:1002:Adverse Event"],
    "serious-adverse-event": ["idmc:BT-007", "confluence:1002:SAE"],
    "study-phase": ["idmc:BT-008", "confluence:1001:Study Phase"],
    "compound-code": ["idmc:BT-009", "confluence:1003:Compound Code"],
    "half-maximal-inhibitory-concentration": ["idmc:BT-010", "confluence:1003:IC50"],
    "enrolled-subject-count": ["idmc:BT-011", "confluence:1001:Enrolment Count"],
    "principal-investigator": ["idmc:BT-012", "confluence:1001:PI"],
    "preclinical-study-identifier": ["confluence:1003:Preclinical Study ID"],
}

STEWARD_ADJUDICATIONS = [
    ("Enrolment Count", "Enrolled Subject Count", "accept", "P01",
     "Same measure. Clinical page uses British spelling and a shortened name."),
    ("Enrolled Subject", "Enrolled Subject Count", "reject", "P01",
     "A subject status and a count of subjects are different concepts."),
]


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def build_domain_records(rng: random.Random) -> dict:
    studies = []
    study_number = 1001
    for compound_index, (code, name, modality) in enumerate(COMPOUNDS):
        phases = [1, 2, 3] if compound_index % 2 == 0 else [1, 2, 2, 3]
        for study_index, phase in enumerate(phases):
            indication = (SECOND_INDICATION_BY_COMPOUND[code] if (phase == 3 and compound_index % 3 == 0)
                          else PRIMARY_INDICATION_BY_COMPOUND[code])
            status = STATUS_CYCLE[(compound_index + study_index) % len(STATUS_CYCLE)]
            indication_name = dict(INDICATIONS)[indication]
            studies.append({
                "STUDY_ID": f"STUDY-{study_number}",
                "STUDY_TITLE": f"A phase {phase} study of {name} in {indication_name.lower()}",
                "PHASE": phase,
                "STATUS": status,
                "COMPOUND_CODE": code,
                "INDICATION_CODE": indication,
            })
            study_number += 1
    study_sites = []
    for study in studies:
        site_count = rng.randint(2, 5)
        for site in rng.sample(SITES, site_count):
            enrolled = 0 if study["STATUS"] == "Planned" else rng.randint(4, 60)
            study_sites.append({"STUDY_ID": study["STUDY_ID"], "SITE_ID": site[0], "ENROLLED_SUBJECTS": enrolled})
    return {"studies": studies, "study_sites": study_sites}


def data_product_definitions(studies: list[dict]) -> list[dict]:
    phase_three = [s["STUDY_ID"] for s in studies if s["PHASE"] == 3]
    recruiting = [s["STUDY_ID"] for s in studies if s["STATUS"] == "Recruiting"]
    reporting = [s["STUDY_ID"] for s in studies
                 if s["STATUS"] in ("Completed", "Active, not recruiting") and s["PHASE"] >= 2]
    return [
        {"data_product_id": "DP-01", "name": "Study Enrollment Summary", "steward_email": "dana.whitfield@example-pharma.com",
         "output_tables": [f"{C}.PRODUCT.STUDY_ENROLLMENT_SUMMARY"], "covered_study_ids": phase_three,
         "description": "Enrollment by study, phase, indication and country for phase 3 studies."},
        {"data_product_id": "DP-02", "name": "Subject Visit Timeline", "steward_email": "rafael.ortega@example-pharma.com",
         "output_tables": [f"{C}.PRODUCT.SUBJECT_VISIT_TIMELINE"], "covered_study_ids": recruiting,
         "description": "Visit level timeline for subjects in recruiting studies."},
        {"data_product_id": "DP-03", "name": "Adverse Event Signal Input", "steward_email": "meilin.chen@example-pharma.com",
         "output_tables": [f"{S}.PRODUCT.AE_SIGNAL_INPUT"], "covered_study_ids": reporting,
         "description": "Case counts by study, compound and adverse event term used as input to signal detection."},
        {"data_product_id": "DP-04", "name": "Compound Potency Panel", "steward_email": "",
         "output_tables": [f"{R}.PRODUCT.COMPOUND_POTENCY_PANEL"], "covered_study_ids": [],
         "description": "Median IC50 by compound and assay from the potency screening programme."},
    ]


def write_snowflake_exports(paths: RepositoryPaths, rng: random.Random) -> None:
    table_rows, column_rows, tag_rows = [], [], []
    for spec in TABLE_SPECIFICATIONS:
        table_rows.append([spec["database"], spec["schema"], spec["table"], "BASE TABLE",
                           rng.randint(200, 250000), spec["comment"], f"{spec['database']}_OWNER_ROLE"])
        for position, column in enumerate(spec["columns"], start=1):
            column_rows.append([spec["database"], spec["schema"], spec["table"], column["name"], position,
                                column["data_type"], column["nullable"], column["comment"]])
            for tag_name, tag_value in column["tags"]:
                tag_rows.append([spec["database"], spec["schema"], spec["table"], column["name"],
                                 "COLUMN", tag_name, tag_value])
    folder = paths.snowflake_exports
    _write_csv(folder / "information_schema_tables.csv",
               ["TABLE_CATALOG", "TABLE_SCHEMA", "TABLE_NAME", "TABLE_TYPE", "ROW_COUNT", "COMMENT", "TABLE_OWNER"],
               table_rows)
    _write_csv(folder / "information_schema_columns.csv",
               ["TABLE_CATALOG", "TABLE_SCHEMA", "TABLE_NAME", "COLUMN_NAME", "ORDINAL_POSITION",
                "DATA_TYPE", "IS_NULLABLE", "COMMENT"], column_rows)
    _write_csv(folder / "tag_references.csv",
               ["OBJECT_DATABASE", "OBJECT_SCHEMA", "OBJECT_NAME", "COLUMN_NAME", "DOMAIN", "TAG_NAME", "TAG_VALUE"],
               tag_rows)


def write_idmc_export(paths: RepositoryPaths, studies: list[dict]) -> None:
    export = {
        "export_metadata": {"product": "Informatica Intelligent Data Management Cloud",
                            "export_type": "catalog_and_lineage", "exported_at": "2026-12-14T06:00:00Z",
                            "organization": "example-pharma"},
        "users": [{"email": p["email"], "full_name": p["full_name"], "department": p["department"]} for p in PEOPLE],
        "connections": [
            {"connection_name": "SNOWFLAKE_PROD", "system": "SNOWFLAKE", "description": "Enterprise Snowflake account"},
            {"connection_name": "CTMS_PROD", "system": "CTMS", "description": "Clinical trial management system"},
            {"connection_name": "EDC_PROD", "system": "EDC", "description": "Electronic data capture"},
            {"connection_name": "ARGUS_PROD", "system": "ARGUS", "description": "Safety database"},
            {"connection_name": "LIMS_PROD", "system": "LIMS", "description": "Laboratory information management system"},
        ],
        "ingestion_jobs": [{"job_id": j, "source_system": s, "target_object": t} for j, s, t in INGESTION_JOBS],
        "mapping_tasks": [],
        "business_terms": [],
        "data_quality_rules": [],
        "data_products": data_product_definitions(studies),
    }
    for task in MAPPING_TASKS:
        target_table = task["target"]
        source_lookup = {source.split(".")[-1]: source for source in task["sources"]}
        column_mappings = []
        for source_ref, target_column, expression in task["column_mappings"]:
            source_table_short, source_column = source_ref.split(".")
            column_mappings.append({"source_column": f"{source_lookup[source_table_short]}.{source_column}",
                                    "target_column": f"{target_table}.{target_column}",
                                    "expression": expression})
        export["mapping_tasks"].append({"task_id": task["task_id"], "name": task["name"],
                                        "source_objects": task["sources"], "target_object": target_table,
                                        "column_mappings": column_mappings})
    for term_id, name, domain, definition, columns in BUSINESS_TERMS:
        export["business_terms"].append({"term_id": term_id, "name": name, "domain": domain,
                                         "definition": definition, "linked_columns": columns})
    for rule_id, name, dimension, expression, columns in DATA_QUALITY_RULES:
        export["data_quality_rules"].append({"rule_id": rule_id, "name": name, "dimension": dimension,
                                             "expression": expression, "applies_to": columns})
    paths.idmc_exports.mkdir(parents=True, exist_ok=True)
    with open(paths.idmc_exports / "idmc_catalog_export.json", "w", encoding="utf-8") as handle:
        json.dump(export, handle, indent=2)


def write_ctms_reference(paths: RepositoryPaths, domain: dict) -> None:
    folder = paths.ctms_reference_exports
    _write_csv(folder / "compounds.csv", ["COMPOUND_CODE", "COMPOUND_NAME", "MODALITY"], [list(c) for c in COMPOUNDS])
    _write_csv(folder / "indications.csv", ["INDICATION_CODE", "INDICATION_NAME"], [list(i) for i in INDICATIONS])
    _write_csv(folder / "sites.csv", ["SITE_ID", "SITE_NAME", "COUNTRY_CODE"], [list(s) for s in SITES])
    _write_csv(folder / "studies.csv", ["STUDY_ID", "STUDY_TITLE", "PHASE", "STATUS", "COMPOUND_CODE", "INDICATION_CODE"],
               [[s["STUDY_ID"], s["STUDY_TITLE"], s["PHASE"], s["STATUS"], s["COMPOUND_CODE"], s["INDICATION_CODE"]]
                for s in domain["studies"]])
    _write_csv(folder / "study_sites.csv", ["STUDY_ID", "SITE_ID", "ENROLLED_SUBJECTS"],
               [[r["STUDY_ID"], r["SITE_ID"], r["ENROLLED_SUBJECTS"]] for r in domain["study_sites"]])


def _xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _user_link(account_id: str) -> str:
    if not account_id:
        return "to be assigned"
    return f'<ac:link><ri:user ri:account-id="{account_id}"/></ac:link>'


def _glossary_page_body(title: str, owner_account: str, rows: list[tuple]) -> str:
    header = ("<tr><th>Term</th><th>Definition</th><th>Synonyms</th><th>Steward</th>"
              "<th>Physical columns</th></tr>")
    body_rows = []
    for term, definition, synonyms, steward, columns in rows:
        column_cells = "".join(f"<code>{_xml_escape(c)}</code>" for c in columns.split(";") if c.strip())
        body_rows.append(f"<tr><td>{_xml_escape(term)}</td><td>{_xml_escape(definition)}</td>"
                         f"<td>{_xml_escape(synonyms)}</td><td>{_user_link(steward)}</td>"
                         f"<td>{column_cells}</td></tr>")
    return (f"<h1>{_xml_escape(title)}</h1>"
            f"<p>Page owner: {_user_link(owner_account)}. Definitions on this page are approved by the "
            f"data governance council.</p>"
            f'<ac:structured-macro ac:name="info"><ac:rich-text-body><p>Use the term in the first column '
            f"when naming new columns.</p></ac:rich-text-body></ac:structured-macro>"
            f"<table><tbody>{header}{''.join(body_rows)}</tbody></table>")


def write_confluence_pages(paths: RepositoryPaths, products: list[dict]) -> None:
    folder = paths.confluence_synthetic_exports
    pages_folder = folder / "pages"
    pages_folder.mkdir(parents=True, exist_ok=True)
    account_by_email = {p["email"]: p["confluence_account_id"] for p in PEOPLE}
    index = []

    def add_page(page_id, version, status, title, page_type, glossary_domain, modified, body):
        file_name = f"page_{page_id}_v{version}.xml"
        (pages_folder / file_name).write_text(body, encoding="utf-8")
        index.append({"page_id": str(page_id), "version": version, "status": status, "title": title,
                      "space_key": "DATAGOV", "page_type": page_type, "glossary_domain": glossary_domain,
                      "last_modified": modified, "file_name": file_name})

    add_page(1001, 3, "current", "Clinical Data Glossary", "glossary", "Clinical", "2026-11-02T14:10:00Z",
             _glossary_page_body("Clinical Data Glossary", "acc-001", CLINICAL_GLOSSARY_CURRENT))
    add_page(1001, 2, "historical", "Clinical Data Glossary", "glossary", "Clinical", "2025-03-18T09:00:00Z",
             _glossary_page_body("Clinical Data Glossary", "acc-001", CLINICAL_GLOSSARY_HISTORICAL))
    add_page(1002, 5, "current", "Safety Data Glossary", "glossary", "Safety", "2026-10-21T08:45:00Z",
             _glossary_page_body("Safety Data Glossary", "acc-003", SAFETY_GLOSSARY_CURRENT))
    add_page(1003, 1, "current", "Research Data Glossary", "glossary", "Research", "2026-09-05T16:30:00Z",
             _glossary_page_body("Research Data Glossary", "acc-004", RESEARCH_GLOSSARY_CURRENT))
    for offset, product in enumerate(products):
        account = account_by_email.get(product["steward_email"], "")
        body = (f"<h1>{_xml_escape(product['name'])}</h1>"
                f"<p>Data product {product['data_product_id']}. Steward: {_user_link(account)}.</p>"
                f"<p>{_xml_escape(product['description'])}</p>"
                f"<p>Output table: <code>{product['output_tables'][0]}</code></p>"
                f"<p>Covered studies: {_xml_escape(', '.join(product['covered_study_ids']) or 'none')}</p>")
        add_page(2001 + offset, 1, "current", f"Data product: {product['name']}", "data_product", "",
                 "2026-11-20T10:00:00Z", body)
    add_page(1999, 7, "archived", "Legacy Study Data Mart Notes", "notes", "", "2022-06-01T12:00:00Z",
             "<h1>Legacy Study Data Mart Notes</h1><p>The STUDY_DM.SUBJ table holds subject identifiers and "
             "birth dates for all studies. Enrollment counts were taken from STUDY_DM.ENRL. "
             "Dana Whitfield owned the mart until its retirement.</p>")
    with open(folder / "page_index.json", "w", encoding="utf-8") as handle:
        json.dump({"space_key": "DATAGOV", "users": [{"account_id": p["confluence_account_id"],
                                                     "display_name": p["full_name"], "email": p["email"]}
                                                    for p in PEOPLE],
                   "pages": index}, handle, indent=2)


def write_steward_inputs(paths: RepositoryPaths) -> None:
    folder = paths.steward_inputs
    _write_csv(folder / "steward_adjudication_log.csv",
               ["LABEL_A", "LABEL_B", "DECISION", "DECIDED_BY", "RATIONALE"],
               [list(row) for row in STEWARD_ADJUDICATIONS])
    with open(folder / "ground_truth_term_equivalence.json", "w", encoding="utf-8") as handle:
        json.dump({"purpose": "Used only to score entity resolution and to build gold answers. "
                              "The pipeline itself never reads this file.",
                   "groups": GROUND_TRUTH_TERM_GROUPS}, handle, indent=2)


def generate_all_sources(paths: RepositoryPaths, random_seed: int) -> dict:
    rng = random.Random(random_seed)
    domain = build_domain_records(rng)
    write_snowflake_exports(paths, rng)
    write_ctms_reference(paths, domain)
    write_idmc_export(paths, domain["studies"])
    products = data_product_definitions(domain["studies"])
    write_confluence_pages(paths, products)
    write_steward_inputs(paths)
    return {"studies": len(domain["studies"]), "study_site_rows": len(domain["study_sites"]),
            "tables": len(TABLE_SPECIFICATIONS),
            "columns": sum(len(t["columns"]) for t in TABLE_SPECIFICATIONS),
            "mapping_tasks": len(MAPPING_TASKS), "business_terms": len(BUSINESS_TERMS),
            "data_quality_rules": len(DATA_QUALITY_RULES), "data_products": len(products)}
