"""
namespaces.py

Namespace constants, instance IRI minting and named graph IRIs shared by every stage.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    rdflib Namespace objects, SPARQL prefix block text and IRI helper functions.

HOW TO RUN
    Imported by other modules. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from urllib.parse import quote

from rdflib import Namespace
from rdflib.namespace import DCAT, DCTERMS, OWL, PROV, RDF, RDFS, SKOS, XSD

CORE = Namespace("https://example.org/okga/ontology/core#")
PHARMA = Namespace("https://example.org/okga/ontology/pharma#")
INSURANCE = Namespace("https://example.org/okga/ontology/insurance#")
LENDING = Namespace("https://example.org/okga/ontology/lending#")
DPROD = Namespace("https://ekgf.github.io/dprod/")
INSTANCE_BASE = "https://data.example.org/okga/"
INSTANCE = Namespace(INSTANCE_BASE)
GRAPH_BASE = INSTANCE_BASE + "graph/"

CORE_ONTOLOGY_IRI = "https://example.org/okga/ontology/core"
PHARMA_ONTOLOGY_IRI = "https://example.org/okga/ontology/pharma"
INSURANCE_ONTOLOGY_IRI = "https://example.org/okga/ontology/insurance"
LENDING_ONTOLOGY_IRI = "https://example.org/okga/ontology/lending"

PREFIX_BINDINGS = {
    "okg": CORE,
    "pharma": PHARMA,
    "ins": INSURANCE,
    "lend": LENDING,
    "id": INSTANCE,
    "rdf": RDF,
    "rdfs": RDFS,
    "owl": OWL,
    "xsd": XSD,
    "skos": SKOS,
    "dcat": DCAT,
    "prov": PROV,
    "dct": DCTERMS,
    "dprod": DPROD,
}

PROJECT_TERM_PATTERN = r"\b(?:okg|pharma|ins|lend):[A-Za-z]+\b"

SPARQL_PREFIX_BLOCK = "\n".join(
    f"PREFIX {prefix}: <{str(namespace)}>" for prefix, namespace in PREFIX_BINDINGS.items()
) + "\n"


def named_graph_iri(graph_name: str) -> str:
    return GRAPH_BASE + graph_name


def encode_iri_segment(value: str) -> str:
    return quote(str(value).strip(), safe="._-~")


def instance_iri(relative_path: str) -> str:
    return INSTANCE_BASE + relative_path


def expand_prefixed_name(name: str) -> str:
    if name.startswith("http://") or name.startswith("https://"):
        return name
    if ":" not in name:
        raise ValueError(f"Not a prefixed name: {name}")
    prefix, local = name.split(":", 1)
    if prefix not in PREFIX_BINDINGS:
        raise ValueError(f"Unknown prefix {prefix} in {name}")
    return str(PREFIX_BINDINGS[prefix]) + local


def compact_iri(iri: str) -> str:
    for prefix, namespace in PREFIX_BINDINGS.items():
        text = str(namespace)
        if iri.startswith(text) and prefix != "id":
            return f"{prefix}:{iri[len(text):]}"
    if iri.startswith(INSTANCE_BASE):
        return "id:" + iri[len(INSTANCE_BASE):]
    return iri
