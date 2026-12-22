# Feature: sca-pip-unselected-targets-skip

## Overview

`manifest_file_for` in `em-workflow/scripts/scan-dependencies.py` audits one pip target per directory group, lockfile first. Any other pip target in the same change is currently dropped without a record, and the result is `skipped: false`. This feature records the unselected pip targets as the fixed skip reason `pip_unselected_targets` and marks the result `skipped: true`. Requirements document: `feature-docs/sca-pip-unselected-targets-skip/REQUIREMENTS.md`.

## Objectives

- When one change touches several pip targets, no unaudited target is dropped without a record.

## User Stories

### US1: Unselected pip targets are recorded
As a caller of `scan-dependencies.py scan`, I want pip targets that were not audited to be recorded in the result, so that unaudited pip targets in a change are not dropped without a record.

**Acceptance Criteria:**
- [ ] AC1: With `poetry.lock` changed harmlessly and a vulnerable pin added to `requirements.txt` in the same directory, both passed as `changed_files`, the result is `skipped: true`, `skip_reason` contains `pip_unselected_targets`, and the summary's `Not completed:` shows it too. The `poetry.lock` findings remain, and pip-audit is still invoked once.
- [ ] AC2: The same-directory combinations `requirements.txt` + `pyproject.toml` (no lockfile), `poetry.lock` + `Pipfile.lock`, `poetry.lock` + `pyproject.toml`, and `Pipfile.lock` + `requirements.txt` also yield `pip_unselected_targets`, as in AC1.
- [ ] AC3: A change with only one pip target, or only alternate spellings of the same file (`a/requirements.txt` and `./a//requirements.txt`), does not yield `pip_unselected_targets`.
- [ ] AC4: Pip targets in different directories (one per directory, e.g. `req/requirements.txt` and `lock/poetry.lock`) are each audited as before, and `pip_unselected_targets` is not emitted.
- [ ] AC5: When the selected lockfile cannot be converted and the same directory has an unselected target, `skip_reason` is `pip_lockfile_unconvertible+pip_unselected_targets` and pip-audit is not invoked.
- [ ] AC6: When pip-audit is not on PATH, only `pip_tool_not_found` is emitted; `pip_unselected_targets` is not.
- [ ] AC7: `skip_reason` and the summary contain no path, package name, or file content. The same input given twice yields the same JSON.
- [ ] AC8: npm / cargo / go results are unchanged. With the FR5 existing tests updated, a test that detects recurrence exists under `tests/`, and `python3 -m unittest discover -s tests` passes.

## Technical Requirements

### Functional Requirements
- **FR1:** Detection of unselected pip targets. For each pip plan (a same-directory group), every file in the plan's `files` whose basename differs from the selected target's basename (`requirements.txt` / `pyproject.toml` / `poetry.lock` / `Pipfile.lock`) is an unselected target. When the selected target is `poetry.lock` and the `pyproject.toml` in the same directory is in the change, that `pyproject.toml` also counts as an unselected target. A file with the same basename as the target (an alternate spelling of the same file) does not count. The judgment uses only the names in `changed_files`; it does not check whether the file exists on disk.
- **FR2:** Fixed skip reason. When at least one plan has one or more unselected targets, the fixed token `pip_unselected_targets` is added to `skip_reasons` (once per scan). The result becomes `skipped: true`, and the token also appears in the summary's `Not completed:`. Findings for the selected targets are kept. The selection (one target per group, lockfile first) and the number of pip-audit invocations are unchanged.
- **FR3:** Coexistence with existing reasons. When the selected target does not complete (`pip_lockfile_unconvertible`, `pip_direct_manifest_not_found`, `pip_toml_parser_unavailable`, `pip_manifest_unpinnable`, etc.), `pip_unselected_targets` is still added if there are unselected targets, and both appear. When no pip plan is created (`pip_tool_not_found`, registry verification failure), it is not added.
- **FR4:** npm / cargo / go are unchanged. Their target selection and scan results do not change.
- **FR5:** Update existing tests whose expectations change under the new behavior:
  - `tests/test_sca_per_project_scan_binding.py` `test_pip_is_audited_once_per_group_with_lockfile_first_selection`: the lock group has `pyproject.toml` and `poetry.lock`, so the result becomes `skipped: true` with `pip_unselected_targets`. Invocation count and findings are unchanged.
  - `tests/test_sca_pip_lockfile_audit.py` `test_neither_the_manifest_form_nor_the_directory_form_is_used`: `skip_reason` becomes `pip_lockfile_unconvertible+pip_unselected_targets`.
