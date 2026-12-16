"""
graph_store_adapters.py

One interface over two SPARQL 1.1 graph stores so the agent, the parity check and the
tests run unchanged against either:

    OxigraphLocalStore   embedded store on local disk (pyoxigraph), used on a laptop
    NeptuneSparqlStore   Amazon Neptune Database SPARQL endpoint, signed with SigV4

Both return SELECT results in the W3C SPARQL JSON results shape:
    [{"var": {"type": "uri" | "literal" | "bnode", "value": str, "datatype": str, "xml:lang": str}}]
Both treat the default graph as the union of all named graphs, which is Neptune's default
behavior and is switched on explicitly for Oxigraph.

Neptune loads go through the bulk loader: the N-Quads file is uploaded to S3, a load job
is started with the cluster's loader role, and the job is polled to completion.

EXPECTED INPUTS
    Settings dictionary from paths_and_settings.load_pipeline_settings()
    AWS credentials in the standard chain when the Neptune backend is selected

EXPECTED OUTPUTS
    GraphStore instances.

HOW TO RUN
    Imported by stages 6, 7 and 8, the agent interface and the Lambda handler.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"


class GraphStore:
    backend_name = "abstract"

    def load_nquads_file(self, path: Path) -> None:
        raise NotImplementedError

    def select(self, query: str) -> list[dict]:
        raise NotImplementedError

    def quad_count(self) -> int:
        rows = self.select("SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }")
        return int(rows[0]["n"]["value"]) if rows else 0


class OxigraphLocalStore(GraphStore):
    backend_name = "oxigraph"

    def __init__(self, store_folder: Path | None = None):
        import pyoxigraph
        self._pyoxigraph = pyoxigraph
        if store_folder is None:
            self.store = pyoxigraph.Store()
        else:
            store_folder.mkdir(parents=True, exist_ok=True)
            self.store = pyoxigraph.Store(str(store_folder))

    def clear(self) -> None:
        self.store.clear()

    def load_nquads_file(self, path: Path) -> None:
        self.store.bulk_load(path=str(path), format=self._pyoxigraph.RdfFormat.N_QUADS)
        self.store.flush()

    def _term_to_json(self, term) -> dict | None:
        ox = self._pyoxigraph
        if term is None:
            return None
        if isinstance(term, ox.NamedNode):
            return {"type": "uri", "value": term.value}
        if isinstance(term, ox.BlankNode):
            return {"type": "bnode", "value": term.value}
        result = {"type": "literal", "value": term.value}
        if term.language:
            result["xml:lang"] = term.language
        elif term.datatype and term.datatype.value != XSD_STRING:
            result["datatype"] = term.datatype.value
        return result

    def select(self, query: str) -> list[dict]:
        solutions = self.store.query(query, use_default_graph_as_union=True)
        variables = [v.value for v in solutions.variables]
        rows = []
        for solution in solutions:
            row = {}
            for name in variables:
                value = self._term_to_json(solution[name])
                if value is not None:
                    row[name] = value
            rows.append(row)
        return rows


class NeptuneSparqlStore(GraphStore):
    backend_name = "neptune"

    def __init__(self, endpoint: str, port: int, region_name: str, iam_authentication: bool = True,
                 bulk_load_s3_uri: str = "", bulk_load_iam_role_arn: str = "", timeout_seconds: int = 120):
        if not endpoint:
            raise ValueError("Neptune endpoint is not set (OKGA_NEPTUNE_ENDPOINT)")
        self.base_url = f"https://{endpoint}:{port}"
        self.region_name = region_name
        self.iam_authentication = iam_authentication
        self.bulk_load_s3_uri = bulk_load_s3_uri.rstrip("/")
        self.bulk_load_iam_role_arn = bulk_load_iam_role_arn
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(cls, settings: dict) -> "NeptuneSparqlStore":
        neptune = settings["neptune"]
        return cls(neptune["endpoint"], int(neptune.get("port", 8182)), neptune["region_name"],
                   bool(neptune.get("iam_authentication", True)), neptune.get("bulk_load_s3_uri", ""),
                   neptune.get("bulk_load_iam_role_arn", ""))

    def signed_request(self, method: str, path: str, body: bytes | None, headers: dict) -> dict:
        url = self.base_url + path
        headers = dict(headers)
        if self.iam_authentication:
            import boto3
            from botocore.auth import SigV4Auth
            from botocore.awsrequest import AWSRequest
            credentials = boto3.Session().get_credentials().get_frozen_credentials()
            aws_request = AWSRequest(method=method, url=url, data=body, headers=headers)
            SigV4Auth(credentials, "neptune-db", self.region_name).add_auth(aws_request)
            headers = dict(aws_request.headers.items())
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def select(self, query: str) -> list[dict]:
        body = urllib.parse.urlencode({"query": query}).encode("utf-8")
        payload = self.signed_request("POST", "/sparql", body, {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/sparql-results+json"})
        return payload.get("results", {}).get("bindings", [])

    def start_bulk_load(self, s3_source_uri: str) -> str:
        request_body = {"source": s3_source_uri, "format": "nquads", "iamRoleArn": self.bulk_load_iam_role_arn,
                        "region": self.region_name, "failOnError": "TRUE", "parallelism": "MEDIUM",
                        "queueRequest": "TRUE"}
        payload = self.signed_request("POST", "/loader", json.dumps(request_body).encode("utf-8"),
                                      {"Content-Type": "application/json"})
        return payload["payload"]["loadId"]

    def wait_for_bulk_load(self, load_id: str, poll_seconds: int = 10, maximum_polls: int = 180) -> dict:
        for _ in range(maximum_polls):
            payload = self.signed_request("GET", f"/loader/{load_id}?details=true&errors=true", None, {})
            status = payload["payload"]["overallStatus"]["status"]
            if status in ("LOAD_COMPLETED",):
                return payload["payload"]
            if status.startswith("LOAD_FAILED") or status in ("LOAD_CANCELLED_BY_USER", "LOAD_DATA_FAILED_DUE_TO_FEED_MODIFIED_OR_DELETED"):
                raise RuntimeError(f"Neptune bulk load {load_id} ended with {status}: {json.dumps(payload)[:2000]}")
            time.sleep(poll_seconds)
        raise TimeoutError(f"Neptune bulk load {load_id} did not finish")

    def load_nquads_file(self, path: Path) -> None:
        if not self.bulk_load_s3_uri or not self.bulk_load_iam_role_arn:
            raise RuntimeError("Set neptune.bulk_load_s3_uri and neptune.bulk_load_iam_role_arn to load into Neptune")
        import boto3
        bucket, _, prefix = self.bulk_load_s3_uri.replace("s3://", "", 1).partition("/")
        key = f"{prefix}/{path.name}" if prefix else path.name
        boto3.client("s3", region_name=self.region_name).upload_file(str(path), bucket, key)
        self.wait_for_bulk_load(self.start_bulk_load(f"s3://{bucket}/{key}"))


def open_graph_store(settings: dict, local_store_folder: Path) -> GraphStore:
    backend = settings.get("graph_store_backend", "oxigraph")
    if backend == "neptune":
        return NeptuneSparqlStore.from_settings(settings)
    if backend == "oxigraph":
        return OxigraphLocalStore(local_store_folder)
    raise ValueError(f"Unknown graph store backend {backend}")


def term_value(binding: dict | None) -> str:
    return "" if binding is None else binding["value"]
