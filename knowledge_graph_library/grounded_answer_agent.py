"""
grounded_answer_agent.py

The question answering agent. For each question it:
    1. routes the question to one competency template (language model or rules)
    2. links slot mentions to graph IRIs through the graph label index
    3. runs the template SPARQL and collects the evidence bundle
    4. writes the answer: the deterministic renderer always produces one; when a language
       model is configured it writes its own from the evidence bundle
    5. runs the groundedness checker on the answer it intends to return. A language model
       answer that fails is discarded and the deterministic rendering is returned instead,
       with the rejection recorded in the transcript.
Questions that no template answers, or whose entities cannot be linked, are declined with
a reason. The agent never answers from model knowledge.

EXPECTED INPUTS
    GraphStore with the full graph loaded (stage 6), settings, LanguageModel.

EXPECTED OUTPUTS
    Transcript dict per question: template, slots, evidence, answer, groundedness verdict.

HOW TO RUN
    Used by stage 7, stage 8, agent_interface/ask_the_knowledge_graph.py and the Lambda handler.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

from knowledge_graph_library.competency_query_templates import CompetencyTemplate, competency_templates_for
from knowledge_graph_library.deterministic_question_classifier import classify_question_by_rules
from knowledge_graph_library.evidence_bundle import (build_evidence, evidence_for_language_model,
                                                     source_systems_by_graph)
from knowledge_graph_library.graph_label_index import GraphLabelIndex
from knowledge_graph_library.groundedness_checker import check_groundedness
from knowledge_graph_library.namespaces import expand_prefixed_name

GENERIC_ANSWER_PHRASES = {
    "CQ01": ("Steward of {target}: {answers}.", "The knowledge graph records no steward for {target}."),
    "CQ02": ("Tables upstream of {target}: {answers}.", "No upstream tables are recorded for {target}."),
    "CQ03": ("Data products affected by a change to {target}: {answers}.", "No data product sits downstream of {target}."),
    "CQ05": ("Personal data columns exposed by {target}: {answers}.", "No column of {target} carries the personal data tag."),
    "CQ06": ("Columns implementing {target}: {answers}.", "No physical column is linked to {target}."),
    "CQ08": ("Data quality rules on {target}: {answers}.", "No data quality rule is attached to a column of {target}."),
    "CQ10": ("Terms with conflicting current definitions: {answers}.", "No term has conflicting current definitions."),
}


def template_catalog(pack) -> list[dict]:
    return [{"template_id": t.template_id, "title": t.title, "slots": t.slot_classes}
            for t in competency_templates_for(pack).values()]


def _value(binding: dict | None) -> str:
    return "" if binding is None else binding["value"]


def _normalize(text: str) -> str:
    return " ".join(text.split()).casefold()


class GroundedAnswerAgent:
    def __init__(self, store, language_model, pack, maximum_evidence_quads: int = 400):
        self.store = store
        self.language_model = language_model
        self.pack = pack
        self.templates = competency_templates_for(pack)
        self.answer_phrases = dict(GENERIC_ANSWER_PHRASES, **pack.domain_answer_phrases)
        self.maximum_evidence_quads = maximum_evidence_quads
        self.label_index = GraphLabelIndex(store)
        self.graph_sources = source_systems_by_graph(store)

    # ---------- routing and linking ----------
    def route(self, question: str) -> dict:
        routing = {"router": self.language_model.provider_name}
        try:
            decision = self.language_model.classify_question(question, template_catalog(self.pack))
        except Exception as error:  # a provider outage falls back to rules and is recorded
            decision = {"template_id": classify_question_by_rules(question, self.pack.routing_rules), "slot_mentions": {}}
            routing["router"] = "rules_after_provider_error"
            routing["provider_error"] = str(error)[:300]
        template_id = decision.get("template_id")
        if template_id is not None and template_id not in self.templates:
            routing["rejected_template_id"] = template_id
            template_id = classify_question_by_rules(question, self.pack.routing_rules)
            routing["router"] = "rules_after_invalid_template"
        routing["template_id"] = template_id
        routing["slot_mentions"] = decision.get("slot_mentions", {})
        return routing

    def link_slots(self, template: CompetencyTemplate, question: str, slot_mentions: dict) -> tuple[dict, dict, str]:
        slot_values, slot_labels = {}, {}
        for slot, classes in template.slot_classes.items():
            if classes == ["xsd:integer"]:
                number = self.pack.number_slot.extract(slot_mentions.get(slot, "") or question)
                if number is None:
                    return {}, {}, f"no {slot} number found in the question"
                slot_values[slot], slot_labels[slot] = number, str(number)
                continue
            candidates = []
            if slot_mentions.get(slot):
                candidates = self.label_index.link_mentions(slot_mentions[slot], classes)
            candidates = candidates or self.label_index.link_mentions(question, classes)
            if not candidates:
                return {}, {}, f"no graph entity of type {' or '.join(classes)} found for slot {slot}"
            slot_values[slot] = candidates[0]["iri"]
            slot_labels[slot] = self.label_index.label_of(candidates[0]["iri"])
        return slot_values, slot_labels, ""

    # ---------- deterministic answer rendering ----------
    def render_answer(self, template: CompetencyTemplate, rows: list[dict], evidence: list[dict],
                      slot_labels: dict) -> dict:
        labels, seen = [], set()
        for row in rows:
            label = _value(row.get("answerLabel"))
            key = _normalize(label) if template.answer_class == "literal" else label
            if label and key not in seen:
                seen.add(key)
                labels.append(label)
        claims, claim_keys = [], set()
        for row in rows:
            for subject, predicate, obj in template.claims:
                subject_value = _value(row.get(subject[1:])) if subject.startswith("?") else expand_prefixed_name(subject)
                object_value = _value(row.get(obj[1:])) if obj.startswith("?") else expand_prefixed_name(obj)
                if not subject_value or not object_value:
                    continue
                key = (subject_value, predicate, object_value)
                if key in claim_keys:
                    continue
                claim_keys.add(key)
                cited = [q["id"] for q in evidence if q["subject"] == subject_value and q["object"] == object_value
                         and q["predicate"] == expand_prefixed_name(predicate)] if "/" not in predicate and predicate[-1] not in "+*" else []
                claims.append({"subject": subject_value, "predicate": predicate, "object": object_value,
                               "evidence_ids": cited})
        number_slots = {k for k, v in template.slot_classes.items() if v == ["xsd:integer"]}
        target = "; ".join(v for k, v in slot_labels.items() if k not in number_slots)
        if template.template_id == "CQ04":
            text = self._render_definitions(rows, target)
        else:
            found, empty = self.answer_phrases[template.template_id]
            text = (found if labels else empty).format(target=target, answers="; ".join(sorted(labels)),
                                                       **{k: slot_labels.get(k, "") for k in number_slots})
        return {"answer_text": text, "answer_labels": sorted(labels), "claims": claims}

    def _render_definitions(self, rows: list[dict], target: str) -> str:
        sources_by_definition = {}
        for row in rows:
            text = _value(row.get("answer"))
            page = _value(row.get("page"))
            source = (self.label_index.label_of(page) if page
                      else f"{self.graph_sources.get(_value(row.get('g3')), 'source')} catalog export")
            sources_by_definition.setdefault(text, set()).add(source)
        if not sources_by_definition:
            return f"No current definition of {target} is recorded."
        parts = [f'"{text}" (stated in {", ".join(sorted(sources))})'
                 for text, sources in sorted(sources_by_definition.items())]
        lead = (f"{target} has {len(parts)} distinct current definitions" if len(parts) > 1
                else f"Current definition of {target}")
        return lead + ": " + " and ".join(parts) + "."

    # ---------- main entry ----------
    def answer(self, question: str) -> dict:
        routing = self.route(question)
        transcript = {"question": question, "provider": self.language_model.provider_name, "routing": routing}
        template_id = routing["template_id"]
        if template_id is None:
            transcript.update(status="declined", answer_text=(
                "I cannot answer this from the knowledge graph. No competency query covers this question."),
                answer_labels=[], claims=[], evidence=[], groundedness={"verdict": "not_applicable"})
            return transcript
        template = self.templates[template_id]
        slot_values, slot_labels, problem = self.link_slots(template, question, routing["slot_mentions"])
        if problem:
            transcript.update(status="declined", answer_text=f"I cannot answer this from the knowledge graph: {problem}.",
                              answer_labels=[], claims=[], evidence=[], groundedness={"verdict": "not_applicable"})
            return transcript
        bundle = build_evidence(template, slot_values, self.store, self.label_index, self.graph_sources,
                                self.maximum_evidence_quads)
        slot_iris = [v for v in slot_values.values() if isinstance(v, str)]
        rendered = self.render_answer(template, bundle["rows"], bundle["evidence"], slot_labels)
        final, language_model_review = rendered, None
        if self.language_model.provider_name != "deterministic":
            try:
                drafted = self.language_model.write_grounded_answer(
                    question, {"evidence": evidence_for_language_model(bundle["evidence"]), "slots": slot_labels})
            except Exception as error:
                drafted, language_model_review = None, {"verdict": "provider_error", "detail": str(error)[:300]}
            if drafted:
                language_model_review = check_groundedness(drafted, bundle["evidence"], self.label_index, slot_iris)
                if language_model_review["verdict"] == "grounded":
                    final = drafted
        groundedness = check_groundedness(final, bundle["evidence"], self.label_index, slot_iris)
        transcript.update(status="answered", template_id=template_id, slots=slot_labels,
                          slot_iris={k: v for k, v in slot_values.items()},
                          answer_text=final["answer_text"], answer_labels=final["answer_labels"],
                          claims=final["claims"], evidence=bundle["evidence"], groundedness=groundedness,
                          language_model_answer_review=language_model_review,
                          answer_source="language_model" if final is not rendered else "deterministic_renderer")
        return transcript
