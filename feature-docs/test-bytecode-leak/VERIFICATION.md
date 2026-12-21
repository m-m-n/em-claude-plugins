# Verification Document: test-bytecode-leak

## Overview

**Feature**: test-bytecode-leak / **SPEC.md**: `feature-docs/test-bytecode-leak/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/test-bytecode-leak/IMPLEMENTATION.md`

All commands run from the repository root of the integration worktree unless
a scenario names another checkout.

## Build Verification

- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification

- Command: `python3 test/run-tests.py`
- Expected: exit code 0
- Coverage target: not measured (no coverage tool is configured; the tests use
  the standard library only)

### Clean starting state

TS-5, TS-6 and TS-7 start from a state with no `__pycache__` directory and no
`.pyc` file under `em-workflow/` or `em-review/`. Before each of them, look
for any; if one exists, move it to the trash with `gio trash` and record
that. Run them with `PYTHONDONTWRITEBYTECODE` unset and without the
interpreter's `-B` option.

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | The regression test in `tests/test_plugin_bytecode_leak.py` runs each of the nine target test modules in its own child process with `PYTHONPYCACHEPREFIX` pointed at a temporary directory and `PYTHONDONTWRITEBYTECODE` removed | Every child exits 0, and the temporary directory holds no `.pyc` corresponding to a source under `em-workflow/` or `em-review/` (FR4, FR1, FR3) | Integration (child process) |
| TS-2 | The regression test runs `em-workflow/scripts/feature-docs-entry.py` and `em-workflow/scripts/report-name-entry.py` as commands in child processes under the same condition | Each child exits 0, and no `.pyc` for `validate-worker-output` or `report-name-entry`, nor for any other source under the plugins, appears at a location corresponding to a path under the plugins (FR4, FR2) | Integration (child process) |
| TS-3 | The load functions of the two scripts are called against probe siblings in a test-owned temporary directory with the flag set to False, set to True, and with a sibling body that raises | The flag after the call equals the value before it, the probe body saw True, and the raised error reaches the caller (FR2) | Unit |
| TS-4 | Run `python3 test/run-tests.py` | Every unit passes; `tests/test_feature_docs_entry.py` and `tests/test_report_name_entry.py` keep the verdicts they have at `workflow.implement.base_commit` (NFR1, NFR3) | Integration (command) |
| TS-5 | Derived from SPEC AC-1: from the clean starting state, run `python3 -m unittest discover -s tests`, then look for any `__pycache__` directory or `.pyc` file under `em-workflow/` and `em-review/` | The run passes, and none exists (FR1, FR3) | Integration (command) |
| TS-6 | Derived from SPEC AC-2: from the clean starting state, run `python3 test/run-tests.py` (this run may serve as TS-4), then look for any `__pycache__` directory or `.pyc` file under `em-workflow/` and `em-review/` | The run exits 0, and none exists (FR3) | Integration (command) |
| TS-7 | Derived from SPEC AC-3: from the clean starting state, run `em-workflow/scripts/feature-docs-entry.py` and then `em-workflow/scripts/report-name-entry.py` as commands with `python3`, each with `--workflow feature-docs/test-bytecode-leak/workflow.yaml`, `--journal` naming a file that does not exist under `/tmp`, `--target-repo .` and `--base-commit` the full commit ID of `HEAD` | Each exits 0 and prints a result whose `entry` is `none`; `em-workflow/scripts/__pycache__` does not exist afterwards (FR2) | Integration (command) |
| TS-8 | Derived from SPEC AC-5: in a clone of the repository checked out at `workflow.implement.base_commit`, in a new directory under `/tmp`, add `tests/test_plugin_bytecode_leak.py` from the integration head and run `python3 -m unittest tests.test_plugin_bytecode_leak` there; then run the same command in the integration worktree | In the base clone the regression test fails and its output names `.pyc` files of `validate-worker-output` and `report-name-entry`; in the integration worktree the module passes (FR4) | Integration (command) |
| TS-9 | Derived from NFR2: imports of the new and modified tests | The standard-library import check of `tests/test_plugin_bytecode_leak.py` passes in the TS-4 run, and every import the diff adds to a modified test module names a standard-library module | Unit + Inspection |

## Code Quality Verification

- Format: none configured (`format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | After `python3 -m unittest discover -s tests` from a state without them, no `__pycache__` exists under `em-workflow/` or `em-review/` | TS-5 |
| AC-2 | The same after `python3 test/run-tests.py` | TS-6 |
| AC-3 | Running the two entry scripts as commands creates no `em-workflow/scripts/__pycache__` | TS-7, TS-2 |
| AC-4 | The three load functions leave the flag at its pre-call value, also when the load ends with an exception | TS-3 |
| AC-5 | The regression test fails on the pre-fix code and passes after the fix | TS-8 |
| AC-6 | The regression test inspects both `em-workflow/` and `em-review/` and fails on a non-zero child exit status | TS-1, TS-2 (the regression test's own non-vacuity checks run in them) |
| AC-7 | `python3 test/run-tests.py` succeeds, and existing tests keep their verdicts | TS-4 |
| All scenarios | All test scenarios pass | TS-1 to TS-9 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-5, TS-6 |
| FR2 | task0001 | TS-2, TS-3, TS-7 |
| FR3 | task0001 | TS-1, TS-5, TS-6 |
| FR4 | task0001 | TS-1, TS-2, TS-8 |
| NFR1 | task0001 | TS-4 |
| NFR2 | task0001 | TS-9 |
| NFR3 | task0001 | TS-4 |

## Manual Testing (E2E Not Possible)

- [ ] Load-site enumeration: search `tests/` for every load of a file under
  `em-workflow/` or `em-review/` by file path (a module spec made from a file
  location followed by execution of the module body). Every such load turns
  bytecode writing off for that load only and puts the caller's value back on
  every exit (IMPLEMENTATION.md C1). Loader text that is only a string
  literal, and loads whose target is under `tests/`, are not load sites.

## Performance / Security Verification (if applicable)

- Not applicable. SPEC.md states no performance requirement, and
  THREAT-MODEL.md's verdict is `no-trust-boundary`, so there is no mitigation
  to verify.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 9 (TS-1 to TS-9) | 9 (TS-5 to TS-8 by command, TS-9 by test plus diff inspection) | 0 | 0 |
| Success criteria | 8 | 8 | 0 | 0 |
| Manual checks | 1 | 0 | 0 | 1 |
