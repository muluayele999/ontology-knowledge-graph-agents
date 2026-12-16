"""
test_deterministic_routing.py

Unit tests for the rule based router and phase extraction.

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

from knowledge_graph_library.deterministic_question_classifier import classify_question_by_rules, extract_phase_number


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
def test_routing(question, expected):
    assert classify_question_by_rules(question) == expected


def test_phase_extraction():
    assert extract_phase_number("phase III studies") == 3
    assert extract_phase_number("Phase 2 trials") == 2
    assert extract_phase_number("no phase here") is None
