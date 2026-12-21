# Feature: cross-feature-plan-edit

## Overview

em-workflow gets a supported route for changing another feature's task plan
(`feature-docs/{x}/tasks/taskNNNN.md`), declared per target path, built on the
existing Other-feature documents route. A feature whose only change is
amending another feature's task plan runs through create-plan, implement,
review and verify with zero implementation tasks and no hand edit by the
orchestrator. Requirements: `feature-docs/cross-feature-plan-edit/REQUIREMENTS.md`.

## Objectives

- em-workflow gets a supported route for changing another feature's task plan (`feature-docs/{x}/tasks/taskNNNN.md`), declared per target path, so this work no longer depends on hand edits by the orchestrator.
- Changes made through the route are covered by scope verification, review and verification.
- A feature whose only change is amending another feature's task plan can run to completion without hand edits.

## User Stories

### US1: Amend another feature's task plan through a supported route
As an em-workflow user, I want another feature's task plan to be amended through a declared route, so that this work no longer depends on hand edits by the orchestrator.

**Acceptance Criteria:**
- [ ] AC-1 (FR1, NFR1): `other_feature_doc_in_scope` returns true for `feature-docs/other/tasks/task0001.md`, including its normalized spellings (`./`, backslash, `//`). It returns false for `feature-docs/self/tasks/task0001.md` (own feature), `feature-docs/other/tasks/sub/a.md`, `feature-docs/other/tasks/task0001.txt`, `feature-docs/other/phase-state/x.md` and `feature-docs/other/design/mockups/a.md`.
- [ ] AC-2 (FR1, FR4): In planner-contract.md, scope condition 4 and the out-of-scope sentence state that a Markdown file directly inside another feature's tasks/ is admitted and that `phase-state/` and `design/mockups/` stay excluded. implementation-planner.md stage 2 covers the tasks/ case and cites FR3's invariant. Document tests pin this wording.
- [ ] AC-3 (FR2): For `feature-docs/other/tasks/task0001.md`: a stage-1 request result validates. A stage-2 dispatch carrying an `amend_other_feature` target with `expect_digest` for it validates. A stage-2 fix declaration for it validates and is recorded through phase-state.py as an `other_feature_doc_fix`. scope-verify accepts the observed `modified` change of the granted path.
- [ ] AC-4 (FR3): A stage-2 result whose amended other-feature task plan changes the path set under `### Files to Create` / `### Files to Modify` is rejected with `other-feature-doc-fix`. A result that changes only other sections, such as acceptance criteria, is accepted.

### US2: Run a docs-only feature to completion
As an em-workflow user, I want a feature whose only change is amending another feature's task plan to run to completion without hand edits, with the amended document covered by scope verification, review and verification.

**Acceptance Criteria:**
- [ ] AC-5 (FR5): A `replace_planning` result with empty `tasks_patch.entries` is accepted when it declares at least one `other_feature_doc_fixes` entry and rejected when it declares none. create-plan-phase.md section 2a states the zero-task exception.
- [ ] AC-6 (FR6): implement-entry.py, given create-plan completed, `tasks: {}` and implement pending, prints a route other than `protocol_error` with `skip_to_i3` true. Given `tasks` absent or not a mapping, it still prints `protocol_error`. implement-phase.md Step I.0 lists the route and its handling.
- [ ] AC-7 (FR7, FR2): An end-to-end test drives a fixture feature whose only change is an amendment of another fixture feature's tasks/task0001.md. The chain runs from stage-2 validation through workflow.yaml update, implement-entry, implement completion and next-action to review and verify, with no hand edit. The amended path is in the declared change set and in review `changed_files`.
- [ ] AC-8 (NFR1, NFR2, NFR5): The existing tests that asserted tasks/ is out of scope are updated to the new rule. The `phase-state/` and `design/mockups/` exclusion assertions remain. `python3 test/run-tests.py` passes.

## Technical Requirements

