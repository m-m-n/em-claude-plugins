# Verification Document: sca-pip-safety-guarantees

## Overview
**Feature**: sca-pip-safety-guarantees / **SPEC.md**: `feature-docs/sca-pip-safety-guarantees/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/sca-pip-safety-guarantees/IMPLEMENTATION.md`

## Build Verification
- Command: none (`build_command` is empty for component `main`)
- Expected: not applicable

## Test Verification
- Command: `python3 test/run-tests.py`
- Expected: exit code 0
- Coverage target: not measured (no coverage tool in the project components); every scenario below must pass

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `tests/test_sca_scan_invocation.py`: the shipped pip entry without `--no-deps`, without `--disable-pip`, and with a `target_flag` other than `-r`, through validation, planning and `run_scan`; the shipped registry, reordered arguments and further well-formed arguments | Each invalid case gives `pip_target_forms_invalid`, no plan and no launch; the allowed variations still validate (AC-1) | Unit |
| TS-2 | `tests/test_sca_pip_lockfile_audit.py` and `tests/test_sca_pip_manifest_prepared_audit.py`: the temporary directory points into the project through the process-wide override, through `TMPDIR` with no override set, and through a symbolic link, in both routes | The tree is byte-identical before and after, no prepared file is ever created, 0 launches, `skip_reason` is `pip_prepared_file_creation_failed`, and `skip_reason` and `summary` hold fixed tokens only (AC-2, AC-10) | Unit |
| TS-3 | `tests/test_sca_pip_manifest_prepared_audit.py`: a scan of two project directories in which only the first file creation raises an operating-system error | `run_scan` returns, the token appears once, the second unit's findings stay, and the error text is not in the result (AC-3, AC-10) | Integration |
| TS-4 | `tests/test_sca_pip_lockfile_audit.py`: operating-system errors while creating and while writing, on the first and on the second group; an operating-system error and a runtime error raised by the execution step | A preparation error stops the unit with the token, keeps earlier findings and leaves no file (AC-4); the execution-step exceptions propagate and leave no file (AC-5) | Unit |
| TS-5 | `tests/test_sca_pip_lockfile_audit.py` with a controlled clock: the timeout given to each run, a deadline that passes between groups, the exact 600-second boundary, a last run cut off by the deadline, a last run that completes past it | 300 seconds while at least 300 remain, otherwise the remaining time (AC-6); no further file and no further launch, the token once, earlier findings kept (AC-7); `pip_execution_failed+pip_unit_deadline_exceeded` for the cut-off last run and no deadline token for the completed one (AC-8); fixed tokens only (AC-10) | Unit |
| TS-6 | Both pip test modules: a 5-group unit with a temporary parent inside the project; a lockfile with excluded entries whose first group cannot be prepared; a manifest with excluded items whose first group cannot be prepared | Only `pip_version_groups_exceeded`; no `pip_lockfile_entries_unpinnable` note; `pip_manifest_entries_unpinnable+pip_prepared_file_creation_failed` (AC-9) | Unit |
| TS-7 | The whole suite through `python3 test/run-tests.py`, after the existing tests SPEC.md lists were changed | The suite passes, with no new failure compared with the implement base commit (AC-11) | Regression |

## Code Quality Verification
- Format: none (`format_command` is empty)
- Static analysis: none configured in `project.components`

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | A pip form without a required flag, or with a flag other than `-r`, gives `pip_target_forms_invalid` and starts no scanner; the shipped registry still validates | TS-1 |
| AC-2 | With the temporary directory inside the project, the tree is unchanged, nothing is created or launched, and the creation token is reported | TS-2 |
| AC-3 | A preparation failure of the first of two units keeps the second unit's findings | TS-3 |
| AC-4 | A preparation failure of the second of two groups: 1 launch, its findings stay, not completed, no file left | TS-4 |
| AC-5 | Exceptions of the execution step propagate and leave no file | TS-4 |
| AC-6 | The deadline is 600 seconds and each run gets the smaller of 300 seconds and the remaining time | TS-5 |
| AC-7 | Past the deadline, exactly 600 seconds included, with groups left: no further file or launch, the token once, not completed, earlier findings kept | TS-5 |
| AC-8 | A last run cut off by the deadline reports both tokens; a completed last run reports no deadline token | TS-5 |
| AC-9 | A 5-group unit reports the cap token and neither new token, also with a temporary parent inside the project | TS-6 |
| AC-10 | No path, temporary directory name, package name or exception text in `skip_reason` or `summary` | TS-2, TS-3, TS-5 |
| AC-11 | The full suite passes after the listed existing tests were changed | TS-7 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0002 | TS-2 |
| FR3 | task0002 | TS-2, TS-3, TS-4 |
| FR4 | task0002 | TS-4 |
| FR5 | task0002 | TS-5 |
| FR6 | task0002 | TS-5 |
| FR7 | task0002 | TS-6 |
| NFR1 | task0002 | TS-2, TS-3, TS-5 |
| NFR2 | task0002 | TS-5 |
| NFR3 | task0001, task0002 | TS-7 |
| NFR4 | task0001, task0002 | TS-7 |
| NFR5 | task0001, task0002 | TS-5, TS-7 |
| NFR6 | task0001, task0002 | No scenario in SPEC.md; the version comparison under Manual Testing |

## Manual Testing (E2E Not Possible)
- [ ] NFR6: compared with the implement base commit, the `version` in every `.claude-plugin/plugin.json` and in every entry of the root `.claude-plugin/marketplace.json` is the same
- [ ] NFR5: the changed and new tests use no real pip-audit, no network, no sleep that waits for real time to pass and no busy loop (read the test diff)
- [ ] SPEC.md, "Existing Tests": the tests listed as not to be changed are unchanged in the diff against the implement base commit
- [ ] The docstrings of `prepared_requirements_file`, `_audit_prepared_groups`, the two routes, `run_scan`, `run_ecosystem_command` and the entry validation describe the changed behaviour

## Performance / Security Verification (if applicable)
- NFR2: one pip unit launches for about 600 seconds at most instead of 1200, with no retry — checked by TS-5
- TM-1: a registry pip form without `-r`, `--no-deps` and `--disable-pip` is rejected before planning, so no pip-audit that could install and build the reviewed pins is started — checked by TS-1
- TM-2: the temporary parent is verified before a unit's first prepared file, and a parent inside the reviewed tree creates and launches nothing — checked by TS-2
- TM-3: a preparation failure stops its own unit with a fixed reason, and the findings of the other units and of earlier groups stay — checked by TS-3 and TS-4
- TM-4: a pip unit stops at its 600-second deadline, and each run's timeout never exceeds the remaining time — checked by TS-5
- TM-5: the new failures put fixed tokens only into `skip_reason` and `summary` — checked by TS-2, TS-3 and TS-5

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-7) | 7 | 7 | 0 | 0 |
| Code quality | 0 | 0 | 0 | 0 |
| Success criteria (AC-1 to AC-11) | 11 | 11 | 0 | 0 |
| Performance (NFR2) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-5) | 5 | 5 | 0 | 0 |
| Manual testing | 4 | 0 | 0 | 4 |
