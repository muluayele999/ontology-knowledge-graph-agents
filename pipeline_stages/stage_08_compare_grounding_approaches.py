"""
stage_08_compare_grounding_approaches.py

Stage 8. Scores four ways of answering the same competency questions and tests the
groundedness checker itself.

Arms
    curated_graph_templates   the grounded agent from stage 7 (curated ontology, template SPARQL)
    vector_retrieval          TF-IDF retrieval over a text corpus of the same sources, then a reader
    text_to_sparql            a language model writes the SPARQL (needs ollama or bedrock)
    managed_graphrag          Bedrock Knowledge Bases GraphRAG on Neptune Analytics (needs AWS
                              and bedrock.knowledge_base_id)
Arms that need a service that is not configured are reported as not run, never estimated.

Checker sensitivity
    For every grounded answer from stage 7, two corrupted copies are made: one with a
    fabricated claim and answer label, one with a fabricated entity named only in the text.
    The checker must reject both, and must not reject the unmodified answer.

EXPECTED INPUTS
    domain_runs/<domain>/generated_outputs/stage_07_agent/agent_transcripts_<provider>.jsonl
    Loaded graph store, competency question set, parsed Confluence output.
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_08_evaluation/approach_comparison.json
    domain_runs/<domain>/generated_outputs/stage_08_evaluation/per_question_results.csv
    domain_runs/<domain>/generated_outputs/stage_08_evaluation/groundedness_checker_sensitivity.json
    domain_runs/<domain>/generated_outputs/stage_08_evaluation/evaluation_summary.json
    docs/generated_results/<domain>/evaluation_results.md

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_08_compare_grounding_approaches.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import copy
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.competency_query_templates import competency_templates_for
from knowledge_graph_library.evaluation_scoring import aggregate, score_answer
from knowledge_graph_library.graph_store_adapters import open_graph_store
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent
from knowledge_graph_library.groundedness_checker import check_groundedness
from knowledge_graph_library.language_model_adapters import open_language_model
from knowledge_graph_library.paths_and_settings import open_domain_run
from knowledge_graph_library.retrieval_corpus_and_vector_baseline import VectorRetrievalBaseline, build_corpus
from knowledge_graph_library.text_to_sparql_and_managed_graphrag_arms import (ManagedGraphRagArm,
                                                                               labels_from_free_text,
                                                                               ontology_summary,
                                                                               run_text_to_sparql)

FABRICATED_DEFINITION = "A definition invented for the checker sensitivity test."


def fabricate(transcript: dict, label_index, templates: dict) -> tuple[dict, dict] | None:
    template = templates[transcript["template_id"]]
    evidence_entities = {q["subject"] for q in transcript["evidence"]} | {q["object"] for q in transcript["evidence"]}
    slot_iris = set(v for v in transcript.get("slot_iris", {}).values() if isinstance(v, str))
    if not transcript["claims"]:
        return None
    if template.answer_class == "literal":
        fake_value, fake_label = FABRICATED_DEFINITION, FABRICATED_DEFINITION
    else:
        candidates = [e for e in label_index.entities_of_class(template.answer_class)
                      if e not in evidence_entities and e not in slot_iris]
        if not candidates:
            return None
        fake_value = candidates[0]
        fake_label = label_index.label_of(fake_value)
    answer = {"answer_text": transcript["answer_text"], "answer_labels": list(transcript["answer_labels"]),
              "claims": copy.deepcopy(transcript["claims"])}
    answer_labels = set(transcript["answer_labels"])
    claim = dict(answer["claims"][0])
    if label_index.label_of(str(claim["subject"])) in answer_labels:
        claim["subject"] = fake_value
    else:
        claim["object"] = fake_value
    fabricated_claim = copy.deepcopy(answer)
    fabricated_claim["claims"].append(claim)
    fabricated_claim["answer_labels"].append(fake_label)
    fabricated_claim["answer_text"] += f" Also {fake_label}."
    fabricated_mention = copy.deepcopy(answer)
    if template.answer_class == "literal":
        fabricated_mention["answer_text"] += f' Another source states "{fake_label}"'
    else:
        fabricated_mention["answer_text"] += f" The same applies to {fake_label}."
    return fabricated_claim, fabricated_mention


def main() -> None:
    paths, settings, pack = open_domain_run()
    templates = competency_templates_for(pack)
    output = paths.output_folder("stage_08_evaluation")
    store = open_graph_store(settings, paths.generated_outputs / "stage_06_graph_store" / "oxigraph_store")
    language_model = open_language_model(settings, pack)
    provider = language_model.provider_name
    agent = GroundedAnswerAgent(store, language_model, pack, int(settings["agent"]["maximum_evidence_quads"]))
    questions = json.loads((paths.evaluation_inputs / "competency_question_set.json").read_text(encoding="utf-8"))["questions"]
    transcripts = {}
    with open(paths.generated_outputs / "stage_07_agent" / f"agent_transcripts_{provider}.jsonl", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            transcripts[record["question_id"]] = record

    results = {"curated_graph_templates": [], "vector_retrieval": [], "text_to_sparql": [], "managed_graphrag": []}
    not_run = {}
    corpus = build_corpus(paths, pack, paths.generated_outputs / "stage_03_mapping" / "parsed_confluence")
    vector = VectorRetrievalBaseline(corpus, int(settings["agent"]["vector_baseline_top_k_chunks"]))
    summary_text, declared = ontology_summary(paths.core_ontology_file, paths.domain_ontology_file(pack))
    text_to_sparql_enabled = provider != "deterministic"
    if not text_to_sparql_enabled:
        not_run["text_to_sparql"] = "needs language_model_provider ollama or bedrock"
    knowledge_base_id = settings["bedrock"].get("knowledge_base_id", "")
    managed = (ManagedGraphRagArm(settings["bedrock"]["region_name"], knowledge_base_id, settings["bedrock"]["model_id"])
               if knowledge_base_id else None)
    if managed is None:
        not_run["managed_graphrag"] = "needs bedrock.knowledge_base_id (Bedrock Knowledge Base with Neptune Analytics GraphRAG)"

    per_question_rows = []
    for question in questions:
        transcript = transcripts[question["question_id"]]
        results["curated_graph_templates"].append(transcript["score"])
        routing = agent.route(question["question_text"])
        template_id = routing["template_id"]
        declined = template_id is None
        slot_iris, slot_hints, term_mention, answer_class = [], {}, "", ""
        if not declined:
            template = templates[template_id]
            answer_class = template.answer_class
            slot_values, slot_labels, problem = agent.link_slots(template, question["question_text"], routing["slot_mentions"])
            declined = bool(problem)
            slot_iris = [v for v in slot_values.values() if isinstance(v, str)]
            slot_hints = {k: (slot_labels[k], v) for k, v in slot_values.items() if isinstance(v, str)}
            term_links = agent.label_index.link_mentions(question["question_text"], template.slot_classes.get("term", []))
            term_mention = term_links[0]["text"] if term_links else ""
        retrieved = vector.retrieve(question["question_text"])
        if declined:
            vector_labels = []
        else:
            vector_labels = language_model.read_context_and_answer(question["question_text"], [c["text"] for c in retrieved])
            if vector_labels is None:
                vector_labels = VectorRetrievalBaseline.read_deterministically(
                    question["question_text"], retrieved, answer_class, agent.label_index, slot_iris, term_mention)
        vector_score = score_answer(question, vector_labels, declined)
        results["vector_retrieval"].append(vector_score)
        row = {"question_id": question["question_id"], "competency_question_id": question["competency_question_id"],
               "question": question["question_text"], "gold": " | ".join(question["gold_answers"]),
               "curated_graph_answer": " | ".join(transcript["answer_labels"]),
               "curated_graph_exact": transcript["score"]["exact_match"],
               "vector_answer": " | ".join(vector_labels), "vector_exact": vector_score["exact_match"]}
        if text_to_sparql_enabled:
            if declined:
                generated = {"answer_labels": [], "valid_query": False, "rejection_reason": "declined", "query": ""}
            else:
                try:
                    generated = run_text_to_sparql(question["question_text"], slot_hints, language_model, store,
                                                   agent.label_index, summary_text, declared)
                except Exception as error:
                    generated = {"answer_labels": [], "valid_query": False, "rejection_reason": str(error)[:200], "query": ""}
            text_score = score_answer(question, generated["answer_labels"], declined)
            results["text_to_sparql"].append(text_score)
            row.update(text_to_sparql_answer=" | ".join(generated["answer_labels"]),
                       text_to_sparql_exact=text_score["exact_match"],
                       text_to_sparql_rejection=generated["rejection_reason"])
        if managed is not None:
            response_text = managed.ask(question["question_text"])
            managed_labels = [] if declined else labels_from_free_text(response_text, answer_class, agent.label_index, slot_iris)
            managed_score = score_answer(question, managed_labels, declined)
            results["managed_graphrag"].append(managed_score)
            row.update(managed_graphrag_answer=" | ".join(managed_labels), managed_graphrag_exact=managed_score["exact_match"])
        per_question_rows.append(row)

    comparison = {"domain": pack.key, "provider": provider, "graph_store_backend": store.backend_name, "arms": {}, "not_run": not_run}
    for arm, scores in results.items():
        if scores:
            comparison["arms"][arm] = aggregate(scores)
    (output / "approach_comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    fieldnames = sorted({k for r in per_question_rows for k in r}, key=lambda k: list(per_question_rows[0]).index(k)
                        if k in per_question_rows[0] else 99)
    with open(output / "per_question_results.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(per_question_rows)

    sensitivity = {"answers_tested": 0, "unmodified_rejected": 0, "fabricated_claim_rejected": 0,
                   "fabricated_mention_rejected": 0, "examples": []}
    for transcript in transcripts.values():
        if transcript["status"] != "answered" or transcript["groundedness"]["verdict"] != "grounded":
            continue
        corrupted = fabricate(transcript, agent.label_index, templates)
        if corrupted is None:
            continue
        slot_iris = [v for v in transcript.get("slot_iris", {}).values() if isinstance(v, str)]
        original = {"answer_text": transcript["answer_text"], "answer_labels": transcript["answer_labels"],
                    "claims": transcript["claims"]}
        sensitivity["answers_tested"] += 1
        if check_groundedness(original, transcript["evidence"], agent.label_index, slot_iris)["verdict"] == "rejected":
            sensitivity["unmodified_rejected"] += 1
        claim_verdict = check_groundedness(corrupted[0], transcript["evidence"], agent.label_index, slot_iris)
        mention_verdict = check_groundedness(corrupted[1], transcript["evidence"], agent.label_index, slot_iris)
        sensitivity["fabricated_claim_rejected"] += claim_verdict["verdict"] == "rejected"
        sensitivity["fabricated_mention_rejected"] += mention_verdict["verdict"] == "rejected"
        if len(sensitivity["examples"]) < 3:
            sensitivity["examples"].append({"question_id": transcript["question_id"],
                                            "fabricated_text": corrupted[0]["answer_text"][-160:],
                                            "checker_findings": {k: claim_verdict[k] for k in
                                                                 ("unsupported_claims", "unsupported_labels",
                                                                  "unsupported_mentions", "unsupported_quotations")}})
    (output / "groundedness_checker_sensitivity.json").write_text(json.dumps(sensitivity, indent=2), encoding="utf-8")

    competency_question_count = len({q["competency_question_id"] for q in questions})
    lines = [f"# Evaluation results: {pack.display_name}", "",
             f"Generated by pipeline_stages/stage_08_compare_grounding_approaches.py (--domain {pack.key}). "
             f"Provider: {provider}. Graph store: {store.backend_name}. Questions: {len(questions)} across "
             f"{competency_question_count} competency questions.", "",
             "## Answer accuracy by approach", "",
             "| Approach | Exact match rate | Mean precision | Mean recall |", "|---|---|---|---|"]
    for arm, aggregates in comparison["arms"].items():
        overall = aggregates["overall"]
        lines.append(f"| {arm} | {overall['exact_match_rate']} | {overall['mean_precision']} | {overall['mean_recall']} |")
    for arm, reason in not_run.items():
        lines.append(f"| {arm} | not run | not run | not run ({reason}) |")
    lines += ["", "## Exact match rate by competency question", "",
              "| Question | " + " | ".join(comparison["arms"]) + " |", "|---|" + "---|" * len(comparison["arms"])]
    for template_id in sorted({q["competency_question_id"] for q in questions}):
        cells = [str(comparison["arms"][arm]["by_competency_question"].get(template_id, {}).get("exact_match_rate", ""))
                 for arm in comparison["arms"]]
        title = templates[template_id].title if template_id in templates else "Questions the graph cannot answer"
        lines.append(f"| {template_id} {title} | " + " | ".join(cells) + " |")
    lines += ["", "## Groundedness checker sensitivity", "",
              f"- Grounded answers tested: {sensitivity['answers_tested']}",
              f"- Unmodified answers wrongly rejected: {sensitivity['unmodified_rejected']}",
              f"- Answers with a fabricated claim rejected: {sensitivity['fabricated_claim_rejected']}",
              f"- Answers with a fabricated entity named only in the text, or a fabricated quoted definition, rejected: "
              f"{sensitivity['fabricated_mention_rejected']}",
              "", "The vector retrieval reader in the deterministic configuration recognizes entity names with the graph's "
              "label dictionary, which a plain document index would not have, so its figures are an upper bound for "
              "extractive reading over this corpus.", ""]
    report = "\n".join(lines)
    (output / "evaluation_report.md").write_text(report, encoding="utf-8")
    (paths.generated_reports_folder / "evaluation_results.md").write_text(report, encoding="utf-8")
    sensitivity_summary = {k: v for k, v in sensitivity.items() if k != "examples"}
    (output / "evaluation_summary.json").write_text(json.dumps(
        {"domain": pack.key, "questions": len(questions), "competency_questions": competency_question_count,
         "arms": {arm: a["overall"] for arm, a in comparison["arms"].items()}, "not_run": not_run,
         "checker_sensitivity": sensitivity_summary}, indent=2), encoding="utf-8")

    print(f"Stage 8 complete ({pack.key}): grounding approaches compared")
    for arm, aggregates in comparison["arms"].items():
        overall = aggregates["overall"]
        print(f"  {arm:26s} exact {overall['exact_match_rate']}  precision {overall['mean_precision']}  recall {overall['mean_recall']}")
    for arm, reason in not_run.items():
        print(f"  {arm:26s} not run: {reason}")
    print(f"  checker sensitivity       tested {sensitivity['answers_tested']}, false rejections "
          f"{sensitivity['unmodified_rejected']}, fabricated claims caught {sensitivity['fabricated_claim_rejected']}, "
          f"fabricated mentions caught {sensitivity['fabricated_mention_rejected']}")


if __name__ == "__main__":
    main()
