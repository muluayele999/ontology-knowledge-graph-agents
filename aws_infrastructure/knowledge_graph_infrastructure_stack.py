"""
knowledge_graph_infrastructure_stack.py

AWS CDK stack for the AWS deployment of OntologyKnowledgeGraphAgents.

Resources
    VPC with two private isolated subnets and an S3 gateway endpoint (no NAT gateway)
    Amazon Neptune Database cluster with IAM authentication and one instance
    Neptune bulk loader role, associated with the cluster, reading the load bucket
    S3 bucket for N-Quads bulk loads and for Knowledge Base source documents
    Lambda function in the VPC that serves the grounded agent and starts bulk loads
    Amazon Bedrock AgentCore Gateway (MCP, IAM inbound auth) with that Lambda as a tool target
    Amazon Bedrock AgentCore managed agent harness that uses a Bedrock model and the gateway tool

Amazon Bedrock Agents (now Agents Classic) closed to new customers on July 30, 2026 and is
in maintenance mode, so the agent tier is built on AgentCore. See ADR-007.

Not created here
    The Bedrock Knowledge Base with Neptune Analytics GraphRAG used by the managed GraphRAG
    comparison arm. It is created in the console or CLI from the documents this stack's
    bucket holds (see docs/run_and_deploy_guide.md), because its graph build cannot be
    configured and it is a comparison arm, not part of the serving path.

EXPECTED INPUTS
    CDK context in aws_infrastructure/cdk.json: foundation_model_id (a cross Region inference
    profile id such as us.anthropic.claude-haiku-4-5-20251001-v1:0, or a model id with
    on demand access in the Region), neptune_instance_class.
    A Lambda package folder built by cdk_app.py.
    aws_infrastructure/agentcore_gateway_tool_schema.json

EXPECTED OUTPUTS
    CloudFormation stack OntologyKnowledgeGraphAgentsStack with outputs for the Neptune
    endpoint, loader role ARN, bucket name, Lambda name, gateway URL and harness ARN.

HOW TO RUN
    From the repository home, through cdk_app.py (see docs/run_and_deploy_guide.md).

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import json
from pathlib import Path

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_neptune as neptune
from aws_cdk import aws_s3 as s3
from constructs import Construct

def agent_instruction(domain_scope_sentence: str) -> str:
    return ("You answer questions about the company's data assets: data products and their stewards, table lineage, "
            "the impact of changing a table, business glossary definitions, personal data columns, data quality rules, "
            f"and {domain_scope_sentence}. Always call the answer_from_knowledge_graph tool with the "
            "user's question. Reply using only the answer_text and evidence it returns, and name the source of each fact. "
            "If the status is declined, say that the knowledge graph does not hold the answer. Never add facts of your own.")


class KnowledgeGraphInfrastructureStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, lambda_package_folder: Path, tool_schema_file: Path,
                 domain_key: str = "pharma", domain_scope_sentence: str = "", **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        foundation_model_id = self.node.try_get_context("foundation_model_id") or "us.anthropic.claude-haiku-4-5-20251001-v1:0"
        base_model_id = foundation_model_id.split(".", 1)[1] if foundation_model_id.split(".", 1)[0] in (
            "us", "eu", "apac", "jp", "au", "global") else foundation_model_id
        instance_class = self.node.try_get_context("neptune_instance_class") or "db.t4g.medium"

        vpc = ec2.Vpc(self, "KnowledgeGraphVpc", max_azs=2, nat_gateways=0, subnet_configuration=[
            ec2.SubnetConfiguration(name="isolated", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED, cidr_mask=24)])
        vpc.add_gateway_endpoint("S3GatewayEndpoint", service=ec2.GatewayVpcEndpointAwsService.S3)

        function_security_group = ec2.SecurityGroup(self, "AgentFunctionSecurityGroup", vpc=vpc,
                                                    description="Grounded agent Lambda", allow_all_outbound=True)
        neptune_security_group = ec2.SecurityGroup(self, "NeptuneSecurityGroup", vpc=vpc,
                                                   description="Neptune cluster", allow_all_outbound=False)
        neptune_security_group.add_ingress_rule(function_security_group, ec2.Port.tcp(8182), "Lambda to Neptune")

        bucket = s3.Bucket(self, "GraphLoadBucket", block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
                           encryption=s3.BucketEncryption.S3_MANAGED, enforce_ssl=True,
                           removal_policy=RemovalPolicy.DESTROY, auto_delete_objects=True)

        loader_role = iam.Role(self, "NeptuneBulkLoaderRole", assumed_by=iam.ServicePrincipal("rds.amazonaws.com"),
                               description="Lets Neptune read N-Quads files for bulk loads")
        bucket.grant_read(loader_role)

        subnet_group = neptune.CfnDBSubnetGroup(
            self, "NeptuneSubnetGroup", db_subnet_group_description="Neptune isolated subnets",
            subnet_ids=vpc.select_subnets(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED).subnet_ids)
        cluster = neptune.CfnDBCluster(
            self, "NeptuneCluster", iam_auth_enabled=True, storage_encrypted=True, deletion_protection=False,
            db_subnet_group_name=subnet_group.ref, vpc_security_group_ids=[neptune_security_group.security_group_id],
            associated_roles=[neptune.CfnDBCluster.DBClusterRoleProperty(role_arn=loader_role.role_arn)])
        cluster.apply_removal_policy(RemovalPolicy.DESTROY)
        instance = neptune.CfnDBInstance(self, "NeptuneInstance", db_instance_class=instance_class,
                                         db_cluster_identifier=cluster.ref)
        instance.add_resource_dependency(cluster)

        function = lambda_.Function(
            self, "GroundedAgentFunction", runtime=lambda_.Runtime.PYTHON_3_12,
            handler="knowledge_graph_tool_handler.handler", code=lambda_.Code.from_asset(str(lambda_package_folder)),
            timeout=Duration.seconds(60), memory_size=1024, vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[function_security_group],
            environment={"OKGA_DOMAIN": domain_key, "OKGA_NEPTUNE_ENDPOINT": cluster.attr_endpoint, "OKGA_NEPTUNE_PORT": cluster.attr_port,
                         "OKGA_NEPTUNE_REGION": self.region, "OKGA_NEPTUNE_LOADER_ROLE_ARN": loader_role.role_arn})
        function.add_to_role_policy(iam.PolicyStatement(
            actions=["neptune-db:connect", "neptune-db:ReadDataViaQuery", "neptune-db:StartLoaderJob",
                     "neptune-db:GetLoaderJobStatus"],
            resources=[f"arn:aws:neptune-db:{self.region}:{self.account}:{cluster.attr_cluster_resource_id}/*"]))

        gateway_role = iam.Role(self, "AgentCoreGatewayRole",
                                assumed_by=iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"))
        function.grant_invoke(gateway_role)
        gateway = agentcore.CfnGateway(
            self, "KnowledgeGraphGateway", name="grounded-knowledge-graph-gateway", role_arn=gateway_role.role_arn,
            authorizer_type="AWS_IAM", protocol_type="MCP",
            description="MCP access to the grounded knowledge graph tool")
        tool_schema = json.loads(tool_schema_file.read_text(encoding="utf-8").replace(
            "{domain_scope}", domain_scope_sentence or "the entities of the deployed domain"))
        target = agentcore.CfnGatewayTarget(
            self, "KnowledgeGraphToolTarget", gateway_identifier=gateway.attr_gateway_identifier,
            name="knowledge-graph-tools", description="Grounded answers from the Neptune knowledge graph",
            target_configuration=agentcore.CfnGatewayTarget.TargetConfigurationProperty(
                mcp=agentcore.CfnGatewayTarget.McpTargetConfigurationProperty(
                    lambda_=agentcore.CfnGatewayTarget.McpLambdaTargetConfigurationProperty(
                        lambda_arn=function.function_arn,
                        tool_schema=agentcore.CfnGatewayTarget.ToolSchemaProperty(inline_payload=tool_schema)))),
            credential_provider_configurations=[agentcore.CfnGatewayTarget.CredentialProviderConfigurationProperty(
                credential_provider_type="GATEWAY_IAM_ROLE")])
        target.add_resource_dependency(gateway)

        harness_role = iam.Role(self, "AgentCoreHarnessRole",
                                assumed_by=iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"))
        harness_role.add_to_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=[f"arn:aws:bedrock:*::foundation-model/{base_model_id}",
                       f"arn:aws:bedrock:{self.region}:{self.account}:inference-profile/{foundation_model_id}"]))
        harness_role.add_to_policy(iam.PolicyStatement(actions=["bedrock-agentcore:InvokeGateway"],
                                                       resources=[gateway.attr_gateway_arn]))
        harness = agentcore.CfnHarness(
            self, "GroundedKnowledgeGraphHarness", harness_name="grounded_knowledge_graph_agent",
            execution_role_arn=harness_role.role_arn, max_iterations=6, timeout_seconds=120,
            model=agentcore.CfnHarness.HarnessModelConfigurationProperty(
                bedrock_model_config=agentcore.CfnHarness.HarnessBedrockModelConfigProperty(
                    model_id=foundation_model_id, temperature=0, max_tokens=1500)),
            system_prompt=[agentcore.CfnHarness.HarnessSystemContentBlockProperty(text=agent_instruction(domain_scope_sentence))],
            tools=[agentcore.CfnHarness.HarnessToolProperty(
                type="agentcore_gateway", name="knowledge_graph",
                config=agentcore.CfnHarness.HarnessToolConfigurationProperty(
                    agent_core_gateway=agentcore.CfnHarness.HarnessAgentCoreGatewayConfigProperty(
                        gateway_arn=gateway.attr_gateway_arn,
                        outbound_auth=agentcore.CfnHarness.HarnessGatewayOutboundAuthProperty(aws_iam={}))))])
        harness.add_resource_dependency(target)

        CfnOutput(self, "NeptuneEndpoint", value=cluster.attr_endpoint)
        CfnOutput(self, "NeptuneLoaderRoleArn", value=loader_role.role_arn)
        CfnOutput(self, "GraphLoadBucketName", value=bucket.bucket_name)
        CfnOutput(self, "GroundedAgentFunctionName", value=function.function_name)
        CfnOutput(self, "AgentCoreGatewayUrl", value=gateway.attr_gateway_url)
        CfnOutput(self, "AgentCoreHarnessArn", value=harness.attr_arn)
