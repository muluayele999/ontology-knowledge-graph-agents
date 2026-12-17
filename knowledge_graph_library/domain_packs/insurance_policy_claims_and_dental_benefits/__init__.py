"""
Insurance policy, claims and dental benefits domain pack.

Personal and commercial property and casualty lines plus group dental benefits. Policy,
underwriting, dental eligibility and finance data sit in Snowflake; claims sit in a
Databricks lakehouse under Unity Catalog. The pack adds the claim triage decision (work
queues and the rules that route claims to them) so decision provenance can be queried and
validated alongside the data.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    DOMAIN_PACK, a DomainPack instance.

HOW TO RUN
    Loaded through knowledge_graph_library.domain_packs.load_domain_pack("insurance").

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from knowledge_graph_library.domain_pack_contract import DATABRICKS_UNITY_CATALOG, SNOWFLAKE, DomainPack
from knowledge_graph_library.domain_packs.insurance_policy_claims_and_dental_benefits import (
    competency_questions as questions)
from knowledge_graph_library.domain_packs.insurance_policy_claims_and_dental_benefits import source_catalog as catalog

DOMAIN_PACK = DomainPack(
    key="insurance",
    display_name="Insurance policy, claims and dental benefits",
    organization_slug="example-insurer",
    ontology_module_file="insurance_policy_claims_and_dental_benefits_module.ttl",
    ontology_graph_name="ontology/insurance",
    ontology_prefix="ins",
    shapes_file="insurance_module_shapes.ttl",
    mapping_folder="insurance_policy_claims_and_dental_benefits",
    mapping_order=["snowflake_metadata_mapping.yaml", "databricks_unity_catalog_mapping.yaml",
                   "idmc_catalog_mapping.yaml", "policy_and_claims_reference_mapping.yaml",
                   "confluence_glossary_mapping.yaml"],
    reference_folder_name="policy_and_claims_reference",
    reference_system_label="POLICY_AND_CLAIMS",
    warehouse_platforms=(SNOWFLAKE, DATABRICKS_UNITY_CATALOG),
    personal_data_tag_path="warehouse/tag/DATA_CLASSIFICATION/PERSONAL_DATA",
    covered_entities_field="covered_claim_ids",
    covered_entities_noun="claims",
    people=catalog.PEOPLE,
    connections=catalog.CONNECTIONS,
    table_specifications=catalog.TABLE_SPECIFICATIONS,
    ingestion_jobs=catalog.INGESTION_JOBS,
    mapping_tasks=catalog.MAPPING_TASKS,
    business_terms=catalog.BUSINESS_TERMS,
    data_quality_rules=catalog.DATA_QUALITY_RULES,
    glossary_pages=catalog.GLOSSARY_PAGES,
    notes_page=catalog.NOTES_PAGE,
    ground_truth_term_groups=catalog.GROUND_TRUTH_TERM_GROUPS,
    steward_adjudications=catalog.STEWARD_ADJUDICATIONS,
    build_domain_records=catalog.build_domain_records,
    write_reference_exports=catalog.write_reference_exports,
    data_product_definitions=catalog.data_products,
    domain_templates=questions.DOMAIN_TEMPLATES,
    routing_rules=questions.ROUTING_RULES,
    number_slot=questions.NUMBER_SLOT,
    domain_answer_phrases=questions.ANSWER_PHRASES,
    question_plan=questions.QUESTION_PLAN,
    question_slots=questions.QUESTION_SLOTS,
    add_domain_questions=questions.add_domain_questions,
    refusal_questions=questions.REFUSAL_QUESTIONS,
    load_reference_facts=questions.load_reference_facts,
    reference_retrieval_cards=questions.reference_retrieval_cards,
    projection_classes=questions.PROJECTION_CLASSES,
    projection_integer_fields=questions.PROJECTION_INTEGER_FIELDS,
    casebook=questions.CASEBOOK,
    sample_question_ids=questions.SAMPLE_QUESTION_IDS,
    agent_scope_sentence=questions.AGENT_SCOPE_SENTENCE,
    seeded_defects=questions.SEEDED_DEFECTS,
)
