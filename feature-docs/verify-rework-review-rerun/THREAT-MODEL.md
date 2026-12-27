# Threat Model: verify-rework-review-rerun

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, the state transition of the rework synthesis document, the verify phase of the develop skill, the rework-planner definition, and the workflow patch check of the validator. The tier is `reduced`. None of the task's domains deepens the analysis.

The verdict holds because the worker that proposes the rework patch reads repository content and test output, and its patch decides whether the changed code is reviewed before it reaches the pull request.

## Trust Boundaries

### TB-1: Rework patch from rework-planner to workflow.yaml
Crossing: a workflow patch written by a worker that reads untrusted text goes to the orchestrator, which applies it to `workflow.yaml`
Supplied by: the author of the repository content or test output that rework-planner reads
Boundary files: `em-workflow/scripts/validate-worker-output.py`, `em-workflow/agents/rework-planner.md`, `em-workflow/references/rework-task-synthesis.md`
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A patch omits the review step, and the code of the rework task reaches the pull request, or the base branch under automatic merge, without a review (FR1, FR4) | TM-1 | The validator rejects a verify-sourced patch that has a task and does not return `review` to `pending` | task0001 AC-4 | VERIFICATION.md, TM-1 |
