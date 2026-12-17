"""
source_catalog.py

Synthetic source catalog for the pharma research and development domain pack. These are
the values the v1 repository generated, moved here unchanged so that the pharma run
reproduces the published v1 results figure for figure.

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
    A random.Random instance seeded from configuration/pipeline_settings.yaml.

EXPECTED OUTPUTS
    Catalog constants, build_domain_records(), data_products() and write_reference_exports().

HOW TO RUN
    Imported by the pharma domain pack. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import random
from pathlib import Path

from knowledge_graph_library.domain_pack_contract import GlossaryPageSpecification
from knowledge_graph_library.domain_packs.source_catalog_helpers import (CONFIDENTIAL_TAG, PERSONAL_DATA_TAG, column,
                                                                         write_csv)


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





TABLE_SPECIFICATIONS = [
    # CLINICAL_DB.RAW
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "CTMS_STUDY_EXTRACT",
     "comment": "Daily extract of study master records from the clinical trial management system.",
     "columns": [column("STUDY_CODE", "VARCHAR", "Study identifier as held in CTMS"),
                 column("PROTOCOL_TITLE", "VARCHAR", "Protocol title"),
                 column("PHASE_TEXT", "VARCHAR", "Study phase as free text"),
                 column("STATUS_TEXT", "VARCHAR", "Study status as free text"),
                 column("COMPOUND_REF", "VARCHAR", "Compound reference code"),
                 column("INDICATION_REF", "VARCHAR", "Indication reference code"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "CTMS_SITE_EXTRACT",
     "comment": "Daily extract of investigator site records from CTMS.",
     "columns": [column("SITE_CODE", "VARCHAR", "Site identifier as held in CTMS"),
                 column("SITE_NAME", "VARCHAR", "Site name"),
                 column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 column("PRINCIPAL_INVESTIGATOR", "VARCHAR", "Name of the principal investigator", [PERSONAL_DATA_TAG]),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "EDC_SUBJECT_EXTRACT",
     "comment": "Subject demography and disposition extract from the electronic data capture system.",
     "columns": [column("SUBJID", "VARCHAR", "Subject ID as captured in EDC"),
                 column("STUDY_CODE", "VARCHAR", "Study identifier"),
                 column("SITE_CODE", "VARCHAR", "Site identifier"),
                 column("BRTHDTC", "DATE", "Date of birth (DOB)", [PERSONAL_DATA_TAG]),
                 column("SEX", "VARCHAR", "Sex of subject", [PERSONAL_DATA_TAG]),
                 column("ICDTC", "DATE", "Informed consent date"),
                 column("RANDDTC", "DATE", "Randomisation date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "CLINICAL_DB", "schema": "RAW", "table": "EDC_VISIT_EXTRACT",
     "comment": "Subject visit extract from EDC.",
     "columns": [column("SUBJID", "VARCHAR", "Subject ID as captured in EDC"),
                 column("VISIT_NAME", "VARCHAR", "Visit name"),
                 column("VISIT_DATE", "DATE", "Visit date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    # CLINICAL_DB.CURATED
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "STUDY",
     "comment": "Conformed clinical study dimension enriched with the compound master.",
     "columns": [column("STUDY_ID", "VARCHAR", "Study identifier", nullable="NO"),
                 column("STUDY_TITLE", "VARCHAR", "Study title"),
                 column("PHASE_NUMBER", "NUMBER", "Study phase as a number"),
                 column("STUDY_STATUS", "VARCHAR", "Study status"),
                 column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 column("INDICATION_CODE", "VARCHAR", "Indication code")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "SITE",
     "comment": "Conformed investigator site dimension.",
     "columns": [column("SITE_ID", "VARCHAR", "Site identifier", nullable="NO"),
                 column("SITE_NAME", "VARCHAR", "Site name"),
                 column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 column("INVESTIGATOR_NAME", "VARCHAR", "Principal investigator name", [PERSONAL_DATA_TAG])]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "SUBJECT",
     "comment": "Conformed subject table with consent and randomization dates.",
     "columns": [column("SUBJECT_ID", "VARCHAR", "Subject identifier", nullable="NO"),
                 column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("SITE_ID", "VARCHAR", "Site identifier"),
                 column("DATE_OF_BIRTH", "DATE", "Date of birth", [PERSONAL_DATA_TAG]),
                 column("SEX", "VARCHAR", "Sex of subject", [PERSONAL_DATA_TAG]),
                 column("INFORMED_CONSENT_DATE", "DATE", "Informed consent date"),
                 column("RANDOMIZATION_DATE", "DATE", "Randomization date"),
                 column("ENROLLMENT_FLAG", "BOOLEAN", "Enrolled subject flag")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "VISIT",
     "comment": "Conformed subject visit table.",
     "columns": [column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 column("VISIT_NAME", "VARCHAR", "Visit name"),
                 column("VISIT_DATE", "DATE", "Visit date")]},
    {"database": "CLINICAL_DB", "schema": "CURATED", "table": "STUDY_SITE_ENROLLMENT",
     "comment": "Enrolled subject counts by study and site.",
     "columns": [column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("SITE_ID", "VARCHAR", "Site identifier"),
                 column("ENROLLED_SUBJECT_COUNT", "NUMBER", "Count of enrolled subjects")]},
    # CLINICAL_DB.PRODUCT
    {"database": "CLINICAL_DB", "schema": "PRODUCT", "table": "STUDY_ENROLLMENT_SUMMARY",
     "comment": "Output port of the Study Enrollment Summary data product.",
     "columns": [column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("PHASE_NUMBER", "NUMBER", "Study phase as a number"),
                 column("INDICATION_CODE", "VARCHAR", "Indication code"),
                 column("COUNTRY_CODE", "VARCHAR", "ISO country code"),
                 column("ENROLLED_SUBJECT_COUNT", "NUMBER", "Count of enrolled subjects"),
                 column("INVESTIGATOR_NAME", "VARCHAR", "Principal investigator name", [PERSONAL_DATA_TAG])]},
    {"database": "CLINICAL_DB", "schema": "PRODUCT", "table": "SUBJECT_VISIT_TIMELINE",
     "comment": "Output port of the Subject Visit Timeline data product.",
     "columns": [column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("VISIT_NAME", "VARCHAR", "Visit name"),
                 column("VISIT_DATE", "DATE", "Visit date"),
                 column("DATE_OF_BIRTH", "DATE", "Date of birth", [PERSONAL_DATA_TAG]),
                 column("RANDOMIZATION_DATE", "DATE", "Randomization date")]},
    # SAFETY_DB
    {"database": "SAFETY_DB", "schema": "RAW", "table": "ARGUS_CASE_EXTRACT",
     "comment": "Case header extract from the safety database.",
     "columns": [column("CASE_NUM", "VARCHAR", "Safety case number"),
                 column("STUDY_CODE", "VARCHAR", "Study identifier"),
                 column("SUBJID", "VARCHAR", "Subject ID"),
                 column("PATIENT_INITIALS", "VARCHAR", "Patient initials", [PERSONAL_DATA_TAG]),
                 column("RECEIPT_DATE", "DATE", "Case receipt date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "SAFETY_DB", "schema": "RAW", "table": "ARGUS_EVENT_EXTRACT",
     "comment": "Event level extract from the safety database.",
     "columns": [column("CASE_NUM", "VARCHAR", "Safety case number"),
                 column("EVENT_TERM", "VARCHAR", "Reported event term"),
                 column("SERIOUSNESS_FLAG", "VARCHAR", "Seriousness flag"),
                 column("ONSET_DATE", "DATE", "Event onset date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "SAFETY_DB", "schema": "CURATED", "table": "SAFETY_CASE",
     "comment": "Conformed safety case table.",
     "columns": [column("CASE_ID", "VARCHAR", "Safety case identifier", nullable="NO"),
                 column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("SUBJECT_ID", "VARCHAR", "Subject identifier"),
                 column("PATIENT_INITIALS", "VARCHAR", "Patient initials", [PERSONAL_DATA_TAG]),
                 column("RECEIPT_DATE", "DATE", "Case receipt date")]},
    {"database": "SAFETY_DB", "schema": "CURATED", "table": "ADVERSE_EVENT",
     "comment": "Conformed adverse event table.",
     "columns": [column("CASE_ID", "VARCHAR", "Safety case identifier"),
                 column("AE_TERM", "VARCHAR", "Adverse event term"),
                 column("SERIOUS_AE_FLAG", "BOOLEAN", "Serious adverse event flag"),
                 column("ONSET_DATE", "DATE", "Event onset date")]},
    {"database": "SAFETY_DB", "schema": "PRODUCT", "table": "AE_SIGNAL_INPUT",
     "comment": "Output port of the Adverse Event Signal Input data product.",
     "columns": [column("STUDY_ID", "VARCHAR", "Study identifier"),
                 column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 column("AE_TERM", "VARCHAR", "Adverse event term"),
                 column("SERIOUS_AE_FLAG", "BOOLEAN", "Serious adverse event flag"),
                 column("CASE_COUNT", "NUMBER", "Number of cases", [CONFIDENTIAL_TAG])]},
    # RESEARCH_DB
    {"database": "RESEARCH_DB", "schema": "RAW", "table": "LIMS_SAMPLE_EXTRACT",
     "comment": "Sample registration extract from the laboratory information management system.",
     "columns": [column("SAMPLE_BARCODE", "VARCHAR", "Sample barcode"),
                 column("COMPOUND_REF", "VARCHAR", "Compound reference code"),
                 column("STUDY_REF", "VARCHAR", "Preclinical study reference"),
                 column("PREP_DATE", "DATE", "Preparation date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "RESEARCH_DB", "schema": "RAW", "table": "LIMS_ASSAY_RESULT_EXTRACT",
     "comment": "Assay result extract from LIMS.",
     "columns": [column("SAMPLE_BARCODE", "VARCHAR", "Sample barcode"),
                 column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 column("RESULT_VALUE", "FLOAT", "Raw result value"),
                 column("RESULT_UNIT", "VARCHAR", "Result unit"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "STUDY",
     "comment": "Preclinical study register. Same table name as the clinical study table in CLINICAL_DB.",
     "columns": [column("PRECLINICAL_STUDY_ID", "VARCHAR", "Preclinical study identifier", nullable="NO"),
                 column("STUDY_TITLE", "VARCHAR", "Preclinical study title"),
                 column("COMPOUND_CODE", "VARCHAR", "Compound code")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "COMPOUND",
     "comment": "Compound master maintained by research informatics.",
     "columns": [column("COMPOUND_CODE", "VARCHAR", "Compound code", nullable="NO"),
                 column("COMPOUND_NAME", "VARCHAR", "Compound name"),
                 column("MODALITY", "VARCHAR", "Therapeutic modality")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "SAMPLE",
     "comment": "Conformed sample table.",
     "columns": [column("SAMPLE_ID", "VARCHAR", "Sample identifier", nullable="NO"),
                 column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 column("PRECLINICAL_STUDY_ID", "VARCHAR", "Preclinical study identifier"),
                 column("PREPARATION_DATE", "DATE", "Preparation date")]},
    {"database": "RESEARCH_DB", "schema": "CURATED", "table": "ASSAY_RESULT",
     "comment": "Conformed potency assay results.",
     "columns": [column("SAMPLE_ID", "VARCHAR", "Sample identifier"),
                 column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 column("IC50_NM", "FLOAT", "Half maximal inhibitory concentration (IC50) in nM"),
                 column("RESULT_UNIT", "VARCHAR", "Result unit")]},
    {"database": "RESEARCH_DB", "schema": "PRODUCT", "table": "COMPOUND_POTENCY_PANEL",
     "comment": "Output port of the Compound Potency Panel data product.",
     "columns": [column("COMPOUND_CODE", "VARCHAR", "Compound code"),
                 column("COMPOUND_NAME", "VARCHAR", "Compound name"),
                 column("ASSAY_NAME", "VARCHAR", "Assay name"),
                 column("MEDIAN_IC50_NM", "FLOAT", "Median IC50 in nM")]},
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


def data_products(records: dict) -> list[dict]:
    return data_product_definitions(records["studies"])


CONNECTIONS = [
    {"connection_name": "SNOWFLAKE_PROD", "system": "SNOWFLAKE", "description": "Enterprise Snowflake account"},
    {"connection_name": "CTMS_PROD", "system": "CTMS", "description": "Clinical trial management system"},
    {"connection_name": "EDC_PROD", "system": "EDC", "description": "Electronic data capture"},
    {"connection_name": "ARGUS_PROD", "system": "ARGUS", "description": "Safety database"},
    {"connection_name": "LIMS_PROD", "system": "LIMS", "description": "Laboratory information management system"},
]

GLOSSARY_PAGES = [
    GlossaryPageSpecification(1001, 3, "current", "Clinical Data Glossary", "Clinical", "2026-11-02T14:10:00Z",
                              "acc-001", tuple(CLINICAL_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(1001, 2, "historical", "Clinical Data Glossary", "Clinical", "2025-03-18T09:00:00Z",
                              "acc-001", tuple(CLINICAL_GLOSSARY_HISTORICAL)),
    GlossaryPageSpecification(1002, 5, "current", "Safety Data Glossary", "Safety", "2026-10-21T08:45:00Z",
                              "acc-003", tuple(SAFETY_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(1003, 1, "current", "Research Data Glossary", "Research", "2026-09-05T16:30:00Z",
                              "acc-004", tuple(RESEARCH_GLOSSARY_CURRENT)),
]

NOTES_PAGE = {"page_id": 1999, "version": 7, "status": "archived", "title": "Legacy Study Data Mart Notes",
              "last_modified": "2022-06-01T12:00:00Z",
              "body": ("<h1>Legacy Study Data Mart Notes</h1><p>The STUDY_DM.SUBJ table holds subject identifiers and "
                       "birth dates for all studies. Enrollment counts were taken from STUDY_DM.ENRL. "
                       "Dana Whitfield owned the mart until its retirement.</p>")}


def write_reference_exports(folder: Path, records: dict) -> None:
    write_csv(folder / "compounds.csv", ["COMPOUND_CODE", "COMPOUND_NAME", "MODALITY"], [list(c) for c in COMPOUNDS])
    write_csv(folder / "indications.csv", ["INDICATION_CODE", "INDICATION_NAME"], [list(i) for i in INDICATIONS])
    write_csv(folder / "sites.csv", ["SITE_ID", "SITE_NAME", "COUNTRY_CODE"], [list(s) for s in SITES])
    write_csv(folder / "studies.csv", ["STUDY_ID", "STUDY_TITLE", "PHASE", "STATUS", "COMPOUND_CODE", "INDICATION_CODE"],
              [[s["STUDY_ID"], s["STUDY_TITLE"], s["PHASE"], s["STATUS"], s["COMPOUND_CODE"], s["INDICATION_CODE"]]
               for s in records["studies"]])
    write_csv(folder / "study_sites.csv", ["STUDY_ID", "SITE_ID", "ENROLLED_SUBJECTS"],
              [[r["STUDY_ID"], r["SITE_ID"], r["ENROLLED_SUBJECTS"]] for r in records["study_sites"]])
