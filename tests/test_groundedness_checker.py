"""
test_groundedness_checker.py

Unit tests for the groundedness checker: direct, path and chain claims, invented claims,
invented entity mentions, and invented quotations.

EXPECTED INPUTS
    None. Uses a small in memory label index stand in.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import re

from knowledge_graph_library.groundedness_checker import check_groundedness, claim_is_supported

FEEDS = "https://example.org/okga/ontology/core#feeds"
STEWARD = "https://example.org/okga/ontology/core#steward"
A, B, C = "https://data.example.org/okga/t/A", "https://data.example.org/okga/t/B", "https://data.example.org/okga/t/C"
PRODUCT, DANA, LAURA = ("https://data.example.org/okga/p/P", "https://data.example.org/okga/person/dana",
                        "https://data.example.org/okga/person/laura")


def _quad(i, s, p, o):
    return {"id": f"E{i}", "subject": s, "predicate": p, "object": o, "object_is_iri": True, "graph": "g"}


EVIDENCE = [_quad(1, A, FEEDS, B), _quad(2, B, FEEDS, C), _quad(3, PRODUCT, STEWARD, DANA)]


class SmallIndex:
    labels = {A: "Table A", B: "Table B", C: "Table C", PRODUCT: "Product P", DANA: "Dana Whitfield",
              LAURA: "Laura Kim"}

    def label_of(self, iri):
        return self.labels.get(iri, iri)

    def find_mentions(self, text):
        found = []
        for iri, label in self.labels.items():
            for match in re.finditer(re.escape(label), text):
                found.append({"text": label, "start": match.start(), "end": match.end(), "entities": [iri]})
        return found


def test_path_and_direct_claims():
    assert claim_is_supported({"subject": A, "predicate": "okg:feeds+", "object": C}, EVIDENCE)
    assert claim_is_supported({"subject": PRODUCT, "predicate": "okg:steward", "object": DANA, "evidence_ids": ["E3"]}, EVIDENCE)
    assert not claim_is_supported({"subject": C, "predicate": "okg:feeds+", "object": A}, EVIDENCE)
    assert not claim_is_supported({"subject": PRODUCT, "predicate": "okg:steward", "object": DANA, "evidence_ids": ["E9"]}, EVIDENCE)


def test_grounded_answer_passes_and_inventions_fail():
    good = {"answer_text": "Steward of Product P: Dana Whitfield.", "answer_labels": ["Dana Whitfield"],
            "claims": [{"subject": PRODUCT, "predicate": "okg:steward", "object": DANA}]}
    assert check_groundedness(good, EVIDENCE, SmallIndex(), [PRODUCT])["verdict"] == "grounded"
    invented_claim = dict(good, claims=good["claims"] + [{"subject": PRODUCT, "predicate": "okg:steward", "object": LAURA}],
                          answer_labels=["Dana Whitfield", "Laura Kim"])
    assert check_groundedness(invented_claim, EVIDENCE, SmallIndex(), [PRODUCT])["verdict"] == "rejected"
    invented_mention = dict(good, answer_text=good["answer_text"] + " Laura Kim also helps.")
    assert check_groundedness(invented_mention, EVIDENCE, SmallIndex(), [PRODUCT])["unsupported_mentions"] == ["Laura Kim"]
    invented_quote = dict(good, answer_text=good["answer_text"] + ' Policy says "stewards rotate every quarter".')
    assert check_groundedness(invented_quote, EVIDENCE, SmallIndex(), [PRODUCT])["verdict"] == "rejected"
