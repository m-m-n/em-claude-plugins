# Feature: verify-rework-review-rerun

## Overview

When a verify failure leads to a rework that registers a task, the review step returns to `pending` together with `implement` and `verify`. The code that the rework task changes then goes through a review round before the pull request is created.

## Objectives

- Code changed by a verify-sourced rework is reviewed before the pull request is created.
- Interactive and batch runs behave the same.
- A rework patch that leaves `review` completed is rejected, and a test detects a return to the old behaviour.

## Acceptance Criteria

- [ ] AC1 (FR1, FR2, FR3): The documents that the orchestrator and rework-planner follow state that a verify-sourced round with at least one task returns `implement`, `review` and `verify` to `pending`, for interactive and batch runs alike.
- [ ] AC2 (FR4): The validator rejects a verify-sourced rework patch that has a task and does not return `review` to `pending`.
- [ ] AC3 (FR5): After such a patch is applied, next-action selects `implement`, then `review`, then `verify`, and does not reach `retrospect` or Step C before `review` is completed.
- [ ] AC4 (FR6): A docs-only round of a verify-sourced rework still returns `verify` only, and the validator still accepts it.
- [ ] AC5 (FR7, NFR1): The regression tests fail on the old text and the old validator, and the test suite shows no new failure compared with the base commit.
- [ ] AC6 (NFR2): The lineage cap and the hard cap of the verify rework are unchanged.

## Technical Requirements

### Functional Requirements

- **FR1: State transition of a verify-sourced round with a task** — `em-workflow/references/rework-task-synthesis.md` states, in the Mixed round paragraph of Section 9 and in the Verify-sourced rework paragraph of Section 10, that a verify-sourced round that registers at least one task returns `implement`, `review` and `verify` to `pending` through the `step_patches` of the rework patch. This covers a round of code corrections only and a mixed round. The `review:` summary block is not written by this transition, and `review.needs_rework` stays unset (Invariant 11). The transition of a review-sourced round is unchanged.
- **FR2: Develop skill** — In `em-workflow/skills/develop/SKILL.md`, the interactive route and the batch automatic rework of verify step 6, the verify-failure row of the `--once` boundary table, and the return after a tier upgrade name `implement`, `review` and `verify` as the steps that the patch returns to `pending`. The boundary KIND `verify-rework` and the position where the next launch resumes (`implement`) are unchanged.
- **FR3: rework-planner definition** — `em-workflow/agents/rework-planner.md` states that a verify-sourced round with a task returns `implement`, `review` and `verify`, and gives the current `status` values for `expected.status`: `completed` for `implement`, `completed` for `review`, `failed` for `verify`.
- **FR4: Validator rule** — `em-workflow/scripts/validate-worker-output.py` reports the error code `verify-rework-review-pending`, once per patch, for an `append_rework` patch that has at least one task entry, is verify-sourced, and has no `step_patches` entry for `review` with `set.status` equal to `pending`. A patch is verify-sourced when the `rework_source.type` of the input envelope is `verify`, or when the `provenance.source` of at least one task entry is `verify`. The rule is structural: it applies with and without `--dry-run-apply`, and to `--kind worker-result` and `--kind workflow-patch`. A malformed value is reported or ignored, never raised. Section 12 of `em-workflow/references/rework-task-synthesis.md` states the rule.
- **FR5: Order of the steps after the rework** — With `implement`, `review` and `verify` returned to `pending`, `em-workflow/scripts/next-action.py` selects them in that order. The script is not changed. The review phase runs its next round over the whole integration diff, which includes the diff of the rework task, and records it under `reviews/`.
- **FR6: Docs-only round** — A docs-only round of a verify-sourced rework returns `verify` only. `implement` and `review` stay `completed`. Its documents and its validator checks are unchanged.
- **FR7: Regression tests** — Tests check FR1 to FR3 in the documents, FR4 against the validator, and FR5 against next-action. The document tests fail on the old text, and the validator test fails on the validator of the base commit.

### Non-Functional Requirements

- **NFR1: Standard library tests** — Tests use the Python standard library only and run under `python3 test/run-tests.py`.
- **NFR2: Caps unchanged** — The values, the counting and the judgment of the lineage cap and the hard cap of the verify rework, and `em-workflow/scripts/verify-record.py`, are not changed.
- **NFR3: Version untouched** — The version of em-workflow in `plugin.json` and `marketplace.json` is not changed.

## Implementation Approach

### Data Flow

```
verify failed -> rework-planner -> append_rework patch
  at least one task: implement, review, verify -> pending   (validator rejects a patch without review)
  no task (docs-only): verify -> pending
-> implement -> review (next round, whole integration diff) -> verify -> retrospect -> Step C
```

### Files in scope

- `em-workflow/references/rework-task-synthesis.md` (FR1, FR4)
- `em-workflow/skills/develop/SKILL.md` (FR2)
- `em-workflow/agents/rework-planner.md` (FR3)
- `em-workflow/scripts/validate-worker-output.py` (FR4)
- `tests/` (FR7), including the existing tests that fix the old wording or the hash of the validator

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/verify-rework-review-rerun/**`
- `test-docs/verify-rework-review-rerun/**`

`feature-docs/verify-rework-review-rerun/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/verify-rework-review-rerun/**` covers `test-docs/verify-rework-review-rerun/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/verify-rework-review-rerun/` directory at all; the declared
`test-docs/verify-rework-review-rerun/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR7): Document test of `rework-task-synthesis.md`: the Mixed round paragraph and the Verify-sourced rework paragraph name `implement`, `review` and `verify`, and Section 12 states the validator rule. A copy with the old text fails.
- [ ] TS-2 (FR2, FR7): Document test of the develop skill: the interactive route, the batch route, the boundary table row and the return after a tier upgrade name the three steps. A copy with the old text fails.
- [ ] TS-3 (FR3, FR7): Document test of the rework-planner definition: the three steps and the three current `status` values are stated. A copy with the old text fails.
- [ ] TS-4 (FR4, FR7): The validator reports `verify-rework-review-pending` for a verify-sourced patch with a task and no `review` step patch, or with a `review` step patch whose `set.status` is not `pending`. It is recognized through the envelope alone and through the provenance alone, on both kinds.
- [ ] TS-5 (FR4): The validator does not report the code for a verify-sourced patch that returns `review` to `pending`, or for a review-sourced patch.
- [ ] TS-6 (FR5, FR7): next-action selects `implement`, `review` and `verify` in this order for a workflow after the patch, and still ends the `--once` turn for the KIND `verify-rework`.
- [ ] TS-7 (FR6): The existing docs-only validator tests and document tests pass without a change to what they expect of a docs-only round.
- [ ] TS-8 (NFR1, NFR2, NFR3): `python3 test/run-tests.py` shows no new failure compared with the base commit, `verify-record.py` and the version fields equal those of the base commit.

## Security Considerations

- The rework patch is proposed by a worker that reads repository content and test output. The validator, not the worker's wording, decides whether the review step returns (FR4).

## Assumptions

- A workflow whose verify-sourced rework patch was applied before this change is not handled.

## Open Questions

None.
