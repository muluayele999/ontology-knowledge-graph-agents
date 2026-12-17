"""
stage_07_run_grounded_agent.py

Stage 7. Runs the grounded answer agent over every question in the competency question
set with the configured language model provider and graph store, scores each answer
against its gold answer, and writes one transcript per question with the routing decision,
linked slots, evidence bundle, answer, claims and groundedness verdict.

EXPECTED INPUTS
    Loaded graph store (stage 6)
    domain_runs/<domain>/input_data/evaluation/competency_question_set.json
    configuration/pipeline_settings.yaml (language_model_provider, graph_store_backend)
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_07_agent/agent_transcripts_<provider>.jsonl
    domain_runs/<domain>/generated_outputs/stage_07_agent/agent_scores_<provider>.json
    domain_runs/<domain>/generated_outputs/stage_07_agent/sample_transcripts_<provider>.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_07_run_grounded_agent.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.evaluation_scoring import aggregate, score_answer
from knowledge_graph_library.graph_store_adapters import open_graph_store
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent
from knowledge_graph_library.language_model_adapters import open_language_model
from knowledge_graph_library.paths_and_settings import open_domain_run


def transcript_markdown(transcript: dict) -> list[str]:
    lines = [f"### {transcript['question_id']} {transcript['question']}", "",
             f"- Status: {transcript['status']}; template: {transcript.get('template_id', 'none')}; "
             f"router: {transcript['routing']['router']}",
             f"- Linked slots: {transcript.get('slots', {})}",
             f"- Answer: {transcript['answer_text']}",
             f"- Groundedness: {transcript['groundedness']['verdict']}; evidence quads: {len(transcript['evidence'])}"]
    for quad in transcript["evidence"][:4]:
        lines.append(f"  - {quad['id']} {quad['subject_label']} | {quad['predicate'].rsplit('#', 1)[-1]} | "
                     f"{quad['object_label'][:70]} | from {quad['graph_source_system'] or quad['graph']}")
    return lines + [""]


def main() -> None:
    paths, settings, pack = open_domain_run()
    output = paths.output_folder("stage_07_agent")
    store = open_graph_store(settings, paths.generated_outputs / "stage_06_graph_store" / "oxigraph_store")
    language_model = open_language_model(settings, pack)
    agent = GroundedAnswerAgent(store, language_model, pack, int(settings["agent"]["maximum_evidence_quads"]))
    questions = json.loads((paths.evaluation_inputs / "competency_question_set.json").read_text(encoding="utf-8"))["questions"]

    provider = language_model.provider_name
    scores, transcripts = [], []
    for question in questions:
        transcript = agent.answer(question["question_text"])
        transcript["question_id"] = question["question_id"]
        transcript["score"] = score_answer(question, transcript["answer_labels"], transcript["status"] == "declined")
        transcripts.append(transcript)
        scores.append(transcript["score"])
    with open(output / f"agent_transcripts_{provider}.jsonl", "w", encoding="utf-8") as handle:
        for transcript in transcripts:
            handle.write(json.dumps(transcript) + "\n")
    summary = aggregate(scores)
    answered = [t for t in transcripts if t["status"] == "answered"]
    summary["groundedness_pass_rate"] = round(
        sum(t["groundedness"]["verdict"] == "grounded" for t in answered) / max(len(answered), 1), 4)
    summary["language_model_answers_rejected"] = sum(
        1 for t in answered if (t.get("language_model_answer_review") or {}).get("verdict") == "rejected")
    summary["domain"] = pack.key
    summary["provider"] = provider
    summary["graph_store_backend"] = store.backend_name
    (output / f"agent_scores_{provider}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [f"# Sample agent transcripts: {pack.display_name} ({provider}, {store.backend_name})", ""]
    for transcript in transcripts:
        if transcript["question_id"] in pack.sample_question_ids:
            lines += transcript_markdown(transcript)
    (output / f"sample_transcripts_{provider}.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"Stage 7 complete ({pack.key}): grounded agent evaluated")
    print(f"  provider                  {provider}")
    print(f"  questions                 {summary['overall']['questions']}")
    print(f"  exact match rate          {summary['overall']['exact_match_rate']}")
    print(f"  mean precision / recall   {summary['overall']['mean_precision']} / {summary['overall']['mean_recall']}")
    print(f"  groundedness pass rate    {summary['groundedness_pass_rate']}")
    print(f"  model answers rejected    {summary['language_model_answers_rejected']}")


if __name__ == "__main__":
    main()