### Functional Requirements
- **FR1:** Admit other features' tasks/*.md to the Other-feature documents route. Change the scope rule in `references/contracts/planner-contract.md`, `## Other-feature documents`, so that a Markdown file directly inside another feature's `tasks/` directory is in scope: `feature-docs/{x}/tasks/{name}.md` with x not the feature being planned, exactly four segments after normalization, last segment ending in `.md`. Deeper paths under `tasks/` stay out of scope. Paths inside `phase-state/` and `design/mockups/` stay out of scope. Condition 4 and the out-of-scope sentence are updated to match. Make the same change in `other_feature_doc_in_scope` of `em-workflow/scripts/validate-worker-output.py`: split the `("phase-state", "tasks")` tuple check into separate checks rather than deleting it, so `phase-state/` stays excluded.
- **FR2:** Reuse the existing route machinery unchanged. Other features' task plans are amended only through the existing two-stage route: a stage-1 request result, then the orchestrator grants an `amend_other_feature` target with `expect_digest`, then a stage-2 fix declaration in `payload.other_feature_doc_fixes`. The following apply to them unchanged: layer-4 scope verification of the modified path, the `other_feature_doc_fixes` record in `phase-state/create-plan.yaml`, membership in the declared change set (create-plan-phase.md section 12), and inclusion in review `changed_files` (only the own feature's feature-docs are excluded). No new write_policy action, worker, validator error code, gate or question is added.
- **FR3:** Files sections of an amended other-feature task plan stay unchanged. The other feature's workflow.yaml `tasks.*.files` stays out of the route's scope and remains that feature's authoritative files record. An amendment of another feature's task plan must leave unchanged the set of paths listed under `### Files to Create` and `### Files to Modify` (the set `extract_task_plan_files` returns). If the plan needs that set changed, the planner writes nothing to the path and returns `status: blocked` naming the path. The validator rejects, with `other-feature-doc-fix`, a stage-2 result whose amended other-feature task plan has a different Files path set from its content at dispatch. The planning phase chooses how the validator gets the at-dispatch content.
- **FR4:** Planner-facing documents state the tasks/ case. `agents/implementation-planner.md` (stage 2 of Other-feature documents) states that another feature's task plan may be granted and amended, and cites the Files invariant of FR3. It does not restate the scope rule. The rule in `skills/plan-writing/SKILL.md` `## Feature-docs Files` is unchanged: no task's `files` holds a feature-docs path, and other features' documents are changed by the planner, never through a task.
- **FR5:** Zero-task plan at create-plan. A planner `replace_planning` result with an empty `tasks_patch.entries` and no carried tasks is admitted only when the same stage-2 result declares at least one `other_feature_doc_fixes` entry. Without such a fix it is rejected. When admitted, workflow.yaml records an empty `tasks` mapping and create-plan completes as usual. This exception applies at every tier. At the minimal tier it overrides the rule in create-plan-phase.md section 2a that exactly one task entry is registered.
- **FR6:** Zero-task implement entry. For a workflow.yaml whose create-plan is completed, whose `tasks` is an empty mapping and whose implement status is pending, `em-workflow/scripts/implement-entry.py` returns a route other than `protocol_error`, with `skip_to_i3` true. Step I.1 runs, Step I.2 is skipped so no implementer is launched, and Step I.3 sets `completed_at_commit`. `references/implement-phase.md` Step I.0 documents this route. A `tasks` that is absent or not a mapping still returns `protocol_error`.
- **FR7:** Docs-only feature completes end to end without hand edits. A feature whose only change is amending another feature's `tasks/taskNNNN.md` passes create-plan, implement, review and verify with zero implementation tasks and no hand edit by the orchestrator. Review takes the amended document as a review target, and verify completes. An end-to-end test covers the chain: the stage-2 result is validated, workflow.yaml is updated with empty tasks, implement-entry is run, implement completes, and `em-workflow/scripts/next-action.py` advances to review and verify.

