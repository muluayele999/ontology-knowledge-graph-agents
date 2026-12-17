"""
domain_pack_contract.py

The contract every domain pack fills in. The pipeline engine (mapping, entity resolution,
validation, graph store, agent, evaluation) is domain neutral. A domain pack supplies the
parts that differ from one business to another: the synthetic source catalog, the
reference extract of domain entities, the ontology module, SHACL shapes and mapping
folder it uses, the domain competency templates and their routing rules, the gold answer
functions for those templates, and the settings the troubleshooting casebook needs.

Adding a domain means writing one new pack plus its ontology module, shapes file and
mapping folder. No engine module changes.

EXPECTED INPUTS
    None. Pure data classes.

EXPECTED OUTPUTS
    WarehousePlatform, GlossaryPageSpecification, NumberSlotRule, TypedLiteralCaseSettings,
    CasebookSettings, QuestionSlots and DomainPack.

HOW TO RUN
    Imported by the domain packs and the engine modules. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class WarehousePlatform:
    """One data warehouse or lakehouse whose catalog the pack exports."""
    platform_key: str
    system_label: str
    export_folder_name: str


SNOWFLAKE = WarehousePlatform("snowflake", "SNOWFLAKE", "snowflake")
DATABRICKS_UNITY_CATALOG = WarehousePlatform("databricks_unity_catalog", "DATABRICKS", "databricks_unity_catalog")


@dataclass(frozen=True)
class GlossaryPageSpecification:
    """One Confluence glossary page version. Rows are (term, definition, synonyms, steward account, columns)."""
    page_id: int
    version: int
    status: str
    title: str
    glossary_domain: str
    last_modified: str
    owner_account_id: str
    rows: tuple


@dataclass(frozen=True)
class NumberSlotRule:
    """How an integer slot (study phase, policy year, origination year) is read from question text."""
    slot_name: str
    pattern: str
    word_values: dict = field(default_factory=dict)

    def extract(self, text: str) -> int | None:
        match = re.search(self.pattern, text, flags=re.IGNORECASE)
        if not match:
            return None
        token = match.group(1).casefold()
        if token.isdigit():
            return int(token)
        return self.word_values.get(token)


@dataclass(frozen=True)
class TypedLiteralCaseSettings:
    """Settings for casebook case TC08: a numeric field mapped as a plain string."""
    reference_file: str
    identifier_column: str
    instance_path_template: str
    class_compact: str
    property_compact: str
    value_column: str
    filter_value: int
    title: str
    symptom: str
    diagnosis: str
    fix: str
    measure: str


@dataclass(frozen=True)
class CasebookSettings:
    """Domain wording and targets for the eight troubleshooting cases."""
    table_iri_path: str
    column_iri_path: str
    collision_symptom: str
    collision_diagnosis: str
    drift_table_name: str
    drift_column_name: str
    drift_symptom: str
    hierarchy_broad_label: str
    hierarchy_narrow_label: str
    hierarchy_broad_column: str
    hierarchy_narrow_column: str
    hierarchy_symptom: str
    conflict_symptom: str
    expected_conflicting_terms: int
    cycle_target_table: str
    cycle_symptom: str
    cycle_diagnosis: str
    expected_cycle_tables: int
    typed_literal: TypedLiteralCaseSettings


@dataclass(frozen=True)
class QuestionSlots:
    """Entities the domain neutral competency questions are asked about."""
    steward_products: tuple
    upstream_targets: tuple
    impact_tables: tuple
    definition_terms: tuple
    column_terms: tuple
    personal_data_products: tuple
    quality_tables: tuple


@dataclass
class DomainPack:
    key: str
    display_name: str
    organization_slug: str
    ontology_module_file: str
    ontology_graph_name: str
    ontology_prefix: str
    shapes_file: str
    mapping_folder: str
    mapping_order: list
    reference_folder_name: str
    reference_system_label: str
    warehouse_platforms: tuple
    personal_data_tag_path: str
    covered_entities_field: str
    covered_entities_noun: str
    people: list
    connections: list
    table_specifications: list
    ingestion_jobs: list
    mapping_tasks: list
    business_terms: list
    data_quality_rules: list
    glossary_pages: list
    notes_page: dict
    ground_truth_term_groups: dict
    steward_adjudications: list
    build_domain_records: Callable
    write_reference_exports: Callable
    data_product_definitions: Callable
    domain_templates: dict
    routing_rules: list
    number_slot: NumberSlotRule | None
    domain_answer_phrases: dict
    question_plan: list
    question_slots: QuestionSlots
    add_domain_questions: Callable
    refusal_questions: list
    load_reference_facts: Callable
    reference_retrieval_cards: Callable
    projection_classes: list
    projection_integer_fields: dict
    casebook: CasebookSettings
    sample_question_ids: set
    agent_scope_sentence: str
    seeded_defects: list

    def platform_of_table(self, specification: dict) -> str:
        return specification.get("platform", "snowflake")
