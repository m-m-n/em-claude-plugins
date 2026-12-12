# Implementation Plan: implement-queue-state-script

## Overview
The implement phase's task-state judgment moves into `em-workflow/scripts/queue-state.py`,
built on a common module `em-workflow/hooks/queue_state_core.py` that the Stop
hook also runs, and the five ranges of `em-workflow/references/implement-phase.md`
named by FR8 become the script's invocation and how to read its output. task0001
builds the code; task0002 rewrites the documents and their tests. Both work
against the contracts C1-C3 below.

## Technology Stack
- **Language**: Python 3, standard library only (NFR1)
- **Tests**: unittest modules under `tests/`, run by `python3 -m unittest discover -s tests`
- **Documents**: Markdown (`references/` in English, `skills/develop/SKILL.md` in Japanese)
- **New dependencies**: none, so no license is recorded (`project.license: none`)

## Layer Structure

| Layer | File | Responsibility | May depend on |
|---|---|---|---|
| Common module | `em-workflow/hooks/queue_state_core.py` | workflow.yaml readers, journal reader (with reasons), per-task journal-state judgment including the recycled-task-id three-condition match | standard library |
| Stop hook | `em-workflow/hooks/queue_stop_guard.py` | block decision, sidecar and loop cap; re-publishes every moved name | common module, loaded by file path |
| Queue-state script | `em-workflow/scripts/queue-state.py` | orchestrator rules over the common judgment (C2), CLI (C1) | common module, loaded by file path |
| Orchestrator instructions | `em-workflow/references/implement-phase.md`, citing documents | when to run the script, which arguments to pass, how to read the output | C1 and C2 only |

The module never loads the hook or the script. The documents name only the
script's contract (C1, C2), never its internals.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| C1: queue-state CLI | Run one state computation for one feature | See C1 below | task0001 (implements), task0002 (instructs), task0003 (one read, D6 exits), task0004 (instructs) |
| C2: queue-state output | The only basis for task state decisions in the implement phase | See C2 below | task0001 (emits), task0002 (reads), task0003 (emits the D7 fields), task0004 (reads the D7 fields) |
| C3: judgment rule inventory | Every rule leaving the prose, with its owner on each side | See C3 below | task0001 (case table), task0002 (absence tests) |

### C1: queue-state CLI

- **Location**: `em-workflow/scripts/queue-state.py`, run with `python3`.
- **Required arguments**: `--feature F`, `--project-root P`.
- **Optional arguments**: `--residual` (flag); `--unresolved-liveness T`
  (repeatable); `--unreceivable T` (repeatable); `--batch` (flag);
  `--retry-consumed T` (repeatable).
- **Files read**: exactly `P/.claude/worktrees/em-workflow/F/journal.jsonl` and
  `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml`.
- **Precondition**: every `T` value fully matches the task-id shape (`task`
  followed by one or more ASCII digits).
- **Exit 0**: stdout holds exactly one JSON document (C2) and nothing else.
- **Exit 2**: an argument error, a `T` value off the task-id shape included;
  stdout is empty.
- **Exit 1**: `workflow.yaml` cannot be read; the journal directory is absent or
  the journal path cannot be read as a file; the common module cannot be
  loaded; `workflow.yaml` holds a form the readers do not read (D6). stderr
  holds a reason made of fixed text and the path concerned (TM-2); stdout is
  empty.
- **One read**: a run reads `workflow.yaml` exactly once, through the common
  module. Every reader of the run works on that one content, and a failure of
  that read is exit 1 whatever check came before it.
- **Not an error**: the journal file is absent while its directory exists;
  every task then has no journal event.
- **Postcondition**: no file is created or modified and no process is started
  (NFR4).

### C2: queue-state output

| Key | Type | Values and meaning |
|---|---|---|
| `tasks` | mapping, task id to mapping | one entry per task under workflow.yaml `tasks:` |
| `tasks.{T}.state` | string | `unlaunched`, `in_flight`, `merged`, `failed` or `unrecorded_merged` (FR2) |
| `tasks.{T}.last_launched_line` | integer or null | the 1-based physical line of the task's last `launched` journal event, whatever event follows it; null when the task has no `launched` event (D7) |
| `journal_line_count` | integer | the number of physical journal lines this run replayed, counted as QR-12 states; 0 when the journal file is absent (D7) |
| `selectable` | list of task ids | the tasks to launch now (FR3); at most 6 |
| `routeback.admissible` | boolean | true exactly when `routeback.blockers` is empty (FR4) |
| `routeback.blockers` | list of mappings with `task` and `kind` | `kind` is `status_merged`, `status_in_progress`, `in_flight` or `journal_merged`; one entry per task and kind that applies |
| `routeback.reset_set` | list of task ids | tasks whose state is `failed` together with tasks whose status is `failed` |
| `routeback.journal_lines` | mapping, task id to string | for each `reset_set` task that has a `failed` journal event: the 1-based physical line of its last `failed` event, in canonical form (digits, first digit 1-9) |
| `resume_route` | string | `gate_rejected_terminal`, `failure_handling`, `launch`, `stop_unreceivable`, `phase_complete` or `none` (FR5) |
| `failure_policy.tasks` | mapping, task id to mapping | one entry per task whose state is `failed` |
| `failure_policy.tasks.{T}.retry_allowed` | boolean | FR6 |
| `failure_policy.tasks.{T}.retry_mode` | string | `same_worktree` or `clean` |
| `failure_policy.tasks.{T}.failed_kind` | string | `infra` or `decision` |
| `failure_policy.abort_failed_kind` | string | `infra` or `decision`: the value the abort phase writes to the `implement` step's `failed_kind` |

