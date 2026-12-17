"""
ask_the_knowledge_graph.py

Command line interface to the grounded answer agent. Prints the answer, the routing
decision, the linked entities, the groundedness verdict and the evidence quads with their
source systems. Uses the provider and graph store set in configuration/pipeline_settings.yaml
(environment overrides apply), so the same question can be put to the offline stand-in,
a local Ollama model or Bedrock, against Oxigraph or Neptune.

EXPECTED INPUTS
    A loaded graph store for the domain (run stages 1 to 6 first for the local store).
    The question as the command line argument, and optionally --domain pharma | insurance | lending.

EXPECTED OUTPUTS
    Text on standard output. With --json, the full transcript as JSON.

HOW TO RUN
    From the repository home:
        python agent_interface/ask_the_knowledge_graph.py "Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes?"
        python agent_interface/ask_the_knowledge_graph.py --domain insurance "How do our sources define Loss Ratio?"
        python agent_interface/ask_the_knowledge_graph.py --json "What is the definition of Enrolled Subject?"

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.graph_store_adapters import open_graph_store
from knowledge_graph_library.grounded_answer_agent import GroundedAnswerAgent
from knowledge_graph_library.language_model_adapters import open_language_model
from knowledge_graph_library.paths_and_settings import open_domain_run


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the grounded knowledge graph agent a question")
    parser.add_argument("question")
    parser.add_argument("--json", action="store_true", help="print the full transcript as JSON")
    parser.add_argument("--domain", help="pharma, insurance or lending (default: the domain in the settings)")
    arguments = parser.parse_args()
    paths, settings, pack = open_domain_run(["--domain", arguments.domain] if arguments.domain else [])
    store = open_graph_store(settings, paths.generated_outputs / "stage_06_graph_store" / "oxigraph_store")
    agent = GroundedAnswerAgent(store, open_language_model(settings, pack), pack,
                                int(settings["agent"]["maximum_evidence_quads"]))
    transcript = agent.answer(arguments.question)
    if arguments.json:
        print(json.dumps(transcript, indent=2))
        return
    print(f"Answer: {transcript['answer_text']}")
    print(f"Domain: {pack.key}   status: {transcript['status']}   template: {transcript.get('template_id', 'none')}   "
          f"provider: {transcript['provider']}   store: {store.backend_name}")
    if transcript.get("slots"):
        print(f"Linked: {transcript['slots']}")
    print(f"Groundedness: {transcript['groundedness']['verdict']}")
    for quad in transcript["evidence"][:15]:
        print(f"  {quad['id']:4s} {quad['subject_label'][:45]:45s} {quad['predicate'].rsplit('#', 1)[-1]:24s} "
              f"{quad['object_label'][:55]:55s} [{quad['graph_source_system'] or quad['graph'].rsplit('/', 1)[-1]}]")
    if len(transcript["evidence"]) > 15:
        print(f"  ... {len(transcript['evidence']) - 15} more evidence quads (use --json)")


if __name__ == "__main__":
    main()
