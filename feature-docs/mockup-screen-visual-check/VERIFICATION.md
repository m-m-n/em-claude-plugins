# Verification Document: mockup-screen-visual-check

## Overview
**Feature**: mockup-screen-visual-check / **SPEC.md**: `feature-docs/mockup-screen-visual-check/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/mockup-screen-visual-check/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test or check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Check the planner agent and the rule section, and a copy with the old bullet | The decision, the automated item, the task for a missing image output and the excluded cases are stated; the old copy fails | Unit (document) |
| TS-2 | Check the template and the rules of the plan-writing skill | The test type, the comparison section with its four contents, and the reason in the manual section are stated | Unit (document) |
| TS-3 | Check the flow of the comparison in the verify phase | The render script outside the worktree, the images of the same run, one read-only subagent and its JSON are stated | Unit (document) |
| TS-4 | Check the judgment in the verify phase | A missing or old image and a difference that is not allowed fail the item; an allowed difference counts only when it is listed | Unit (document) |
| TS-5 | Check the handling of items that are not evaluated | They are in neither list, the reason is written in the same commit, and a later evaluation removes the line | Unit (document) |
| TS-6 | Check Step C | The pull request body and the completion report list the manual items with their reasons | Unit (document) |
| TS-7 | Check the invariant list, the README and all plugin documents | The new rule is stated and the old one is in no document | Unit (document) |
| TS-8 | Run the whole suite and compare the version fields with the base commit | The suite passes and the version fields are equal | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The comparison of a screen that can be captured is an automated item with its mockups and allowed differences | TS-1, TS-2 |
| AC2 | The verify phase renders the mockups and has an AI compare them with the screen images | TS-3 |
| AC3 | A difference that is not allowed is a failed item of the existing rework | TS-4 |
| AC4 | A human check remains only without images, with the reason | TS-1, TS-2, TS-5, TS-6 |
| AC5 | No USB-connected device, real login or real external service | TS-1, TS-3 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1, TS-2 |
| FR3 | task0001 | TS-2 |
| FR4 | task0002 | TS-3 |
| FR5 | task0002 | TS-4 |
| FR6 | task0002 | TS-5 |
| FR7 | task0002 | TS-6 |
| FR8 | task0001 | TS-7 |
| NFR1 | task0001, task0002 | TS-1, TS-3 |
| NFR2 | task0001, task0002 | TS-8 |
| NFR3 | task0001, task0002 | TS-8 |

## Performance / Security Verification (if applicable)
- TM-1: the orchestrator accepts an allowed difference only when it is listed for the item — checked by the document test of TS-4

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
