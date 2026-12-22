# Feature: pip-audit-group-cap

## Overview

`em-workflow/scripts/scan-dependencies.py` gets a fixed cap of 4 version
groups (pip-audit launches) per pip unit. A unit over the cap launches no
pip-audit, creates no prepared file, and is reported as not completed with
the reason `pip_version_groups_exceeded`. Prepared files are created and
removed one group at a time, so at most one exists at any time.

Requirements document: `feature-docs/pip-audit-group-cap/REQUIREMENTS.md`.

## Objectives

- Stop a changed pip lockfile or manifest from holding up an unattended review for a long time by listing many versions of the same name.
- Put a fixed upper bound on the number of pip-audit launches per pip unit and on the number of temporary files that exist at the same time.

## User Stories

### US1: Bounded pip audit per unit
As an unattended review run, I want each pip unit to launch pip-audit at most 4 times and hold at most one prepared file at a time, so that a lockfile or manifest listing many versions of one name does not hold up the review for a long time.

**Acceptance Criteria:**
- [ ] AC-1: A poetry.lock (with a valid pyproject.toml) holding one name at 5 versions launches pip-audit 0 times, returns `skipped=true` with `skip_reason` containing `pip_version_groups_exceeded`, and leaves the temp directory empty (no prepared file is ever created).
- [ ] AC-2: A poetry.lock holding one name at exactly 4 versions launches pip-audit 4 times in group order, and `pip_version_groups_exceeded` does not appear in `skip_reason`.
- [ ] AC-3: A requirements.txt (using `-r` includes) holding one name at 5 versions launches pip-audit 0 times and carries `pip_version_groups_exceeded` in `skip_reason`.
- [ ] AC-4: A requirements.txt holding one name at 5 versions plus a line that is not a pin reports `skip_reason` `pip_manifest_entries_unpinnable+pip_version_groups_exceeded` and launches 0 times.
- [ ] AC-5: A poetry.lock over the cap with its declaration file missing reports only `pip_direct_manifest_not_found`, without `pip_version_groups_exceeded`. A poetry.lock over the cap with a valid pyproject.toml and tomllib unavailable reports only `pip_lockfile_unconvertible`, without `pip_version_groups_exceeded`. Neither case launches.
- [ ] AC-6: In a scan with 2 or more groups, exactly 1 prepared file exists in the temp directory at each launch, and none remain after the scan.
- [ ] AC-7: When the launch step raises an exception, it propagates and no prepared file remains in the temp directory. When creating the 2nd group's file fails, the 1st group's file is already removed and nothing remains.
- [ ] AC-8: In a cap-exceeded result, `skip_reason` and summary contain no package name, version, path, or group count from the lockfile or manifest.
- [ ] AC-9: In the lockfile route, a cap-exceeded lockfile with excluded entries does not get the `pip_lockfile_entries_unpinnable` note in its summary.
- [ ] AC-10: `python3 -m unittest discover -s tests` passes, including the existing tests updated for per-group creation.

## Technical Requirements

### Functional Requirements
- **FR1:** Fixed cap on group count. The cap on the number of version groups (pip-audit launches) per pip unit is a module-level constant of 4 in `em-workflow/scripts/scan-dependencies.py`. A unit with more than 4 groups launches no pip-audit and creates no prepared file. A unit with 4 groups or fewer is audited as today.
- **FR2:** Reason when the cap is exceeded. A unit over the cap adds the fixed token `pip_version_groups_exceeded` to its reasons and does not complete. `run_scan` returns `skipped=true` with that token in `skip_reason`, sorted, de-duplicated and joined with `+` like the other reasons. The token and summary contain no group count, package name, or path.
- **FR3:** Where the cap applies. The cap check lives in the shared `_audit_prepared_groups`, so it covers both the poetry.lock / Pipfile.lock route (`_scan_pip_lockfile`) and the requirements.txt / pyproject.toml route (`_scan_pip_manifest`). In the manifest route, a unit that also excluded items still gets `pip_manifest_entries_unpinnable` as today, even when the cap is exceeded.
- **FR4:** Order of the cap check. In the lockfile route, the cap check runs after the existing conversion (`pip_lockfile_unconvertible`), declaration-file (`pip_direct_manifest_not_found`) and TOML-parser (`pip_toml_parser_unavailable`) checks, and before any launch. When one of those existing checks fails, only its reason is reported and `pip_version_groups_exceeded` is not. With tomllib unavailable, converting a poetry.lock itself needs TOML, so the conversion check fails first and an over-cap poetry.lock reports only `pip_lockfile_unconvertible`. In the manifest route, the cap check runs after the existing `pip_toml_parser_unavailable` and `pip_manifest_unpinnable` checks.
- **FR5:** Per-group temporary files. Create group k's prepared file just before its launch and remove it when that launch ends, before group k+1's file is created. At most one prepared file exists at any time. If an exception is raised during creation or launch, the file created so far is removed and the exception propagates. Owner-only permissions, creation in the system temp directory, and unpredictable names stay as today.
- **FR6:** Behavior at or below the cap. For 4 groups or fewer, the following stay as today: launch count and order, the contents of each prepared file, findings order and file field, reason de-duplication, a run that does not complete letting the others continue, and keeping prepared-file paths out of the result.
- **FR7:** Lockfile excluded note. When the cap is exceeded in the lockfile route, no run is launched, so excluded stays 0 and the `pip_lockfile_entries_unpinnable` note does not appear (existing D3).

