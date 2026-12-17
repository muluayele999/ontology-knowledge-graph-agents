"""
evaluation_question_builder.py

Builds the competency question evaluation set for one domain and computes every gold answer
directly from the raw source export files with plain Python. It does not import the mapping
engine, the graph store, the query templates or the agent, so a gold answer that matches an
agent answer is an independent agreement and a mismatch is a real defect.

Domain neutral competency questions, asked about the entities the pack names:
    CQ01 steward of a data product
    CQ02 tables upstream of a data product or table (transitive lineage)
    CQ03 data products affected by a change to a table (impact analysis)
    CQ04 current definitions of a business term across sources
    CQ05 personal data columns exposed by a data product
    CQ06 physical columns that implement a business term
    CQ08 data quality rules on the columns of a table
    CQ10 business terms with conflicting current definitions
    CQ11 questions the graph cannot answer, where the correct behavior is to decline
Domain questions (CQ07, CQ09 and, for insurance, CQ12) and their gold answers come from
the domain pack, which reads its own reference extract.

EXPECTED INPUTS
    domain_runs/<domain>/input_data/source_exports/** written by stage 1
    domain_runs/<domain>/input_data/steward_inputs/ground_truth_term_equivalence.json

EXPECTED OUTPUTS
    domain_runs/<domain>/input_data/evaluation/competency_question_set.json

HOW TO RUN
    Called by pipeline_stages/stage_01_generate_synthetic_sources.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import html
import json
import re
from collections import defaultdict, deque

from knowledge_graph_library.domain_pack_contract import DATABRICKS_UNITY_CATALOG, SNOWFLAKE
from knowledge_graph_library.paths_and_settings import RepositoryPaths


def normalize_text(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_column_tags(paths: RepositoryPaths, platform) -> list[dict]:
    """Column tags from either warehouse layout, as dicts with table, column, tag_name and tag_value."""
    folder = paths.warehouse_exports(platform)
    if platform.platform_key == SNOWFLAKE.platform_key:
        return [{"table": f"{t['OBJECT_DATABASE']}.{t['OBJECT_SCHEMA']}.{t['OBJECT_NAME']}", "column": t["COLUMN_NAME"],
                 "tag_name": t["TAG_NAME"], "tag_value": t["TAG_VALUE"]}
                for t in _read_csv(folder / "tag_references.csv")]
    if platform.platform_key == DATABRICKS_UNITY_CATALOG.platform_key:
        return [{"table": f"{t['catalog_name']}.{t['schema_name']}.{t['table_name']}", "column": t["column_name"],
                 "tag_name": t["tag_name"], "tag_value": t["tag_value"]}
                for t in _read_csv(folder / "column_tags.csv")]
    raise ValueError(f"Unknown warehouse platform {platform.platform_key}")


def _glossary_rows_from_storage_format(xml_text: str) -> list[dict]:
    rows = []
    for row_html in re.findall(r"<tr>(.*?)</tr>", xml_text, flags=re.S):
        cells = re.findall(r"<td>(.*?)</td>", row_html, flags=re.S)
        if len(cells) != 5:
            continue
        columns = [html.unescape(c) for c in re.findall(r"<code>(.*?)</code>", cells[4])]
        rows.append({"term": html.unescape(cells[0]), "definition": html.unescape(cells[1]),
                     "synonyms": [s.strip() for s in html.unescape(cells[2]).split(";") if s.strip()],
                     "columns": columns})
    return rows


class SourceFacts:
    """Plain Python view of the exports used to compute gold answers."""

    def __init__(self, paths: RepositoryPaths, pack, confluence_folder=None):
        self.paths = paths
        self.pack = pack
        confluence_folder = confluence_folder or paths.confluence_synthetic_exports
        with open(paths.idmc_exports / "idmc_catalog_export.json", encoding="utf-8") as handle:
            self.idmc = json.load(handle)
        self.personal_data_columns_by_table = defaultdict(set)
        for platform in pack.warehouse_platforms:
            for tag in read_column_tags(paths, platform):
                if tag["tag_name"] == "DATA_CLASSIFICATION" and tag["tag_value"] == "PERSONAL_DATA":
                    self.personal_data_columns_by_table[tag["table"]].add(f"{tag['table']}.{tag['column']}")
        self.reference = pack.load_reference_facts(paths.reference_exports(pack))
        with open(confluence_folder / "page_index.json", encoding="utf-8") as handle:
            self.page_index = json.load(handle)
        with open(paths.steward_inputs / "ground_truth_term_equivalence.json", encoding="utf-8") as handle:
            self.term_groups = json.load(handle)["groups"]
        self.glossary_members = {}
        for page in self.page_index["pages"]:
            if page["page_type"] != "glossary":
                continue
            text = (confluence_folder / "pages" / page["file_name"]).read_text(encoding="utf-8")
            suffix = "" if page["status"] == "current" else f"v{page['version']}"
            for row in _glossary_rows_from_storage_format(text):
                key = f"confluence:{page['page_id']}{suffix}:{row['term']}"
                self.glossary_members[key] = dict(row, status=page["status"])
        self.idmc_terms = {f"idmc:{t['term_id']}": t for t in self.idmc["business_terms"]}
        self.edges = []
        for task in self.idmc["mapping_tasks"]:
            for source in task["source_objects"]:
                self.edges.append((source, task["target_object"]))
        self.products = {p["name"]: p for p in self.idmc["data_products"]}
        self.users_by_email = {u["email"]: u["full_name"] for u in self.idmc["users"]}

    # ---------- terms ----------
    def group_of_label(self, label: str) -> str:
        wanted = normalize_text(label)
        for group, members in self.term_groups.items():
            for member in members:
                if member.startswith("idmc:"):
                    names = [self.idmc_terms[member]["name"]]
                else:
                    row = self.glossary_members.get(member)
                    names = [row["term"]] + row["synonyms"] if row else []
                if wanted in {normalize_text(n) for n in names}:
                    return group
        raise KeyError(label)

    def canonical_label(self, group: str) -> str:
        for member in self.term_groups[group]:
            if member.startswith("idmc:"):
                return self.idmc_terms[member]["name"]
        return self.glossary_members[self.term_groups[group][0]]["term"]

    def current_definitions(self, group: str) -> list[str]:
        seen = {}
        for member in self.term_groups[group]:
            if member.startswith("idmc:"):
                text = self.idmc_terms[member]["definition"]
            else:
                row = self.glossary_members.get(member)
                if not row or row["status"] != "current":
                    continue
                text = row["definition"]
            seen.setdefault(normalize_text(text), text)
        return sorted(seen.values())

    def term_columns(self, group: str) -> list[str]:
        columns = set()
        for member in self.term_groups[group]:
            if member.startswith("idmc:"):
                columns.update(self.idmc_terms[member]["linked_columns"])
            else:
                row = self.glossary_members.get(member)
                if row and row["status"] == "current":
                    columns.update(row["columns"])
        return sorted(columns)

    # ---------- lineage ----------
    def upstream_of(self, tables: list[str]) -> list[str]:
        incoming = defaultdict(set)
        for source, target in self.edges:
            incoming[target].add(source)
        seen, queue = set(), deque(tables)
        while queue:
            node = queue.popleft()
            for source in incoming[node]:
                if source not in seen:
                    seen.add(source)
                    queue.append(source)
        return sorted(seen)

    def reaches(self, start: str) -> set[str]:
        outgoing = defaultdict(set)
        for source, target in self.edges:
            outgoing[source].add(target)
        seen, queue = {start}, deque([start])
        while queue:
            node = queue.popleft()
            for target in outgoing[node]:
                if target not in seen:
                    seen.add(target)
                    queue.append(target)
        return seen

    # ---------- gold answers ----------
    def gold_steward(self, product_name):
        email = self.products[product_name]["steward_email"]
        return [self.users_by_email[email]] if email else []

    def gold_upstream(self, product_or_table):
        if product_or_table in self.products:
            return self.upstream_of(self.products[product_or_table]["output_tables"])
        return self.upstream_of([product_or_table])

    def gold_impact(self, table):
        reachable = self.reaches(table)
        return sorted(p["name"] for p in self.products.values() if reachable & set(p["output_tables"]))

    def gold_personal_columns(self, product_name):
        columns = set()
        for table in self.products[product_name]["output_tables"]:
            columns |= self.personal_data_columns_by_table[table]
        return sorted(columns)

    def gold_quality_rules(self, table):
        prefix = table + "."
        return sorted(r["name"] for r in self.idmc["data_quality_rules"]
                      if any(c.startswith(prefix) and c.count(".") == 3 for c in r["applies_to"]))

    def gold_conflicting_terms(self):
        return sorted(self.canonical_label(g) for g in self.term_groups if len(self.current_definitions(g)) > 1)


def build_question_set(paths: RepositoryPaths, pack) -> list[dict]:
    facts = SourceFacts(paths, pack)
    slots = pack.question_slots
    questions = []

    def add(cq, text, gold, slot_values, refusal=False):
        questions.append({"question_id": f"Q{len(questions) + 1:03d}", "competency_question_id": cq,
                          "question_text": text, "slots": slot_values, "gold_answers": gold,
                          "expected_refusal": refusal})

    for competency_question_id in pack.question_plan:
        if competency_question_id == "CQ01":
            for index, product in enumerate(slots.steward_products):
                text = (f"Who is the steward of the {product} data product?" if index % 2 == 0
                        else f"Which person stewards the {product} data product?")
                add("CQ01", text, facts.gold_steward(product), {"data_product": product})
        elif competency_question_id == "CQ02":
            for target in slots.upstream_targets:
                if target in facts.products:
                    text = f"Which tables are upstream of the {target} data product?"
                else:
                    text = f"List every table that feeds into {target}, directly or indirectly."
                add("CQ02", text, facts.gold_upstream(target), {"target": target})
        elif competency_question_id == "CQ03":
            for index, table in enumerate(slots.impact_tables):
                text = (f"Which data products are affected if {table} changes?" if index % 2 == 0
                        else f"If the structure of {table} is altered, which downstream data products are impacted?")
                add("CQ03", text, facts.gold_impact(table), {"table": table})
        elif competency_question_id == "CQ04":
            for index, term in enumerate(slots.definition_terms):
                group = facts.group_of_label(term)
                text = f"What is the definition of {term}?" if index % 2 == 0 else f"How do our sources define {term}?"
                add("CQ04", text, facts.current_definitions(group), {"term": term})
        elif competency_question_id == "CQ05":
            for index, product in enumerate(slots.personal_data_products):
                text = (f"Which columns in the {product} data product hold personal data?" if index % 2 == 0
                        else f"List the PII columns exposed by the {product} data product.")
                add("CQ05", text, facts.gold_personal_columns(product), {"data_product": product})
        elif competency_question_id == "CQ06":
            for index, term in enumerate(slots.column_terms):
                group = facts.group_of_label(term)
                text = (f"Which physical columns implement the business term {term}?" if index % 2 == 0
                        else f"Where is {term} stored? List the physical columns.")
                add("CQ06", text, facts.term_columns(group), {"term": term})
        elif competency_question_id == "CQ08":
            for index, table in enumerate(slots.quality_tables):
                text = (f"Which data quality rules apply to {table}?" if index % 2 == 0
                        else f"What validation rules are defined on the columns of {table}?")
                add("CQ08", text, facts.gold_quality_rules(table), {"table": table})
        elif competency_question_id == "CQ10":
            add("CQ10", "Which business terms have conflicting definitions across sources?",
                facts.gold_conflicting_terms(), {})
            add("CQ10", "Are any glossary terms defined inconsistently between our sources?",
                facts.gold_conflicting_terms(), {})
        elif competency_question_id == "CQ11":
            for text in pack.refusal_questions:
                add("CQ11", text, [], {}, refusal=True)
        else:
            pack.add_domain_questions(competency_question_id, facts, add)
    return questions


def write_question_set(paths: RepositoryPaths, pack) -> int:
    questions = build_question_set(paths, pack)
    paths.evaluation_inputs.mkdir(parents=True, exist_ok=True)
    with open(paths.evaluation_inputs / "competency_question_set.json", "w", encoding="utf-8") as handle:
        json.dump({"description": "Gold answers computed from raw source exports, independent of the graph pipeline.",
                   "questions": questions}, handle, indent=2)
    return len(questions)
