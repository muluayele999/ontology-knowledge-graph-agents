"""
evidence_bundle.py

Turns template query results into an evidence bundle: a numbered list of quads
(subject, predicate, object, named graph) with labels and the source system of each named
graph. The bundle is the only material a language model may phrase an answer from, and the
material the groundedness checker verifies claims against.

EXPECTED INPUTS
    Template, filled slot values, GraphStore, GraphLabelIndex.

EXPECTED OUTPUTS
    dict with "rows" (raw answer rows) and "evidence" (list of quad dicts with ids E1, E2, ...).

HOW TO RUN
    Imported by the agent.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from knowledge_graph_library.competency_query_templates import CompetencyTemplate, fill_sparql
from knowledge_graph_library.namespaces import SPARQL_PREFIX_BLOCK, expand_prefixed_name, named_graph_iri

PROVENANCE_QUERY = SPARQL_PREFIX_BLOCK + f"""
SELECT ?graph ?system WHERE {{
    GRAPH <{named_graph_iri('provenance')}> {{ ?graph okg:sourceSystemName ?system . }}
}}"""


def _resolve(position: str, row: dict):
    if position.startswith("?"):
        return row.get(position[1:])
    return {"type": "uri", "value": expand_prefixed_name(position)}


def source_systems_by_graph(store) -> dict:
    return {row["graph"]["value"]: row["system"]["value"] for row in store.select(PROVENANCE_QUERY)}


def build_evidence(template: CompetencyTemplate, slot_values: dict, store, label_index,
                   graph_sources: dict, maximum_quads: int) -> dict:
    rows = store.select(fill_sparql(template.sparql, slot_values))
    quads, seen = [], set()

    def add_quad(subject, predicate, obj, graph):
        if not all((subject, predicate, obj, graph)):
            return
        key = (subject["value"], predicate["value"], obj["type"], obj["value"], graph["value"])
        if key in seen or len(quads) >= maximum_quads:
            return
        seen.add(key)
        quads.append({
            "id": f"E{len(quads) + 1}",
            "subject": subject["value"], "subject_label": label_index.label_of(subject["value"]),
            "predicate": predicate["value"],
            "object": obj["value"], "object_is_iri": obj["type"] == "uri",
            "object_label": label_index.label_of(obj["value"]) if obj["type"] == "uri" else obj["value"],
            "object_datatype": obj.get("datatype", ""),
            "graph": graph["value"], "graph_source_system": graph_sources.get(graph["value"], "rule materialization"
                                                                              if graph["value"].endswith("/inferred") else ""),
        })

    for row in rows:
        for subject, predicate, obj, graph in template.evidence_quads:
            add_quad(_resolve(subject, row), _resolve(predicate, row), _resolve(obj, row), _resolve(graph, row))
    if template.extra_evidence:
        for row in store.select(fill_sparql(template.extra_evidence, slot_values)):
            add_quad(row.get("s"), row.get("p"), row.get("o"), row.get("g"))
    return {"rows": rows, "evidence": quads}


def evidence_for_language_model(evidence: list[dict]) -> list[dict]:
    return [{"id": q["id"], "subject": q["subject"], "subject_label": q["subject_label"],
             "predicate": q["predicate"], "object": q["object"], "object_label": q["object_label"],
             "source": q["graph_source_system"]} for q in evidence]
