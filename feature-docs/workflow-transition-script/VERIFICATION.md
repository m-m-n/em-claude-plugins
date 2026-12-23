# Verification Document: workflow-transition-script

## Overview
**Feature**: workflow-transition-script / **SPEC.md**: `feature-docs/workflow-transition-script/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/workflow-transition-script/IMPLEMENTATION.md`

## Build Verification
- Command: none. `project.components.main.build_command` is empty, and the
  scripts are interpreted.
- Expected: not applicable.

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, and no new failure compared with the
  implement-phase `base_commit`.
- Coverage target: no line-coverage tool is configured. Every scenario below
  has at least one automated test, except TS-26, which is an inspection.

### Test Scenarios from SPEC.md
TS-1 to TS-16 are SPEC.md's scenarios. TS-17 to TS-28 are derived from the
plan for requirements that SPEC.md gives no scenario. TS-29 to TS-40 were
added by review rework round 1 for task0005 to task0009.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | phase-state upsert: new ID, same ID with equal content, diverging content (a packet or patch `status` change included), worker_runs transitions, `self_write_set` once, re-answer, Nth classification entry, candidate rejected by `validate_phase_state` | `written` / `noop` / `protocol_error` as SPEC.md states. `noop` and `protocol_error` leave the file bytes unchanged | Unit |
| TS-2 | First commit exits 0 | `committed` true, `retried` false, `stop_reason` null, `commit` equals the branch's new HEAD | Integration |
| TS-3 | One exit 4 (the branch advanced between capture and commit lock) | Re-capture, refresh and re-derive, then a successful retry. `retried` true | Integration |
| TS-4 | Two exit 4 | `stop_reason` `second_exit4`, and no reset runs. The re-applied write stays uncommitted in the worktree and off the branch: on abort the terminal write, and on a non-abort op that op's write | Integration |
| TS-5 | routeback commit exits 4, 1, 2 or 3 | No retry, `stop_reason` `unexpected_commit_exit`, worktree and branches untouched | Integration |
| TS-6 | launch: in_progress, failed and set-aside-failed parts | One commit holding all three parts. The set-aside part gets no branch. An empty set gives `committed` false and `commit` null, and commit-docs.sh is not run | Integration |
| TS-7 | launch retry | A task that failed between the attempts moves to the failed part. An empty re-derived set makes no retry commit | Integration |
| TS-8 | wake | merged and failed statuses, files append that skips listed paths, and the notes marker, all in one commit. A task verified merged but reported failed or malformed is written failed | Integration |
| TS-9 | routeback | `reset_set` and `journal_lines` come from queue-state. The record is unquoted. A task with no journal event gets no record. When not admissible after the refresh, nothing is written and the result is `routeback_not_admissible` | Integration |
| TS-10 | gate-rejected and abort kinds | gate-rejected writes `failed` + `decision`. abort without `--failed-kind` uses `abort_failed_kind` (`infra` when every reset task is orphaned or stale-launched). With `--failed-kind decision` it writes `decision` | Integration |
| TS-11 | start | `base_commit` is written only when absent. `failed_kind` is cleared after a prior `failed` | Integration |
| TS-12 | complete | `completed_at_commit` equals commit-docs.sh's third argument on the first attempt and on the retry | Integration |
| TS-13 | Byte preservation | Bytes outside the target fields are unchanged, and `queue_state_core` reads the result (`workflow_has_unread_form` false) | Integration |
| TS-14 | `--on-exit4 stop` on a non-routeback op, and routeback without stop | exit 2, empty stdout | Integration |
| TS-15 | Refresh targets the branch name | A branch advance after the capture yields exit 4 handling, and the ref is never rewound | Integration |
| TS-16 | queue-state.py fails | `stop_reason` `queue_state_failed`, no write and no commit | Integration |
| TS-17 | validate_phase_state FR8 fix | A map-keyed answer without `question_id` is accepted. `packet_id: null` is accepted in phase-state answers. `--kind answers` still requires `packet_id`. The duplicate patch-id check is unchanged | Unit |
| TS-18 | phase-state.py input robustness | A record off the C6 shape gives `protocol_error`, file untouched. An object-tagged YAML file, an unreadable or non-JSON record, or an unloadable validator exits 1 with empty stdout. Argument errors exit 2. No input text on stdout or stderr, and no `__pycache__` under `em-workflow/scripts/` | Unit |
| TS-19 | workflow-transition.py untrusted text | Hostile notes, paths and rejection text are written as single-line escaped scalars that read back intact. An input off C3/C4 or naming an unregistered task gives `input_invalid` with nothing written. No input or file text on stdout or stderr | Integration |
| TS-20 | workflow-transition.py argument validation | Off-shape feature or task id, a misplaced op argument, a non-subset `--set-aside-failed`, or an `--input` inside the integration worktree: exit 2 with empty stdout and no git command run | Integration |
| TS-21 | implement-phase.md prose replacement | Every named site invokes the script with the C1 op and arguments, and keeps no capture substitution, `reset --hard` or direct commit-docs.sh call. The idiom-split paragraph is gone and no refresh-before-capture wording remains. Route-back uses `--on-exit4 stop` with the proof kept. The abort leftover is described. Input files are written outside the worktree | Doc test |
| TS-22 | phase-state.md and SKILL.md prose | The idempotency section cites `phase-state.py upsert`. The phase-state exit-4 recovery is capture-first with `base_revision` set to the captured tip and one retry. The SKILL.md exit-4 paragraph cites the script and `--on-exit4 stop` and is capture-first | Doc test |
| TS-23 | workflow-schema.md Writer paragraph | Names `scripts/workflow-transition.py --op routeback`. Still says other scripts, hooks and worker patches never write the record. The other paragraphs are unchanged | Doc test |
| TS-24 | Guard compatibility | Every script invocation line in the edited prose gets neither ask nor deny from destructive-guard and interpreter-mismatch-guard with `CLAUDE_BATCH` set | Integration |
| TS-25 | commit-docs.sh unchanged | The existing RECOVERY CONTRACT byte pin passes, and the file equals base_commit | Unit |
| TS-26 | No plugin version change | `em-workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` show no version change against base_commit | Inspection |
| TS-27 | Test-first and whole suite | Each task's test record shows its new or updated tests failing before the implementation or prose edit. The whole suite shows no new failure against base_commit | Integration |
| TS-28 | implement-phase.md uncommitted-state wording | The abort terminal-commit exception bullet no longer says that no other exit-4 call site leaves uncommitted state or that it covers exactly the abort stop. It states that an op stopping at its second exit 4 leaves its re-applied write uncommitted and off the branch, that a stop on another non-zero commit-docs.sh exit after the write does the same, and that develop Step A's resume-entry refresh discards the leftover. The bullet keeps its name and its abort re-derivation text, and no reset or discard step is added | Doc test |
| TS-29 | phase-state upsert on a pre-change `classification` mapping | The stored mapping stays as entry 0 with its content unchanged. A record at index 1 gives `written` and the file then holds a two-entry list: the mapping, then the new entry. A record at index 0 equal to the mapping gives `noop` with the file bytes unchanged; a different one, or an index above 1, gives `protocol_error` with the file bytes unchanged. An upsert of another kind into such a file gives `written` and keeps the mapping as entry 0 | Unit |
| TS-30 | phase-state.py hardening | A phase-state file with a repeated mapping key exits 1 with empty stdout and the file untouched. A record that matches what is stored, in a file whose candidate `validate_phase_state` rejects, gives `protocol_error` with the file untouched. A symbolic link at `feature-docs`, at the feature directory, at `phase-state` or at the file exits 1 with the link target untouched, also for a feature named `feature-docs`. A path off `{root}/feature-docs/{feature}/phase-state/{name}.yaml` exits 1 | Unit |
| TS-31 | wake for a task with no report | A `report` `none` entry with `merge_verified` true is written `merged` only when `liveness_resolved` is true. With `liveness_resolved` false or null its status is not written and stays as committed, and the rest of the wake is written. `merge_verified` false still writes `failed`. A non-null `liveness_resolved` on an entry whose `report` is not `none`, or a missing or non-boolean value, gives `input_invalid` with nothing written | Integration |
| TS-32 | launch writes the retry-consumed record | With `--retried` and `--retry-round R`, each retried task in the in_progress, failed or set-aside part gets `notes` equal to `retry-consumed: round R` in the same launch commit. A retried task outside the three parts gets no record. A retried task whose `notes` begins with `report-name-write-rejected:` gives `input_invalid` with nothing written and the marker intact. The exit-4 retry re-derives the record. `--retried` without `--retry-round`, the reverse, or a retried task outside `--tasks` exits 2 with empty stdout | Integration |
| TS-33 | complete admission | When a registered task is not `merged` in the post-refresh workflow.yaml, complete writes nothing, makes no commit and gives `complete_not_admissible`, on the first attempt and on the exit-4 retry (a task that leaves `merged` between the attempts included). With every task `merged` it writes as TS-12 states | Integration |
| TS-34 | Commit only on a real change | An attempt whose edits leave workflow.yaml byte-identical and that writes no audit record (a wake that re-admits only listed paths, a start on an already started phase) gives `committed` false, `commit` null and `stop_reason` null, and commit-docs.sh is not run. An untracked file elsewhere under `feature-docs/` stays uncommitted and off the branch | Integration |
| TS-35 | Relative `--project-root` | Run from the project root with `--project-root .`, every op commits as with the absolute path, and commit-docs.sh receives the absolute integration worktree path as its first argument | Integration |
| TS-36 | No symbolic link on the write path | When `feature-docs`, the feature directory, `phase-state` or the target file under the integration worktree is a symbolic link, the op gives `write_failed`, the link target is byte-identical afterwards, and nothing is committed | Integration |
| TS-37 | Stopped wake leaves no untracked audit file | A wake that creates `phase-state/batch-audit.yaml` and then stops after the write (`second_exit4`, `commit_failed`) leaves no such file once it returns. A file that was changed after the op wrote it is kept. An audit file that existed before the run is left with the op's append uncommitted. After develop Step A's refresh, a later wake commit holds no audit record of the stopped run | Integration |
| TS-38 | implement-phase.md rework round 1 prose | Step I.2.b's wake input names `liveness_resolved` and when it is true. The batch retry passes `--retried` and `--retry-round` on its launch and defines the `retry-consumed: round R` record and how it is read. Step I.3 maps `complete_not_admissible` to a stop and report. The abort terminal-commit exception bullet states the audit-file removal and that Step A discards the tracked leftover. The wake-phase refresh is a C8 invocation, and no text forbids the `refs/heads/` name | Doc test |
| TS-39 | integration-refresh.py | Captures the tip from `refs/heads/em-workflow/F/integration` and resets to it while holding `em-workflow-merge.lock`. A tag with the branch's short name does not change the target. A worktree whose `HEAD` is not that branch, or that is not its own top level, gives `git_failed` with nothing reset. While another process holds the lock, the script waits and does not reset. Argument errors exit 2 with empty stdout. Its invocation lines pass destructive-guard and interpreter-mismatch-guard with `CLAUDE_BATCH` set | Integration |
| TS-40 | phase-state.md and SKILL.md recovery prose | The phase-state exit-4 recovery, the artifact-commit exit-4 recovery, the SKILL.md exit-4 recovery and the Step A resume-entry refresh invoke C8, and no procedure step in them runs `git reset` or captures with its own `git rev-parse`. The phase-state recovery sets `base_revision` to C8's `tip`. A directly re-applied packet or patch status change first compares the original and the re-read entry on every field other than `status` (and, for a packet, other than each `questions[].status`), and any difference is the `protocol_error` terminal | Doc test |

