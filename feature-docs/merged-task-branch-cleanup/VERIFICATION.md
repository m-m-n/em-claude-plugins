# Verification Document: merged-task-branch-cleanup

## Overview
**Feature**: merged-task-branch-cleanup / **SPEC.md**: `feature-docs/merged-task-branch-cleanup/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/merged-task-branch-cleanup/IMPLEMENTATION.md`

## Build Verification
- Command: none (`build_command` is empty in workflow.yaml)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0
- Additional command (NFR3): `python3 em-workflow/hooks/tests/run-destructive-guard.py` — exit code 0
- Unchanged-file check (FR7, FR8, NFR3): `git diff --quiet {implement base_commit} -- em-workflow/hooks/destructive-guard.py em-workflow/hooks/tests/destructive-guard-cases.json em-workflow/hooks/tests/run-destructive-guard.py em-workflow/scripts/cleanup-task.py tests/test_cleanup_task.py` — exit code 0, where `{implement base_commit}` is workflow.yaml's `implement.base_commit`
- Coverage target: not measured (the project has no coverage tool; the changes are documents and tests)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Extract every git command from implement-phase.md's sites, the I.2.a clean re-attempt and the I.2.c route-back cleanup included, and run each through the repository's destructive-guard.py with `CLAUDE_BATCH` unset and set; run the per-site check over a sample holding an old forced form | No extracted command is `deny` or `ask`; no exclusion list remains; the sample fails, naming the site | Unit (tests/test_protocol_git_ops_pass_destructive_guard.py) |
| TS-2 | Set-aside and re-creation in a throwaway repository whose task branch has an unmerged commit and whose task worktree has uncommitted changes; the document states the same operations | `$WT_ROOT/{T}` and `em-workflow/{feature}/{T}` are free; the set-aside branch keeps the commit and the set-aside worktree keeps the changes; the new worktree starts at the integration tip; the documented commands equal the contract's operations | Integration (tests/test_task_set_aside_git.py) + Unit (tests/test_implement_phase_task_set_aside_docs.py) |
| TS-3 | n selection with `retired/{T}-1` taken by a branch only, then by a worktree path only | n = 2 in both cases; the existing occupant is unchanged | Integration (tests/test_task_set_aside_git.py) |
| TS-4 | Retry from a partial set-aside: branch only moved, then worktree only moved | The set-aside completes, the already-moved side is not moved again, and the re-creation succeeds | Integration (tests/test_task_set_aside_git.py) |
| TS-5 | Set-aside of a locked task worktree; the procedure text on failure | The non-forced move fails, nothing is forced, the task is not re-created; the text states no forced operation, no re-creation and a report entry | Integration (tests/test_task_set_aside_git.py) + Unit (tests/test_implement_phase_task_set_aside_docs.py) |
| TS-6 | FR9 rule in the worktree-task-workflow SKILL.md | The rule is present and names `git rev-parse` and `git merge-base --is-ancestor` | Unit (tests/test_worktree_skill_no_check_refs.py) |
| TS-7 | Existing suites | `tests/test_cleanup_task.py` (TestAC2MergedTaskFromAnyDirectory included) and `em-workflow/hooks/tests/run-destructive-guard.py` pass unchanged; the unchanged-file check passes; the whole discover run passes | Regression |
| TS-8 | Set-aside reporting and no automatic deletion (added at planning for FR6) | The set-aside paragraph states that the phase report lists every set-aside branch and worktree and that no procedure deletes them automatically | Unit (tests/test_implement_phase_task_set_aside_docs.py) |
| TS-9 | No home-directory path or Notion URL in the changed documents (added at planning for NFR4) | implement-phase.md and the worktree-task-workflow SKILL.md contain neither | Unit (tests/test_implement_phase_task_set_aside_docs.py, tests/test_write_rejection_parent_docs.py, tests/test_worktree_skill_no_check_refs.py) |
| TS-10 | No plugin version change in requirements, SPEC or acceptance criteria (added at planning for NFR5) | REQUIREMENTS.md, SPEC.md and every task plan's Acceptance Criteria instruct no plugin version change | Manual |
| TS-11 | Parent check of the set-aside (added at review round 1): `$WT_ROOT/retired` is a symbolic link to a directory outside `$WT_ROOT`, then a regular file, then a dangling link; the document states the check | The set-aside stops before choosing n: the task worktree stays at `$WT_ROOT/{T}` with its changes, the branch keeps its name and tip, the link target gains no entry, no git command runs after the check; the document states the check first and handles its failure like the other set-aside failures | Integration (tests/test_task_set_aside_git.py) + Unit (tests/test_implement_phase_task_set_aside_docs.py) |
| TS-12 | Pre-launch set-aside failure record (added at review round 1): the helper with reason `set-aside-failed`; a task whose only journal event is that record while another task launched and merged; the document's record, write-set part and terminal condition | The helper appends one `failed` line over no event or a last `failed` event and writes nothing over `launched` or `merged`; the stop hook does not block naming the task (status `failed` or `pending`) while it does for a task with no event; the launch guard admits a later launch; the document states the invocation, its point and the set-aside-failed part of the launch-state write set | Unit (tests/test_journal_append_failed.py, tests/test_set_aside_failure_queue_state.py, tests/test_implement_phase_task_set_aside_docs.py) |
| TS-13 | Retry of a task whose set-aside failed (added at review round 1) | The document states that its Step I.2.c retry, interactive and batch, is the Clean re-attempt that completes a partial set-aside before re-creation, never the same-worktree reuse; no sentence makes Step A.6 the way back; the same-worktree bullet and the Step A.6 paragraph are byte-identical to base_commit | Unit (tests/test_implement_phase_task_set_aside_docs.py) |

