"""
test_cloud_infrastructure_synth.py

Synthesizes the CDK stack without deploying it and checks that the Neptune cluster, the
AgentCore gateway, gateway target and harness, and the Lambda are present, and that the
Neptune cluster uses IAM authentication, and that the domain chosen for the deployment
reaches the Lambda tool as OKGA_DOMAIN.

EXPECTED INPUTS
    aws-cdk-lib installed. Node.js on the path (the CDK Python library runs on it).

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("aws_cdk")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aws_infrastructure"))


def test_stack_synthesizes(tmp_path, monkeypatch):
    monkeypatch.setenv("OKGA_SKIP_LAMBDA_DEPENDENCIES", "1")
    monkeypatch.setenv("OKGA_DOMAIN", "insurance")
    import cdk_app
    assembly = cdk_app.build_app(str(tmp_path)).synth()
    template = assembly.get_stack_by_name("OntologyKnowledgeGraphAgentsStack").template
    types = {resource["Type"] for resource in template["Resources"].values()}
    for expected in ("AWS::Neptune::DBCluster", "AWS::Neptune::DBInstance", "AWS::Lambda::Function",
                     "AWS::BedrockAgentCore::Gateway", "AWS::BedrockAgentCore::GatewayTarget",
                     "AWS::BedrockAgentCore::Harness", "AWS::S3::Bucket"):
        assert expected in types
    cluster = next(r for r in template["Resources"].values() if r["Type"] == "AWS::Neptune::DBCluster")
    assert cluster["Properties"]["IamAuthEnabled"] is True
    function = next(r for r in template["Resources"].values() if r["Type"] == "AWS::Lambda::Function"
                    and "OKGA_DOMAIN" in r["Properties"].get("Environment", {}).get("Variables", {}))
    assert function["Properties"]["Environment"]["Variables"]["OKGA_DOMAIN"] == "insurance"
