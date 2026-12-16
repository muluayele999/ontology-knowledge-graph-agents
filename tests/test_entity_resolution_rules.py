"""
test_entity_resolution_rules.py

Unit tests for term normalization and for the rule that a similarity score never merges
terms without a steward decision.

EXPECTED INPUTS
    None. Writes a small adjudication log to a pytest temporary folder.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from knowledge_graph_library.entity_resolution import normalize_label, resolve_terms


def _row(term, synonyms=(), page="1", status="current", definition="A definition of the term."):
    return {"source_term_key": f"confluence:{page}:{term}", "term_slug": term.lower().replace(" ", "-"), "page_id": page,
            "page_version": 1, "page_status": status, "term": term, "definition": definition,
            "synonyms": list(synonyms)}


def test_normalize_label_handles_spelling_and_abbreviation():
    assert normalize_label("Randomisation Date") == "randomization date"
    assert normalize_label("Subject ID") == "subject identifier"


def test_similar_terms_wait_for_steward(tmp_path):
    log = tmp_path / "log.csv"
    log.write_text("LABEL_A,LABEL_B,DECISION,DECIDED_BY,RATIONALE\n", encoding="utf-8")
    idmc = {"business_terms": [{"term_id": "BT-1", "name": "Enrolled Subject Count", "definition": "Count of subjects."}]}
    rows = [_row("Enrolled Subject"), _row("DOB", ["Date of Birth"]), _row("Date of Birth", page="2")]
    result = resolve_terms(rows, idmc, log, review_threshold=0.3)
    groups = [sorted(m["key"] for m in t["members"]) for t in result["canonical_terms"]]
    assert ["confluence:1:DOB", "confluence:2:Date of Birth"] in groups
    assert ["confluence:1:Enrolled Subject"] in groups
    assert any(item["decision"] == "pending" for item in result["review_queue"])
