"""
Pharma research and development domain pack.

Clinical studies, compounds, indications, investigator sites and safety cases, held in one
Snowflake account and described in IDMC, Confluence and a CTMS reference extract. This is
the v1 domain, kept figure for figure so the published v1 results reproduce.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    DOMAIN_PACK, a DomainPack instance.

HOW TO RUN
    Loaded through knowledge_graph_library.domain_packs.load_domain_pack("pharma").

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from knowledge_graph_library.domain_pack_contract import SNOWFLAKE, DomainPack
from knowledge_graph_library.domain_packs.pharma_research_and_development import competency_questions as questions
from knowledge_graph_library.domain_packs.pharma_research_and_development import source_catalog as catalog

DOMAIN_PACK = DomainPack(
    key="pharma",
    display_name="Pharma research and development",
    organization_slug="example-pharma",
    ontology_module_file="pharma_research_and_development_module.ttl",
    ontology_graph_name="ontology/pharma",
    ontology_prefix="pharma",
    shapes_file="pharma_module_shapes.ttl",
    mapping_folder="pharma_research_and_development",
    mapping_order=["snowflake_metadata_mapping.yaml", "idmc_catalog_mapping.yaml",
                   "ctms_reference_mapping.yaml", "confluence_glossary_mapping.yaml"],
    reference_folder_name="ctms_reference",
    reference_system_label="CTMS",
    warehouse_platforms=(SNOWFLAKE,),
    personal_data_tag_path="snowflake/tag/DATA_CLASSIFICATION/PERSONAL_DATA",
    covered_entities_field="covered_study_ids",
    covered_entities_noun="studies",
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
