"""
property_graph_projection.py

Projects the RDF instance graph into a labeled property graph and writes it in the Amazon
Neptune openCypher bulk load CSV format (one node file per label, one edge file). The same
CSV files are then loaded into an embedded Kuzu database so the openCypher form of the
competency queries can be run and compared with the SPARQL answers on a laptop.

Projection rules
    node label     the most specific class of the node by a fixed priority list: core classes
                   first, then the domain pack's classes
    node fields    iri (string key), name (rdfs:label, skos:prefLabel or definition text),
                   and the integer fields the domain pack names (phaseNumber for studies,
                   policyYear for policies, originationYear for loans)
    edge label     local name of the object property; inverse properties materialized for
                   RDF consumers (columnOf, derivedFromTable, prov:wasDerivedFrom) are dropped
    not projected  literals other than the fields above, named graph membership, provenance

What the projection loses is recorded in docs/decision_records/ADR-001: named graph
provenance per edge, multi-typing, and language tags. Those are the reasons RDF stays the
system of record.

EXPECTED INPUTS
    rdflib Graph of instance data (source, entity resolution and inferred graphs) and the
    active DomainPack.

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_opencypher_bulk_load/nodes_<Label>.csv
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_opencypher_bulk_load/edges.csv
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/kuzu_property_graph/ (embedded database)

HOW TO RUN
    Called by pipeline_stages/stage_06_load_graph_store_and_project.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import shutil
from collections import defaultdict
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SKOS

from knowledge_graph_library.namespaces import CORE

CORE_LABEL_PRIORITY = [
    CORE.CanonicalBusinessTerm, CORE.BusinessTerm, CORE.DataProduct, CORE.DatabaseTable, CORE.TableColumn,
    CORE.DatabaseSchema, CORE.Database, CORE.InformationSystem, CORE.Person, CORE.IntegrationTask,
    CORE.ClassificationTag, CORE.DataQualityRule, CORE.DefinitionStatement, CORE.DocumentPageVersion,
    CORE.BusinessGlossary,
]
DROPPED_PREDICATES = {CORE.columnOf, CORE.derivedFromTable, URIRef("http://www.w3.org/ns/prov#wasDerivedFrom")}


def _local_name(iri) -> str:
    text = str(iri)
    return text.rsplit("#", 1)[-1] if "#" in text else text.rsplit("/", 1)[-1]


def project(graph: Graph, pack) -> tuple[dict, list]:
    nodes = {}
    for label_class in CORE_LABEL_PRIORITY + list(pack.projection_classes):
        for subject in graph.subjects(RDF.type, label_class):
            if subject in nodes or not isinstance(subject, URIRef):
                continue
            name = (graph.value(subject, RDFS.label) or graph.value(subject, SKOS.prefLabel)
                    or graph.value(subject, CORE.definitionText) or Literal(_local_name(subject)))
            fields = {"iri": str(subject), "name": str(name)}
            for predicate, field_name in pack.projection_integer_fields.items():
                value = graph.value(subject, predicate)
                if value is not None:
                    fields[field_name] = int(value)
            nodes[subject] = {"label": _local_name(label_class), "fields": fields}
    edges = []
    for subject, predicate, obj in sorted(graph):
        if predicate == RDF.type or predicate in DROPPED_PREDICATES:
            continue
        if subject in nodes and obj in nodes:
            edges.append({"from": str(subject), "to": str(obj), "label": _local_name(predicate)})
    return nodes, edges


def write_neptune_opencypher_csv(nodes: dict, edges: list, output_folder: Path) -> dict:
    if output_folder.exists():
        shutil.rmtree(output_folder)
    output_folder.mkdir(parents=True)
    by_label = defaultdict(list)
    for node in nodes.values():
        by_label[node["label"]].append(node["fields"])
    for label, rows in sorted(by_label.items()):
        extra = sorted({k for r in rows for k in r} - {"iri", "name"})
        with open(output_folder / f"nodes_{label}.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["~id", "~label", "iri:String", "name:String"] + [f"{k}:Int" for k in extra])
            for row in sorted(rows, key=lambda r: r["iri"]):
                writer.writerow([row["iri"], label, row["iri"], row["name"]] + [row.get(k, "") for k in extra])
    with open(output_folder / "edges.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["~id", "~from", "~to", "~label"])
        for index, edge in enumerate(edges, start=1):
            writer.writerow([f"edge-{index:06d}", edge["from"], edge["to"], edge["label"]])
    return {"node_labels": len(by_label), "nodes": len(nodes), "edges": len(edges)}


def load_csv_into_kuzu(csv_folder: Path, database_folder: Path):
    import kuzu
    if database_folder.exists():
        if database_folder.is_dir():
            shutil.rmtree(database_folder)
        else:
            database_folder.unlink()
    database = kuzu.Database(str(database_folder))
    connection = kuzu.Connection(database)
    label_of_node = {}
    for node_file in sorted(csv_folder.glob("nodes_*.csv")):
        with open(node_file, newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            rows = list(reader)
        label = node_file.stem.replace("nodes_", "")
        extra = [h.split(":")[0] for h in header[4:]]
        columns = ", ".join(["iri STRING", "name STRING"] + [f"{e} INT64" for e in extra])
        connection.execute(f"CREATE NODE TABLE `{label}`({columns}, PRIMARY KEY (iri))")
        for row in rows:
            parameters = {"iri": row[2], "name": row[3]}
            assignments = ["iri: $iri", "name: $name"]
            for name, value in zip(extra, row[4:]):
                if value != "":
                    parameters[name] = int(value)
                    assignments.append(f"{name}: ${name}")
            connection.execute(f"CREATE (:`{label}` {{{', '.join(assignments)}}})", parameters)
            label_of_node[row[0]] = label
    with open(csv_folder / "edges.csv", newline="", encoding="utf-8") as handle:
        edges = list(csv.DictReader(handle))
    pairs = defaultdict(set)
    for edge in edges:
        pairs[edge["~label"]].add((label_of_node[edge["~from"]], label_of_node[edge["~to"]]))
    for relationship, endpoints in sorted(pairs.items()):
        connection.execute(f"CREATE REL TABLE `{relationship}`("
                           + ", ".join(f"FROM `{a}` TO `{b}`" for a, b in sorted(endpoints)) + ")")
    for edge in edges:
        source_label, target_label = label_of_node[edge["~from"]], label_of_node[edge["~to"]]
        connection.execute(f"MATCH (a:`{source_label}` {{iri: $source}}), (b:`{target_label}` {{iri: $target}}) "
                           f"CREATE (a)-[:`{edge['~label']}`]->(b)", {"source": edge["~from"], "target": edge["~to"]})
    return database, connection


def run_cypher(connection, query: str, parameters: dict) -> list[str]:
    result = connection.execute(query, parameters)
    answers = []
    while result.has_next():
        answers.append(str(result.get_next()[0]))
    return sorted(set(answers))
