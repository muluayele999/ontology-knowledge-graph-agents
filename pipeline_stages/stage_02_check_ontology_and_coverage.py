"""
stage_02_check_ontology_and_coverage.py

Stage 2. Loads the core ontology and the active domain's module, then checks three things
before any instance data is built:
    1. Every class and property used in the domain's mapping specifications is declared in
       the ontology.
    2. Every ontology term used by a competency query template is declared.
    3. Every competency question has a template, and every declared class is used by at
       least one mapping (unused classes are listed for review, not failed).
The two ontology modules are written as N-Quads in their own named graphs, separate from
instance data.

EXPECTED INPUTS
    ontology/core_enterprise_metadata_ontology.ttl
    ontology/domain_modules/<domain module>.ttl
    mappings/<domain mapping folder>/*.yaml
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_02_ontology/ontology_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_02_ontology/ontology_check_report.json
    domain_runs/<domain>/generated_outputs/stage_02_ontology/competency_question_coverage.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_02_check_ontology_and_coverage.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rdflib import Dataset, Graph, URIRef
from rdflib.namespace import OWL, RDF

from knowledge_graph_library.competency_query_templates import competency_templates_for, ontology_terms_used
from knowledge_graph_library.namespaces import PROJECT_TERM_PATTERN, expand_prefixed_name, named_graph_iri
from knowledge_graph_library.paths_and_settings import open_domain_run


def declared_terms(graph: Graph) -> set[str]:
    declared = set()
    for kind in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty):
        declared.update(str(s) for s in graph.subjects(RDF.type, kind))
    return declared


def mapping_terms(mapping_file: Path) -> set[str]:
    text = mapping_file.read_text(encoding="utf-8")
    return set(re.findall(PROJECT_TERM_PATTERN, text))


def main() -> None:
    paths, _, pack = open_domain_run()
    output = paths.output_folder("stage_02_ontology")
    core = Graph().parse(paths.core_ontology_file, format="turtle")
    domain_module = Graph().parse(paths.domain_ontology_file(pack), format="turtle")
    declared = declared_terms(core) | declared_terms(domain_module)

    problems = []
    used_by_mappings = set()
    for mapping_file in sorted(paths.domain_mappings_folder(pack).glob("*.yaml")):
        for term in sorted(mapping_terms(mapping_file)):
            used_by_mappings.add(expand_prefixed_name(term))
            if expand_prefixed_name(term) not in declared:
                problems.append(f"{mapping_file.name}: {term} is not declared in the ontology")

    coverage_lines = [f"# Competency question coverage: {pack.display_name}", "",
                      "| Question | Title | Ontology terms used | Undeclared |", "|---|---|---|---|"]
    used_by_templates = set()
    for template_id, template in competency_templates_for(pack).items():
        terms = sorted(ontology_terms_used(template))
        undeclared = [t for t in terms if expand_prefixed_name(t) not in declared]
        used_by_templates.update(expand_prefixed_name(t) for t in terms)
        problems.extend(f"{template_id}: {t} is not declared in the ontology" for t in undeclared)
        coverage_lines.append(f"| {template_id} | {template.title} | {', '.join(terms)} | {', '.join(undeclared) or 'none'} |")
    coverage_lines += ["", "CQ11 (questions the graph cannot answer) has no template by design. The agent declines.", ""]

    classes = {str(s) for g in (core, domain_module) for s in g.subjects(RDF.type, OWL.Class)
               if str(s).startswith("https://example.org/okga/")}
    unused_classes = sorted(c for c in classes if c not in used_by_mappings | used_by_templates)
    coverage_lines += ["## Classes not populated by any mapping or template", ""]
    coverage_lines += [f"- {c}" for c in unused_classes] or ["- none"]
    (output / "competency_question_coverage.md").write_text("\n".join(coverage_lines) + "\n", encoding="utf-8")

    dataset = Dataset()
    for name, graph in (("ontology/core", core), (pack.ontology_graph_name, domain_module)):
        named = dataset.graph(URIRef(named_graph_iri(name)))
        for triple in graph:
            named.add(triple)
    dataset.serialize(destination=str(output / "ontology_named_graphs.nq"), format="nquads")

    report = {"domain": pack.key, "core_triples": len(core), "domain_module_triples": len(domain_module),
              "declared_terms": len(declared), "terms_used_by_mappings": len(used_by_mappings),
              "terms_used_by_templates": len(used_by_templates), "unused_classes": unused_classes,
              "problems": problems}
    (output / "ontology_check_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Stage 2 complete ({pack.key}): ontology checked")
    print(f"  declared terms            {len(declared)}")
    print(f"  used by mappings          {len(used_by_mappings)}")
    print(f"  used by query templates   {len(used_by_templates)}")
    print(f"  problems                  {len(problems)}")
    for problem in problems:
        print(f"    {problem}")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
