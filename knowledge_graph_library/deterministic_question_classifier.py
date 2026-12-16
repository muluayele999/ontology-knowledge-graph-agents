"""
deterministic_question_classifier.py

Rule based routing of a question to one competency template. Used by the deterministic
stand-in provider, and as the fallback when a language model returns a template id that
does not exist. Patterns are checked in a fixed order and the first match wins. A question
that matches no pattern is declined.

EXPECTED INPUTS
    Question text.

EXPECTED OUTPUTS
    A template id such as "CQ03", or None.

HOW TO RUN
    Imported by language_model_adapters.py and the agent.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re

ROUTING_RULES = [
    ("CQ10", r"\b(conflict\w*|inconsistent\w*|disagree\w*)\b"),
    ("CQ05", r"\b(personal data|pii|personally identifiable|sensitive data)\b"),
    ("CQ08", r"\b(quality rules?|data quality|validation rules?)\b"),
    ("CQ03", r"\b(affected|impacted|impact|downstream)\b"),
    ("CQ02", r"\b(upstream|feeds? into|feed into|sources? of|lineage of)\b"),
    ("CQ01", r"\b(steward\w*|owner|owns)\b"),
    ("CQ04", r"\b(defin\w*|what does .+ mean|meaning of)\b"),
    ("CQ06", r"\b(physical columns?|implement\w*|where is .+ stored)\b"),
    ("CQ07", r"\bphase\s+(\d|i{1,3}|iv)\b.*\b(stud(y|ies)|trials?)\b|\b(stud(y|ies)|trials?)\b.*\bphase\s+(\d|i{1,3}|iv)\b"),
    ("CQ09", r"\b(data products?)\b.*\b(cover|contain|carry|hold)\w*\b"),
]

PHASE_PATTERN = re.compile(r"\bphase\s+(\d|iv|iii|ii|i)\b", re.IGNORECASE)
ROMAN_PHASES = {"i": 1, "ii": 2, "iii": 3, "iv": 4}


def classify_question_by_rules(question: str) -> str | None:
    text = question.casefold()
    for template_id, pattern in ROUTING_RULES:
        if re.search(pattern, text):
            return template_id
    return None


def extract_phase_number(question: str) -> int | None:
    match = PHASE_PATTERN.search(question)
    if not match:
        return None
    token = match.group(1).casefold()
    return int(token) if token.isdigit() else ROMAN_PHASES[token]
