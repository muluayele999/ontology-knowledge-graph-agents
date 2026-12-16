"""
run_all_pipeline_stages.py

Runs stages 1 to 8 in order, each as its own process, and stops at the first stage that
exits with an error. Stage 0 (live Confluence pull) is not included; run it on its own
when confluence_source is live.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml

EXPECTED OUTPUTS
    Everything under input_data/ and generated_outputs/, plus docs/troubleshooting_casebook.md
    and docs/evaluation_results.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/run_all_pipeline_stages.py

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import subprocess
import sys
import time
from pathlib import Path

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


def main() -> None:
    stage_folder = Path(__file__).resolve().parent
    started = time.time()
    for stage in STAGES:
        print(f"\n=== {stage} ===")
        result = subprocess.run([sys.executable, str(stage_folder / stage)], cwd=stage_folder.parent)
        if result.returncode != 0:
            print(f"\nStopped: {stage} exited with code {result.returncode}")
            sys.exit(result.returncode)
    print(f"\nAll stages complete in {time.time() - started:.1f} seconds")


if __name__ == "__main__":
    main()
