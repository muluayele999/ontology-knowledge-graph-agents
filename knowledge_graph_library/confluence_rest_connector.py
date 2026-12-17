"""
confluence_rest_connector.py

Pulls pages from a live Confluence Cloud space over the REST API and writes them in the
same layout as the synthetic export (page_index.json plus pages/page_<id>_v<version>.xml),
so stage 3 parses live and synthetic pages with one parser.

Historical versions are fetched for every page so the graph can tell current definitions
from superseded ones. Pages are classified as glossary pages when their storage body holds
a table whose header row is Term, Definition, Synonyms, Steward, Physical columns.

Credentials come from environment variables named in configuration/pipeline_settings.yaml
(confluence_live.user_email_environment_variable and api_token_environment_variable).
Nothing is written to disk except page content and the index.

EXPECTED INPUTS
    OKGA_CONFLUENCE_BASE_URL or confluence_live.base_url, for example https://your-site.atlassian.net
    confluence_live.space_key
    The two credential environment variables

EXPECTED OUTPUTS
    domain_runs/<domain>/input_data/source_exports/confluence_live/page_index.json
    domain_runs/<domain>/input_data/source_exports/confluence_live/pages/*.xml

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_00_pull_live_confluence_pages.py

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests

from knowledge_graph_library.confluence_storage_format_parser import (
    EXPECTED_GLOSSARY_HEADER, extract_glossary_rows, parse_storage_format)


class ConfluenceRestConnector:
    def __init__(self, base_url: str, user_email: str, api_token: str, session=None, timeout_seconds: int = 60):
        if not base_url:
            raise ValueError("Confluence base URL is not set")
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.session.auth = (user_email, api_token)
        self.session.headers.update({"Accept": "application/json"})
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(cls, settings: dict) -> "ConfluenceRestConnector":
        live = settings["confluence_live"]
        email = os.environ.get(live["user_email_environment_variable"], "")
        token = os.environ.get(live["api_token_environment_variable"], "")
        if not email or not token:
            raise RuntimeError(f"Set {live['user_email_environment_variable']} and "
                               f"{live['api_token_environment_variable']} before pulling live pages")
        return cls(live["base_url"], email, token)

    def _get(self, path_or_url: str, params: dict | None = None) -> dict:
        url = path_or_url if path_or_url.startswith("http") else f"{self.base_url}{path_or_url}"
        response = self.session.get(url, params=params, timeout=self.timeout_seconds)
        response.raise_for_status()
        return response.json()

    def _paginate(self, path: str, params: dict) -> list[dict]:
        results, payload = [], self._get(path, params)
        while True:
            results.extend(payload.get("results", []))
            next_link = payload.get("_links", {}).get("next")
            if not next_link:
                return results
            payload = self._get(self.base_url + next_link)

    def space_id(self, space_key: str) -> str:
        payload = self._get("/wiki/api/v2/spaces", {"keys": space_key})
        if not payload.get("results"):
            raise RuntimeError(f"Space {space_key} not found")
        return payload["results"][0]["id"]

    def pages_in_space(self, space_id: str) -> list[dict]:
        return self._paginate(f"/wiki/api/v2/spaces/{space_id}/pages", {"body-format": "storage", "limit": 50})

    def page_version_numbers(self, page_id: str) -> list[int]:
        versions = self._paginate(f"/wiki/api/v2/pages/{page_id}/versions", {"limit": 50})
        return sorted({v["number"] for v in versions})

    def page_at_version(self, page_id: str, version: int) -> dict:
        return self._get(f"/wiki/api/v2/pages/{page_id}", {"body-format": "storage", "version": version})

    def user(self, account_id: str) -> dict:
        try:
            payload = self._get("/wiki/rest/api/user", {"accountId": account_id})
        except requests.HTTPError:
            return {"account_id": account_id, "display_name": "", "email": ""}
        return {"account_id": account_id, "display_name": payload.get("displayName", ""),
                "email": payload.get("email", "") or ""}


def _classify(storage_body: str) -> str:
    root = parse_storage_format(storage_body)
    for table in root.iter("table"):
        first_row = next(table.iter("tr"), None)
        if first_row is None:
            continue
        header = [" ".join("".join(c.itertext()).split()).casefold() for c in first_row]
        if header == EXPECTED_GLOSSARY_HEADER:
            return "glossary"
    return "data_product" if "data product" in "".join(root.itertext()).casefold() else "notes"


def pull_space_to_export_folder(connector: ConfluenceRestConnector, space_key: str, output_folder: Path) -> dict:
    pages_folder = output_folder / "pages"
    pages_folder.mkdir(parents=True, exist_ok=True)
    index, account_ids = [], set()
    for page in connector.pages_in_space(connector.space_id(space_key)):
        page_id = str(page["id"])
        current_version = page["version"]["number"]
        for version in connector.page_version_numbers(page_id) or [current_version]:
            detail = page if version == current_version else connector.page_at_version(page_id, version)
            body = detail.get("body", {}).get("storage", {}).get("value", "")
            file_name = f"page_{page_id}_v{version}.xml"
            (pages_folder / file_name).write_text(body, encoding="utf-8")
            page_type = _classify(body) if body else "notes"
            if page_type == "glossary":
                for row in extract_glossary_rows(parse_storage_format(body)):
                    if row["steward_account_id"]:
                        account_ids.add(row["steward_account_id"])
            index.append({
                "page_id": page_id, "version": version,
                "status": "current" if version == current_version else "historical",
                "title": detail.get("title", page.get("title", "")), "space_key": space_key,
                "page_type": page_type,
                "glossary_domain": detail.get("title", "").split(" ")[0] if page_type == "glossary" else "",
                "last_modified": detail.get("version", {}).get("createdAt", ""), "file_name": file_name})
    users = [connector.user(account_id) for account_id in sorted(account_ids)]
    with open(output_folder / "page_index.json", "w", encoding="utf-8") as handle:
        json.dump({"space_key": space_key, "users": users, "pages": index}, handle, indent=2)
    return {"page_versions": len(index), "users": len(users)}
