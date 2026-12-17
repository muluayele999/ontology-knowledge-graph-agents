"""
declarative_mapping_engine.py

Executes YAML mapping specifications (in the spirit of R2RML and RML) that turn CSV and
JSON source exports into RDF quads in one named graph per source system. The mapping
logic lives in mappings/<domain>/*.yaml. This module only interprets it, so a change to how a
source is represented is a reviewed YAML change and not a code change.

Template language used inside the YAML files
    {FIELD}              value of a column or JSON key
    {a.b}                nested JSON key
    {_parent.FIELD}      key on the enclosing JSON record when the iterator descends into a list
    {FIELD[*]}           one output per element of a list value
    {FIELD|slug}         lower case, non alphanumerics replaced with hyphens
    {FIELD|upper}        upper case
A rendered value that is empty causes that triple to be skipped, so optional source
fields never produce blank or placeholder nodes.

EXPECTED INPUTS
    mappings/<domain>/*.yaml and the source files they reference (paths relative to the
    domain workspace, domain_runs/<domain>/, which the stage passes in as the root)

EXPECTED OUTPUTS
    rdflib Dataset with one graph per mapping file, plus a provenance graph that records
    which file and source system each named graph came from

HOW TO RUN
    Called by pipeline_stages/stage_03_map_sources_to_named_graphs.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import itertools
import json
import re
from pathlib import Path

import yaml
from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from knowledge_graph_library.namespaces import (CORE, encode_iri_segment, expand_prefixed_name, instance_iri,
                                                named_graph_iri)

PLACEHOLDER_PATTERN = re.compile(r"\{([^{}]+)\}")
TRUE_VALUES = {"yes", "true", "y", "1"}
PROVENANCE_GRAPH_NAME = "provenance"


def _lookup(record: dict, dotted_path: str):
    cursor = record
    for part in dotted_path.split("."):
        if isinstance(cursor, dict) and part in cursor:
            cursor = cursor[part]
        else:
            return None
    return cursor


def _apply_transform(value: str, transform: str | None) -> str:
    if transform is None:
        return value
    if transform == "slug":
        return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    if transform == "upper":
        return value.upper()
    if transform == "lower":
        return value.lower()
    raise ValueError(f"Unknown transform {transform}")


def render_template(template: str, record: dict, encode_for_iri: bool) -> list[str]:
    placeholders = PLACEHOLDER_PATTERN.findall(template)
    if not placeholders:
        return [template]
    choices = []
    for placeholder in placeholders:
        expression, _, transform = placeholder.partition("|")
        transform = transform or None
        is_list = expression.endswith("[*]")
        path = expression[:-3] if is_list else expression
        raw = _lookup(record, path)
        values = raw if (is_list and isinstance(raw, list)) else ([raw] if not is_list else [])
        rendered = []
        for value in values:
            if value is None:
                continue
            text = _apply_transform(str(value).strip(), transform)
            if text == "":
                continue
            rendered.append(encode_iri_segment(text) if encode_for_iri else text)
        if not rendered:
            return []
        choices.append(rendered)
    outputs = []
    for combination in itertools.product(*choices):
        text = template
        for placeholder, value in zip(placeholders, combination):
            text = text.replace("{" + placeholder + "}", value, 1)
        outputs.append(text)
    return outputs


def _iterate_json(payload, iterator: str) -> list[dict]:
    records = [{"_root": payload, **(payload if isinstance(payload, dict) else {})}]
    if not iterator:
        return records
    for segment in iterator.split("."):
        is_list = segment.endswith("[*]")
        key = segment[:-3] if is_list else segment
        next_records = []
        for record in records:
            value = record.get(key)
            if value is None:
                continue
            items = value if is_list else [value]
            for item in items:
                child = dict(item) if isinstance(item, dict) else {"value": item}
                child["_parent"] = record
                next_records.append(child)
        records = next_records
    return records


def load_records(source_root_folder: Path, source: dict) -> list[dict]:
    path = source_root_folder / source["file"]
    if source.get("format", "csv") == "csv":
        with open(path, newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    if isinstance(payload, list):
        payload = {"records": payload}
        iterator = source.get("iterator") or "records[*]"
    else:
        iterator = source.get("iterator", "")
    return _iterate_json(payload, iterator)


def _make_literal(value: str, datatype: str | None, language: str | None) -> Literal:
    if language:
        return Literal(value, lang=language)
    if not datatype:
        return Literal(value)
    datatype_iri = URIRef(expand_prefixed_name(datatype))
    if datatype_iri == XSD.integer:
        return Literal(int(float(value)), datatype=XSD.integer)
    if datatype_iri == XSD.boolean:
        return Literal(value.casefold() in TRUE_VALUES, datatype=XSD.boolean)
    if datatype_iri == XSD.decimal:
        return Literal(value, datatype=XSD.decimal)
    return Literal(value, datatype=datatype_iri)


class DeclarativeMappingEngine:
    def __init__(self, source_root_folder: Path):
        self.source_root_folder = source_root_folder

    def run_mapping_file(self, mapping_file: Path, dataset: Dataset) -> dict:
        with open(mapping_file, encoding="utf-8") as handle:
            specification = yaml.safe_load(handle)
        return self.run_specification(specification, dataset, mapping_file.name)

    def run_specification(self, specification: dict, dataset: Dataset, label: str = "inline") -> dict:
        graph_iri = URIRef(named_graph_iri(specification["named_graph"]))
        graph = dataset.graph(graph_iri)
        before = len(graph)
        records_seen = 0
        source_files = []
        for mapping in specification["mappings"]:
            records = load_records(self.source_root_folder, mapping["source"])
            records_seen += len(records)
            source_files.append(mapping["source"]["file"])
            for record in records:
                for rule in mapping["rules"]:
                    self._apply_rule(rule, record, graph)
        provenance = dataset.graph(URIRef(named_graph_iri(PROVENANCE_GRAPH_NAME)))
        provenance.add((graph_iri, RDF.type, PROV.Entity))
        provenance.add((graph_iri, CORE.sourceSystemName, Literal(specification.get("source_system_name", ""))))
        provenance.add((graph_iri, DCTERMS.source, Literal(label)))
        for source_file in sorted(set(source_files)):
            provenance.add((graph_iri, PROV.wasDerivedFrom, URIRef(instance_iri("source-file/" + source_file))))
        return {"mapping_file": label, "named_graph": str(graph_iri), "records": records_seen,
                "triples_added": len(graph) - before}

    def _apply_rule(self, rule: dict, record: dict, graph) -> None:
        subjects = [URIRef(instance_iri(s)) for s in render_template(rule["subject"], record, encode_for_iri=True)]
        if not subjects:
            return
        for subject in subjects:
            for class_name in rule.get("classes", []):
                graph.add((subject, RDF.type, URIRef(expand_prefixed_name(class_name))))
            for prop in rule.get("properties", []):
                predicate = URIRef(expand_prefixed_name(prop["predicate"]))
                if "object" in prop:
                    for target in render_template(prop["object"], record, encode_for_iri=True):
                        graph.add((subject, predicate, URIRef(instance_iri(target))))
                elif "object_iri" in prop:
                    graph.add((subject, predicate, URIRef(expand_prefixed_name(prop["object_iri"]))))
                else:
                    for value in render_template(prop["literal"], record, encode_for_iri=False):
                        graph.add((subject, predicate,
                                   _make_literal(value, prop.get("datatype"), prop.get("language"))))