## Code Quality Verification
- Format: none configured (`format_command` is empty).
- Static analysis: none configured. `em-workflow/scripts/check-plugin-invariants.py`
  runs inside the test suite through `tests/test_check_plugin_invariants.py`.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | workflow-transition.py performs capture, refresh, queue-state, write and commit for all seven ops and returns the four-key result | TS-2, TS-6, TS-8, TS-9, TS-10, TS-11, TS-12 |
| AC2 | Write sets come from queue-state output plus op arguments and the input file | TS-6, TS-7, TS-8, TS-9, TS-10 |
| AC3 | `--on-exit4 stop` is required on routeback, rejected elsewhere, and makes any non-zero commit exit a stop | TS-5, TS-14 |
| AC4 | phase-state.py upsert returns noop, written or protocol_error, and noop and protocol_error never touch the file | TS-1, TS-18 |
| AC5 | The named prose sites call the scripts, the idiom-split paragraph is gone, and no refresh-then-capture form remains | TS-21, TS-22 |
| AC6 | Tests exist for the prose-defined cases, failed before the implementation, and the whole suite passes | TS-27 |
| AC7 | The plan states which validator owns which phase-state check | IMPLEMENTATION.md D1 (inspection) |
| SC-1 | All functional requirements implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | `python3 -m unittest discover -s tests` |
| SC-3 | Security requirements satisfied | Performance / Security Verification below |
| SC-4 | Documentation complete | TS-21, TS-22, TS-23, TS-28, TS-38, TS-40 |
| SC-5 | Code review completed | review phase result |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0002, task0007 | TS-2, TS-14, TS-20, TS-35 |
| FR2 | task0002, task0007 | TS-2, TS-3, TS-4, TS-15, TS-35, TS-36 |
| FR3 | task0002, task0006, task0007 | TS-6, TS-7, TS-8, TS-9, TS-10, TS-11, TS-12, TS-31, TS-32, TS-33, TS-37 |
| FR4 | task0002, task0007 | TS-2, TS-3, TS-4, TS-6, TS-16, TS-34 |
| FR5 | task0002, task0003, task0004 | TS-5, TS-14, TS-21, TS-22 |
| FR6 | task0002, task0003, task0007 | TS-4, TS-21, TS-28, TS-37 |
| FR7 | task0001, task0005 | TS-1, TS-18, TS-29, TS-30 |
| FR8 | task0001, task0005 | TS-1, TS-17, TS-30 |
| FR9 | task0003, task0004, task0008, task0009 | TS-21, TS-22, TS-28, TS-38, TS-39, TS-40 |
| FR10 | task0004 | TS-23 |
| FR11 | task0001, task0002, task0003, task0004, task0005, task0006, task0007, task0008, task0009 | TS-27 |
| NFR1 | task0002, task0003, task0004, task0006, task0008 | TS-9, TS-10, TS-11, TS-12, TS-21, TS-28, TS-31, TS-32, TS-33, TS-38 |
| NFR2 | task0002, task0007 | TS-13, TS-36 |
| NFR3 | task0001, task0002, task0003, task0004, task0006, task0008 | TS-18, TS-19, TS-21, TS-22 |
| NFR4 | task0001, task0002, task0003, task0004, task0009 | TS-24, TS-39 |
| NFR5 | task0002, task0003 | TS-25 |
| NFR6 | task0001, task0002, task0003, task0004 | TS-26 |

