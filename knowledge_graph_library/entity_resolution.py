"""
entity_resolution.py

Links source specific glossary terms (IDMC business terms and Confluence glossary rows)
to one canonical business term each.

Placement of methods
    Deterministic rules decide merges: equal normalized labels or a shared synonym, after
        a fixed spelling and abbreviation map (British to American spelling, ID to identifier).
    Similarity scoring (TF-IDF over character n-grams) only ranks candidate pairs that the
        rules did not merge. Pairs at or above the review threshold go to a steward queue.
        A score never merges anything on its own.
    Steward decisions from the adjudication log are applied as the only route by which a
        queued pair becomes a merge. Undecided pairs stay pending and stay separate.
    A language model is not used here. If one is configured, stage 4 may ask it to draft a
        harmonized definition for conflicting terms, and the draft goes to the review queue file.

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/glossary_rows.json
    domain_runs/<domain>/input_data/source_exports/idmc/idmc_catalog_export.json
    domain_runs/<domain>/input_data/steward_inputs/steward_adjudication_log.csv
    domain_runs/<domain>/input_data/steward_inputs/ground_truth_term_equivalence.json (scoring only)

EXPECTED OUTPUTS
    Canonical term graph (rdflib Dataset graph entity_resolution)
    term_crosswalk.csv, steward_review_queue.csv, conflicting_definitions.csv,
    entity_resolution_metrics.json under domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/

HOW TO RUN
    Called by pipeline_stages/stage_04_resolve_business_terms.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import itertools
import json
import re
from collections import defaultdict
from pathlib import Path

from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SKOS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from knowledge_graph_library.confluence_storage_format_parser import term_slug
from knowledge_graph_library.namespaces import CORE, instance_iri, named_graph_iri

SPELLING_MAP = {"randomisation": "randomization", "enrolment": "enrollment", "programme": "program",
                "harmonised": "harmonized"}
ABBREVIATION_MAP = {"id": "identifier", "ids": "identifiers"}


def normalize_label(label: str) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", label.casefold()).split()
    words = [SPELLING_MAP.get(w, w) for w in words]
    words = [ABBREVIATION_MAP.get(w, w) for w in words]
    return " ".join(words)


def normalize_definition(text: str) -> str:
    return " ".join(text.split()).casefold()


class UnionFind:
    def __init__(self, keys):
        self.parent = {k: k for k in keys}

    def find(self, key):
        while self.parent[key] != key:
            self.parent[key] = self.parent[self.parent[key]]
            key = self.parent[key]
        return key

    def union(self, a, b):
        root_a, root_b = self.find(a), self.find(b)
        if root_a != root_b:
            self.parent[max(root_a, root_b)] = min(root_a, root_b)


def _resolution_method(member: dict, others: list[dict]) -> str:
    if not others:
        return "singleton"
    if any(o["label"].casefold() == member["label"].casefold() for o in others):
        return "rule_exact_label"
    if any(normalize_label(o["label"]) == normalize_label(member["label"]) for o in others):
        return "rule_normalized_label"
    member_names = {normalize_label(n) for n in [member["label"]] + member["synonyms"]}
    for other in others:
        other_names = {normalize_label(n) for n in [other["label"]] + other["synonyms"]}
        if normalize_label(other["label"]) in member_names or normalize_label(member["label"]) in other_names:
            return "rule_synonym"
    return "steward_decision"


def source_term_records(glossary_rows: list[dict], idmc_export: dict) -> list[dict]:
    records = []
    for term in idmc_export["business_terms"]:
        records.append({"key": f"idmc:{term['term_id']}", "label": term["name"], "synonyms": [],
                        "definition": term["definition"], "current": True, "source": "IDMC",
                        "iri": instance_iri(f"term/idmc/{term['term_id']}")})
    for row in glossary_rows:
        records.append({"key": row["source_term_key"], "label": row["term"], "synonyms": row["synonyms"],
                        "definition": row["definition"], "current": row["page_status"] == "current",
                        "source": f"CONFLUENCE page {row['page_id']} version {row['page_version']}",
                        "iri": instance_iri(f"term/confluence/{row['page_id']}/v{row['page_version']}/{row['term_slug']}")})
    return records


def _read_adjudications(path: Path) -> dict:
    decisions = {}
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            pair = frozenset({normalize_label(row["LABEL_A"]), normalize_label(row["LABEL_B"])})
            decisions[pair] = row
    return decisions


def resolve_terms(glossary_rows: list[dict], idmc_export: dict, adjudication_log: Path,
                  review_threshold: float) -> dict:
    records = source_term_records(glossary_rows, idmc_export)
    by_key = {r["key"]: r for r in records}
    union_find = UnionFind(by_key)

    names_index = defaultdict(set)
    for record in records:
        names_index[normalize_label(record["label"])].add(record["key"])
    for record in records:
        for name in [record["label"]] + record["synonyms"]:
            for other_key in names_index[normalize_label(name)]:
                union_find.union(record["key"], other_key)

    def cluster_map():
        clusters = defaultdict(list)
        for key in by_key:
            clusters[union_find.find(key)].append(key)
        return clusters

    clusters = cluster_map()
    representatives = {root: sorted({normalize_label(by_key[k]["label"]) for k in keys}) for root, keys in clusters.items()}
    roots = sorted(representatives)
    corpus = [" ".join(representatives[root]) for root in roots]
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
    similarity = cosine_similarity(vectorizer.fit_transform(corpus))
    adjudications = _read_adjudications(adjudication_log)

    review_queue = []
    for i, j in itertools.combinations(range(len(roots)), 2):
        score = float(similarity[i, j])
        if score < review_threshold:
            continue
        labels_i, labels_j = representatives[roots[i]], representatives[roots[j]]
        decision_row = None
        for label_i in labels_i:
            for label_j in labels_j:
                decision_row = decision_row or adjudications.get(frozenset({label_i, label_j}))
        decision = decision_row["DECISION"] if decision_row else "pending"
        review_queue.append({"cluster_a_labels": "; ".join(labels_i), "cluster_b_labels": "; ".join(labels_j),
                             "similarity_score": round(score, 3), "decision": decision,
                             "decided_by": decision_row["DECIDED_BY"] if decision_row else "",
                             "rationale": decision_row["RATIONALE"] if decision_row else "",
                             "root_a": roots[i], "root_b": roots[j]})
    for item in review_queue:
        if item["decision"] == "accept":
            union_find.union(item["root_a"], item["root_b"])

    clusters = cluster_map()
    methods = {}
    for keys in clusters.values():
        for key in keys:
            methods[key] = _resolution_method(by_key[key], [by_key[k] for k in keys if k != key])
    canonical_terms = []
    for root, keys in sorted(clusters.items()):
        members = [by_key[k] for k in sorted(keys)]
        idmc_members = [m for m in members if m["key"].startswith("idmc:")]
        current_members = [m for m in members if m["current"]]
        canonical_label = (idmc_members[0]["label"] if idmc_members
                           else (current_members or members)[0]["label"])
        alt_labels = sorted({m["label"] for m in members} | {s for m in members for s in m["synonyms"]}
                            - {canonical_label})
        definitions = {}
        for member in members:
            if member["current"]:
                definitions.setdefault(normalize_definition(member["definition"]), (member["definition"], member["source"]))
        canonical_terms.append({"canonical_label": canonical_label,
                                "canonical_iri": instance_iri(f"term/canonical/{term_slug(canonical_label)}"),
                                "members": members, "alt_labels": alt_labels,
                                "distinct_current_definitions": list(definitions.values())})
    return {"canonical_terms": canonical_terms, "review_queue": review_queue, "methods": methods}


def build_resolution_graph(resolution: dict, dataset: Dataset) -> int:
    graph = dataset.graph(URIRef(named_graph_iri("entity_resolution")))
    for term in resolution["canonical_terms"]:
        canonical = URIRef(term["canonical_iri"])
        graph.add((canonical, RDF.type, CORE.CanonicalBusinessTerm))
        graph.add((canonical, RDF.type, CORE.BusinessTerm))
        graph.add((canonical, SKOS.prefLabel, Literal(term["canonical_label"])))
        graph.add((canonical, RDFS.label, Literal(term["canonical_label"])))
        for alt in term["alt_labels"]:
            graph.add((canonical, SKOS.altLabel, Literal(alt)))
        for member in term["members"]:
            member_iri = URIRef(member["iri"])
            graph.add((canonical, SKOS.exactMatch, member_iri))
            graph.add((member_iri, CORE.resolutionMethod, Literal(resolution["methods"][member["key"]])))
    return len(graph)


def score_against_ground_truth(resolution: dict, ground_truth_groups: dict) -> dict:
    predicted_pairs, truth_pairs = set(), set()
    for term in resolution["canonical_terms"]:
        keys = sorted(m["key"] for m in term["members"])
        predicted_pairs.update(itertools.combinations(keys, 2))
    for members in ground_truth_groups.values():
        truth_pairs.update(itertools.combinations(sorted(members), 2))
    true_positive = len(predicted_pairs & truth_pairs)
    precision = true_positive / len(predicted_pairs) if predicted_pairs else 1.0
    recall = true_positive / len(truth_pairs) if truth_pairs else 1.0
    return {"predicted_merge_pairs": len(predicted_pairs), "ground_truth_merge_pairs": len(truth_pairs),
            "correct_merge_pairs": true_positive, "pairwise_precision": round(precision, 4),
            "pairwise_recall": round(recall, 4),
            "missed_pairs": sorted(truth_pairs - predicted_pairs),
            "wrong_pairs": sorted(predicted_pairs - truth_pairs)}


def write_resolution_reports(resolution: dict, metrics: dict, output_folder: Path) -> None:
    output_folder.mkdir(parents=True, exist_ok=True)
    with open(output_folder / "term_crosswalk.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["canonical_label", "canonical_iri", "source_term_key", "source_label", "source",
                         "resolution_method", "is_current"])
        for term in resolution["canonical_terms"]:
            for member in term["members"]:
                writer.writerow([term["canonical_label"], term["canonical_iri"], member["key"], member["label"],
                                 member["source"], resolution["methods"][member["key"]], member["current"]])
    with open(output_folder / "steward_review_queue.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cluster_a_labels", "cluster_b_labels", "similarity_score", "decision", "decided_by", "rationale"])
        for item in sorted(resolution["review_queue"], key=lambda x: -x["similarity_score"]):
            writer.writerow([item["cluster_a_labels"], item["cluster_b_labels"], item["similarity_score"],
                             item["decision"], item["decided_by"], item["rationale"]])
    with open(output_folder / "conflicting_definitions.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["canonical_label", "definition", "stated_by"])
        for term in resolution["canonical_terms"]:
            if len(term["distinct_current_definitions"]) > 1:
                for text, source in term["distinct_current_definitions"]:
                    writer.writerow([term["canonical_label"], text, source])
    (output_folder / "entity_resolution_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
