"""
text_to_sparql_and_managed_graphrag_arms.py

Two comparison arms that need a live model or AWS service, and therefore report
"not run" in the offline default configuration.

Text-to-SPARQL arm
    A language model writes the SPARQL itself from an ontology summary, with the linked
    slot IRIs supplied. Before execution the query must parse, must be a SELECT, must not
    use SERVICE or update keywords, and may use only okg: and domain module terms declared in the
    ontology. Rejected queries count as failures.

Managed GraphRAG arm
    Bedrock Knowledge Bases with Neptune Analytics as the GraphRAG store, built over the
    documents exported in stage 6 and synced from S3. retrieve_and_generate returns text;
    answer labels are recovered by finding entity names of the expected type in that text.

EXPECTED INPUTS
    LanguageModel (text-to-SPARQL); knowledge base id and model ARN (managed GraphRAG).

EXPECTED OUTPUTS
    Answer label lists per question, with the generated query or response text for audit.

HOW TO RUN
    Used by stage 8.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re

from rdflib import Graph
from rdflib.namespace import OWL, RDF, RDFS
from rdflib.plugins.sparql import prepareQuery

from knowledge_graph_library.namespaces import (PREFIX_BINDINGS, PROJECT_TERM_PATTERN, SPARQL_PREFIX_BLOCK, compact_iri,
                                                expand_prefixed_name)

FORBIDDEN_KEYWORDS = re.compile(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|SERVICE)\b", re.IGNORECASE)


def ontology_summary(core_file, domain_module_file) -> tuple[str, set[str]]:
    graph = Graph().parse(core_file, format="turtle").parse(domain_module_file, format="turtle")
    lines, declared = ["Classes:"], set()
    for cls in sorted(graph.subjects(RDF.type, OWL.Class)):
        if str(cls).startswith("https://example.org/okga/"):
            declared.add(compact_iri(str(cls)))
            lines.append(f"  {compact_iri(str(cls))}  {graph.value(cls, RDFS.comment) or ''}".rstrip())
    lines.append("Properties (domain -> range):")
    for kind in (OWL.ObjectProperty, OWL.DatatypeProperty):
        for prop in sorted(graph.subjects(RDF.type, kind)):
            if str(prop).startswith("https://example.org/okga/"):
                declared.add(compact_iri(str(prop)))
                domain, range_ = graph.value(prop, RDFS.domain), graph.value(prop, RDFS.range)
                lines.append(f"  {compact_iri(str(prop))}  {compact_iri(str(domain)) if domain else '?'} -> "
                             f"{compact_iri(str(range_)) if range_ else '?'}")
    lines.append("Also available: rdfs:label on every entity, skos:prefLabel, skos:altLabel and skos:exactMatch on "
                 "business terms, okg:feeds for direct table lineage (use okg:feeds+ for transitive lineage).")
    lines.append("Prefixes: " + ", ".join(f"{p}: <{n}>" for p, n in PREFIX_BINDINGS.items()))
    return "\n".join(lines), declared


def validate_generated_sparql(query_text: str, declared_terms: set[str]) -> tuple[bool, str, str]:
    body = re.sub(r"^\s*PREFIX[^\n]*\n", "", query_text, flags=re.IGNORECASE | re.MULTILINE)
    full = SPARQL_PREFIX_BLOCK + body
    if FORBIDDEN_KEYWORDS.search(body):
        return False, "query uses an update or SERVICE keyword", full
    try:
        parsed = prepareQuery(full)
    except Exception as error:
        return False, f"query does not parse: {str(error)[:200]}", full
    if parsed.algebra.name != "SelectQuery":
        return False, "query is not a SELECT", full
    used = set(re.findall(PROJECT_TERM_PATTERN, body))
    undeclared = sorted(t for t in used if t not in declared_terms)
    if undeclared:
        return False, f"query uses terms not in the ontology: {', '.join(undeclared)}", full
    return True, "", full


def run_text_to_sparql(question: str, slot_hints: dict, language_model, store, label_index, summary: str,
                       declared_terms: set[str]) -> dict:
    hints = "\n".join(f"  {slot}: {label} = <{iri}>" for slot, (label, iri) in slot_hints.items())
    prompt_summary = summary + ("\nEntities named in the question:\n" + hints if hints else "")
    generated = language_model.generate_sparql(question, prompt_summary)
    valid, reason, full = validate_generated_sparql(generated, declared_terms)
    if not valid:
        return {"answer_labels": [], "valid_query": False, "rejection_reason": reason, "query": generated}
    try:
        rows = store.select(full)
    except Exception as error:
        return {"answer_labels": [], "valid_query": False, "rejection_reason": f"execution failed: {str(error)[:200]}",
                "query": generated}
    labels = set()
    for row in rows:
        if "answerLabel" in row:
            labels.add(row["answerLabel"]["value"])
        elif "answer" in row:
            value = row["answer"]["value"]
            labels.add(label_index.label_of(value) if row["answer"]["type"] == "uri" else value)
    return {"answer_labels": sorted(labels), "valid_query": True, "rejection_reason": "", "query": generated}


INFERENCE_PROFILE_PREFIXES = ("us.", "eu.", "apac.", "jp.", "au.", "global.")


def model_arn_for(region_name: str, model_id: str, account_id: str | None = None) -> str:
    if model_id.startswith("arn:"):
        return model_id
    if model_id.startswith(INFERENCE_PROFILE_PREFIXES):
        if account_id is None:
            import boto3
            account_id = boto3.client("sts", region_name=region_name).get_caller_identity()["Account"]
        return f"arn:aws:bedrock:{region_name}:{account_id}:inference-profile/{model_id}"
    return f"arn:aws:bedrock:{region_name}::foundation-model/{model_id}"


class ManagedGraphRagArm:
    def __init__(self, region_name: str, knowledge_base_id: str, model_id: str, client=None):
        if client is None:
            import boto3
            client = boto3.client("bedrock-agent-runtime", region_name=region_name)
        self.client = client
        self.knowledge_base_id = knowledge_base_id
        self.model_arn = model_arn_for(region_name, model_id)

    def ask(self, question: str) -> str:
        response = self.client.retrieve_and_generate(
            input={"text": question},
            retrieveAndGenerateConfiguration={"type": "KNOWLEDGE_BASE", "knowledgeBaseConfiguration": {
                "knowledgeBaseId": self.knowledge_base_id, "modelArn": self.model_arn}})
        return response["output"]["text"]


def labels_from_free_text(text: str, answer_class: str, label_index, slot_iris: list[str]) -> list[str]:
    if answer_class == "literal":
        return sorted({m.strip() for m in re.findall(r'"([^"]{12,})"', text)})
    found = set()
    for mention in label_index.find_mentions(text):
        for entity in mention["entities"]:
            if answer_class in label_index.types_of(entity) and entity not in slot_iris:
                found.add(label_index.label_of(entity))
    return sorted(found)


def expand(term: str) -> str:
    return expand_prefixed_name(term)
