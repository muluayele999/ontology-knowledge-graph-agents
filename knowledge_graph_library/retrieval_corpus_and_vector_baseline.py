"""
retrieval_corpus_and_vector_baseline.py

The comparison arm without a curated graph: plain retrieval over text built from the same
sources the graph was built from.

Corpus (one chunk per unit a document index would hold)
    one chunk per Confluence glossary row, data product page and notes page
    one table card per Snowflake table: comment, columns, data types, tags
    one card per IDMC integration task, data product, business term and data quality rule
    one card per CTMS study
Retrieval is TF-IDF cosine similarity over word unigrams and bigrams, top k chunks.

Readers
    deterministic   extracts entity names of the expected answer type that appear in the
                    retrieved chunks (using the graph label dictionary to recognize names),
                    or, for definition questions, the Definition field of glossary rows whose
                    Term or Synonyms field contains the words of the question's term
    language model  reads the retrieved chunks and lists answers (ollama or bedrock)
The deterministic reader gets an entity dictionary a plain document index would not have,
so its scores are an upper bound for extractive reading over this corpus.

The same corpus is exported as text documents for the Bedrock Knowledge Bases managed
GraphRAG arm, which needs an S3 data source.

EXPECTED INPUTS
    input_data/source_exports/**, parsed Confluence output from stage 3.

EXPECTED OUTPUTS
    list of chunk dicts; exported .txt documents.

HOW TO RUN
    Used by stage 6 (document export) and stage 8 (comparison).

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_corpus(paths, parsed_confluence_folder: Path) -> list[dict]:
    chunks = []
    pages = json.loads((parsed_confluence_folder / "pages.json").read_text(encoding="utf-8"))
    rows = json.loads((parsed_confluence_folder / "glossary_rows.json").read_text(encoding="utf-8"))
    idmc = json.loads((paths.idmc_exports / "idmc_catalog_export.json").read_text(encoding="utf-8"))
    name_by_email = {u["email"]: u["full_name"] for u in idmc["users"]}
    for row in rows:
        chunks.append({"chunk_id": f"confluence-{row['page_id']}-v{row['page_version']}-{row['term_slug']}",
                       "text": (f"Glossary page {row['page_title']} version {row['page_version']} ({row['page_status']}). "
                                f"Term: {row['term']}. Definition: {row['definition']} "
                                f"Synonyms: {', '.join(row['synonyms']) or 'none'}. "
                                f"Steward: {name_by_email.get(row['steward_email'], 'unknown')}. "
                                f"Physical columns: {', '.join(row['physical_columns']) or 'none'}.")})
    for page in pages:
        if page["page_type"] != "glossary":
            chunks.append({"chunk_id": f"confluence-{page['page_id']}-v{page['version']}",
                           "text": f"Confluence page {page['title']} ({page['status']}). {page['plain_text']}"})
    tables = _read_csv(paths.snowflake_exports / "information_schema_tables.csv")
    columns = defaultdict(list)
    for column in _read_csv(paths.snowflake_exports / "information_schema_columns.csv"):
        columns[(column["TABLE_CATALOG"], column["TABLE_SCHEMA"], column["TABLE_NAME"])].append(column)
    tags = defaultdict(list)
    for tag in _read_csv(paths.snowflake_exports / "tag_references.csv"):
        tags[(tag["OBJECT_DATABASE"], tag["OBJECT_SCHEMA"], tag["OBJECT_NAME"], tag["COLUMN_NAME"])].append(
            f"{tag['TAG_NAME']}={tag['TAG_VALUE']}")
    for table in tables:
        key = (table["TABLE_CATALOG"], table["TABLE_SCHEMA"], table["TABLE_NAME"])
        fqn = ".".join(key)
        column_text = "; ".join(
            f"{fqn}.{c['COLUMN_NAME']} {c['DATA_TYPE']} {c['COMMENT']}"
            + (f" tags {', '.join(tags[key + (c['COLUMN_NAME'],)])}" if tags[key + (c['COLUMN_NAME'],)] else "")
            for c in columns[key])
        chunks.append({"chunk_id": f"snowflake-{fqn}",
                       "text": f"Snowflake table {fqn}. {table['COMMENT']} Columns: {column_text}."})
    for task in idmc["mapping_tasks"]:
        chunks.append({"chunk_id": f"idmc-task-{task['task_id']}",
                       "text": (f"IDMC integration task {task['task_id']} {task['name']} reads "
                                f"{', '.join(task['source_objects'])} and writes {task['target_object']}.")})
    for product in idmc["data_products"]:
        chunks.append({"chunk_id": f"idmc-product-{product['data_product_id']}",
                       "text": (f"Data product {product['name']} ({product['data_product_id']}). "
                                f"Steward: {name_by_email.get(product['steward_email'], 'not assigned')}. "
                                f"Output table: {', '.join(product['output_tables'])}. {product['description']} "
                                f"Covered studies: {', '.join(product['covered_study_ids']) or 'none'}.")})
    for term in idmc["business_terms"]:
        chunks.append({"chunk_id": f"idmc-term-{term['term_id']}",
                       "text": (f"IDMC business term {term['name']} ({term['domain']}). Term: {term['name']}. "
                                f"Definition: {term['definition']} Linked columns: {', '.join(term['linked_columns'])}.")})
    for rule in idmc["data_quality_rules"]:
        chunks.append({"chunk_id": f"idmc-rule-{rule['rule_id']}",
                       "text": (f"Data quality rule {rule['rule_id']} {rule['name']} ({rule['dimension']}) "
                                f"applies to {', '.join(rule['applies_to'])}.")})
    compounds = {c["COMPOUND_CODE"]: c["COMPOUND_NAME"] for c in _read_csv(paths.ctms_reference_exports / "compounds.csv")}
    indications = {i["INDICATION_CODE"]: i["INDICATION_NAME"] for i in _read_csv(paths.ctms_reference_exports / "indications.csv")}
    for study in _read_csv(paths.ctms_reference_exports / "studies.csv"):
        chunks.append({"chunk_id": f"ctms-{study['STUDY_ID']}",
                       "text": (f"Study {study['STUDY_ID']}: {study['STUDY_TITLE']}. Phase {study['PHASE']}. "
                                f"Status {study['STATUS']}. Compound {compounds[study['COMPOUND_CODE']]} "
                                f"({study['COMPOUND_CODE']}). Indication {indications[study['INDICATION_CODE']]} "
                                f"({study['INDICATION_CODE']}).")})
    return chunks


def export_corpus_documents(chunks: list[dict], output_folder: Path) -> int:
    output_folder.mkdir(parents=True, exist_ok=True)
    for chunk in chunks:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", chunk["chunk_id"])
        (output_folder / f"{safe}.txt").write_text(chunk["text"] + "\n", encoding="utf-8")
    return len(chunks)


class VectorRetrievalBaseline:
    def __init__(self, chunks: list[dict], top_k: int):
        self.chunks = chunks
        self.top_k = top_k
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform([c["text"] for c in chunks])

    def retrieve(self, question: str) -> list[dict]:
        scores = cosine_similarity(self.vectorizer.transform([question]), self.matrix)[0]
        ranked = sorted(range(len(self.chunks)), key=lambda i: -scores[i])[: self.top_k]
        return [dict(self.chunks[i], score=round(float(scores[i]), 4)) for i in ranked]

    @staticmethod
    def read_deterministically(question: str, retrieved: list[dict], answer_class: str, label_index,
                               slot_iris: list[str], term_mention: str = "") -> list[str]:
        if answer_class == "literal":
            definitions = {}
            wanted = term_mention.casefold()
            for chunk in retrieved:
                match = re.search(r"Term: (.*?)\. Definition: (.*?\.)\s", chunk["text"] + " ")
                synonyms = re.search(r"Synonyms: (.*?)\. Steward", chunk["text"])
                names = [match.group(1)] if match else []
                if synonyms:
                    names += [s.strip() for s in synonyms.group(1).split(",")]
                if match and wanted and any(wanted == n.casefold() for n in names):
                    definitions.setdefault(" ".join(match.group(2).split()).casefold(), match.group(2))
            return sorted(definitions.values())
        answers = set()
        for chunk in retrieved:
            for mention in label_index.find_mentions(chunk["text"]):
                for entity in mention["entities"]:
                    if answer_class in label_index.types_of(entity) and entity not in slot_iris:
                        answers.add(label_index.label_of(entity))
        return sorted(answers)
