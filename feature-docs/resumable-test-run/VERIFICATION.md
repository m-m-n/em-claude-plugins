# Verification Document: resumable-test-run

## Overview
**Feature**: resumable-test-run / **SPEC.md**: `feature-docs/resumable-test-run/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/resumable-test-run/IMPLEMENTATION.md`

## Build Verification
- Command: none (`build_command` of component `main` is empty).
- Expected: not applicable.

## Test Verification
- Command: `python3 test/run-tests.py` (`project.components.main.test_command`), run at the integration worktree top-level.
- Also run for TS-9: `python3 -m unittest discover -s tests` at the same place.
- Coverage target: not measured (standard-library unittest; the repository has no coverage tool).

TS-1 to TS-9 come from SPEC.md's Test Scenarios. TS-10 to TS-14 are added from
SPEC.md's NFR2, NFR3, Error Handling, Edge Cases and FR2 so that every
requirement has a scenario. The integration scenarios run inside
`tests/test_run_tests.py` against throwaway git repositories; none of them
kills a process, applies load or relies on timing (NFR1).

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run the runner in a throwaway repository with 20 trivial test files, then with 21 | 20 files: exit 0, one unit of 20 files. 21 files: four units of 6, 5, 5 and 5 files in path order, each file run exactly once, each unit's start line shows its position and file count | Integration |
| TS-2 | A probe test file reads the record under the repository's git dir while it runs; repeated in a linked worktree | The record's commit ID equals HEAD, the probe's own unit is `running` and no other unit is; in the linked worktree the record is directly under that worktree's own git dir | Integration |
| TS-3 | Prepare a record for HEAD with units 1 and 2 `passed`, unit 3 `running` and unit 4 `remaining`; test files log their own runs; run the runner | Units 1 and 2 do not run; unit 3 is split (first half ceil(n/2) files) and both halves run, then unit 4; exit 0; the record is deleted | Integration |
| TS-4 | Prepare a record whose commit ID differs from HEAD; separately, a record file that is not valid JSON and one of the wrong shape; run the runner | Every test file runs; during the run the record's commit ID equals HEAD | Integration |
| TS-5 | Prepare a valid record for HEAD, modify a tracked file without committing, run the runner | Every test file runs; no record exists during or after the run | Integration |
| TS-6 | Prepare a record whose `running` unit has exactly one file; run the runner | Non-zero exit; the output names that file's path; no test file runs; the record is byte-for-byte unchanged | Integration |
| TS-7 | Make one test file of unit 2 fail (21 files); run the runner, then run it again on the same commit | First run: non-zero exit, units 3 and 4 not run, unit 2 `remaining` and unsplit, unit 1 `passed`, the output shows the failure output and unit 2's file paths. Second run: unit 1 skipped, unit 2 run unsplit | Integration |
| TS-8 | A fresh run in which every test passes | Exit 0; no record left under the git dir | Integration |
| TS-9 | In the integration worktree, check the Unit Tests command of `test/README.md` and the change set under `em-workflow/`, and run the repository suite with `python3 -m unittest discover -s tests` and with `python3 test/run-tests.py` | The README names `python3 test/run-tests.py`; nothing under `em-workflow/` changed; both commands exit 0, `tests/test_run_tests.py` included | E2E |
| TS-10 | Inspect the imports and calls of `test/run-tests.py` and `tests/test_run_tests.py` | Standard-library imports only; no process-termination or signal-sending call | Unit |
| TS-11 | Run the runner in a throwaway repository with bytecode writing disabled; compare the work tree before and after | Same complete file listing (tracked and untracked), same HEAD, same `git status --porcelain --untracked-files=no` output | Integration |
| TS-12 | Run the runner in a directory that is not inside a git worktree | Non-zero exit with an error; no test file runs | Integration |
| TS-13 | Run a unit whose files define no test | The unit counts as passed (unittest's "NO TESTS RAN" status 5); exit 0 | Integration |
| TS-14 | A probe test file records its module name and its first two module search path entries under the runner and under `python3 -m unittest discover -s tests` in the same repository | Same module name and same entries | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Every row of Functional Requirements Coverage below has a task and passing scenarios |
| SC-2 | All test scenarios pass | TS-1 to TS-14 |
| SC-3 | Documentation is complete | TS-9 (the README check) |
| SC-4 | Code review is completed | The review phase record |
| AC-1 | 4 units over 20 files, 1 unit otherwise, each file once | TS-1 |
| AC-2 | The record holds the commit ID and states; the running unit is `running` | TS-2 |
| AC-3 | A valid record for HEAD on a clean tree skips `passed` units | TS-3 |
| AC-4 | A different commit ID, or a missing or unreadable record, runs every unit | TS-4 |
| AC-5 | Uncommitted tracked changes run every unit and leave no record | TS-5 |
| AC-6 | A `running` unit is split in two and resumed from its first half | TS-3 |
| AC-7 | A `running` single-file unit stops the runner with the record unchanged | TS-6 |
| AC-8 | A failing unit stops the run unsplit and is rerun unsplit | TS-7 |
| AC-9 | Completion deletes the record and exits 0 | TS-8 |
| AC-10 | After a simulated cut-off the next start continues and exits 0 | TS-3 |
| AC-11 | The README names the runner command; `em-workflow/` is unchanged | TS-9 |
| AC-12 | The runner tests exist and pass under both commands | TS-9 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-12, TS-14 |
| FR2 | task0001 | TS-1, TS-14 |
| FR3 | task0001 | TS-2, TS-11 |
| FR4 | task0001 | TS-3, TS-4, TS-5 |
| FR5 | task0001 | TS-3, TS-6 |
| FR6 | task0001 | TS-7, TS-13 |
| FR7 | task0001 | TS-3, TS-8 |
| FR8 | task0002 | TS-9; the feature's `test_command` in `workflow.yaml` is already `python3 test/run-tests.py` |
| FR9 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6, TS-7, TS-8, TS-9 |
| NFR1 | task0001 | TS-2, TS-9, TS-10 |
| NFR2 | task0001 | TS-10 |
| NFR3 | task0001 | TS-11 |
| NFR4 | task0001 | TS-1, TS-6, TS-7 |

## E2E Testing
The project has no E2E framework. TS-9 is run as repository-level checks in the
integration worktree:
- [ ] `python3 test/run-tests.py` at the top-level exits 0, and no `run-tests-state.json` is left under the directory `git rev-parse --git-dir` prints.
- [ ] `python3 -m unittest discover -s tests` at the top-level exits 0.
- [ ] The change set from the feature's base commit to the integration tip lists no path under `em-workflow/`.
- [ ] `tests.test_test_readme_runner` passes (the README's Unit Tests command is `python3 test/run-tests.py`).

## Manual Testing (E2E Not Possible)
- [ ] Read the output of the TS-9 runner run: each unit's start line (position and file count) and result line can be picked out from unittest's own output (NFR4).

An external cut-off during a real merge is not reproduced, because NFR1 forbids
reproducing it by kill, load or timing; SPEC.md AC-10 is covered by the prepared
record of TS-3.

## Performance / Security Verification (if applicable)
- NFR1: units never overlap (TS-2: only the probe's own unit is `running` while it runs); the runner's tests reproduce a cut-off only with a prepared record and contain no process-termination or signal-sending call (TS-10).
- Threat-model mitigations: none (THREAT-MODEL.md verdict `no-trust-boundary`).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Integration scenarios in `tests/test_run_tests.py` | 12 | 12 | 0 | 0 |
| Static check (TS-10) | 1 | 1 | 0 | 0 |
| Repository-level checks (TS-9) | 4 | 0 | 4 | 0 |
| Manual review of output | 1 | 0 | 0 | 1 |
| Threat-model mitigations | 0 | 0 | 0 | 0 |
| Total | 18 | 13 | 4 | 1 |
