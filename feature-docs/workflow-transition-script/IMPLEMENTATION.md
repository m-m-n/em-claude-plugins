# Implementation Plan: workflow-transition-script

## Overview
Two new scripts take over steps the orchestrator prose spells out by hand:
`em-workflow/scripts/workflow-transition.py` (seven implement-phase state
transitions, each capture-first with a bounded exit-4 retry) and
`em-workflow/scripts/phase-state.py upsert` (idempotent phase-state record
upsert). The prose in implement-phase.md, phase-state.md and the develop
SKILL.md is rewritten to invoke them.

## Technology Stack
- **Language**: Python 3. `workflow-transition.py` uses the standard library
  only (NFR2).
- **PyYAML**: an existing runtime dependency of em-workflow, used by
  `phase-state.py` to read and write phase-state YAML (SPEC A6).
- **git / bash / flock**: existing prerequisites, reached through
  `commit-docs.sh` and the script's own `git rev-parse` / `git reset --hard`.
- **New dependencies**: none. `project.license` is `none`, so no license
  constraint applies, and there is nothing new to record.

## Layer Structure
1. **Orchestrator prose** (implement-phase.md, phase-state.md,
   skills/develop/SKILL.md) decides when a transition happens. It writes the
   untrusted-text input files and reads the result document.
2. **Transition scripts** (`workflow-transition.py`, `phase-state.py`) perform
   the write-and-commit mechanics.
3. **Existing primitives**, unchanged except for the FR8 fix:
   - `queue-state.py`, run as a child process;
   - `commit-docs.sh`, run as a child process, unchanged (NFR5);
   - `hooks/queue_state_core.py`, loaded by path;
   - `validate-worker-output.py`, loaded by path; only `validate_phase_state`
     changes (FR8).

Dependencies point downward only. A script never reads prose, and no
existing primitive calls a new script.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 workflow-transition.py CLI | Run one implement-phase state transition with the fixed capture, refresh, queue-state, derive, write, commit sequence and a bounded exit-4 retry | Pre: arguments valid per C1 details. Post: exit 0 with exactly one C2 document on stdout, or exit 2 / exit 1 with empty stdout | task0002 (implements), task0003, task0004 (invoke in prose) |
| C2 Result document and stop vocabulary | The only stdout of C1 | Pre: none. Post: exactly the four keys, values from the closed sets below | task0002, task0003, task0004 |
| C3 Wake input document | Carry report-derived facts into the wake op | Pre: JSON file written with the Write tool outside the integration worktree. Post: the op validates it before any write (TM-2) | task0002, task0003 |
| C4 Routeback input document | Carry report notes into the routeback op | Same as C3 | task0002, task0003 |
| C5 Per-op write sets and commit subjects | What each op writes and the exact commit subject | Pre: post-refresh workflow.yaml and queue-state output. Post: one write set, one commit (or none, where stated) | task0002, task0003 |
| C6 phase-state.py upsert CLI and record document | Upsert one record into a phase-state file under the idempotency rules | Pre: the record JSON file and the existing phase-state file. Post: one result document. The file changes only on `written` | task0001 (implements), task0004 (invokes in prose) |
| C7 validate_phase_state | Structural schema gate for a whole phase-state document | Pre: a parsed mapping. Post: a list of errors, empty when valid | task0001 (changes it and calls it), task0004 (cites it) |

### C1 details: workflow-transition.py CLI
- Form:
  `python3 {transition_script} --op OP --feature F --project-root P [op arguments]`.
  `{transition_script}` is resolved exactly as Step I.0 step 4 resolves
  `cleanup-task.py`, and every substituted value is shell-escaped as one
  whole argument, as the cleanup-task invocation already states (NFR4).
- OP is one of `start`, `launch`, `wake`, `routeback`, `gate-rejected`,
  `abort`, `complete`.
- Op arguments:
  - `launch` only, and all three required on it: `--tasks T...` (one or
    more), `--selection-extent N` (a non-negative integer), and
    `--set-aside-failed T...` (zero or more, a subset of `--tasks`).
  - `wake` and `routeback` only, and required on them: `--input FILE`.
  - `abort` only, optional: `--failed-kind infra|decision`.
  - All ops: `--on-exit4 retry|stop`, default `retry`. `routeback` requires
    `stop`, and every other op rejects `stop`.
- Only long options are accepted, and prefix abbreviation is disabled.
- `--feature` must match `^[a-z0-9][a-z0-9-]*$`. Every task id must match
  `^task[0-9]+$`.
- `--input` must name a path that does not resolve inside the integration
  worktree.
- Any violation of the rules above exits 2 with empty stdout, before any
  git command (TM-4, TM-8).
