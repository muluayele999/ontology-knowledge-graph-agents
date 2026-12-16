"""
stage_06_load_graph_store_and_project.py

Stage 6. Assembles every named graph into one N-Quads file, writes the Neptune RDF bulk
load bundle, loads the configured graph store (local Oxigraph by default, Neptune when
graph_store_backend is neptune), projects the instance graph to the Neptune openCypher CSV
format, loads that CSV into an embedded Kuzu database, and checks that the openCypher form
of each competency query returns the same answers as the SPARQL form. It also exports the
text corpus as documents for the Bedrock Knowledge Bases managed GraphRAG arm.

EXPECTED INPUTS
    Named graph files from stages 2, 3, 4 and 5.
    input_data/evaluation/competency_question_set.json

EXPECTED OUTPUTS
    generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/all_named_graphs.nq
    generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/neptune_loader_request_template.json
    generated_outputs/stage_06_graph_store/oxigraph_store/ (local backend only)
    generated_outputs/stage_06_graph_store/neptune_opencypher_bulk_load/*.csv
    generated_outputs/stage_06_graph_store/kuzu_property_graph (embedded database)
    generated_outputs/stage_06_graph_store/sparql_opencypher_parity_report.json
    generated_outputs/stage_06_graph_store/bedrock_knowledge_base_documents/*.txt
    generated_outputs/stage_06_graph_store/graph_store_summary.json

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_06_load_graph_store_and_project.py

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rdflib import Dataset, Graph, URIRef

from knowledge_graph_library.competency_query_templates import COMPETENCY_TEMPLATES
from knowledge_graph_library.graph_store_adapters import OxigraphLocalStore, open_graph_store
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent
from knowledge_graph_library.language_model_adapters import DeterministicStandIn
from knowledge_graph_library.namespaces import named_graph_iri
from knowledge_graph_library.paths_and_settings import RepositoryPaths, load_pipeline_settings
from knowledge_graph_library.property_graph_projection import (load_csv_into_kuzu, project, run_cypher,
                                                               write_neptune_opencypher_csv)
from knowledge_graph_library.retrieval_corpus_and_vector_baseline import build_corpus, export_corpus_documents


def assemble_named_graphs(paths: RepositoryPaths, destination: Path) -> int:
    sources = [paths.generated_outputs / "stage_02_ontology" / "ontology_named_graphs.nq",
               paths.generated_outputs / "stage_03_mapping" / "source_named_graphs.nq",
               paths.generated_outputs / "stage_04_entity_resolution" / "entity_resolution_named_graph.nq",
               paths.generated_outputs / "stage_05_validation" / "inferred_named_graph.nq"]
    lines = []
    for source in sources:
        lines.extend(line for line in source.read_text(encoding="utf-8").splitlines() if line.strip())
    if any(" _:" in line or line.startswith("_:") for line in lines):
        raise RuntimeError("Blank nodes found. Skolemize before a Neptune bulk load (see troubleshooting case TC02).")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(sorted(set(lines))) + "\n", encoding="utf-8")
    return len(set(lines))


def instance_graph(nquads_file: Path) -> Graph:
    dataset = Dataset()
    dataset.parse(str(nquads_file), format="nquads")
    ontology_graphs = {URIRef(named_graph_iri("ontology/core")), URIRef(named_graph_iri("ontology/pharma"))}
    graph = Graph()
    for s, p, o, g in dataset.quads((None, None, None, None)):
        graph_name = g.identifier if hasattr(g, "identifier") else g
        if graph_name not in ontology_graphs:
            graph.add((s, p, o))
    return graph


def main() -> None:
    paths = RepositoryPaths()
    settings = load_pipeline_settings(paths)
    output = paths.output_folder("stage_06_graph_store")

    combined = output / "neptune_rdf_bulk_load" / "all_named_graphs.nq"
    quad_count = assemble_named_graphs(paths, combined)
    loader_template = {"source": "s3://<bucket>/<prefix>/all_named_graphs.nq", "format": "nquads",
                       "iamRoleArn": "<neptune loader role arn from the CDK stack output>",
                       "region": settings["neptune"]["region_name"], "failOnError": "TRUE",
                       "parallelism": "MEDIUM", "queueRequest": "TRUE"}
    (output / "neptune_rdf_bulk_load" / "neptune_loader_request_template.json").write_text(
        json.dumps(loader_template, indent=2), encoding="utf-8")

    store_folder = output / "oxigraph_store"
    if settings["graph_store_backend"] == "oxigraph" and store_folder.exists():
        shutil.rmtree(store_folder)
    store = open_graph_store(settings, store_folder)
    store.load_nquads_file(combined)
    loaded = store.quad_count()

    nodes, edges = project(instance_graph(combined))
    csv_folder = output / "neptune_opencypher_bulk_load"
    projection_counts = write_neptune_opencypher_csv(nodes, edges, csv_folder)
    _, kuzu_connection = load_csv_into_kuzu(csv_folder, output / "kuzu_property_graph")

    agent = GroundedAnswerAgent(store, DeterministicStandIn())
    questions = json.loads((paths.evaluation_inputs / "competency_question_set.json").read_text(encoding="utf-8"))["questions"]
    parity = []
    for question in questions:
        template_id = agent.route(question["question_text"])["template_id"]
        if template_id is None or not COMPETENCY_TEMPLATES[template_id].opencypher:
            continue
        template = COMPETENCY_TEMPLATES[template_id]
        slot_values, slot_labels, problem = agent.link_slots(template, question["question_text"], {})
        if problem:
            continue
        sparql_answers = sorted(set(agent.answer(question["question_text"])["answer_labels"]))
        entity_slot = next(k for k, v in slot_values.items() if isinstance(v, str))
        entity_class = sorted(agent.label_index.types_of(slot_values[entity_slot]) & set(template.opencypher))[0]
        parameters = {"iri": slot_values[entity_slot]}
        if "phase" in slot_values:
            parameters["phase"] = slot_values["phase"]
        cypher_answers = run_cypher(kuzu_connection, template.opencypher[entity_class], parameters)
        parity.append({"question_id": question["question_id"], "template_id": template_id,
                       "opencypher": template.opencypher[entity_class], "sparql_answers": sparql_answers,
                       "opencypher_answers": cypher_answers, "match": sparql_answers == cypher_answers})
    (output / "sparql_opencypher_parity_report.json").write_text(json.dumps(parity, indent=2), encoding="utf-8")

    corpus = build_corpus(paths, paths.generated_outputs / "stage_03_mapping" / "parsed_confluence")
    documents_folder = output / "bedrock_knowledge_base_documents"
    if documents_folder.exists():
        shutil.rmtree(documents_folder)
    documents = export_corpus_documents(corpus, documents_folder)

    summary = {"graph_store_backend": store.backend_name, "assembled_quads": quad_count, "loaded_quads": loaded,
               "property_graph": projection_counts, "parity_checks": len(parity),
               "parity_matches": sum(p["match"] for p in parity), "knowledge_base_documents": documents}
    (output / "graph_store_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Stage 6 complete: graph store loaded and property graph projected")
    print(f"  backend                   {store.backend_name}")
    print(f"  assembled quads           {quad_count}")
    print(f"  loaded quads              {loaded}")
    print(f"  property graph            {projection_counts}")
    print(f"  SPARQL vs openCypher      {summary['parity_matches']} of {len(parity)} questions match")
    for item in parity:
        if not item["match"]:
            print(f"    mismatch {item['question_id']}: sparql {item['sparql_answers']} cypher {item['opencypher_answers']}")
    print(f"  knowledge base documents  {documents}")
    if summary["parity_matches"] != len(parity):
        sys.exit(1)


if __name__ == "__main__":
    main()
