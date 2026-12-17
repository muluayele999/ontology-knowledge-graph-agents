"""
deterministic_question_classifier.py

Rule based routing of a question to one competency template. Used by the deterministic
stand-in provider, and as the fallback when a language model returns a template id that
does not exist. Patterns are checked in a fixed order and the first match wins. A question
that matches no pattern is declined.

The domain neutral rules (CQ01 to CQ06, CQ08 and CQ10) live here. Each domain pack builds
its full ordered rule list from these and its own rules, and passes that list in.

EXPECTED INPUTS
    Question text and the active domain pack's ordered routing rules.

EXPECTED OUTPUTS
    A template id such as "CQ03", or None.

HOW TO RUN
    Imported by the domain packs, language_model_adapters.py and the agent.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import re

RULE_CONFLICTING_TERMS = ("CQ10", r"\b(conflict\w*|inconsistent\w*|disagree\w*)\b")
RULE_PERSONAL_DATA = ("CQ05", r"\b(personal data|pii|personally identifiable|sensitive data)\b")
RULE_QUALITY_RULES = ("CQ08", r"\b(quality rules?|data quality|validation rules?)\b")
RULE_IMPACT = ("CQ03", r"\b(affected|impacted|impact|downstream)\b")
RULE_UPSTREAM = ("CQ02", r"\b(upstream|feeds? into|feed into|sources? of|lineage of)\b")
RULE_STEWARD = ("CQ01", r"\b(steward\w*|owner|owns)\b")
RULE_DEFINITION = ("CQ04", r"\b(defin\w*|what does .+ mean|meaning of)\b")
RULE_PHYSICAL_COLUMNS = ("CQ06", r"\b(physical columns?|implement\w*|where is .+ stored)\b")
RULE_DATA_PRODUCT_COVERAGE_PATTERN = r"\b(data products?)\b.*\b(cover|contain|carry|hold)\w*\b"

GENERIC_ROUTING_RULES = [RULE_CONFLICTING_TERMS, RULE_PERSONAL_DATA, RULE_QUALITY_RULES, RULE_IMPACT,
                         RULE_UPSTREAM, RULE_STEWARD, RULE_DEFINITION, RULE_PHYSICAL_COLUMNS]


def classify_question_by_rules(question: str, routing_rules: list) -> str | None:
    text = question.casefold()
    for template_id, pattern in routing_rules:
        if re.search(pattern, text):
            return template_id
    return None