- **Ordering**: every list of task ids, and the blockers (by task, then by the
  kind order above), is in ascending numeric task-id order (`task0010` after
  `task0009`). Mapping keys follow the same order.
- **Closed output**: no other key, and no text taken from the input files
  (titles, notes, journal reasons) appears anywhere in the output (TM-2).
  `journal_line_count` and `last_launched_line` are JSON integers, never
  strings.
- **Edge semantics** (decided here; see Cross-task Design Decisions D4):
  a journal last event `merged` with a status other than `merged` or `failed`
  (absent and unknown values included) gives `unrecorded_merged`; an empty
  `reset_set` gives `abort_failed_kind` `decision`; `retry_mode` is `clean`
  exactly when the task's journal last event is `failed` with reason
  `set-aside-failed`.

### C3: judgment rule inventory

Each rule below leaves the implement-phase.md prose. task0001's case table
(`tests/test_queue_state_script.py`, `tests/test_queue_state_shared_module.py`)
holds at least one case per rule; task0002's doc test asserts that the base
text's sentences stating each rule marked "yes" are gone from implement-phase.md.

| ID | Rule | Base range(s) | Scenario | Old prose absent |
|---|---|---|---|---|
| QR-1 | A journal last event `launched` is `in_flight`, whatever the status | :344-453, :925-938 | TS-2 | yes |
| QR-2 | Recycled task id: last event `failed`, status `pending` and a canonical record equal to that event's physical line give `unlaunched`; an absent, null, non-canonical or different record, or another status, gives `failed` | :344-453, :925-938 | TS-1 | yes |
| QR-3 | No journal event: status `merged` gives `merged` (never selected), status `failed` gives `failed`, anything else `unlaunched` | :344-453, :925-938 | TS-4 | yes |
| QR-4 | Journal last event `merged`: status `merged` gives `merged`, `pending` or `in_progress` gives `unrecorded_merged`, `failed` stays `failed` | :925-938, :1917-2014 | TS-3 | yes |
| QR-5 | Selection: `unlaunched` tasks in ascending numeric id, at most 6 minus the in-flight count; none while any task is `failed` | :344-453 | TS-5 | yes |
| QR-6 | Route-back gate: blockers are status `merged`, status `in_progress`, state `in_flight` and journal last event `merged`; admissible only without blockers; reset set and record lines as C2 | :1419-1476 | TS-6 | yes |
| QR-7 | `failed_kind`: the marker gives `decision`; otherwise a last event `failed` with reason `orphaned` or `stale-launched` gives `infra`; otherwise `decision`; the abort value is `infra` only when every reset-set task is `infra` | :1623-1738 | TS-8 | yes |
| QR-8 | Retry mode: a set-aside failure is retried by the clean re-attempt, every other failure on the same worktree | :1623-1738 | TS-9 | yes |
| QR-9 | Retry allowed: interactive, refused only by the marker; batch, refused by the marker, a consumed retry or a journal last event `merged` | :1623-1738, :1917-2014 | TS-9 | yes |
| QR-10 | Resume routing: the six routes of FR5 in order. The failure-handling route applies when any task's state is `failed` or its workflow.yaml status is `failed` (an `in_flight` task whose status is `failed` included), and yields to the stop route when an unreceivable in-flight task exists | :1917-2014 | TS-7 | yes |
| QR-11 | The Stop hook treats a task with no journal event as unlaunched whatever its status (no `merged` exclusion); its decisions are unchanged | :344-453 | TS-12 | yes |
| QR-12 | Journal lines are counted by LF only; CR, blank, malformed, unknown-event and invalid-task-id lines count but are no event; a final unterminated line counts | (workflow-schema.md, not replaced) | TS-10 | no |

## Conventions
- Only the standard library is imported. The hook's own imports stay
  standard-library-only: the common module is loaded by file path, never
  imported by module name (NFR1).
- Bytecode writing is off while the common module loads and the caller's
  setting is restored afterwards, as `destructive-guard.py` does for
  `merge_pr_allow.py` (NFR2).
- Task ids sort by their numeric part.
- Error policy: the hook stays fail-open (exit 0 on any unexpected condition,
  NFR3); the script fails loudly (C1 exit codes, stderr reason).
- No text read from `workflow.yaml` or the journal is echoed by the script
  (TM-2).
- Doc tests read document text only. They never import, run or check the
  existence of `queue-state.py` or `queue_state_core.py`: those files do not
  exist in task0002's worktree.
- Every test file loads hooks and scripts by file path with bytecode writing
  off for the load, like the existing hook tests.

