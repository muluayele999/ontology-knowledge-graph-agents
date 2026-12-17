"""
competency_questions.py

Domain side of the lending pack: the three templates that reach into the lending module,
their routing rules and answer wording, the gold answer functions computed from the raw
loan servicing extract, the retrieval cards for the vector baseline, and the casebook
settings.

Domain competency questions
    CQ07 loans of a loan product originated in a year
    CQ09 data products that carry data on loans in a portfolio
    CQ12 loans in a delinquency status

EXPECTED INPUTS
    The loan servicing reference folder written by stage 1, and a SourceFacts object.

EXPECTED OUTPUTS
    Values that consumer_and_commercial_lending/__init__.py assembles into DOMAIN_PACK.

HOW TO RUN
    Imported by the lending domain pack. Not run directly.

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
from knowledge_graph_library.namespaces import LENDING

DOMAIN_TEMPLATES = {
    "CQ07": CompetencyTemplate(
        template_id="CQ07",
        title="Loans of a loan product originated in a year",
        slot_classes={"loan_product": ["lend:LoanProduct"], "origination_year": ["xsd:integer"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?product ?originationYear ?g1 ?g2 WHERE {
    VALUES ?product { $loan_product }
    GRAPH ?g1 { ?answer lend:loanOfProduct ?product . }
    GRAPH ?g2 { ?answer lend:originationYear ?originationYear . }
    FILTER (?originationYear = $origination_year)
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "lend:loanOfProduct", "?product", "?g1"),
                        ("?answer", "lend:originationYear", "?originationYear", "?g2")],
        claims=[("?answer", "lend:loanOfProduct", "?product"), ("?answer", "lend:originationYear", "?originationYear")],
        answer_class="lend:Loan",
        opencypher={"lend:LoanProduct":
                    ("MATCH (l:Loan)-[:loanOfProduct]->(p:LoanProduct {iri: $iri}) "
                     "WHERE l.originationYear = $origination_year RETURN DISTINCT l.name AS answer")},
    ),
    "CQ09": CompetencyTemplate(
        template_id="CQ09",
        title="Data products that carry data on loans in a portfolio",
        slot_classes={"portfolio": ["lend:Portfolio"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?portfolio ?loan ?g1 ?g2 WHERE {
    VALUES ?portfolio { $portfolio }
    GRAPH ?g1 { ?loan lend:loanInPortfolio ?portfolio . }
    GRAPH ?g2 { ?answer lend:containsDataOnLoan ?loan . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?loan", "lend:loanInPortfolio", "?portfolio", "?g1"),
                        ("?answer", "lend:containsDataOnLoan", "?loan", "?g2")],
        claims=[("?loan", "lend:loanInPortfolio", "?portfolio"), ("?answer", "lend:containsDataOnLoan", "?loan")],
        answer_class="okg:DataProduct",
        opencypher={"lend:Portfolio":
                    ("MATCH (d:DataProduct)-[:containsDataOnLoan]->(l:Loan)-[:loanInPortfolio]->"
                     "(p:Portfolio {iri: $iri}) RETURN DISTINCT d.name AS answer")},
    ),
    "CQ12": CompetencyTemplate(
        template_id="CQ12",
        title="Loans in a delinquency status",
        slot_classes={"delinquency_status": ["lend:DelinquencyStatus"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?status ?g1 WHERE {
    VALUES ?status { $delinquency_status }
    GRAPH ?g1 { ?answer lend:currentDelinquencyStatus ?status . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "lend:currentDelinquencyStatus", "?status", "?g1")],
        claims=[("?answer", "lend:currentDelinquencyStatus", "?status")],
        answer_class="lend:Loan",
        opencypher={"lend:DelinquencyStatus":
                    ("MATCH (l:Loan)-[:currentDelinquencyStatus]->(s:DelinquencyStatus {iri: $iri}) "
                     "RETURN DISTINCT l.name AS answer")},
    ),
}

ROUTING_RULES = GENERIC_ROUTING_RULES + [
    ("CQ07", r"\bloans?\b.*\b(19|20)\d{2}\b|\b(19|20)\d{2}\b.*\bloans?\b"),
    ("CQ12", r"\b(days past due|charged off|performing)\b"),
    ("CQ09", RULE_DATA_PRODUCT_COVERAGE_PATTERN),
]

NUMBER_SLOT = NumberSlotRule("origination_year", r"\b((?:19|20)\d{2})\b")

# Answer wording must not name a graph entity that is absent from the evidence.
ANSWER_PHRASES = {
    "CQ07": ("Loans of {target} originated in {origination_year}: {answers}.",
             "No loan of {target} is recorded as originated in {origination_year}."),
    "CQ09": ("Data products carrying data on loans in {target}: {answers}.",
             "No data product carries data on loans in {target}."),
    "CQ12": ("Loans in the {target} status: {answers}.", "No loan is in the {target} status."),
}

QUESTION_SLOTS = QuestionSlots(
    steward_products=("Origination Funnel", "Collections Worklist", "Credit Loss Forecast", "Portfolio Risk Summary"),
    upstream_targets=("Credit Loss Forecast", "Collections Worklist", "Origination Funnel",
                      "SERVICING_DB.CURATED.COLLECTIONS_CASE", "RISK_DB.CURATED.RISK_GRADE_ASSIGNMENT"),
    impact_tables=("RISK_DB.RAW.CREDIT_BUREAU_EXTRACT", "SERVICING_DB.RAW.PAYMENT_TRANSACTION_EXTRACT",
                   "RISK_DB.CURATED.CHARGE_OFF", "ORIGINATION_DB.RAW.LOS_DISBURSEMENT_EXTRACT"),
    definition_terms=("Days Past Due", "Origination Date", "UPB", "Collections Strategy"),
    personal_data_products=("Origination Funnel", "Collections Worklist", "Delinquency Roll Rate",
                            "Portfolio Risk Summary"),
    column_terms=("Loan Number", "DPD", "Expected Credit Losses", "Credit Score"),
    quality_tables=("SERVICING_DB.CURATED.LOAN", "ORIGINATION_DB.CURATED.LOAN", "RISK_DB.CURATED.CHARGE_OFF",
                    "SERVICING_DB.CURATED.COLLECTIONS_CASE"),
)

QUESTION_PLAN = ["CQ01", "CQ02", "CQ03", "CQ04", "CQ05", "CQ06", "CQ07", "CQ08", "CQ09", "CQ12", "CQ10", "CQ11"]

REFUSAL_QUESTIONS = ["What interest rate does the bank charge on a new auto loan today?",
                     "Which regulator examined the Commercial Real Estate portfolio last year?",
                     "How many borrowers called the collections team in November?",
                     "Who signed off the last change to the servicing platform?"]


def load_reference_facts(folder: Path) -> dict:
    return {"products": read_csv(folder / "loan_products.csv"), "loans": read_csv(folder / "loans.csv"),
            "portfolios": read_csv(folder / "portfolios.csv"), "statuses": read_csv(folder / "delinquency_statuses.csv")}


def gold_loans_of_product(facts, product_name: str, year: int) -> list[str]:
    reference = facts.reference
    codes = {p["PRODUCT_CODE"] for p in reference["products"]
             if p["PRODUCT_NAME"] == product_name or p["PRODUCT_CODE"] == product_name}
    return sorted(loan["LOAN_ID"] for loan in reference["loans"]
                  if loan["PRODUCT_CODE"] in codes and int(loan["ORIGINATION_YEAR"]) == year)


def gold_products_for_portfolio(facts, portfolio_name: str) -> list[str]:
    reference = facts.reference
    code = next(p["PORTFOLIO_CODE"] for p in reference["portfolios"] if p["PORTFOLIO_NAME"] == portfolio_name)
    loan_ids = {loan["LOAN_ID"] for loan in reference["loans"] if loan["PORTFOLIO_CODE"] == code}
    return sorted(p["name"] for p in facts.products.values() if loan_ids & set(p["covered_loan_ids"]))


def gold_loans_in_status(facts, status_name: str) -> list[str]:
    reference = facts.reference
    code = next(s["STATUS_CODE"] for s in reference["statuses"] if s["STATUS_NAME"] == status_name)
    return sorted(loan["LOAN_ID"] for loan in reference["loans"] if loan["DELINQUENCY_STATUS_CODE"] == code)


def add_domain_questions(competency_question_id: str, facts, add) -> None:
    if competency_question_id == "CQ07":
        for index, (product, year) in enumerate([("30 Year Fixed Mortgage", 2024), ("Used Auto Loan", 2023),
                                                 ("Commercial Real Estate Term Loan", 2025),
                                                 ("30 Year Fixed Mortgage", 2025)]):
            text = (f"Which {product} loans were originated in {year}?" if index % 2 == 0
                    else f"List the loans originated in {year} under {product}.")
            add("CQ07", text, gold_loans_of_product(facts, product, year),
                {"loan_product": product, "origination_year": year})
    elif competency_question_id == "CQ09":
        for index, portfolio in enumerate(["Residential Mortgage", "Small Business Lending", "Auto Loans",
                                           "Student Lending"]):
            text = (f"Which data products contain data on loans in {portfolio}?" if index % 2 == 0
                    else f"Which data products cover the {portfolio} portfolio?")
            add("CQ09", text, gold_products_for_portfolio(facts, portfolio), {"portfolio": portfolio})
    elif competency_question_id == "CQ12":
        for index, status in enumerate(["90 Days Past Due", "Charged Off", "30 Days Past Due", "60 Days Past Due"]):
            text = (f"Which loans are in the {status} status?" if index % 2 == 0
                    else f"List the loans whose delinquency status is {status}.")
            add("CQ12", text, gold_loans_in_status(facts, status), {"delinquency_status": status})


def reference_retrieval_cards(folder: Path) -> list[dict]:
    products = {p["PRODUCT_CODE"]: p for p in read_csv(folder / "loan_products.csv")}
    portfolios = {p["PORTFOLIO_CODE"]: p["PORTFOLIO_NAME"] for p in read_csv(folder / "portfolios.csv")}
    statuses = {s["STATUS_CODE"]: s["STATUS_NAME"] for s in read_csv(folder / "delinquency_statuses.csv")}
    cards = []
    for loan in read_csv(folder / "loans.csv"):
        product = products[loan["PRODUCT_CODE"]]
        cards.append({"chunk_id": f"loan-{loan['LOAN_ID']}",
                      "text": (f"Loan {loan['LOAN_ID']} from application {loan['APPLICATION_ID']}: product "
                               f"{product['PRODUCT_NAME']} ({product['PRODUCT_CODE']}), portfolio "
                               f"{portfolios[loan['PORTFOLIO_CODE']]}. Originated in {loan['ORIGINATION_YEAR']}. "
                               f"Principal {loan['PRINCIPAL_AMOUNT']}. Risk grade {loan['RISK_GRADE']}. "
                               f"Delinquency status {statuses[loan['DELINQUENCY_STATUS_CODE']]}.")})
    return cards


PROJECTION_CLASSES = [LENDING.Loan, LENDING.LoanApplication, LENDING.LoanProduct, LENDING.Portfolio,
                      LENDING.RiskGrade, LENDING.DelinquencyStatus]
PROJECTION_INTEGER_FIELDS = {LENDING.originationYear: "originationYear", LENDING.principalAmount: "principalAmount",
                             LENDING.termMonths: "termMonths"}

CASEBOOK = CasebookSettings(
    table_iri_path="warehouse/table",
    column_iri_path="warehouse/column",
    collision_symptom=("Questions about the serviced LOAN table returned origination columns, and the table shape "
                       "reported two schemas for one table."),
    collision_diagnosis=("The table IRI was minted from TABLE_NAME. ORIGINATION_DB.CURATED.LOAN and "
                         "SERVICING_DB.CURATED.LOAN became one node."),
    drift_table_name="LOAN",
    drift_column_name="ORIGINATION_YEAR",
    drift_symptom=("ORIGINATION_DB.CURATED.LOAN.ORIGINATION_YEAR carried both NUMBER and VARCHAR after a load taken "
                   "during a column migration."),
    hierarchy_broad_label="DelinquentLoan",
    hierarchy_narrow_label="SeriouslyDelinquentLoan",
    hierarchy_broad_column="DELINQUENCY_STATUS_CODE",
    hierarchy_narrow_column="SERIOUS_DELINQUENCY_FLAG",
    hierarchy_symptom=("Asking for columns that implement Delinquent Loan or any narrower term missed the serious "
                       "delinquency flag."),
    conflict_symptom=("A glossary lookup returned one definition of Days Past Due, while servicing and credit risk "
                      "count from different events."),
    expected_conflicting_terms=2,
    cycle_target_table="RISK_DB.PRODUCT.CREDIT_LOSS_FORECAST",
    cycle_symptom="An upstream lineage function never returned for RISK_DB.PRODUCT.CREDIT_LOSS_FORECAST.",
    cycle_diagnosis=("Task T13 (charge-off reversal writeback) writes RISK_DB.CURATED.CHARGE_OFF back into "
                     "SERVICING_DB.CURATED.LOAN, closing a cycle. Recursion without a visited set loops until a "
                     "depth guard stops it."),
    expected_cycle_tables=2,
    typed_literal=TypedLiteralCaseSettings(
        reference_file="loans.csv", identifier_column="LOAN_ID", instance_path_template="loan/{identifier}",
        class_compact="lend:Loan", property_compact="lend:originationYear", value_column="ORIGINATION_YEAR",
        filter_value=2025, title="Origination year stored as a string",
        symptom=("Which loans were originated in 2025 returned nothing, although the servicing extract lists "
                 "{expected} loans originated in 2025."),
        diagnosis=("The origination year was mapped as an untyped string literal. In SPARQL \"2025\" and 2025 are "
                   "different values, so the numeric filter matched nothing and raised no error."),
        fix=("Map origination year with datatype xsd:integer in the mapping specification and enforce sh:datatype "
             "xsd:integer with a range in the loan shape."),
        measure="Loans returned by FILTER (?value = 2025) ({expected} expected)"),
)

SAMPLE_QUESTION_IDS = {"Q001", "Q005", "Q010", "Q014", "Q018", "Q022", "Q026", "Q034", "Q038", "Q042"}

SEEDED_DEFECTS = [
    "Data product DP-05 (Portfolio Risk Summary) has no steward",
    "Task T13 writes RISK_DB.CURATED.CHARGE_OFF back into SERVICING_DB.CURATED.LOAN, closing a lineage cycle",
    "Days Past Due and Origination Date carry conflicting current definitions across sources",
    "ORIGINATION_DB.CURATED.LOAN and SERVICING_DB.CURATED.LOAN share a table name",
]

AGENT_SCOPE_SENTENCE = "loans by product and origination year, by portfolio and by delinquency status"
