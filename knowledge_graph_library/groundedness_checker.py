"""
groundedness_checker.py

Deterministic check that a written answer says nothing the evidence bundle does not
support. An answer passes only when all of the following hold:

    1. Every claim is supported by the evidence:
         simple predicate      an evidence quad with the same subject, predicate and object
         predicate+ / predicate*   a path of that predicate through evidence quads
         p1/p2/p3              a chain through evidence quads in that order
       and every evidence id a claim cites exists in the bundle.
    2. Every answer label is the label (or literal value) of an object or subject of a
       supported claim.
    3. Every graph entity mentioned in the answer text is a slot entity, an entity in a
       supported claim, or an entity in the evidence bundle. Quoted literal values from
       supported claims are removed from the text before this scan, so the words inside a
       definition are not read as entity mentions.
    4. Every double quoted span of twelve or more characters in the answer text equals the
       literal value of a supported claim. Answers quote definitions, so an invented
       definition shows up as an unsupported quotation.

Known limit: an invented statement in free text that names no graph entity and is not
quoted is not detected by rule 3 or rule 4. Answers are therefore required to carry their
facts as claims, and the deterministic renderer never writes unclaimed facts.

The checker does not judge style or completeness. Completeness is scored separately
against gold answers.

EXPECTED INPUTS
    answer dict {answer_text, answer_labels, claims}, evidence list, GraphLabelIndex, slot IRIs.

EXPECTED OUTPUTS
    dict {verdict: "grounded" | "rejected", unsupported_claims, unsupported_labels, unsupported_mentions,
          unsupported_quotations}

HOW TO RUN
    Imported by the agent and by stage 8 (checker sensitivity test).

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re
from collections import defaultdict, deque

from knowledge_graph_library.namespaces import expand_prefixed_name


def _expand(term: str) -> str:
    try:
        return expand_prefixed_name(term)
    except ValueError:
        return term


def _edges(evidence: list[dict]) -> dict:
    by_predicate = defaultdict(lambda: defaultdict(set))
    for quad in evidence:
        by_predicate[quad["predicate"]][quad["subject"]].add(quad["object"])
    return by_predicate


def _reachable(edges_for_predicate: dict, start: str, allow_zero: bool) -> set[str]:
    seen = {start} if allow_zero else set()
    queue = deque([start])
    visited = {start}
    while queue:
        node = queue.popleft()
        for target in edges_for_predicate.get(node, ()):
            seen.add(target)
            if target not in visited:
                visited.add(target)
                queue.append(target)
    return seen


def claim_is_supported(claim: dict, evidence: list[dict], edges=None) -> bool:
    edges = edges or _edges(evidence)
    subject, obj = _expand(str(claim["subject"])), str(claim["object"])
    obj_expanded = _expand(obj)
    predicate = str(claim["predicate"])
    evidence_ids = {q["id"] for q in evidence}
    if any(cited not in evidence_ids for cited in claim.get("evidence_ids", [])):
        return False
    if "/" in predicate and not predicate.startswith("http"):
        frontier = {subject}
        for step in predicate.split("/"):
            step_edges = edges.get(_expand(step), {})
            frontier = {t for node in frontier for t in step_edges.get(node, ())}
        return obj in frontier or obj_expanded in frontier
    if predicate.endswith("+") or predicate.endswith("*"):
        base = _expand(predicate[:-1])
        reachable = _reachable(edges.get(base, {}), subject, predicate.endswith("*"))
        return obj in reachable or obj_expanded in reachable
    predicate = _expand(predicate)
    return obj in edges.get(predicate, {}).get(subject, set()) or obj_expanded in edges.get(predicate, {}).get(subject, set())


def check_groundedness(answer: dict, evidence: list[dict], label_index, slot_iris: list[str]) -> dict:
    edges = _edges(evidence)
    supported, unsupported_claims = [], []
    for claim in answer.get("claims", []):
        (supported if claim_is_supported(claim, evidence, edges) else unsupported_claims).append(claim)

    supported_values = set()
    supported_entities = set(slot_iris)
    for claim in supported:
        for position in ("subject", "object"):
            value = _expand(str(claim[position]))
            supported_entities.add(value)
            supported_values.add(value)
            supported_values.add(label_index.label_of(value))
            supported_values.add(str(claim[position]))
    evidence_entities = {q["subject"] for q in evidence} | {q["object"] for q in evidence if q["object_is_iri"]}

    unsupported_labels = [label for label in answer.get("answer_labels", []) if label not in supported_values]

    text = answer.get("answer_text", "")
    supported_literals = {" ".join(str(c["object"]).split()).casefold() for c in supported}
    unsupported_quotations = [quoted for quoted in re.findall(r'"([^"]{12,})"', text)
                              if " ".join(quoted.split()).casefold() not in supported_literals]
    literal_values = sorted((str(c["object"]) for c in supported if not str(c["object"]).startswith("http")),
                            key=len, reverse=True)
    for literal in literal_values:
        if len(literal) > 3:
            text = text.replace(literal, " ")
    unsupported_mentions = []
    for mention in label_index.find_mentions(text):
        if not set(mention["entities"]) & (supported_entities | evidence_entities):
            unsupported_mentions.append(mention["text"])

    grounded = not (unsupported_claims or unsupported_labels or unsupported_mentions or unsupported_quotations)
    return {"verdict": "grounded" if grounded else "rejected", "supported_claims": len(supported),
            "unsupported_claims": unsupported_claims, "unsupported_labels": unsupported_labels,
            "unsupported_mentions": unsupported_mentions, "unsupported_quotations": unsupported_quotations}
