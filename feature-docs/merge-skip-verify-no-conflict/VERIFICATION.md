# Verification Document: merge-skip-verify-no-conflict

## Overview
**Feature**: merge-skip-verify-no-conflict / **SPEC.md**: `feature-docs/merge-skip-verify-no-conflict/SPEC.md` / **IMPLEMENTATION.md**: none (single task, `reduced` tier)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Read the branches of steps 8 and 9 of the skill | A clean result goes to step 10 only with a resolution commit, otherwise to step 11 or 12; a conflict goes to steps 9 and 10 | Unit (document) |
| TS-2 | Integrate cleanly, and integrate an up-to-date branch, without a resolution commit | `has_resolution_commit` false | Integration |
| TS-3 | Integrate after an earlier run committed a resolution, with an unmoved and with a moved base | `has_resolution_commit` true | Integration |
| TS-4 | The resolution commit is in the base, names another feature or base, or the subject only contains the text | `has_resolution_commit` false | Integration |
| TS-5 | Integrate with a conflict, with a stop, and with commits that cannot be read | null, null, and `stop` with `git_failed` | Integration |
| TS-6 | Compare the command forms of the lock, resolution, verification, push, CI wait, base check and merge steps with the base commit | Equal | Unit (document) |
| TS-7 | Read the description, the result table, the result contract and the README row | The condition is stated, and no text says that the commands always run | Unit (document) |
| TS-8 | Run the whole suite and compare the version fields with the base commit | No new failure, and the version fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | PR route, no conflict: no verification commands | TS-1, TS-2 |
| AC2 | PR route, no conflict: wait for CI when there is one, then merge | TS-1, TS-6 |
| AC3 | Merge with `gh pr merge --match-head-commit` | TS-6 |
| AC4 | With a conflict the flow is unchanged | TS-1, TS-5, TS-6 |
| AC5 | Local route, no conflict: no verification commands | TS-1, TS-2 |
| AC6 | A resolution commit that the base does not hold is verified | TS-1, TS-3, TS-4 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1 |
| FR3 | task0001 | TS-2, TS-3, TS-4, TS-5 |
| FR4 | task0001 | TS-6 |
| FR5 | task0001 | TS-7 |
| NFR1 | task0001 | TS-8 |
| NFR2 | task0001 | TS-8 |

## Performance / Security Verification (if applicable)
- TM-1: a conflict resolution that the base does not hold is never merged without the verification commands — checked by the tests of TS-1, TS-3 and TS-5

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
