# Verification Document: sca-pip-unselected-targets-skip

## Overview
**Feature**: sca-pip-unselected-targets-skip / **SPEC.md**: `feature-docs/sca-pip-unselected-targets-skip/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/sca-pip-unselected-targets-skip/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the script is plain Python)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the implement step's base_commit
- Focused run: `python3 -m unittest tests.test_sca_pip_unselected_targets tests.test_sca_per_project_scan_binding tests.test_sca_pip_lockfile_audit tests.test_sca_run_scan_plan_units tests.test_bytecode_free_loads_scan_dependencies`
- Coverage target: not measured (no coverage tooling is configured). Every scenario below maps to at least one test.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | poetry.lock (non-vulnerable pin) and requirements.txt (vulnerable pin) at the root, both in `changed_files`, through `run_scan` | `skipped: true`; `skip_reason` contains `pip_unselected_targets`; summary has `Not completed:` with the token; one pip-audit launch; no finding has `file` requirements.txt | Integration |
| TS-2 | Same-directory combinations requirements.txt+pyproject.toml, poetry.lock+Pipfile.lock, poetry.lock+pyproject.toml, Pipfile.lock+requirements.txt as subTests | Each `skip_reason` contains `pip_unselected_targets` | Integration |
| TS-3 | A lone poetry.lock; a lone requirements.txt; only `a/requirements.txt` and `./a//requirements.txt` | `pip_unselected_targets` is not emitted | Integration |
| TS-4 | `req/requirements.txt` and `lock/poetry.lock` | Two launches; findings for both; no `pip_unselected_targets` | Integration |
| TS-5 | Unconvertible poetry.lock and requirements.txt in the same directory | `skip_reason` is `pip_lockfile_unconvertible+pip_unselected_targets`; no launch | Integration |
| TS-6 | poetry.lock and requirements.txt with no pip-audit on PATH | `skip_reason` is `pip_tool_not_found` only | Integration |
| TS-7 | The TS-1 result, and the same input run twice | `skip_reason` / summary contain no path or package name; the two results are the same JSON | Integration |
| TS-8 | The FR5 existing tests updated to the new expectations; whole suite run | `python3 -m unittest discover -s tests` shows no new failure compared with base_commit | Integration |

## Code Quality Verification
- Format: none configured (`project.components.main.format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below: every FR maps to task0001 and to at least one scenario |
| SC-2 | All test scenarios pass | TS-1 to TS-8 pass in the focused run |
| SC-3 | `python3 -m unittest discover -s tests` passes | Whole-suite run with no new failure compared with base_commit (TS-8) |
| SC-4 | Docstrings of `run_scan` and the judgment function match the behavior (NFR5) | task0001 AC-8 test, plus the manual docstring review below |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| FR2 | task0001 | TS-1, TS-2, TS-4 |
| FR3 | task0001 | TS-5, TS-6 |
| FR4 | task0001 | TS-8 (npm / cargo / go suites unchanged and passing) |
| FR5 | task0001 | TS-8 |
| FR6 | task0001 | TS-1, TS-8 |
| NFR1 | task0001 | TS-7 |
| NFR2 | task0001 | TS-7 |
| NFR3 | task0001 | TS-8; task0001 AC-6 (`build_scan_jobs` reasons unchanged) |
| NFR4 | task0001 | TS-8 (the standard-library-only import checks of the SCA test modules) |
| NFR5 | task0001 | task0001 AC-8; manual docstring review |

## Manual Testing (E2E Not Possible)
- [ ] Docstring review (NFR5): read the docstrings of `run_scan`, the pip scan unit and the new judgment helper in `em-workflow/scripts/scan-dependencies.py`, and confirm they state the unselected-target rule (names only, last path segment differs from the plan's own target), the fixed token, once per scan, coexistence with the selected target's reasons, and absence when no pip plan exists. Confirm that the `run_scan` sentence on what `skipped: false` with `skip_reason: null` means is still accurate.

## Performance / Security Verification (if applicable)
- Launch count (SPEC Performance Goals, FR2): pip-audit launches stay one per pip plan. Checked by TS-1 (one launch) and TS-4 (two launches).
- TM-1: name-only unselected-target judgment that adds `pip_unselected_targets` and `skipped: true` whatever the selected target's outcome. Checked by task0001 AC-1, AC-2, AC-4 and AC-6 (TS-1, TS-2, TS-5, plus the direct helper checks for unusual names, absent files and no re-selection).
- TM-2: fixed token only, with no path, package name or file content in `skip_reason` or the summary. Checked by task0001 AC-5 (TS-7).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 8 | 8 | 0 | 0 |
| Success criteria | 4 | 4 | 0 | 1 |
| Performance / Security | 3 | 3 | 0 | 0 |
| Manual | 1 | 0 | 0 | 1 |
