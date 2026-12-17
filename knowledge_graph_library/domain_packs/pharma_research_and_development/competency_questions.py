"""
competency_questions.py

Domain side of the pharma research and development pack: the two templates that reach into
the pharma ontology module (CQ07 studies of a compound in a phase, CQ09 data products that
carry data on studies in an indication), their routing rules and answer wording, the gold
answer functions computed from the raw CTMS extract, the retrieval cards for the vector
baseline, and the casebook settings.

EXPECTED INPUTS
    The CTMS reference extract folder written by stage 1, and a SourceFacts object.

EXPECTED OUTPUTS
    Values that pharma_research_and_development/__init__.py assembles into DOMAIN_PACK.

HOW TO RUN
    Imported by the pharma domain pack. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from pathlib import Path

from knowledge_graph_library.competency_query_templates import CompetencyTemplate
from knowledge_graph_library.deterministic_question_classifier import (GENERIC_ROUTING_RULES,
                                                                       RULE_DATA_PRODUCT_COVERAGE_PATTERN)
from knowledge_graph_library.domain_pack_contract import (CasebookSettings, NumberSlotRule, QuestionSlots,
                                                          TypedLiteralCaseSettings)
from knowledge_graph_library.domain_packs.source_catalog_helpers import read_csv
from knowledge_graph_library.namespaces import PHARMA

DOMAIN_TEMPLATES = {
    "CQ07": CompetencyTemplate(
        template_id="CQ07",
        title="Studies of a compound in a given phase",
        slot_classes={"compound": ["pharma:Compound"], "phase": ["xsd:integer"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?compound ?phase ?g1 ?g2 WHERE {
    VALUES ?compound { $compound }
    GRAPH ?g1 { ?answer pharma:investigatesCompound ?compound . }
    GRAPH ?g2 { ?answer pharma:phaseNumber ?phase . }
    FILTER (?phase = $phase)
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "pharma:investigatesCompound", "?compound", "?g1"),
                        ("?answer", "pharma:phaseNumber", "?phase", "?g2")],
        claims=[("?answer", "pharma:investigatesCompound", "?compound"), ("?answer", "pharma:phaseNumber", "?phase")],
        answer_class="pharma:ClinicalStudy",
        opencypher={"pharma:Compound":
                    ("MATCH (s:ClinicalStudy)-[:investigatesCompound]->(c:Compound {iri: $iri}) "
                     "WHERE s.phaseNumber = $phase RETURN DISTINCT s.name AS answer")},
    ),
    "CQ09": CompetencyTemplate(
        template_id="CQ09",
        title="Data products that carry data on studies in an indication",
        slot_classes={"indication": ["pharma:Indication"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?indication ?study ?g1 ?g2 WHERE {
    VALUES ?indication { $indication }
    GRAPH ?g1 { ?study pharma:targetsIndication ?indication . }
    GRAPH ?g2 { ?answer pharma:containsDataOnStudy ?study . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?study", "pharma:targetsIndication", "?indication", "?g1"),
                        ("?answer", "pharma:containsDataOnStudy", "?study", "?g2")],
        claims=[("?study", "pharma:targetsIndication", "?indication"), ("?answer", "pharma:containsDataOnStudy", "?study")],
        answer_class="okg:DataProduct",
        opencypher={"pharma:Indication":
                    ("MATCH (p:DataProduct)-[:containsDataOnStudy]->(s:ClinicalStudy)-[:targetsIndication]->"
                     "(i:Indication {iri: $iri}) RETURN DISTINCT p.name AS answer")},
    ),
}

ROUTING_RULES = GENERIC_ROUTING_RULES + [
    ("CQ07", r"\bphase\s+(\d|i{1,3}|iv)\b.*\b(stud(y|ies)|trials?)\b|\b(stud(y|ies)|trials?)\b.*\bphase\s+(\d|i{1,3}|iv)\b"),
    ("CQ09", RULE_DATA_PRODUCT_COVERAGE_PATTERN),
]

NUMBER_SLOT = NumberSlotRule("phase", r"\bphase\s+(\d|iv|iii|ii|i)\b", {"i": 1, "ii": 2, "iii": 3, "iv": 4})

ANSWER_PHRASES = {
    "CQ07": ("Phase {phase} studies of {target}: {answers}.", "No phase {phase} study of {target} is recorded."),
    "CQ09": ("Data products carrying data on {target} studies: {answers}.", "No data product carries data on {target} studies."),
}

PRODUCTS = ("Study Enrollment Summary", "Subject Visit Timeline", "Adverse Event Signal Input", "Compound Potency Panel")

QUESTION_SLOTS = QuestionSlots(
    steward_products=PRODUCTS,
    upstream_targets=("Study Enrollment Summary", "Subject Visit Timeline", "Compound Potency Panel",
                      "CLINICAL_DB.CURATED.STUDY_SITE_ENROLLMENT", "SAFETY_DB.CURATED.ADVERSE_EVENT"),
    impact_tables=("RESEARCH_DB.CURATED.COMPOUND", "CLINICAL_DB.RAW.EDC_SUBJECT_EXTRACT",
                   "SAFETY_DB.RAW.ARGUS_EVENT_EXTRACT", "CLINICAL_DB.RAW.EDC_VISIT_EXTRACT"),
    definition_terms=("Enrolled Subject", "DOB", "Randomization Date", "SAE"),
    personal_data_products=PRODUCTS,
    column_terms=("Subject Identifier", "SAE", "Enrolment Count", "Compound ID"),
    quality_tables=("CLINICAL_DB.CURATED.SUBJECT", "CLINICAL_DB.CURATED.STUDY",
                    "SAFETY_DB.CURATED.ADVERSE_EVENT", "RESEARCH_DB.CURATED.STUDY"),
)

QUESTION_PLAN = ["CQ01", "CQ02", "CQ03", "CQ04", "CQ05", "CQ06", "CQ07", "CQ08", "CQ09", "CQ10", "CQ11"]

REFUSAL_QUESTIONS = ["What was the total budget approved for STUDY-1004?",
                     "Which vendor hosts the EDC system?",
                     "How many subjects withdrew from STUDY-1010 because of an adverse event?",
                     "When was the Snowflake account last audited?"]


def load_reference_facts(folder: Path) -> dict:
    return {"studies": read_csv(folder / "studies.csv"), "compounds": read_csv(folder / "compounds.csv"),
            "indications": read_csv(folder / "indications.csv")}


def gold_compound_phase(facts, compound_name: str, phase: int) -> list[str]:
    reference = facts.reference
    codes = {c["COMPOUND_CODE"] for c in reference["compounds"]
             if c["COMPOUND_NAME"] == compound_name or c["COMPOUND_CODE"] == compound_name}
    return sorted(s["STUDY_ID"] for s in reference["studies"] if s["COMPOUND_CODE"] in codes and int(s["PHASE"]) == phase)


def gold_products_for_indication(facts, indication_name: str) -> list[str]:
    reference = facts.reference
    code = next(i["INDICATION_CODE"] for i in reference["indications"] if i["INDICATION_NAME"] == indication_name)
    study_ids = {s["STUDY_ID"] for s in reference["studies"] if s["INDICATION_CODE"] == code}
    return sorted(p["name"] for p in facts.products.values() if study_ids & set(p["covered_study_ids"]))


def add_domain_questions(competency_question_id: str, facts, add) -> None:
    if competency_question_id == "CQ07":
        for index, (compound, phase) in enumerate([("Alderinib", 3), ("Borelizumab", 2), ("Hiloparib", 2),
                                                   ("Doxivalant", 4)]):
            text = (f"Which phase {phase} studies investigate {compound}?" if index % 2 == 0
                    else f"List the phase {phase} studies of {compound}.")
            add("CQ07", text, gold_compound_phase(facts, compound, phase), {"compound": compound, "phase": phase})
    elif competency_question_id == "CQ09":
        for index, indication in enumerate(["Non-small cell lung cancer", "Narcolepsy",
                                            "Relapsing multiple sclerosis",
                                            "Chronic obstructive pulmonary disease"]):
            text = (f"Which data products contain data on studies in {indication}?" if index % 2 == 0
                    else f"Which data products cover {indication} studies?")
            add("CQ09", text, gold_products_for_indication(facts, indication), {"indication": indication})


def reference_retrieval_cards(folder: Path) -> list[dict]:
    compounds = {c["COMPOUND_CODE"]: c["COMPOUND_NAME"] for c in read_csv(folder / "compounds.csv")}
    indications = {i["INDICATION_CODE"]: i["INDICATION_NAME"] for i in read_csv(folder / "indications.csv")}
    cards = []
    for study in read_csv(folder / "studies.csv"):
        cards.append({"chunk_id": f"ctms-{study['STUDY_ID']}",
                      "text": (f"Study {study['STUDY_ID']}: {study['STUDY_TITLE']}. Phase {study['PHASE']}. "
                               f"Status {study['STATUS']}. Compound {compounds[study['COMPOUND_CODE']]} "
                               f"({study['COMPOUND_CODE']}). Indication {indications[study['INDICATION_CODE']]} "
                               f"({study['INDICATION_CODE']}).")})
    return cards


PROJECTION_CLASSES = [PHARMA.ClinicalStudy, PHARMA.Compound, PHARMA.Indication, PHARMA.StudySite,
                      PHARMA.StudySiteParticipation]
PROJECTION_INTEGER_FIELDS = {PHARMA.phaseNumber: "phaseNumber", PHARMA.enrolledSubjectCount: "enrolledSubjectCount"}

CASEBOOK = CasebookSettings(
    table_iri_path="snowflake/table",
    column_iri_path="snowflake/column",
    collision_symptom=("Questions about the clinical STUDY table returned preclinical columns, and the table shape "
                       "reported two schemas for one table."),
    collision_diagnosis=("The table IRI was minted from TABLE_NAME. CLINICAL_DB.CURATED.STUDY and "
                         "RESEARCH_DB.CURATED.STUDY became one node."),
    drift_table_name="STUDY",
    drift_column_name="PHASE_NUMBER",
    drift_symptom=("CLINICAL_DB.CURATED.STUDY.PHASE_NUMBER carried both NUMBER and VARCHAR after a load taken during "
                   "a column migration."),
    hierarchy_broad_label="AdverseEvent",
    hierarchy_narrow_label="SeriousAdverseEvent",
    hierarchy_broad_column="AE_TERM",
    hierarchy_narrow_column="SERIOUS_AE_FLAG",
    hierarchy_symptom=("Asking for columns that implement Adverse Event or any narrower term missed the serious "
                       "adverse event flag."),
    conflict_symptom=("A glossary lookup returned one definition of Enrolled Subject, while clinical and safety pages "
                      "disagree on whether randomization is required."),
    expected_conflicting_terms=2,
    cycle_target_table="CLINICAL_DB.PRODUCT.SUBJECT_VISIT_TIMELINE",
    cycle_symptom="An upstream lineage function never returned for SUBJECT_VISIT_TIMELINE.",
    cycle_diagnosis=("Task T14 (visit backfill writeback) writes CLINICAL_DB.CURATED.VISIT back into "
                     "CLINICAL_DB.RAW.EDC_VISIT_EXTRACT, closing a cycle. Recursion without a visited set loops "
                     "until a depth guard stops it."),
    expected_cycle_tables=2,
    typed_literal=TypedLiteralCaseSettings(
        reference_file="studies.csv", identifier_column="STUDY_ID", instance_path_template="study/{identifier}",
        class_compact="pharma:ClinicalStudy", property_compact="pharma:phaseNumber", value_column="PHASE",
        filter_value=3, title="Phase stored as a string",
        symptom=("Which phase 3 studies investigate a compound returned nothing, although the CTMS extract lists "
                 "{expected} phase 3 studies."),
        diagnosis=("The phase was mapped as an untyped string literal. In SPARQL \"3\" and 3 are different values, "
                   "so the numeric filter matched nothing and raised no error."),
        fix=("Map phase with datatype xsd:integer in the mapping specification and enforce sh:datatype xsd:integer "
             "with a range in the study shape."),
        measure="Phase 3 studies returned by FILTER (?phase = 3) ({expected} expected)"),
)

SAMPLE_QUESTION_IDS = {"Q001", "Q004", "Q005", "Q010", "Q014", "Q016", "Q026", "Q038", "Q040"}

SEEDED_DEFECTS = [
    "Data product DP-04 (Compound Potency Panel) has no steward",
    "Task T14 writes CLINICAL_DB.CURATED.VISIT back into CLINICAL_DB.RAW.EDC_VISIT_EXTRACT, closing a lineage cycle",
    "Enrolled Subject and Randomization Date carry conflicting current definitions across sources",
    "RESEARCH_DB.CURATED.STUDY and CLINICAL_DB.CURATED.STUDY share a table name",
]

AGENT_SCOPE_SENTENCE = "clinical studies by compound, phase and indication"
