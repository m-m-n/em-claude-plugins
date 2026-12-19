# Implementation Plan: sca-pip-unselected-targets-skip

## Overview
On the run side of `scan-dependencies.py scan`, each pip plan is checked by name for changed pip files besides the target that was selected for audit. When any are found, the fixed reason `pip_unselected_targets` is recorded and the result becomes `skipped: true`. Target selection, launches and findings of the selected target do not change.

## Technology Stack
- **Language**: Python 3, standard library only
- **Tests**: standard library `unittest`, run by `python3 -m unittest discover -s tests`
- **New dependencies**: none (`project.license: none`; no license to record)

## Layer Structure
| Layer | Members | Change |
|-------|---------|--------|
| Planning | `build_scan_jobs`, `manifest_file_for` | None. Plans, selected targets and the reasons returned by planning stay as they are (NFR3, A4) |
| Run (pip) | the pip scan unit (`_scan_pip_group`), a new name-only judgment helper | The pip unit evaluates the judgment on its own plan and adds the fixed reason when the judgment holds |
| Result assembly | `run_scan` | No change to its flow. Its docstring contract for `skipped` / `skip_reason` is updated (NFR5) |
| Run (npm / cargo / go) | `_scan_bound_group` | None (FR4) |

Dependency direction: the run side reads only the fields of a plan (its `files` and `target`). It never calls the planning stage again and never re-selects a target.

## Shared Components
This feature has one task, so no component is shared between tasks. The result contract that leaves the script is listed here because the review phase consumes it.

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Scan result reason `pip_unselected_targets` | Records that a pip plan held changed pip files that were not audited | Pre: at least one pip plan exists and the judgment holds for at least one plan. Post: the token appears exactly once in `skip_reasons`, de-duplicated, sorted and `+`-joined with the other reasons. `skipped` is true, and the summary lists the token (under `Not completed:` when some unit completed, otherwise under `Scan skipped:`). The findings of the selected targets are unchanged. The token carries no path, package name, count or file content | task0001 |

## Conventions
- Reasons are fixed, machine-stable tokens, defined once as module-level constants beside the existing pip reason constants. No reason text is built from changed-file names, package names or file content.
- New and updated test modules use the standard library only and import no other test module. A module that loads the script does so by file path, with bytecode writing turned off for the load, and is registered in the bytecode-free loader site table.

## Cross-task Design Decisions

### D1: One task
The behavior change, the FR5 expectation updates and the FR6 regression test are planned as one task. Tasks run fully in parallel in separate worktrees. A task holding only the behavior change would break the existing tests that FR5 updates, and a task holding only the FR5 updates would fail against the base behavior. Neither could meet "no new failure compared with base_commit" on its own.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A consistent poetry update (pyproject.toml and poetry.lock changed together) now reads `skipped: true` | High | Low | Accepted by A2. The token is fixed and documented in the `run_scan` docstring |
| An existing test pins `skipped: false` or an exact `skip_reason` for a same-directory multi-target pip change, beyond the tests named in task0001 | Low | Medium | The implementer runs the whole suite. A failing test outside the task's files is reported as a plan deviation, not fixed silently |
| The judgment re-selects the target or reads disk, which diverges from the plan's own target or raises on unusual names | Low | High | task0001 pins name-only, no-reselection, no-raise behavior in its Acceptance Criteria (TM-1) |

## Open Questions
- [ ] SPEC FR5 names two existing tests. A third, `test_a_pip_plan_is_launched_for_its_own_target_not_for_a_reselected_one` in `tests/test_sca_run_scan_plan_units.py`, also changes under the new behavior. It is included in task0001 under FR5's general rule ("update existing tests whose expectations change").
- [ ] NFR5 (docstrings) has no SPEC test scenario. It is verified by a task0001 Acceptance Criterion and by a manual item in VERIFICATION.md.