- Derived values: the integration worktree is
  `P/.claude/worktrees/em-workflow/F/integration`, and the branch is the
  literal `em-workflow/F/integration`. Sibling scripts and
  `hooks/queue_state_core.py` are located from the script's own file
  location only, never from the cwd or an argument.
- Exit codes:
  - 0: a C2 document was printed. This includes every stop.
  - 2: argument error, empty stdout.
  - 1: an internal failure that prevents producing a document, empty
    stdout.

### C2 details: result document
- Keys, and nothing else:
  - `committed` (bool);
  - `commit`: the new commit's 40-hex SHA as reported on commit-docs.sh's
    `COMMITTED:` line. It is null when no commit was made: an empty launch
    write set, a commit-docs.sh NOOP, or any stop;
  - `retried` (bool, true when an exit-4 retry was attempted);
  - `stop_reason`: null on success, else one token of the closed
    vocabulary below.
- `stop_reason` vocabulary (closed):

  | Token | When | Writes left in the worktree |
  |---|---|---|
  | `second_exit4` | The retry's commit also exits 4 | The re-applied write, uncommitted (FR6, D3) |
  | `unexpected_commit_exit` | `--on-exit4 stop` and commit-docs.sh exits non-zero | The write, uncommitted |
  | `commit_failed` | `--on-exit4 retry` and commit-docs.sh exits 1, 2 or 3, or prints no recognizable result line | The write, uncommitted |
  | `queue_state_failed` | queue-state.py exits non-zero or prints no parseable document | None |
  | `routeback_not_admissible` | `routeback.admissible` is false after the refresh | None |
  | `git_failed` | The capture or the refresh fails | None by this attempt |
  | `input_invalid` | The `--input` file is unreadable, is not JSON, breaks the C3/C4 schema, or names an unregistered task | None |
  | `write_failed` | A target field has a form the line editor cannot edit safely, the edited text has an unread form, or writing a file fails | None |

- Text read from workflow.yaml, the journal, the input file or a child
  process never appears on stdout or stderr. stderr carries fixed text and
  path names only (TM-3).

### C3 details: wake input document
A JSON object with exactly two keys:
- `tasks`: an object keyed by registered task ids. Each value has exactly
  these four keys:
  - `report`: `merged`, `failed`, `malformed` or `none`. `malformed` covers
    a returned task whose report is missing or malformed. `none` is for a
    task listed only for its step-1 result.
  - `merge_verified`: true, false or null. It is the Step I.2.b step-1
    ancestor-check result for a task whose journal or report claims
    `merged`, and null when that check did not run for the task.
  - `admitted_paths`: a list of strings, the deviation paths the
    orchestrator admitted under the Deviation auto-addition rule.
  - `write_rejection`: null, or an object with exactly `path` and
    `rejection_text` (strings). It is set only when the orchestrator honored
    the field.
- `audit_records`: a list of batch-audit records, each with exactly the nine
  fields of the batch audit record file (`references/phase-state.md`). The
  list is empty outside `--batch`.

### C4 details: routeback input document
A JSON object with exactly one key, `tasks`. It is an object keyed by task
ids, and each value has exactly one key, `notes` (a string or null): the
implementer's report notes for that task.

### C5 details: per-op write sets and commit subjects
All values are read from the post-refresh workflow.yaml and from the
queue-state.py run of that same attempt. The retry re-derives everything
this way and replays no earlier diff.

- `start`: `implement.status = in_progress`.
  - `implement.base_commit` is set to the captured tip only when it is
    absent or null.
  - `implement.failed_kind` is set to null only when the prior status was
    `failed`.
  - Subject: `docs({feature}): implement phase start`.
- `launch`: three parts over the `--tasks` set.
  - In_progress part: state `in_flight` and `last_launched_line > N`. Write
    status `in_progress` and branch `em-workflow/{feature}/{T}`.
  - Failed part: state `failed` and `last_launched_line > N`. Write status
    `failed` and the branch.
  - Set-aside-failed part: the remaining `--set-aside-failed` tasks. Write
    status `failed` only.
  - When all three parts are empty, nothing is written and commit-docs.sh is
    not run.
  - Subject: `docs({feature}): launch {T1}, {T2}, …`, naming every task of
    the write set in ascending task-id order, separated by a comma and a
    space.
