# Verification Document: tests-yaml-stale-timeout-test-ids

## Overview
**Feature**: tests-yaml-stale-timeout-test-ids / **SPEC.md**: `feature-docs/tests-yaml-stale-timeout-test-ids/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/tests-yaml-stale-timeout-test-ids/IMPLEMENTATION.md`

Names used below:

- **record A**: `test-docs/codex-interactive-guard-hook/task0003.tests.yaml`
- **record B**: `test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`
- **per-record test A**:
  `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_interactive_guard_hook_task0003_tests_yaml`
- **per-record test B**:
  `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_wrapper_fallback_removal_task0002_tests_yaml`

All commands run from the repository root of the integration worktree.

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the feature changes no code)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Coverage target: not applicable (the feature edits test records only; no code is added or changed)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Red/green of per-record tests A and B (SPEC AC-1, AC-2). Green: run per-record test A, per-record test B, then `python3 -m unittest tests.test_tests_yaml_id_resolution`. Red: the observation recorded by task0001 in `test-docs/tests-yaml-stale-timeout-test-ids/task0001.tests.yaml`; it can be reproduced by running the same module at the base commit | Green: all three commands pass. Red (base commit): exactly per-record tests A and B fail, with 2 and 8 "attribute not found" errors naming the removed classes and methods | Unit |
| TS-2 | `python3 -m unittest discover -s tests` (SPEC AC-3) | No failure in `tests.test_tests_yaml_id_resolution`, including the per-record test of `test-docs/tests-yaml-stale-timeout-test-ids/task0001.tests.yaml`; no new failure compared with the base commit | Integration |
| TS-3 | `git diff <base> -- test-docs/codex-interactive-guard-hook/task0003.tests.yaml test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`, and `git diff --stat <base>` over the whole tree (SPEC AC-4) | Only lines inside `tests:` lists change: 2 lines in record A (AC-3) and 8 in record B (AC-1: 2, AC-2: 3, AC-3: 3). The whole-tree diff touches only record A, record B, `feature-docs/tests-yaml-stale-timeout-test-ids/` and `test-docs/tests-yaml-stale-timeout-test-ids/`; no path under `em-workflow/`, `em-review/` or `tests/` | Integration |

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty) / Static analysis: none
- Record notation (NFR2): covered by TS-1 green. The record check reports every line outside the notation it reads (`test/README.md`, "Record notation read by the record check") as a failure of the per-record test.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SPEC AC-1 | Per-record test A passes; before the change it fails listing 2 unresolved IDs | TS-1 |
| SPEC AC-2 | Per-record test B passes; before the change it fails listing 8 unresolved IDs | TS-1 |
| SPEC AC-3 | `python3 -m unittest tests.test_tests_yaml_id_resolution` passes every test, including the per-record test of this feature's own record | TS-1 (module run), TS-2 |
| SPEC AC-4 | The diff against base touches only the two records plus this feature's own `feature-docs/` and `test-docs/` artifacts; inside the two records only `tests` list entries change | TS-3 |
| SPEC Success Criteria 1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SPEC Success Criteria 2 | All test scenarios pass | TS-1, TS-2, TS-3 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2 |
| FR2 | task0001 | TS-1, TS-2 |
| FR3 | task0001 | TS-1, TS-2 |
| FR4 | task0001 | TS-2, TS-3 |
| FR5 | task0001 | TS-1, TS-2 |
| NFR1 | task0001 | TS-3 |
| NFR2 | task0001 | TS-1, TS-3 |

## Manual Testing (E2E Not Possible)
- [ ] Read the TS-3 diff of the two records and confirm that each replaced line holds the replacement SPEC.md FR1 to FR3 assigns to that position, in the stated order.

## Performance / Security Verification (if applicable)
- Not applicable: THREAT-MODEL.md's verdict is `no-trust-boundary` (no mitigation to verify), and SPEC.md states no performance requirement.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 3 | 3 | 0 | 0 |
| SPEC success criteria | 6 | 6 | 0 | 0 |
| Requirements coverage | 7 | 7 | 0 | 0 |
| Manual checks | 1 | 0 | 0 | 1 |
| Security (TM-n) | 0 | 0 | 0 | 0 |
