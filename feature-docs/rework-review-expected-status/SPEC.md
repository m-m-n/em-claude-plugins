# Feature: rework-review-expected-status

## Overview

When a batch run enters rework from the review phase, the workflow patch that
rework-planner returns must pass validation and the rework tasks must be
registered. rework-planner writes, as each `step_patches[].expected.status`,
the current status of the step in `workflow[]`, not the status of the
`review:` summary block.

## Objectives

- When a batch review enters rework, rework-planner's patch passes validation
  and the rework tasks are registered.
- rework-planner writes the current status of the `workflow[]` step into
  `step_patches[].expected.status`.

## Technical Requirements

### Functional Requirements

- **FR1:** State the source of `expected.status` in rework-planner.
  In the workflow patch section of `em-workflow/agents/rework-planner.md`,
  state the following. The `expected.status` of each `step_patches` entry is
  the current status of the step in `workflow.yaml`'s `workflow[]` that has
  the same `step_id`. The status of the `review:` summary block is not used.
  For rework that starts from review, implement is `completed` and review is
  `in_progress`. The same rule applies to the single entry that moves only
  review back in a docs-only round.
- **FR2:** Distinguish the summary block's status from the status of the
  review step in `workflow[]`.
  In step 1 of Section 10 of `em-workflow/references/rework-task-synthesis.md`,
  and at the places in `em-workflow/references/review-phase.md` that describe
  the same write (the interactive procedure, the batch procedure, and the
  spec-change gate abort paragraph), state the following. The target of the
  `review.status = pending` write is the status of the `review:` summary
  block. The status of the review step in `workflow[]` stays `in_progress`,
  and the `step_patches` of rework-planner's patch move it back to `pending`.
- **FR3:** Tests that detect a recurrence.
  Add tests that pin the text of FR1 and FR2. Add a test that feeds the
  state at the time of the failure (the review step in `workflow[]` is
  `in_progress`, the status of the `review:` summary block is `pending`) to
  `validate-worker-output.py --dry-run-apply`. Confirm that a patch whose
  review `expected.status` is `pending` is rejected with `expected-mismatch`,
  and that a patch whose review `expected.status` is `in_progress` passes.

### Non-Functional Requirements

- **NFR1 - Validation rule and orchestrator procedure unchanged:** Do not
  change application rule 3 of `validate-worker-output.py` (compare
  `expected.status` with the status of the step in `workflow[]`), nor the
  content and order of the writes in step 1 of Section 10.
- **NFR2 - Existing tests unbroken:** Keep the strings
  `review.needs_rework = true` and `review.status = pending` that
  `tests/test_rework_synthesis_contract.py` pins, and their order relative to
  "dispatches rework-planner". Keep the strings that
  `tests/test_new_worker_agents.py` pins in `rework-planner.md`.
- **NFR3 - Version unchanged:** Do not change the em-workflow version.

### Acceptance Criteria

- **AC-1 (FR1):** `rework-planner.md` states that `expected.status` is taken
  from the current status of the step in `workflow[]` with the same
  `step_id`, and that the status of the `review:` summary block is not used.
  It also states the values for rework that starts from review (implement is
  `completed`, review is `in_progress`).
- **AC-2 (FR1):** The docs-only round text in `rework-planner.md` states that
  the same rule applies.
- **AC-3 (FR2):** Step 1 of Section 10 of `rework-task-synthesis.md` states
  that `review.status = pending` is a write to the `review:` summary block,
  and that the review step in `workflow[]` stays `in_progress`.
- **AC-4 (FR2):** The interactive procedure, the batch procedure, and the
  spec-change gate abort paragraph of `review-phase.md` each state the same
  distinction as AC-3.
- **AC-5 (FR3):** With the review step in `workflow[]` at `in_progress` and
  the status of the `review:` summary block at `pending`, an `append_rework`
  patch whose review `expected.status` is `pending` results in
  `expected-mismatch` under `--dry-run-apply`.
- **AC-6 (FR3):** In the same state, a patch whose review `expected.status`
  is `in_progress` and whose implement `expected.status` is `completed`
  passes `--dry-run-apply`.
- **AC-7 (NFR1):** The judgment of application rule 3 in
  `validate-worker-output.py` is unchanged.
- **AC-8 (NFR2):** `python3 -m unittest discover -s tests` passes.

## Implementation Approach

The fix is a documentation rule in the procedure documents. The input
contract of rework-planner is not changed.

### Affected Files

```
em-workflow/
├── agents/
│   └── rework-planner.md                 # FR1
└── references/
    ├── rework-task-synthesis.md          # FR2 (Section 10, step 1)
    └── review-phase.md                   # FR2 (interactive / batch / spec-change gate abort)
tests/                                    # FR3
```

`em-workflow/scripts/validate-worker-output.py` is not changed (NFR1).

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/rework-review-expected-status/**`
- `test-docs/rework-review-expected-status/**`

`feature-docs/rework-review-expected-status/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/rework-review-expected-status/**` covers
`test-docs/rework-review-expected-status/{T}.tests.yaml`, the per-task test
record. It is generated and owned by `implement-phase.md`; this section cites
it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/rework-review-expected-status/` directory at all; the declared
`test-docs/rework-review-expected-status/**` entry is still correct in that
case — a declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: Read `rework-planner.md` (FR1; AC-1, AC-2) - The FR1 rule is
  stated: the value is taken from the `workflow[]` step, the summary block is
  not used, the `in_progress` / `completed` values are given, and the rule
  applies to the docs-only round.
- [ ] TS-2: Read Section 10 of `rework-task-synthesis.md` (FR2; AC-3) -
  Step 1 states the distinction between the summary block and the review
  step in `workflow[]`.
- [ ] TS-3: Read R5 of `review-phase.md` (FR2; AC-4) - The interactive
  procedure, the batch procedure, and the spec-change gate abort paragraph
  each state the same distinction.
- [ ] TS-4: Prepare a workflow with the review step in `workflow[]` at
  `in_progress` and the status of the `review:` summary block at `pending`;
  feed an `append_rework` patch whose review `expected.status` is `pending`
  to `--dry-run-apply` (FR3; AC-5) - Rejected with `expected-mismatch`.
- [ ] TS-5: Against the same workflow as TS-4, feed a patch whose review
  `expected.status` is `in_progress` and whose implement `expected.status` is
  `completed` to `--dry-run-apply` (FR3, NFR1; AC-6, AC-7) - Passes.
- [ ] TS-6: Run `python3 -m unittest discover -s tests` (NFR2; AC-8) - All
  tests pass.

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Assumptions

- A-1: Application rule 3 of `validate-worker-output.py` (comparison with the
  status of the step in `workflow[]`) is correct behavior and is not changed.
- A-2: The content and order of the writes in step 1 of Section 10 are not
  changed.
- A-3: The fix approach is a documentation rule that states the source in the
  procedure documents. The input contract of rework-planner is not changed.
- A-4: The recurrence tests are both tests that pin the document text and
  tests that reproduce the failure state with `--dry-run-apply`.
- A-5: The em-workflow version is not changed.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass

## Open Questions

None.

## References

- `em-workflow/agents/rework-planner.md`
- `em-workflow/references/rework-task-synthesis.md`
- `em-workflow/references/review-phase.md`
- `em-workflow/references/workflow-patch.md`
- `em-workflow/scripts/validate-worker-output.py`
