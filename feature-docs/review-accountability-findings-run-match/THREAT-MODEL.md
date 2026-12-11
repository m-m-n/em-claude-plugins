# Threat Model: review-accountability-findings-run-match

## Verdict
threats-identified

## Rationale
Inspected: the three rule documents this feature edits, the tests that pin them,
and the tasks' domains (`input-handling` for task0001, `api-contract` for
task0002; tier full). The feature changes one mechanical gate on the evaluator's
output. That output is untrusted: it derives from reviewer output, which derives
from the code under review. The gate exists so that a critical/high finding cannot
leave the evaluation without a trace, so a gap in it is a way to hide a finding.
The path from reviewer output to the evaluator is not changed by this feature and
gets no boundary here. The tests read only files of the repository.

## Trust Boundaries

### TB-1: Evaluation object to the orchestrator's accountability floor
Crossing: the evaluator's `findings` and `dismissed_sites` (untrusted, influenced
by text in the code under review) pass to the orchestrator, which decides from
them whether a critical/high site a reviewer run reported is accounted for
Boundary files: em-workflow/references/review-phase.md, em-workflow/references/review-evaluation-contract.md, em-workflow/agents/review-evaluator.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The evaluation leaves out one run's critical/high finding while another finding near it stays in `findings`, or while the same site stays at a lower severity, and the floor counts the site as accounted for (FR1, FR2) | TM-1 | An entry accounts for a site only when it names the reporting run and has its own severity, read before the dedupe merge, at critical or high. When the run reported several such sites nearby, the exact `file` and `line` decide | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Spoofing | An entry claims a source the orchestrator never dispatched, or no source at all, and is taken as proof that a run's site was handled (FR2) | TM-2 | Only run ids the orchestrator assigned this round count, read as the evaluator wrote them; an entry without such an id accounts for no site | task0001 AC-1, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Tampering | An entry that a gate of steps 1 to 3 drops, for example for a changed category, still counts for its site, so both the finding and the lift disappear (FR3) | TM-3 | Only an entry that passed steps 1 to 3 accounts for a site | task0001 AC-1, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Repudiation | A critical/high site is lowered or merged away and no record says which run's site it was (FR5, FR6, FR7) | TM-4 | The contract and the agent require a demoted or duplicate record with the reporting run's `run_id`, `file` and `line`; a site without one is lifted | task0002 AC-1, AC-4; task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-4 |
