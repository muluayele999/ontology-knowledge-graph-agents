"""
graph_label_index.py

Builds a label index from the graph itself (rdfs:label, skos:prefLabel and skos:altLabel
of every typed instance IRI; ontology vocabulary such as the label "steward" is excluded) and uses it to link mentions in a question to graph entities of a
required class. Linking is longest match first with word boundaries, so
"Adverse Event Signal Input" links to the data product and not to the term "Adverse Event".

The same index is used by the groundedness checker to find every entity a written answer
mentions.

EXPECTED INPUTS
    A GraphStore holding the loaded graph.

EXPECTED OUTPUTS
    GraphLabelIndex with link_mentions(), entities_of_class(), label_of() and types_of().

HOW TO RUN
    Imported by the agent, the checker and the comparison arms.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re
from collections import defaultdict

from knowledge_graph_library.namespaces import INSTANCE_BASE, SPARQL_PREFIX_BLOCK, compact_iri, expand_prefixed_name

LABEL_QUERY = SPARQL_PREFIX_BLOCK + """
SELECT DISTINCT ?entity ?label ?type ?labelKind WHERE {
    ?entity a ?type .
    { ?entity rdfs:label ?label . BIND ("label" AS ?labelKind) }
    UNION
    { ?entity skos:prefLabel ?label . BIND ("label" AS ?labelKind) }
    UNION
    { ?entity skos:altLabel ?label . BIND ("alt" AS ?labelKind) }
    FILTER (isIRI(?entity) && STRSTARTS(STR(?entity), "%s"))
}""" % INSTANCE_BASE

EXCLUDED_TYPES_FOR_MENTIONS = {"okg:DefinitionStatement"}


class GraphLabelIndex:
    def __init__(self, store):
        self.types = defaultdict(set)
        self.primary_label = {}
        self.entities_by_label = defaultdict(set)
        for row in store.select(LABEL_QUERY):
            entity = row["entity"]["value"]
            label = row["label"]["value"].strip()
            self.types[entity].add(compact_iri(row["type"]["value"]))
            if row["labelKind"]["value"] == "label" and entity not in self.primary_label:
                self.primary_label[entity] = label
            if len(label) >= 2:
                self.entities_by_label[label.casefold()].add(entity)
        for entity in self.types:
            self.primary_label.setdefault(entity, entity)
        labels = sorted(self.entities_by_label, key=len, reverse=True)
        self._pattern = re.compile(
            r"(?<![\w])(" + "|".join(re.escape(label) for label in labels) + r")(?![\w])", re.IGNORECASE)

    def label_of(self, iri: str) -> str:
        return self.primary_label.get(iri, iri)

    def types_of(self, iri: str) -> set[str]:
        return self.types.get(iri, set())

    def entities_of_class(self, compact_class: str) -> list[str]:
        return sorted(e for e, t in self.types.items() if compact_class in t)

    def find_mentions(self, text: str) -> list[dict]:
        mentions = []
        for match in self._pattern.finditer(text):
            entities = {e for e in self.entities_by_label[match.group(1).casefold()]
                        if not (self.types_of(e) & EXCLUDED_TYPES_FOR_MENTIONS)}
            if entities:
                mentions.append({"text": match.group(1), "start": match.start(), "end": match.end(),
                                 "entities": sorted(entities)})
        return mentions

    def link_mentions(self, text: str, wanted_classes: list[str]) -> list[dict]:
        wanted = set(wanted_classes)
        linked = []
        for mention in self.find_mentions(text):
            for entity in mention["entities"]:
                matched_classes = self.types_of(entity) & wanted
                if matched_classes:
                    linked.append({"iri": entity, "text": mention["text"], "class": sorted(matched_classes)[0]})
        return linked


def expand_class(compact_class: str) -> str:
    return expand_prefixed_name(compact_class)
