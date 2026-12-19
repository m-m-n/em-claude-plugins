# Threat Model: decide-tier-nonfinite-rule-guard

## Verdict
threats-identified

## Rationale
Inspected REQUIREMENTS.md, SPEC.md (tier full; the design step was skipped)
and the two code paths the feature changes: the rule-table and score
validation of `em-workflow/scripts/decide-tier.py`, and the
`tier_decision.confidence` transcription rule written in the protocol
documents.

The evaluator takes two inputs from outside itself: a rule table (the
plugin's `em-workflow/references/tier-rules.yaml`, or any file whose path is
given as the CLI's optional argument) and a final score on stdin (the
judgement skill's model output, relayed by the orchestrator). Its tier
decides how many workflow steps a run removes, `minimal` removing the most.
That crossing is one trust boundary (TB-1). task0001 declares
`input-handling`, which sets TB-1's depth to deep. Two Tampering threats
apply to the rule-table side, where a non-finite or negative value disables
a comparison and the evaluator fails open to `minimal` (FR1, FR2), and one
to the score side, where the boundary fix of FR3 changes a validation gate
on model output.

No Denial of service row is recorded: the changed checks add no loop or
allocation that depends on input size. No Information disclosure row is
recorded: the new defect reasons name a rule-table member, which the
existing reasons already do. Output strictness (NFR2) is kept by the
evaluator's existing serializer, which turns every non-finite float in the
result into text and refuses to emit a non-finite JSON constant; the
feature does not change that serializer, so no new threat is recorded
there. It is checked by TS-4.

task0002 declares `data-persistence` and its files appear in no Boundary
files line. Its change is a protocol rule for an orchestrator-internal copy:
from `phase-state/tier.yaml` into `workflow.yaml`'s
`tier_decision.confidence`, both written by the orchestrator. The judgement
skill's score already crosses into persisted state, verbatim, when
`tier.yaml` is written (`references/phase-state.md`), and the feature does
not change that step. The new rule copies present buckets verbatim and
neither fills nor interprets them (FR4). Nothing reads the transcribed
values to make a decision, so this path adds no boundary to this analysis.

## Trust Boundaries

### TB-1: Rule table and final score into the tier evaluator
Crossing: the rule table file (the plugin's own table, or a file named by
the CLI's optional path argument) and the final score JSON on stdin (model
output from the judgement skill, relayed by the orchestrator) cross into
the evaluator process. The tier it returns decides which workflow steps the
run removes.
Boundary files: em-workflow/scripts/decide-tier.py, em-workflow/references/tier-rules.yaml
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A rule table whose `probability_sum_tolerance` is NaN or +Infinity makes the four-bucket sum check pass for every sum, so an invalid score (four buckets of 0.9) reaches the threshold rows and can decide `minimal`. A negative or -Infinity value makes the check reject everything, without naming the rule table as the cause (FR1). | TM-1 | A numeric tolerance that is non-finite or below zero is a rule-table defect. It is detected before the sum is compared, at the point where a missing or non-numeric tolerance is detected today. The evaluator returns `full` / `fallback_matrix:malformed_input` with `probability_sum_tolerance` in the reason. Zero remains valid. | task0001 AC-1 | VERIFICATION.md Performance / Security Verification, TM-1 (TS-1, TS-4, TS-8) |
| Tampering | A reached threshold row whose floor (`bucket0_floor` / `bucket0_1_sum_floor`) is NaN or -Infinity never fails its comparison. The row then matches every score, for example `minimal` for {0:0,1:0,2:0,3:1.0}. A +Infinity floor silently disables the row (FR2). | TM-2 | A numeric floor that is non-finite is a rule-table defect. It is detected when that row is reached, on the same path as a missing or non-numeric floor. The evaluator returns `full` / `fallback_matrix:malformed_input` with the member name in the reason. Rows not reached are not inspected. | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-2 (TS-2, TS-4, TS-9) |
| Tampering | The FR3 boundary fix relaxes the sum check on model-produced probabilities. A fix that widens the comparison, for example with an added fixed margin or an approximate equality, would admit scores whose sum is beyond the rule table's tolerance and let them reach the threshold rows (FR3, NFR1). | TM-3 | The difference between the sum and 1 is compared with the tolerance on the exact decimal values of the bucket values and the tolerance. A difference equal to the tolerance passes and any larger difference fails. No numeric literal or numeric default is added to the evaluator. | task0001 AC-3 | VERIFICATION.md Performance / Security Verification, TM-3 (TS-3) |
