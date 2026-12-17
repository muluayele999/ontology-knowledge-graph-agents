"""
competency_query_templates.py

The SPARQL query templates that answer each competency question, with the evidence
quads each answer row rests on, the claims an answer may make, and the matching
openCypher text used for the property graph parity check.

Templates are the deterministic core of grounding. A language model may choose which
template to run and may phrase the answer, but it never writes the query that fetches
the facts in this path. Slot values are bound as IRIs taken from the graph's own label
index, so user text never reaches the query string.

Template fields
    slot_classes      class each slot must link to (compact IRIs)
    sparql            SELECT returning ?answer and ?answerLabel plus evidence variables
    evidence_quads    (subject, predicate, object, graph) patterns instantiated per row
    extra_evidence    optional SELECT ?s ?p ?o ?g for path evidence such as lineage edges
    claims            (subject, predicate, object) patterns; predicate may end in + or *
    answer_class      class of the answer entities, or "literal"
    opencypher        optional dict of slot class to openCypher text, parameter $iri

EXPECTED INPUTS
    None. Pure data plus a fill function.

Templates CQ01 to CQ06, CQ08 and CQ10 ask only about enterprise metadata and are defined
here for every domain. Each domain pack adds its own templates (CQ07 and CQ09, and CQ12
in the insurance pack) that reach into its ontology module.

EXPECTED OUTPUTS
    CompetencyTemplate, generic_competency_templates(), competency_templates_for(pack) and fill_sparql().

HOW TO RUN
    Imported by the agent, the domain packs, stage 2 coverage check, stage 6 parity check and the Lambda handler.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from knowledge_graph_library.namespaces import PROJECT_TERM_PATTERN, SPARQL_PREFIX_BLOCK, instance_iri

CURRENT_DEFINITION_FILTER = """
        OPTIONAL { ?statement okg:statedIn ?page . ?page okg:pageStatus ?status . }
        FILTER (!BOUND(?status) || ?status = "current")"""


@dataclass(frozen=True)
class CompetencyTemplate:
    template_id: str
    title: str
    slot_classes: dict
    sparql: str
    evidence_quads: list
    claims: list
    answer_class: str
    extra_evidence: str = ""
    opencypher: dict = field(default_factory=dict)


def generic_competency_templates(personal_data_tag_iri: str) -> dict:
    """Templates that ask only about enterprise metadata and so hold in every domain."""
    return {
        "CQ01": CompetencyTemplate(
            template_id="CQ01",
            title="Steward of a data product",
            slot_classes={"data_product": ["okg:DataProduct"]},
            sparql="""
SELECT DISTINCT ?answer ?answerLabel ?product ?g1 WHERE {
    VALUES ?product { $data_product }
    GRAPH ?g1 { ?product okg:steward ?answer . }
    ?answer rdfs:label ?answerLabel .
}""",
            evidence_quads=[("?product", "okg:steward", "?answer", "?g1")],
            claims=[("?product", "okg:steward", "?answer")],
            answer_class="okg:Person",
            opencypher={"okg:DataProduct":
                        "MATCH (p:DataProduct {iri: $iri})-[:steward]->(s:Person) RETURN DISTINCT s.name AS answer"},
        ),
        "CQ02": CompetencyTemplate(
            template_id="CQ02",
            title="Tables upstream of a data product or table",
            slot_classes={"target": ["okg:DataProduct", "okg:DatabaseTable"]},
            sparql="""
SELECT DISTINCT ?answer ?answerLabel ?outputTable WHERE {
    VALUES ?target { $target }
    { ?target okg:outputPortTable ?outputTable . }
    UNION
    { ?target a okg:DatabaseTable . BIND (?target AS ?outputTable) }
    ?answer okg:feeds+ ?outputTable .
    ?answer rdfs:label ?answerLabel .
}""",
            evidence_quads=[],
            extra_evidence="""
SELECT DISTINCT ?s ?p ?o ?g WHERE {
    VALUES ?target { $target }
    {
        { ?target okg:outputPortTable ?outputTable . }
        UNION
        { ?target a okg:DatabaseTable . BIND (?target AS ?outputTable) }
        ?o okg:feeds* ?outputTable .
        GRAPH ?g { ?s okg:feeds ?o . }
        BIND (okg:feeds AS ?p)
    }
    UNION
    {
        GRAPH ?g { ?target okg:outputPortTable ?o . }
        BIND (?target AS ?s) BIND (okg:outputPortTable AS ?p)
    }
}""",
        claims=[("?answer", "okg:feeds+", "?outputTable")],
        answer_class="okg:DatabaseTable",
        opencypher={
            "okg:DataProduct": ("MATCH (p:DataProduct {iri: $iri})-[:outputPortTable]->(o:DatabaseTable) "
                                "MATCH (u:DatabaseTable)-[:feeds*1..12]->(o) RETURN DISTINCT u.name AS answer"),
            "okg:DatabaseTable": ("MATCH (o:DatabaseTable {iri: $iri}) "
                                  "MATCH (u:DatabaseTable)-[:feeds*1..12]->(o) RETURN DISTINCT u.name AS answer"),
        },
    ),
    "CQ03": CompetencyTemplate(
        template_id="CQ03",
        title="Data products affected by a change to a table",
        slot_classes={"table": ["okg:DatabaseTable"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?table ?outputTable ?g1 WHERE {
    VALUES ?table { $table }
    GRAPH ?g1 { ?answer okg:outputPortTable ?outputTable . }
    ?table okg:feeds* ?outputTable .
    ?answer a okg:DataProduct ;
            rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?answer", "okg:outputPortTable", "?outputTable", "?g1")],
        extra_evidence="""
