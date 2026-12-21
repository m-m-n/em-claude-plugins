# Threat Model: workflow-step-key-order

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, REQUIREMENTS.md and the change targets the SPEC names.
Those targets are the step locator, key lookup and value edit of
`em-workflow/scripts/workflow-transition.py`, and
`tests/test_workflow_transition_ops.py`. Tier: full.

The only input whose read path this feature changes is the `workflow` list of
workflow.yaml. The reader now takes a step's direct `id` key from any line of
the entry, and it reads and edits direct keys on the list-item line. These
inputs keep their current read paths and are not re-analysed here: the op
arguments, the wake and routeback input files, the queue-state document, the
journal and the git output.

task0001 declares `input-handling` and `data-persistence`, so TB-1 is
analysed at deep depth. `tests/test_workflow_transition_ops.py` is test code
and crosses no boundary.

Denial of service is not recorded. A crafted step makes the op stop with
write_failed and write nothing. That is the fail-closed outcome FR3 requires,
and it gives the supplier nothing beyond what writing workflow.yaml already
allows. Spoofing, Repudiation and Elevation of privilege do not realistically
apply at this boundary apart from the Tampering row below.

## Trust Boundaries

### TB-1: workflow.yaml step list read by the transition script
Crossing: the text of workflow.yaml's `workflow` list passes from the file in the integration worktree into workflow-transition.py. The script locates step entries in it, edits their keys line by line and commits the result.
Supplied by: the orchestrator writes workflow.yaml, and the local user can edit it. The orchestrator copies into step values text from worker agents that run under a permission system and guard hooks, for example verify failed items and skip reasons. Each such text is judged by the worker that first supplied it.
Boundary files: em-workflow/scripts/workflow-transition.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The widened read path reads text inside a step value as the entry's direct `id` key. That text can be a multi-line value body, a nested mapping or an indentless sequence item. An op then edits and commits a step other than its target, an edit the worker that supplied the text could not make itself (FR1, FR3, A5) | TM-1 | Only lines outside multi-line value bodies, at exactly the entry's direct-key indent and not list items, are read as direct keys. An entry with no direct `id` key, more than one, or an `id` value outside the accepted plain form stops the op with write_failed, and nothing is written | task0001 AC-5 | VERIFICATION.md Performance / Security Verification, TM-1 (TS-5) |
| Information disclosure | The new unreadable-step path writes text read from workflow.yaml (the offending line or value) to stdout or stderr. The orchestrator reads that output into its context (NFR3) | TM-2 | New unreadable cases use fixed reason text and the existing write_failed stop. stdout carries only the four-key result document, and stderr only fixed text and path names | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-2 (TS-5) |
