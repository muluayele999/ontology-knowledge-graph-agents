"""
paths_and_settings.py

Resolves every repository path from the repository root and loads
configuration/pipeline_settings.yaml with environment variable overrides.

Code, ontology, shapes and mappings live once in the repository. Everything a run writes
or reads as data lives in a per domain workspace, domain_runs/<domain>/, which holds that
domain's input_data/ and generated_outputs/. Mapping specifications name their source
files relative to the workspace, so the same YAML runs unchanged for any workspace.

EXPECTED INPUTS
    configuration/pipeline_settings.yaml
    Optional environment variables named in that file (OKGA_*).
    Optional --domain argument on the command line of a stage script.

EXPECTED OUTPUTS
    RepositoryPaths object, a settings dictionary and the active DomainPack. Creates output
    folders on demand.

HOW TO RUN
    Imported by the stage scripts. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import argparse
import copy
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

ENVIRONMENT_OVERRIDES = {
    "OKGA_DOMAIN": ("domain",),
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
    domain_key: str = "pharma"

    @property
    def configuration_file(self) -> Path:
        return self.root / "configuration" / "pipeline_settings.yaml"

    @property
    def ontology_folder(self) -> Path:
        return self.root / "ontology"

    @property
    def core_ontology_file(self) -> Path:
        return self.ontology_folder / "core_enterprise_metadata_ontology.ttl"

    def domain_ontology_file(self, pack) -> Path:
        return self.ontology_folder / "domain_modules" / pack.ontology_module_file

    @property
    def core_shapes_file(self) -> Path:
        return self.ontology_folder / "shacl_shapes" / "enterprise_metadata_shapes.ttl"

    def domain_shapes_file(self, pack) -> Path:
        return self.ontology_folder / "shacl_shapes" / "domain_modules" / pack.shapes_file

    def domain_mappings_folder(self, pack) -> Path:
        return self.root / "mappings" / pack.mapping_folder

    @property
    def workspace(self) -> Path:
        return self.root / "domain_runs" / self.domain_key

    @property
    def input_data(self) -> Path:
        return self.workspace / "input_data"

    @property
    def source_exports(self) -> Path:
        return self.input_data / "source_exports"

    def warehouse_exports(self, platform) -> Path:
        return self.source_exports / platform.export_folder_name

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

    def reference_exports(self, pack) -> Path:
        return self.source_exports / pack.reference_folder_name

    @property
    def steward_inputs(self) -> Path:
        return self.input_data / "steward_inputs"

    @property
    def evaluation_inputs(self) -> Path:
        return self.input_data / "evaluation"

    @property
    def generated_outputs(self) -> Path:
        return self.workspace / "generated_outputs"

    @property
    def generated_reports_folder(self) -> Path:
        folder = self.root / "docs" / "generated_results" / self.domain_key
        folder.mkdir(parents=True, exist_ok=True)
        return folder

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


def domain_key_for_run(settings: dict, argv: list[str] | None = None) -> str:
    """The --domain argument wins, then OKGA_DOMAIN (already applied to settings), then the settings file."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--domain")
    known, _ = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    return known.domain or settings.get("domain") or "pharma"


def open_domain_run(argv: list[str] | None = None):
    """Paths, settings and domain pack for one stage run."""
    from knowledge_graph_library.domain_packs import load_domain_pack
    settings = load_pipeline_settings(RepositoryPaths())
    domain_key = domain_key_for_run(settings, argv)
    pack = load_domain_pack(domain_key)
    settings["domain"] = domain_key
    return RepositoryPaths(domain_key=domain_key), settings, pack


def confluence_export_folder(paths: RepositoryPaths, settings: dict) -> Path:
    if settings.get("confluence_source") == "live":
        return paths.confluence_live_exports
    return paths.confluence_synthetic_exports
