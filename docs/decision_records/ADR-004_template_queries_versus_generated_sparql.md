# ADR-004 Template SPARQL for answers, generated SPARQL only as a measured alternative

Status: accepted. Author: Mulu Ayele, PhD.

## Context

An agent can fetch facts by choosing a vetted query template and filling its slots, or by having a language model write the query.

## Options

**Templates with linked slots.**
For: Correct by construction for the questions they cover. Slots are graph IRIs from the label index, so user text never reaches the query string. Each template declares its evidence quads and claim shapes, which makes the groundedness check possible.
Against: Each new question type needs a template.

**Model generated SPARQL.**
For: Covers questions nobody anticipated.
Against: Queries can be wrong while still looking plausible: a wrong property direction, a missing named graph filter, or a string compared with an integer (troubleshooting case TC08). A query that returns rows is not evidence that it answered the question. Generated queries also need guarding against update and SERVICE clauses.

## Decision

Answers use templates. The text-to-SPARQL arm in stage 8 is the measured alternative: the generated query must parse, must be a SELECT, must not use update or SERVICE keywords, and may only use declared ontology terms (`validate_generated_sparql`). Rejections and wrong answers are both counted.

## Consequences

A template is the unit of review. Adding one means writing the competency question, the gold answer computation, the SPARQL, and the claims it may make.
