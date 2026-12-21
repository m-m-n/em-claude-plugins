# Verification Document: implement-entry-script

## Overview
- **Feature**: implement-entry-script
- **SPEC.md**: `feature-docs/implement-entry-script/SPEC.md`
- **IMPLEMENTATION.md**: `feature-docs/implement-entry-script/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; Python,
  nothing to build)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, and no new failure compared with `base_commit`
- Coverage target: not measured (no coverage tool is configured for the
  project)

### Test Scenarios from SPEC.md
TS-1 to TS-18 are SPEC.md's scenarios. TS-19 to TS-22 are added by the plan
to give NFR4, NFR6, NFR7 and NFR8 an executable check.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | The feature is off its shape: uppercase, a leading `-`, a control character, `/`, `..` or non-ASCII | protocol_error, `skip_to_i3` false, `reason` holds the field name and the JSON-escaped value; no file is read, even for a project root that does not exist | Unit |
| TS-2 | `create-plan` is not completed; `tasks` is empty; a task lacks `plan`, `files`, `skills`, `domains` or `complexity` | protocol_error for each, naming the step, or the task id and the field | Unit |
| TS-3 | A task key does not fully match the task-id shape | protocol_error with the key JSON-escaped | Unit |
| TS-4 | The merge-tree probe fails (git shim); flock is not on PATH | protocol_error naming `git >= 2.40` or `flock` | Unit |
| TS-5 | `implement` is pending and `base_commit` is absent or null | `fresh`, `skip_to_i3` false | Unit |
| TS-6 | All five SPEC-change conditions hold, with `implement` pending and with it in_progress | `spec_change`, `skip_to_i3` true | Integration |
| TS-7 | Each SPEC-change condition broken one at a time: consumed false, replan_authorized true, completed equal to recorded, recorded not an ancestor of the tip, a pending task, no rework.yaml, no `spec_change` | Not `spec_change`; the route the later steps decide | Integration |
| TS-8 | History check: the first workflow.yaml-changing commit after the record does not have `implement` pending (tier-upgrade sequence), or no such commit exists | Not `spec_change` | Integration |
| TS-9 | A commit value that is short, uppercase, empty, null, or of a length other than 40 or 64 | Not `spec_change`, no non-zero exit, and the value never reaches git | Integration |
| TS-10 | in_progress, every task merged; journal last events all merged, or one missing or different | `all_merged` with `skip_to_i3` true; or `all_merged` with `skip_to_i3` false and `reason` naming each such task | Unit |
| TS-11 | in_progress with a task whose last journal event is `launched`, or a journal merge not yet recorded | `mid_resume`, `skip_to_i3` false | Unit |
| TS-12 | A task whose reconciled state is failed, with or without a pending task, and with `implement` failed | `infra_resume`, `skip_to_i3` false | Unit |
| TS-13 | A pending task and no failed task, including the Step A.6 restoration | `rework`, `skip_to_i3` false | Unit |
| TS-14 | A non-fresh entry, every task merged or none pending, no failed task, not SPEC-change, not in_progress | protocol_error; `reason` holds the `implement` status and the per-status counts | Unit |
| TS-15 | `implement.status` is completed or another unexpected value | protocol_error naming the status | Unit |
| TS-16 | A missing, abbreviated, unknown or positional argument; an unreadable or unparseable workflow.yaml, an unreadable journal, or a missing common module | Exit 2 for an argument error, exit 1 for a read failure; stdout empty in both cases | Unit |
| TS-17 | A run against the fixture repository, on the spec_change, mid_resume and protocol_error paths | The working tree status, file contents and refs are unchanged, and no bytecode cache directory appears in the plugin tree | Integration |
| TS-18 | Step I.0 doc contract | The heading, five items and byte-identical item 4 are there, together with the call line and its resolution. Item 2's gate name and embedding rule, item 3's probe, item 5's seven-route handling and the Step A.6 paragraph are present; the rewritten doc-contract tests keep their names and pass | Unit |
| TS-19 | The Step I.0 call line, expanded with sample values and shell-special values, each escaped as one whole argument | Exactly six shell words; allowed by destructive-guard and interpreter-mismatch-guard with `CLAUDE_BATCH` removed and set | Unit |
| TS-20 | Reconciled state over the grid of journal last event, workflow status and route-back record; a module named like the common module planted in the working directory and on the module search path | The entry script's per-task state equals `queue-state.py`'s for every grid point; the planted module is never executed | Unit |
| TS-21 | Scan of the files this feature changes | No Notion URL and no absolute path under the real home directory | Integration |
| TS-22 | Comparison of `em-workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` with `base_commit` | Both unchanged | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | Every functional requirement is implemented and tested | Functional Requirements Coverage below; each listed TS passes |
| SC-2 | Every test scenario passes | `python3 -m unittest discover -s tests`, no new failure compared with `base_commit` |
| SC-3 | The security requirements are satisfied | TM-1 to TM-8 below |
| SC-4 | Documentation is complete | TS-18, plus the manual reading below |
| SC-5 | Code review is completed | Review phase result |
| SC-6 | `python3 -m unittest discover -s tests` passes (SPEC AC6) | Run the command at the integration tip |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002 | TS-16, TS-18 |
| FR2 | task0001 | TS-5, TS-6, TS-11 |
| FR3 | task0001 | TS-1 |
| FR4 | task0001 | TS-2 |
| FR5 | task0001 | TS-3 |
| FR6 | task0001 | TS-4 |
| FR7 | task0001 | TS-12, TS-15 |
| FR8 | task0001 | TS-5 |
| FR9 | task0001 | TS-6, TS-7 |
| FR10 | task0001 | TS-8 |
| FR11 | task0001 | TS-9 |
| FR12 | task0001 | TS-10 |
| FR13 | task0001 | TS-11 |
| FR14 | task0001 | TS-12 |
| FR15 | task0001 | TS-13 |
| FR16 | task0001 | TS-14 |
| FR17 | task0001 | TS-6, TS-10, TS-11, TS-12, TS-13, TS-14 |
| FR18 | task0001 | TS-16 |
| FR19 | task0002 | TS-18 |
| FR20 | task0002 | TS-18 |
| NFR1 | task0001, task0002 | TS-5 to TS-15, TS-18 |
| NFR2 | task0001 | TS-17 |
| NFR3 | task0001 | TS-6, TS-8 |
| NFR4 | task0001 | TS-11, TS-12, TS-20 |
| NFR5 | task0001, task0002 | TS-4, TS-17 |
| NFR6 | task0002 | TS-19 |
| NFR7 | task0001, task0002 | TS-21 |
| NFR8 | task0001, task0002 | TS-22 |

## E2E Testing
The project has no E2E framework. Not applicable.

## Manual Testing (E2E Not Possible)
- [ ] Read the rewritten Step I.0 from top to bottom, and follow it for each
  of the seven routes, for exit 1 and for exit 2. Confirm that each reaches
  the outcome the pre-change prose reached (accept, ABORT, skip Step I.2 to
  Step I.3, or the gate-rejected terminal), and that no route's condition is
  restated in the prose.

## Performance / Security Verification (if applicable)
- Performance: no goal is set (SPEC.md, Performance Goals).
- TM-1: The feature is checked against its shape before any path is built.
  Checked by TS-1: an off-shape feature gives protocol_error even for a
  project root that does not exist.
- TM-2: Commit values are shape-checked before git, and git gets an argument
  list. Checked by TS-9: an argument-recording git shim shows that no
  off-shape value reached git.
- TM-3: spec_change requires all five conditions and the fail-closed history
  check over committed facts. Checked by TS-7 and TS-8: each broken
  condition, and the tier-upgrade sequence, give a route other than
  spec_change.
- TM-4: The common module is loaded only from the plugin's hooks directory.
  Checked by TS-20 and TS-16: a planted module in the working directory and
  on the module search path is never executed, and a script copy without the
  module exits 1.
- TM-5: Every value on the Step I.0 call line is escaped as one whole
  argument. Checked by TS-19: shell-special values give exactly six words
  and pass both guards.
- TM-6: `{entry_script}` is resolved per Step I.0 step 4 and never from the
  current directory, and nothing is invoked when resolution fails. Checked
  by TS-18: the statement is present, and the docs test rejects a Step I.0
  without it.
- TM-7: Input values appear in `reason` only JSON-escaped, the output is
  ASCII-only, and stderr carries no file content. Checked by TS-1 and TS-16:
  escaped values, ASCII-only stdout, and no marker from an unparseable
  workflow.yaml on stderr.
- TM-8: Step I.0 treats the returned document as data, and interpolates only
  validated values into Step I.1 and I.2 commands. Checked by TS-18: the
  statements are present, and the docs test rejects a Step I.0 without them.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-22) | 22 | 22 | 0 | 0 |
| Success criteria (SC-1 to SC-6) | 6 | 4 | 0 | 2 |
| Security (TM-1 to TM-8) | 8 | 8 | 0 | 0 |
| Manual reading of Step I.0 | 1 | 0 | 0 | 1 |
