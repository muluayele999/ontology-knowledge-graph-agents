"""
test_declarative_mapping_engine.py

Unit tests for the YAML mapping interpreter: CSV and JSON sources, list expansion, parent
access in nested iterators, typed literals, and skipping of empty values.

EXPECTED INPUTS
    None. Writes small source files to a pytest temporary folder.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json

from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import XSD

from knowledge_graph_library.declarative_mapping_engine import DeclarativeMappingEngine, render_template
from knowledge_graph_library.namespaces import CORE, instance_iri


def test_render_template_expands_lists_and_skips_empty():
    record = {"a": "X", "items": ["1", "2"], "empty": ""}
    assert render_template("t/{a}/{items[*]}", record, encode_for_iri=True) == ["t/X/1", "t/X/2"]
    assert render_template("t/{empty}", record, encode_for_iri=True) == []
    assert render_template("{a|slug}", {"a": "Subject ID"}, encode_for_iri=False) == ["subject-id"]


def test_csv_and_nested_json_mapping(tmp_path):
    (tmp_path / "tables.csv").write_text("DB,SCHEMA,NAME,ROWS\nCLIN,RAW,T1,10\nCLIN,RAW,T2,\n", encoding="utf-8")
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [
        {"id": "T9", "steward": "", "maps": [{"from": "CLIN.RAW.T1.A", "to": "CLIN.RAW.T2.B"}]}]}), encoding="utf-8")
    specification = {"named_graph": "test", "mappings": [
        {"source": {"file": "tables.csv", "format": "csv"},
         "rules": [{"subject": "table/{DB}.{SCHEMA}.{NAME}", "classes": ["okg:DatabaseTable"],
                    "properties": [{"predicate": "okg:rowCount", "literal": "{ROWS}", "datatype": "xsd:integer"}]}]},
        {"source": {"file": "tasks.json", "format": "json", "iterator": "tasks[*].maps[*]"},
         "rules": [{"subject": "column/{from}", "properties": [
             {"predicate": "okg:columnFeeds", "object": "column/{to}"},
             {"predicate": "okg:identifier", "literal": "{_parent.id}"},
             {"predicate": "okg:steward", "object": "person/{_parent.steward}"}]}]}]}
    dataset = Dataset()
    result = DeclarativeMappingEngine(tmp_path).run_specification(specification, dataset)
    graph = dataset.graph(URIRef(result["named_graph"]))
    t1 = URIRef(instance_iri("table/CLIN.RAW.T1"))
    assert (t1, CORE.rowCount, Literal(10, datatype=XSD.integer)) in graph
    assert not list(graph.triples((URIRef(instance_iri("table/CLIN.RAW.T2")), CORE.rowCount, None)))
    column = URIRef(instance_iri("column/CLIN.RAW.T1.A"))
    assert (column, CORE.columnFeeds, URIRef(instance_iri("column/CLIN.RAW.T2.B"))) in graph
    assert (column, CORE.identifier, Literal("T9")) in graph
    assert not list(graph.triples((column, CORE.steward, None)))