SELECT DISTINCT ?s ?p ?o ?g WHERE {
    VALUES ?table { $table }
    ?product okg:outputPortTable ?outputTable .
    ?table okg:feeds* ?s .
    ?o okg:feeds* ?outputTable .
    GRAPH ?g { ?s okg:feeds ?o . }
    BIND (okg:feeds AS ?p)
}""",
        claims=[("?table", "okg:feeds*", "?outputTable"), ("?answer", "okg:outputPortTable", "?outputTable")],
        answer_class="okg:DataProduct",
        opencypher={"okg:DatabaseTable":
                    ("MATCH (t:DatabaseTable {iri: $iri})-[:feeds*0..12]->(o:DatabaseTable)"
                     "<-[:outputPortTable]-(p:DataProduct) RETURN DISTINCT p.name AS answer")},
    ),
    "CQ04": CompetencyTemplate(
        template_id="CQ04",
        title="Current definitions of a business term across sources",
        slot_classes={"term": ["okg:CanonicalBusinessTerm"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?term ?sourceTerm ?statement ?page ?g1 ?g2 ?g3 ?g4 WHERE {
    VALUES ?term { $term }
    GRAPH ?g1 { ?term skos:exactMatch ?sourceTerm . }
    GRAPH ?g2 { ?sourceTerm okg:hasDefinitionStatement ?statement . }
    GRAPH ?g3 { ?statement okg:definitionText ?answer . }
    OPTIONAL { GRAPH ?g4 { ?statement okg:statedIn ?page . } ?page okg:pageStatus ?status . }
    FILTER (!BOUND(?status) || ?status = "current")
    BIND (STR(?answer) AS ?answerLabel)
}""",
        evidence_quads=[("?term", "skos:exactMatch", "?sourceTerm", "?g1"),
                        ("?sourceTerm", "okg:hasDefinitionStatement", "?statement", "?g2"),
                        ("?statement", "okg:definitionText", "?answer", "?g3"),
                        ("?statement", "okg:statedIn", "?page", "?g4")],
        claims=[("?term", "skos:exactMatch/okg:hasDefinitionStatement/okg:definitionText", "?answer")],
        answer_class="literal",
    ),
    "CQ05": CompetencyTemplate(
        template_id="CQ05",
        title="Personal data columns exposed by a data product",
        slot_classes={"data_product": ["okg:DataProduct"]},
        sparql=f"""
SELECT DISTINCT ?answer ?answerLabel ?product ?outputTable ?tag ?g1 ?g2 ?g3 WHERE {{
    VALUES ?product {{ $data_product }}
    VALUES ?tag {{ <{personal_data_tag_iri}> }}
    GRAPH ?g1 {{ ?product okg:outputPortTable ?outputTable . }}
    GRAPH ?g2 {{ ?outputTable okg:hasColumn ?answer . }}
    GRAPH ?g3 {{ ?answer okg:hasClassificationTag ?tag . }}
    ?answer rdfs:label ?answerLabel .
}}""",
        evidence_quads=[("?product", "okg:outputPortTable", "?outputTable", "?g1"),
                        ("?outputTable", "okg:hasColumn", "?answer", "?g2"),
                        ("?answer", "okg:hasClassificationTag", "?tag", "?g3")],
        claims=[("?product", "okg:outputPortTable", "?outputTable"), ("?outputTable", "okg:hasColumn", "?answer"),
                ("?answer", "okg:hasClassificationTag", "?tag")],
        answer_class="okg:TableColumn",
        opencypher={"okg:DataProduct":
                    ("MATCH (p:DataProduct {iri: $iri})-[:outputPortTable]->(t:DatabaseTable)-[:hasColumn]->"
                     "(c:TableColumn)-[:hasClassificationTag]->(g:ClassificationTag) "
                     "WHERE g.name = 'DATA_CLASSIFICATION=PERSONAL_DATA' RETURN DISTINCT c.name AS answer")},
    ),
    "CQ06": CompetencyTemplate(
        template_id="CQ06",
        title="Physical columns that implement a business term",
        slot_classes={"term": ["okg:CanonicalBusinessTerm"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?term ?sourceTerm ?g1 ?g2 WHERE {
    VALUES ?term { $term }
    GRAPH ?g1 { ?term skos:exactMatch ?sourceTerm . }
    GRAPH ?g2 { ?answer okg:implementsTerm ?sourceTerm . }
    FILTER NOT EXISTS {
        ?sourceTerm okg:hasDefinitionStatement/okg:statedIn/okg:pageStatus ?pageStatus .
        FILTER (?pageStatus != "current")
    }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?term", "skos:exactMatch", "?sourceTerm", "?g1"),
                        ("?answer", "okg:implementsTerm", "?sourceTerm", "?g2")],
        claims=[("?term", "skos:exactMatch", "?sourceTerm"), ("?answer", "okg:implementsTerm", "?sourceTerm")],
        answer_class="okg:TableColumn",
    ),
    "CQ08": CompetencyTemplate(
        template_id="CQ08",
        title="Data quality rules on the columns of a table",
        slot_classes={"table": ["okg:DatabaseTable"]},
        sparql="""
SELECT DISTINCT ?answer ?answerLabel ?table ?column ?g1 ?g2 WHERE {
    VALUES ?table { $table }
    GRAPH ?g1 { ?table okg:hasColumn ?column . }
    GRAPH ?g2 { ?answer okg:appliesToColumn ?column . }
    ?answer rdfs:label ?answerLabel .
}""",
        evidence_quads=[("?table", "okg:hasColumn", "?column", "?g1"),
                        ("?answer", "okg:appliesToColumn", "?column", "?g2")],
        claims=[("?table", "okg:hasColumn", "?column"), ("?answer", "okg:appliesToColumn", "?column")],
        answer_class="okg:DataQualityRule",
    ),
    "CQ10": CompetencyTemplate(
        template_id="CQ10",
        title="Business terms with conflicting current definitions",
        slot_classes={},
        sparql=f"""
SELECT DISTINCT ?answer ?answerLabel ?sourceTerm ?statement ?text ?g1 ?g2 ?g3 WHERE {{
    {{
        SELECT ?answer WHERE {{
            ?answer a okg:CanonicalBusinessTerm ;
                    skos:exactMatch ?candidateSource .
            ?candidateSource okg:hasDefinitionStatement ?candidateStatement .
            ?candidateStatement okg:definitionText ?candidateText .
            OPTIONAL {{ ?candidateStatement okg:statedIn ?candidatePage . ?candidatePage okg:pageStatus ?candidateStatus . }}
            FILTER (!BOUND(?candidateStatus) || ?candidateStatus = "current")
        }}
        GROUP BY ?answer
        HAVING (COUNT(DISTINCT LCASE(STR(?candidateText))) > 1)
    }}
    ?answer skos:prefLabel ?answerLabel .
    GRAPH ?g1 {{ ?answer skos:exactMatch ?sourceTerm . }}
    GRAPH ?g2 {{ ?sourceTerm okg:hasDefinitionStatement ?statement . }}
    GRAPH ?g3 {{ ?statement okg:definitionText ?text . }}
    {CURRENT_DEFINITION_FILTER}
}}""",
        evidence_quads=[("?answer", "skos:exactMatch", "?sourceTerm", "?g1"),
                        ("?sourceTerm", "okg:hasDefinitionStatement", "?statement", "?g2"),
                        ("?statement", "okg:definitionText", "?text", "?g3")],
        claims=[("?answer", "skos:exactMatch/okg:hasDefinitionStatement/okg:definitionText", "?text")],
        answer_class="okg:CanonicalBusinessTerm",
    ),
    }


_TEMPLATES_BY_DOMAIN: dict = {}


def competency_templates_for(pack) -> dict:
    """Domain neutral templates plus the domain pack's own templates, ordered by template id."""
    if pack.key not in _TEMPLATES_BY_DOMAIN:
        merged = generic_competency_templates(instance_iri(pack.personal_data_tag_path))
        overlap = set(merged) & set(pack.domain_templates)
        if overlap:
            raise ValueError(f"Domain pack {pack.key} redefines generic templates {sorted(overlap)}")
        merged.update(pack.domain_templates)
        _TEMPLATES_BY_DOMAIN[pack.key] = {key: merged[key] for key in sorted(merged)}
    return _TEMPLATES_BY_DOMAIN[pack.key]

IRI_SAFE_PATTERN = re.compile(r"^https?://[^\s<>\"{}|\\^`]+$")


def _sparql_term(value) -> str:
    if isinstance(value, int):
        return str(value)
    text = str(value)
    if not IRI_SAFE_PATTERN.match(text):
        raise ValueError(f"Slot value is not a safe IRI: {text!r}")
    return f"<{text}>"


def fill_sparql(query_text: str, slot_values: dict) -> str:
    filled = query_text
    for slot, value in slot_values.items():
        filled = filled.replace(f"${slot}", _sparql_term(value))
    if re.search(r"\$[a-z_]+", filled.replace("$this", "")):
        raise ValueError("Unfilled slot left in query")
    return SPARQL_PREFIX_BLOCK + filled


def ontology_terms_used(template: CompetencyTemplate) -> set[str]:
    text = template.sparql + template.extra_evidence + " ".join(
        " ".join(claim) for claim in template.claims) + " " + " ".join(template.slot_classes.get(s, [""])[0]
                                                                       for s in template.slot_classes)
    return set(re.findall(PROJECT_TERM_PATTERN, text))
