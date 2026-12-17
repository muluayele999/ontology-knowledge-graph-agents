"""
confluence_storage_format_parser.py

Parses Confluence pages in storage format (XHTML with ac: and ri: macro elements) into
two flat JSON files the declarative mapping engine can read: one record per page version
and one record per glossary table row. Parsing is rule based. No language model is used.

Glossary tables are recognized by their header row: Term, Definition, Synonyms, Steward,
Physical columns. User mentions (ri:user account ids) are resolved to email addresses
through the users list in page_index.json.

EXPECTED INPUTS
    <confluence export folder>/page_index.json
    <confluence export folder>/pages/page_<id>_v<version>.xml

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/pages.json
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/glossary_rows.json

HOW TO RUN
    Called by pipeline_stages/stage_03_map_sources_to_named_graphs.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ElementTree
from html.entities import name2codepoint
from pathlib import Path

ATLASSIAN_CONFLUENCE_NAMESPACE = "http://atlassian.com/content"
ATLASSIAN_RESOURCE_NAMESPACE = "http://atlassian.com/resource/identifier"
EXPECTED_GLOSSARY_HEADER = ["term", "definition", "synonyms", "steward", "physical columns"]
XML_BUILTIN_ENTITIES = {"lt", "gt", "amp", "quot", "apos"}


def _replace_named_entities(text: str) -> str:
    def substitute(match):
        name = match.group(1)
        if name in XML_BUILTIN_ENTITIES or name not in name2codepoint:
            return match.group(0)
        return f"&#{name2codepoint[name]};"
    return re.sub(r"&([A-Za-z][A-Za-z0-9]*);", substitute, text)


def parse_storage_format(xml_text: str) -> ElementTree.Element:
    wrapped = (f'<root xmlns:ac="{ATLASSIAN_CONFLUENCE_NAMESPACE}" '
               f'xmlns:ri="{ATLASSIAN_RESOURCE_NAMESPACE}">{_replace_named_entities(xml_text)}</root>')
    return ElementTree.fromstring(wrapped)


def _cell_text(cell: ElementTree.Element) -> str:
    return " ".join("".join(cell.itertext()).split())


def _cell_user_account(cell: ElementTree.Element) -> str:
    for element in cell.iter(f"{{{ATLASSIAN_RESOURCE_NAMESPACE}}}user"):
        return element.get(f"{{{ATLASSIAN_RESOURCE_NAMESPACE}}}account-id", "")
    return ""


def _cell_code_values(cell: ElementTree.Element) -> list[str]:
    values = [" ".join("".join(code.itertext()).split()) for code in cell.iter("code")]
    if values:
        return [v for v in values if v]
    text = _cell_text(cell)
    return [part.strip() for part in re.split(r"[;,\s]+", text) if part.strip().count(".") == 3]


def extract_glossary_rows(root: ElementTree.Element) -> list[dict]:
    rows = []
    for table in root.iter("table"):
        table_rows = list(table.iter("tr"))
        if not table_rows:
            continue
        header = [_cell_text(cell).casefold() for cell in table_rows[0] if cell.tag in ("th", "td")]
        if header != EXPECTED_GLOSSARY_HEADER:
            continue
        for row in table_rows[1:]:
            cells = [cell for cell in row if cell.tag in ("th", "td")]
            if len(cells) != 5 or not _cell_text(cells[0]):
                continue
            rows.append({
                "term": _cell_text(cells[0]),
                "definition": _cell_text(cells[1]),
                "synonyms": [s.strip() for s in _cell_text(cells[2]).split(";") if s.strip()],
                "steward_account_id": _cell_user_account(cells[3]),
                "physical_columns": _cell_code_values(cells[4]),
            })
    return rows


def plain_text(root: ElementTree.Element) -> str:
    return " ".join("".join(root.itertext()).split())


def term_slug(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.casefold()).strip("-")


def parse_confluence_export(export_folder: Path, output_folder: Path) -> dict:
    with open(export_folder / "page_index.json", encoding="utf-8") as handle:
        index = json.load(handle)
    email_by_account = {u["account_id"]: u.get("email", "") for u in index.get("users", [])}
    pages, glossary_rows = [], []
    for page in index["pages"]:
        xml_text = (export_folder / "pages" / page["file_name"]).read_text(encoding="utf-8")
        root = parse_storage_format(xml_text)
        page_record = dict(page)
        page_record["plain_text"] = plain_text(root)
        pages.append(page_record)
        if page["page_type"] != "glossary":
            continue
        for row in extract_glossary_rows(root):
            row_key_suffix = "" if page["status"] == "current" else f"v{page['version']}"
            glossary_rows.append({
                "source_term_key": f"confluence:{page['page_id']}{row_key_suffix}:{row['term']}",
                "term_slug": term_slug(row["term"]),
                "page_id": page["page_id"],
                "page_version": page["version"],
                "page_status": page["status"],
                "page_title": page["title"],
                "glossary_domain": page.get("glossary_domain", ""),
                "term": row["term"],
                "definition": row["definition"],
                "synonyms": row["synonyms"],
                "steward_email": email_by_account.get(row["steward_account_id"], ""),
                "physical_columns": row["physical_columns"],
            })
    output_folder.mkdir(parents=True, exist_ok=True)
    (output_folder / "pages.json").write_text(json.dumps(pages, indent=2), encoding="utf-8")
    (output_folder / "glossary_rows.json").write_text(json.dumps(glossary_rows, indent=2), encoding="utf-8")
    return {"pages": len(pages), "glossary_rows": len(glossary_rows)}
