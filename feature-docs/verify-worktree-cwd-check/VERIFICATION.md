# Verification Document: verify-worktree-cwd-check

## Overview
**Feature**: verify-worktree-cwd-check / **SPEC.md**: `feature-docs/verify-worktree-cwd-check/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/verify-worktree-cwd-check/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run the form taken from the protocol from another directory | The command reports the target directory as its working directory | Integration |
| TS-2 | Run the form with a target directory that does not exist | The command does not run and the exit code is not 0 | Integration |
| TS-3 | Check the orchestrator item of the protocol, and a copy with the old item | The form, the separated order, the later return and the no-result rule are stated; the old copy fails | Unit (document) |
| TS-4 | Check verify steps 2 and 3, and a copy with the old steps | The form, the approval check, the no-result rule and the runner call without a cd are stated; the old copy fails | Unit (document) |
| TS-5 | Check step 10 of the merge skill, and a copy with the old step | The form, one Bash call per reply, `verification_failed` for a location that is not established, and the kept cd before the HEAD check; the old copy fails | Unit (document) |
| TS-6 | Check the guidance text, the schema section and the README item | Each names the form for the orchestrator | Unit |
| TS-7 | Run the existing hook decision tests | All pass with unchanged expected decisions | Unit |
| TS-8 | Run the whole suite and compare the version fields with the base commit | The suite passes and the version fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | One-call form for the orchestrator and the return in a later reply | TS-1, TS-2, TS-3 |
| AC2 | Separated order and the no-result rule in the protocol | TS-3 |
| AC3 | Verify steps 2 and 3 follow the protocol | TS-4 |
| AC4 | Merge step 10 follows the protocol | TS-5 |
| AC5 | Repeated texts agree and hook decisions are unchanged | TS-6, TS-7 |
| AC6 | Regression tests and the whole suite pass | TS-1 to TS-5, TS-8 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-3 |
| FR3 | task0001 | TS-3 |
| FR4 | task0001 | TS-2, TS-3, TS-4 |
| FR5 | task0001 | TS-4 |
| FR6 | task0002 | TS-5 |
| FR7 | task0001 | TS-6 |
| FR8 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-5 |
| NFR1 | task0001 | TS-7 |
| NFR2 | task0001, task0002 | TS-8 |
| NFR3 | task0001, task0002 | TS-8 |

## Performance / Security Verification (if applicable)
- TM-1: the verify phase confirms approval of every string before the first run — checked by the document test of TS-4

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