### Non-Functional Requirements
- **NFR1 - Robustness and determinism:** Never raise for untrusted content. The same input gives a byte-identical result.
- **NFR2 - No extra I/O:** The cap check reads no extra files, uses no network, and starts no extra processes.
- **NFR3 - Performance:** Worst-case time per pip unit is bounded by 4 x `SCAN_TIMEOUT_SECONDS` (300 s) = 20 min.
- **NFR4 - Security:** No text from the untrusted file (names, versions, paths) or group count goes into `skip_reason` or summary.

## Implementation Approach

### Architecture

**Component Diagram:**
```
run_scan
├── _scan_pip_lockfile   (poetry.lock / Pipfile.lock)
│     existing checks: pip_lockfile_unconvertible,
│                      pip_direct_manifest_not_found,
│                      pip_toml_parser_unavailable
│     └── _audit_prepared_groups
└── _scan_pip_manifest   (requirements.txt / pyproject.toml)
      existing checks: pip_toml_parser_unavailable,
                       pip_manifest_unpinnable
      └── _audit_prepared_groups

_audit_prepared_groups
  1. group count > 4  -> reason pip_version_groups_exceeded, no launch, no prepared file
  2. otherwise, for each group k in order:
       prepared_requirements_files -> create group k's file
       run pip-audit for group k
       remove group k's file
```

### Data Flow

```
pip unit -> existing checks -> group count check -> (per group) create file -> pip-audit -> remove file
                 |                    |
                 v                    v
         existing reason only   pip_version_groups_exceeded (skipped=true)
```

### Changed symbols

- `prepared_requirements_files` — contract changes from up-front creation of all files to per-group create-and-remove; its signature may change. Its sole caller is `_audit_prepared_groups`.
- `_audit_prepared_groups` — gains the cap check and per-group files. Called by `_scan_pip_lockfile` and `_scan_pip_manifest`.
- The docstrings of `_scan_pip_lockfile`, `_scan_pip_manifest` and `run_scan` are updated to cover the cap.

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `_audit_prepared_groups`: shared by `_scan_pip_lockfile` and `_scan_pip_manifest`.
- `prepared_requirements_files`: called only by `_audit_prepared_groups`.

**External Dependencies:**
- pip-audit: launched once per version group.

### File Structure

```
em-workflow/scripts/scan-dependencies.py      # cap constant, cap check, per-group prepared files
tests/test_sca_pip_lockfile_audit.py          # lockfile route tests
tests/test_sca_pip_manifest_prepared_audit.py # manifest route tests
```

Existing assertions to update:

