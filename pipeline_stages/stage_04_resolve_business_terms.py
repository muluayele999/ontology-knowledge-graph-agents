"""
stage_04_resolve_business_terms.py

Stage 4. Resolves IDMC business terms and Confluence glossary terms to canonical terms,
applies the steward adjudication log to the similarity review queue, scores the result
against the ground truth term equivalence, and writes the canonical term named graph.

When a language model provider is configured, each conflicting term also gets a drafted
harmonized definition written to the review file for a steward to accept or reject. The
draft is never written to the graph.

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/glossary_rows.json
    domain_runs/<domain>/input_data/source_exports/idmc/idmc_catalog_export.json
    domain_runs/<domain>/input_data/steward_inputs/steward_adjudication_log.csv
    domain_runs/<domain>/input_data/steward_inputs/ground_truth_term_equivalence.json

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/entity_resolution_named_graph.nq
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/term_crosswalk.csv
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/steward_review_queue.csv
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/conflicting_definitions.csv
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/entity_resolution_metrics.json
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/drafted_definition_harmonizations.json (language model only)

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_04_resolve_business_terms.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rdflib import Dataset

from knowledge_graph_library.entity_resolution import (build_resolution_graph, resolve_terms,
                                                       score_against_ground_truth, write_resolution_reports)
from knowledge_graph_library.language_model_adapters import open_language_model
from knowledge_graph_library.paths_and_settings import open_domain_run


def main() -> None:
    paths, settings, pack = open_domain_run()
    output = paths.output_folder("stage_04_entity_resolution")
    glossary_rows = json.loads((paths.generated_outputs / "stage_03_mapping" / "parsed_confluence" /
                                "glossary_rows.json").read_text(encoding="utf-8"))
    idmc_export = json.loads((paths.idmc_exports / "idmc_catalog_export.json").read_text(encoding="utf-8"))
    resolution = resolve_terms(glossary_rows, idmc_export, paths.steward_inputs / "steward_adjudication_log.csv",
                               float(settings["entity_resolution"]["similarity_review_threshold"]))
    ground_truth = json.loads((paths.steward_inputs / "ground_truth_term_equivalence.json").read_text(encoding="utf-8"))
    metrics = score_against_ground_truth(resolution, ground_truth["groups"])
    metrics["canonical_terms"] = len(resolution["canonical_terms"])
    metrics["review_queue_items"] = len(resolution["review_queue"])
    metrics["review_queue_by_decision"] = {d: sum(1 for i in resolution["review_queue"] if i["decision"] == d)
                                           for d in ("accept", "reject", "pending")}
    metrics["terms_with_conflicting_current_definitions"] = sorted(
        t["canonical_label"] for t in resolution["canonical_terms"] if len(t["distinct_current_definitions"]) > 1)
    write_resolution_reports(resolution, metrics, output)

    dataset = Dataset()
    triples = build_resolution_graph(resolution, dataset)
    dataset.serialize(destination=str(output / "entity_resolution_named_graph.nq"), format="nquads")

    language_model = open_language_model(settings, pack)
    if language_model.provider_name != "deterministic":
        drafts = []
        for term in resolution["canonical_terms"]:
            if len(term["distinct_current_definitions"]) > 1:
                drafts.append({"canonical_label": term["canonical_label"],
                               "source_definitions": term["distinct_current_definitions"],
                               "drafted_definition": language_model.draft_harmonized_definition(
                                   term["canonical_label"], [d[0] for d in term["distinct_current_definitions"]]),
                               "status": "awaiting steward review"})
        (output / "drafted_definition_harmonizations.json").write_text(json.dumps(drafts, indent=2), encoding="utf-8")

    print(f"Stage 4 complete ({pack.key}): business terms resolved")
    print(f"  canonical terms           {metrics['canonical_terms']}")
    print(f"  pairwise precision        {metrics['pairwise_precision']}")
    print(f"  pairwise recall           {metrics['pairwise_recall']}")
    print(f"  review queue              {metrics['review_queue_by_decision']}")
    print(f"  conflicting definitions   {metrics['terms_with_conflicting_current_definitions']}")
    print(f"  resolution graph triples  {triples}")


if __name__ == "__main__":
    main()
