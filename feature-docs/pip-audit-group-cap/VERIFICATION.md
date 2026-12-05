# Verification Document: pip-audit-group-cap

## Overview
**Feature**: pip-audit-group-cap / **SPEC.md**: `feature-docs/pip-audit-group-cap/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/pip-audit-group-cap/IMPLEMENTATION.md`

## Build Verification
- Command: none (`build_command` is empty for component `main`)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0
- Coverage target: not measured (no coverage tool in the project components); every scenario below must pass

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `tests/test_sca_pip_lockfile_audit.py`, LockfileScanCase harness: a poetry.lock with a valid pyproject.toml holding one name at 5 versions, and the same name at exactly 4 versions | 5 versions: 0 launches, `skipped` true, `pip_version_groups_exceeded` in `skip_reason`, no prepared file ever created and the temp directory empty (AC-1). 4 versions: 4 launches in group order, no `pip_version_groups_exceeded` (AC-2) | Unit |
| TS-2 | `tests/test_sca_pip_manifest_prepared_audit.py`, ManifestScanCase harness: a requirements.txt spreading one name at 5 versions over `-r` includes, and the same file plus a line that is not a pin | 0 launches with `pip_version_groups_exceeded` in `skip_reason` (AC-3); `skip_reason` exactly `pip_manifest_entries_unpinnable+pip_version_groups_exceeded` and 0 launches (AC-4) | Unit |
| TS-3 | `tests/test_sca_pip_lockfile_audit.py`: a poetry.lock holding one name at 5 versions, run through the real lockfile route in two cases: (a) its declaration file missing; (b) a valid pyproject.toml present and only tomllib made unavailable (the script's `tomllib` set to None, or the script loaded with tomllib unimportable), with no stubbing of `convert_pip_lockfile` or `pip_declaration_found` | (a) `skip_reason` exactly `pip_direct_manifest_not_found`; (b) `skip_reason` exactly `pip_lockfile_unconvertible`. In both, no `pip_version_groups_exceeded` and no launch (AC-5) | Unit |
| TS-4 | Both pip test modules: the execution-step substitute records the number of files in the temp directory at each launch; an exception and a failure to create the 2nd group's file are injected | The count is always 1 and no file remains after the scan (AC-6); after each injected failure the exception propagates and no file remains, and the 1st group's file is gone before the 2nd creation is attempted (AC-7) | Unit |
| TS-5 | `tests/test_sca_pip_lockfile_audit.py`: a cap-exceeded lockfile in a subdirectory with distinctive package names and versions and an excluded entry, scanned twice | Names, versions, the path and the group count are absent from `skip_reason` and summary (AC-8); the `pip_lockfile_entries_unpinnable` note is absent (AC-9); the two result JSON documents are byte-identical and nothing raises | Unit |
| TS-6 | Both pip test modules: the existing assertions that pinned up-front creation are rewritten to pin per-group creation, then the whole suite runs | `python3 -m unittest discover -s tests` passes, with no new failure compared with the implement base commit (AC-10) | Integration |

## Code Quality Verification
- Format: none (`format_command` is empty)
- Static analysis: none configured in `project.components`

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | 5 versions in a poetry.lock: 0 launches, skipped, token, temp directory empty | TS-1 |
| AC-2 | Exactly 4 versions: 4 launches in group order, no token | TS-1 |
| AC-3 | requirements.txt with `-r` includes at 5 versions: 0 launches, token | TS-2 |
| AC-4 | Plus a non-pin line: `pip_manifest_entries_unpinnable+pip_version_groups_exceeded`, 0 launches | TS-2 |
| AC-5 | Over-cap poetry.lock: missing declaration file reports only `pip_direct_manifest_not_found`; valid pyproject.toml with tomllib unavailable reports only `pip_lockfile_unconvertible`; no token and no launch in either | TS-3 |
| AC-6 | Exactly 1 prepared file at each launch, none after the scan | TS-4 |
| AC-7 | Exceptions and 2nd-creation failure leave no prepared file | TS-4 |
| AC-8 | No name, version, path or group count in `skip_reason` / summary | TS-5 |
| AC-9 | No `pip_lockfile_entries_unpinnable` note for a cap-exceeded lockfile | TS-5 |
| AC-10 | Full suite passes with the updated existing tests | TS-6 |
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage table below |
| SC-2 | All test scenarios pass | TS-1 to TS-6 |
| SC-3 | Performance meets the specified goals | Performance / Security Verification below (NFR2, NFR3) |
| SC-4 | Security requirements are satisfied | Performance / Security Verification below (NFR4, TM-1 to TM-4) |
| SC-5 | Docstrings of `_scan_pip_lockfile`, `_scan_pip_manifest` and `run_scan` cover the cap | task0001 AC-7 docstring test, plus the manual wording check below |
| SC-6 | Code review is completed | Review phase result |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1, TS-5 |
| FR3 | task0001 | TS-1, TS-2 |
| FR4 | task0001, task0002 | TS-3 |
| FR5 | task0001 | TS-1, TS-4 |
| FR6 | task0001 | TS-1, TS-6 |
| FR7 | task0001 | TS-5 |
| NFR1 | task0001 | TS-5 (byte-identical repeat scan, nothing raises) |
| NFR2 | task0001 | TS-1 (no launch over the cap), plus the code inspection below |
| NFR3 | task0001 | TS-1 (at most 4 launches per unit) |
| NFR4 | task0001 | TS-5 |

## Manual Testing (E2E Not Possible)
- [ ] NFR2 code inspection: in `em-workflow/scripts/scan-dependencies.py`, the cap check uses only the length of the group list the route already computed; no file read, network use or process start is added for it
- [ ] SC-5 wording check: the docstrings of `_scan_pip_lockfile`, `_scan_pip_manifest` and `run_scan` describe the cap of 4 version groups per pip unit and its reason, and the docstrings of `_audit_prepared_groups` and `prepared_requirements_files` describe the per-group lifecycle

## Performance / Security Verification (if applicable)
- NFR3: at most 4 pip-audit launches per pip unit, each under the unchanged per-launch timeout `SCAN_TIMEOUT_SECONDS` (300 s), so the worst case per unit is 20 min — checked by TS-1 (5 groups: 0 launches; 4 groups: 4 launches)
- NFR2: the cap check adds no I/O — checked by TS-1 (no launch over the cap) and the NFR2 code inspection under Manual Testing
- TM-1: a unit over the cap of 4 version groups launches nothing, creates no prepared file and reports `pip_version_groups_exceeded`, in both routes and after the existing checks — checked by TS-1, TS-2 and TS-3
- TM-2: the over-cap result carries only the fixed token; no name, version, path or count reaches `skip_reason` or summary, and no counts note is added — checked by TS-5
- TM-3: at most one prepared file exists at any time, and none remains after an exception during creation or launch — checked by TS-4
- TM-4: each per-group file stays owner-only, uniquely and unpredictably named, in the system temporary directory outside the project root, with its path kept out of the result — checked by TS-4 and the existing prepared-file tests run by TS-6

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-6) | 6 | 6 | 0 | 0 |
| Code quality | 0 | 0 | 0 | 0 |
| Success criteria (AC-1 to AC-10, SC-1 to SC-5) | 15 | 15 | 0 | 1 |
| Review phase (SC-6) | 1 | 0 | 0 | 0 |
| Performance (NFR2, NFR3) | 2 | 2 | 0 | 1 |
| Security (TM-1 to TM-4) | 4 | 4 | 0 | 0 |
| Manual testing | 2 | 0 | 0 | 2 |
