"""
evaluation_question_builder.py

Builds the competency question evaluation set and computes every gold answer directly
from the raw source export files with plain Python. It does not import the mapping
engine, the graph store, the query templates or the agent, so a gold answer that
matches an agent answer is an independent agreement and a mismatch is a real defect.

Competency questions:
    CQ01 steward of a data product
    CQ02 tables upstream of a data product or table (transitive lineage)
    CQ03 data products affected by a change to a table (impact analysis)
    CQ04 current definitions of a business term across sources
    CQ05 personal data columns exposed by a data product
    CQ06 physical columns that implement a business term
    CQ07 studies of a compound in a given phase
    CQ08 data quality rules on the columns of a table
    CQ09 data products that carry data on studies in an indication
    CQ10 business terms with conflicting current definitions
    CQ11 questions the graph cannot answer, where the correct behavior is to decline

EXPECTED INPUTS
    input_data/source_exports/** written by stage 1
    input_data/steward_inputs/ground_truth_term_equivalence.json

EXPECTED OUTPUTS
    input_data/evaluation/competency_question_set.json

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

from knowledge_graph_library.paths_and_settings import RepositoryPaths


def normalize_text(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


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

    def __init__(self, paths: RepositoryPaths, confluence_folder=None):
        self.paths = paths
        confluence_folder = confluence_folder or paths.confluence_synthetic_exports
        with open(paths.idmc_exports / "idmc_catalog_export.json", encoding="utf-8") as handle:
            self.idmc = json.load(handle)
        self.tags = _read_csv(paths.snowflake_exports / "tag_references.csv")
        self.columns = _read_csv(paths.snowflake_exports / "information_schema_columns.csv")
        self.studies = _read_csv(paths.ctms_reference_exports / "studies.csv")
        self.compounds = _read_csv(paths.ctms_reference_exports / "compounds.csv")
        self.indications = _read_csv(paths.ctms_reference_exports / "indications.csv")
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
        outputs = set(self.products[product_name]["output_tables"])
        return sorted(f"{t['OBJECT_DATABASE']}.{t['OBJECT_SCHEMA']}.{t['OBJECT_NAME']}.{t['COLUMN_NAME']}"
                      for t in self.tags
                      if t["TAG_NAME"] == "DATA_CLASSIFICATION" and t["TAG_VALUE"] == "PERSONAL_DATA"
                      and f"{t['OBJECT_DATABASE']}.{t['OBJECT_SCHEMA']}.{t['OBJECT_NAME']}" in outputs)

    def gold_compound_phase(self, compound_name, phase):
        codes = {c["COMPOUND_CODE"] for c in self.compounds
                 if c["COMPOUND_NAME"] == compound_name or c["COMPOUND_CODE"] == compound_name}
        return sorted(s["STUDY_ID"] for s in self.studies if s["COMPOUND_CODE"] in codes and int(s["PHASE"]) == phase)

    def gold_quality_rules(self, table):
        prefix = table + "."
        return sorted(r["name"] for r in self.idmc["data_quality_rules"]
                      if any(c.startswith(prefix) and c.count(".") == 3 for c in r["applies_to"]))

    def gold_products_for_indication(self, indication_name):
        code = next(i["INDICATION_CODE"] for i in self.indications if i["INDICATION_NAME"] == indication_name)
        study_ids = {s["STUDY_ID"] for s in self.studies if s["INDICATION_CODE"] == code}
        return sorted(p["name"] for p in self.products.values() if study_ids & set(p["covered_study_ids"]))

    def gold_conflicting_terms(self):
        return sorted(self.canonical_label(g) for g in self.term_groups if len(self.current_definitions(g)) > 1)


def build_question_set(paths: RepositoryPaths) -> list[dict]:
    facts = SourceFacts(paths)
    questions = []

    def add(cq, text, gold, slots, refusal=False):
        questions.append({"question_id": f"Q{len(questions) + 1:03d}", "competency_question_id": cq,
                          "question_text": text, "slots": slots, "gold_answers": gold,
                          "expected_refusal": refusal})

    products = ["Study Enrollment Summary", "Subject Visit Timeline", "Adverse Event Signal Input",
                "Compound Potency Panel"]
    for index, product in enumerate(products):
        text = (f"Who is the steward of the {product} data product?" if index % 2 == 0
                else f"Which person stewards the {product} data product?")
        add("CQ01", text, facts.gold_steward(product), {"data_product": product})

    for index, target in enumerate(["Study Enrollment Summary", "Subject Visit Timeline", "Compound Potency Panel",
                                    "CLINICAL_DB.CURATED.STUDY_SITE_ENROLLMENT", "SAFETY_DB.CURATED.ADVERSE_EVENT"]):
        if target in facts.products:
            text = f"Which tables are upstream of the {target} data product?"
        else:
            text = f"List every table that feeds into {target}, directly or indirectly."
        add("CQ02", text, facts.gold_upstream(target), {"target": target})

    for index, table in enumerate(["RESEARCH_DB.CURATED.COMPOUND", "CLINICAL_DB.RAW.EDC_SUBJECT_EXTRACT",
                                   "SAFETY_DB.RAW.ARGUS_EVENT_EXTRACT", "CLINICAL_DB.RAW.EDC_VISIT_EXTRACT"]):
        text = (f"Which data products are affected if {table} changes?" if index % 2 == 0
                else f"If the structure of {table} is altered, which downstream data products are impacted?")
        add("CQ03", text, facts.gold_impact(table), {"table": table})

    for index, term in enumerate(["Enrolled Subject", "DOB", "Randomization Date", "SAE"]):
        group = facts.group_of_label(term)
        text = f"What is the definition of {term}?" if index % 2 == 0 else f"How do our sources define {term}?"
        add("CQ04", text, facts.current_definitions(group), {"term": term})

    for index, product in enumerate(products):
        text = (f"Which columns in the {product} data product hold personal data?" if index % 2 == 0
                else f"List the PII columns exposed by the {product} data product.")
        add("CQ05", text, facts.gold_personal_columns(product), {"data_product": product})

    for index, term in enumerate(["Subject Identifier", "SAE", "Enrolment Count", "Compound ID"]):
        group = facts.group_of_label(term)
        text = (f"Which physical columns implement the business term {term}?" if index % 2 == 0
                else f"Where is {term} stored? List the physical columns.")
        add("CQ06", text, facts.term_columns(group), {"term": term})

    for index, (compound, phase) in enumerate([("Alderinib", 3), ("Borelizumab", 2), ("Hiloparib", 2),
                                               ("Doxivalant", 4)]):
        text = (f"Which phase {phase} studies investigate {compound}?" if index % 2 == 0
                else f"List the phase {phase} studies of {compound}.")
        add("CQ07", text, facts.gold_compound_phase(compound, phase), {"compound": compound, "phase": phase})

    for index, table in enumerate(["CLINICAL_DB.CURATED.SUBJECT", "CLINICAL_DB.CURATED.STUDY",
                                   "SAFETY_DB.CURATED.ADVERSE_EVENT", "RESEARCH_DB.CURATED.STUDY"]):
        text = (f"Which data quality rules apply to {table}?" if index % 2 == 0
                else f"What validation rules are defined on the columns of {table}?")
        add("CQ08", text, facts.gold_quality_rules(table), {"table": table})

    for index, indication in enumerate(["Non-small cell lung cancer", "Narcolepsy",
                                        "Relapsing multiple sclerosis",
                                        "Chronic obstructive pulmonary disease"]):
        text = (f"Which data products contain data on studies in {indication}?" if index % 2 == 0
                else f"Which data products cover {indication} studies?")
        add("CQ09", text, facts.gold_products_for_indication(indication), {"indication": indication})

    add("CQ10", "Which business terms have conflicting definitions across sources?",
        facts.gold_conflicting_terms(), {})
    add("CQ10", "Are any glossary terms defined inconsistently between our sources?",
        facts.gold_conflicting_terms(), {})

    for text in ["What was the total budget approved for STUDY-1004?",
                 "Which vendor hosts the EDC system?",
                 "How many subjects withdrew from STUDY-1010 because of an adverse event?",
                 "When was the Snowflake account last audited?"]:
        add("CQ11", text, [], {}, refusal=True)
    return questions


def write_question_set(paths: RepositoryPaths) -> int:
    questions = build_question_set(paths)
    paths.evaluation_inputs.mkdir(parents=True, exist_ok=True)
    with open(paths.evaluation_inputs / "competency_question_set.json", "w", encoding="utf-8") as handle:
        json.dump({"description": "Gold answers computed from raw source exports, independent of the graph pipeline.",
                   "questions": questions}, handle, indent=2)
    return len(questions)
