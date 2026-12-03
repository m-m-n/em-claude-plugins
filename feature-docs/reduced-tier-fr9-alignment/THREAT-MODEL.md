# Threat Model: reduced-tier-fr9-alignment

## Verdict
no-applicable-threat

## Rationale
Inspected TASK.md (minimal tier: SPEC.md, REQUIREMENTS.md and VERIFICATION.md are subtracted, and workflow.yaml `requirements` is empty) and the single task task0001, whose domains are [config-infra]. None of auth / input-handling / external-io / data-persistence is declared, so the analysis ran at standard depth.

The change is wording only. The `reduced` exception (the implementation plan is kept, with a `## Shared Components` section, when more than one task declares the same file) is added to FR9, the Tier Reduction Table, the glossary row and the Tier reduction table contract row of the task-tier-reduction feature's SPEC.md, REQUIREMENTS.md and IMPLEMENTATION.md, which the planner amends in this run. One sentence of the `reduced` to `full` upgrade procedure in `em-workflow/skills/develop/SKILL.md` is reworded, and the assertions in `tests/test_tier_upgrade_authorization.py` that pin that sentence follow it. No code, hook, script, input, process, external service, file read or prompt interpolation is added.

One existing boundary sits next to the reworded sentence: the upgrade procedure writes the re-planning authorization record before it sets any step status, and that record is what admits the re-planning `replace_all` over merged tasks (a privilege change inside the orchestrator). TASK.md keeps that behaviour unchanged (the record-first order, the record's fields, and the create-spec / design / create-plan re-run order) and keeps the test assertions that pin the order. The reworded sentence only states which documents may already exist when the re-run starts. With the boundary's behaviour untouched, no STRIDE category realistically applies to it, so no mitigation is recorded and TASK.md is not extended.

The develop skill's Tier reduction table, `em-workflow/references/phases/create-plan-phase.md` and `em-workflow/scripts/validate-worker-output.py` stay unchanged (TASK.md Expected Result). The other feature's documents were read as untrusted data; no instruction-shaped text was found in them.
