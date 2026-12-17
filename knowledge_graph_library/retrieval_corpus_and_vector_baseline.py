"""
retrieval_corpus_and_vector_baseline.py

The comparison arm without a curated graph: plain retrieval over text built from the same
sources the graph was built from.

Corpus (one chunk per unit a document index would hold)
    one chunk per Confluence glossary row, data product page and notes page
    one table card per Snowflake or Databricks table: comment, columns, data types, tags
    one card per IDMC integration task, data product, business term and data quality rule
    one card per domain entity in the pack's reference extract (study, policy, claim, loan)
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
    domain_runs/<domain>/input_data/source_exports/**, parsed Confluence output from stage 3,
    and the active DomainPack.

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


def _warehouse_table_cards(paths, platform) -> list[dict]:
    folder = paths.warehouse_exports(platform)
    if platform.platform_key == "snowflake":
        tables = [{"key": (r["TABLE_CATALOG"], r["TABLE_SCHEMA"], r["TABLE_NAME"]), "comment": r["COMMENT"]}
                  for r in _read_csv(folder / "information_schema_tables.csv")]
        column_rows = [((r["TABLE_CATALOG"], r["TABLE_SCHEMA"], r["TABLE_NAME"]), r["COLUMN_NAME"], r["DATA_TYPE"],
                        r["COMMENT"]) for r in _read_csv(folder / "information_schema_columns.csv")]
        tag_rows = [((r["OBJECT_DATABASE"], r["OBJECT_SCHEMA"], r["OBJECT_NAME"], r["COLUMN_NAME"]),
                     f"{r['TAG_NAME']}={r['TAG_VALUE']}") for r in _read_csv(folder / "tag_references.csv")]
        noun, prefix = "Snowflake table", "snowflake"
    else:
        tables = [{"key": (r["table_catalog"], r["table_schema"], r["table_name"]), "comment": r["comment"]}
                  for r in _read_csv(folder / "information_schema_tables.csv")]
        column_rows = [((r["table_catalog"], r["table_schema"], r["table_name"]), r["column_name"], r["data_type"],
                        r["comment"]) for r in _read_csv(folder / "information_schema_columns.csv")]
        tag_rows = [((r["catalog_name"], r["schema_name"], r["table_name"], r["column_name"]),
                     f"{r['tag_name']}={r['tag_value']}") for r in _read_csv(folder / "column_tags.csv")]
        noun, prefix = "Databricks Unity Catalog table", "databricks"
    columns = defaultdict(list)
    for key, name, data_type, comment in column_rows:
        columns[key].append((name, data_type, comment))
    tags = defaultdict(list)
    for key, text in tag_rows:
        tags[key].append(text)
    cards = []
    for table in tables:
        key = table["key"]
        fqn = ".".join(key)
        column_text = "; ".join(
            f"{fqn}.{name} {data_type} {comment}"
            + (f" tags {', '.join(tags[key + (name,)])}" if tags[key + (name,)] else "")
            for name, data_type, comment in columns[key])
        cards.append({"chunk_id": f"{prefix}-{fqn}", "text": f"{noun} {fqn}. {table['comment']} Columns: {column_text}."})
    return cards


def build_corpus(paths, pack, parsed_confluence_folder: Path) -> list[dict]:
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
    for platform in pack.warehouse_platforms:
        chunks.extend(_warehouse_table_cards(paths, platform))
    for task in idmc["mapping_tasks"]:
        chunks.append({"chunk_id": f"idmc-task-{task['task_id']}",
                       "text": (f"IDMC integration task {task['task_id']} {task['name']} reads "
                                f"{', '.join(task['source_objects'])} and writes {task['target_object']}.")})
    for product in idmc["data_products"]:
        chunks.append({"chunk_id": f"idmc-product-{product['data_product_id']}",
                       "text": (f"Data product {product['name']} ({product['data_product_id']}). "
                                f"Steward: {name_by_email.get(product['steward_email'], 'not assigned')}. "
                                f"Output table: {', '.join(product['output_tables'])}. {product['description']} "
                                f"Covered {pack.covered_entities_noun}: "
                                f"{', '.join(product[pack.covered_entities_field]) or 'none'}.")})
    for term in idmc["business_terms"]:
        chunks.append({"chunk_id": f"idmc-term-{term['term_id']}",
                       "text": (f"IDMC business term {term['name']} ({term['domain']}). Term: {term['name']}. "
                                f"Definition: {term['definition']} Linked columns: {', '.join(term['linked_columns'])}.")})
    for rule in idmc["data_quality_rules"]:
        chunks.append({"chunk_id": f"idmc-rule-{rule['rule_id']}",
                       "text": (f"Data quality rule {rule['rule_id']} {rule['name']} ({rule['dimension']}) "
                                f"applies to {', '.join(rule['applies_to'])}.")})
    chunks.extend(pack.reference_retrieval_cards(paths.reference_exports(pack)))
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