- `tests/test_sca_pip_lockfile_audit.py` asserts that 2 paths are yielded at once and that 2 files exist inside the scope, and that the scope is not entered when the 2nd mkstemp fails.
- `tests/test_sca_pip_manifest_prepared_audit.py` asserts that both prepared files exist when the launch fails.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/pip-audit-group-cap/**`
- `test-docs/pip-audit-group-cap/**`

`feature-docs/pip-audit-group-cap/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/pip-audit-group-cap/**` covers
`test-docs/pip-audit-group-cap/{T}.tests.yaml`, the per-task test record. It
is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: `tests/test_sca_pip_lockfile_audit.py` — Using the existing `LockfileScanCase` harness (`install_pip_audit` / `calls` / `systmp`), assert the launch count, `skip_reason` and temp-directory state for one name at 5 versions and at 4 versions. - 5 versions: 0 launches, `skipped=true`, `pip_version_groups_exceeded` in `skip_reason`, temp directory empty (AC-1). 4 versions: 4 launches in group order, no `pip_version_groups_exceeded` (AC-2).
- [ ] TS-2: `tests/test_sca_pip_manifest_prepared_audit.py` — Using the `ManifestScanCase` harness, assert the launch count and `skip_reason` for a requirements.txt that spreads 5 versions over `-r` includes, and for the same file plus a line that is not a pin. - 0 launches with `pip_version_groups_exceeded` (AC-3); `skip_reason` `pip_manifest_entries_unpinnable+pip_version_groups_exceeded` and 0 launches (AC-4).
- [ ] TS-3: `tests/test_sca_pip_lockfile_audit.py` — For a poetry.lock holding one name at 5 versions, run two cases through the real route: (a) declaration file missing; (b) a valid pyproject.toml present and only tomllib made unavailable (the script's `tomllib` set to None, or the script loaded with tomllib unimportable), with no stubbing of `convert_pip_lockfile` or `pip_declaration_found`. - (a) only `pip_direct_manifest_not_found`; (b) only `pip_lockfile_unconvertible`. In both, no `pip_version_groups_exceeded` and no launch (AC-5).
- [ ] TS-4: `tests/test_sca_pip_lockfile_audit.py`, `tests/test_sca_pip_manifest_prepared_audit.py` — Have the `run_ecosystem_command` substitute record the number of files in the temp directory at each launch; also inject an exception and a mkstemp failure on the 2nd group. - The count is always 1 and no files remain after the scan (AC-6); after the injected failures no files remain (AC-7).
- [ ] TS-5: `tests/test_sca_pip_lockfile_audit.py` — Use distinctive package names and an excluded entry in the cap-exceeded lockfile. - Those names and counts are absent from `skip_reason` and summary (AC-8), and the unpinnable note is absent (AC-9).
- [ ] TS-6: `tests/test_sca_pip_lockfile_audit.py`, `tests/test_sca_pip_manifest_prepared_audit.py` — Update the existing assertions that pinned up-front creation so they pin per-group creation, then run the whole suite. - `python3 -m unittest discover -s tests` passes (AC-10).

### Integration Tests
None.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
Covered by TS-3 (existing check precedence), TS-4 (exception and mkstemp failure during per-group creation) and TS-5 (untrusted text kept out of the result).

### Performance Tests
None.

## Security Considerations

- **Authentication:** Not applicable.
- **Authorization:** Not applicable.
- **Input Validation:** Never raise for untrusted content; the same input gives a byte-identical result (NFR1).
- **Data Protection:** No text from the untrusted file (names, versions, paths) or group count goes into `skip_reason` or summary (NFR4). Prepared files keep owner-only permissions, creation in the system temp directory and unpredictable names, and their paths stay out of the result (FR5, FR6).
- **XSS Prevention:** Not applicable.
- **SQL Injection Prevention:** Not applicable.
- **CSRF Protection:** Not applicable.

## Error Handling

### Reasons

| Reason token | Condition | Result |
|---|---|---|
| `pip_version_groups_exceeded` | A pip unit has more than 4 version groups and passed the existing checks | No launch, no prepared file, unit not completed, `skipped=true` |
| `pip_manifest_entries_unpinnable` | Manifest route unit that excluded items (also when the cap is exceeded) | As today |

### Error Flow

```
Exception during prepared-file creation or launch -> remove the file created so far -> propagate the exception
```

## Performance Optimization

### Performance Goals
- Worst-case time per pip unit: 4 x `SCAN_TIMEOUT_SECONDS` (300 s) = 20 min (NFR3).
- At most one prepared file exists at any time (FR5).
- The cap check reads no extra files, uses no network, and starts no extra processes (NFR2).

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete (docstrings of `_scan_pip_lockfile`, `_scan_pip_manifest` and `run_scan` cover the cap)
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

None.

## Assumptions

- A1: For 4 groups or fewer, launch order, prepared-file contents, findings order, reason de-duplication, owner-only permissions, creation in the system temp directory, and keeping paths out of the result all stay as today.
- A2: Skip only when the group count exceeds 4. Exactly 4 groups launch 4 times.
- A3: The group cap is 4.
- A4: The skip reason when the cap is exceeded is `pip_version_groups_exceeded`.
- A5: The cap applies to both the lockfile route and the manifest route, checked in the shared `_audit_prepared_groups`. The manifest route's `pip_manifest_entries_unpinnable` behavior stays as today.
- A6: In the lockfile route, the cap check runs after the existing conversion, declaration-file and TOML-parser checks.
- A7: Skip the design step.
- A8: With tomllib unavailable, an over-cap poetry.lock reports only `pip_lockfile_unconvertible` (the existing conversion check fails first); the code of `scan-dependencies.py` is not changed for this.

## References

- Requirements: `feature-docs/pip-audit-group-cap/REQUIREMENTS.md`
