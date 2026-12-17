"""
competency_questions.py

Domain side of the insurance pack: the three templates that reach into the insurance module,
their routing rules and answer wording, the gold answer functions computed from the raw
policy and claims extract, the retrieval cards for the vector baseline, and the casebook
settings.

Domain competency questions
    CQ07 policies of an insurance product in a policy year
    CQ09 data products that carry data on claims in a line of business
    CQ12 claims routed to a work queue, with the triage rule that routed each one

EXPECTED INPUTS
    The policy and claims reference folder written by stage 1, and a SourceFacts object.

EXPECTED OUTPUTS
    Values that insurance_policy_claims_and_dental_benefits/__init__.py assembles into DOMAIN_PACK.

HOW TO RUN
    Imported by the insurance domain pack. Not run directly.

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
from knowledge_graph_library.namespaces import INSURANCE

DOMAIN_TEMPLATES = {
    "CQ07": CompetencyTemplate(
        template_id="CQ07",
        title="Policies of an insurance product in a policy year",
        slot_classes={"product": ["ins:InsuranceProduct"], "policy_year": ["xsd:integer"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?product ?policyYear ?g1 ?g2 WHERE {
    VALUES ?product { $product }
    GRAPH ?g1 { ?answer ins:policyOfProduct ?product . }
    GRAPH ?g2 { ?answer ins:policyYear ?policyYear . }
    FILTER (?policyYear = $policy_year)
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "ins:policyOfProduct", "?product", "?g1"),
                        ("?answer", "ins:policyYear", "?policyYear", "?g2")],
        claims=[("?answer", "ins:policyOfProduct", "?product"), ("?answer", "ins:policyYear", "?policyYear")],
        answer_class="ins:Policy",
        opencypher={"ins:InsuranceProduct":
                    ("MATCH (p:Policy)-[:policyOfProduct]->(x:InsuranceProduct {iri: $iri}) "
                     "WHERE p.policyYear = $policy_year RETURN DISTINCT p.name AS answer")},
    ),
    "CQ09": CompetencyTemplate(
        template_id="CQ09",
        title="Data products that carry data on claims in a line of business",
        slot_classes={"line_of_business": ["ins:LineOfBusiness"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?line ?claim ?g1 ?g2 WHERE {
    VALUES ?line { $line_of_business }
    GRAPH ?g1 { ?claim ins:claimUnderLineOfBusiness ?line . }
    GRAPH ?g2 { ?answer ins:containsDataOnClaim ?claim . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?claim", "ins:claimUnderLineOfBusiness", "?line", "?g1"),
                        ("?answer", "ins:containsDataOnClaim", "?claim", "?g2")],
        claims=[("?claim", "ins:claimUnderLineOfBusiness", "?line"), ("?answer", "ins:containsDataOnClaim", "?claim")],
        answer_class="okg:DataProduct",
        opencypher={"ins:LineOfBusiness":
                    ("MATCH (p:DataProduct)-[:containsDataOnClaim]->(c:Claim)-[:claimUnderLineOfBusiness]->"
                     "(l:LineOfBusiness {iri: $iri}) RETURN DISTINCT p.name AS answer")},
    ),
    "CQ12": CompetencyTemplate(
        template_id="CQ12",
        title="Claims routed to a work queue, with the triage rule that routed each one",
        slot_classes={"work_queue": ["ins:WorkQueue"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?queue ?rule ?g1 ?g2 WHERE {
    VALUES ?queue { $work_queue }
    GRAPH ?g1 { ?answer ins:routedToWorkQueue ?queue . }
    GRAPH ?g2 { ?answer ins:routedByTriageRule ?rule . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "ins:routedToWorkQueue", "?queue", "?g1"),
                        ("?answer", "ins:routedByTriageRule", "?rule", "?g2")],
        claims=[("?answer", "ins:routedToWorkQueue", "?queue"), ("?answer", "ins:routedByTriageRule", "?rule")],
        answer_class="ins:Claim",
        opencypher={"ins:WorkQueue":
                    ("MATCH (c:Claim)-[:routedToWorkQueue]->(q:WorkQueue {iri: $iri}) "
                     "RETURN DISTINCT c.name AS answer")},
    ),
}

ROUTING_RULES = GENERIC_ROUTING_RULES + [
    ("CQ07", r"\bpolic(y|ies)\b.*\b(19|20)\d{2}\b|\b(19|20)\d{2}\b.*\bpolic(y|ies)\b"),
    ("CQ12", r"\b(work queue|routed)\b"),
    ("CQ09", RULE_DATA_PRODUCT_COVERAGE_PATTERN),
]

NUMBER_SLOT = NumberSlotRule("policy_year", r"\b((?:19|20)\d{2})\b")

# Answer wording must not name a graph entity that is absent from the evidence. "Policy year"
# would, because Policy Year is also a glossary term, and the checker rejects the answer.
ANSWER_PHRASES = {
    "CQ07": ("Policies of {target} written for {policy_year}: {answers}.",
             "No policy of {target} is recorded for {policy_year}."),
    "CQ09": ("Data products carrying data on {target} claims: {answers}.",
             "No data product carries data on {target} claims."),
    "CQ12": ("Claims routed to {target}: {answers}.", "No claim is routed to {target}."),
}

QUESTION_SLOTS = QuestionSlots(
    steward_products=("Book of Business", "Claims Experience", "Claim Triage Queue", "Provider Network Adequacy"),
    upstream_targets=("Loss Ratio by Product", "Claim Triage Queue", "Dental Utilization",
                      "claims_lakehouse.silver.claim_header", "FINANCE_DB.CURATED.EARNED_PREMIUM"),
    impact_tables=("claims_lakehouse.bronze.claim_center_extract", "POLICY_DB.CURATED.UNDERWRITING_DECISION",
                   "DENTAL_DB.RAW.PROVIDER_NETWORK_EXTRACT", "POLICY_DB.RAW.PAS_POLICY_EXTRACT"),
    definition_terms=("Date of Loss", "Loss Ratio", "Policyholder", "Member"),
    personal_data_products=("Book of Business", "Claims Experience", "Claim Triage Queue", "Dental Utilization"),
    column_terms=("Policy Number", "Claim ID", "Incurred Losses", "Subscriber"),
    quality_tables=("POLICY_DB.CURATED.POLICY", "claims_lakehouse.silver.claim_header",
                    "DENTAL_DB.CURATED.MEMBER_ELIGIBILITY", "DENTAL_DB.CURATED.POLICY"),
)

QUESTION_PLAN = ["CQ01", "CQ02", "CQ03", "CQ04", "CQ05", "CQ06", "CQ07", "CQ08", "CQ09", "CQ12", "CQ10", "CQ11"]

REFUSAL_QUESTIONS = ["What rate increase did the state regulator approve for Homeowners last year?",
                     "Which reinsurance treaty covers the Commercial Property book?",
                     "How many claims did the Special Investigations Unit refer to law enforcement?",
                     "When was the Databricks workspace last upgraded?"]


def load_reference_facts(folder: Path) -> dict:
    return {"products": read_csv(folder / "products.csv"), "policies": read_csv(folder / "policies.csv"),
            "lines": read_csv(folder / "lines_of_business.csv"), "claims": read_csv(folder / "claims.csv"),
            "work_queues": read_csv(folder / "work_queues.csv")}


def gold_policies_of_product(facts, product_name: str, policy_year: int) -> list[str]:
    reference = facts.reference
    codes = {p["PRODUCT_CODE"] for p in reference["products"]
             if p["PRODUCT_NAME"] == product_name or p["PRODUCT_CODE"] == product_name}
    return sorted(p["POLICY_ID"] for p in reference["policies"]
                  if p["PRODUCT_CODE"] in codes and int(p["POLICY_YEAR"]) == policy_year)


def gold_products_for_line(facts, line_name: str) -> list[str]:
    reference = facts.reference
    code = next(line["LOB_CODE"] for line in reference["lines"] if line["LOB_NAME"] == line_name)
    claim_ids = {c["CLAIM_ID"] for c in reference["claims"] if c["LOB_CODE"] == code}
    return sorted(p["name"] for p in facts.products.values() if claim_ids & set(p["covered_claim_ids"]))


def gold_claims_in_queue(facts, queue_name: str) -> list[str]:
    reference = facts.reference
    code = next(q["WORK_QUEUE_CODE"] for q in reference["work_queues"] if q["WORK_QUEUE_NAME"] == queue_name)
    return sorted(c["CLAIM_ID"] for c in reference["claims"] if c["WORK_QUEUE_CODE"] == code)


def add_domain_questions(competency_question_id: str, facts, add) -> None:
    if competency_question_id == "CQ07":
        for index, (product, year) in enumerate([("Homeowners HO-3", 2025), ("Personal Auto Standard", 2024),
                                                 ("Dental PPO Group", 2026), ("Commercial Auto Fleet", 2024)]):
            text = (f"Which {product} policies have policy year {year}?" if index % 2 == 0
                    else f"List the policy year {year} policies written under {product}.")
            add("CQ07", text, gold_policies_of_product(facts, product, year), {"product": product, "policy_year": year})
    elif competency_question_id == "CQ09":
        for index, line in enumerate(["Personal Auto", "Group Dental", "Workers Compensation", "Commercial Auto"]):
            text = (f"Which data products contain data on claims in {line}?" if index % 2 == 0
                    else f"Which data products cover {line} claims?")
            add("CQ09", text, gold_products_for_line(facts, line), {"line_of_business": line})
    elif competency_question_id == "CQ12":
        for index, queue in enumerate(["Special Investigations Unit", "Large Loss", "Complex Liability", "Fast Track"]):
            text = (f"Which claims are routed to the {queue} work queue?" if index % 2 == 0
                    else f"List the claims in the {queue} work queue and the rule that routed each one.")
            add("CQ12", text, gold_claims_in_queue(facts, queue), {"work_queue": queue})


def reference_retrieval_cards(folder: Path) -> list[dict]:
    products = {p["PRODUCT_CODE"]: p for p in read_csv(folder / "products.csv")}
    lines = {line["LOB_CODE"]: line["LOB_NAME"] for line in read_csv(folder / "lines_of_business.csv")}
    queues = {q["WORK_QUEUE_CODE"]: q["WORK_QUEUE_NAME"] for q in read_csv(folder / "work_queues.csv")}
    rules = {r["TRIAGE_RULE_ID"]: r["RULE_NAME"] for r in read_csv(folder / "triage_rules.csv")}
    cards = []
    for policy in read_csv(folder / "policies.csv"):
        product = products[policy["PRODUCT_CODE"]]
        cards.append({"chunk_id": f"policy-{policy['POLICY_ID']}",
                      "text": (f"Policy {policy['POLICY_ID']}: product {product['PRODUCT_NAME']} ({product['PRODUCT_CODE']}), "
                               f"line of business {lines[product['LOB_CODE']]}. Policy year {policy['POLICY_YEAR']}. "
                               f"State {policy['STATE_CODE']}. Status {policy['POLICY_STATUS']}.")})
    for claim in read_csv(folder / "claims.csv"):
        routing = (f" Routed to work queue {queues[claim['WORK_QUEUE_CODE']]} by triage rule "
                   f"{rules[claim['TRIAGE_RULE_ID']]}." if claim["WORK_QUEUE_CODE"] else "")
        cards.append({"chunk_id": f"claim-{claim['CLAIM_ID']}",
                      "text": (f"Claim {claim['CLAIM_ID']} against policy {claim['POLICY_ID']}, line of business "
                               f"{lines[claim['LOB_CODE']]}, coverage {claim['COVERAGE_TYPE_CODE']}, accident year "
                               f"{claim['ACCIDENT_YEAR']}, status {claim['CLAIM_STATUS']}.{routing}")})
    return cards


PROJECTION_CLASSES = [INSURANCE.Policy, INSURANCE.Claim, INSURANCE.InsuranceProduct, INSURANCE.LineOfBusiness,
                      INSURANCE.CoverageType, INSURANCE.PolicyCoverage, INSURANCE.WorkQueue, INSURANCE.TriageRule]
PROJECTION_INTEGER_FIELDS = {INSURANCE.policyYear: "policyYear", INSURANCE.accidentYear: "accidentYear",
                             INSURANCE.limitAmount: "limitAmount"}

CASEBOOK = CasebookSettings(
    table_iri_path="warehouse/table",
    column_iri_path="warehouse/column",
    collision_symptom=("Questions about the P&C POLICY table returned group dental columns, and the table shape "
                       "reported two schemas for one table."),
    collision_diagnosis=("The table IRI was minted from TABLE_NAME. POLICY_DB.CURATED.POLICY and "
                         "DENTAL_DB.CURATED.POLICY became one node."),
    drift_table_name="POLICY",
    drift_column_name="POLICY_YEAR",
    drift_symptom=("POLICY_DB.CURATED.POLICY.POLICY_YEAR carried both NUMBER and VARCHAR after a load taken during "
                   "a column migration."),
    hierarchy_broad_label="Reserve",
    hierarchy_narrow_label="CaseReserve",
    hierarchy_broad_column="total_reserve_amount",
    hierarchy_narrow_column="reserve_amount",
    hierarchy_symptom=("Asking for columns that implement Reserve or any narrower term missed the case reserve "
                       "column."),
    conflict_symptom=("A glossary lookup returned one definition of Date of Loss, while the claims and actuarial "
                      "pages disagree on whether it is the accident date or the report date."),
    expected_conflicting_terms=2,
    cycle_target_table="claims_lakehouse.gold.claims_experience",
    cycle_symptom="An upstream lineage function never returned for claims_lakehouse.gold.claims_experience.",
    cycle_diagnosis=("Task T17 (reserve true-up writeback) writes claims_lakehouse.silver.claim_reserve back into "
                     "claims_lakehouse.bronze.claim_center_extract, closing a cycle. Recursion without a visited "
                     "set loops until a depth guard stops it."),
    expected_cycle_tables=2,
    typed_literal=TypedLiteralCaseSettings(
        reference_file="policies.csv", identifier_column="POLICY_ID", instance_path_template="policy/{identifier}",
        class_compact="ins:Policy", property_compact="ins:policyYear", value_column="POLICY_YEAR",
        filter_value=2025, title="Policy year stored as a string",
        symptom=("Which policies have policy year 2025 returned nothing, although the policy extract lists "
                 "{expected} policy year 2025 policies."),
        diagnosis=("The policy year was mapped as an untyped string literal. In SPARQL \"2025\" and 2025 are "
                   "different values, so the numeric filter matched nothing and raised no error."),
        fix=("Map policy year with datatype xsd:integer in the mapping specification and enforce sh:datatype "
             "xsd:integer with a range in the policy shape."),
        measure="Policies returned by FILTER (?value = 2025) ({expected} expected)"),
)

SAMPLE_QUESTION_IDS = {"Q001", "Q004", "Q007", "Q010", "Q014", "Q016", "Q026", "Q034", "Q038", "Q042"}

SEEDED_DEFECTS = [
    "Data product DP-06 (Provider Network Adequacy) has no steward",
    "Task T17 writes claims_lakehouse.silver.claim_reserve back into claims_lakehouse.bronze.claim_center_extract, "
    "closing a lineage cycle that crosses into the claims lakehouse",
    "Date of Loss and Loss Ratio carry conflicting current definitions across sources",
    "POLICY_DB.CURATED.POLICY and DENTAL_DB.CURATED.POLICY share a table name",
]

AGENT_SCOPE_SENTENCE = ("insurance policies by product and policy year, claims by line of business, and the work "
                        "queue and triage rule behind each routed claim")