## Cross-task Design Decisions

### D1: Two tasks; all code in one
The common module must exist in the same worktree as both of its consumers for
their tests to run, and two tasks creating the same new file would collide. So
task0001 holds the module, the hook change and the script; task0002 holds the
documents and the doc tests and works only against C1 and C2. Affected: task0001,
task0002.

### D2: Judgment rules move from doc tests to the case table (SPEC A10)
A doc-test assertion that pinned a judgment rule in the replaced prose is
rewritten to pin the new text or removed by task0002; the rule itself is kept
by task0001's case table. C3 is the list both sides work from, so a rule is
never dropped on one side only. Affected: task0001, task0002.

### D3: Facts only the orchestrator knows enter as arguments (SPEC A6, A7)
Residual outcomes, unresolved liveness, unreceivable in-flight tasks,
batch mode and consumed retries come from git, the agent index, the
orchestrator's own outstanding `Task()` calls and `tasks.{T}.notes` records,
which the script does not read. The orchestrator decides them, as the remaining
prose states, and passes them by C1's optional arguments. The retry-consumed
round rule (which records count in which infra auto-resume round) stays in
implement-phase.md as the condition for passing `--retry-consumed`.
`--retry-consumed` is repeatable, like the other task-valued options, because
several failed tasks can each have consumed their retry. Affected: task0001,
task0002.

### D4: Edge semantics the SPEC leaves open
Fixed in C2 so that the script and the documents agree: a merged journal event
with an absent or unknown status is `unrecorded_merged` (the base Resume prose
defines an unrecorded merged task as a journal `merged` with a status that is
not `merged`, and SPEC A3 keeps `failed`); an empty reset set aborts with
`decision` (the base abort prose writes `infra` only when each such task is
infra-caused); `retry_mode` follows the journal last event, as the base
set-aside retry paragraph does. Affected: task0001 (behaviour), task0002 (no
contrary statement).

### D5: One paragraph carries the invocation
implement-phase.md states the invocation, the arguments, the "output is the only
basis" rule, re-running after writes and the non-zero-exit handling once, in a
paragraph labelled **Queue state script** at the start of Step I.2.a. The other
replaced ranges cite it and name the C2 field they read. Run-in labels that
other documents cite (Same-cause write rejection, Retry of a set-aside failure,
Retry after an infra auto-resume, Resume) stay. Affected: task0002.

### D6: workflow.yaml forms the readers do not read stop the script (review round 1)
The common module's readers keep their results, so the Stop hook decides
exactly as at base (FR7, SPEC A10). The script does not act on a reading
those readers would get wrong: it exits 1 (C1) when `workflow.yaml` holds any
of these forms:
- a top-level `tasks:` key line followed by a comment;
- a column-0 comment line inside the `tasks:` mapping that is followed by
  an indented line before the next top-level key;
- a task whose first direct-child `status:` key has no value the status
  reader extracts, or a value that is not a plain word of ASCII letters,
  digits, `_` and `-` (a trailing comment, a quoted or tagged value);
- no task id under `tasks:`.
The detection lives in the common module beside the readers and runs over the
same single read (C1 "One read"). The hook does not call it. Indented comment
lines inside a task block stay accepted, as the readers already skip them.
Affected: task0003 (behaviour), task0004 (none: the Queue state script
paragraph's non-zero-exit rule already covers it).

### D7: The selection-time extent comes from the script (review round 1)
The launch-state write set of Step I.2.a needs to know which selected tasks
launched after the selection-time replay. The orchestrator records the
`journal_line_count` of the script run made at that entry before selection,
as that entry's selection-time extent. A task launched after it exactly when
`tasks.{T}.last_launched_line` of a later run of the same entry is greater
than that extent. The re-read after the launch loop and the re-read of the
exit-4 retry are script runs that use the same recorded extent; the retry
does not take a new one. Affected: task0003 (emits the two fields), task0004
(the I.2.a text).

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Some doc test that pins replaced wording is missed | High | Suite failure at integration | task0002 lists every candidate found by search and its AC requires no new failure compared with base_commit over the full suite |
| Existing hook tests read the hook's source text (docstrings, a comment block, the layout literal), not only its namespace | High | AC5 broken if definitions leave the hook | task0001 Design keeps those definitions in the hook as delegating definitions with unchanged text |
| The documents read a field the script does not emit, or with other values | Medium | Orchestrator acts on a missing value | C2 is the single contract; VERIFICATION.md cross-checks the field names and values of both sides |
| A rule disappears from the doc tests and never reaches the case table | Medium | Silent behaviour drift (NFR5) | C3 inventory; VERIFICATION.md checks one case per rule |
| A repository plants a module or script picked up by a relative path | Low | Code execution in the hook or by the orchestrator | TM-3 and TM-4 |

## Open Questions
- [ ] None blocks planning. Planner decisions recorded above: D3 (`--retry-consumed` repeatable) and D4 (edge semantics). The failure-handling route of QR-10 follows SPEC FR5 branch 2 (state `failed` or status `failed`), which matches the base Resume prose.
