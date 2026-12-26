# Verification Document: foreign-branch-tracking-config

## Overview
**Feature**: foreign-branch-tracking-config / **SPEC.md**: `feature-docs/foreign-branch-tracking-config/SPEC.md` / **IMPLEMENTATION.md**: none (single task, `reduced` tier)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Push another branch with upstream tracking between snapshot and compare | Exit 0 and `binding_changed` false | Integration |
| TS-2 | Append two other branches, with an undeclared file in the worktree | `binding_changed` false, and the file is reported as a violation | Integration |
| TS-3 | Append the branch of HEAD, or append with a detached HEAD | `binding_changed` true | Integration |
| TS-4 | Append a lone key, a duplicate key, another key or a comment | `binding_changed` true | Integration |
| TS-5 | Append a remote value that is a URL, a command transport, a dot or a name without a url, or a merge value of another branch or namespace | `binding_changed` true | Integration |
| TS-6 | Change or remove an existing entry, mix the addition with another edit, or add to a branch that already has an entry | `binding_changed` true | Integration |
| TS-7 | Append to another configuration file, or change a second configuration file too | `binding_changed` true | Integration |
| TS-8 | Append together with a hooks path or a `core.ignorecase` change | Exit 2 | Integration |
| TS-9 | Read the snapshot document; remove or damage the new record | The record is present, no configuration value occurs, and a missing or malformed record exits 2 | Integration |
| TS-10 | Read the module docstring | The record and the tolerated addition are stated | Unit (document) |
| TS-11 | Compare the files before and after snapshot and compare | Nothing is changed | Integration |
| TS-12 | Run the whole suite and compare the version fields with the base commit | No new failure, and the version fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | An appended tracking section of another branch is no difference | TS-1, TS-2 |
| AC2 | Every other change keeps its outcome | TS-3 to TS-8 |
| AC3 | Tests check both, and the suite shows no new failure | TS-1 to TS-12 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2 |
| FR2 | task0001 | TS-1, TS-3, TS-4, TS-5, TS-6 |
| FR3 | task0001 | TS-3, TS-4, TS-5, TS-6, TS-7, TS-8 |
| FR4 | task0001 | TS-9 |
| FR5 | task0001 | TS-10 |
| NFR1 | task0001 | TS-11 |
| NFR2 | task0001 | TS-12 |
| NFR3 | task0001 | TS-12 |

## Performance / Security Verification (if applicable)
- TM-1: only the name of a configured remote and the same-name branch reference are accepted — checked by the tests of TS-5
- TM-2: the snapshot document holds no configuration value — checked by the tests of TS-9

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-12) | 12 | 12 | 0 | 0 |
| Security (TM-1, TM-2) | 2 | 2 | 0 | 0 |
