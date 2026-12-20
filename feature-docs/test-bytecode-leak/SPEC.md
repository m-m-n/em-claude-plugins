# Feature: test-bytecode-leak

## Overview

Running the test suite and running the em-workflow scripts creates no
`__pycache__` and no `.pyc` under the plugins (`em-workflow/` and
`em-review/`). A regression test detects the leak if it comes back.
Requirements document: `feature-docs/test-bytecode-leak/REQUIREMENTS.md`.

## Objectives

- Running the test suite and running the em-workflow scripts creates no
  `__pycache__` and no `.pyc` under the plugins (`em-workflow/` and
  `em-review/`).
- Add a regression test that detects this leak if it comes back.

## User Stories

No user stories are defined in the requirements analysis. Acceptance criteria:

- [ ] AC-1 (FR1, FR3): Starting from a state with no `__pycache__` under
  `em-workflow/` or `em-review/`, after running
  `python3 -m unittest discover -s tests` without setting
  `PYTHONDONTWRITEBYTECODE`, no `__pycache__` directory exists under
  `em-workflow/` or `em-review/`.
- [ ] AC-2 (FR3): Under the same condition, after running
  `python3 test/run-tests.py`, no `__pycache__` directory exists under
  `em-workflow/` or `em-review/`.
- [ ] AC-3 (FR2): After running `em-workflow/scripts/feature-docs-entry.py`
  and `em-workflow/scripts/report-name-entry.py` as CLIs without setting
  `PYTHONDONTWRITEBYTECODE` and without `-B`, `em-workflow/scripts/__pycache__`
  is not created.
- [ ] AC-4 (FR2): When `sys.dont_write_bytecode` is False, calling
  `load_validator` / `load_report_name_entry` of `feature-docs-entry.py` and
  `load_validator` of `report-name-entry.py` leaves it False after the call;
  when it is True, it stays True. When the load ends with an exception, it is
  back to its pre-call value.
- [ ] AC-5 (FR4): The FR4 regression test fails on the pre-fix code (with the
  FR1 and FR2 fixes reverted) and passes after the fix.
- [ ] AC-6 (FR4): The FR4 regression test inspects both `em-workflow/` and
  `em-review/`, and fails when the child process's exit status is not 0.
- [ ] AC-7 (NFR1, NFR2, NFR3): `python3 test/run-tests.py` succeeds. Existing
  tests, including `tests/test_feature_docs_entry.py`, pass with the same
  verdicts as before the change.

## Technical Requirements

### Functional Requirements
- **FR1:** Tests under tests/ that load plugin files by path with
  `importlib.util.spec_from_file_location` write no `.pyc` under
  `em-workflow/` or `em-review/` when loading. The 9 targets:
  `tests/test_agy_wrapper.py` (`em-workflow/scripts/run_agy_exec.py` and
  `em-review/scripts/run_agy_exec.py`),
  `tests/test_amend_other_feature_action.py`
  (`em-workflow/scripts/self-write-digest.py`),
  `tests/test_feature_docs_entry.py`
  (`em-workflow/scripts/feature-docs-entry.py` and
  `em-workflow/scripts/validate-worker-output.py`),
  `tests/test_feature_docs_planner_rules_docs.py`,
  `tests/test_feature_docs_removal_validator.py`,
  `tests/test_other_feature_docs_validator.py`,
  `tests/test_plan_task_feature_docs_validator.py` (these 4 load
  `em-workflow/scripts/validate-worker-output.py`),
  `tests/test_other_feature_docs_create_plan_docs.py`,
  `tests/test_other_feature_docs_planner_contract.py` (these 2 load
  `em-workflow/scripts/check-plugin-invariants.py`).
- **FR2:** `_load_sibling` in `em-workflow/scripts/feature-docs-entry.py` and
  `load_validator` in `em-workflow/scripts/report-name-entry.py` set
  `sys.dont_write_bytecode` to True only while loading the sibling script,
  and restore the original value in `finally` after the load. The original
  value is restored also when the load ends with an exception.
- **FR3:** After running the test suite with
  `python3 -m unittest discover -s tests` or `python3 test/run-tests.py`
  without setting `PYTHONDONTWRITEBYTECODE`, neither a `__pycache__`
  directory nor a `.pyc` file is created under `em-workflow/` or
  `em-review/`. This includes the indirect path, where a test loads another
  test module by path and plugin files are loaded from there, and the path
  where a test runs a plugin script in a child process.
- **FR4:** Add a regression test under tests/. In a child process with
  `PYTHONPYCACHEPREFIX` pointed at a temporary directory and
  `PYTHONDONTWRITEBYTECODE` removed from the environment, the regression test
  runs the test modules targeted by FR1 and FR3, and runs
  `em-workflow/scripts/feature-docs-entry.py` and
  `em-workflow/scripts/report-name-entry.py`. It then checks that the
  temporary directory holds no `.pyc` corresponding to a source under
  `em-workflow/` or `em-review/`. It also checks that the child process
  exited with status 0.

### Non-Functional Requirements
- **NFR1 - Script behavior unchanged:** The stdout JSON, stderr and exit code
  of `em-workflow/scripts/feature-docs-entry.py` and
  `em-workflow/scripts/report-name-entry.py` do not change. The function
  names `_load_sibling`, `load_validator` and `load_report_name_entry` are
  kept.
- **NFR2 - Standard library unittest only:** Added or changed tests use only
  the Python standard library's unittest and import no third-party package.
- **NFR3 - Existing suite passes:** After the change,
  `python3 test/run-tests.py` succeeds.

