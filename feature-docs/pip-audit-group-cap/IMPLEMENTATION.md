# Implementation Plan: pip-audit-group-cap

## Overview

The pip axis of `em-workflow/scripts/scan-dependencies.py` gets a fixed cap of
4 version groups per pip unit, and its prepared requirements files are created
and removed one group at a time. The whole change is one task (task0001): the
pip launch loop and prepared-file scope in the script, the docstrings that
describe them, and the tests under `tests/` that pin them.

## Technology Stack

- **Language**: Python 3 (existing script, existing test suite)
- **Test framework**: stdlib `unittest`, run by `python3 -m unittest discover -s tests`
- **Key libraries**: none added
- **New dependencies and licenses**: none. No new dependency is introduced, so
  there is no license to record. `project.license` is `none`.

## Layer Structure

Single layer: the pip section of `scan-dependencies.py`. The call path is
unchanged: `run_scan` -> `_scan_pip_group` -> one of the two routes
(`_scan_pip_lockfile` for poetry.lock / Pipfile.lock, `_scan_pip_manifest` for
requirements.txt / pyproject.toml) -> the shared launch loop
`_audit_prepared_groups` -> the prepared-file scope
(`prepared_requirements_files`) and the execution step
(`run_ecosystem_command`).

Allowed dependency direction is unchanged: the routes call the shared launch
loop, the launch loop calls the prepared-file scope and the execution step,
and nothing below the routes reads the reviewed files again. No other script,
hook or reference document calls `prepared_requirements_files` or
`_audit_prepared_groups`.

## Shared Components

None. This feature has a single task, so no component is shared across tasks.

## Conventions

- Reason policy: every not-completed reason is a fixed token held in a
  module-level constant, sorted, de-duplicated and joined with `+` by
  `run_scan` as today. No package name, version, path, file text or count
  enters `skip_reason` or summary (SPEC NFR4).
- Error-handling policy: untrusted content never raises out of `scan`
  (SPEC NFR1). Only an exception from the execution step or from prepared-file
  creation propagates, and only after the prepared file created so far is
  removed (SPEC FR5).
- Determinism: the same input gives a byte-identical result (SPEC NFR1).
- Test policy: tests use stdlib only, a stub `pip-audit` on a PATH holding only
  its own directory, and a test-owned system temporary directory; no real
  pip-audit and no network.

## Cross-task Design Decisions

### Single-task decomposition

- **Decision**: one task owns the cap, the per-group prepared-file lifecycle,
  the docstring updates and the test updates.
- **Rationale**: every requirement (FR1-FR7, NFR1-NFR4) lands in the same two
  functions (`_audit_prepared_groups` and `prepared_requirements_files`) and in
  the same two test modules. Splitting the cap from the per-group lifecycle
  would only create two tasks editing the same function, the same docstrings
  and the same test modules in parallel.
- **Affected tasks**: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Existing tests that pin up-front creation of every prepared file fail after the change | High | Medium (suite red) | task0001 rewrites those assertions to pin per-group creation (task0001 AC-7) |
| The `run_scan` docstring edit drops a phrase pinned by an existing docstring test | Medium | Low | Those tests are in task0001's files and the full suite runs (TS-6) |
| The cap check runs before an existing check and changes which reason is reported | Medium | Medium (FR4 regression) | TS-3 |
| The lockfile route records its excluded count before an over-cap return, so the counts note appears (FR7) | Medium | Low | TS-5 |
| The prepared-file name pattern changes and breaks the job-form tests that pin it | Low | Low | The name pattern stays as today; full suite (TS-6) |
| A legitimate unit lists one name at more than 4 versions and is no longer audited | Low | Medium (unit reported as not completed) | Accepted as specified (SPEC A3); the skip is visible as `skipped=true` with `pip_version_groups_exceeded` |
| A unit listing many versions of one name holds up an unattended review | High before the change | High | THREAT-MODEL.md TM-1, TM-3 |

## Open Questions

- None.
