"""
test_service_adapters.py

Request shape tests for the adapters that talk to outside services, run without network
access: Bedrock Converse (botocore Stubber), Ollama /api/chat, Neptune SPARQL with SigV4
signing, and the Confluence REST connector with pagination.

EXPECTED INPUTS
    None. Fake credentials are set in the environment for the signing test.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import io
import json

import boto3
from botocore.stub import ANY, Stubber

from knowledge_graph_library import graph_store_adapters
from knowledge_graph_library.confluence_rest_connector import ConfluenceRestConnector, pull_space_to_export_folder
from knowledge_graph_library.language_model_adapters import BedrockLanguageModel, OllamaLanguageModel


def test_bedrock_forced_tool_call_returns_tool_input():
    client = boto3.client("bedrock-runtime", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y")
    stubber = Stubber(client)
    stubber.add_response("converse", {
        "output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t1", "name": "route_question",
                         "input": {"template_id": "CQ01", "slot_mentions": {"data_product": "Study Enrollment Summary"}}}}]}},
        "stopReason": "tool_use", "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
        "metrics": {"latencyMs": 1}}, {"modelId": "m", "system": ANY, "messages": ANY, "inferenceConfig": ANY,
                                       "toolConfig": ANY})
    with stubber:
        result = BedrockLanguageModel("us-east-1", "m", client=client).classify_question("Who stewards it?", [])
    assert result == {"template_id": "CQ01", "slot_mentions": {"data_product": "Study Enrollment Summary"}}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.headers = {}
        self.auth = None

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json))
        return FakeResponse(self.responses.pop(0))

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return FakeResponse(self.responses.pop(0))


def test_ollama_sends_schema_and_parses_content():
    session = FakeSession([{"message": {"content": json.dumps({"template_id": "NONE", "slot_mentions": {}})}}])
    result = OllamaLanguageModel("http://localhost:11434", "model", session=session).classify_question("q", [])
    assert result["template_id"] is None
    url, body = session.calls[0]
    assert url.endswith("/api/chat") and body["format"]["required"] == ["template_id", "slot_mentions"]
    assert body["options"]["temperature"] == 0


def test_neptune_select_is_signed(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIDEXAMPLE")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret")
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["headers"] = dict(request.header_items())
        captured["url"] = request.full_url
        return io.BytesIO(json.dumps({"results": {"bindings": [{"n": {"type": "literal", "value": "1"}}]}}).encode())
    monkeypatch.setattr(graph_store_adapters.urllib.request, "urlopen", fake_urlopen)
    store = graph_store_adapters.NeptuneSparqlStore("cluster.example", 8182, "us-east-1")
    assert store.select("SELECT (1 AS ?n) WHERE {}") == [{"n": {"type": "literal", "value": "1"}}]
    assert captured["url"] == "https://cluster.example:8182/sparql"
    assert captured["headers"]["Authorization"].startswith("AWS4-HMAC-SHA256")


def test_confluence_connector_pulls_versions(tmp_path):
    body = ('<table><tbody><tr><th>Term</th><th>Definition</th><th>Synonyms</th><th>Steward</th><th>Physical columns</th></tr>'
            '<tr><td>DOB</td><td>Date of birth of the participant.</td><td></td>'
            '<td><ac:link><ri:user ri:account-id="acc-1"/></ac:link></td><td></td></tr></tbody></table>')
    session = FakeSession([
        {"results": [{"id": "77"}]},
        {"results": [{"id": "500", "title": "Clinical Data Glossary", "version": {"number": 2, "createdAt": "2026-01-02"},
                      "body": {"storage": {"value": body}}}], "_links": {}},
        {"results": [{"number": 1}, {"number": 2}], "_links": {}},
        {"id": "500", "title": "Clinical Data Glossary", "version": {"number": 1, "createdAt": "2025-01-02"},
         "body": {"storage": {"value": body}}},
        {"displayName": "Dana Whitfield", "email": "dana@example.com"},
    ])
    connector = ConfluenceRestConnector("https://site.atlassian.net", "user", "token", session=session)
    counts = pull_space_to_export_folder(connector, "DATAGOV", tmp_path)
    index = json.loads((tmp_path / "page_index.json").read_text())
    assert counts == {"page_versions": 2, "users": 1}
    assert {p["status"] for p in index["pages"]} == {"current", "historical"}
    assert index["pages"][0]["page_type"] == "glossary"
    assert index["users"][0]["email"] == "dana@example.com"