## Implementation Approach

### Architecture

- Test-side loads by path (FR1): the 9 test modules listed in FR1 write no
  `.pyc` under `em-workflow/` or `em-review/` when loading plugin files.
- Plugin-side sibling loads (FR2): `_load_sibling` and `load_validator` set
  `sys.dont_write_bytecode` to True for the duration of the sibling load and
  restore the original value in `finally`.
- Regression test (FR4): a child process with `PYTHONPYCACHEPREFIX` pointed
  at a temporary directory and `PYTHONDONTWRITEBYTECODE` removed runs the
  target test modules and the two scripts; the test then inspects the
  temporary directory for `.pyc` files corresponding to sources under
  `em-workflow/` or `em-review/`, and checks the child's exit status.

### Dependencies

**Internal Dependencies:**
- `tests/test_feature_docs_entry.py:611` replaces `entry.load_validator`, and
  `:630-634` checks the reference to `report-name-entry.py` in the source;
  the function names and this reference are kept (NFR1).

**External Dependencies:**
- Python standard library only (NFR2). The test environment is Python 3.14
  (test/README.md), where `PYTHONPYCACHEPREFIX` is available.

### File Structure

- `em-workflow/scripts/feature-docs-entry.py` (FR2)
- `em-workflow/scripts/report-name-entry.py` (FR2)
- The 9 test modules listed in FR1
- A new regression test under tests/ (FR4)

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/test-bytecode-leak/**`
- `test-docs/test-bytecode-leak/**`

`feature-docs/test-bytecode-leak/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/test-bytecode-leak/**` covers
`test-docs/test-bytecode-leak/{T}.tests.yaml`, the per-task test record. It
is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/test-bytecode-leak/` directory at all; the declared
`test-docs/test-bytecode-leak/**` entry is still correct in that case — a
declared path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1: The regression test runs the target test modules in a child
  process with `PYTHONPYCACHEPREFIX` pointed at a temporary directory - the
  temporary directory holds no `.pyc` corresponding to a source under the
  plugins. (FR4, FR1, FR3)
- [ ] TS-2: The regression test runs `feature-docs-entry.py` and
  `report-name-entry.py` in a child process under the same condition - no
  `.pyc` for `validate-worker-output` or `report-name-entry` is created at a
  location corresponding to a path under the plugins. (FR4, FR2)
- [ ] TS-3: Call the load functions of the two scripts with
  `sys.dont_write_bytecode` set to False, set to True, and with a load that
  ends with an exception - the value after the call equals the value before
  the call. (FR2)
- [ ] TS-4: Run `python3 test/run-tests.py` - every unit passes. (NFR1, NFR3)

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- The regression test does not include itself among the targets it runs in
  the child process (it does not run itself recursively).
- If a test module loaded earlier in the same process sets
  `sys.dont_write_bytecode`, leaks from later modules are hidden. The
  regression test runs in a child process, so it does not depend on this
  load order.
- Plugin scripts that tests launch in child processes
  (`feature-docs-entry.py` at `tests/test_feature_docs_entry.py:125-130`,
  `report-name-entry.py` at `:474-479`) do not inherit the parent's
  `sys.dont_write_bytecode`. FR2 stops this path.
- The child process passes `PYTHONPYCACHEPREFIX` to grandchild processes as
  an environment variable, so writes by grandchild processes launched by
  tests also land in the temporary directory.
- When the sibling-script load ends with an exception,
  `sys.dont_write_bytecode` is still restored to its original value.

## Security Considerations

Not applicable.

## Error Handling

- When the sibling-script load ends with an exception,
  `sys.dont_write_bytecode` is restored to its pre-call value (FR2, AC-4).
- The regression test fails when the temporary directory holds a `.pyc`
  corresponding to a source under `em-workflow/` or `em-review/`, or when the
  child process's exit status is not 0 (FR4, AC-6).

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] AC-1 through AC-7 (see User Stories) are satisfied
- [ ] All test scenarios pass

## Assumptions

- A1: No symbol is deleted or renamed.
  `tests/test_feature_docs_entry.py:611` replaces `entry.load_validator`, and
  `:630-634` checks the reference to `report-name-entry.py` in the source, so
  the function names and this reference are kept.
- A2: `__pycache__` under tests/ (created when a test module loads another
  test module) is out of scope.
- A3: `.gitignore` already contains `__pycache__/`, so `.gitignore` is not
  changed.
- A4: The test modules loaded through the indirect path
  (`tests/test_launch_prompt_script_docs.py`,
  `tests/test_prelaunch_inprogress_launch_order.py`,
  `tests/test_hook_classification_pin.py`,
  `tests/test_sca_go_govulncheck_real_output.py`,
  `tests/test_scenario_id_planner_docs.py`, and the 3 modules loaded by
  `TestPinsAreRefreshed` in `tests/test_amend_other_feature_action.py`) were
  not in this run's reference scan targets and their contents were not read
  in this investigation. FR3's completion condition applies regardless of
  whether they load plugin files.
- A5: The regression test's targets are fixed to the test modules fixed by
  this feature and the two scripts. New load paths added in the future are not
  detected by this regression test.
- A6: The test environment is Python 3.14 (test/README.md), where
  `PYTHONPYCACHEPREFIX` is available.

## Open Questions

None. No requirement has `status: tbd`.

## References

- Requirements: `feature-docs/test-bytecode-leak/REQUIREMENTS.md`
- `tests/test_feature_docs_entry.py`: `:125-130`, `:474-479`, `:611`,
  `:630-634`
- Test environment: test/README.md
