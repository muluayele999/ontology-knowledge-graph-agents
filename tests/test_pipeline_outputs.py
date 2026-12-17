"""
test_pipeline_outputs.py

End to end checks that need the pipeline outputs (run the eight stages first). Each domain
is checked when its local graph store exists and skipped otherwise.
    every competency question answered as the gold answer says, and every answer grounded
    SHACL finds exactly the seeded defects of that domain
    the troubleshooting casebook verifies all eight cases
    both JSON-LD exports read back to the triples they were written from
    the gateway Lambda handler answers against the local store

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/ from stages 1 to 8.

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

EXPECTED_DEFECTS = {
    "pharma": (["DP-04"], ["CLINICAL_DB.CURATED.VISIT", "CLINICAL_DB.RAW.EDC_VISIT_EXTRACT", "enrolled-subject",
                           "randomization-date"]),
    "insurance": (["DP-06"], ["claims_lakehouse.bronze.claim_center_extract", "claims_lakehouse.silver.claim_reserve",
                              "date-of-loss", "loss-ratio"]),
    "lending": (["DP-05"], ["RISK_DB.CURATED.CHARGE_OFF", "SERVICING_DB.CURATED.LOAN", "days-past-due",
                            "origination-date"]),
}

GATEWAY_QUESTIONS = {
    "pharma": ("Who is the steward of the Subject Visit Timeline data product?", ["Rafael Ortega"],
               "Which vendor hosts the EDC system?"),
    "insurance": ("Who is the steward of the Claim Triage Queue data product?", ["Ravi Menon"],
                  "When was the Databricks workspace last upgraded?"),
    "lending": ("Who is the steward of the Collections Worklist data product?", ["Lucia Moreno"],
                "Who signed off the last change to the servicing platform?"),
}


def generated(domain: str) -> Path:
    return ROOT / "domain_runs" / domain / "generated_outputs"


def require_run(domain: str) -> Path:
    folder = generated(domain)
    if not (folder / "stage_06_graph_store" / "oxigraph_store").exists():
        pytest.skip(f"run the pipeline stages for {domain} first")
    return folder


def read(path: Path):
    return json.loads(path.read_text())


@pytest.mark.parametrize("domain", list(EXPECTED_DEFECTS))
def test_agent_matches_every_gold_answer(domain):
    scores = read(require_run(domain) / "stage_07_agent" / "agent_scores_deterministic.json")
    assert scores["overall"]["exact_match_rate"] == 1.0
    assert scores["groundedness_pass_rate"] == 1.0


@pytest.mark.parametrize("domain", list(EXPECTED_DEFECTS))
def test_shacl_reports_the_seeded_defects(domain):
    report = read(require_run(domain) / "stage_05_validation" / "shacl_validation_report.json")
    violations = [r["focus_node"].rsplit("/", 1)[-1] for r in report["results"] if r["severity"] == "Violation"]
    warnings = sorted(r["focus_node"].rsplit("/", 1)[-1] for r in report["results"] if r["severity"] == "Warning")
    expected_violations, expected_warnings = EXPECTED_DEFECTS[domain]
    assert violations == expected_violations
    assert warnings == sorted(expected_warnings)


@pytest.mark.parametrize("domain", list(EXPECTED_DEFECTS))
def test_casebook_verified(domain):
    cases = read(require_run(domain) / "stage_05_validation" / "troubleshooting_casebook.json")
    assert len(cases) == 8 and all(case["verified"] for case in cases)


@pytest.mark.parametrize("domain", list(EXPECTED_DEFECTS))
def test_jsonld_exports_round_trip(domain):
    summary = read(require_run(domain) / "stage_06_graph_store" / "graph_store_summary.json")
    assert len(summary["jsonld_exports"]) == 2
    assert all(export["round_trip_identical"] for export in summary["jsonld_exports"])


@pytest.mark.parametrize("domain", list(GATEWAY_QUESTIONS))
def test_gateway_handler_against_local_store(domain, monkeypatch):
    store = require_run(domain) / "stage_06_graph_store" / "oxigraph_store"
    monkeypatch.setenv("OKGA_DOMAIN", domain)
    monkeypatch.setenv("OKGA_GRAPH_STORE_BACKEND", "oxigraph")
    monkeypatch.setenv("OKGA_LOCAL_STORE_FOLDER", str(store))
    import knowledge_graph_tool_handler as handler_module
    handler_module._STORE = None
    handler_module._AGENT = None
    question, expected, unanswerable = GATEWAY_QUESTIONS[domain]
    result = handler_module.handler({"question": question})
    assert result["answer_labels"] == expected and result["groundedness_verdict"] == "grounded"
    declined = handler_module.handler({"operation": "ask", "question": unanswerable})
    assert declined["status"] == "declined"
    handler_module._STORE = None
    handler_module._AGENT = None
