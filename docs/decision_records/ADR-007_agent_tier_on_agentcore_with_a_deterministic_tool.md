# ADR-007 Agent tier on Amazon Bedrock AgentCore, with the facts served by a deterministic tool

Status: accepted. Author: Mulu Ayele, PhD.

## Context

The AWS deployment target uses Amazon Bedrock for agent capabilities. Amazon Bedrock Agents, launched in November 2023, was renamed Agents Classic and closed to new customers on July 30, 2026. AWS recommends Amazon Bedrock AgentCore for new work. A first version of this stack used the Agents Classic resource; CloudFormation validation flagged it as a service in maintenance mode, and it was replaced before release.

## Options

**Bedrock Agents Classic with an OpenAPI action group.**
For: Simple, and familiar from 2024 and 2025 projects.
Against: Closed to new customers, no new features, frozen model catalog.

**AgentCore managed harness plus an AgentCore Gateway with a Lambda tool target.**
For: The recommended path. The gateway exposes the tool over MCP with IAM authentication, so other agents and clients can use the same tool. The harness is configured as a CloudFormation resource.
Against: Newer resources. The property values in the stack come from the CloudFormation reference and pass synthesis, but they have not yet been exercised by a live deploy from this repository.

**Code defined agent on AgentCore Runtime (for example Strands).**
For: Full control of the loop.
Against: More code to own for a loop whose only job is to call one tool and phrase the result.

## Decision

AgentCore managed harness and gateway. The Lambda tool runs the same `GroundedAnswerAgent` as the laptop with the deterministic router. The harness model chooses when to call it and phrases the reply. The tool's answer has already passed the groundedness check, and the system prompt tells the model to add nothing of its own.

## Consequences

The facts and the check do not depend on which model the harness uses. A second check of the harness's final text against the tool's evidence would close the remaining gap. It is the next step if a deployment needs it, and it can reuse `check_groundedness` in an after-invocation hook.
