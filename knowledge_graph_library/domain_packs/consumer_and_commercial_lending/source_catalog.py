"""
source_catalog.py

Synthetic source catalog for the lending domain pack: a bank that originates, services and
manages the credit risk of consumer and commercial loans. Everything sits in one Snowflake
account (origination, servicing and risk databases), described in IDMC and Confluence, with
a loan servicing reference extract of the domain entities.

Sources imitated:
    Snowflake INFORMATION_SCHEMA tables and columns, plus TAG_REFERENCES
    Informatica IDMC catalog export: users, connections, ingestion jobs, mapping tasks,
        business terms, data quality rules and data products
    Loan servicing reference extract: portfolios, loan products, applications, loans, risk
        grades and delinquency statuses
    Confluence glossary pages for origination, servicing and collections, credit risk and
        finance; one historical page version; data product pages; one archived notes page
    Steward adjudication log and ground truth term equivalence (scoring only)

Seeded defects that later stages must catch:
    Data product DP-05 Portfolio Risk Summary has no steward
    Task T13 (charge-off reversal writeback) writes RISK_DB.CURATED.CHARGE_OFF back into
        SERVICING_DB.CURATED.LOAN, closing a lineage cycle
    Days Past Due and Origination Date carry conflicting current definitions across sources
    ORIGINATION_DB.CURATED.LOAN and SERVICING_DB.CURATED.LOAN share a table name

EXPECTED INPUTS
    A random.Random instance seeded from configuration/pipeline_settings.yaml.

EXPECTED OUTPUTS
    Catalog constants, build_domain_records(), data_products() and write_reference_exports().

HOW TO RUN
    Imported by the lending domain pack. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import random
from pathlib import Path

from knowledge_graph_library.domain_pack_contract import GlossaryPageSpecification
from knowledge_graph_library.domain_packs.source_catalog_helpers import (CONFIDENTIAL_TAG, PERSONAL_DATA_TAG, column,
                                                                         write_csv)

PEOPLE = [
    {"person_id": "P01", "full_name": "Hannah Whitaker", "email": "hannah.whitaker@example-bank.com",
     "department": "Origination Data", "confluence_account_id": "acc-201"},
    {"person_id": "P02", "full_name": "Daniel Osei", "email": "daniel.osei@example-bank.com",
     "department": "Servicing Data", "confluence_account_id": "acc-202"},
    {"person_id": "P03", "full_name": "Priyanka Shah", "email": "priyanka.shah@example-bank.com",
     "department": "Credit Risk Analytics", "confluence_account_id": "acc-203"},
    {"person_id": "P04", "full_name": "Michael Brennan", "email": "michael.brennan@example-bank.com",
     "department": "Finance and Allowance", "confluence_account_id": "acc-204"},
    {"person_id": "P05", "full_name": "Lucia Moreno", "email": "lucia.moreno@example-bank.com",
     "department": "Collections Operations", "confluence_account_id": "acc-205"},
    {"person_id": "P06", "full_name": "Ethan Park", "email": "ethan.park@example-bank.com",
     "department": "Enterprise Data Architecture", "confluence_account_id": "acc-206"},
]

PORTFOLIOS = [
    ("RES", "Residential Mortgage"),
    ("AUTO", "Auto Loans"),
    ("CRE", "Commercial Real Estate"),
    ("SBL", "Small Business Lending"),
    ("STU", "Student Lending"),
]

LOAN_PRODUCTS = [
    ("MTG-30", "30 Year Fixed Mortgage", "RES", 360),
    ("MTG-ARM", "Adjustable Rate Mortgage", "RES", 360),
    ("AUTO-NEW", "New Auto Loan", "AUTO", 72),
    ("AUTO-USED", "Used Auto Loan", "AUTO", 60),
    ("CRE-TERM", "Commercial Real Estate Term Loan", "CRE", 120),
    ("SBL-TERM", "Small Business Term Loan", "SBL", 84),
    ("SBL-LOC", "Small Business Line of Credit", "SBL", 36),
    ("STU-REFI", "Student Loan Refinance", "STU", 120),
]

RISK_GRADES = [
    ("A", "Grade A", "0.005"), ("B", "Grade B", "0.015"), ("C", "Grade C", "0.040"),
    ("D", "Grade D", "0.100"), ("E", "Grade E", "1.000"),
]

DELINQUENCY_STATUSES = [
    ("PERF", "Performing", 0), ("DPD30", "30 Days Past Due", 30), ("DPD60", "60 Days Past Due", 60),
    ("DPD90", "90 Days Past Due", 90), ("CO", "Charged Off", 180),
]

ORIGINATION_YEARS = [2023, 2024, 2025, 2026]
PRINCIPAL_BY_PORTFOLIO = {"RES": [250000, 320000, 410000, 515000], "AUTO": [18000, 26000, 34000, 41000],
                          "CRE": [1200000, 2500000, 4800000], "SBL": [75000, 150000, 300000],
                          "STU": [40000, 65000]}

O = "ORIGINATION_DB"
SV = "SERVICING_DB"
R = "RISK_DB"

TABLE_SPECIFICATIONS = [
    {"database": O, "schema": "RAW", "table": "LOS_APPLICATION_EXTRACT",
     "comment": "Daily extract of credit applications from the loan origination system.",
     "columns": [column("APPLICATION_ID", "VARCHAR", "Application identifier"),
                 column("PRODUCT_CODE", "VARCHAR", "Loan product code"),
                 column("APPLICANT_NAME", "VARCHAR", "Applicant name", [PERSONAL_DATA_TAG]),
                 column("APPLICANT_TAX_ID", "VARCHAR", "Applicant tax identifier", [PERSONAL_DATA_TAG]),
                 column("REQUESTED_AMOUNT", "NUMBER", "Requested amount"),
                 column("DECISION_TEXT", "VARCHAR", "Underwriting decision as free text"),
                 column("SUBMITTED_DATE", "DATE", "Submitted date"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": O, "schema": "RAW", "table": "LOS_DISBURSEMENT_EXTRACT",
     "comment": "Funding and note details for originated loans.",
     "columns": [column("LOAN_NUMBER", "VARCHAR", "Loan number"),
                 column("APPLICATION_ID", "VARCHAR", "Application identifier"),
                 column("NOTE_DATE", "DATE", "Date the note was signed"),
                 column("FUNDING_DATE", "DATE", "Date the proceeds were disbursed"),
                 column("PRINCIPAL_AMOUNT", "NUMBER", "Original principal"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": O, "schema": "CURATED", "table": "APPLICATION",
     "comment": "Conformed credit applications with bureau scores.",
     "columns": [column("APPLICATION_ID", "VARCHAR", "Application identifier", nullable="NO"),
                 column("PRODUCT_CODE", "VARCHAR", "Loan product code"),
                 column("APPLICANT_NAME", "VARCHAR", "Applicant name", [PERSONAL_DATA_TAG]),
                 column("CREDIT_SCORE", "NUMBER", "Bureau score at application"),
                 column("DECISION_CODE", "VARCHAR", "Decision code"),
                 column("SUBMITTED_DATE", "DATE", "Submitted date")]},
    {"database": O, "schema": "CURATED", "table": "LOAN",
     "comment": "Conformed originated loans. Same table name as the serviced loan table in SERVICING_DB.",
     "columns": [column("LOAN_ID", "VARCHAR", "Loan identifier", nullable="NO"),
                 column("APPLICATION_ID", "VARCHAR", "Application identifier"),
                 column("PRODUCT_CODE", "VARCHAR", "Loan product code"),
                 column("ORIGINATION_YEAR", "NUMBER", "Origination year"),
                 column("ORIGINATION_DATE", "DATE", "Origination date"),
                 column("PRINCIPAL_AMOUNT", "NUMBER", "Original principal"),
                 column("TERM_MONTHS", "NUMBER", "Term in months")]},
    {"database": O, "schema": "PRODUCT", "table": "ORIGINATION_FUNNEL",
     "comment": "Output port of the Origination Funnel data product.",
     "columns": [column("PRODUCT_CODE", "VARCHAR", "Loan product code"),
                 column("SUBMITTED_MONTH", "VARCHAR", "Month submitted"),
                 column("APPLICATION_COUNT", "NUMBER", "Applications"),
                 column("APPROVAL_COUNT", "NUMBER", "Approvals"),
                 column("FUNDED_COUNT", "NUMBER", "Funded loans"),
                 column("LOAN_OFFICER_NAME", "VARCHAR", "Loan officer, for the officer level funnel view",
                        [PERSONAL_DATA_TAG])]},
    {"database": SV, "schema": "RAW", "table": "CORE_SERVICING_EXTRACT",
     "comment": "Nightly loan extract from the core servicing platform.",
     "columns": [column("LOAN_NUMBER", "VARCHAR", "Loan number"),
                 column("BORROWER_NAME", "VARCHAR", "Borrower name", [PERSONAL_DATA_TAG]),
                 column("BORROWER_EMAIL", "VARCHAR", "Borrower email", [PERSONAL_DATA_TAG]),
                 column("CURRENT_BALANCE", "NUMBER", "Unpaid principal balance"),
                 column("NEXT_DUE_DATE", "DATE", "Next scheduled payment date"),
                 column("LAST_PAYMENT_DATE", "DATE", "Last payment received"),
                 column("DAYS_DELINQUENT", "NUMBER", "Days delinquent as computed by the servicing platform"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": SV, "schema": "RAW", "table": "PAYMENT_TRANSACTION_EXTRACT",
     "comment": "Payment transactions posted by the servicing platform.",
     "columns": [column("LOAN_NUMBER", "VARCHAR", "Loan number"),
                 column("PAYMENT_DATE", "DATE", "Payment date"),
                 column("PAYMENT_AMOUNT", "NUMBER", "Payment amount"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": SV, "schema": "CURATED", "table": "LOAN",
     "comment": "Conformed serviced loans with balance and delinquency.",
     "columns": [column("LOAN_ID", "VARCHAR", "Loan identifier", nullable="NO"),
                 column("BORROWER_NAME", "VARCHAR", "Borrower name", [PERSONAL_DATA_TAG]),
                 column("CURRENT_BALANCE", "NUMBER", "Unpaid principal balance"),
                 column("DAYS_PAST_DUE", "NUMBER", "Days past due"),
                 column("DELINQUENCY_STATUS_CODE", "VARCHAR", "Delinquency status code")]},
    {"database": SV, "schema": "CURATED", "table": "PAYMENT",
     "comment": "Conformed payments.",
     "columns": [column("LOAN_ID", "VARCHAR", "Loan identifier"),
                 column("PAYMENT_DATE", "DATE", "Payment date"),
                 column("PAYMENT_AMOUNT", "NUMBER", "Payment amount")]},
    {"database": SV, "schema": "CURATED", "table": "COLLECTIONS_CASE",
     "comment": "Collections cases opened for delinquent loans.",
     "columns": [column("CASE_ID", "VARCHAR", "Collections case identifier", nullable="NO"),
                 column("LOAN_ID", "VARCHAR", "Loan identifier"),
                 column("STRATEGY_CODE", "VARCHAR", "Collections strategy"),
                 column("ASSIGNED_DATE", "DATE", "Date assigned"),
                 column("COLLECTOR_NAME", "VARCHAR", "Assigned collector", [PERSONAL_DATA_TAG])]},
    {"database": SV, "schema": "PRODUCT", "table": "DELINQUENCY_ROLL_RATE",
     "comment": "Output port of the Delinquency Roll Rate data product.",
     "columns": [column("PORTFOLIO_CODE", "VARCHAR", "Portfolio code"),
                 column("REPORTING_MONTH", "VARCHAR", "Reporting month"),
                 column("FROM_STATUS", "VARCHAR", "Status at the start of the month"),
                 column("TO_STATUS", "VARCHAR", "Status at the end of the month"),
                 column("LOAN_COUNT", "NUMBER", "Loans that moved")]},
    {"database": SV, "schema": "PRODUCT", "table": "COLLECTIONS_WORKLIST",
     "comment": "Output port of the Collections Worklist data product.",
     "columns": [column("CASE_ID", "VARCHAR", "Collections case identifier"),
                 column("LOAN_ID", "VARCHAR", "Loan identifier"),
                 column("DAYS_PAST_DUE", "NUMBER", "Days past due"),
                 column("BORROWER_NAME", "VARCHAR", "Borrower name", [PERSONAL_DATA_TAG]),
                 column("BORROWER_EMAIL", "VARCHAR", "Borrower email", [PERSONAL_DATA_TAG]),
                 column("STRATEGY_CODE", "VARCHAR", "Collections strategy")]},
    {"database": R, "schema": "RAW", "table": "CREDIT_BUREAU_EXTRACT",
     "comment": "Bureau scores pulled at application.",
     "columns": [column("APPLICATION_ID", "VARCHAR", "Application identifier"),
                 column("BUREAU_SCORE", "NUMBER", "Bureau score"),
                 column("PULL_DATE", "DATE", "Date the bureau report was pulled"),
                 column("LOAD_TS", "TIMESTAMP_NTZ", "Load timestamp")]},
    {"database": R, "schema": "CURATED", "table": "RISK_GRADE_ASSIGNMENT",
     "comment": "Risk grade and probability of default by loan.",
     "columns": [column("LOAN_ID", "VARCHAR", "Loan identifier"),
                 column("RISK_GRADE", "VARCHAR", "Risk grade"),
                 column("PROBABILITY_OF_DEFAULT", "FLOAT", "Twelve month probability of default"),
                 column("ASSIGNED_DATE", "DATE", "Date assigned")]},
    {"database": R, "schema": "CURATED", "table": "CHARGE_OFF",
     "comment": "Charge-offs and recoveries by loan.",
     "columns": [column("LOAN_ID", "VARCHAR", "Loan identifier"),
                 column("CHARGE_OFF_DATE", "DATE", "Charge-off date"),
                 column("CHARGE_OFF_AMOUNT", "NUMBER", "Amount charged off", [CONFIDENTIAL_TAG]),
                 column("RECOVERY_AMOUNT", "NUMBER", "Amount recovered")]},
    {"database": R, "schema": "PRODUCT", "table": "CREDIT_LOSS_FORECAST",
     "comment": "Output port of the Credit Loss Forecast data product.",
     "columns": [column("PORTFOLIO_CODE", "VARCHAR", "Portfolio code"),
                 column("RISK_GRADE", "VARCHAR", "Risk grade"),
                 column("EXPECTED_LOSS_AMOUNT", "NUMBER", "Lifetime expected credit loss", [CONFIDENTIAL_TAG]),
                 column("EXPOSURE_AMOUNT", "NUMBER", "Exposure")]},
    {"database": R, "schema": "PRODUCT", "table": "PORTFOLIO_RISK_SUMMARY",
     "comment": "Output port of the Portfolio Risk Summary data product.",
     "columns": [column("PORTFOLIO_CODE", "VARCHAR", "Portfolio code"),
                 column("RISK_GRADE", "VARCHAR", "Risk grade"),
                 column("LOAN_COUNT", "NUMBER", "Loans"),
                 column("BALANCE", "NUMBER", "Unpaid principal balance"),
                 column("WEIGHTED_PD", "FLOAT", "Balance weighted probability of default")]},
]

INGESTION_JOBS = [
    ("J01", "LOAN_ORIGINATION", f"{O}.RAW.LOS_APPLICATION_EXTRACT"),
    ("J02", "LOAN_ORIGINATION", f"{O}.RAW.LOS_DISBURSEMENT_EXTRACT"),
    ("J03", "CORE_SERVICING", f"{SV}.RAW.CORE_SERVICING_EXTRACT"),
    ("J04", "CORE_SERVICING", f"{SV}.RAW.PAYMENT_TRANSACTION_EXTRACT"),
    ("J05", "CREDIT_BUREAU", f"{R}.RAW.CREDIT_BUREAU_EXTRACT"),
]

MAPPING_TASKS = [
    {"task_id": "T01", "name": "Conform applications with bureau scores",
     "sources": [f"{O}.RAW.LOS_APPLICATION_EXTRACT", f"{R}.RAW.CREDIT_BUREAU_EXTRACT"], "target": f"{O}.CURATED.APPLICATION",
     "column_mappings": [("LOS_APPLICATION_EXTRACT.APPLICATION_ID", "APPLICATION_ID", "TRIM(APPLICATION_ID)"),
                         ("CREDIT_BUREAU_EXTRACT.BUREAU_SCORE", "CREDIT_SCORE", "BUREAU_SCORE"),
                         ("LOS_APPLICATION_EXTRACT.APPLICANT_NAME", "APPLICANT_NAME", "INITCAP(APPLICANT_NAME)")]},
    {"task_id": "T02", "name": "Conform originated loans",
     "sources": [f"{O}.RAW.LOS_DISBURSEMENT_EXTRACT", f"{O}.CURATED.APPLICATION"], "target": f"{O}.CURATED.LOAN",
     "column_mappings": [("LOS_DISBURSEMENT_EXTRACT.LOAN_NUMBER", "LOAN_ID", "LOAN_NUMBER"),
                         ("LOS_DISBURSEMENT_EXTRACT.NOTE_DATE", "ORIGINATION_DATE", "NOTE_DATE"),
                         ("LOS_DISBURSEMENT_EXTRACT.PRINCIPAL_AMOUNT", "PRINCIPAL_AMOUNT", "PRINCIPAL_AMOUNT")]},
    {"task_id": "T03", "name": "Publish origination funnel",
     "sources": [f"{O}.CURATED.APPLICATION", f"{O}.CURATED.LOAN"], "target": f"{O}.PRODUCT.ORIGINATION_FUNNEL",
     "column_mappings": [("APPLICATION.APPLICATION_ID", "APPLICATION_COUNT", "COUNT(*)")]},
    {"task_id": "T04", "name": "Conform serviced loans",
     "sources": [f"{SV}.RAW.CORE_SERVICING_EXTRACT", f"{O}.CURATED.LOAN"], "target": f"{SV}.CURATED.LOAN",
     "column_mappings": [("CORE_SERVICING_EXTRACT.LOAN_NUMBER", "LOAN_ID", "LOAN_NUMBER"),
                         ("CORE_SERVICING_EXTRACT.DAYS_DELINQUENT", "DAYS_PAST_DUE", "DAYS_DELINQUENT"),
                         ("CORE_SERVICING_EXTRACT.BORROWER_NAME", "BORROWER_NAME", "BORROWER_NAME")]},
    {"task_id": "T05", "name": "Conform payments",
     "sources": [f"{SV}.RAW.PAYMENT_TRANSACTION_EXTRACT"], "target": f"{SV}.CURATED.PAYMENT",
     "column_mappings": [("PAYMENT_TRANSACTION_EXTRACT.PAYMENT_AMOUNT", "PAYMENT_AMOUNT", "PAYMENT_AMOUNT")]},
    {"task_id": "T06", "name": "Open collections cases for delinquent loans",
     "sources": [f"{SV}.CURATED.LOAN", f"{SV}.CURATED.PAYMENT"], "target": f"{SV}.CURATED.COLLECTIONS_CASE",
     "column_mappings": [("LOAN.LOAN_ID", "LOAN_ID", "LOAN_ID")]},
    {"task_id": "T07", "name": "Publish collections worklist",
     "sources": [f"{SV}.CURATED.COLLECTIONS_CASE", f"{SV}.CURATED.LOAN"], "target": f"{SV}.PRODUCT.COLLECTIONS_WORKLIST",
     "column_mappings": [("LOAN.BORROWER_NAME", "BORROWER_NAME", "BORROWER_NAME"),
                         ("LOAN.DAYS_PAST_DUE", "DAYS_PAST_DUE", "DAYS_PAST_DUE")]},
    {"task_id": "T08", "name": "Publish delinquency roll rate",
     "sources": [f"{SV}.CURATED.LOAN"], "target": f"{SV}.PRODUCT.DELINQUENCY_ROLL_RATE",
     "column_mappings": [("LOAN.DELINQUENCY_STATUS_CODE", "TO_STATUS", "DELINQUENCY_STATUS_CODE")]},
    {"task_id": "T09", "name": "Assign risk grades",
     "sources": [f"{O}.CURATED.APPLICATION", f"{SV}.CURATED.LOAN"], "target": f"{R}.CURATED.RISK_GRADE_ASSIGNMENT",
     "column_mappings": [("APPLICATION.CREDIT_SCORE", "PROBABILITY_OF_DEFAULT", "PD_MODEL(CREDIT_SCORE, DAYS_PAST_DUE)")]},
    {"task_id": "T10", "name": "Record charge-offs",
     "sources": [f"{SV}.CURATED.LOAN", f"{SV}.CURATED.PAYMENT"], "target": f"{R}.CURATED.CHARGE_OFF",
     "column_mappings": [("LOAN.CURRENT_BALANCE", "CHARGE_OFF_AMOUNT", "CURRENT_BALANCE")]},
    {"task_id": "T11", "name": "Forecast credit losses",
     "sources": [f"{R}.CURATED.RISK_GRADE_ASSIGNMENT", f"{R}.CURATED.CHARGE_OFF", f"{SV}.CURATED.LOAN"],
     "target": f"{R}.PRODUCT.CREDIT_LOSS_FORECAST",
     "column_mappings": [("RISK_GRADE_ASSIGNMENT.PROBABILITY_OF_DEFAULT", "EXPECTED_LOSS_AMOUNT", "PD * LGD * EXPOSURE")]},
    {"task_id": "T12", "name": "Publish portfolio risk summary",
     "sources": [f"{R}.CURATED.RISK_GRADE_ASSIGNMENT", f"{SV}.CURATED.LOAN"], "target": f"{R}.PRODUCT.PORTFOLIO_RISK_SUMMARY",
     "column_mappings": [("LOAN.CURRENT_BALANCE", "BALANCE", "SUM(CURRENT_BALANCE)")]},
    {"task_id": "T13", "name": "Charge-off reversal writeback",
     "sources": [f"{R}.CURATED.CHARGE_OFF"], "target": f"{SV}.CURATED.LOAN",
     "column_mappings": [("CHARGE_OFF.RECOVERY_AMOUNT", "CURRENT_BALANCE", "CURRENT_BALANCE - RECOVERY_AMOUNT")]},
]

BUSINESS_TERMS = [
    ("BT-201", "Loan Number", "Servicing", "Identifier the servicing system assigns to a funded loan.",
     [f"{SV}.CURATED.LOAN.LOAN_ID", f"{O}.CURATED.LOAN.LOAN_ID", f"{SV}.RAW.CORE_SERVICING_EXTRACT.LOAN_NUMBER"]),
    ("BT-202", "Origination Date", "Origination", "Date the promissory note was signed by the borrower.",
     [f"{O}.CURATED.LOAN.ORIGINATION_DATE"]),
    ("BT-203", "Days Past Due", "Servicing", "Number of days since the oldest unpaid scheduled payment was due.",
     [f"{SV}.CURATED.LOAN.DAYS_PAST_DUE", f"{SV}.PRODUCT.COLLECTIONS_WORKLIST.DAYS_PAST_DUE"]),
    ("BT-204", "Principal Amount", "Origination", "Amount of credit advanced to the borrower at origination.",
     [f"{O}.CURATED.LOAN.PRINCIPAL_AMOUNT"]),
    ("BT-205", "Outstanding Principal Balance", "Servicing",
     "Unpaid principal on the loan as of the latest servicing cycle.",
     [f"{SV}.CURATED.LOAN.CURRENT_BALANCE"]),
    ("BT-206", "Risk Grade", "Credit Risk", "Internal credit grade from A to E assigned from the probability of default.",
     [f"{R}.CURATED.RISK_GRADE_ASSIGNMENT.RISK_GRADE", f"{R}.PRODUCT.PORTFOLIO_RISK_SUMMARY.RISK_GRADE"]),
    ("BT-207", "Probability of Default", "Credit Risk", "Estimated likelihood that the loan defaults within twelve months.",
     [f"{R}.CURATED.RISK_GRADE_ASSIGNMENT.PROBABILITY_OF_DEFAULT"]),
    ("BT-208", "Charge-Off", "Credit Risk", "Removal of a loan balance from the books as uncollectible.",
     [f"{R}.CURATED.CHARGE_OFF.CHARGE_OFF_AMOUNT"]),
    ("BT-209", "Borrower", "Servicing", "Person or business obligated to repay the loan.",
     [f"{SV}.CURATED.LOAN.BORROWER_NAME", f"{SV}.PRODUCT.COLLECTIONS_WORKLIST.BORROWER_NAME"]),
    ("BT-210", "Credit Score", "Origination", "Bureau score of the applicant at the time of application.",
     [f"{O}.CURATED.APPLICATION.CREDIT_SCORE"]),
    ("BT-211", "Application Identifier", "Origination", "Identifier the origination system assigns to a credit application.",
     [f"{O}.CURATED.APPLICATION.APPLICATION_ID", f"{O}.RAW.LOS_APPLICATION_EXTRACT.APPLICATION_ID"]),
    ("BT-212", "Expected Credit Loss", "Finance",
     "Lifetime expected loss on a portfolio segment under the expected credit loss method.",
     [f"{R}.PRODUCT.CREDIT_LOSS_FORECAST.EXPECTED_LOSS_AMOUNT"]),
    ("BT-213", "Collections Strategy", "Collections", "Treatment path assigned to a delinquent loan by collections.",
     [f"{SV}.CURATED.COLLECTIONS_CASE.STRATEGY_CODE", f"{SV}.PRODUCT.COLLECTIONS_WORKLIST.STRATEGY_CODE"]),
    ("BT-214", "Loan Count", "Credit Risk", "Number of loans in a portfolio segment.",
     [f"{R}.PRODUCT.PORTFOLIO_RISK_SUMMARY.LOAN_COUNT", f"{SV}.PRODUCT.DELINQUENCY_ROLL_RATE.LOAN_COUNT"]),
]

DATA_QUALITY_RULES = [
    ("DQ-201", "Loan identifier is never null", "completeness", "LOAN_ID IS NOT NULL", [f"{SV}.CURATED.LOAN.LOAN_ID"]),
    ("DQ-202", "Days past due is non negative", "validity", "DAYS_PAST_DUE >= 0", [f"{SV}.CURATED.LOAN.DAYS_PAST_DUE"]),
    ("DQ-203", "Delinquency status agrees with days past due", "consistency",
     "DELINQUENCY_STATUS_CODE = BUCKET(DAYS_PAST_DUE)",
     [f"{SV}.CURATED.LOAN.DELINQUENCY_STATUS_CODE", f"{SV}.CURATED.LOAN.DAYS_PAST_DUE"]),
    ("DQ-204", "Principal amount is positive", "validity", "PRINCIPAL_AMOUNT > 0", [f"{O}.CURATED.LOAN.PRINCIPAL_AMOUNT"]),
    ("DQ-205", "Origination year within plausible range", "validity", "ORIGINATION_YEAR BETWEEN 1990 AND 2100",
     [f"{O}.CURATED.LOAN.ORIGINATION_YEAR"]),
    ("DQ-206", "Credit score between 300 and 850", "validity", "CREDIT_SCORE BETWEEN 300 AND 850",
     [f"{O}.CURATED.APPLICATION.CREDIT_SCORE"]),
    ("DQ-207", "Application identifier is unique", "uniqueness", "COUNT(*) = COUNT(DISTINCT APPLICATION_ID)",
     [f"{O}.CURATED.APPLICATION.APPLICATION_ID"]),
    ("DQ-208", "Probability of default between 0 and 1", "validity", "PROBABILITY_OF_DEFAULT BETWEEN 0 AND 1",
     [f"{R}.CURATED.RISK_GRADE_ASSIGNMENT.PROBABILITY_OF_DEFAULT"]),
    ("DQ-209", "Recovery does not exceed charge-off", "accuracy", "RECOVERY_AMOUNT <= CHARGE_OFF_AMOUNT",
     [f"{R}.CURATED.CHARGE_OFF.RECOVERY_AMOUNT", f"{R}.CURATED.CHARGE_OFF.CHARGE_OFF_AMOUNT"]),
    ("DQ-210", "Servicing extract loaded by 6 a.m.", "timeliness", "LOAD_TS <= DATE_TRUNC('day', LOAD_TS) + INTERVAL '6 hours'",
     [f"{SV}.RAW.CORE_SERVICING_EXTRACT.LOAD_TS"]),
]

ORIGINATION_GLOSSARY_CURRENT = [
    ("Application ID", "Identifier the origination system assigns to a credit application.",
     "", "acc-201", f"{O}.CURATED.APPLICATION.APPLICATION_ID"),
    ("Origination Date", "Date the promissory note was signed by the borrower.",
     "Note Date", "acc-201", f"{O}.CURATED.LOAN.ORIGINATION_DATE"),
    ("Loan Amount", "Amount of credit advanced to the borrower at origination.",
     "Principal Amount; Original Principal", "acc-201", f"{O}.CURATED.LOAN.PRINCIPAL_AMOUNT"),
    ("Bureau Score", "Bureau score of the applicant at the time of application.",
     "Credit Score", "acc-201", f"{O}.CURATED.APPLICATION.CREDIT_SCORE"),
]
ORIGINATION_GLOSSARY_HISTORICAL = [
    ("Origination Date", "Date the application was approved.", "", "acc-201", ""),
    ("Loan Amount", "Amount requested on the application.", "", "acc-201", ""),
]
SERVICING_GLOSSARY_CURRENT = [
    ("Loan ID", "Identifier the servicing system assigns to a funded loan.",
     "Loan Number", "acc-202", f"{SV}.CURATED.LOAN.LOAN_ID"),
    ("DPD", "Number of days since the oldest unpaid scheduled payment was due.",
     "Days Past Due; Days Delinquent", "acc-202", f"{SV}.CURATED.LOAN.DAYS_PAST_DUE"),
    ("Unpaid Principal Balance", "Unpaid principal on the loan as of the latest servicing cycle.",
     "UPB; Outstanding Principal Balance", "acc-202", f"{SV}.CURATED.LOAN.CURRENT_BALANCE"),
    ("Collections Strategy", "Treatment path assigned to a delinquent loan by collections.",
     "Treatment Path", "acc-205", f"{SV}.CURATED.COLLECTIONS_CASE.STRATEGY_CODE"),
    ("Promise to Pay", "Borrower commitment to pay a stated amount by a stated date, recorded by a collector.",
     "", "acc-205", ""),
]
CREDIT_RISK_GLOSSARY_CURRENT = [
    ("Days Past Due", "Number of days since the last payment was received.", "", "acc-203", ""),
    ("Risk Grade", "Internal credit grade from A to E assigned from the probability of default.",
     "Credit Grade", "acc-203", f"{R}.CURATED.RISK_GRADE_ASSIGNMENT.RISK_GRADE"),
    ("PD", "Estimated likelihood that the loan defaults within twelve months.",
     "Probability of Default", "acc-203", f"{R}.CURATED.RISK_GRADE_ASSIGNMENT.PROBABILITY_OF_DEFAULT"),
    ("Charge Off", "Removal of a loan balance from the books as uncollectible.",
     "", "acc-203", f"{R}.CURATED.CHARGE_OFF.CHARGE_OFF_AMOUNT"),
]
FINANCE_GLOSSARY_CURRENT = [
    ("Origination Date", "Date the loan proceeds were disbursed to the borrower.", "", "acc-204", ""),
    ("Expected Credit Losses", "Lifetime expected loss on a portfolio segment under the expected credit loss method.",
     "ECL", "acc-204", f"{R}.PRODUCT.CREDIT_LOSS_FORECAST.EXPECTED_LOSS_AMOUNT"),
    ("Exposure Amount", "Balance outstanding used as the exposure in the loss forecast.",
     "", "acc-204", f"{R}.PRODUCT.CREDIT_LOSS_FORECAST.EXPOSURE_AMOUNT"),
]

GLOSSARY_PAGES = [
    GlossaryPageSpecification(4001, 3, "current", "Origination Glossary", "Origination", "2026-10-30T14:00:00Z",
                              "acc-201", tuple(ORIGINATION_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(4001, 2, "historical", "Origination Glossary", "Origination", "2024-05-21T09:30:00Z",
                              "acc-201", tuple(ORIGINATION_GLOSSARY_HISTORICAL)),
    GlossaryPageSpecification(4002, 1, "current", "Servicing and Collections Glossary", "Servicing",
                              "2026-11-18T16:45:00Z", "acc-202", tuple(SERVICING_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(4003, 2, "current", "Credit Risk Glossary", "Credit Risk", "2026-09-09T08:20:00Z",
                              "acc-203", tuple(CREDIT_RISK_GLOSSARY_CURRENT)),
    GlossaryPageSpecification(4004, 1, "current", "Finance and Allowance Glossary", "Finance", "2026-12-01T10:10:00Z",
                              "acc-204", tuple(FINANCE_GLOSSARY_CURRENT)),
]

NOTES_PAGE = {"page_id": 4999, "version": 3, "status": "archived", "title": "Legacy Loan Data Mart Notes",
              "last_modified": "2022-02-11T12:00:00Z",
              "body": ("<h1>Legacy Loan Data Mart Notes</h1><p>The LOAN_DM.LN_MASTER table held one row per loan "
                       "per month until the servicing conversion. Roll rates were computed from LOAN_DM.LN_HIST. "
                       "The mart was retired when SERVICING_DB went live.</p>")}

GROUND_TRUTH_TERM_GROUPS = {
    "loan-number": ["idmc:BT-201", "confluence:4002:Loan ID"],
    "origination-date": ["idmc:BT-202", "confluence:4001:Origination Date", "confluence:4001v2:Origination Date",
                         "confluence:4004:Origination Date"],
    "days-past-due": ["idmc:BT-203", "confluence:4002:DPD", "confluence:4003:Days Past Due"],
    "principal-amount": ["idmc:BT-204", "confluence:4001:Loan Amount", "confluence:4001v2:Loan Amount"],
    "outstanding-principal-balance": ["idmc:BT-205", "confluence:4002:Unpaid Principal Balance"],
    "risk-grade": ["idmc:BT-206", "confluence:4003:Risk Grade"],
    "probability-of-default": ["idmc:BT-207", "confluence:4003:PD"],
    "charge-off": ["idmc:BT-208", "confluence:4003:Charge Off"],
    "borrower": ["idmc:BT-209"],
    "credit-score": ["idmc:BT-210", "confluence:4001:Bureau Score"],
    "application-identifier": ["idmc:BT-211", "confluence:4001:Application ID"],
    "expected-credit-loss": ["idmc:BT-212", "confluence:4004:Expected Credit Losses"],
    "collections-strategy": ["idmc:BT-213", "confluence:4002:Collections Strategy"],
    "loan-count": ["idmc:BT-214"],
    "promise-to-pay": ["confluence:4002:Promise to Pay"],
    "exposure-amount": ["confluence:4004:Exposure Amount"],
}

STEWARD_ADJUDICATIONS = [
    ("Expected Credit Losses", "Expected Credit Loss", "accept", "P04",
     "Same measure. The finance page uses the plural form."),
    ("Loan Amount", "Loan Count", "reject", "P02",
     "An amount of credit on one loan and a count of loans are different concepts."),
]

CONNECTIONS = [
    {"connection_name": "SNOWFLAKE_PROD", "system": "SNOWFLAKE", "description": "Enterprise Snowflake account"},
    {"connection_name": "LOS_PROD", "system": "LOAN_ORIGINATION", "description": "Loan origination system"},
    {"connection_name": "CORE_SERVICING_PROD", "system": "CORE_SERVICING", "description": "Core loan servicing platform"},
    {"connection_name": "BUREAU_GATEWAY", "system": "CREDIT_BUREAU", "description": "Credit bureau gateway"},
]

GRADE_BY_SCORE = [(760, "A"), (720, "B"), (680, "C"), (640, "D"), (0, "E")]


def build_domain_records(rng: random.Random) -> dict:
    applications, loans = [], []
    application_number, loan_number = 500001, 300001
    for product_code, _, portfolio, term in LOAN_PRODUCTS:
        if portfolio == "STU":
            continue
        for year in ORIGINATION_YEARS:
            for _ in range(rng.randint(2, 4)):
                decision = rng.choice(["Approved", "Approved", "Approved", "Declined", "Withdrawn"])
                score = rng.randint(600, 820)
                application = {"APPLICATION_ID": f"APP-{application_number}", "PRODUCT_CODE": product_code,
                               "SUBMITTED_YEAR": year, "DECISION": decision, "CREDIT_SCORE": score}
                applications.append(application)
                application_number += 1
                if decision != "Approved":
                    continue
                grade = next(g for floor, g in GRADE_BY_SCORE if score >= floor)
                status = rng.choice(["PERF", "PERF", "PERF", "PERF", "DPD30", "DPD60", "DPD90", "CO"])
                loans.append({"LOAN_ID": f"LN-{loan_number}", "APPLICATION_ID": application["APPLICATION_ID"],
                              "PRODUCT_CODE": product_code, "PORTFOLIO_CODE": portfolio, "ORIGINATION_YEAR": year,
                              "PRINCIPAL_AMOUNT": rng.choice(PRINCIPAL_BY_PORTFOLIO[portfolio]), "TERM_MONTHS": term,
                              "RISK_GRADE": grade, "DELINQUENCY_STATUS_CODE": status})
                loan_number += 1
    return {"applications": applications, "loans": loans}


def data_products(records: dict) -> list[dict]:
    loans = records["loans"]
    all_loans = [loan["LOAN_ID"] for loan in loans]
    delinquent = [loan["LOAN_ID"] for loan in loans if loan["DELINQUENCY_STATUS_CODE"] in ("DPD30", "DPD60", "DPD90")]
    not_charged_off = [loan["LOAN_ID"] for loan in loans if loan["DELINQUENCY_STATUS_CODE"] != "CO"]
    return [
        {"data_product_id": "DP-01", "name": "Origination Funnel", "steward_email": "hannah.whitaker@example-bank.com",
         "output_tables": [f"{O}.PRODUCT.ORIGINATION_FUNNEL"], "covered_loan_ids": [],
         "description": "Applications, approvals and funded loans by product and month."},
        {"data_product_id": "DP-02", "name": "Delinquency Roll Rate", "steward_email": "daniel.osei@example-bank.com",
         "output_tables": [f"{SV}.PRODUCT.DELINQUENCY_ROLL_RATE"], "covered_loan_ids": all_loans,
         "description": "Monthly movement of loans between delinquency statuses by portfolio."},
        {"data_product_id": "DP-03", "name": "Collections Worklist", "steward_email": "lucia.moreno@example-bank.com",
         "output_tables": [f"{SV}.PRODUCT.COLLECTIONS_WORKLIST"], "covered_loan_ids": delinquent,
         "description": "Open collections cases for delinquent loans with the assigned strategy."},
        {"data_product_id": "DP-04", "name": "Credit Loss Forecast", "steward_email": "michael.brennan@example-bank.com",
         "output_tables": [f"{R}.PRODUCT.CREDIT_LOSS_FORECAST"], "covered_loan_ids": not_charged_off,
         "description": "Lifetime expected credit loss and exposure by portfolio and risk grade."},
        {"data_product_id": "DP-05", "name": "Portfolio Risk Summary", "steward_email": "",
         "output_tables": [f"{R}.PRODUCT.PORTFOLIO_RISK_SUMMARY"], "covered_loan_ids": all_loans,
         "description": "Loan counts, balances and weighted probability of default by portfolio and risk grade."},
    ]


def write_reference_exports(folder: Path, records: dict) -> None:
    write_csv(folder / "portfolios.csv", ["PORTFOLIO_CODE", "PORTFOLIO_NAME"], [list(p) for p in PORTFOLIOS])
    write_csv(folder / "loan_products.csv", ["PRODUCT_CODE", "PRODUCT_NAME", "PORTFOLIO_CODE", "TERM_MONTHS"],
              [list(p) for p in LOAN_PRODUCTS])
    write_csv(folder / "risk_grades.csv", ["RISK_GRADE", "RISK_GRADE_NAME", "PD_CEILING"], [list(g) for g in RISK_GRADES])
    write_csv(folder / "delinquency_statuses.csv", ["STATUS_CODE", "STATUS_NAME", "MINIMUM_DAYS_PAST_DUE"],
              [list(s) for s in DELINQUENCY_STATUSES])
    write_csv(folder / "applications.csv", ["APPLICATION_ID", "PRODUCT_CODE", "SUBMITTED_YEAR", "DECISION"],
              [[a["APPLICATION_ID"], a["PRODUCT_CODE"], a["SUBMITTED_YEAR"], a["DECISION"]] for a in records["applications"]])
    loan_columns = ["LOAN_ID", "APPLICATION_ID", "PRODUCT_CODE", "PORTFOLIO_CODE", "ORIGINATION_YEAR",
                    "PRINCIPAL_AMOUNT", "TERM_MONTHS", "RISK_GRADE", "DELINQUENCY_STATUS_CODE"]
    write_csv(folder / "loans.csv", loan_columns, [[loan[k] for k in loan_columns] for loan in records["loans"]])
