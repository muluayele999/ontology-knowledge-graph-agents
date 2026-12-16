"""
test_pipeline_outputs.py

End to end checks that need the pipeline outputs (run the eight stages first). Skipped
when the local graph store has not been built.
    every competency question answered as the gold answer says, and every answer grounded
    SHACL finds exactly the seeded defects
    the troubleshooting casebook verifies all eight cases
    the gateway Lambda handler answers against the local store

EXPECTED INPUTS
    generated_outputs/ from stages 1 to 8.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "generated_outputs" / "stage_06_graph_store" / "oxigraph_store"
pytestmark = pytest.mark.skipif(not STORE.exists(), reason="run the pipeline stages first")


def test_agent_matches_every_gold_answer():
    scores = json.loads((ROOT / "generated_outputs" / "stage_07_agent" / "agent_scores_deterministic.json").read_text())
    assert scores["overall"]["exact_match_rate"] == 1.0
    assert scores["groundedness_pass_rate"] == 1.0


def test_shacl_reports_the_seeded_defects():
    report = json.loads((ROOT / "generated_outputs" / "stage_05_validation" / "shacl_validation_report.json").read_text())
    violations = [r["focus_node"].rsplit("/", 1)[-1] for r in report["results"] if r["severity"] == "Violation"]
    warnings = sorted(r["focus_node"].rsplit("/", 1)[-1] for r in report["results"] if r["severity"] == "Warning")
    assert violations == ["DP-04"]
    assert warnings == ["CLINICAL_DB.CURATED.VISIT", "CLINICAL_DB.RAW.EDC_VISIT_EXTRACT", "enrolled-subject",
                        "randomization-date"]


def test_casebook_verified():
    cases = json.loads((ROOT / "generated_outputs" / "stage_05_validation" / "troubleshooting_casebook.json").read_text())
    assert len(cases) == 8 and all(case["verified"] for case in cases)


def test_gateway_handler_against_local_store(monkeypatch):
    monkeypatch.setenv("OKGA_GRAPH_STORE_BACKEND", "oxigraph")
    monkeypatch.setenv("OKGA_LOCAL_STORE_FOLDER", str(STORE))
    import knowledge_graph_tool_handler as handler_module
    handler_module._STORE = None
    handler_module._AGENT = None
    result = handler_module.handler({"question": "Who is the steward of the Subject Visit Timeline data product?"})
    assert result["answer_labels"] == ["Rafael Ortega"] and result["groundedness_verdict"] == "grounded"
    declined = handler_module.handler({"operation": "ask", "question": "Which vendor hosts the EDC system?"})
    assert declined["status"] == "declined"
