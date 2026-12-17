"""
stage_06_load_graph_store_and_project.py

Stage 6. Assembles every named graph of one domain into a single N-Quads file (the Neptune
RDF bulk load format), loads it into the configured SPARQL store, projects the instance
data into a property graph in Neptune openCypher CSV format, loads that into an embedded
Kuzu database, checks that openCypher and SPARQL give the same answers for every
competency question that has an openCypher form, writes the JSON-LD exports, and exports
the retrieval corpus as documents for the Bedrock Knowledge Bases comparison arm.

JSON-LD exports
    ontology_core_and_domain_module.jsonld   the two T-box modules with a prefix context
    data_product_catalog.jsonld              every data product with its steward, output
                                             port tables and covered domain entities, in the
                                             shape DPROD publishes
Each export is parsed back and must give the same triples it was written from.

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_02_ontology to stage_05_validation (named graph files)
    domain_runs/<domain>/input_data/evaluation/competency_question_set.json
    configuration/pipeline_settings.yaml (graph_store_backend)
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/all_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_rdf_bulk_load/neptune_loader_request_template.json
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/oxigraph_store/ (when the backend is oxigraph)
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/neptune_opencypher_bulk_load/*.csv
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/kuzu_property_graph/
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/sparql_opencypher_parity_report.json
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/jsonld_export/*.jsonld
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/bedrock_knowledge_base_documents/*.txt
    domain_runs/<domain>/generated_outputs/stage_06_graph_store/graph_store_summary.json

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_06_load_graph_store_and_project.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rdflib import Dataset, Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, RDFS

from knowledge_graph_library.competency_query_templates import competency_templates_for
from knowledge_graph_library.graph_store_adapters import open_graph_store
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent
from knowledge_graph_library.language_model_adapters import DeterministicStandIn
from knowledge_graph_library.namespaces import CORE, PREFIX_BINDINGS, named_graph_iri
from knowledge_graph_library.paths_and_settings import open_domain_run
from knowledge_graph_library.property_graph_projection import (load_csv_into_kuzu, project, run_cypher,
                                                               write_neptune_opencypher_csv)
from knowledge_graph_library.retrieval_corpus_and_vector_baseline import build_corpus, export_corpus_documents

JSONLD_CONTEXT = {prefix: str(namespace) for prefix, namespace in PREFIX_BINDINGS.items()}


def assemble_named_graphs(paths, destination: Path) -> int:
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


def split_graphs(nquads_file: Path, pack) -> tuple[Graph, Graph]:
    dataset = Dataset()
    dataset.parse(str(nquads_file), format="nquads")
    ontology_graphs = {URIRef(named_graph_iri("ontology/core")), URIRef(named_graph_iri(pack.ontology_graph_name))}
    instances, ontology = Graph(), Graph()
    for s, p, o, g in dataset.quads((None, None, None, None)):
        graph_name = g.identifier if hasattr(g, "identifier") else g
        (ontology if graph_name in ontology_graphs else instances).add((s, p, o))
    return instances, ontology


def data_product_catalog(instances: Graph) -> Graph:
    catalog = Graph()
    for product in instances.subjects(RDF.type, CORE.DataProduct):
        for predicate, obj in instances.predicate_objects(product):
            if predicate in (RDF.type, RDFS.label, RDFS.comment, CORE.identifier, CORE.steward, CORE.outputPortTable) \
                    or str(predicate).startswith(("https://example.org/okga/ontology/pharma#",
                                                  "https://example.org/okga/ontology/insurance#",
                                                  "https://example.org/okga/ontology/lending#")):
                catalog.add((product, predicate, obj))
        for person in instances.objects(product, CORE.steward):
            for triple in instances.triples((person, RDFS.label, None)):
                catalog.add(triple)
            for triple in instances.triples((person, CORE.emailAddress, None)):
                catalog.add(triple)
    return catalog


def write_jsonld(graph: Graph, destination: Path) -> dict:
    destination.parent.mkdir(parents=True, exist_ok=True)
    for prefix, namespace in JSONLD_CONTEXT.items():
        graph.bind(prefix, namespace)
    destination.write_text(graph.serialize(format="json-ld", context=JSONLD_CONTEXT, indent=2), encoding="utf-8")
    reparsed = Graph().parse(str(destination), format="json-ld")
    return {"file": destination.name, "triples": len(graph), "round_trip_identical": isomorphic(graph, reparsed)}


def main() -> None:
    paths, settings, pack = open_domain_run()
    templates = competency_templates_for(pack)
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

    instances, ontology = split_graphs(combined, pack)
    nodes, edges = project(instances, pack)
    csv_folder = output / "neptune_opencypher_bulk_load"
    projection_counts = write_neptune_opencypher_csv(nodes, edges, csv_folder)
    _, kuzu_connection = load_csv_into_kuzu(csv_folder, output / "kuzu_property_graph")

    agent = GroundedAnswerAgent(store, DeterministicStandIn(pack.routing_rules), pack)
    questions = json.loads((paths.evaluation_inputs / "competency_question_set.json").read_text(encoding="utf-8"))["questions"]
    parity = []
    for question in questions:
        template_id = agent.route(question["question_text"])["template_id"]
        if template_id is None or not templates[template_id].opencypher:
            continue
        template = templates[template_id]
        slot_values, slot_labels, problem = agent.link_slots(template, question["question_text"], {})
        if problem:
            continue
        sparql_answers = sorted(set(agent.answer(question["question_text"])["answer_labels"]))
        entity_slot = next(k for k, v in slot_values.items() if isinstance(v, str))
        entity_class = sorted(agent.label_index.types_of(slot_values[entity_slot]) & set(template.opencypher))[0]
        parameters = {"iri": slot_values[entity_slot]}
        parameters.update({k: v for k, v in slot_values.items() if isinstance(v, int)})
        cypher_answers = run_cypher(kuzu_connection, template.opencypher[entity_class], parameters)
        parity.append({"question_id": question["question_id"], "template_id": template_id,
                       "opencypher": template.opencypher[entity_class], "sparql_answers": sparql_answers,
                       "opencypher_answers": cypher_answers, "match": sparql_answers == cypher_answers})
    (output / "sparql_opencypher_parity_report.json").write_text(json.dumps(parity, indent=2), encoding="utf-8")

    jsonld_folder = output / "jsonld_export"
    jsonld = [write_jsonld(ontology, jsonld_folder / "ontology_core_and_domain_module.jsonld"),
              write_jsonld(data_product_catalog(instances), jsonld_folder / "data_product_catalog.jsonld")]

    corpus = build_corpus(paths, pack, paths.generated_outputs / "stage_03_mapping" / "parsed_confluence")
    documents_folder = output / "bedrock_knowledge_base_documents"
    if documents_folder.exists():
        shutil.rmtree(documents_folder)
    documents = export_corpus_documents(corpus, documents_folder)

    summary = {"domain": pack.key, "graph_store_backend": store.backend_name, "assembled_quads": quad_count,
               "loaded_quads": loaded, "property_graph": projection_counts, "parity_checks": len(parity),
               "parity_matches": sum(p["match"] for p in parity), "jsonld_exports": jsonld,
               "knowledge_base_documents": documents}
    (output / "graph_store_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Stage 6 complete ({pack.key}): graph store loaded and property graph projected")
    print(f"  backend                   {store.backend_name}")
    print(f"  assembled quads           {quad_count}")
    print(f"  loaded quads              {loaded}")
    print(f"  property graph            {projection_counts}")
    print(f"  SPARQL vs openCypher      {summary['parity_matches']} of {len(parity)} questions match")
    for item in parity:
        if not item["match"]:
            print(f"    mismatch {item['question_id']}: sparql {item['sparql_answers']} cypher {item['opencypher_answers']}")
    for export in jsonld:
        print(f"  JSON-LD {export['file']:38s} triples {export['triples']:5d}  round trip identical {export['round_trip_identical']}")
    print(f"  knowledge base documents  {documents}")
    if summary["parity_matches"] != len(parity) or not all(e["round_trip_identical"] for e in jsonld):
        sys.exit(1)


if __name__ == "__main__":
    main()