## E2E Testing
Not applicable. The project has no E2E framework (SPEC.md: Existing E2E
tests: None).

## Manual Testing (E2E Not Possible)
- [ ] Read Step I.1 through Step I.3 of `em-workflow/references/implement-phase.md`
  once, end to end. Confirm that each replaced site:
  - names its op and arguments;
  - says where the input file is written;
  - maps every `stop_reason` and exit code to that site's existing stop and
    report.
- [ ] TS-26: run `git diff <base_commit> -- em-workflow/.claude-plugin/plugin.json .claude-plugin/marketplace.json`
  and confirm that no `version` line changed.

## Performance / Security Verification (if applicable)
- Performance: no requirement (SPEC.md Performance Goals: none).
- TM-1: each value from the input is written as a single-line escaped
  double-quoted scalar, and the candidate is checked for an unread form
  before writing. Checked by TS-19 and TS-13 (hostile notes, paths and
  rejection text read back intact, and `workflow_has_unread_form` false).
- TM-2: closed-schema validation of the wake and routeback input before any
  write. Checked by TS-19 (`input_invalid`, nothing written, branch and
  worktree unchanged).
- TM-3: no file, input or child-process text on stdout or stderr. Checked
  by TS-19 and TS-16 (stdout is exactly the four-key document, and stderr
  holds no input or file text).
