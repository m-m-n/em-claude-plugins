# Verification Document: interrupted-planner-plan-repair

## Overview

- **Feature**: a `--batch` resume of create-plan adopts the plan files an interrupted planner run wrote, so that the planner can repair them
- **SPEC.md**: `feature-docs/interrupted-planner-plan-repair/SPEC.md`
- **IMPLEMENTATION.md**: `feature-docs/interrupted-planner-plan-repair/IMPLEMENTATION.md`

This document describes the integrated verification. Task-level criteria are in
the task plans.

## Build Verification

No build command is defined for this project.

## Test Verification

- **Command**: `python3 test/run-tests.py`, from the repository root
- **Expected**: exit code 0
- **New test modules**: `tests/test_plan_adoption.py`, `tests/test_plan_adoption_procedure_docs.py`, `tests/test_plan_adoption_phase_state_docs.py`

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|---|---|---|---|
| TS-1 | The last run is `dispatched`, and untracked plans with a format violation exist (`IMPLEMENTATION.md` and part of `tasks/`) | All are recognized, with the current digest and the interrupted run's request_id | Script test, real git repository |
| TS-2 | The plan was added in the commit that moved the interrupted run to `failed`, and the next run is `blocked` with the current digest | The plan is recognized with the interrupted run's request_id | Script test, real git repository |
| TS-3 | Untracked plan; the last run is not `dispatched`, or has no `dispatch_digest_inputs`, or its map has the path | Not recognized in each case | Script test, real git repository |
| TS-4 | Carried-over state with one condition removed at a time: the interrupted run's status; a later run's digest; a later run's missing map; an `artifacts` record; an adding commit that does not change phase-state | Not recognized in each case | Script test, real git repository |
| TS-5 | A person corrects and commits the plan after the carry-over, and the next run holds the corrected digest | Not recognized | Script test, real git repository |
| TS-6 | `TASK.md`, a file in a directory under `tasks/`, a name under `tasks/` that is not a task plan name, another feature's plan; untracked and tracked | None is recognized | Script test, real git repository |
| TS-7 | A recognizable untracked plan together with an unrelated untracked file, or with an uncommitted change to a tracked file | Nothing is recognized and the blocking paths are returned | Script test, real git repository |
| TS-8 | Clean worktree with one file that satisfies FR3 and one file a person added in a separate commit | Only the former is recognized | Script test, real git repository |
| TS-9 | Git state and file contents before and after the run, in each state | They are the same | Script test, real git repository |
| TS-10 | Broken phase-state, wrong phase or feature, or a directory that is not a git worktree | Failure and no recognized file | Script test |
| TS-11 | The candidate or `tasks/` is a symlink; an untracked file name contains shell special characters | Not recognized; the name is returned as a blocking path without side effects | Script test, real git repository |
| TS-12 | The returned digest and the output of `artifact-digest.py` | They are equal | Script test |
| TS-13 | `create-plan-phase.md` | It defines the call, `--batch` only, the position, the content of the one commit, and the handling when files are not recognized or the script fails | Document test |
| TS-14 | `phase-state.md` | It defines the `artifacts` recording by the adoption, the trigger from `dispatched` to `failed`, and `active_request_id` back to null | Document test |
| TS-15 | Records built from the script's result are written with `phase-state.py` | They are accepted, the last `artifacts` record matches the current digest, and the interrupted run is `failed` | Integration test |
| TS-16 | The whole test suite | It passes | Whole suite |

## Code Quality Verification

