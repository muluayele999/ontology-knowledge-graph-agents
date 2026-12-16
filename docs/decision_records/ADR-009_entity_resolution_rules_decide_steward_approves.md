# ADR-009 Entity resolution: rules decide, similarity ranks, a steward approves

Status: accepted. Author: Mulu Ayele, PhD.

## Context

The same business concept appears as "Subject ID", "Subject Identifier" and "SUBJID"; "Randomisation Date" and "Randomization Date"; "Enrolment Count" and "Enrolled Subject Count". Some near matches are different concepts: "Enrolled Subject" is a status, "Enrolled Subject Count" is a measure.

## Options

**Similarity threshold merges.** Merges the status and the count (similarity 0.871 here) and corrupts every answer that touches either.

**Language model decides merges.** Plausible output with no audit trail, and the decision changes from run to run unless pinned.

**Deterministic rules decide, similarity ranks, a steward approves.** Rules: equal normalized labels or a shared synonym after a fixed spelling and abbreviation map. Pairs at or above the review threshold that the rules did not merge go to a queue. Only an accept in the adjudication log merges them.

## Decision

The third option. On this data: pairwise precision and recall of 1.0 against the ground truth, 5 queue items, the status and count pair rejected by the steward, the British spelling pair accepted, 3 pairs pending and left separate.

## Consequences

The ground truth file is read only by scoring code, never by the pipeline. A pending pair stays separate until a steward decides; that costs coverage, not correctness.
