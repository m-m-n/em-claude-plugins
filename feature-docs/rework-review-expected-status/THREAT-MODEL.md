# Threat Model: rework-review-expected-status

## Verdict
no-applicable-threat

## Rationale
Inspected SPEC.md (tier: reduced; REQUIREMENTS.md and DESIGN.md are absent by the tier's reductions). The feature edits the prose of `em-workflow/agents/rework-planner.md`, `em-workflow/references/rework-task-synthesis.md` and `em-workflow/references/review-phase.md`, adds tests and refreshes two digest pins in existing tests.

The one trust boundary the feature relates to already exists: rework-planner's LLM-generated workflow patch enters `em-workflow/scripts/validate-worker-output.py` before the orchestrator applies it to `workflow.yaml`. The feature does not change that boundary. Application rule 3 and every other check of the validator stay as they are, and the orchestrator's writes keep their content and order (NFR1). The added guidance only names which current value the worker copies into `expected.status`; a patch that carries any other value is rejected by the same unchanged comparison, so no STRIDE category gains a realistic threat at that boundary.

The edited documents are written only by parties who can commit to the repository, and the change gives them no path beyond their own privileges. The new tests build their workflow, digest source and patches in temporary files and read no input from outside the repository.

Both tasks declare `api-contract` only. Neither declares `auth`, `input-handling`, `external-io` or `data-persistence`, so no boundary needed the deep analysis those domains trigger.
