"""
knowledge_graph_tool_handler.py

AWS Lambda handler behind the Amazon Bedrock AgentCore Gateway target. The gateway exposes
it as two MCP tools (answer_from_knowledge_graph, list_competency_templates); the AgentCore
managed harness calls those tools and phrases the reply. The facts come from this function,
which routes with rules, runs template SPARQL against Neptune and checks groundedness. No
model runs inside the function.

Event shapes
    AgentCore Gateway tool call  event is the tool input, for example {"question": "..."};
                                 the tool name arrives in context.client_context.custom
                                 under bedrockAgentCoreToolName as <target>___<tool>
    Direct invocation (Neptune sits in private subnets, so loads are started from here)
        {"operation": "ask", "question": "..."}
        {"operation": "bulk_load", "s3_uri": "s3://bucket/prefix/all_named_graphs.nq"}
        {"operation": "load_status", "load_id": "..."}

EXPECTED INPUTS
    Environment: OKGA_DOMAIN (pharma, insurance or lending), OKGA_NEPTUNE_ENDPOINT,
    OKGA_NEPTUNE_PORT, OKGA_NEPTUNE_REGION, OKGA_NEPTUNE_LOADER_ROLE_ARN. OKGA_GRAPH_STORE_BACKEND=oxigraph with
    OKGA_LOCAL_STORE_FOLDER runs it against a local store, which the tests use.

EXPECTED OUTPUTS
    JSON serializable dict.

HOW TO RUN
    Deployed by aws_infrastructure/cdk_app.py. Invoked by the gateway, or directly with the
    aws lambda invoke command written in docs/run_and_deploy_guide.md.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import os
from pathlib import Path

from knowledge_graph_library.domain_packs import load_domain_pack
from knowledge_graph_library.graph_store_adapters import NeptuneSparqlStore, OxigraphLocalStore
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent, template_catalog
from knowledge_graph_library.language_model_adapters import DeterministicStandIn

_AGENT = None
_STORE = None


def _store():
    global _STORE
    if _STORE is None:
        if os.environ.get("OKGA_GRAPH_STORE_BACKEND") == "oxigraph":
            _STORE = OxigraphLocalStore(Path(os.environ["OKGA_LOCAL_STORE_FOLDER"]))
        else:
            _STORE = NeptuneSparqlStore(os.environ["OKGA_NEPTUNE_ENDPOINT"], int(os.environ.get("OKGA_NEPTUNE_PORT", "8182")),
                                        os.environ["OKGA_NEPTUNE_REGION"], True,
                                        bulk_load_iam_role_arn=os.environ.get("OKGA_NEPTUNE_LOADER_ROLE_ARN", ""))
    return _STORE


def _pack():
    return load_domain_pack(os.environ.get("OKGA_DOMAIN", "pharma"))


def _agent():
    global _AGENT
    if _AGENT is None:
        pack = _pack()
        _AGENT = GroundedAnswerAgent(_store(), DeterministicStandIn(pack.routing_rules), pack)
    return _AGENT


def answer_payload(question: str) -> dict:
    transcript = _agent().answer(question)
    return {"status": transcript["status"], "answer_text": transcript["answer_text"],
            "answer_labels": transcript["answer_labels"],
            "groundedness_verdict": transcript["groundedness"]["verdict"],
            "evidence": [{"id": q["id"], "subject": q["subject_label"], "predicate": q["predicate"].rsplit("#", 1)[-1],
                          "object": q["object_label"], "source": q["graph_source_system"]} for q in transcript["evidence"][:60]]}


def _gateway_tool_name(context) -> str:
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    return str(custom.get("bedrockAgentCoreToolName", "")).split("___")[-1]


def handler(event, context=None):
    operation = event.get("operation")
    if operation == "bulk_load":
        return {"load_id": _store().start_bulk_load(event["s3_uri"])}
    if operation == "load_status":
        return _store().signed_request("GET", f"/loader/{event['load_id']}?details=true&errors=true", None, {})
    if _gateway_tool_name(context) == "list_competency_templates" or operation == "list_templates":
        return {"templates": template_catalog(_pack())}
    if "question" in event:
        return answer_payload(event["question"])
    return {"error": "expected a question, or an operation of ask, bulk_load, load_status or list_templates"}
