# Verification Document: failure-net-background-wait

## Overview
**Feature**: failure-net-background-wait / **SPEC.md**: `feature-docs/failure-net-background-wait/SPEC.md` / **IMPLEMENTATION.md**: not produced (single task)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Stop while the agent's own background run is running, for each identification source | No journal line is added; outcome `waiting-on-background` | Integration |
| TS-2 | Stop while only the agent itself, other agents and shells of others are running | One `failed` line is added | Integration |
| TS-3 | A wait followed by a stop without the background run | The second stop adds one `failed` line | Integration |
| TS-4 | `background_tasks` absent, not a list or malformed; entry not running; transcript missing, unreadable or malformed | One `failed` line is added and the exit code is 0 | Integration |
| TS-5 | The running id appears in the transcript only as text | One `failed` line is added | Integration |
| TS-6 | A wait with a last event of `merged` or `failed` | Nothing is added; outcome `already-terminal` | Integration |
| TS-7 | Diagnostics line and order of a wait | No id and no command text in the line; the judgement precedes the lock | Unit |
| TS-8 | Check the paragraph on waiting notifications, and copies without it or without one statement | The four statements are present; each copy fails | Unit (document) |
| TS-9 | Check the docstring and the failure net bullet | Both name the ten outcome codes and state the judgement | Unit (document) |
| TS-10 | Run the whole suite and compare the version fields with the base commit | The suite passes and the version fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The incident's stop leaves the journal unchanged | TS-1 |
| AC2 | A real end without a merge gets one `failed` line, also after a wait | TS-2, TS-3, TS-4 |
| AC3 | Background tasks of others do not hide a failure | TS-2 |
| AC4 | The protocol keeps a waiting implementer outstanding | TS-8 |
| AC5 | Ten outcome codes in both places | TS-9 |
| AC6 | New tests fail on the base commit and the suite passes | TS-1, TS-8, TS-9 against the base commit; TS-10 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-5 |
| FR2 | task0001 | TS-1, TS-6 |
| FR3 | task0001 | TS-2, TS-3, TS-4 |
| FR4 | task0001 | TS-3 |
| FR5 | task0001 | TS-8 |
| FR6 | task0001 | TS-9 |
| FR7 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6, TS-8, TS-9 |
| NFR1 | task0001 | TS-7 |
| NFR2 | task0001 | TS-7 |
| NFR3 | task0001 | TS-10 |
| NFR4 | task0001 | TS-10 |

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-10) | 10 | 10 | 0 | 0 |
