# Threat Model: merge-skip-verify-no-conflict

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, steps 8 to 13 of the merge skill, and the integrate subcommand of `em-workflow/scripts/merge-git.py`. The tier is `reduced`. The domains `external-io` and `input-handling` set the analysis depth.

The verdict holds because the feature removes a check before a merge into the base branch, and because the remaining decision reads commit subjects. The CI wait, the lock and the HEAD checks are unchanged and add no new boundary.

A clean integration on the local route is merged without the commands. That is the requested behavior (FR1) and not a threat recorded here.

## Trust Boundaries

### TB-1: Commit history of the integration branch to the decision to skip the verification
Crossing: commit subjects of the integration branch go into the decision whether the verification commands run before the merge
Supplied by: earlier runs of the merge skill and of the worker agents, whose input can carry untrusted text
Boundary files: `em-workflow/scripts/merge-git.py`, `em-workflow/skills/merge/SKILL.md`
Depth: deep (external-io, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A conflict resolution whose verification failed or was interrupted is taken for a clean state on the next run and is merged unverified (FR2, FR3) | TM-1 | Every first-parent commit that the base branch does not hold is compared with the fixed message of the resolution commit. A match runs the verification, and a failed read stops the run | task0001 AC-2, AC-4 | VERIFICATION.md, TM-1 |
