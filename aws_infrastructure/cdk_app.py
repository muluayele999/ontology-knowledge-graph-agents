"""
cdk_app.py

AWS CDK application entry point. Builds the Lambda package folder (the knowledge graph
library, the gateway tool handler and its two pure Python dependencies, rdflib and
requests) and synthesizes KnowledgeGraphInfrastructureStack.

The package is built with pip into aws_infrastructure/build/lambda_package, so Docker is
not needed for bundling. Set OKGA_SKIP_LAMBDA_DEPENDENCIES=1 to skip the pip step, which
the synth test uses.

EXPECTED INPUTS
    knowledge_graph_library/, aws_infrastructure/grounded_agent_lambda/
    AWS account and region from the CDK environment (CDK_DEFAULT_ACCOUNT, CDK_DEFAULT_REGION)
    The domain to serve: CDK context domain (cdk deploy -c domain=insurance) or OKGA_DOMAIN;
    pharma when neither is set

EXPECTED OUTPUTS
    aws_infrastructure/build/lambda_package/ and a synthesized cloud assembly in aws_infrastructure/cdk.out

HOW TO RUN
    Through the CDK command line from the aws_infrastructure folder, as written in
    docs/run_and_deploy_guide.md. cdk.json points the CDK at this file.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

INFRASTRUCTURE_FOLDER = Path(__file__).resolve().parent
REPOSITORY_ROOT = INFRASTRUCTURE_FOLDER.parent
sys.path.insert(0, str(INFRASTRUCTURE_FOLDER))
sys.path.insert(0, str(REPOSITORY_ROOT))

import aws_cdk as cdk

from knowledge_graph_infrastructure_stack import KnowledgeGraphInfrastructureStack
from knowledge_graph_library.domain_packs import load_domain_pack

LAMBDA_DEPENDENCIES = ["rdflib==7.6.0", "requests==2.34.2"]


def prepare_lambda_package(build_folder: Path, install_dependencies: bool) -> Path:
    if build_folder.exists():
        shutil.rmtree(build_folder)
    build_folder.mkdir(parents=True)
    shutil.copytree(REPOSITORY_ROOT / "knowledge_graph_library", build_folder / "knowledge_graph_library",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(INFRASTRUCTURE_FOLDER / "grounded_agent_lambda" / "knowledge_graph_tool_handler.py", build_folder)
    if install_dependencies:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--target", str(build_folder),
                        "--platform", "manylinux2014_x86_64", "--python-version", "3.12", "--only-binary=:all:",
                        "--implementation", "cp"] + LAMBDA_DEPENDENCIES, check=True)
    return build_folder


def build_app(output_folder: str | None = None) -> cdk.App:
    app = cdk.App(outdir=output_folder) if output_folder else cdk.App()
    package = prepare_lambda_package(INFRASTRUCTURE_FOLDER / "build" / "lambda_package",
                                     os.environ.get("OKGA_SKIP_LAMBDA_DEPENDENCIES") != "1")
    pack = load_domain_pack(app.node.try_get_context("domain") or os.environ.get("OKGA_DOMAIN", "pharma"))
    KnowledgeGraphInfrastructureStack(
        app, "OntologyKnowledgeGraphAgentsStack", lambda_package_folder=package,
        tool_schema_file=INFRASTRUCTURE_FOLDER / "agentcore_gateway_tool_schema.json",
        domain_key=pack.key, domain_scope_sentence=pack.agent_scope_sentence,
        env=cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=os.environ.get("CDK_DEFAULT_REGION")))
    return app


if __name__ == "__main__":
    build_app().synth()
