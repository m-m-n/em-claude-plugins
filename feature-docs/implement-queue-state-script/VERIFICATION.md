# Verification Document: implement-queue-state-script

## Overview
**Feature**: implement-queue-state-script / **SPEC.md**: `feature-docs/implement-queue-state-script/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/implement-queue-state-script/IMPLEMENTATION.md`

## Build Verification
- Command: none (no build step is configured in workflow.yaml `project.components`)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`, run from the repository root
- Expected: exit code 0, with no failure that is not also present at base_commit
- Coverage target: no coverage tool is configured; coverage is judged by the scenario table below and by IMPLEMENTATION.md C3 (one case per rule)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Journal last event `failed`, status `pending`, record equal to that event's physical line; then the record absent, `null`, non-canonical or a different line; then a status other than `pending` | `unlaunched` in the first case, `failed` in every other case | Unit |
| TS-2 | Journal last event `launched` with status `pending`, `in_progress`, `failed` and `merged` | `in_flight` in every case | Unit |
| TS-3 | Journal last event `merged` with status `pending` / `in_progress`, `merged`, `failed` | `unrecorded_merged`, `merged`, `failed` | Unit |
| TS-4 | No journal event with status `merged`, `failed`, `pending` / `in_progress` | `merged` and absent from `selectable`; `failed`; `unlaunched` | Unit |
| TS-5 | 4 tasks `in_flight` and 5 `unlaunched`; one task `failed`; ids `task0009` and `task0010` | `selectable` holds the 2 lowest unlaunched ids; empty with a failed task; numeric order | Unit |
| TS-6 | Each of the four blocker kinds alone; no blocker; mixed state and status failures | `admissible` false with that kind in `blockers`; `admissible` true; `reset_set` is the union; `journal_lines` holds only reset tasks with a `failed` event | Unit |
| TS-7 | One fixture for each `resume_route` value; a failed task together with an `--unreceivable` in-flight task; a task whose journal last event is `launched` and whose status is `failed` as the only task, without and then with `--unreceivable` naming it; no optional argument | each route once; `stop_unreceivable`; `failure_handling`, then `stop_unreceivable`; never `gate_rejected_terminal` or `stop_unreceivable` | Unit |
| TS-8 | Reasons `orphaned`, `stale-launched`, other reasons, `set-aside-failed`, a last event other than `failed`, no event, marker present; phase value | `infra` only for the two infra reasons without the marker; the marker gives `decision` and `retry_allowed` false; the phase value is `infra` only when every reset task is `infra` | Unit |
| TS-9 | `retry_mode` for `set-aside-failed` and other reasons; `retry_allowed` with and without `--batch`, `--retry-consumed`, journal `merged`, marker | `clean` / `same_worktree`; without `--batch` only the marker refuses; with `--batch` any of the three refuses | Unit |
| TS-10 | CR, blank, malformed, unknown-event and invalid-task-id lines; a final line without LF | each counts as a line and none is an event; the physical line and the record match shift accordingly | Unit |
| TS-11 | Journal file absent with its directory present; unreadable workflow.yaml; journal directory absent | pending tasks `unlaunched`, exit 0; exit non-zero with a stderr reason | Integration |
| TS-12 | Hook and script on the same fixtures for `unlaunched`, `failed`, `in_flight`; all existing hook tests | same judgment on both sides; existing hook tests pass unedited | Integration |
| TS-13 | Replaced implement-phase.md | script invocation present; AskUserQuestion retry / route back / abort and "no skip" present; the old judgment sentences absent | Doc |
| TS-14 | Script run on a fixture (planner-added, for NFR4) | no file under the fixture or `em-workflow/` is created or modified, and no process is started | Integration |
| TS-15 | workflow.yaml with a `tasks:` line followed by a comment; a column-0 comment between task blocks; a task status with a trailing comment, a quoted value, a tagged value or no value; no task under `tasks:`; the one read of workflow.yaml failing after an existence check; then each fixture without the offending form; the Stop hook on the same fixtures (rework, review round 1) | the script exits 1 with empty stdout and a stderr reason of fixed text and the path, and never prints `phase_complete`; the plain forms give exit 0 and their usual states; the script opens workflow.yaml once per run; the hook's decision on every fixture is the one the base-revision hook makes, and the existing hook tests pass unedited | Integration |
| TS-16 | Journals with CR, blank, malformed and unknown-event lines and an unterminated final line; an absent journal file; a task whose last `launched` is followed by `failed` or `merged`; a task with no `launched` (rework, review round 1) | `journal_line_count` is the physical line count (0 for the absent file); `tasks.{T}.last_launched_line` is the line of the last `launched` event whatever follows, and null without one; both are integers and the output stays closed | Unit |
| TS-17 | implement-phase.md after the round-1 rework | the interactive abort writes `failure_policy.abort_failed_kind` and the per-task reason rule is gone; the selection-time extent is the selection run's `journal_line_count`, compared with `last_launched_line` by the re-read and by the exit-4 retry; a status-`failed` task at Resume is routed by `resume_route`, so `stop_unreceivable` comes before failure handling | Doc |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- Import check: the hook, the common module and the script import standard-library modules only (task0001 AC-1)
- No `__pycache__` appears under `em-workflow/hooks/` or `em-workflow/scripts/` after the suite runs (task0001 AC-2)

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The script returns JSON with per-task state, `selectable`, `routeback`, `resume_route` and `failure_policy` | TS-11 and TS-14; the case tables of TS-1 to TS-9 parse that JSON |
| AC2 | The hook and the script judge through one common module | TS-12; task0001 AC-2 (a stand-in module changes the hook's decision) |
| AC3 | The prose's cases are a test table that failed before the implementation | the red run recorded in task0001's test record; IMPLEMENTATION.md C3 has one case per rule |
| AC4 | The five ranges are replaced by invocation and output reading; AskUserQuestion's three options and "no skip" remain | TS-13 |
| AC5 | Existing hook tests pass after the hook change | TS-12; the hook test files are unchanged against base_commit (`git diff` of those paths is empty) |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0003 | TS-11, TS-15, TS-16 |
| FR2 | task0001, task0003 | TS-1, TS-2, TS-3, TS-4, TS-10 |
| FR3 | task0001 | TS-4, TS-5 |
| FR4 | task0001 | TS-6, TS-10 |
| FR5 | task0001, task0003 | TS-7 |
| FR6 | task0001 | TS-8, TS-9 |
| FR7 | task0001, task0003 | TS-12 |
| FR8 | task0002, task0004 | TS-13, TS-17 |
| NFR1 | task0001 | TS-12 (import check) |
| NFR2 | task0001 | TS-12 (bytecode check) |
| NFR3 | task0001 | TS-12 (missing-module and failing-module runs exit 0) |
| NFR4 | task0001 | TS-14 |
| NFR5 | task0001, task0002, task0003, task0004 | TS-1, TS-2, TS-3, TS-6, TS-7, TS-8, TS-12, TS-15, TS-17 |

## E2E Testing
Not applicable: the project has no E2E framework (workflow.yaml `project.e2e` is empty).

## Manual Testing (E2E Not Possible)
- [ ] Field-name agreement: on the integrated tree, run the script on one fixture from `tests/test_queue_state_script.py` and check that every C2 key and value the Queue state script paragraph and the other replaced ranges of `em-workflow/references/implement-phase.md` name appears in the output, and that every key of the output is named there
- [ ] Argument agreement: every option the replaced ranges tell the orchestrator to pass is accepted by the script (`--help` lists it), and no range names an option the script lacks
- [ ] Real feature run: run the script for this feature against the repository root and check that each task's `state` agrees with this feature's workflow.yaml statuses and journal as read by hand
- [ ] Reading check: read the replaced ranges once end to end and confirm that no sentence restates a rule of IMPLEMENTATION.md C3 marked "yes" in other words

## Performance / Security Verification (if applicable)
- TM-1: the script reads workflow.yaml and the journal only through the common module's direct-key readers. Checked by task0001 AC-7: injection fixtures whose multi-line `notes` hold key-shaped lines give the same judgment in the hook and the script, and no fake key is read. Review also confirms the script holds no reader of its own.
- TM-2: the output and stderr carry no input text. Checked by task0001 AC-8: titles, notes, reasons and unknown fields hold instruction-like text, and every output string is a task id, a C2 vocabulary value or a digit string.
- TM-3: the common module is loaded only from the loading file's own location. Checked by task0001 AC-2: modules planted in the working directory, the payload `cwd` and the project tree never run (their sentinel files stay absent); the hook exits 0 and the script exits 1 when the sibling module is missing.
- TM-4: the orchestrator runs the script by its absolute path under the plugin root and tries no other location. Checked by task0002 AC-6 (doc test on the Queue state script paragraph) and by review against Step I.0 step 4.
- TM-5: values on the script's command line are identifier-gated and shell-escaped as one argument each. Checked by task0002 AC-6 (doc test) and by review against Step I.0 step 2 and Step I.2.b step 4's cleanup-script line.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-17) | 17 | 17 | 0 | 0 |
| Code quality (imports, bytecode) | 2 | 2 | 0 | 0 |
| SPEC success criteria (AC1 to AC5) | 5 | 5 | 0 | 0 |
| Security (TM-1 to TM-5) | 5 | 5 | 0 | 0 |
| Manual checks | 4 | 0 | 0 | 4 |
