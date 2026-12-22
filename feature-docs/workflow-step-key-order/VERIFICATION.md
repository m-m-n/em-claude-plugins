# Verification Document: workflow-step-key-order

## Overview
**Feature**: workflow-step-key-order / **SPEC.md**: `feature-docs/workflow-step-key-order/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/workflow-step-key-order/IMPLEMENTATION.md`

## Build Verification
- Command: none. `project.components.main.build_command` in workflow.yaml is empty.
- Expected: not applicable.

## Test Verification
- Command: `python3 test/run-tests.py`
- Focused command: `python3 -m unittest tests.test_workflow_transition tests.test_workflow_transition_ops`
- Coverage target: no coverage tool is configured. Every scenario below maps to at least one test in `tests/test_workflow_transition_ops.py`.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `--op start` on the reported form. The create-spec, design (skipped) and create-plan steps have alphabetically sorted keys: `- artifacts:` with its block-list items at the direct-key indent, then `completed_at_commit`, `id`, `skipped_reason` and `status` as each step has them. The implement step starts with `- id: implement`, and tasks is `tasks: {}` | One commit, stop_reason null. Only the implement step differs: `status: in_progress` and an added `base_commit:` holding the captured tip. The sorted steps are byte-identical. At base_commit the same test stops with write_failed | Unit (child process) |
| TS-2 | Same as TS-1, with a block-form `tasks:` section holding registered pending tasks, so queue-state.py runs | Committed true, stop_reason null. Only the implement step's edited and added lines differ | Unit (child process) |
| TS-3 | `--op routeback` on an admissible fixture whose create-plan step starts with `- artifacts:` | The create-plan status line becomes `status: needs_update`, and the step has exactly one `status` key | Unit (child process) |
| TS-4 | `--op start` with the implement step written as `- base_commit: <sha>` / `id: implement` / `status: pending`; as `- status: pending` / `id: implement`; and as `- status: failed` / `id: implement` / `base_commit: <sha>` / `failed_kind: decision` | The sha is kept with no second `base_commit`. The list-item line is rewritten to `- status: in_progress`, keeping the dash and the spaces after it. A list-item `status: failed` is read as the prior status, so `failed_kind: null` is written | Unit (child process) |
| TS-5 | The FR3 forms, one subtest each: no direct `id`; two direct `id` keys; `id` only nested deeper than the direct keys; `id` only in a block-scalar body; `id` only in a multi-line quoted value body; a quoted `id` on a later line; a flow-mapping item; a duplicate step id | Each stops with write_failed, with no commit and no worktree change. stdout is the four-key document only, and a marker text in the unreadable step appears in neither stdout nor stderr | Unit (child process) |
| TS-6 | The existing suites run unchanged | The focused command reports no failure. `python3 test/run-tests.py` has no new failure compared with base_commit. No existing id-first fixture changes | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; TS-1 to TS-6 pass |
| SC-2 | All test scenarios pass | Focused command and `python3 test/run-tests.py` |
| SC-3 | Performance meets specified goals | Not applicable: SPEC.md sets no performance goal |
| SC-4 | Security requirements are satisfied | TM-1 and TM-2 below (NFR3) |
| SC-5 | Documentation is complete | IMPLEMENTATION.md, VERIFICATION.md, THREAT-MODEL.md and the task plan exist. No other document changes (NFR2) |
| SC-6 | Code review is completed | The review phase completes with no open finding |
| SC-7 | SPEC.md AC-1 to AC-6 are all satisfied | TS-1 to TS-6 pass |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-4 |
| FR3 | task0001 | TS-5 |
| FR4 | task0001 | TS-6 (existing id-first suites unchanged and passing) |
| FR5 | task0001 | TS-1 (stops with write_failed at base_commit, passes after the change) |
| NFR1 | task0001 | TS-1 (byte comparison), TS-6 (the standard-library-only import check) |
| NFR2 | task0001 | TS-6, plus the changed-file list against base_commit, which holds only `em-workflow/scripts/workflow-transition.py` and `tests/test_workflow_transition_ops.py` |
| NFR3 | task0001 | TS-5 (output assertions) |

## Manual Testing (E2E Not Possible)
No manual scenario is needed: TS-1 reproduces the reported incident automatically.

## Performance / Security Verification
- TM-1: only lines outside multi-line value bodies, at exactly the direct-key indent and not list items, are read as direct keys. An entry with no direct `id`, more than one, or an `id` value in another form stops with write_failed. Checked by TS-5: the nested, block-scalar-body and multi-line-quoted-body cases on the implement step stop with write_failed and commit nothing.
- TM-2: new unreadable cases print no workflow.yaml text. Checked by TS-5: stdout is the four-key document only, and the marker text is absent from stdout and stderr.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 6 | 6 | 0 | 0 |
| Success criteria (SC-3 not applicable) | 7 | 4 | 0 | 2 |
| Requirements coverage | 8 | 8 | 0 | 0 |
| Security (TM-n) | 2 | 2 | 0 | 0 |
