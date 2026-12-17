"""
Consumer and commercial lending domain pack.

The lending lifecycle (origination, underwriting, servicing, credit risk and collections)
held in one Snowflake account, with the loan and loan application classes aligned to the
FIBO LOAN domain.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    DOMAIN_PACK, a DomainPack instance.

HOW TO RUN
    Loaded through knowledge_graph_library.domain_packs.load_domain_pack("lending").

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from knowledge_graph_library.domain_pack_contract import SNOWFLAKE, DomainPack
from knowledge_graph_library.domain_packs.consumer_and_commercial_lending import competency_questions as questions
from knowledge_graph_library.domain_packs.consumer_and_commercial_lending import source_catalog as catalog

DOMAIN_PACK = DomainPack(
    key="lending",
    display_name="Consumer and commercial lending",
    organization_slug="example-bank",
    ontology_module_file="consumer_and_commercial_lending_module.ttl",
    ontology_graph_name="ontology/lending",
    ontology_prefix="lend",
    shapes_file="lending_module_shapes.ttl",
    mapping_folder="consumer_and_commercial_lending",
    mapping_order=["snowflake_metadata_mapping.yaml", "idmc_catalog_mapping.yaml",
                   "loan_servicing_reference_mapping.yaml", "confluence_glossary_mapping.yaml"],
    reference_folder_name="loan_servicing_reference",
    reference_system_label="LOAN_SERVICING",
    warehouse_platforms=(SNOWFLAKE,),
    personal_data_tag_path="warehouse/tag/DATA_CLASSIFICATION/PERSONAL_DATA",
    covered_entities_field="covered_loan_ids",
    covered_entities_noun="loans",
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