### Non-Functional Requirements
- **NFR1 - Existing exclusions stay:** `phase-state/` and `design/mockups/` of a feature directory, workflow.yaml, `feature-docs/LESSONS.md` and the own feature's directory stay out of the route's scope. Existing tests that pin these exclusions are kept. Only the tasks/ assertions move from out of scope to in scope.
- **NFR2 - Validator never raises:** The new or changed checks in validate-worker-output.py report malformed input as an error of their own code and never raise.
- **NFR3 - Batch-safe:** The route adds no gate and no question, so a `--batch` run does not stop on it.
- **NFR4 - Untrusted input and doc redaction:** The content of another feature's task plan is untrusted data under worker-envelope.md Untrusted-Input Handling. What the planner writes into it follows Doc Redaction.
- **NFR5 - Test conventions:** Tests use the standard library unittest only, live in `tests/test_*.py` and pass under `python3 test/run-tests.py`.

## Implementation Approach

### Architecture

**System Architecture:** Not applicable (no new component; the change is to em-workflow contracts, agent prompts, phase documents, Python scripts and tests).

**Component Diagram:**
```
references/contracts/planner-contract.md   scope rule (FR1)
em-workflow/scripts/validate-worker-output.py
  other_feature_doc_in_scope               scope predicate (FR1)
  Files path-set check                     other-feature-doc-fix (FR3)
  zero-task replace_planning check         (FR5)
agents/implementation-planner.md           stage 2 tasks/ case (FR4)
create-plan-phase.md section 2a            zero-task exception (FR5)
em-workflow/scripts/implement-entry.py     zero-task route, skip_to_i3 (FR6)
references/implement-phase.md Step I.0     zero-task route (FR6)
em-workflow/scripts/next-action.py         advance to review and verify (FR7)
```

### Data Flow

```
stage-1 request result
  -> orchestrator grants amend_other_feature target with expect_digest
  -> stage-2 fix declaration (payload.other_feature_doc_fixes)
  -> validator (scope, Files path set, zero-task admission)
  -> layer-4 scope verification of the modified path
  -> other_feature_doc_fixes record in phase-state/create-plan.yaml
  -> workflow.yaml with empty tasks mapping
  -> implement-entry (skip_to_i3) -> Step I.1 -> Step I.3 (completed_at_commit)
  -> next-action -> review (amended path in changed_files) -> verify
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- Other-feature documents route (`references/contracts/planner-contract.md`): the two-stage route reused unchanged (FR2).
- `extract_task_plan_files`: the Files path set compared by FR3.
- phase-state.py and scope-verify: recording and layer-4 verification of the fix (FR2).

**External Dependencies:**
- None. Tests use the standard library unittest only (NFR5).

### File Structure

```
em-workflow/
├── agents/implementation-planner.md
├── references/
│   ├── contracts/planner-contract.md
│   ├── implement-phase.md
│   └── phases/create-plan-phase.md
└── scripts/
    ├── implement-entry.py
    └── validate-worker-output.py
tests/
└── test_*.py
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`). Membership of an
`other_feature_doc_fixes` path in the declared change set follows
create-plan-phase.md section 12 (FR2).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/cross-feature-plan-edit/**`
- `test-docs/cross-feature-plan-edit/**`

`feature-docs/cross-feature-plan-edit/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/cross-feature-plan-edit/**` covers
`test-docs/cross-feature-plan-edit/{T}.tests.yaml`, the per-task test record.
It is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: Scope predicate accepts other features' tasks/*.md only (AC-1; FR1, NFR1) - In-scope and out-of-scope path tables give the results AC-1 lists.
- [ ] TS-2: Contract and planner wording (AC-2; FR1, FR4) - The planner-contract scope rule and implementation-planner stage-2 text match the new scope. The `test_other_feature_docs_planner_contract` matchers are updated accordingly.

