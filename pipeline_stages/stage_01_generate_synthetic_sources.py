"""
stage_01_generate_synthetic_sources.py

Stage 1. Writes the synthetic enterprise source exports (Snowflake, IDMC, CTMS reference,
Confluence storage format pages), the steward adjudication log, the ground truth term
equivalence used for scoring, and the competency question set with gold answers
computed from the raw exports.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml (random_seed)

EXPECTED OUTPUTS
    input_data/source_exports/**
    input_data/steward_inputs/steward_adjudication_log.csv
    input_data/steward_inputs/ground_truth_term_equivalence.json
    input_data/evaluation/competency_question_set.json
    generated_outputs/stage_01_source_generation/source_generation_summary.json

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_01_generate_synthetic_sources.py

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.evaluation_question_builder import write_question_set
from knowledge_graph_library.paths_and_settings import RepositoryPaths, load_pipeline_settings
from knowledge_graph_library.synthetic_source_generator import generate_all_sources


def main() -> None:
    paths = RepositoryPaths()
    settings = load_pipeline_settings(paths)
    counts = generate_all_sources(paths, settings["random_seed"])
    counts["evaluation_questions"] = write_question_set(paths)
    output = paths.output_folder("stage_01_source_generation") / "source_generation_summary.json"
    output.write_text(json.dumps(counts, indent=2), encoding="utf-8")
    print("Stage 1 complete: synthetic sources and competency question set written")
    for key, value in counts.items():
        print(f"  {key:24s} {value}")


if __name__ == "__main__":
    main()
