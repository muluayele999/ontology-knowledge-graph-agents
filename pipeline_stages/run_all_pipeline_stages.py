"""
run_all_pipeline_stages.py

Runs stages 1 to 8 in order for one domain or for every domain, each stage as its own
process, and stops at the first stage that exits with an error. After a run it rewrites
docs/generated_results/cross_domain_summary.md from the summary files of every domain that
has finished stage 8. Stage 0 (live Confluence pull) is not included; run it on its own
when confluence_source is live.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml
    Optional --domain pharma | insurance | lending | all (default: the domain in the settings)

EXPECTED OUTPUTS
    Everything under domain_runs/<domain>/ for each domain run
    docs/generated_results/<domain>/troubleshooting_casebook.md and evaluation_results.md
    docs/generated_results/cross_domain_summary.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/run_all_pipeline_stages.py --domain all

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.domain_packs import DOMAIN_KEYS, load_domain_pack
from knowledge_graph_library.paths_and_settings import RepositoryPaths, load_pipeline_settings

STAGES = [
    "stage_01_generate_synthetic_sources.py",
    "stage_02_check_ontology_and_coverage.py",
    "stage_03_map_sources_to_named_graphs.py",
    "stage_04_resolve_business_terms.py",
    "stage_05_validate_reason_and_troubleshoot.py",
    "stage_06_load_graph_store_and_project.py",
    "stage_07_run_grounded_agent.py",
    "stage_08_compare_grounding_approaches.py",
]


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def write_cross_domain_summary(root: Path) -> Path | None:
    rows = []
    for domain_key in DOMAIN_KEYS:
        paths = RepositoryPaths(root=root, domain_key=domain_key)
        generated = paths.generated_outputs
        evaluation = _read_json(generated / "stage_08_evaluation" / "evaluation_summary.json")
        if evaluation is None:
            continue
        ontology = _read_json(generated / "stage_02_ontology" / "ontology_check_report.json")
        mapping = _read_json(generated / "stage_03_mapping" / "mapping_summary.json")
        resolution = _read_json(generated / "stage_04_entity_resolution" / "entity_resolution_metrics.json")
        shacl = _read_json(generated / "stage_05_validation" / "shacl_validation_report.json")
        casebook = _read_json(generated / "stage_05_validation" / "troubleshooting_casebook.json")
        store = _read_json(generated / "stage_06_graph_store" / "graph_store_summary.json")
        agent = _read_json(generated / "stage_07_agent" / "agent_scores_deterministic.json")
        sensitivity = evaluation["checker_sensitivity"]
        rows.append({
            "domain": load_domain_pack(domain_key).display_name,
            "declared terms": ontology["declared_terms"],
            "source quads": mapping["total_quads"],
            "canonical terms": resolution["canonical_terms"],
            "resolution precision / recall": f"{resolution['pairwise_precision']} / {resolution['pairwise_recall']}",
            "SHACL violations / warnings": f"{shacl['by_severity'].get('Violation', 0)} / {shacl['by_severity'].get('Warning', 0)}",
            "casebook verified": f"{sum(c['verified'] for c in casebook)} of {len(casebook)}",
            "loaded quads": store["loaded_quads"],
            "property graph nodes / edges": f"{store['property_graph']['nodes']} / {store['property_graph']['edges']}",
            "SPARQL vs openCypher": f"{store['parity_matches']} of {store['parity_checks']}",
            "JSON-LD round trips": f"{sum(e['round_trip_identical'] for e in store['jsonld_exports'])} of {len(store['jsonld_exports'])}",
            "questions": evaluation["questions"],
            "curated graph exact match": agent["overall"]["exact_match_rate"] if agent else "",
            "groundedness pass rate": agent["groundedness_pass_rate"] if agent else "",
            "vector retrieval exact match": evaluation["arms"].get("vector_retrieval", {}).get("exact_match_rate", ""),
            "fabrications caught": (f"{sensitivity['fabricated_claim_rejected']} of {sensitivity['answers_tested']} claims, "
                                    f"{sensitivity['fabricated_mention_rejected']} of {sensitivity['answers_tested']} mentions"),
            "false rejections": sensitivity["unmodified_rejected"],
        })
    if not rows:
        return None
    metrics = [k for k in rows[0] if k != "domain"]
    lines = ["# Cross domain summary", "",
             "Written by pipeline_stages/run_all_pipeline_stages.py from each domain's generated outputs "
             "(deterministic provider, Oxigraph store). One engine, one core ontology, one set of mapping, "
             "validation and agent code; each column is a different domain pack.", "",
             "| Measure | " + " | ".join(r["domain"] for r in rows) + " |",
             "|---|" + "---|" * len(rows)]
    for metric in metrics:
        lines.append(f"| {metric} | " + " | ".join(str(r[metric]) for r in rows) + " |")
    destination = root / "docs" / "generated_results" / "cross_domain_summary.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description="Run pipeline stages 1 to 8")
    parser.add_argument("--domain", help="pharma, insurance, lending or all")
    arguments = parser.parse_args()
    stage_folder = Path(__file__).resolve().parent
    root = stage_folder.parent
    requested = arguments.domain or load_pipeline_settings(RepositoryPaths(root=root)).get("domain", "pharma")
    domains = DOMAIN_KEYS if requested == "all" else [requested]
    started = time.time()
    for domain_key in domains:
        load_domain_pack(domain_key)
        for stage in STAGES:
            print(f"\n=== {domain_key}: {stage} ===")
            result = subprocess.run([sys.executable, str(stage_folder / stage), "--domain", domain_key], cwd=root)
            if result.returncode != 0:
                print(f"\nStopped: {stage} exited with code {result.returncode} for domain {domain_key}")
                sys.exit(result.returncode)
    summary = write_cross_domain_summary(root)
    print(f"\nAll stages complete for {', '.join(domains)} in {time.time() - started:.1f} seconds")
    if summary:
        print(f"Cross domain summary written to {summary.relative_to(root)}")


if __name__ == "__main__":
    main()
