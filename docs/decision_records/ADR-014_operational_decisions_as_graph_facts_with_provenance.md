# ADR-014 Operational decisions as graph facts with their provenance

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Executives and operations teams ask decision questions, not only data questions: which claims went to the Special Investigations Unit, and why. In most warehouses the routing is a column on a work queue table and the reason lives in code or in someone's head.

## Options

**Store only the outcome (claim to queue).** Answers "which", not "why". A routing that no rule explains is indistinguishable from a correct one.

**Store the outcome and the rule that produced it, and validate the pair.** The decision becomes two facts (`ins:routedToWorkQueue`, `ins:routedByTriageRule`), the rule is a node with its expression, priority and target queue, and a SHACL shape requires every routed claim to cite a rule that targets the same queue.

**Model decisions in a separate decision engine and query it at answer time.** Keeps the graph smaller, but the agent then answers decision questions from a second system without the same evidence and checking path.

## Decision

The second option, shown on claim triage in the insurance pack. The four triage rules run deterministically in priority order when the reference extract is built; the graph holds the result and the reason. CQ12 returns the claims in a queue with the rule behind each one as evidence, and the groundedness checker treats the rule like any other fact.

## Consequences

"Why is this claim in this queue" has an answer with a source, and an unexplained routing is a validation failure. The same pattern carries to other operational decisions (prior authorization, underwriting referral, collections strategy). The rules here are simple and synthetic; a production model would version the rules and record which version made each decision.
