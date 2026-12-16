"""
evaluation_scoring.py

Scores answers against the gold answers in input_data/evaluation/competency_question_set.json.

Per question
    exact_match   the normalized answer set equals the normalized gold set, and the system
                  declined exactly when the gold says it should
    precision     share of returned answers that are in the gold set (1.0 when nothing returned
                  and nothing expected)
    recall        share of gold answers returned (1.0 when the gold set is empty)
Normalization is whitespace collapse and case folding, so definition texts compare fairly.

EXPECTED INPUTS
    question dict, answer label list, declined flag.

EXPECTED OUTPUTS
    per question score dicts and aggregates by competency question and overall.

HOW TO RUN
    Used by stages 7 and 8.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from collections import defaultdict


def _norm(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def score_answer(question: dict, answer_labels: list[str], declined: bool) -> dict:
    gold = {_norm(g) for g in question["gold_answers"]}
    returned = {_norm(a) for a in answer_labels}
    if question["expected_refusal"]:
        correct = declined
        return {"question_id": question["question_id"], "competency_question_id": question["competency_question_id"],
                "exact_match": correct, "precision": 1.0 if correct else 0.0, "recall": 1.0 if correct else 0.0,
                "declined": declined}
    if declined:
        return {"question_id": question["question_id"], "competency_question_id": question["competency_question_id"],
                "exact_match": False, "precision": 0.0, "recall": 0.0, "declined": True}
    overlap = len(gold & returned)
    precision = overlap / len(returned) if returned else (1.0 if not gold else 0.0)
    recall = overlap / len(gold) if gold else (1.0 if not returned else 1.0)
    return {"question_id": question["question_id"], "competency_question_id": question["competency_question_id"],
            "exact_match": gold == returned, "precision": round(precision, 4), "recall": round(recall, 4),
            "declined": False}


def aggregate(scores: list[dict]) -> dict:
    by_question = defaultdict(list)
    for score in scores:
        by_question[score["competency_question_id"]].append(score)

    def summarize(items):
        if not items:
            return {"questions": 0}
        return {"questions": len(items),
                "exact_match_rate": round(sum(s["exact_match"] for s in items) / len(items), 4),
                "mean_precision": round(sum(s["precision"] for s in items) / len(items), 4),
                "mean_recall": round(sum(s["recall"] for s in items) / len(items), 4)}
    return {"overall": summarize(scores), "by_competency_question": {k: summarize(v) for k, v in sorted(by_question.items())}}