- TM-4: argument shape validation, argument vectors with no shell, and exit
  2 before any git command. Checked by TS-20 and TS-14.
- TM-5: capture from the branch ref, refresh by branch name, the captured
  tip as the expected base tip, and a bounded retry. Checked by TS-15, TS-3
  and TS-4 (the concurrent commit survives, and the retry is bounded at
  one). Rework round 1: complete re-judges from the post-refresh state on
  every attempt (TS-33), and the prose-side capture and refresh hold the
  shared merge lock and use the full ref (TS-39, TS-40).
- TM-6: a diverging upsert re-statement gives `protocol_error`, and the
  candidate passes `validate_phase_state` before the single write. Checked
  by TS-1 and TS-18 (file bytes unchanged on `protocol_error`). Rework
  round 1: a repeated key is rejected at load, and the candidate is
  validated before `noop` as well (TS-30).
- TM-7: safe YAML load of the phase-state file. Checked by TS-18 (an
  object-tagged file exits 1, the file is untouched, and nothing is
  constructed) and, from rework round 1, TS-30 (repeated keys and linked
  path components exit 1).
- TM-8: untrusted text travels only in JSON files outside the integration
  worktree, and the scripts take no free-text argument. Checked by TS-20
  (`--input` inside the worktree is exit 2) and by TS-21 and TS-22 (the
  prose's input-file instructions, with no report text on any command
  line).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit (scripts) | 6 (TS-1, TS-17, TS-18, TS-25, TS-29, TS-30) | 6 | 0 | 0 |
| Integration (scripts) | 26 (TS-2 to TS-16, TS-19, TS-20, TS-24, TS-31 to TS-37, TS-39) | 26 | 0 | 0 |
| Doc tests (prose) | 6 (TS-21, TS-22, TS-23, TS-28, TS-38, TS-40) | 6 | 0 | 0 |
| Process and constraints | 2 (TS-26, TS-27) | 1 | 0 | 1 |
| Manual read-through | 1 | 0 | 0 | 1 |
| Security (TM-1 to TM-8) | 8 | 8 | 0 | 0 |
