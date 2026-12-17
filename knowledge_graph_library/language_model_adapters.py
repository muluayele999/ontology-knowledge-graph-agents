"""
language_model_adapters.py

One interface over three language model providers:

    DeterministicStandIn   no model. Rule based question classification, and the agent's own
                           template renderer writes the answer. Runs offline with no keys.
    OllamaLanguageModel    a local open model served by Ollama, structured output through
                           the JSON schema "format" field of /api/chat.
    BedrockLanguageModel   Amazon Bedrock Converse API with a forced tool call, so the model
                           must return arguments that match a JSON schema.

What a language model is allowed to do in this repository
    classify a question to one competency template and point at the slot mentions
    phrase an answer from a supplied evidence bundle, citing evidence ids per claim
    draft SPARQL for the text-to-SPARQL comparison arm (validated before it runs)
    read retrieved chunks in the vector retrieval comparison arm
    draft a harmonized definition for a steward to review
Every output is checked by deterministic code before it is used.

EXPECTED INPUTS
    Settings dictionary. For Ollama a running server. For Bedrock AWS credentials and model access.

EXPECTED OUTPUTS
    LanguageModel instances.

HOW TO RUN
    Imported by the agent and stages 4, 7 and 8.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json

import requests

from knowledge_graph_library.deterministic_question_classifier import classify_question_by_rules

CLASSIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "template_id": {"type": "string", "description": "One of the template ids, or NONE if no template answers the question"},
        "slot_mentions": {"type": "object", "additionalProperties": {"type": "string"},
                          "description": "Map of slot name to the exact words in the question that name it"},
    },
    "required": ["template_id", "slot_mentions"],
}

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer_text": {"type": "string"},
        "answer_labels": {"type": "array", "items": {"type": "string"}},
        "claims": {"type": "array", "items": {
            "type": "object",
            "properties": {"subject": {"type": "string"}, "predicate": {"type": "string"},
                           "object": {"type": "string"}, "evidence_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["subject", "predicate", "object", "evidence_ids"]}},
    },
    "required": ["answer_text", "answer_labels", "claims"],
}

SPARQL_SCHEMA = {"type": "object", "properties": {"sparql": {"type": "string"}}, "required": ["sparql"]}
LABELS_SCHEMA = {"type": "object", "properties": {"answer_labels": {"type": "array", "items": {"type": "string"}}},
                 "required": ["answer_labels"]}
DEFINITION_SCHEMA = {"type": "object", "properties": {"definition": {"type": "string"}}, "required": ["definition"]}

CLASSIFY_INSTRUCTIONS = (
    "You route questions about an enterprise data catalog to query templates. Pick the single template whose "
    "title answers the question. If none answers it, return NONE. For each slot of the chosen template, copy the "
    "exact words from the question that name the entity. Do not answer the question.")
ANSWER_INSTRUCTIONS = (
    "Answer the question using only the numbered evidence quads. Every fact in answer_text must appear as a claim. "
    "Each claim uses IRIs exactly as they appear in the evidence and lists the evidence ids that support it. "
    "answer_labels lists the label of every answer entity, or the literal text for definitions. "
    "If the evidence is empty, say that the knowledge graph holds no matching facts and return no claims.")
SPARQL_INSTRUCTIONS = (
    "Write one SPARQL 1.1 SELECT query that answers the question against the ontology summary provided. "
    "Return the answer entities as ?answer and their labels as ?answerLabel. Use only classes and properties "
    "listed in the summary. Do not write updates.")
READER_INSTRUCTIONS = (
    "Using only the text passages, list the answers to the question. Return labels exactly as written in the "
    "passages. If the passages do not contain the answer, return an empty list.")
DEFINITION_INSTRUCTIONS = (
    "Draft one harmonized definition for a business glossary term from the conflicting source definitions. "
    "Keep it to one sentence. A data steward will review it before any use.")


class LanguageModel:
    provider_name = "abstract"

    def structured_call(self, instructions: str, user_content: str, schema: dict, tool_name: str) -> dict:
        raise NotImplementedError

    def classify_question(self, question: str, template_catalog: list[dict]) -> dict:
        content = json.dumps({"question": question, "templates": template_catalog}, indent=1)
        result = self.structured_call(CLASSIFY_INSTRUCTIONS, content, CLASSIFY_SCHEMA, "route_question")
        template_id = result.get("template_id") or "NONE"
        return {"template_id": None if template_id == "NONE" else template_id,
                "slot_mentions": result.get("slot_mentions") or {}}

    def write_grounded_answer(self, question: str, evidence_bundle: dict) -> dict | None:
        content = json.dumps({"question": question, "evidence": evidence_bundle}, indent=1)
        return self.structured_call(ANSWER_INSTRUCTIONS, content, ANSWER_SCHEMA, "grounded_answer")

    def generate_sparql(self, question: str, ontology_summary: str) -> str:
        content = f"Ontology summary:\n{ontology_summary}\n\nQuestion: {question}"
        return self.structured_call(SPARQL_INSTRUCTIONS, content, SPARQL_SCHEMA, "sparql_query")["sparql"]

    def read_context_and_answer(self, question: str, chunks: list[str]) -> list[str] | None:
        content = json.dumps({"question": question, "passages": chunks}, indent=1)
        return self.structured_call(READER_INSTRUCTIONS, content, LABELS_SCHEMA, "read_passages")["answer_labels"]

    def draft_harmonized_definition(self, term_label: str, definitions: list[str]) -> str:
        content = json.dumps({"term": term_label, "source_definitions": definitions}, indent=1)
        return self.structured_call(DEFINITION_INSTRUCTIONS, content, DEFINITION_SCHEMA, "draft_definition")["definition"]


class DeterministicStandIn(LanguageModel):
    provider_name = "deterministic"

    def __init__(self, routing_rules: list):
        self.routing_rules = routing_rules

    def classify_question(self, question: str, template_catalog: list[dict]) -> dict:
        return {"template_id": classify_question_by_rules(question, self.routing_rules), "slot_mentions": {}}

    def write_grounded_answer(self, question: str, evidence_bundle: dict) -> dict | None:
        return None

    def generate_sparql(self, question: str, ontology_summary: str) -> str:
        raise NotImplementedError("Text-to-SPARQL needs a language model. Set language_model_provider to ollama or bedrock.")

    def read_context_and_answer(self, question: str, chunks: list[str]) -> list[str] | None:
        return None

    def draft_harmonized_definition(self, term_label: str, definitions: list[str]) -> str:
        raise NotImplementedError("Drafting needs a language model.")


class OllamaLanguageModel(LanguageModel):
    provider_name = "ollama"

    def __init__(self, base_url: str, model_name: str, timeout_seconds: int = 180, session=None):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.session = session or requests.Session()

    def structured_call(self, instructions: str, user_content: str, schema: dict, tool_name: str) -> dict:
        body = {"model": self.model_name, "stream": False, "format": schema, "options": {"temperature": 0},
                "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": user_content}]}
        response = self.session.post(f"{self.base_url}/api/chat", json=body, timeout=self.timeout_seconds)
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])


class BedrockLanguageModel(LanguageModel):
    provider_name = "bedrock"

    def __init__(self, region_name: str, model_id: str, max_tokens: int = 2000, client=None):
        if client is None:
            import boto3
            client = boto3.client("bedrock-runtime", region_name=region_name)
        self.client = client
        self.model_id = model_id
        self.max_tokens = max_tokens

    def structured_call(self, instructions: str, user_content: str, schema: dict, tool_name: str) -> dict:
        response = self.client.converse(
            modelId=self.model_id,
            system=[{"text": instructions}],
            messages=[{"role": "user", "content": [{"text": user_content}]}],
            inferenceConfig={"maxTokens": self.max_tokens, "temperature": 0},
            toolConfig={"tools": [{"toolSpec": {"name": tool_name, "description": instructions[:500],
                                                "inputSchema": {"json": schema}}}],
                        "toolChoice": {"tool": {"name": tool_name}}},
        )
        for block in response["output"]["message"]["content"]:
            if "toolUse" in block:
                return block["toolUse"]["input"]
        raise RuntimeError("Bedrock response did not contain the forced tool call")


def open_language_model(settings: dict, pack) -> LanguageModel:
    provider = settings.get("language_model_provider", "deterministic")
    if provider == "deterministic":
        return DeterministicStandIn(pack.routing_rules)
    if provider == "ollama":
        ollama = settings["ollama"]
        return OllamaLanguageModel(ollama["base_url"], ollama["model_name"], int(ollama.get("request_timeout_seconds", 180)))
    if provider == "bedrock":
        bedrock = settings["bedrock"]
        return BedrockLanguageModel(bedrock["region_name"], bedrock["model_id"], int(bedrock.get("max_tokens", 2000)))
    raise ValueError(f"Unknown language model provider {provider}")