- `wake`: one write set holding the three kinds of write below. Subject:
  `docs({feature}): implement wake phase reconcile`.
  - Status `failed`: every task whose state is `failed`, and every listed
    task with `merge_verified` false or `report` `failed` / `malformed`.
  - Status `merged`: every other listed task with `merge_verified` true. A
    listed task with `merge_verified` true and `report` `failed` or
    `malformed` is therefore written `failed` (D6).
  - A task whose status already equals the derived value gets no status
    write.
  - Each admitted path not already in the task's `files` is appended to
    them. A path already there is a no-op.
  - Notes: for each `write_rejection`, `tasks.{T}.notes` is set to the
    literal `report-name-write-rejected:`, a space, the path, a space, and
    the rejection text.
  - The `audit_records` are appended to `phase-state/batch-audit.yaml` in
    the same commit.
- `routeback`: the routeback op uses `routeback.reset_set` and
  `routeback.journal_lines` of this attempt's queue-state.py run.
  - `create-plan.status = needs_update`, `implement.status = pending` and
    `implement.failed_kind = null`.
  - For each reset task: `status = pending`, and `notes` = the C4 value when
    the input has an entry for it.
  - For each task in `journal_lines`: `routeback_failed_journal_line` = that
    value as an unquoted decimal.
  - Subject: `docs({feature}): implement route back to planning`.
- `gate-rejected`: `implement.status = failed` and
  `implement.failed_kind = decision`. Subject:
  `docs({feature}): implement route-back gate rejected`.
- `abort`: `implement.status = failed`. `implement.failed_kind` is
  `--failed-kind` when given, else `failure_policy.abort_failed_kind` of this
  attempt's run. Subject: `docs({feature}): implement phase aborted`.
- `complete`: `implement.status = completed` and
  `implement.completed_at_commit` = this attempt's captured tip, which is
  also the attempt's commit-docs.sh third argument (rule R2). Subject:
  `docs({feature}): implement phase completed`.

### C6 details: phase-state.py upsert
- Form: `python3 {phase_state_script} upsert --file F --record J`.
  - `{phase_state_script}` is resolved like `{transition_script}`.
  - F is the phase-state YAML file.
  - J is a JSON record file the orchestrator wrote with the Write tool
    outside the integration worktree.
- Long options only, prefix abbreviation disabled. An argument error exits 2
  with empty stdout.
- Record document: a JSON object with these keys.
  - `kind`: one of `packet`, `answer`, `worker_run`, `artifact`, `patch`,
    `classification`.
  - `key`: required for `packet` (the packet_id) and `answer` (the
    question_id), and absent otherwise.
  - `index`: required for `classification`, as a 0-based list position, and
    absent otherwise.
  - `entry`: the entry exactly as stored. For an answer, `question_id` may
    be omitted, and when present it must equal `key`.
  - Any other shape, including the kinds `spec_change` and
    `resolved_input_cache`, gives `protocol_error`.
- Identity:
  - packet: its key;
  - answer: its key;
  - worker_run: `request_id`;
  - artifact: the pair (`path`, `produced_by`);
  - patch: `patch_id`;
  - classification: its position.
- stdout is exactly one of `{"result": "noop"}`, `{"result": "written"}` or
  `{"result": "protocol_error"}`, with exit 0.
- A read failure exits 1 with empty stdout and the file untouched. Read
  failures are: an unreadable or non-JSON record, an unreadable phase-state
  file or one the safe load rejects, missing PyYAML, and a validator that
  cannot be loaded.
- No git command and no commit.

### C7 details: validate_phase_state
- It stays the structural gate.
- After the FR8 fix, an `answers` entry may omit `question_id`, which is
  then read from its map key, and `packet_id: null` is accepted in
  phase-state answers.
- `--kind answers` keeps requiring `packet_id`.

## Conventions
- **Untrusted text channel (NFR3)**: implementer-report text and answers
  reach a script only through a JSON file written with the Write tool
  outside the integration worktree. Command lines carry only ids, integers,
  closed tokens and paths.
- **No echo**: scripts never print file or input text. stderr lines are
  fixed text plus a path, following queue-state.py.
- **Path-loaded modules**: a module loaded by file path is located from the
  loading script's own location. Bytecode writing is off for that load only,
  and the caller's setting is restored on every exit, as queue-state.py does
  for queue_state_core. No `__pycache__` appears under `em-workflow/`.
- **Tests**:
  - New test modules import the standard library only. The suite enforces
    this through `tests/test_assumptions_reversible_criterion.py`.
  - They drive the scripts as child processes, `python3 <script>`, rather
    than loading them in-process.
  - Git scenarios run against throwaway repositories under a temporary
    directory.
  - The CPU is never loaded on purpose: no busy loops and no parallel stress
    to provoke a race. Races are made deterministic, for example by a stub
    that advances the branch.
- **Doc tests (FR11)**: a test whose anchor or hash pins an edited region is
  updated first and observed failing before the prose edit.
