"""
synthetic_source_generator.py

Writes the synthetic enterprise source exports for one domain pack. The catalog content
(tables, tasks, terms, glossary pages, people) comes from the pack; this module only
renders it in the layouts the real exports use. Everything is produced from a fixed random
seed, so two runs give byte identical files.

Layouts written:
    Snowflake INFORMATION_SCHEMA tables and columns, plus a TAG_REFERENCES export
    Databricks Unity Catalog information_schema tables and columns, plus column_tags
        (only for packs whose tables include the databricks_unity_catalog platform)
    Informatica IDMC catalog export: users, connections, ingestion jobs, mapping tasks with
        column mappings, business terms, data quality rules and data products
    The pack's reference extract of domain entities (CTMS, policy and claims, loan servicing)
    Confluence pages in storage format: glossary pages, one page per data product and one
        archived notes page
    Steward adjudication log for entity resolution review items
    Ground truth term equivalence used only for scoring entity resolution and building gold answers

EXPECTED INPUTS
    The active DomainPack and the random seed from configuration/pipeline_settings.yaml.

EXPECTED OUTPUTS
    domain_runs/<domain>/input_data/source_exports/snowflake/*.csv
    domain_runs/<domain>/input_data/source_exports/databricks_unity_catalog/*.csv (when used)
    domain_runs/<domain>/input_data/source_exports/idmc/idmc_catalog_export.json
    domain_runs/<domain>/input_data/source_exports/<reference folder>/*.csv
    domain_runs/<domain>/input_data/source_exports/confluence/page_index.json and pages/*.xml
    domain_runs/<domain>/input_data/steward_inputs/steward_adjudication_log.csv
    domain_runs/<domain>/input_data/steward_inputs/ground_truth_term_equivalence.json

HOW TO RUN
    Called by pipeline_stages/stage_01_generate_synthetic_sources.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json
import random

from knowledge_graph_library.domain_pack_contract import DATABRICKS_UNITY_CATALOG, SNOWFLAKE
from knowledge_graph_library.domain_packs.source_catalog_helpers import write_csv
from knowledge_graph_library.paths_and_settings import RepositoryPaths


def write_snowflake_exports(paths: RepositoryPaths, pack, rng: random.Random) -> None:
    table_rows, column_rows, tag_rows = [], [], []
    for spec in pack.table_specifications:
        if pack.platform_of_table(spec) != SNOWFLAKE.platform_key:
            continue
        table_rows.append([spec["database"], spec["schema"], spec["table"], "BASE TABLE",
                           rng.randint(200, 250000), spec["comment"], f"{spec['database']}_OWNER_ROLE"])
        for position, column in enumerate(spec["columns"], start=1):
            column_rows.append([spec["database"], spec["schema"], spec["table"], column["name"], position,
                                column["data_type"], column["nullable"], column["comment"]])
            for tag_name, tag_value in column["tags"]:
                tag_rows.append([spec["database"], spec["schema"], spec["table"], column["name"],
                                 "COLUMN", tag_name, tag_value])
    folder = paths.warehouse_exports(SNOWFLAKE)
    write_csv(folder / "information_schema_tables.csv",
              ["TABLE_CATALOG", "TABLE_SCHEMA", "TABLE_NAME", "TABLE_TYPE", "ROW_COUNT", "COMMENT", "TABLE_OWNER"],
              table_rows)
    write_csv(folder / "information_schema_columns.csv",
              ["TABLE_CATALOG", "TABLE_SCHEMA", "TABLE_NAME", "COLUMN_NAME", "ORDINAL_POSITION",
               "DATA_TYPE", "IS_NULLABLE", "COMMENT"], column_rows)
    write_csv(folder / "tag_references.csv",
              ["OBJECT_DATABASE", "OBJECT_SCHEMA", "OBJECT_NAME", "COLUMN_NAME", "DOMAIN", "TAG_NAME", "TAG_VALUE"],
              tag_rows)


def write_databricks_unity_catalog_exports(paths: RepositoryPaths, pack) -> bool:
    specifications = [s for s in pack.table_specifications
                      if pack.platform_of_table(s) == DATABRICKS_UNITY_CATALOG.platform_key]
    if not specifications:
        return False
    table_rows, column_rows, tag_rows = [], [], []
    for spec in specifications:
        table_rows.append([spec["database"], spec["schema"], spec["table"], "MANAGED", spec["comment"],
                           f"{spec['database']}_owners"])
        for position, column in enumerate(spec["columns"], start=1):
            column_rows.append([spec["database"], spec["schema"], spec["table"], column["name"], position,
                                column["data_type"], column["nullable"], column["comment"]])
            for tag_name, tag_value in column["tags"]:
                tag_rows.append([spec["database"], spec["schema"], spec["table"], column["name"], tag_name, tag_value])
    folder = paths.warehouse_exports(DATABRICKS_UNITY_CATALOG)
    write_csv(folder / "information_schema_tables.csv",
              ["table_catalog", "table_schema", "table_name", "table_type", "comment", "table_owner"], table_rows)
    write_csv(folder / "information_schema_columns.csv",
              ["table_catalog", "table_schema", "table_name", "column_name", "ordinal_position",
               "data_type", "is_nullable", "comment"], column_rows)
    write_csv(folder / "column_tags.csv",
              ["catalog_name", "schema_name", "table_name", "column_name", "tag_name", "tag_value"], tag_rows)
    return True


def write_idmc_export(paths: RepositoryPaths, pack, products: list[dict]) -> None:
    export = {
        "export_metadata": {"product": "Informatica Intelligent Data Management Cloud",
                            "export_type": "catalog_and_lineage", "exported_at": "2026-12-14T06:00:00Z",
                            "organization": pack.organization_slug},
        "users": [{"email": p["email"], "full_name": p["full_name"], "department": p["department"]}
                  for p in pack.people],
        "connections": pack.connections,
        "ingestion_jobs": [{"job_id": j, "source_system": s, "target_object": t} for j, s, t in pack.ingestion_jobs],
        "mapping_tasks": [],
        "business_terms": [],
        "data_quality_rules": [],
        "data_products": products,
    }
    for task in pack.mapping_tasks:
        target_table = task["target"]
        source_lookup = {source.split(".")[-1]: source for source in task["sources"]}
        column_mappings = []
        for source_ref, target_column, expression in task["column_mappings"]:
            source_table_short, source_column = source_ref.split(".")
            column_mappings.append({"source_column": f"{source_lookup[source_table_short]}.{source_column}",
                                    "target_column": f"{target_table}.{target_column}",
                                    "expression": expression})
        export["mapping_tasks"].append({"task_id": task["task_id"], "name": task["name"],
                                        "source_objects": task["sources"], "target_object": target_table,
                                        "column_mappings": column_mappings})
    for term_id, name, domain, definition, columns in pack.business_terms:
        export["business_terms"].append({"term_id": term_id, "name": name, "domain": domain,
                                         "definition": definition, "linked_columns": columns})
    for rule_id, name, dimension, expression, columns in pack.data_quality_rules:
        export["data_quality_rules"].append({"rule_id": rule_id, "name": name, "dimension": dimension,
                                             "expression": expression, "applies_to": columns})
    paths.idmc_exports.mkdir(parents=True, exist_ok=True)
    with open(paths.idmc_exports / "idmc_catalog_export.json", "w", encoding="utf-8") as handle:
        json.dump(export, handle, indent=2)


def _xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _user_link(account_id: str) -> str:
    if not account_id:
        return "to be assigned"
    return f'<ac:link><ri:user ri:account-id="{account_id}"/></ac:link>'


def _glossary_page_body(title: str, owner_account: str, rows: tuple) -> str:
    header = ("<tr><th>Term</th><th>Definition</th><th>Synonyms</th><th>Steward</th>"
              "<th>Physical columns</th></tr>")
    body_rows = []
    for term, definition, synonyms, steward, columns in rows:
        column_cells = "".join(f"<code>{_xml_escape(c)}</code>" for c in columns.split(";") if c.strip())
        body_rows.append(f"<tr><td>{_xml_escape(term)}</td><td>{_xml_escape(definition)}</td>"
                         f"<td>{_xml_escape(synonyms)}</td><td>{_user_link(steward)}</td>"
                         f"<td>{column_cells}</td></tr>")
    return (f"<h1>{_xml_escape(title)}</h1>"
            f"<p>Page owner: {_user_link(owner_account)}. Definitions on this page are approved by the "
            f"data governance council.</p>"
            f'<ac:structured-macro ac:name="info"><ac:rich-text-body><p>Use the term in the first column '
            f"when naming new columns.</p></ac:rich-text-body></ac:structured-macro>"
            f"<table><tbody>{header}{''.join(body_rows)}</tbody></table>")


def write_confluence_pages(paths: RepositoryPaths, pack, products: list[dict]) -> int:
    folder = paths.confluence_synthetic_exports
    pages_folder = folder / "pages"
    pages_folder.mkdir(parents=True, exist_ok=True)
    account_by_email = {p["email"]: p["confluence_account_id"] for p in pack.people}
    index = []

    def add_page(page_id, version, status, title, page_type, glossary_domain, modified, body):
        file_name = f"page_{page_id}_v{version}.xml"
        (pages_folder / file_name).write_text(body, encoding="utf-8")
        index.append({"page_id": str(page_id), "version": version, "status": status, "title": title,
                      "space_key": "DATAGOV", "page_type": page_type, "glossary_domain": glossary_domain,
                      "last_modified": modified, "file_name": file_name})

    for page in pack.glossary_pages:
        add_page(page.page_id, page.version, page.status, page.title, "glossary", page.glossary_domain,
                 page.last_modified, _glossary_page_body(page.title, page.owner_account_id, page.rows))
    for offset, product in enumerate(products):
        account = account_by_email.get(product["steward_email"], "")
        covered = product[pack.covered_entities_field]
        body = (f"<h1>{_xml_escape(product['name'])}</h1>"
                f"<p>Data product {product['data_product_id']}. Steward: {_user_link(account)}.</p>"
                f"<p>{_xml_escape(product['description'])}</p>"
                f"<p>Output table: <code>{product['output_tables'][0]}</code></p>"
                f"<p>Covered {pack.covered_entities_noun}: {_xml_escape(', '.join(covered) or 'none')}</p>")
        add_page(2001 + offset, 1, "current", f"Data product: {product['name']}", "data_product", "",
                 "2026-11-20T10:00:00Z", body)
    notes = pack.notes_page
    add_page(notes["page_id"], notes["version"], notes["status"], notes["title"], "notes", "",
             notes["last_modified"], notes["body"])
    with open(folder / "page_index.json", "w", encoding="utf-8") as handle:
        json.dump({"space_key": "DATAGOV", "users": [{"account_id": p["confluence_account_id"],
                                                     "display_name": p["full_name"], "email": p["email"]}
                                                    for p in pack.people],
                   "pages": index}, handle, indent=2)
    return len(index)


def write_steward_inputs(paths: RepositoryPaths, pack) -> None:
    folder = paths.steward_inputs
    write_csv(folder / "steward_adjudication_log.csv",
              ["LABEL_A", "LABEL_B", "DECISION", "DECIDED_BY", "RATIONALE"],
              [list(row) for row in pack.steward_adjudications])
    with open(folder / "ground_truth_term_equivalence.json", "w", encoding="utf-8") as handle:
        json.dump({"purpose": "Used only to score entity resolution and to build gold answers. "
                              "The pipeline itself never reads this file.",
                   "groups": pack.ground_truth_term_groups}, handle, indent=2)


def generate_all_sources(paths: RepositoryPaths, pack, random_seed: int) -> dict:
    rng = random.Random(random_seed)
    records = pack.build_domain_records(rng)
    write_snowflake_exports(paths, pack, rng)
    has_databricks = write_databricks_unity_catalog_exports(paths, pack)
    pack.write_reference_exports(paths.reference_exports(pack), records)
    products = pack.data_product_definitions(records)
    write_idmc_export(paths, pack, products)
    pages = write_confluence_pages(paths, pack, products)
    write_steward_inputs(paths, pack)
    counts = {"domain": pack.key}
    counts.update({key: len(value) for key, value in records.items() if isinstance(value, list)})
    counts.update({"tables": len(pack.table_specifications),
                   "databricks_tables": sum(1 for s in pack.table_specifications
                                            if pack.platform_of_table(s) == DATABRICKS_UNITY_CATALOG.platform_key)
                   if has_databricks else 0,
                   "columns": sum(len(t["columns"]) for t in pack.table_specifications),
                   "mapping_tasks": len(pack.mapping_tasks), "business_terms": len(pack.business_terms),
                   "data_quality_rules": len(pack.data_quality_rules), "data_products": len(products),
                   "confluence_pages": pages})
    return counts
