"""
source_catalog.py

Synthetic source catalog for the insurance domain pack: a carrier that writes personal and
commercial property and casualty lines and group dental benefits.

Two warehouses hold the data, which is the point of the pack. Policy administration,
underwriting, dental eligibility and finance sit in Snowflake. Claims sit in a Databricks
lakehouse under Unity Catalog, in bronze, silver and gold schemas. IDMC integration tasks
read from one platform and write to the other, so lineage questions cross the two.

Sources imitated:
    Snowflake INFORMATION_SCHEMA tables and columns, plus TAG_REFERENCES
    Databricks Unity Catalog information_schema tables and columns, plus column_tags
    Informatica IDMC catalog export: users, connections, ingestion jobs, mapping tasks,
        business terms, data quality rules and data products
    Policy and claims reference extract: lines of business, products, coverage types,
        policies, policy coverages, claims, work queues and triage rules
    Confluence glossary pages for claims, policy and underwriting, finance and actuarial,
        and dental benefits; one historical page version; data product pages; one
        archived notes page
    Steward adjudication log and ground truth term equivalence (scoring only)

Seeded defects that later stages must catch:
    Data product DP-06 Provider Network Adequacy has no steward
    Task T17 (reserve true-up writeback) writes claims_lakehouse.silver.claim_reserve back into
        claims_lakehouse.bronze.claim_center_extract, closing a lineage cycle
    Date of Loss and Loss Ratio carry conflicting current definitions across sources
    POLICY_DB.CURATED.POLICY and DENTAL_DB.CURATED.POLICY share a table name

The claim triage decision is computed here by fixed rules applied in priority order, so
every routed claim records both its work queue and the rule that sent it there.

EXPECTED INPUTS
    A random.Random instance seeded from configuration/pipeline_settings.yaml.

EXPECTED OUTPUTS
    Catalog constants, build_domain_records(), data_products() and write_reference_exports().

HOW TO RUN
    Imported by the insurance domain pack. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import random
from pathlib import Path

from knowledge_graph_library.domain_pack_contract import GlossaryPageSpecification
from knowledge_graph_library.domain_packs.source_catalog_helpers import (CONFIDENTIAL_TAG, PERSONAL_DATA_TAG, column,
                                                                         write_csv)

PEOPLE = [
    {"person_id": "P01", "full_name": "Grace Holloway", "email": "grace.holloway@example-insurer.com",
     "department": "Claims Data Governance", "confluence_account_id": "acc-101"},
    {"person_id": "P02", "full_name": "Marcus Delgado", "email": "marcus.delgado@example-insurer.com",
     "department": "Policy Administration Data", "confluence_account_id": "acc-102"},
    {"person_id": "P03", "full_name": "Nadia Rahman", "email": "nadia.rahman@example-insurer.com",
     "department": "Actuarial Analytics", "confluence_account_id": "acc-103"},
    {"person_id": "P04", "full_name": "Tomas Iversen", "email": "tomas.iversen@example-insurer.com",
     "department": "Underwriting Data", "confluence_account_id": "acc-104"},
    {"person_id": "P05", "full_name": "Keisha Brooks", "email": "keisha.brooks@example-insurer.com",
     "department": "Enterprise Data Architecture", "confluence_account_id": "acc-105"},
    {"person_id": "P06", "full_name": "Owen Fitzgerald", "email": "owen.fitzgerald@example-insurer.com",
     "department": "Finance Data", "confluence_account_id": "acc-106"},
    {"person_id": "P07", "full_name": "Selam Gebru", "email": "selam.gebru@example-insurer.com",
     "department": "Dental Benefits Data", "confluence_account_id": "acc-107"},
    {"person_id": "P08", "full_name": "Ravi Menon", "email": "ravi.menon@example-insurer.com",
     "department": "Claims Operations Data", "confluence_account_id": "acc-108"},
]

LINES_OF_BUSINESS = [
    ("PA", "Personal Auto"),
    ("HO", "Homeowners"),
    ("CP", "Commercial Property"),
    ("WC", "Workers Compensation"),
    ("CA", "Commercial Auto"),
    ("GD", "Group Dental"),
]

PRODUCTS = [
    ("PA-STD", "Personal Auto Standard", "PA"),
    ("PA-PREF", "Personal Auto Preferred", "PA"),
    ("HO-3", "Homeowners HO-3", "HO"),
    ("HO-6", "Condominium HO-6", "HO"),
    ("CP-BOP", "Businessowners Package", "CP"),
    ("WC-STD", "Workers Compensation Standard", "WC"),
    ("CA-FLEET", "Commercial Auto Fleet", "CA"),
    ("DEN-PPO", "Dental PPO Group", "GD"),
    ("DEN-HMO", "Dental HMO Group", "GD"),
]

COVERAGE_TYPES = [
    ("PA-BI", "Bodily injury liability", "PA", True),
    ("PA-COLL", "Collision", "PA", False),
    ("PA-COMP", "Comprehensive", "PA", False),
    ("HO-DWELL", "Dwelling", "HO", False),
    ("HO-PERS", "Personal property", "HO", False),
    ("HO-LIAB", "Personal liability", "HO", True),
    ("CP-BLDG", "Building", "CP", False),
    ("CP-LIAB", "General liability", "CP", True),
    ("WC-IND", "Indemnity", "WC", False),
    ("WC-MED", "Medical", "WC", False),
    ("CA-LIAB", "Auto liability", "CA", True),
    ("CA-PHYS", "Physical damage", "CA", False),
    ("GD-PREV", "Preventive services", "GD", False),
    ("GD-BASIC", "Basic restorative services", "GD", False),
    ("GD-MAJOR", "Major restorative services", "GD", False),
]

STATES = ["NC", "MA", "TX", "CA", "OH", "WA", "GA", "NY"]
POLICY_YEARS = [2023, 2024, 2025, 2026]
CLAIM_STATUSES = ["Closed", "Open", "Closed", "Reopened", "Denied", "Open", "Closed"]

WORK_QUEUES = [
    ("WQ-FAST", "Fast Track"),
    ("WQ-COMPLEX", "Complex Liability"),
    ("WQ-LARGE", "Large Loss"),
    ("WQ-SIU", "Special Investigations Unit"),
]

TRIAGE_RULES = [
    ("TR-01", "Late reported claim", "WQ-SIU", 1, "report_lag_days > 30"),
    ("TR-02", "High reserve claim", "WQ-LARGE", 2, "reserve_band = 'HIGH'"),
    ("TR-03", "Liability coverage claim", "WQ-COMPLEX", 3, "coverage_type is a liability coverage"),
    ("TR-04", "Default fast track", "WQ-FAST", 4, "no earlier rule matched"),
]

S = "snowflake"
D = "databricks_unity_catalog"


def table(database, schema, name, comment, columns, platform=S):
    return {"database": database, "schema": schema, "table": name, "comment": comment, "columns": columns,
            "platform": platform}


TABLE_SPECIFICATIONS = [
    # POLICY_DB on Snowflake
    table("POLICY_DB", "RAW", "PAS_POLICY_EXTRACT", "Daily extract of policy records from the policy administration system.",
          [column("POLICY_NUMBER", "VARCHAR", "Policy number as held in the policy administration system"),
           column("PRODUCT_CODE", "VARCHAR", "Product code"),
           column("POLICY_YEAR_TEXT", "VARCHAR", "Policy year as free text"),
           column("STATE_CODE", "VARCHAR", "Two letter state code"),
           column("INSURED_NAME", "VARCHAR", "Name of the insured", [PERSONAL_DATA_TAG]),
           column("INSURED_BIRTH_DATE", "DATE", "Birth date of the insured", [PERSONAL_DATA_TAG]),
           column("WRITTEN_PREMIUM", "NUMBER", "Written premium for the term"),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("POLICY_DB", "RAW", "PAS_COVERAGE_EXTRACT", "Daily extract of coverage records from the policy administration system.",
          [column("POLICY_NUMBER", "VARCHAR", "Policy number"),
           column("COVERAGE_CODE", "VARCHAR", "Coverage code"),
           column("LIMIT_AMOUNT", "NUMBER", "Coverage limit"),
           column("DEDUCTIBLE_AMOUNT", "NUMBER", "Deductible"),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("POLICY_DB", "RAW", "UW_SUBMISSION_EXTRACT", "Submission and decision extract from the underwriting workbench.",
          [column("SUBMISSION_ID", "VARCHAR", "Submission identifier"),
           column("POLICY_NUMBER", "VARCHAR", "Policy number once bound"),
           column("RISK_SCORE", "NUMBER", "Underwriting risk score"),
           column("UW_DECISION", "VARCHAR", "Underwriting decision"),
           column("UNDERWRITER_NAME", "VARCHAR", "Underwriter who made the decision", [PERSONAL_DATA_TAG]),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("POLICY_DB", "CURATED", "POLICY", "Conformed policy table for property and casualty lines.",
          [column("POLICY_ID", "VARCHAR", "Policy identifier", nullable="NO"),
           column("PRODUCT_CODE", "VARCHAR", "Product code"),
           column("POLICY_YEAR", "NUMBER", "Year the policy term begins"),
           column("STATE_CODE", "VARCHAR", "Two letter state code"),
           column("NAMED_INSURED_NAME", "VARCHAR", "Named insured", [PERSONAL_DATA_TAG]),
           column("NAMED_INSURED_BIRTH_DATE", "DATE", "Birth date of the named insured", [PERSONAL_DATA_TAG]),
           column("POLICY_STATUS", "VARCHAR", "Policy status")]),
    table("POLICY_DB", "CURATED", "COVERAGE", "Conformed policy coverage table.",
          [column("POLICY_ID", "VARCHAR", "Policy identifier"),
           column("COVERAGE_TYPE_CODE", "VARCHAR", "Coverage type code"),
           column("LIMIT_AMOUNT", "NUMBER", "Coverage limit"),
           column("DEDUCTIBLE_AMOUNT", "NUMBER", "Deductible")]),
    table("POLICY_DB", "CURATED", "UNDERWRITING_DECISION", "Conformed underwriting decisions with risk scores.",
          [column("SUBMISSION_ID", "VARCHAR", "Submission identifier", nullable="NO"),
           column("POLICY_ID", "VARCHAR", "Policy identifier"),
           column("RISK_SCORE", "NUMBER", "Underwriting risk score"),
           column("DECISION_CODE", "VARCHAR", "Decision code")]),
    table("POLICY_DB", "PRODUCT", "BOOK_OF_BUSINESS", "Output port of the Book of Business data product.",
          [column("PRODUCT_CODE", "VARCHAR", "Product code"),
           column("POLICY_YEAR", "NUMBER", "Policy year"),
           column("STATE_CODE", "VARCHAR", "Two letter state code"),
           column("POLICY_COUNT", "NUMBER", "Number of policies"),
           column("WRITTEN_PREMIUM", "NUMBER", "Written premium", [CONFIDENTIAL_TAG]),
           column("NAMED_INSURED_NAME", "VARCHAR", "Named insured, kept for the large account view", [PERSONAL_DATA_TAG])]),
    # DENTAL_DB on Snowflake
    table("DENTAL_DB", "RAW", "BENEFITS_ENROLLMENT_EXTRACT", "Enrollment extract from the benefits administration system.",
          [column("GROUP_NUMBER", "VARCHAR", "Employer group number"),
           column("SUBSCRIBER_ID", "VARCHAR", "Subscriber identifier"),
           column("MEMBER_ID", "VARCHAR", "Member identifier"),
           column("MEMBER_BIRTH_DATE", "DATE", "Member birth date", [PERSONAL_DATA_TAG]),
           column("RELATIONSHIP_CODE", "VARCHAR", "Relationship to the subscriber"),
           column("COVERAGE_START", "DATE", "Coverage start date"),
           column("COVERAGE_END", "DATE", "Coverage end date"),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("DENTAL_DB", "RAW", "GROUP_POLICY_EXTRACT", "Employer group policy extract from the benefits administration system.",
          [column("GROUP_NUMBER", "VARCHAR", "Employer group number"),
           column("EMPLOYER_NAME", "VARCHAR", "Employer name"),
           column("PLAN_CODE", "VARCHAR", "Dental plan code"),
           column("EFFECTIVE_DATE", "DATE", "Group policy effective date"),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("DENTAL_DB", "RAW", "PROVIDER_NETWORK_EXTRACT", "Provider directory extract with network participation.",
          [column("PROVIDER_NPI", "VARCHAR", "National provider identifier"),
           column("PROVIDER_NAME", "VARCHAR", "Provider name"),
           column("SPECIALTY", "VARCHAR", "Dental specialty"),
           column("NETWORK_CODE", "VARCHAR", "Network code"),
           column("COUNTY_CODE", "VARCHAR", "County code"),
           column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]),
    table("DENTAL_DB", "CURATED", "POLICY", "Conformed employer group dental policy table. Same table name as the P&C policy table.",
          [column("GROUP_POLICY_ID", "VARCHAR", "Group policy identifier", nullable="NO"),
           column("EMPLOYER_GROUP_NAME", "VARCHAR", "Employer group name"),
           column("PLAN_CODE", "VARCHAR", "Dental plan code"),
           column("EFFECTIVE_DATE", "DATE", "Effective date")]),
    table("DENTAL_DB", "CURATED", "MEMBER_ELIGIBILITY", "Conformed dental member eligibility spans.",
          [column("MEMBER_ID", "VARCHAR", "Member identifier", nullable="NO"),
           column("SUBSCRIBER_ID", "VARCHAR", "Subscriber identifier"),
           column("GROUP_POLICY_ID", "VARCHAR", "Group policy identifier"),
           column("MEMBER_BIRTH_DATE", "DATE", "Member birth date", [PERSONAL_DATA_TAG]),
           column("ELIGIBILITY_START_DATE", "DATE", "Eligibility start date"),
           column("ELIGIBILITY_END_DATE", "DATE", "Eligibility end date")]),
    table("DENTAL_DB", "CURATED", "PROVIDER", "Conformed dental provider table.",
          [column("PROVIDER_ID", "VARCHAR", "Provider identifier", nullable="NO"),
           column("PROVIDER_NAME", "VARCHAR", "Provider name"),
           column("SPECIALTY", "VARCHAR", "Dental specialty"),
           column("NETWORK_CODE", "VARCHAR", "Network code"),
           column("COUNTY_CODE", "VARCHAR", "County code")]),
    table("DENTAL_DB", "PRODUCT", "PROVIDER_NETWORK_ADEQUACY", "Output port of the Provider Network Adequacy data product.",
          [column("NETWORK_CODE", "VARCHAR", "Network code"),
           column("COUNTY_CODE", "VARCHAR", "County code"),
           column("SPECIALTY", "VARCHAR", "Dental specialty"),
           column("PROVIDER_COUNT", "NUMBER", "Providers in network"),
           column("MEMBER_COUNT", "NUMBER", "Members with eligibility")]),
    # FINANCE_DB on Snowflake
    table("FINANCE_DB", "CURATED", "EARNED_PREMIUM", "Earned premium by policy and accounting period.",
          [column("POLICY_ID", "VARCHAR", "Policy identifier"),
           column("ACCOUNTING_PERIOD", "VARCHAR", "Accounting period"),
           column("EARNED_PREMIUM_AMOUNT", "NUMBER", "Earned premium", [CONFIDENTIAL_TAG])]),
    table("FINANCE_DB", "PRODUCT", "LOSS_RATIO_BY_PRODUCT", "Output port of the Loss Ratio by Product data product.",
          [column("PRODUCT_CODE", "VARCHAR", "Product code"),
           column("ACCOUNTING_PERIOD", "VARCHAR", "Accounting period"),
           column("INCURRED_LOSS_AMOUNT", "NUMBER", "Incurred losses", [CONFIDENTIAL_TAG]),
           column("EARNED_PREMIUM_AMOUNT", "NUMBER", "Earned premium", [CONFIDENTIAL_TAG]),
           column("LOSS_RATIO", "NUMBER", "Loss ratio")]),
    # claims_lakehouse on Databricks Unity Catalog
    table("claims_lakehouse", "bronze", "claim_center_extract", "Raw claim records landed from the claim system.",
          [column("claim_number", "STRING", "Claim number as held in the claim system"),
           column("policy_number", "STRING", "Policy number"),
           column("loss_date_text", "STRING", "Date of loss as free text"),
           column("reported_date", "DATE", "Date reported"),
           column("claimant_name", "STRING", "Claimant name", [PERSONAL_DATA_TAG]),
           column("claim_status_text", "STRING", "Claim status as free text"),
           column("coverage_code", "STRING", "Coverage code"),
           column("load_ts", "TIMESTAMP", "Load timestamp")], D),
    table("claims_lakehouse", "bronze", "dental_claim_line_extract", "Raw dental claim lines from the dental adjudication system.",
          [column("claim_id", "STRING", "Dental claim identifier"),
           column("line_number", "INT", "Claim line number"),
           column("member_id", "STRING", "Member identifier"),
           column("provider_npi", "STRING", "Rendering provider NPI"),
           column("procedure_code", "STRING", "Dental procedure code"),
           column("tooth_number", "STRING", "Tooth number"),
           column("service_date", "DATE", "Date of service"),
           column("billed_amount", "DECIMAL(12,2)", "Billed amount"),
           column("load_ts", "TIMESTAMP", "Load timestamp")], D),
    table("claims_lakehouse", "silver", "claim_header", "Conformed claim header for property and casualty claims.",
          [column("claim_id", "STRING", "Claim identifier", nullable="NO"),
           column("policy_id", "STRING", "Policy identifier"),
           column("loss_date", "DATE", "Date of loss"),
           column("reported_date", "DATE", "Date reported"),
           column("claimant_name", "STRING", "Claimant name", [PERSONAL_DATA_TAG]),
           column("claim_status", "STRING", "Claim status"),
           column("coverage_type_code", "STRING", "Coverage type code"),
           column("line_of_business_code", "STRING", "Line of business code")], D),
    table("claims_lakehouse", "silver", "claim_payment", "Conformed claim payments.",
          [column("claim_id", "STRING", "Claim identifier"),
           column("payment_date", "DATE", "Payment date"),
           column("paid_amount", "DECIMAL(14,2)", "Amount paid")], D),
    table("claims_lakehouse", "silver", "claim_reserve", "Conformed case reserve history.",
          [column("claim_id", "STRING", "Claim identifier"),
           column("reserve_date", "DATE", "Reserve change date"),
           column("reserve_amount", "DECIMAL(14,2)", "Case reserve after the change")], D),
    table("claims_lakehouse", "silver", "dental_claim_line", "Conformed dental claim lines with allowed and paid amounts.",
          [column("claim_id", "STRING", "Dental claim identifier"),
           column("line_number", "INT", "Claim line number"),
           column("member_id", "STRING", "Member identifier"),
           column("provider_id", "STRING", "Provider identifier"),
           column("procedure_code", "STRING", "Dental procedure code"),
           column("tooth_number", "STRING", "Tooth number"),
           column("service_date", "DATE", "Date of service"),
           column("allowed_amount", "DECIMAL(12,2)", "Allowed amount"),
           column("paid_amount", "DECIMAL(12,2)", "Paid amount")], D),
    table("claims_lakehouse", "gold", "claims_experience", "Output port of the Claims Experience data product.",
          [column("line_of_business_code", "STRING", "Line of business code"),
           column("accident_year", "INT", "Accident year"),
           column("claim_count", "INT", "Number of claims"),
           column("paid_amount", "DECIMAL(16,2)", "Paid losses"),
           column("incurred_amount", "DECIMAL(16,2)", "Incurred losses", [CONFIDENTIAL_TAG])], D),
    table("claims_lakehouse", "gold", "claim_triage_queue", "Output port of the Claim Triage Queue data product.",
          [column("claim_id", "STRING", "Claim identifier"),
           column("work_queue_code", "STRING", "Work queue the claim was routed to"),
           column("triage_rule_id", "STRING", "Triage rule that routed the claim"),
           column("assigned_date", "DATE", "Date the claim entered the queue"),
           column("claimant_name", "STRING", "Claimant name", [PERSONAL_DATA_TAG])], D),
    table("claims_lakehouse", "gold", "dental_utilization", "Output port of the Dental Utilization data product.",
          [column("procedure_category", "STRING", "Procedure category"),
           column("service_year", "INT", "Year of service"),
           column("member_count", "INT", "Members with a claim line"),
           column("claim_line_count", "INT", "Claim lines"),
           column("paid_amount", "DECIMAL(16,2)", "Paid amount"),
           column("member_birth_date", "DATE", "Member birth date, kept for age banding", [PERSONAL_DATA_TAG])], D),
]

P = "POLICY_DB"
DN = "DENTAL_DB"
F = "FINANCE_DB"
L = "claims_lakehouse"

INGESTION_JOBS = [
    ("J01", "POLICY_ADMIN", f"{P}.RAW.PAS_POLICY_EXTRACT"),
    ("J02", "POLICY_ADMIN", f"{P}.RAW.PAS_COVERAGE_EXTRACT"),
    ("J03", "UNDERWRITING_WORKBENCH", f"{P}.RAW.UW_SUBMISSION_EXTRACT"),
    ("J04", "BENEFITS_ADMIN", f"{DN}.RAW.BENEFITS_ENROLLMENT_EXTRACT"),
    ("J05", "BENEFITS_ADMIN", f"{DN}.RAW.GROUP_POLICY_EXTRACT"),
    ("J06", "PROVIDER_DIRECTORY", f"{DN}.RAW.PROVIDER_NETWORK_EXTRACT"),
    ("J07", "CLAIM_SYSTEM", f"{L}.bronze.claim_center_extract"),
    ("J08", "DENTAL_ADJUDICATION", f"{L}.bronze.dental_claim_line_extract"),
]

MAPPING_TASKS = [
    {"task_id": "T01", "name": "Conform policies",
     "sources": [f"{P}.RAW.PAS_POLICY_EXTRACT"], "target": f"{P}.CURATED.POLICY",
     "column_mappings": [("PAS_POLICY_EXTRACT.POLICY_NUMBER", "POLICY_ID", "TRIM(POLICY_NUMBER)"),
                         ("PAS_POLICY_EXTRACT.POLICY_YEAR_TEXT", "POLICY_YEAR", "TO_NUMBER(POLICY_YEAR_TEXT)"),
                         ("PAS_POLICY_EXTRACT.INSURED_NAME", "NAMED_INSURED_NAME", "INITCAP(INSURED_NAME)")]},
    {"task_id": "T02", "name": "Conform policy coverages",
     "sources": [f"{P}.RAW.PAS_COVERAGE_EXTRACT", f"{P}.CURATED.POLICY"], "target": f"{P}.CURATED.COVERAGE",
     "column_mappings": [("PAS_COVERAGE_EXTRACT.COVERAGE_CODE", "COVERAGE_TYPE_CODE", "COVERAGE_CODE"),
                         ("PAS_COVERAGE_EXTRACT.LIMIT_AMOUNT", "LIMIT_AMOUNT", "LIMIT_AMOUNT")]},
    {"task_id": "T03", "name": "Conform underwriting decisions",
     "sources": [f"{P}.RAW.UW_SUBMISSION_EXTRACT", f"{P}.CURATED.POLICY"], "target": f"{P}.CURATED.UNDERWRITING_DECISION",
     "column_mappings": [("UW_SUBMISSION_EXTRACT.RISK_SCORE", "RISK_SCORE", "RISK_SCORE"),
                         ("UW_SUBMISSION_EXTRACT.UW_DECISION", "DECISION_CODE", "DECODE_DECISION(UW_DECISION)")]},
    {"task_id": "T04", "name": "Publish book of business",
     "sources": [f"{P}.CURATED.POLICY", f"{P}.CURATED.COVERAGE"], "target": f"{P}.PRODUCT.BOOK_OF_BUSINESS",
     "column_mappings": [("POLICY.POLICY_YEAR", "POLICY_YEAR", "POLICY_YEAR"),
                         ("POLICY.NAMED_INSURED_NAME", "NAMED_INSURED_NAME", "NAMED_INSURED_NAME")]},
    {"task_id": "T05", "name": "Conform claim headers from the claim system and the policy table",
     "sources": [f"{L}.bronze.claim_center_extract", f"{P}.CURATED.POLICY"], "target": f"{L}.silver.claim_header",
     "column_mappings": [("claim_center_extract.claim_number", "claim_id", "upper(claim_number)"),
                         ("claim_center_extract.loss_date_text", "loss_date", "to_date(loss_date_text)"),
                         ("POLICY.POLICY_ID", "policy_id", "POLICY_ID")]},
    {"task_id": "T06", "name": "Conform claim payments",
     "sources": [f"{L}.bronze.claim_center_extract"], "target": f"{L}.silver.claim_payment",
     "column_mappings": [("claim_center_extract.claim_number", "claim_id", "upper(claim_number)")]},
    {"task_id": "T07", "name": "Conform case reserves",
     "sources": [f"{L}.bronze.claim_center_extract"], "target": f"{L}.silver.claim_reserve",
     "column_mappings": [("claim_center_extract.claim_number", "claim_id", "upper(claim_number)")]},
    {"task_id": "T08", "name": "Publish claims experience",
     "sources": [f"{L}.silver.claim_header", f"{L}.silver.claim_payment", f"{L}.silver.claim_reserve"],
     "target": f"{L}.gold.claims_experience",
     "column_mappings": [("claim_payment.paid_amount", "paid_amount", "sum(paid_amount)"),
                         ("claim_reserve.reserve_amount", "incurred_amount", "sum(paid_amount) + last(reserve_amount)")]},
    {"task_id": "T09", "name": "Route open claims to triage work queues",
     "sources": [f"{L}.silver.claim_header", f"{L}.silver.claim_reserve", f"{P}.CURATED.UNDERWRITING_DECISION"],
     "target": f"{L}.gold.claim_triage_queue",
     "column_mappings": [("claim_header.claimant_name", "claimant_name", "claimant_name")]},
    {"task_id": "T10", "name": "Conform dental group policies",
     "sources": [f"{DN}.RAW.GROUP_POLICY_EXTRACT"], "target": f"{DN}.CURATED.POLICY",
     "column_mappings": [("GROUP_POLICY_EXTRACT.GROUP_NUMBER", "GROUP_POLICY_ID", "GROUP_NUMBER")]},
    {"task_id": "T11", "name": "Conform dental member eligibility",
     "sources": [f"{DN}.RAW.BENEFITS_ENROLLMENT_EXTRACT", f"{DN}.CURATED.POLICY"], "target": f"{DN}.CURATED.MEMBER_ELIGIBILITY",
     "column_mappings": [("BENEFITS_ENROLLMENT_EXTRACT.MEMBER_ID", "MEMBER_ID", "MEMBER_ID"),
                         ("BENEFITS_ENROLLMENT_EXTRACT.SUBSCRIBER_ID", "SUBSCRIBER_ID", "SUBSCRIBER_ID"),
                         ("BENEFITS_ENROLLMENT_EXTRACT.MEMBER_BIRTH_DATE", "MEMBER_BIRTH_DATE", "MEMBER_BIRTH_DATE")]},
    {"task_id": "T12", "name": "Conform dental providers",
     "sources": [f"{DN}.RAW.PROVIDER_NETWORK_EXTRACT"], "target": f"{DN}.CURATED.PROVIDER",
     "column_mappings": [("PROVIDER_NETWORK_EXTRACT.PROVIDER_NPI", "PROVIDER_ID", "PROVIDER_NPI")]},
    {"task_id": "T13", "name": "Conform dental claim lines with eligibility and providers",
     "sources": [f"{L}.bronze.dental_claim_line_extract", f"{DN}.CURATED.MEMBER_ELIGIBILITY", f"{DN}.CURATED.PROVIDER"],
     "target": f"{L}.silver.dental_claim_line",
     "column_mappings": [("dental_claim_line_extract.procedure_code", "procedure_code", "upper(procedure_code)"),
                         ("dental_claim_line_extract.member_id", "member_id", "member_id")]},
    {"task_id": "T14", "name": "Publish dental utilization",
     "sources": [f"{L}.silver.dental_claim_line", f"{DN}.CURATED.MEMBER_ELIGIBILITY"], "target": f"{L}.gold.dental_utilization",
     "column_mappings": [("MEMBER_ELIGIBILITY.MEMBER_BIRTH_DATE", "member_birth_date", "MEMBER_BIRTH_DATE")]},
    {"task_id": "T15", "name": "Publish provider network adequacy",
     "sources": [f"{DN}.CURATED.PROVIDER", f"{DN}.CURATED.MEMBER_ELIGIBILITY"], "target": f"{DN}.PRODUCT.PROVIDER_NETWORK_ADEQUACY",
     "column_mappings": [("PROVIDER.PROVIDER_ID", "PROVIDER_COUNT", "COUNT(DISTINCT PROVIDER_ID)")]},
    {"task_id": "T16", "name": "Compute earned premium",
     "sources": [f"{P}.CURATED.POLICY", f"{P}.CURATED.COVERAGE"], "target": f"{F}.CURATED.EARNED_PREMIUM",
     "column_mappings": [("POLICY.POLICY_ID", "POLICY_ID", "POLICY_ID")]},
    {"task_id": "T17", "name": "Reserve true-up writeback",
     "sources": [f"{L}.silver.claim_reserve"], "target": f"{L}.bronze.claim_center_extract",
     "column_mappings": [("claim_reserve.claim_id", "claim_number", "claim_id")]},
    {"task_id": "T18", "name": "Publish loss ratio by product",
     "sources": [f"{F}.CURATED.EARNED_PREMIUM", f"{L}.gold.claims_experience", f"{L}.silver.dental_claim_line"],
     "target": f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT",
     "column_mappings": [("EARNED_PREMIUM.EARNED_PREMIUM_AMOUNT", "EARNED_PREMIUM_AMOUNT", "SUM(EARNED_PREMIUM_AMOUNT)"),
                         ("claims_experience.incurred_amount", "INCURRED_LOSS_AMOUNT", "SUM(incurred_amount)")]},
]

BUSINESS_TERMS = [
    ("BT-101", "Policy Number", "Policy",
     "Identifier the policy administration system assigns to a policy contract.",
     [f"{P}.CURATED.POLICY.POLICY_ID", f"{P}.RAW.PAS_POLICY_EXTRACT.POLICY_NUMBER", f"{L}.silver.claim_header.policy_id"]),
    ("BT-102", "Named Insured", "Policy",
     "Person or organization named in the policy declarations as the insured.",
     [f"{P}.CURATED.POLICY.NAMED_INSURED_NAME", f"{P}.PRODUCT.BOOK_OF_BUSINESS.NAMED_INSURED_NAME"]),
    ("BT-103", "Policy Year", "Policy",
     "Calendar year in which the policy term begins.",
     [f"{P}.CURATED.POLICY.POLICY_YEAR", f"{P}.PRODUCT.BOOK_OF_BUSINESS.POLICY_YEAR"]),
    ("BT-104", "Claim Number", "Claims",
     "Identifier the claim system assigns to a reported claim.",
     [f"{L}.silver.claim_header.claim_id", f"{L}.bronze.claim_center_extract.claim_number",
      f"{L}.gold.claim_triage_queue.claim_id"]),
    ("BT-105", "Date of Loss", "Claims",
     "Date on which the insured event occurred.",
     [f"{L}.silver.claim_header.loss_date"]),
    ("BT-106", "Incurred Loss", "Finance",
     "Paid losses plus case reserves for claims, as of an evaluation date.",
     [f"{L}.gold.claims_experience.incurred_amount", f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT.INCURRED_LOSS_AMOUNT"]),
    ("BT-107", "Loss Ratio", "Finance",
     "Incurred losses divided by earned premium for the same period.",
     [f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT.LOSS_RATIO"]),
    ("BT-108", "Earned Premium", "Finance",
     "Portion of written premium that corresponds to the expired part of the policy term.",
     [f"{F}.CURATED.EARNED_PREMIUM.EARNED_PREMIUM_AMOUNT", f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT.EARNED_PREMIUM_AMOUNT"]),
    ("BT-109", "Case Reserve", "Claims",
     "Amount set aside by the adjuster for the expected future payments on one claim.",
     [f"{L}.silver.claim_reserve.reserve_amount"]),
    ("BT-110", "Subscriber", "Dental",
     "Employee or individual who holds the dental plan enrollment and under whom dependents are covered.",
     [f"{DN}.CURATED.MEMBER_ELIGIBILITY.SUBSCRIBER_ID"]),
    ("BT-111", "Member", "Dental",
     "Any person covered under a dental plan, including the subscriber and enrolled dependents.",
     [f"{DN}.CURATED.MEMBER_ELIGIBILITY.MEMBER_ID", f"{L}.silver.dental_claim_line.member_id"]),
    ("BT-112", "Procedure Code", "Dental",
     "Code that identifies the dental procedure performed on a claim line.",
     [f"{L}.silver.dental_claim_line.procedure_code"]),
    ("BT-113", "Work Queue", "Claims",
     "Claims handling queue to which a triage rule routes an open claim.",
     [f"{L}.gold.claim_triage_queue.work_queue_code"]),
    ("BT-114", "Member Count", "Dental",
     "Number of distinct members with eligibility in a period.",
     [f"{DN}.PRODUCT.PROVIDER_NETWORK_ADEQUACY.MEMBER_COUNT", f"{L}.gold.dental_utilization.member_count"]),
]

DATA_QUALITY_RULES = [
    ("DQ-101", "Policy identifier is never null", "completeness", "POLICY_ID IS NOT NULL",
     [f"{P}.CURATED.POLICY.POLICY_ID"]),
    ("DQ-102", "Policy year within plausible range", "validity", "POLICY_YEAR BETWEEN 1990 AND 2100",
     [f"{P}.CURATED.POLICY.POLICY_YEAR"]),
    ("DQ-103", "Loss date on or before reported date", "consistency", "loss_date <= reported_date",
     [f"{L}.silver.claim_header.loss_date", f"{L}.silver.claim_header.reported_date"]),
    ("DQ-104", "Paid amount is non negative", "validity", "paid_amount >= 0",
     [f"{L}.silver.claim_payment.paid_amount"]),
    ("DQ-105", "Reserve amount is non negative", "validity", "reserve_amount >= 0",
     [f"{L}.silver.claim_reserve.reserve_amount"]),
    ("DQ-106", "Claim identifier is unique", "uniqueness", "count(*) = count(DISTINCT claim_id)",
     [f"{L}.silver.claim_header.claim_id"]),
    ("DQ-107", "Eligibility ends after it starts", "consistency", "ELIGIBILITY_END_DATE >= ELIGIBILITY_START_DATE",
     [f"{DN}.CURATED.MEMBER_ELIGIBILITY.ELIGIBILITY_START_DATE", f"{DN}.CURATED.MEMBER_ELIGIBILITY.ELIGIBILITY_END_DATE"]),
    ("DQ-108", "Procedure code is a D followed by four digits", "validity", "procedure_code RLIKE '^D[0-9]{4}$'",
     [f"{L}.silver.dental_claim_line.procedure_code"]),
    ("DQ-109", "Earned premium is non negative", "accuracy", "EARNED_PREMIUM_AMOUNT >= 0",
     [f"{F}.CURATED.EARNED_PREMIUM.EARNED_PREMIUM_AMOUNT"]),
    ("DQ-110", "Claim header loaded within one day of report", "timeliness", "datediff(load_date, reported_date) <= 1",
     [f"{L}.silver.claim_header.reported_date"]),
]

CLAIMS_GLOSSARY_CURRENT = [
    ("Claim ID", "Identifier the claim system assigns to a reported claim.",
     "Claim Number", "acc-101", f"{L}.silver.claim_header.claim_id"),
    ("Loss Date", "Date on which the insured event occurred.",
     "Date of Loss; Accident Date", "acc-101", f"{L}.silver.claim_header.loss_date"),
    ("Case Reserve", "Amount set aside by the adjuster for the expected future payments on one claim.",
     "Reserve", "acc-101", f"{L}.silver.claim_reserve.reserve_amount"),
    ("Work Queue", "Claims handling queue to which a triage rule routes an open claim.",
     "Triage Queue", "acc-108", f"{L}.gold.claim_triage_queue.work_queue_code"),
    ("Claimant", "Person who presents a claim for payment under a policy.",
     "", "acc-101", f"{L}.silver.claim_header.claimant_name"),
]
CLAIMS_GLOSSARY_HISTORICAL = [
    ("Claim ID", "Identifier of a claim in the legacy claim system.", "", "acc-101", ""),
    ("Case Reserve", "Total reserve on a claim including expense reserves.", "", "acc-101", ""),
]
POLICY_GLOSSARY_CURRENT = [
    ("Policy ID", "Identifier the policy administration system assigns to a policy contract.",
     "Policy Number", "acc-102", f"{P}.CURATED.POLICY.POLICY_ID"),
    ("Named Insured", "Person or organization named in the policy declarations as the insured.",
     "Policyholder; Insured Name", "acc-102", f"{P}.CURATED.POLICY.NAMED_INSURED_NAME"),
    ("Policy Year", "Calendar year in which the policy term begins.",
     "Underwriting Year", "acc-102", f"{P}.CURATED.POLICY.POLICY_YEAR"),
    ("Risk Score", "Underwriting score from 0 to 100 that summarizes the risk of a submission.",
     "", "acc-104", f"{P}.CURATED.UNDERWRITING_DECISION.RISK_SCORE"),
]
FINANCE_GLOSSARY_CURRENT = [
    ("Loss Ratio", "Incurred losses plus loss adjustment expense divided by earned premium.",
     "", "acc-103", f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT.LOSS_RATIO"),
    ("Date of Loss", "Date the claim was first reported to the insurer, used to assign claims to a report year.",
     "", "acc-103", ""),
    ("Earned Premium", "Portion of written premium that corresponds to the expired part of the policy term.",
     "", "acc-106", f"{F}.CURATED.EARNED_PREMIUM.EARNED_PREMIUM_AMOUNT"),
    ("Incurred Losses", "Paid losses plus case reserves for claims, as of an evaluation date.",
     "", "acc-103", f"{L}.gold.claims_experience.incurred_amount"),
]
DENTAL_GLOSSARY_CURRENT = [
    ("Subscriber", "Employee or individual who holds the dental plan enrollment and under whom dependents are covered.",
     "Primary Enrollee", "acc-107", f"{DN}.CURATED.MEMBER_ELIGIBILITY.SUBSCRIBER_ID"),
    ("Member", "Any person covered under a dental plan, including the subscriber and enrolled dependents.",
     "Covered Person", "acc-107", f"{DN}.CURATED.MEMBER_ELIGIBILITY.MEMBER_ID"),
    ("CDT Procedure Code", "Code that identifies the dental procedure performed on a claim line.",
     "Procedure Code", "acc-107", f"{L}.silver.dental_claim_line.procedure_code"),
]

GLOSSARY_PAGES = [
    GlossaryPageSpecification(3001, 4, "current", "Claims Data Glossary", "Claims", "2026-11-12T15:20:00Z",
                              "acc-101", tuple(CLAIMS_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(3001, 3, "historical", "Claims Data Glossary", "Claims", "2024-08-02T10:05:00Z",
                              "acc-101", tuple(CLAIMS_GLOSSARY_HISTORICAL)),
    GlossaryPageSpecification(3002, 2, "current", "Policy and Underwriting Glossary", "Policy", "2026-10-03T09:40:00Z",
                              "acc-102", tuple(POLICY_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(3003, 1, "current", "Finance and Actuarial Glossary", "Finance", "2026-09-22T13:15:00Z",
                              "acc-103", tuple(FINANCE_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(3004, 1, "current", "Dental Benefits Glossary", "Dental", "2026-11-28T11:00:00Z",
                              "acc-107", tuple(DENTAL_GLOSSARY_CURRENT)),
]

NOTES_PAGE = {"page_id": 3999, "version": 5, "status": "archived", "title": "Legacy Claims Warehouse Notes",
              "last_modified": "2021-04-15T12:00:00Z",
              "body": ("<h1>Legacy Claims Warehouse Notes</h1><p>The CLAIMS_DW.FACT_CLAIM table held one row per "
                       "claim and reserve change until the lakehouse migration. Loss ratios were computed in a "
                       "spreadsheet from CLAIMS_DW.AGG_LOSS. The warehouse was retired after the claims lakehouse "
                       "went live.</p>")}

GROUND_TRUTH_TERM_GROUPS = {
    "policy-number": ["idmc:BT-101", "confluence:3002:Policy ID"],
    "named-insured": ["idmc:BT-102", "confluence:3002:Named Insured"],
    "policy-year": ["idmc:BT-103", "confluence:3002:Policy Year"],
    "claim-number": ["idmc:BT-104", "confluence:3001:Claim ID", "confluence:3001v3:Claim ID"],
    "date-of-loss": ["idmc:BT-105", "confluence:3001:Loss Date", "confluence:3003:Date of Loss"],
    "incurred-loss": ["idmc:BT-106", "confluence:3003:Incurred Losses"],
    "loss-ratio": ["idmc:BT-107", "confluence:3003:Loss Ratio"],
    "earned-premium": ["idmc:BT-108", "confluence:3003:Earned Premium"],
    "case-reserve": ["idmc:BT-109", "confluence:3001:Case Reserve", "confluence:3001v3:Case Reserve"],
    "subscriber": ["idmc:BT-110", "confluence:3004:Subscriber"],
    "member": ["idmc:BT-111", "confluence:3004:Member"],
    "procedure-code": ["idmc:BT-112", "confluence:3004:CDT Procedure Code"],
    "work-queue": ["idmc:BT-113", "confluence:3001:Work Queue"],
    "member-count": ["idmc:BT-114"],
    "claimant": ["confluence:3001:Claimant"],
    "risk-score": ["confluence:3002:Risk Score"],
}

STEWARD_ADJUDICATIONS = [
    ("Incurred Losses", "Incurred Loss", "accept", "P03",
     "Same measure. The actuarial page uses the plural form."),
    ("Member", "Member Count", "reject", "P07",
     "A covered person and a count of covered people are different concepts."),
]

CONNECTIONS = [
    {"connection_name": "SNOWFLAKE_PROD", "system": "SNOWFLAKE", "description": "Enterprise Snowflake account"},
    {"connection_name": "DATABRICKS_CLAIMS", "system": "DATABRICKS",
     "description": "Databricks workspace holding the claims lakehouse under Unity Catalog"},
    {"connection_name": "POLICY_ADMIN_PROD", "system": "POLICY_ADMIN", "description": "Policy administration system"},
    {"connection_name": "UW_WORKBENCH_PROD", "system": "UNDERWRITING_WORKBENCH", "description": "Underwriting workbench"},
    {"connection_name": "CLAIM_SYSTEM_PROD", "system": "CLAIM_SYSTEM", "description": "Property and casualty claim system"},
    {"connection_name": "BENEFITS_ADMIN_PROD", "system": "BENEFITS_ADMIN", "description": "Dental benefits administration"},
    {"connection_name": "DENTAL_ADJUDICATION_PROD", "system": "DENTAL_ADJUDICATION", "description": "Dental claims adjudication"},
    {"connection_name": "PROVIDER_DIRECTORY_PROD", "system": "PROVIDER_DIRECTORY", "description": "Provider directory"},
]

LIABILITY_COVERAGES = {code for code, _, _, liability in COVERAGE_TYPES if liability}
LINE_OF_PRODUCT = {code: line for code, _, line in PRODUCTS}


def triage(claim: dict) -> tuple[str, str]:
    """Apply the triage rules in priority order. Only open or reopened property and casualty claims are routed."""
    if claim["CLAIM_STATUS"] not in ("Open", "Reopened") or claim["LOB_CODE"] == "GD":
        return "", ""
    if claim["REPORT_LAG_DAYS"] > 30:
        return "WQ-SIU", "TR-01"
    if claim["RESERVE_BAND"] == "HIGH":
        return "WQ-LARGE", "TR-02"
    if claim["COVERAGE_TYPE_CODE"] in LIABILITY_COVERAGES:
        return "WQ-COMPLEX", "TR-03"
    return "WQ-FAST", "TR-04"


def build_domain_records(rng: random.Random) -> dict:
    coverage_by_line = {}
    for code, _, line, _ in COVERAGE_TYPES:
        coverage_by_line.setdefault(line, []).append(code)
    policies, policy_coverages, claims = [], [], []
    policy_number, claim_number = 100001, 200001
    for product_code, _, line in PRODUCTS:
        years = [2026] if product_code == "CA-FLEET" else POLICY_YEARS
        for year in years:
            for _ in range(rng.randint(1, 3)):
                status = ("In Force" if year >= 2025 else rng.choice(["Expired", "Cancelled"])
                          if year == 2023 else rng.choice(["Expired", "Pending Renewal"]))
                policy = {"POLICY_ID": f"POL-{policy_number}", "PRODUCT_CODE": product_code, "POLICY_YEAR": year,
                          "STATE_CODE": rng.choice(STATES), "POLICY_STATUS": status}
                policies.append(policy)
                policy_number += 1
                for coverage_code in rng.sample(coverage_by_line[line], 2):
                    policy_coverages.append({"POLICY_ID": policy["POLICY_ID"], "COVERAGE_TYPE_CODE": coverage_code,
                                             "LIMIT_AMOUNT": rng.choice([2500, 50000, 100000, 300000, 1000000]),
                                             "DEDUCTIBLE_AMOUNT": rng.choice([0, 250, 500, 1000])})
                if product_code == "CA-FLEET":
                    continue
                for _ in range(rng.randint(0, 1)):
                    claim = {"CLAIM_ID": f"CLM-{claim_number}", "POLICY_ID": policy["POLICY_ID"],
                             "COVERAGE_TYPE_CODE": rng.choice(coverage_by_line[line]), "LOB_CODE": line,
                             "ACCIDENT_YEAR": min(year + rng.randint(0, 1), 2026),
                             "CLAIM_STATUS": rng.choice(CLAIM_STATUSES),
                             "REPORT_LAG_DAYS": rng.choice([1, 2, 3, 5, 8, 12, 20, 45, 60]),
                             "RESERVE_BAND": rng.choice(["LOW", "LOW", "MEDIUM", "HIGH"])}
                    claim["WORK_QUEUE_CODE"], claim["TRIAGE_RULE_ID"] = triage(claim)
                    claims.append(claim)
                    claim_number += 1
    return {"policies": policies, "policy_coverages": policy_coverages, "claims": claims}


def data_products(records: dict) -> list[dict]:
    claims = records["claims"]
    property_casualty = [c["CLAIM_ID"] for c in claims if c["LOB_CODE"] != "GD"]
    routed = [c["CLAIM_ID"] for c in claims if c["WORK_QUEUE_CODE"]]
    dental = [c["CLAIM_ID"] for c in claims if c["LOB_CODE"] == "GD"]
    not_denied = [c["CLAIM_ID"] for c in claims if c["CLAIM_STATUS"] != "Denied"]
    return [
        {"data_product_id": "DP-01", "name": "Book of Business", "steward_email": "marcus.delgado@example-insurer.com",
         "output_tables": [f"{P}.PRODUCT.BOOK_OF_BUSINESS"], "covered_claim_ids": [],
         "description": "Policy counts and written premium by product, policy year and state."},
        {"data_product_id": "DP-02", "name": "Claims Experience", "steward_email": "grace.holloway@example-insurer.com",
         "output_tables": [f"{L}.gold.claims_experience"], "covered_claim_ids": property_casualty,
         "description": "Claim counts, paid and incurred losses by line of business and accident year."},
        {"data_product_id": "DP-03", "name": "Claim Triage Queue", "steward_email": "ravi.menon@example-insurer.com",
         "output_tables": [f"{L}.gold.claim_triage_queue"], "covered_claim_ids": routed,
         "description": "Open property and casualty claims with the work queue and triage rule that routed them."},
        {"data_product_id": "DP-04", "name": "Dental Utilization", "steward_email": "selam.gebru@example-insurer.com",
         "output_tables": [f"{L}.gold.dental_utilization"], "covered_claim_ids": dental,
         "description": "Dental claim lines, members and paid amounts by procedure category and service year."},
        {"data_product_id": "DP-05", "name": "Loss Ratio by Product", "steward_email": "owen.fitzgerald@example-insurer.com",
         "output_tables": [f"{F}.PRODUCT.LOSS_RATIO_BY_PRODUCT"], "covered_claim_ids": not_denied,
         "description": "Incurred losses, earned premium and loss ratio by product and accounting period."},
        {"data_product_id": "DP-06", "name": "Provider Network Adequacy", "steward_email": "",
         "output_tables": [f"{DN}.PRODUCT.PROVIDER_NETWORK_ADEQUACY"], "covered_claim_ids": [],
         "description": "Dental providers and members by network, county and specialty."},
    ]


def write_reference_exports(folder: Path, records: dict) -> None:
    write_csv(folder / "lines_of_business.csv", ["LOB_CODE", "LOB_NAME"], [list(r) for r in LINES_OF_BUSINESS])
    write_csv(folder / "products.csv", ["PRODUCT_CODE", "PRODUCT_NAME", "LOB_CODE"], [list(r) for r in PRODUCTS])
    write_csv(folder / "coverage_types.csv", ["COVERAGE_TYPE_CODE", "COVERAGE_TYPE_NAME", "LOB_CODE"],
              [[c, n, line] for c, n, line, _ in COVERAGE_TYPES])
    write_csv(folder / "policies.csv", ["POLICY_ID", "PRODUCT_CODE", "POLICY_YEAR", "STATE_CODE", "POLICY_STATUS"],
              [[p["POLICY_ID"], p["PRODUCT_CODE"], p["POLICY_YEAR"], p["STATE_CODE"], p["POLICY_STATUS"]]
               for p in records["policies"]])
    write_csv(folder / "policy_coverages.csv", ["POLICY_ID", "COVERAGE_TYPE_CODE", "LIMIT_AMOUNT", "DEDUCTIBLE_AMOUNT"],
              [[c["POLICY_ID"], c["COVERAGE_TYPE_CODE"], c["LIMIT_AMOUNT"], c["DEDUCTIBLE_AMOUNT"]]
               for c in records["policy_coverages"]])
    claim_columns = ["CLAIM_ID", "POLICY_ID", "COVERAGE_TYPE_CODE", "LOB_CODE", "ACCIDENT_YEAR", "CLAIM_STATUS",
                     "REPORT_LAG_DAYS", "RESERVE_BAND", "WORK_QUEUE_CODE", "TRIAGE_RULE_ID"]
    write_csv(folder / "claims.csv", claim_columns, [[c[k] for k in claim_columns] for c in records["claims"]])
    write_csv(folder / "work_queues.csv", ["WORK_QUEUE_CODE", "WORK_QUEUE_NAME"], [list(r) for r in WORK_QUEUES])
    write_csv(folder / "triage_rules.csv", ["TRIAGE_RULE_ID", "RULE_NAME", "WORK_QUEUE_CODE", "PRIORITY", "EXPRESSION"],
              [list(r) for r in TRIAGE_RULES])
