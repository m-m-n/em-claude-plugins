# Verification Document: verify-rework-review-rerun

## Overview
**Feature**: verify-rework-review-rerun / **SPEC.md**: `feature-docs/verify-rework-review-rerun/SPEC.md` / **IMPLEMENTATION.md**: none (one task, reduced tier)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Check the synthesis document, and a copy with the old text | The two paragraphs name the three steps and Section 12 states the rule; the old copy fails | Unit (document) |
| TS-2 | Check the develop skill at four places, and a copy with the old text | Each place names the three steps; the old copy fails | Unit (document) |
| TS-3 | Check the rework-planner definition, and a copy with the old text | The three steps and the three current status values are stated; the old copy fails | Unit (document) |
| TS-4 | Validate verify-sourced patches with a task that do not return review | `verify-rework-review-pending` is reported once, through the envelope alone and the provenance alone, on both kinds | Unit |
| TS-5 | Validate a verify-sourced patch that returns review, and a review-sourced patch | The code is not reported | Unit |
| TS-6 | Run next-action on a workflow after the patch | It selects implement, review and verify in this order, and the KIND verify-rework ends the once turn | Integration |
| TS-7 | Run the existing docs-only tests | All pass with unchanged expectations of a docs-only round | Unit |
| TS-8 | Run the whole suite and compare verify-record.py and the version fields with the base commit | No new failure; the files and fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The documents state the three steps for both modes | TS-1, TS-2, TS-3 |
| AC2 | The validator rejects a patch without review | TS-4, TS-5 |
| AC3 | review runs before retrospect and Step C | TS-6 |
| AC4 | The docs-only round is unchanged | TS-7 |
| AC5 | Regression tests and the suite | TS-1 to TS-4, TS-8 |
| AC6 | The caps are unchanged | TS-8 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-2 |
| FR3 | task0001 | TS-3 |
| FR4 | task0001 | TS-4, TS-5 |
| FR5 | task0001 | TS-6 |
| FR6 | task0001 | TS-7 |
| FR7 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-6 |
| NFR1 | task0001 | TS-8 |
| NFR2 | task0001 | TS-8 |
| NFR3 | task0001 | TS-8 |

## Performance / Security Verification (if applicable)
- TM-1: the validator rejects a verify-sourced patch that leaves the review step completed — checked by TS-4

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
