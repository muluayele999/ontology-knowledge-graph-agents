"""
test_deterministic_routing.py

Unit tests for the rule based router and the integer slot readers of each domain pack:
study phase for pharma, policy year for insurance, origination year for lending.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import pytest

from knowledge_graph_library.deterministic_question_classifier import classify_question_by_rules
from knowledge_graph_library.domain_packs import load_domain_pack

PHARMA = load_domain_pack("pharma")
INSURANCE = load_domain_pack("insurance")
LENDING = load_domain_pack("lending")


@pytest.mark.parametrize("question,expected", [
    ("Who is the steward of the Study Enrollment Summary data product?", "CQ01"),
    ("List every table that feeds into CLINICAL_DB.CURATED.SITE, directly or indirectly.", "CQ02"),
    ("Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes?", "CQ03"),
    ("How do our sources define DOB?", "CQ04"),
    ("List the PII columns exposed by the Subject Visit Timeline data product.", "CQ05"),
    ("Where is SAE stored? List the physical columns.", "CQ06"),
    ("List the phase 2 studies of Borelizumab.", "CQ07"),
    ("What validation rules are defined on the columns of CLINICAL_DB.CURATED.STUDY?", "CQ08"),
    ("Which data products cover Narcolepsy studies?", "CQ09"),
    ("Are any glossary terms defined inconsistently between our sources?", "CQ10"),
    ("What was the total budget approved for STUDY-1004?", None),
])
def test_pharma_routing(question, expected):
    assert classify_question_by_rules(question, PHARMA.routing_rules) == expected


@pytest.mark.parametrize("question,expected", [
    ("Who is the steward of the Claim Triage Queue data product?", "CQ01"),
    ("Which data products are affected if claims_lakehouse.bronze.claim_center_extract changes?", "CQ03"),
    ("How do our sources define Policyholder?", "CQ04"),
    ("Which Homeowners HO-3 policies have policy year 2025?", "CQ07"),
    ("Which data quality rules apply to POLICY_DB.CURATED.POLICY?", "CQ08"),
    ("Which data products cover Group Dental claims?", "CQ09"),
    ("Which claims are routed to the Special Investigations Unit work queue?", "CQ12"),
    ("How many claims did the Special Investigations Unit refer to law enforcement?", None),
])
def test_insurance_routing(question, expected):
    assert classify_question_by_rules(question, INSURANCE.routing_rules) == expected


@pytest.mark.parametrize("question,expected", [
    ("What is the definition of Days Past Due?", "CQ04"),
    ("Where is DPD stored? List the physical columns.", "CQ06"),
    ("List the loans originated in 2023 under Used Auto Loan.", "CQ07"),
    ("Which data products cover the Small Business Lending portfolio?", "CQ09"),
    ("Which loans are in the 90 Days Past Due status?", "CQ12"),
    ("What interest rate does the bank charge on a new auto loan today?", None),
])
def test_lending_routing(question, expected):
    assert classify_question_by_rules(question, LENDING.routing_rules) == expected


def test_number_slot_readers():
    assert PHARMA.number_slot.extract("phase III studies") == 3
    assert PHARMA.number_slot.extract("Phase 2 trials") == 2
    assert PHARMA.number_slot.extract("no phase here") is None
    assert INSURANCE.number_slot.extract("Homeowners HO-3 policies with policy year 2025") == 2025
    assert LENDING.number_slot.extract("loans originated in 2023 under Used Auto Loan") == 2023
    assert LENDING.number_slot.extract("loans that are 90 days past due") is None