No format or lint command is defined for this project. The whole suite includes
the repository's own checks of the plugin's scripts and documents.

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|---|---|---|
| AC-1 | An interrupted plan left untracked is adopted before the dispatch and create-plan can complete | TS-1, TS-13, TS-15; the resume itself is read through in Manual Testing |
| AC-2 | A plan carried over without a record is adopted and create-plan can complete | TS-2, TS-13, TS-15; the resume itself is read through in Manual Testing |
| AC-3 | An untracked file that lacks one of FR2 (a) to (d) is not recognized | TS-3, TS-6, TS-11 |
| AC-4 | A tracked file that lacks one of FR3 (a) to (f) is not recognized | TS-4, TS-5, TS-6, TS-11 |
| AC-5 | One commit holds the files and all records, before the dispatch | TS-13, TS-14 |
| AC-6 | A file that is not a target path is not recognized | TS-6 |
| AC-7 | Another change or untracked file stops the adoption and the commit, and is reported | TS-7, TS-13 |
| AC-8 | A file written or changed by someone else is not recognized and stays as it is | TS-5, TS-8, TS-13 |
| AC-9 | The decision is made per file | TS-8, TS-13 |
| AC-10 | The script changes nothing | TS-9 |
| AC-11 | Invalid input or a git or read failure returns no recognized file, and the documents state how processing continues | TS-10, TS-13 |
| AC-12 | Adoption applies only to `--batch`; interactive handling does not change | TS-13 |
| AC-13 | Both documents define the procedure, the position and the recording rules | TS-13, TS-14 |
| AC-14 | The FR9 tests exist, fail before the fix and pass after it | The implement phase's test records under `test-docs/interrupted-planner-plan-repair/`, and TS-1 to TS-15 |
| AC-15 | The existing decision rules are the same as before | TS-16, and the comparison with the base commit under Manual Testing |
| AC-16 | A symlink is not recognized, and a special file name is never run as a command | TS-11 |
| AC-17 | The digest equals the output of `artifact-digest.py` | TS-12 |
| AC-18 | `python3 test/run-tests.py` passes | TS-16 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|---|---|---|
| FR1 | task0001, task0002 | TS-1, TS-2, TS-15 |
| FR2 | task0001 | TS-1, TS-3 |
| FR3 | task0001 | TS-2, TS-4, TS-5 |
| FR4 | task0001, task0002, task0003 | TS-13, TS-14, TS-15 |
| FR5 | task0001 | TS-6 |
| FR6 | task0001, task0002 | TS-5, TS-7, TS-8 |
| FR7 | task0001, task0002 | TS-9, TS-10 |
| FR8 | task0002, task0003 | TS-13, TS-14 |
| FR9 | task0001, task0002, task0003 | TS-1, TS-2 |
| NFR1 | task0002, task0003 | TS-16 |
| NFR2 | task0001, task0002 | TS-11 |
| NFR3 | task0001 | TS-12 |
| NFR4 | task0001, task0002, task0003 | TS-16 |

## E2E Testing

None. The project has no E2E command, and no automated test runs a real
`--batch` resume.

## Manual Testing (E2E Not Possible)

- [ ] Compare sections 2 and 3 of `em-workflow/references/phases/create-plan-phase.md`, and `em-workflow/references/phase-state.md`, with their text at the base commit. Follow the two starting states of AC-1 and AC-2 through the procedure and confirm that each reaches the existing planning-lineage rule with a matching last `artifacts` record. Confirm that each outcome (recognized, blocking, not recognized, script failure, recording failure, exit 4) has exactly one next step, and that interactive execution, the case without `phase-state/create-plan.yaml` and section 13 read the same as before.
- [ ] Confirm from the change set that `spec-writer-contract.md`, `batch-policies.yaml`, `validate-worker-output.py`, `phase-state.py`, `artifact-digest.py` and `commit-docs.sh` are unchanged (AC-15).

## Performance / Security Verification (if applicable)

- [ ] TM-1: the tests of TS-6 and TS-11 show that a path outside the target paths, a symlink at a plan path and a symlink at `tasks/` are not recognized.
- [ ] TM-2: the test of TS-11 shows that a file name with shell special characters comes back as data without side effects, and the test of TS-13 shows that the procedure puts no returned path on a command line and cites the quoting rule.
- [ ] TM-3: the tests of TS-3, TS-4, TS-5, TS-7 and TS-8 show that a file is not recognized when any condition is missing and that a blocking path stops the adoption, and the test of TS-13 shows that the adopted content is committed before the dispatch.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|---|---|---|---|---|
| Test scenarios | 16 | 16 | 0 | 0 |
| Security (TM-1 to TM-3) | 3 | 3 | 0 | 0 |
| Manual checks | 2 | 0 | 0 | 2 |
| Total | 21 | 19 | 0 | 2 |
