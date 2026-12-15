# Verification Document: orphan-recovery-plan

## Overview
**Feature**: orphan-recovery-plan / **SPEC.md**: `feature-docs/orphan-recovery-plan/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/orphan-recovery-plan/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml `project.components.main` defines no build command)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, every test passes (SPEC.md AC-11)
- Coverage target: no coverage tool is configured. Every scenario below maps to at least one test.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Task is `launched`, not outstanding, and its latest agent-index entry has one usable candidate | taskstop whose target is that candidate | Unit |
| TS-2 | The latest entry has several candidates | taskstop whose target is the first-recorded candidate | Unit |
| TS-3 | A `launched` task listed in `--outstanding` | no action for that task | Unit |
| TS-4 | An `--outstanding` element that is not a task id | argument error: non-zero exit, empty stdout, journal byte-identical | Unit |
| TS-5 | No agent-index entry for the task | legacy chain, residual `no-agent-entry` | Unit |
| TS-6 | The entry's `at` is older than the last `launched` by more than the tolerance | residual `stale-agent-entry` | Unit |
| TS-7 | The entry has no session id, or a malformed one | residual `no-session-id` / `invalid-session-id` | Unit |
| TS-8 | The current session cannot be resolved | residual `current-session-unknown` | Unit |
| TS-9 | Different session; transcripts directory missing, transcript unreadable, or transcript newer than the current session start | residual `transcripts-dir-missing` / `transcript-unreadable` / `transcript-active` | Unit |
| TS-10 | Different session; transcript older than the current session start | the helper is invoked once with reason `orphaned`; append with reason `orphaned` | Unit |
| TS-11 | First run (no stop result), same session, worktree or branch missing | no same-session extension code; the same taskstop or residual `same-session` as today | Unit |
| TS-12 | Same session; stop result `not-running`, termination `terminated`, target and launch timestamp match | append with reason `stale-launched`; the helper receives the launch identity | Unit |
| TS-13 | Same session with `running`, insufficient termination evidence, stop result `error`, or several entry candidates | residual `agent-still-live` / `agent-termination-unproven` / `stop-result-unproven` / `agent-identity-unproven` | Unit |
| TS-14 | Re-run target differs from the current latest entry | residual, record not used as evidence, journal byte-identical | Unit |
| TS-15 | Re-run launch timestamp differs from the current last `launched` `at` | residual, record not used as evidence, journal byte-identical | Unit |
| TS-16 | The helper returns `launch_changed` | residual `launch-changed` | Unit |
| TS-17 | The helper returns `noop_terminal` | no action, journal byte-identical | Unit |
| TS-18 | Worktree, branch or both missing (all four combinations) | treated as evidence; the chain does not end on that alone | Unit |
| TS-19 | After the stop, the stop-tool recorder appended `failed` | no action on the re-run | Unit |
| TS-20 | Re-run with stop results | no second taskstop for the same task | Unit |
| TS-21 | Several tasks return append and residual in one run | both appear in the output; the residual task's journal lines are byte-identical | Unit |
| TS-22 | Any residual | journal byte-identical | Unit |
| TS-23 | The single-task CLI without `--plan` | output and exit codes unchanged; the existing cases of `tests/test_recover_orphaned_task.py` and `tests/test_stale_launched_recovery_chain.py` pass | Integration |
| TS-24 | implement-phase.md doc contract | I.2.b has no evaluation order, reason codes, seven evidence options or third-case wording; it has the plan-mode invocation, the unresolved-RECOVER_SCRIPT sentence and the mixed-outcome sentence | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- Bytecode: the suite's existing scans find no `__pycache__` under `em-workflow/` after the run (NFR5)

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Plan mode returns one of taskstop / append / residual per target task, none for `noop_terminal` | TS-1, TS-10, TS-12, TS-17, TS-21 |
| AC-2 | Outstanding tasks get no action; a non-task-id element is an argument error | TS-3, TS-4 |
| AC-3 | Plan results equal today's decision for the same inputs | TS-5 to TS-13, TS-16 (task0001 compares with the single-task CLI) |
| AC-4 | No second taskstop after a re-run; a recorder-failed task gets no action | TS-19, TS-20 |
| AC-5 | I.2.b step 1 shortened, with the required rules kept | TS-24; manual read-through below |
| AC-6 | Tests for AC-3 and AC-7 to AC-10 written first and observed failing | task0001's test record |
| AC-7 | Several candidates give the first-recorded one | TS-2 |
| AC-8 | A mismatching re-run target or launch timestamp gives residual, journal unchanged | TS-14, TS-15 |
| AC-9 | `noop_terminal` gives no action; append's reason is the one passed to the helper | TS-10, TS-12, TS-17 |
| AC-10 | A first run never returns a same-session extension code | TS-11 |
| AC-11 | The whole suite passes; pinned wording converted | Test Verification command; TS-24 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-21 |
| FR2 | task0001 | TS-3, TS-4 |
| FR3 | task0001 | TS-3, TS-18, TS-19 |
| FR4 | task0001 | TS-1, TS-2, TS-5, TS-6, TS-7, TS-8, TS-9, TS-10, TS-11, TS-12, TS-13 |
| FR5 | task0001 | TS-12, TS-14, TS-15, TS-18 |
| FR6 | task0001 | TS-12, TS-14, TS-15, TS-19, TS-20 |
| FR7 | task0001 | TS-10, TS-12, TS-16, TS-17 |
| FR8 | task0002 | TS-24 |
| FR9 | task0001 | TS-23 |
| FR10 | task0002 | TS-24 |
| FR11 | task0001 | TS-1, TS-2, TS-3, TS-5 to TS-17, TS-20; task0001's test record |
| FR12 | task0001 | TS-11 |
| NFR1 | task0001 | TS-23 |
| NFR2 | task0001 | TS-4, TS-21 |
| NFR3 | task0001 | TS-13, TS-14, TS-15 |
| NFR4 | task0001 | TS-17, TS-21, TS-22 |
| NFR5 | task0001 | TS-23; bytecode scans |
| NFR6 | none | manual diff check below |

## Manual Testing (E2E Not Possible)
- [ ] Option-name cross-check on the integrated tree: every plan-mode option and record key that implement-phase.md I.2.b step 1 names is accepted by the merged script, and the script's help text states the record vocabulary that step 1 cites.
- [ ] Read-through of I.2.b step 1: it reads as "run plan mode, stop what it says, re-run with the stop results, route the answers". Every citer outside the region still finds its term: workflow-schema.md, the Journal bullet, the Agent index writer, the Orchestrator-side read, the Stale-launched caveat and I.2.c.
- [ ] NFR6: the feature diff against base_commit changes no `version` in any `plugin.json` or in `.claude-plugin/marketplace.json`, and no feature document or task plan states a version change.

## Performance / Security Verification (if applicable)
- TM-1: re-run records are checked against the current agent index and journal before use — TS-14 and TS-15 assert residual, no helper invocation and a byte-identical journal.
- TM-2: argument and record-file shape checks reject before any read — TS-4, plus the task0001 AC-1 cases for `--feature` and malformed record files, assert exit 2, empty stdout, no helper invocation and a byte-identical journal.
- TM-3: re-run values travel only in a file — a task0001 AC-1 test asserts plan mode rejects any would-be record-value option. A task0002 AC-2 doc-contract assertion checks that I.2.b step 1 states the Write-tool file and path-only passing.
- TM-4: only task-id-shaped journal task values are acted on — a task0001 AC-2 test puts an off-shape task value on a `launched` line and asserts no key, no helper invocation and no observation built from it.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit scenarios (TS-1 to TS-22) | 22 | 22 | 0 | 0 |
| Integration scenarios (TS-23, TS-24) | 2 | 2 | 0 | 0 |
| Security (TM-1 to TM-4) | 4 | 4 | 0 | 0 |
| Manual checks | 3 | 0 | 0 | 3 |
| Total | 31 | 28 | 0 | 3 |
