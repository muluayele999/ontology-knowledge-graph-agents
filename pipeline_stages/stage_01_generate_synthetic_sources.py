"""
stage_01_generate_synthetic_sources.py

Stage 1. Writes the synthetic enterprise source exports for one domain (Snowflake, Databricks
Unity Catalog where the domain uses it, IDMC, the domain reference extract, Confluence
storage format pages), the steward adjudication log, the ground truth term equivalence used
for scoring, and the competency question set with gold answers computed from the raw exports.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml (random_seed, domain)
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/input_data/source_exports/**
    domain_runs/<domain>/input_data/steward_inputs/steward_adjudication_log.csv
    domain_runs/<domain>/input_data/steward_inputs/ground_truth_term_equivalence.json
    domain_runs/<domain>/input_data/evaluation/competency_question_set.json
    domain_runs/<domain>/generated_outputs/stage_01_source_generation/source_generation_summary.json

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_01_generate_synthetic_sources.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.evaluation_question_builder import write_question_set
from knowledge_graph_library.paths_and_settings import open_domain_run
from knowledge_graph_library.synthetic_source_generator import generate_all_sources


def main() -> None:
    paths, settings, pack = open_domain_run()
    counts = generate_all_sources(paths, pack, settings["random_seed"])
    counts["evaluation_questions"] = write_question_set(paths, pack)
    output = paths.output_folder("stage_01_source_generation") / "source_generation_summary.json"
    output.write_text(json.dumps(counts, indent=2), encoding="utf-8")
    print(f"Stage 1 complete ({pack.key}): synthetic sources and competency question set written")
    for key, value in counts.items():
        print(f"  {key:24s} {value}")


if __name__ == "__main__":
    main()
