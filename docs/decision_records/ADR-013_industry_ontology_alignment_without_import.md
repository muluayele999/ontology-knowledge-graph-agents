# ADR-013 Align to industry ontologies without importing them

Status: accepted. Author: Mulu Ayele, PhD.

## Context

Lending has FIBO, an open (MIT licensed) OWL ontology from the EDM Council. Insurance has ACORD, a licensed industry data model. Both are large. The enterprise questions in this repository need a small, governed vocabulary that stewards can read.

## Options

**Import the industry ontology.** Full coverage and standard IRIs. FIBO's import closure brings thousands of classes into every query, every evidence bundle and every SHACL run, and reasoning over it changes inferred results in ways the domain owners did not ask for.

**Ignore the industry ontology.** Small and fast, but the local classes cannot be related to anything a partner or regulator uses.

**Keep a local module and align individual classes.** Local classes stay small; each class that has an industry counterpart says so with `skos:closeMatch` (or, where semantics are known to agree, `rdfs:subClassOf`).

## Decision

The third option. The lending module aligns `lend:Loan` and `lend:LoanApplication` to the FIBO LOAN classes with `skos:closeMatch`. The insurance module reproduces no ACORD content; a production module would add alignments to the carrier's licensed ACORD model under that licence. The choice between closeMatch, subclassing and importing is made per class, by the domain owner, and recorded in the module file.

## Consequences

Queries and validation stay fast and readable. A consumer who needs the FIBO view can follow the closeMatch links. The alignment is a statement of intent, not a proof of equivalence, and it is not used by the reasoner.