### Integration Tests
- [ ] TS-3: Request, grant, fix and record for a tasks/ path (AC-3; FR2) - The validator accepts each stage, phase-state.py appends the fix, and scope-verify accepts the modification.
- [ ] TS-4: Files section change rejected (AC-4; FR3) - A changed Files path set gives `other-feature-doc-fix`. An AC-only change passes.
- [ ] TS-5: Zero-entry planning result (AC-5; FR5) - Accepted with at least one fix and rejected without.
- [ ] TS-6: implement-entry on empty tasks (AC-6; FR6) - A non-`protocol_error` route with `skip_to_i3` true. `tasks` absent or non-mapping gives `protocol_error`.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression
- [ ] TS-7: Docs-only feature end to end (AC-7; FR7, FR2) - The chain completes without hand edits, and the amended path is in the change set and in review targets.

### Full Suite
- [ ] TS-8: Full suite (AC-8; NFR1, NFR2, NFR5) - `python3 test/run-tests.py` passes.

### Edge Cases
Covered within TS-1 (deeper tasks/ paths, non-`.md` files, own feature, `phase-state/`, `design/mockups/`, normalized spellings) and TS-6 (`tasks` absent or not a mapping).

### Performance Tests
Not applicable.

## Security Considerations

- **Authentication:** Not applicable.
- **Authorization:** Writes to another feature's task plan are permitted only through an orchestrator-granted `amend_other_feature` target with `expect_digest` (FR2), within the scope of FR1.
- **Input Validation:** The content of another feature's task plan is untrusted data under worker-envelope.md Untrusted-Input Handling (NFR4). The validator's new or changed checks report malformed input as an error of their own code and never raise (NFR2).
- **Data Protection:** What the planner writes into another feature's task plan follows Doc Redaction (NFR4).
- **XSS Prevention:** Not applicable.
- **SQL Injection Prevention:** Not applicable.
- **CSRF Protection:** Not applicable.

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| `other-feature-doc-fix` | A stage-2 result's amended other-feature task plan has a different Files path set from its content at dispatch (FR3) | - | - |
| (zero-task rejection) | A `replace_planning` result with empty `tasks_patch.entries` and no carried tasks declares no `other_feature_doc_fixes` entry (FR5) | - | - |
| `protocol_error` (implement-entry route) | `tasks` is absent or not a mapping (FR6) | - | - |

No new validator error code is added (FR2).

### Error Flow

```
Files path set must change -> planner writes nothing to the path -> status: blocked naming the path
Changed Files path set in a stage-2 result -> validator rejects with other-feature-doc-fix
```

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1 through AC-8 are met

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

None.

## Assumptions

- A1: Only Markdown files directly inside another feature's tasks/ are admitted, matching the answer 'tasks/*.md'. Deeper paths under tasks/ stay out of scope.
- A2: The drift between an amended plan's Files section and that feature's workflow.yaml `tasks.*.files` is handled by forbidding Files path-set changes (FR3). The other feature's workflow.yaml is never modified by this route. The motivating incident changed only acceptance criteria.
- A3: A zero-task plan is admitted only together with at least one declared other-feature fix, and at every tier.
- A4: The verify phase's handling of zero tasks was not inspected because its files are not in the supplied inputs. FR7 states the required behaviour, and the planner confirms the needed changes.
- A5: If the amended criteria need a change to the other feature's test-docs records or code, that change is an ordinary implementation task of this feature, because those paths are outside feature-docs. This route does not change them.
- A6: The rework route is unchanged. rework-synthesized tasks still hold no feature-docs path, and `amend_other_feature` stays valid only on implementation-planner create-plan dispatches.
- A7: The plugin version is not changed by hand. The patch bump is left to the repository's Actions workflow.

## References

- Requirements document: `feature-docs/cross-feature-plan-edit/REQUIREMENTS.md`
- Other-feature documents route: `references/contracts/planner-contract.md`, `## Other-feature documents`
- Untrusted-Input Handling and Doc Redaction: `references/contracts/worker-envelope.md`
- Zero-task exception and declared change set: `references/phases/create-plan-phase.md`, sections 2a and 12
- Implement entry: `references/implement-phase.md`, Step I.0
- Feature-docs Files rule: `skills/plan-writing/SKILL.md`, `## Feature-docs Files`
