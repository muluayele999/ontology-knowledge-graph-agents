"""
Domain pack registry.

Maps a domain key to its pack module and works out which domain a run is for: the
--domain command line argument first, then the OKGA_DOMAIN environment variable, then
the domain value in configuration/pipeline_settings.yaml.

EXPECTED INPUTS
    A domain key: pharma, insurance or lending.

EXPECTED OUTPUTS
    DomainPack instances through load_domain_pack().

HOW TO RUN
    Imported by the stage scripts, the agent interface and the Lambda handler.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import importlib

DOMAIN_PACK_MODULES = {
    "pharma": "knowledge_graph_library.domain_packs.pharma_research_and_development",
    "insurance": "knowledge_graph_library.domain_packs.insurance_policy_claims_and_dental_benefits",
    "lending": "knowledge_graph_library.domain_packs.consumer_and_commercial_lending",
}
DOMAIN_KEYS = list(DOMAIN_PACK_MODULES)


def load_domain_pack(domain_key: str):
    if domain_key not in DOMAIN_PACK_MODULES:
        raise ValueError(f"Unknown domain {domain_key!r}. Choose one of {', '.join(DOMAIN_KEYS)}.")
    return importlib.import_module(DOMAIN_PACK_MODULES[domain_key]).DOMAIN_PACK
