"""
stage_05_validate_reason_and_troubleshoot.py

Stage 5. Builds the union graph, applies the materialization rules (results go to the
named graph "inferred"), validates everything against the core and domain SHACL shapes,
and runs the eight case troubleshooting casebook.

Each domain pack seeds the same four kinds of defect, which should surface here:
    Violation  one data product has no steward
    Warning    two tables sit on a lineage cycle closed by a writeback task
    Warning    two canonical terms carry conflicting current definitions
    (casebook) two tables in different databases share a table name

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_02_ontology/ontology_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_03_mapping/source_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_04_entity_resolution/entity_resolution_named_graph.nq
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_05_validation/inferred_named_graph.nq
    domain_runs/<domain>/generated_outputs/stage_05_validation/materialization_report.json
    domain_runs/<domain>/generated_outputs/stage_05_validation/shacl_validation_report.json
    domain_runs/<domain>/generated_outputs/stage_05_validation/shacl_validation_report.txt
    domain_runs/<domain>/generated_outputs/stage_05_validation/troubleshooting_casebook.json
    docs/generated_results/<domain>/troubleshooting_casebook.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_05_validate_reason_and_troubleshoot.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.paths_and_settings import open_domain_run
from knowledge_graph_library.troubleshooting_casebook import casebook_markdown, run_casebook
from knowledge_graph_library.validation_and_reasoning import (apply_materialization_rules, load_shapes,
                                                              load_union_graph, run_shacl)


def main() -> None:
    paths, _, pack = open_domain_run()
    output = paths.output_folder("stage_05_validation")
    inputs = [paths.generated_outputs / "stage_02_ontology" / "ontology_named_graphs.nq",
              paths.generated_outputs / "stage_03_mapping" / "source_named_graphs.nq",
              paths.generated_outputs / "stage_04_entity_resolution" / "entity_resolution_named_graph.nq"]
    union, quad_count = load_union_graph(inputs)
    inferred, rule_report = apply_materialization_rules(union, paths.ontology_folder / "materialization_rules.yaml")
    inferred.serialize(destination=str(output / "inferred_named_graph.nq"), format="nquads")
    (output / "materialization_report.json").write_text(json.dumps(rule_report, indent=2), encoding="utf-8")

    shapes = load_shapes([paths.core_shapes_file, paths.domain_shapes_file(pack)])
    shacl = run_shacl(union, shapes)
    (output / "shacl_validation_report.txt").write_text(shacl.pop("text_report"), encoding="utf-8")
    (output / "shacl_validation_report.json").write_text(json.dumps(shacl, indent=2), encoding="utf-8")

    cases = run_casebook(paths, pack, union, shapes)
    (output / "troubleshooting_casebook.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")
    (paths.generated_reports_folder / "troubleshooting_casebook.md").write_text(casebook_markdown(cases, pack),
                                                                                encoding="utf-8")

    print(f"Stage 5 complete ({pack.key}): materialized, validated and troubleshot")
    print(f"  input quads               {quad_count}")
    for rule in rule_report:
        print(f"  {rule['rule_id']:44s} +{rule['new_triples']}")
    print(f"  SHACL conforms            {shacl['conforms']}  results {shacl['by_severity']}")
    for result in shacl["results"]:
        print(f"    {result['severity']:9s} {result['focus_node'].rsplit('/', 1)[-1]:48s} {result['message'][:70]}")
    for case in cases:
        print(f"  {case['case_id']} {case['title'][:52]:52s} before {case['before']!s:>3} after {case['after']!s:>3} "
              f"verified {case['verified']}")
    if not all(case["verified"] for case in cases):
        sys.exit(1)


if __name__ == "__main__":
    main()