- **Version**: no task changes any plugin version (exempt repository).

## Cross-task Design Decisions

### D1: Validation ownership (FR8, SPEC AC7)
- Identity and idempotency judgments live only in `scripts/phase-state.py`:
  - the re-statement comparison;
  - the worker_runs transition table;
  - the one-time `self_write_set` rule;
  - classification by position;
  - the re-answer rule.
- Structural schema validation stays in `validate-worker-output.py --kind
  phase-state`, through `validate_phase_state`.
- `phase-state.py` loads that module by path as a sibling and runs
  `validate_phase_state` on the in-memory candidate before writing.
- `validate-worker-output.py` gains no identity or idempotency logic, and
  its layer-3 duplicate patch-id check is unchanged. `phase-state.py`
  re-implements no structural check.
- Affected: task0001 (implements), task0004 (prose states the split).

### D2: Re-statement scope follows SPEC FR7 literally
- A diverging re-statement of a packet or a patch, a `status` change
  included, gives `protocol_error`.
- FR7 grants `written` only for:
  - a new identity;
  - a permitted worker_runs transition;
  - the one-time `self_write_set`;
  - a new classification position.
- worker_runs is the only kind whose `status` changes through the upsert,
  as phase-state.md's ID uniqueness and idempotency section states. A packet
  or patch status change is not available through the upsert.
- The phase-state exit-4 recovery prose treats a `protocol_error` from the
  upsert as the recovery's stop-and-report terminal.
- Affected: task0001, task0004.

### D3: No reset or discard beyond the fixed sequence (FR6)
- The script refreshes only at step 2 of each attempt.
- On every op, a stop after the write (`second_exit4`,
  `unexpected_commit_exit` or `commit_failed`) leaves the written files
  uncommitted in the worktree. The develop Step A resume refresh discards
  them, as it does today. Only the abort leftover is load-bearing for
  resume.
- implement-phase.md's Branch and Worktree Model is corrected to state this
  behavior:
  - its abort terminal-commit exception bullet no longer says that no other
    exit-4 call site leaves uncommitted state;
  - it states that an op that stops at its second exit 4 leaves its
    re-applied write uncommitted, and that the other stops after the write
    leave their write the same way.
- The correction changes the description only. FR6's retry and stop steps
  are unchanged, and no op gains a reset or discard step.
- The bullet keeps its name, because commit-docs.sh's RECOVERY CONTRACT
  header refers to it by that name and stays byte-identical (NFR5).
- Affected: task0002 (behavior and its tests), task0003 (wording).

### D4: Capture-first is the only form
- Every commit site the prose keeps outside the scripts is written
  capture-first: capture from the branch ref, refresh by branch name, write,
  commit with the captured tip, and on exit 4 repeat once. These sites are
  the phase-state exit-4 recovery and the SKILL.md recovery for Step B and
  verify/retrospect commits.
- No text keeps a refresh-then-capture order.
- The "Idiom split is transitional" paragraph is deleted.
- Affected: task0003, task0004.

### D5: Route-back exit-4 handling is an argument (FR5)
- The route-back site passes `--on-exit4 stop`.
- implement-phase.md keeps the unreachability proof as the reason.
- commit-docs.sh's RECOVERY CONTRACT header, which names exactly one
  excluded site, stays byte-identical.
- Affected: task0002, task0003, task0004.

### D6: Wake writes `failed` over `merged`
- When a listed wake task has `merge_verified` true and `report` `failed`
  or `malformed`, the wake op writes status `failed`, not `merged`
  (fail-closed).
- Affected: task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Many doc tests pin hashes and anchors of the regions task0003 rewrites, so one is missed | High | Medium | task0003 lists every known pinning test. The full suite must show no new failure against base_commit. A missed pin surfaces as a reported deviation |
| task0003 and task0004 both edit three cross-document pin tests | Medium | Low | They edit different sites. Conflicts resolve by parent-side adoption |
| Prose and script drift on op arguments or the input schema | Medium | High | C1-C5 are pinned here, and both sides are reviewed against them |
| Line-level editing meets a workflow.yaml form it cannot handle | Low | Medium | Stop with `write_failed` and nothing written, rather than guess. The candidate is checked against queue_state_core |
| An uncommitted write made by the orchestrator before an op is lost by the op's refresh (for example a retry-consumed notes record) | Low | Medium | Unchanged from today: the current sites also refresh before writing. The prose keeps every such write inside an op or after it |
| Rewriting a phase-state file through PyYAML changes its formatting | Medium | Low | phase-state is not under NFR2's byte rule. Key order is preserved and content is validated before the write |

## Open Questions
None.