- **FR6:** Regression test. Add a test under `tests/` confirming that the reproduction (in the same directory, change `poetry.lock` harmlessly and add a vulnerable pin to `requirements.txt`) does not produce an unrecorded `skipped: false`.

### Non-Functional Requirements
- **NFR1 - Output content:** The skip reason is the fixed token `pip_unselected_targets`, containing no path and no package name.
- **NFR2 - Determinism:** The result is deterministic (same input, same JSON). Reasons are de-duplicated, sorted, and joined with `+`, as today.
- **NFR3 - Compatibility:** The reasons returned by `build_scan_jobs` (plan-creation-stage reasons) are unchanged. The judgment is made on the run side, per pip plan.
- **NFR4 - Testing:** Tests use only the standard library `unittest`.
- **NFR5 - Documentation:** Update the docstrings of the functions whose behavior changes (`run_scan` and the function that holds the judgment) to match the behavior.

## Implementation Approach

### Architecture

**Component Diagram:**
```
build_scan_jobs        -> pip plans (same-directory groups); reasons unchanged (NFR3)
manifest_file_for      -> one selected target per plan, lockfile first; unchanged
run_scan (run side)    -> per pip plan: detect unselected targets (FR1)
                          -> add pip_unselected_targets once per scan (FR2)
```

### Data Flow

```
changed_files -> build_scan_jobs -> pip plans -> run_scan
  per pip plan: audit selected target (unchanged)
                + unselected-target judgment by names only (FR1)
  -> skip_reasons (dedup, sorted, '+'-joined) -> skipped / summary
```

### API Design

`scan-dependencies.py scan` output changes only as follows:

- `skip_reasons` / `skip_reason`: may include `pip_unselected_targets` (FR2, FR3).
- `skipped`: `true` when `pip_unselected_targets` is present.
- summary: `Not completed:` lists `pip_unselected_targets`.
- findings: unchanged for the selected targets.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `build_scan_jobs` / `manifest_file_for`: pip plans and selected target, both unchanged.

**External Dependencies:**
- pip-audit: invocation count unchanged.

### File Structure

```
em-workflow/scripts/scan-dependencies.py        # unselected-target judgment, run_scan
tests/test_sca_per_project_scan_binding.py      # FR5 expectation update
tests/test_sca_pip_lockfile_audit.py            # FR5 expectation update
tests/                                          # FR6 regression test
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/sca-pip-unselected-targets-skip/**`
- `test-docs/sca-pip-unselected-targets-skip/**`

