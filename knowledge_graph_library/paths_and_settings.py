"""
paths_and_settings.py

Resolves every repository path from the repository root and loads
configuration/pipeline_settings.yaml with environment variable overrides.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml
    Optional environment variables named in that file (OKGA_*).

EXPECTED OUTPUTS
    RepositoryPaths object and a settings dictionary. Creates output folders on demand.

HOW TO RUN
    Imported by the stage scripts. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from pathlib import Path

import yaml

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

ENVIRONMENT_OVERRIDES = {
    "OKGA_LANGUAGE_MODEL_PROVIDER": ("language_model_provider",),
    "OKGA_GRAPH_STORE_BACKEND": ("graph_store_backend",),
    "OKGA_CONFLUENCE_SOURCE": ("confluence_source",),
    "OKGA_OLLAMA_BASE_URL": ("ollama", "base_url"),
    "OKGA_OLLAMA_MODEL_NAME": ("ollama", "model_name"),
    "OKGA_BEDROCK_REGION": ("bedrock", "region_name"),
    "OKGA_BEDROCK_MODEL_ID": ("bedrock", "model_id"),
    "OKGA_BEDROCK_KNOWLEDGE_BASE_ID": ("bedrock", "knowledge_base_id"),
    "OKGA_NEPTUNE_ENDPOINT": ("neptune", "endpoint"),
    "OKGA_NEPTUNE_REGION": ("neptune", "region_name"),
    "OKGA_NEPTUNE_BULK_LOAD_S3_URI": ("neptune", "bulk_load_s3_uri"),
    "OKGA_NEPTUNE_LOADER_ROLE_ARN": ("neptune", "bulk_load_iam_role_arn"),
    "OKGA_CONFLUENCE_BASE_URL": ("confluence_live", "base_url"),
    "OKGA_CONFLUENCE_SPACE_KEY": ("confluence_live", "space_key"),
}


@dataclass(frozen=True)
class RepositoryPaths:
    root: Path = REPOSITORY_ROOT

    @property
    def configuration_file(self) -> Path:
        return self.root / "configuration" / "pipeline_settings.yaml"

    @property
    def ontology_folder(self) -> Path:
        return self.root / "ontology"

    @property
    def core_ontology_file(self) -> Path:
        return self.ontology_folder / "core_enterprise_metadata_ontology.ttl"

    @property
    def pharma_ontology_file(self) -> Path:
        return self.ontology_folder / "pharma_research_and_development_module.ttl"

    @property
    def shapes_folder(self) -> Path:
        return self.ontology_folder / "shacl_shapes"

    @property
    def mappings_folder(self) -> Path:
        return self.root / "mappings"

    @property
    def input_data(self) -> Path:
        return self.root / "input_data"

    @property
    def source_exports(self) -> Path:
        return self.input_data / "source_exports"

    @property
    def snowflake_exports(self) -> Path:
        return self.source_exports / "snowflake"

    @property
    def idmc_exports(self) -> Path:
        return self.source_exports / "idmc"

    @property
    def confluence_synthetic_exports(self) -> Path:
        return self.source_exports / "confluence"

    @property
    def confluence_live_exports(self) -> Path:
        return self.source_exports / "confluence_live"

    @property
    def ctms_reference_exports(self) -> Path:
        return self.source_exports / "ctms_reference"

    @property
    def steward_inputs(self) -> Path:
        return self.input_data / "steward_inputs"

    @property
    def evaluation_inputs(self) -> Path:
        return self.input_data / "evaluation"

    @property
    def generated_outputs(self) -> Path:
        return self.root / "generated_outputs"

    def output_folder(self, name: str) -> Path:
        folder = self.generated_outputs / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder


def _set_nested(settings: dict, key_path: tuple, value: str) -> None:
    cursor = settings
    for key in key_path[:-1]:
        cursor = cursor.setdefault(key, {})
    cursor[key_path[-1]] = value


def load_pipeline_settings(paths: RepositoryPaths | None = None) -> dict:
    paths = paths or RepositoryPaths()
    with open(paths.configuration_file, "r", encoding="utf-8") as handle:
        settings = yaml.safe_load(handle)
    settings = copy.deepcopy(settings)
    for variable, key_path in ENVIRONMENT_OVERRIDES.items():
        value = os.environ.get(variable)
        if value:
            _set_nested(settings, key_path, value)
    return settings


def confluence_export_folder(paths: RepositoryPaths, settings: dict) -> Path:
    if settings.get("confluence_source") == "live":
        return paths.confluence_live_exports
    return paths.confluence_synthetic_exports
