# Threat Model: review-floor-lift-needs-approval

## Verdict
threats-identified

## Rationale

Inspected: the three documents the feature changes, the path a reviewer's
suggestion takes from Phase R3b to the editor in Phase R4, and the domains of
the one task (`auth`, `input-handling`, `api-contract`) at the reduced tier.

One trust boundary is touched. A reviewer's suggestion derives from the code
under review, so its text is attacker-influenceable. Phase R4 decides whether
that text reaches the editor with or without approval. The feature changes that
decision for findings the accountability floor lifted.

The editor dispatch, its field set and the scope verification after it do not
change. The table row in `batch-mode.md` only points to Phase R4 and crosses no
boundary of its own.

## Trust Boundaries

### TB-1: Reviewer and evaluator output into the auto-fix editor
Crossing: the suggestion text of a finding, produced by an LLM that read the
code under review, crosses into the editor that changes files; the decision on
approval rests on facts the orchestrator holds about the finding
Boundary files: `em-workflow/references/review-phase.md`, `em-workflow/references/review-evaluation-contract.md`, `em-workflow/references/batch-mode.md`
Depth: deep (`auth`, `input-handling`)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | Text planted in a reviewed file reaches a reviewer's suggestion, the evaluator omits the site, and the floor lifts the finding under the reporting run's identity; the suggestion is then applied without approval, as a lone diff or as Apply as-is in batch mode (FR3, FR4) | TM-1 | The floor-lifted mark forces the finding into needs-judgment whatever its `sources`: interactive mode asks, batch mode skips | task0001 AC-3, AC-6 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Spoofing | Evaluator or reviewer output, under injected text, states that a finding is or is not floor-lifted, and the approval decision follows that statement (FR1) | TM-2 | Only the orchestrator sets the mark, when the floor lifts the finding; the mark is never read from evaluator or reviewer output | task0001 AC-1 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Tampering | A lifted finding is merged or grouped with an unmarked one that becomes the representative, the mark is lost, and the result is applied without approval (FR2) | TM-3 | The result of the dedupe merge, the collapse, the prose merge and the `same_site` group is marked when any member is marked | task0001 AC-2, AC-6 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Elevation of privilege | After a marked finding is skipped, the in-loop re-review of the same round reports the same site under its own run identity, with another title or category, and the new finding is applied without approval (FR5) | TM-4 | A skip aborts every member's `stable_id`, and a re-review finding `same_site` with the site at the time of the lift inherits the mark, whatever its category or title | task0001 AC-4, AC-6 | VERIFICATION.md, Performance / Security Verification, TM-4 |