`feature-docs/sca-pip-unselected-targets-skip/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/sca-pip-unselected-targets-skip/**` covers `test-docs/sca-pip-unselected-targets-skip/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/sca-pip-unselected-targets-skip/` directory at all; the declared
`test-docs/sca-pip-unselected-targets-skip/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: Place `poetry.lock` (non-vulnerable pin) and `requirements.txt` (vulnerable pin) at root, pass both as `changed_files`, and call `run_scan` - `skipped: true`, `skip_reason` contains `pip_unselected_targets`, summary has `Not completed:`, one invocation, findings' `file` is `poetry.lock` only. (AC1)
- [ ] TS-2: Run the four same-directory combinations (`requirements.txt`+`pyproject.toml`, `poetry.lock`+`Pipfile.lock`, `poetry.lock`+`pyproject.toml`, `Pipfile.lock`+`requirements.txt`) as subTests - each contains `pip_unselected_targets`. (AC2)
- [ ] TS-3: A lone `poetry.lock`, a lone `requirements.txt`, and a change with only the alternate spellings `a/requirements.txt` and `./a//requirements.txt` - `pip_unselected_targets` is not emitted. (AC3)
- [ ] TS-4: Pass `req/requirements.txt` and `lock/poetry.lock` - two invocations, findings for both, no `pip_unselected_targets`. (AC4)
- [ ] TS-5: Pass an unconvertible `poetry.lock` and a `requirements.txt` in the same directory - `skip_reason` is `pip_lockfile_unconvertible+pip_unselected_targets`, no invocation. (AC5)
- [ ] TS-6: Pass `poetry.lock` + `requirements.txt` without pip-audit on PATH - `skip_reason` is `pip_tool_not_found` only. (AC6)
- [ ] TS-7: The TS-1 result's `skip_reason` / summary contain no path or package name, and two results for the same input are the same JSON. (AC7)

### Integration Tests
- [ ] TS-8: Update the two FR5 existing tests to the new expectations - the whole `python3 -m unittest discover -s tests` passes. (AC8)

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- Covered by TS-3, TS-5, TS-6.

### Performance Tests
Not applicable.

## Security Considerations

- **Authentication:** Not applicable.
- **Authorization:** Not applicable.
- **Input Validation:** The unselected-target judgment uses only the names in `changed_files` and does not open files (FR1).
- **Data Protection:** `skip_reason` and the summary contain no path, package name, or file content (NFR1, AC7).
- **XSS Prevention:** Not applicable.
- **SQL Injection Prevention:** Not applicable.
- **CSRF Protection:** Not applicable.

## Error Handling

### Error Codes

| Code | Description | Emitted with `pip_unselected_targets` |
|------|-------------|---------------------------------------|
| `pip_unselected_targets` | A pip plan has one or more unselected targets | - |
| `pip_lockfile_unconvertible` / `pip_direct_manifest_not_found` / `pip_toml_parser_unavailable` / `pip_manifest_unpinnable` | The selected target did not complete | Yes, when unselected targets exist (FR3) |
| `pip_tool_not_found` / registry verification failure | No pip plan is created | No (FR3) |

### Error Flow

```
per pip plan: selected target result + unselected-target judgment
  -> union of reasons -> dedup + sort + '+'-join -> skipped: true when non-empty
```

## Performance Optimization

### Performance Goals
- The number of pip-audit invocations is unchanged (FR2).

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] `python3 -m unittest discover -s tests` passes
- [ ] Docstrings of `run_scan` and the judgment function match the behavior (NFR5)

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- None.

## Assumptions

- A1: Groups with remaining unselected pip targets get a fixed skip reason and `skipped: true`. Unselected targets are not additionally audited.
- A2: The `pyproject.toml` in the same directory as a selected `poetry.lock` also counts as an unselected target when it is in the change. A consistent poetry update (`pyproject.toml` and `poetry.lock` changed together) also becomes `skipped: true`.
- A3: The design step is skipped.
- A4: The selection (one target per group, lockfile first, `manifest_file_for`) and the number of pip-audit invocations are unchanged.
- A5: The skip reason token name is `pip_unselected_targets`.
- A6: The unselected-target judgment uses only the names in `changed_files` and does not check existence on disk (a `requirements.txt` deleted by the change also counts).
- A7: The judgment is made on the run side per pip plan; the reasons returned by `build_scan_jobs` are unchanged.

## References

- Requirements: `feature-docs/sca-pip-unselected-targets-skip/REQUIREMENTS.md`
- Code: `em-workflow/scripts/scan-dependencies.py` (`manifest_file_for`, `run_scan`, `build_scan_jobs`)