## Code Quality Verification
- Format: none (`format_command` is empty) / Static analysis: none

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The I.2.a clean re-attempt and the I.2.c route-back cleanup contain none of the four forced forms and describe the set-aside | TS-1, TS-2 (document half) |
| AC2 | Every git command extracted from implement-phase.md passes destructive-guard with and without `CLAUDE_BATCH` | TS-1 |
| AC3 | The extraction test has no exclusion list and covers both regions | TS-1 |
| AC4 | The set-aside as written frees the names, keeps commits and changes, and the re-creation succeeds | TS-2 |
| AC5 | The sequence number is free in both namespaces | TS-3 |
| AC6 | A partial set-aside completes on retry | TS-4, TS-13 |
| AC7 | A failed non-forced set-aside forces nothing, re-creates nothing, and is recorded | TS-5, TS-11, TS-12 |
| AC8 | The FR9 rule is in the skill and tested | TS-6 |
| AC9 | Existing cleanup and guard suites pass unchanged; guard files have no diff | TS-7 |
| AC10 | `python3 -m unittest discover -s tests` passes | TS-7 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0003, task0004 | TS-1, TS-2, TS-3, TS-11 |
| FR2 | task0001, task0003, task0005 | TS-1, TS-2, TS-13 |
| FR3 | task0001 | TS-1, TS-7 |
| FR4 | task0001, task0003, task0005 | TS-4, TS-13 |
| FR5 | task0001, task0003, task0004, task0005 | TS-5, TS-11, TS-12, TS-13 |
| FR6 | task0001 | TS-8 |
| FR7 | task0001 | TS-7 |
| FR8 | task0001 | TS-7 |
| FR9 | task0002 | TS-6 |
| FR10 | task0001, task0002 | TS-1, TS-6, TS-7 |
| NFR1 | task0001, task0002, task0003, task0004, task0005 | TS-7 |
| NFR2 | task0003, task0004, task0005 | TS-2, TS-3, TS-4, TS-5, TS-11, TS-12 |
| NFR3 | task0001 | TS-7 |
| NFR4 | task0001, task0002, task0004, task0005 | TS-9 |
| NFR5 | (none — a constraint on the planning documents themselves) | TS-10 |

## Manual Testing (E2E Not Possible)
- [ ] TS-10: read REQUIREMENTS.md, SPEC.md and the Acceptance Criteria of every task plan; none instructs a plugin version change.
- [ ] Read Step I.2.a's set-aside paragraph and Step I.2.c's route-back cleanup end to end: every placeholder is defined in implement-phase.md, the order of the operations (parent check first), the failure handling, the set-aside failure record with its launch-state write-set part, the retry of a set-aside-failed task in Step I.2.c, and the report entries can be followed without another document.

## Performance / Security Verification (if applicable)
- TM-1: message is data, no forced or alternative command — the set-aside paragraph states it (tests/test_implement_phase_task_set_aside_docs.py, TS-5 document half); review confirms no sentence of either region invites running a command taken from git's output.
- TM-2: n free in both namespaces, chosen afresh — TS-3 and the n-rule statement checked by tests/test_implement_phase_task_set_aside_docs.py.
- TM-3: a locked worktree surfaces as a reported failure — TS-5 (the move fails, nothing is forced, no re-creation; the text names the report fields); a link or a non-directory at `$WT_ROOT/retired` surfaces the same way before anything moves — TS-11.
- TM-4: no home-directory path or Notion URL in implement-phase.md, workflow-schema.md, em-workflow/README.md or the worktree-task-workflow SKILL.md — TS-9.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Unit (document tests, extraction test, helper and hook tests) | 6 (TS-1, TS-6, TS-8, TS-9, TS-12, TS-13) | 6 | 0 | 0 |
| Integration (git, throwaway repositories) | 5 (TS-2, TS-3, TS-4, TS-5, TS-11) | 5 | 0 | 0 |
| Regression | 1 (TS-7) | 1 | 0 | 0 |
| Security (TM-n) | 4 (TM-1, TM-2, TM-3, TM-4) | 4 | 0 | 1 (TM-1 review) |
| Manual | 2 (TS-10, procedure read-through) | 0 | 0 | 2 |
