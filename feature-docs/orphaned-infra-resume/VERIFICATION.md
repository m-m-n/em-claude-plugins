# Verification Document: orphaned-infra-resume

## Overview
**Feature**: orphaned-infra-resume / **SPEC.md**: `feature-docs/orphaned-infra-resume/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/orphaned-infra-resume/IMPLEMENTATION.md`

The feature changes protocol documents and their document-invariant tests
only. This document covers verification after all five tasks are merged into
the integration branch (task0005 is the review round 1 rework task).

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0. Every new module `tests/test_orphaned_infra_resume_*.py`
  is discovered and passes.
- Coverage target: not measured (document-invariant tests). Every Acceptance
  Criterion of tasks task0001 to task0005 maps to at least one test method.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Batch: a task fails with journal reason `orphaned`, is retried once, and fails again with `orphaned` | `implement-phase.md` Step I.2.c's batch paragraph states that the abort writes `failed_kind: infra` (every task in the classified set externally caused: each task reconciled `failed` and each task workflow.yaml reports as `status: failed`). The abort terminal-commit exception and both batch documents no longer name a fixed `decision` value | Unit (`test_orphaned_infra_resume_abort_classification.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-2 | Same as TS-1, with `infra_resume.rounds` < `cap` | The develop skill's auto-resume block applies to the batch run's own abort, including the same run's next Step B evaluation. Its write set (implement → pending, failed_kind → null, rounds +1, one commit before the phase) is unchanged and it does not stop | Unit (`test_orphaned_infra_resume_skill_block.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-3 | Resumed implement phase: the externally caused task's pre-resume retry record is still in `tasks.{T}.notes`, and nobody edited `notes` | Step I.2.c's **Retry after an infra auto-resume** paragraph states that a record naming an earlier round is not counted, so one more automatic retry is dispatched on the kept worktree. The develop skill and batch-mode.md cite Step I.2.c for it | Unit (`test_orphaned_infra_resume_retry_round.py`, `test_orphaned_infra_resume_skill_block.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-4 | Second failure where one of the failed tasks has a decision-type cause | Batch paragraph and batch-mode.md row state `failed_kind: decision`. Control returns through stop condition 3 with the existing `implement-second-failure` precedence | Unit (`test_orphaned_infra_resume_abort_classification.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-5 | A failed task whose `notes` begins with `report-name-write-rejected:` | No retry in any round, `decision`, marker kept: it is checked first, never read as a retry record, and never removed or ignored | Unit (`test_orphaned_infra_resume_retry_round.py`, `test_orphaned_infra_resume_abort_classification.py`) |
| TS-6 | `rounds` == `cap` | The develop skill's step 5 is unchanged and stays on the path: stop condition 3, the report names the cap, no workflow.yaml write. batch-terminal-line.md keeps the existing binding: no new code or row | Unit (`test_orphaned_infra_resume_skill_block.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-7 | Second failure with journal reason `stale-launched` | Classified the same as `orphaned`: both reasons are named in the batch paragraph and in the batch-mode.md row | Unit (`test_orphaned_infra_resume_abort_classification.py`, `test_orphaned_infra_resume_batch_docs.py`) |
| TS-8 | Interactive abort phase and stop | Unchanged. The interactive abort-phase option bullet, the develop skill's step 3 and the Same-cause block are byte-identical to the base revision | Unit (`test_orphaned_infra_resume_abort_classification.py`, `test_orphaned_infra_resume_retry_round.py`, `test_orphaned_infra_resume_skill_block.py`) |
| TS-9 | Batch second failure where the failure is held by only one of the two sources: a task workflow.yaml reports as `status: failed` (failed or malformed report) whose reconciled state is not `failed` and which has no journal `failed` event, next to a task whose journal last event is `failed` with reason `orphaned` | Step I.2.c's batch paragraph classifies over the union of every task reconciled `failed` and every task workflow.yaml reports as `status: failed`, says the two can diverge and cites Step I.2.b step 3, so the workflow.yaml-only task is classified and the abort writes `failed_kind: decision`. batch-mode.md's `implement.failed-task` row names the same two members. A variant that drops either member fails the matchers | Unit (`test_orphaned_infra_resume_abort_classification.py`, `test_orphaned_infra_resume_batch_docs.py`) |

## Code Quality Verification
- Format: none (`format_command` is empty) / Static analysis: none configured
- New test modules import only the Python standard library (NFR3), as
  checked by the modules' own tests or by review.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; every FR has a task and a passing TS |
| SC-2 | All test scenarios pass | `python3 -m unittest discover -s tests` exits 0 |
| SC-3 | Documentation is complete | Manual cross-document read-through below |
| SC-4 | Code review is completed | Review phase result |
| SC-5 | `python3 -m unittest discover -s tests` passes (US1 AC3, NFR3) | Same command, exit code 0 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0004, task0005 | TS-1, TS-4, TS-5, TS-7, TS-9 |
| FR2 | task0003 | TS-2 |
| FR3 | task0002 | TS-3, TS-5 |
| FR4 | task0003, task0004 | TS-6 |
| FR5 | task0001, task0002, task0003 | TS-8 |
| FR6 | task0001, task0003, task0004, task0005 | TS-1, TS-2, TS-4, TS-6 |
| FR7 | task0001, task0002, task0003, task0004, task0005 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6, TS-7, TS-9 |
| NFR1 | task0001, task0002, task0003, task0004, task0005 | TS-2, TS-6 (no new code, row, `gate_id` or `workflow.yaml` key; reason-code table still 13 codes, coverage table still 14 rows) |
| NFR2 | task0003 | TS-2 (write set and its single pre-phase commit byte-identical) |
| NFR3 | task0001, task0002, task0003, task0004, task0005 | TS-1 to TS-9 (each new module: stdlib only, normalized exact wording, negative proofs, non-vacuity guards) |
| NFR4 | task0001, task0002, task0003, task0004, task0005 | TS-8, plus the full suite passing and the diff inspection under Manual Testing |

## Manual Testing (E2E Not Possible)
- [ ] Cross-document read-through of the integrated chain. Check that the
  four documents agree end to end:
  - implement-phase.md Step I.2.c's batch paragraph sends an `infra` value to
    the develop skill's auto-resume block;
  - that block's step 4 accepts the batch run's own abort;
  - the **Retry after an infra auto-resume** paragraph grants the retry;
  - batch-mode.md's `implement.failed-task` row and batch-terminal-line.md's
    Precedence paragraph summarize the same chain without contradicting it.

  No document may still state that the batch second-failure abort always
  writes `decision`, or that batch-originated failures never reach the
  auto-resume branch.
- [ ] Diff inspection for NFR4. In every existing test module the feature
  touched, only pinned literals, digests and comments changed:
  - no assertion removed or loosened;
  - no module deleted;
  - no test method renamed, so every test ID referenced from
    `test-docs/**/*.tests.yaml` still resolves.
- [ ] Diff inspection for NFR1. Across the diff, no new `gate_id`, stop reason
  code, coverage row or `workflow.yaml` key appears.

## Performance / Security Verification (if applicable)
- TM-1: The classification fails closed. The classified set is the union of
  every task reconciled `failed` and every task workflow.yaml reports as
  `status: failed`. `infra` is written only when every task in that set has a
  journal last event `failed` with reason `orphaned` or `stale-launched` and
  no task carries the marker. Everything else is `decision`, including a task
  that only workflow.yaml records as failed, and no other signal is read.
  Checked by:
  - `test_orphaned_infra_resume_abort_classification.py` (task0001 AC-1,
    AC-2; task0005 AC-1, AC-2): positive matchers on the batch paragraph,
    negative proofs on the pre-change paragraph, on variants that drop a
    reason or add an exit-code signal, and on variants that drop either
    member of the union;
  - `test_orphaned_infra_resume_batch_docs.py` (task0005 AC-3): the
    `implement.failed-task` row names both members.
- TM-2: Automatic resumes and retries are bounded. The count advances only
  through the single pre-phase auto-resume write set, at most one automatic
  retry is granted per externally caused task per round, and at the cap the
  run stops via stop condition 3 with no write. Checked by:
  - `test_orphaned_infra_resume_retry_round.py` (task0002 AC-5);
  - `test_orphaned_infra_resume_skill_block.py` (task0003 AC-3): the step 5
    byte pin and the step order.
- TM-3: The write-rejection marker wins in every round. It is checked first,
  never read as a retry record, gets no retry, and is never removed or
  ignored, and the abort writes `decision`. Checked by:
  - `test_orphaned_infra_resume_retry_round.py` (task0002 AC-4);
  - `test_orphaned_infra_resume_abort_classification.py` (task0001 AC-2).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-9) | 9 | 9 | 0 | 0 |
| Success criteria | 5 | 3 | 0 | 2 |
| Requirements coverage (FR1-FR7, NFR1-NFR4) | 11 | 11 | 0 | 0 |
| Manual checks (chain read-through, NFR4 diff, NFR1 diff) | 3 | 0 | 0 | 3 |
| Security (TM-1, TM-2, TM-3) | 3 | 3 | 0 | 0 |
