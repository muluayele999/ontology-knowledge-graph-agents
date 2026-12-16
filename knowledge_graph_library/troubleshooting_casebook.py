"""
troubleshooting_casebook.py

Eight implementation problems that come up when ontologies and knowledge graphs meet real
enterprise sources. Each case reproduces the problem on this repository's data, measures
the symptom, applies the fix used in the pipeline, and measures again. A case passes only
when the after measurement equals its expected value.

    TC01 IRI collision when tables are minted from the table name alone
    TC02 Blank node merge when N-Quads files are concatenated before a bulk load
    TC03 Open world reasoning cannot report a missing steward; a closed world shape can
    TC04 Glossary hierarchy modeled as OWL classes loses narrower-term retrieval
    TC05 Schema drift between export snapshots gives a column two data types
    TC06 A one-definition-per-term query hides conflicting definitions
    TC07 Lineage cycle sends a naive recursive traversal into a loop
    TC08 Phase stored as a string silently defeats a numeric filter

EXPECTED INPUTS
    Repository paths, the union graph built in stage 5, the SHACL shapes graph.

EXPECTED OUTPUTS
    List of case result dicts and a markdown casebook report.

HOW TO RUN
    Called by pipeline_stages/stage_05_validate_reason_and_troubleshoot.py.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import owlrl
from owlrl.Namespaces import ERRNS
from rdflib import BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD

from knowledge_graph_library.declarative_mapping_engine import DeclarativeMappingEngine
from knowledge_graph_library.namespaces import CORE, PHARMA, SPARQL_PREFIX_BLOCK, instance_iri
from knowledge_graph_library.validation_and_reasoning import run_shacl

EXAMPLE = Namespace("https://example.org/okga/casebook#")


def _case(case_id, title, symptom, diagnosis, fix, measure, before, after, expected_after):
    return {"case_id": case_id, "title": title, "symptom": symptom, "diagnosis": diagnosis, "fix": fix,
            "measure": measure, "before": before, "after": after, "expected_after": expected_after,
            "verified": after == expected_after}


def case_iri_collision(paths) -> dict:
    def collisions(subject_template):
        specification = {"named_graph": "casebook", "mappings": [{
            "source": {"file": "input_data/source_exports/snowflake/information_schema_tables.csv", "format": "csv"},
            "rules": [{"subject": subject_template, "classes": ["okg:DatabaseTable"], "properties": [
                {"predicate": "okg:inSchema", "object": "snowflake/schema/{TABLE_CATALOG}.{TABLE_SCHEMA}"}]}]}]}
        dataset = Dataset()
        DeclarativeMappingEngine(paths.root).run_specification(specification, dataset)
        schemas = defaultdict(set)
        for s, _, o, _ in dataset.quads((None, CORE.inSchema, None, None)):
            schemas[s].add(o)
        return sum(1 for values in schemas.values() if len(values) > 1)
    return _case("TC01", "IRI collision from table name minting",
                 "Questions about the clinical STUDY table returned preclinical columns, and the table shape reported two schemas for one table.",
                 "The table IRI was minted from TABLE_NAME. CLINICAL_DB.CURATED.STUDY and RESEARCH_DB.CURATED.STUDY became one node.",
                 "Mint table and column IRIs from the fully qualified name DATABASE.SCHEMA.TABLE[.COLUMN], in every mapping that references them.",
                 "Table IRIs attached to more than one schema",
                 collisions("snowflake/table/{TABLE_NAME}"),
                 collisions("snowflake/table/{TABLE_CATALOG}.{TABLE_SCHEMA}.{TABLE_NAME}"), 0)


def case_blank_node_merge() -> dict:
    first_file = ('<https://data.example.org/okga/term/a> <https://example.org/okga/ontology/core#hasDefinitionStatement> _:b0 .\n'
                  '_:b0 <https://example.org/okga/ontology/core#definitionText> "Definition from the clinical page." .\n')
    second_file = ('<https://data.example.org/okga/term/b> <https://example.org/okga/ontology/core#hasDefinitionStatement> _:b0 .\n'
                   '_:b0 <https://example.org/okga/ontology/core#definitionText> "Definition from the safety page." .\n')

    def statements_with_two_texts(graph):
        return sum(1 for s in set(graph.subjects(CORE.definitionText, None))
                   if len(list(graph.objects(s, CORE.definitionText))) > 1)

    naive = Graph().parse(data=first_file + second_file, format="nt")
    fixed = Graph()
    for index, text in enumerate((first_file, second_file)):
        part = Graph().parse(data=text, format="nt").skolemize(basepath=URIRef(instance_iri(f".well-known/genid/file{index}/")))
        for triple in part:
            fixed.add(triple)
    return _case("TC02", "Blank nodes merged across concatenated load files",
                 "One definition statement carried two different definition texts after files were joined into one load file.",
                 "Blank node labels are scoped to one document. Concatenating two files makes both _:b0 labels the same node.",
                 "Skolemize blank nodes per source file before loading, or mint IRIs for every node as the mappings here do. The Neptune bulk loader also scopes blank node labels per file, so concatenation is the trap.",
                 "Definition statements holding more than one text",
                 statements_with_two_texts(naive), statements_with_two_texts(fixed), 0)


def case_open_world_missing_steward(union: Graph, shapes: Graph) -> dict:
    subgraph = Graph()
    for product in union.subjects(RDF.type, CORE.DataProduct):
        for triple in union.triples((product, None, None)):
            subgraph.add(triple)
    restriction = BNode()
    subgraph.add((CORE.DataProduct, RDFS.subClassOf, restriction))
    subgraph.add((restriction, RDF.type, OWL.Restriction))
    subgraph.add((restriction, OWL.onProperty, CORE.steward))
    subgraph.add((restriction, OWL.minCardinality, Literal(1, datatype=XSD.nonNegativeInteger)))
    reasoned = Graph()
    for triple in subgraph:
        reasoned.add(triple)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(reasoned)
    owl_errors = len(list(reasoned.subjects(RDF.type, ERRNS.ErrorMessage)))
    for person in union.subjects(RDF.type, CORE.Person):
        for triple in union.triples((person, None, None)):
            subgraph.add(triple)
    for table in union.objects(None, CORE.outputPortTable):
        subgraph.add((table, RDF.type, CORE.DatabaseTable))
    product_shape_only = Graph()
    for triple in shapes:
        product_shape_only.add(triple)
    shacl = run_shacl(subgraph, product_shape_only)
    missing = sum(1 for r in shacl["results"] if r["path"].endswith("#steward") and r["severity"] == "Violation")
    return _case("TC03", "Open world reasoning cannot report a missing steward",
                 "A data product without a steward passed OWL reasoning with an owl:minCardinality 1 restriction on okg:steward.",
                 "Under the open world assumption a missing statement is unknown, not false. The reasoner assumes an unnamed steward exists and reports nothing.",
                 "Keep OWL for meaning and inference. State completeness requirements as SHACL shapes (sh:minCount) and run them as a closed world check after every load.",
                 "Data products reported as missing a steward",
                 owl_errors, missing, 1)


def case_glossary_hierarchy_as_classes() -> dict:
    ae, sae = EXAMPLE.AdverseEvent, EXAMPLE.SeriousAdverseEvent
    column_one, column_two = EXAMPLE.AE_TERM, EXAMPLE.SERIOUS_AE_FLAG
    query = SPARQL_PREFIX_BLOCK + f"""
        SELECT DISTINCT ?column WHERE {{ ?term skos:broader* <{ae}> . ?column okg:implementsTerm ?term . }}"""
    as_classes = Graph()
    as_classes.add((ae, RDF.type, OWL.Class))
    as_classes.add((sae, RDF.type, OWL.Class))
    as_classes.add((sae, RDFS.subClassOf, ae))
    as_classes.add((column_one, CORE.implementsTerm, ae))
    as_classes.add((column_two, CORE.implementsTerm, sae))
    as_concepts = Graph()
    as_concepts.add((ae, RDF.type, SKOS.Concept))
    as_concepts.add((sae, RDF.type, SKOS.Concept))
    as_concepts.add((sae, SKOS.broader, ae))
    as_concepts.add((column_one, CORE.implementsTerm, ae))
    as_concepts.add((column_two, CORE.implementsTerm, sae))
    return _case("TC04", "Glossary hierarchy modeled as OWL classes",
                 "Asking for columns that implement Adverse Event or any narrower term missed the serious adverse event flag.",
                 "Terms were OWL classes linked by rdfs:subClassOf while columns pointed at them as individuals (punning). Term navigation queries follow skos:broader and found nothing.",
                 "Model glossary terms as skos:Concept instances in a concept scheme with skos:broader. Keep OWL classes for the kinds of things in the enterprise.",
                 "Columns returned for Adverse Event and narrower terms (2 expected)",
                 len(list(as_classes.query(query))), len(list(as_concepts.query(query))), 2)


def case_schema_drift(paths, shapes: Graph) -> dict:
    case_folder = paths.output_folder("stage_05_validation/troubleshooting_case_files")
    with open(paths.snowflake_exports / "information_schema_columns.csv", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    drifted = [dict(r, LAST_ALTERED="2026-12-01T00:00:00Z") for r in rows]
    stale = next(r for r in drifted if r["TABLE_NAME"] == "STUDY" and r["COLUMN_NAME"] == "PHASE_NUMBER")
    drifted.append(dict(stale, DATA_TYPE="VARCHAR", LAST_ALTERED="2026-06-30T00:00:00Z"))
    drift_file = case_folder / "columns_export_during_migration.csv"
    with open(drift_file, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(drifted[0].keys()))
        writer.writeheader()
        writer.writerows(drifted)
    latest = {}
    for row in drifted:
        key = (row["TABLE_CATALOG"], row["TABLE_SCHEMA"], row["TABLE_NAME"], row["COLUMN_NAME"])
        if key not in latest or row["LAST_ALTERED"] > latest[key]["LAST_ALTERED"]:
            latest[key] = row
    fixed_file = case_folder / "columns_export_latest_snapshot.csv"
    with open(fixed_file, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(drifted[0].keys()))
        writer.writeheader()
        writer.writerows(latest.values())

    def violations(csv_file: Path):
        specification = {"named_graph": "casebook", "mappings": [{
            "source": {"file": str(csv_file.relative_to(paths.root)), "format": "csv"},
            "rules": [{"subject": "snowflake/column/{TABLE_CATALOG}.{TABLE_SCHEMA}.{TABLE_NAME}.{COLUMN_NAME}",
                       "classes": ["okg:TableColumn"],
                       "properties": [{"predicate": "rdfs:label", "literal": "{TABLE_CATALOG}.{TABLE_SCHEMA}.{TABLE_NAME}.{COLUMN_NAME}"},
                                      {"predicate": "okg:dataType", "literal": "{DATA_TYPE}"}]}]}]}
        dataset = Dataset()
        DeclarativeMappingEngine(paths.root).run_specification(specification, dataset)
        graph = Graph()
        for s, p, o, _ in dataset.quads((None, None, None, None)):
            graph.add((s, p, o))
        result = run_shacl(graph, shapes)
        return sum(1 for r in result["results"] if r["path"].endswith("#dataType"))
    return _case("TC05", "Schema drift between export snapshots",
                 "CLINICAL_DB.CURATED.STUDY.PHASE_NUMBER carried both NUMBER and VARCHAR after a load taken during a column migration.",
                 "The INFORMATION_SCHEMA export overlapped two snapshots. The mapping faithfully emitted both rows for one column IRI.",
                 "Normalize the export to the latest snapshot per column (LAST_ALTERED) before mapping, and keep the sh:maxCount 1 shape on okg:dataType as the alarm.",
                 "Columns violating the single data type shape",
                 violations(drift_file), violations(fixed_file), 0)


def case_hidden_conflicting_definitions(union: Graph) -> dict:
    naive = SPARQL_PREFIX_BLOCK + """
        SELECT ?term (SAMPLE(?text) AS ?definition) WHERE {
            ?term a okg:CanonicalBusinessTerm ; skos:exactMatch/okg:hasDefinitionStatement/okg:definitionText ?text .
        } GROUP BY ?term"""
    conflicts = SPARQL_PREFIX_BLOCK + """
        SELECT ?term WHERE {
            ?term a okg:CanonicalBusinessTerm ; skos:exactMatch ?source .
            ?source okg:hasDefinitionStatement ?statement . ?statement okg:definitionText ?text .
            OPTIONAL { ?statement okg:statedIn ?page . ?page okg:pageStatus ?status . }
            FILTER (!BOUND(?status) || ?status = "current")
        } GROUP BY ?term HAVING (COUNT(DISTINCT LCASE(STR(?text))) > 1)"""
    naive_rows = list(union.query(naive))
    surfaced = len(list(union.query(conflicts)))
    shown_by_naive = sum(1 for _ in naive_rows) - len({r[0] for r in naive_rows})
    return _case("TC06", "One definition per term hides disagreement",
                 "A glossary lookup returned one definition of Enrolled Subject, while clinical and safety pages disagree on whether randomization is required.",
                 "The query collapsed definitions with SAMPLE, and an earlier model stored definitionText directly on the term, so the conflict had no place to live.",
                 "Hold each definition as its own DefinitionStatement node with the page version it came from. Report conflicts through a SHACL warning and have the agent return every current definition with its source.",
                 "Terms whose conflicting definitions are surfaced",
                 shown_by_naive, surfaced, 2)


def case_lineage_cycle(union: Graph) -> dict:
    target = URIRef(instance_iri("snowflake/table/CLINICAL_DB.PRODUCT.SUBJECT_VISIT_TIMELINE"))
    incoming = defaultdict(list)
    for source, _, destination in union.triples((None, CORE.feeds, None)):
        incoming[destination].append(source)
    steps, depth_limit_hit = 0, False

    def naive_walk(node, depth):
        nonlocal steps, depth_limit_hit
        if depth > 50:
            depth_limit_hit = True
            return
        for source in incoming[node]:
            steps += 1
            naive_walk(source, depth + 1)
    naive_walk(target, 0)
    cycle_tables = union.query(SPARQL_PREFIX_BLOCK + "SELECT DISTINCT ?t WHERE { ?t okg:feeds+ ?t . }")
    return _case("TC07", "Lineage cycle in a recursive traversal",
                 "An upstream lineage function never returned for SUBJECT_VISIT_TIMELINE.",
                 "Task T14 (visit backfill writeback) writes CLINICAL_DB.CURATED.VISIT back into CLINICAL_DB.RAW.EDC_VISIT_EXTRACT, closing a cycle. Recursion without a visited set loops until a depth guard stops it.",
                 "Answer lineage with SPARQL property paths (okg:feeds+), which have set semantics and terminate, and report cycles with a SHACL SPARQL warning so the owner can decide whether the writeback is intended.",
                 "Naive traversal stopped by its depth guard (1 yes, 0 no); after: tables reported on a cycle",
                 int(depth_limit_hit), len(list(cycle_tables)), 2)


def case_phase_as_string(paths, shapes: Graph) -> dict:
    with open(paths.ctms_reference_exports / "studies.csv", newline="", encoding="utf-8") as handle:
        studies = list(csv.DictReader(handle))
    expected = sum(1 for s in studies if s["PHASE"] == "3")

    def phase_three_count(typed: bool):
        graph = Graph()
        for study in studies:
            node = URIRef(instance_iri(f"study/{study['STUDY_ID']}"))
            graph.add((node, RDF.type, PHARMA.ClinicalStudy))
            graph.add((node, PHARMA.phaseNumber,
                       Literal(int(study["PHASE"]), datatype=XSD.integer) if typed else Literal(study["PHASE"])))
        rows = graph.query(SPARQL_PREFIX_BLOCK + "SELECT ?s WHERE { ?s pharma:phaseNumber ?p . FILTER (?p = 3) }")
        return len(list(rows))
    before = phase_three_count(False)
    after = phase_three_count(True)
    return _case("TC08", "Phase stored as a string",
                 f"Which phase 3 studies investigate a compound returned nothing, although the CTMS extract lists {expected} phase 3 studies.",
                 "The phase was mapped as an untyped string literal. In SPARQL \"3\" and 3 are different values, so the numeric filter matched nothing and raised no error.",
                 "Map phase with datatype xsd:integer in the mapping specification and enforce sh:datatype xsd:integer with a range in the study shape.",
                 f"Phase 3 studies returned by FILTER (?phase = 3) ({expected} expected)",
                 before, after, expected)


def run_casebook(paths, union: Graph, shapes: Graph) -> list[dict]:
    return [case_iri_collision(paths), case_blank_node_merge(), case_open_world_missing_steward(union, shapes),
            case_glossary_hierarchy_as_classes(), case_schema_drift(paths, shapes),
            case_hidden_conflicting_definitions(union), case_lineage_cycle(union), case_phase_as_string(paths, shapes)]


def casebook_markdown(cases: list[dict]) -> str:
    lines = ["# Ontology and knowledge graph troubleshooting casebook", "",
             "Generated by pipeline_stages/stage_05_validate_reason_and_troubleshoot.py from this repository's data.", "",
             "| Case | Title | Before | After | Expected after | Verified |", "|---|---|---|---|---|---|"]
    for case in cases:
        lines.append(f"| {case['case_id']} | {case['title']} | {case['before']} | {case['after']} | "
                     f"{case['expected_after']} | {'yes' if case['verified'] else 'NO'} |")
    for case in cases:
        lines += ["", f"## {case['case_id']} {case['title']}", "",
                  f"**Symptom.** {case['symptom']}", "", f"**Diagnosis.** {case['diagnosis']}", "",
                  f"**Fix.** {case['fix']}", "",
                  f"**Measured.** {case['measure']}: before {case['before']}, after {case['after']}."]
    return "\n".join(lines) + "\n"
