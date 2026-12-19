# Threat Model: review-dismissal-report-match

## Verdict
threats-identified

## Rationale
Inspected: the path of a `not reproduced` dismissal from the evaluation
object, through the gates of Phase R3b, into the round record and back into a
later round's `round_context` (tier: full). The domains `input-handling` and
`data-persistence` set a deep analysis of the two boundaries below.

The verdict holds because a `not reproduced` entry has two effects the code
under review can benefit from: it accounts for a critical/high site in the
accountability floor, and it drops a later `security` finding at the same
site. The evaluator that writes the entry reads reviewer outputs that derive
from the code under review, so neither the entry nor anything attached to it
can be taken on trust.

Not covered here, as SPEC.md states: a backed entry that also drops a
different finding nearby (A6), and two findings of one run at the same `file`
and `line` (A8). The carry-over of a finding the orchestrator itself declined
does not change (FR9).

## Trust Boundaries

### TB-1: Evaluation object to the orchestrator's gates and round record
Crossing: the evaluator's returned object, an LLM output derived from
untrusted reviewer outputs, crosses into the orchestrator's accountability
floor and into the persisted round record.
Boundary files: `em-workflow/references/review-phase.md`, `em-workflow/references/review-evaluation-contract.md`
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The evaluation holds a `not reproduced` entry for a site no security report backs; the entry accounts for the site and is persisted, so a critical/high finding goes missing (FR1, FR2, FR3) | TM-1 | The orchestrator matches each such entry against the reviewer outputs it handed to the evaluator, before the floor, and drops an unmatched entry from the persisted list and from the floor's match set | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Spoofing | The evaluation carries the orchestrator's own marker, so an entry passes as matched (FR4) | TM-2 | An evaluator-supplied marker value is discarded on every entry before the match; only the result of the match sets the marker | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Repudiation | An entry is dropped and the round record does not show it, so a fabricated dismissal leaves no trace (FR3) | TM-3 | Every drop by the match is listed in `dismissed_sites_dropped` with the fixed reason | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Tampering | An evaluation object that failed the degradation check still holds dismissal entries, and they are persisted without a match (FR6) | TM-4 | On either degradation trigger the match does not run and both lists are recorded empty | task0001 AC-6 | VERIFICATION.md, Performance / Security Verification, TM-4 |

### TB-2: Persisted round record to a later round's round context
Crossing: `dismissed_sites` entries of an earlier round's record, whose
content came from the evaluator, are read back and decide whether a new
`security` finding is dropped.
Boundary files: `em-workflow/references/review-phase.md`
Depth: deep (data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A persisted `not reproduced` entry that was never matched, for example one saved before this change, is read back and suppresses a security finding (FR5) | TM-5 | Phase R0 step 8 builds an entry only from a persisted entry that carries the marker; an unmarked entry yields none and the site is verified again | task0001 AC-2, AC-5 | VERIFICATION.md, Performance / Security Verification, TM-5 |
