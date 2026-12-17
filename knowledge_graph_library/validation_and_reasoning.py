"""
validation_and_reasoning.py

Builds the union of the ontology, source and entity resolution graphs, runs the
materialization rules in ontology/materialization_rules.yaml in order (each rule sees the
output of the rules before it), writes the derived triples to the named graph "inferred",
and validates the result against the SHACL shapes.

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_02_ontology/ontology_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_03_mapping/source_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/entity_resolution_named_graph.nq
    ontology/materialization_rules.yaml
    ontology/shacl_shapes/enterprise_metadata_shapes.ttl and the domain pack's shapes file

EXPECTED OUTPUTS
    Union rdflib Graph, inferred Dataset graph, SHACL result summary.

HOW TO RUN
    Called by pipeline_stages/stage_05_validate_reason_and_troubleshoot.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import yaml
from pyshacl import validate
from rdflib import Dataset, Graph, URIRef
from rdflib.namespace import RDF

from knowledge_graph_library.namespaces import PREFIX_BINDINGS, SPARQL_PREFIX_BLOCK, named_graph_iri

SH = "http://www.w3.org/ns/shacl#"


def load_union_graph(nquads_files: list[Path]) -> tuple[Graph, int]:
    dataset = Dataset()
    for path in nquads_files:
        dataset.parse(str(path), format="nquads")
    union = Graph()
    for prefix, namespace in PREFIX_BINDINGS.items():
        union.bind(prefix, namespace)
    quad_count = 0
    for s, p, o, _ in dataset.quads((None, None, None, None)):
        union.add((s, p, o))
        quad_count += 1
    return union, quad_count


def apply_materialization_rules(union: Graph, rules_file: Path) -> tuple[Dataset, list[dict]]:
    with open(rules_file, encoding="utf-8") as handle:
        rules = yaml.safe_load(handle)["rules"]
    inferred_dataset = Dataset()
    inferred = inferred_dataset.graph(URIRef(named_graph_iri("inferred")))
    report = []
    for rule in rules:
        new_triples = 0
        for triple in union.query(SPARQL_PREFIX_BLOCK + rule["construct"]):
            if triple not in union:
                union.add(triple)
                inferred.add(triple)
                new_triples += 1
        report.append({"rule_id": rule["rule_id"], "description": rule["description"], "new_triples": new_triples})
    return inferred_dataset, report


def load_shapes(shape_files: list[Path]) -> Graph:
    shapes = Graph()
    for shape_file in shape_files:
        shapes.parse(shape_file, format="turtle")
    return shapes


def run_shacl(data_graph: Graph, shapes: Graph) -> dict:
    conforms, results_graph, results_text = validate(data_graph, shacl_graph=shapes, inference="none",
                                                     abort_on_first=False, allow_warnings=True)
    results = []
    for result in results_graph.subjects(RDF.type, URIRef(SH + "ValidationResult")):
        def value(predicate):
            found = results_graph.value(result, URIRef(SH + predicate))
            return str(found) if found is not None else ""
        results.append({"focus_node": value("focusNode"), "severity": value("resultSeverity").replace(SH, ""),
                        "path": value("resultPath"), "message": value("resultMessage"),
                        "source_shape": value("sourceShape")})
    results.sort(key=lambda r: (r["severity"], r["message"], r["focus_node"]))
    by_severity = Counter(r["severity"] for r in results)
    return {"conforms": bool(conforms), "result_count": len(results), "by_severity": dict(by_severity),
            "results": results, "text_report": results_text}
