# Implementation Plan: orphan-recovery-plan

## Overview

`em-workflow/scripts/recover-orphaned-task.py` gains a plan mode (`--plan`)
that returns, for every orphan-recovery target task of a feature, the next
action (taskstop / append / residual). `em-workflow/references/implement-phase.md`
Step I.2.b step 1 shrinks to "follow those actions: TaskStop as instructed,
then re-run". The decision results of the existing chains do not change.

## Technology Stack

- **Language**: Python 3, standard library only (NFR1) - the script and its tests
- **Documents**: Markdown - the implement-phase protocol; its doc-contract tests are Python unittest modules
- **Test runner**: `python3 -m unittest discover -s tests` (workflow.yaml `project.components.main`)
- **New dependencies**: none, so no license entry is needed

## Layer Structure

| Layer | Responsibility | May depend on |
|-------|----------------|---------------|
| Orchestrator protocol (implement-phase.md I.2.b step 1) | runs plan mode, calls the harness TaskStop for each taskstop action, re-runs plan mode with the stop results, routes append / residual / non-zero exit | plan-mode CLI (SC-1 to SC-4), harness TaskStop, queue-state.py |
| Plan mode (new, inside recover-orphaned-task.py) | target derivation, evidence collection, re-run record verification, output assembly | the existing decision chains of the same script |
| Existing decision chains (the single-task entry point decide(), the same-session extension chain, the helper invocation) | the 9-step legacy chain, the same-session extension, the helper outcome mapping | journal-append-failed.py |
| Journal writer (journal-append-failed.py, unchanged) | the only writer of `failed` on this path | journal.jsonl |
| Data (read-only for plan mode) | journal.jsonl, agents.jsonl, the transcripts directory, the task worktree, the task branch | - |

Dependencies point downward only. Plan mode never re-implements a chain step:
it calls the existing chain functions, so they stay the single decision logic
(FR4). Plan mode never writes the journal itself; only the helper does (FR7,
NFR4).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC-1 Plan-mode CLI | selects plan mode and carries its inputs | detailed below; violations are usage errors (SC-4) | task0001 (implements), task0002 (documents and instructs) |
| SC-2 Plan output document | one action per target task | detailed below; printed only on exit 0 | task0001, task0002 |
| SC-3 Stop-results record file | carries the re-run values back to the script | detailed below; the only channel for re-run values (TM-3) | task0001, task0002 |
| SC-4 Exit-code contract | tells the caller how to treat a run | detailed below | task0001, task0002 |

### SC-1 Plan-mode CLI

Working directory: `{project_root}` (D1's default transcripts-directory
derivation stays based on the working directory).

| Option | Required | Contract |
|--------|----------|----------|
| `--plan` | yes | selects plan mode |
| `--feature F` | yes | one path segment: non-empty, no `/`, no `\`, no NUL, not `.` or `..` (TM-2) |
| `--project-root P` | yes | made absolute. WT_ROOT is `P/.claude/worktrees/em-workflow/F`; the journal is `WT_ROOT/journal.jsonl`; the agent index is `WT_ROOT/agents.jsonl`; the task worktree is `WT_ROOT/{T}`; the task branch is `em-workflow/F/{T}` |
| `--outstanding LIST` | no | comma-separated; every element fully matches the task-id shape (Conventions); the outstanding set is the union of all occurrences; absent means no outstanding call (FR2, TM-2) |
| `--stop-results FILE` | no | the SC-3 file; absent means every target is on its first run |
| `--marker`, `--current-session-id`, `--current-session-start`, `--transcripts-dir`, `--journal-helper` | no | same meaning as in the single-task CLI (D2 session resolution, D1 override, helper override for tests) |
| `--task`, `--journal`, `--agents-index`, the seven evidence inputs | - | rejected together with `--plan` (usage error) |

Without `--plan` the single-task CLI keeps its output and exit codes (FR9);
the plan-only options (`--feature`, `--project-root`, `--outstanding`,
`--stop-results`) are usage errors there.

### SC-2 Plan output document (exit 0 only)

stdout holds exactly one JSON document: an object whose only key is `tasks`.
`tasks` maps a task id to exactly one action object, in ascending numeric
task-id order. A task that gets no action has no key (outstanding tasks,
tasks whose final event is not `launched`, helper `noop_terminal`). With no
target the `tasks` mapping is empty.

| `action` | Keys (exactly these) | Meaning |
|----------|----------------------|---------|
| `taskstop` | `action`, `target`, `launched_at` | call TaskStop on `target`; `launched_at` is the raw `at` of the task's last `launched` journal event (a string, or null when absent), to be echoed back in SC-3 |
| `append` | `action`, `reason` | the script's own helper invocation appended `failed`; `reason` is the reason actually passed to the helper: `orphaned` or `stale-launched` |
| `residual` | `action`, `code` | `code` is one of the existing SC6 residual reason codes; this run left that task's journal lines unchanged |

### SC-3 Stop-results record file

A JSON object mapping a task id (task-id shape) to a record with exactly
these four keys:

| Key | Type | Content |
|-----|------|---------|
| `target` | non-empty string | copied from that task's taskstop action |
| `launched_at` | string or null | copied from that task's taskstop action |
| `stop_result` | string | the TaskStop outcome for `target`: `not-running` or `error` |
| `launch_termination` | string | harness evidence about this launch: `terminated`, `running`, `launch-accepted`, `error` or `output-idle` |

- Any other token in `stop_result` / `launch_termination` is accepted and
  evaluates as unproven, exactly as in today's chain (never a usage error,
  never a pass).
- A structural deviation is a usage error (SC-4): the file is unreadable or
  not a JSON object, a key is off the task-id shape, a record misses or adds a
  key, or a value has the wrong type.
- A record for a task that is not a target in this run is ignored.
- The orchestrator writes the file with its file-writing tool to a path
  outside the integration worktree; no record value is ever placed on a
  command line (TM-3).

### SC-4 Exit-code contract

| Exit | stdout | Journal | Caller treatment |
|------|--------|---------|------------------|
| 0 | exactly one SC-2 document | changed only by the helper appends that the document reports as `append` | per action |
| 2 | empty | untouched (nothing evaluated, no helper call) | Residual for every target task |
| 1 | empty | the failing task untouched; appends made for tasks processed earlier in the same run may exist | Residual for every target task, then re-read queue-state.py |

Diagnostics go to stderr only. Usage and input-file errors exit 2; internal
errors (an absent journal directory, a helper failure, an unexpected error)
exit 1.

## Conventions

- **Task-id shape**: `task` followed by one or more ASCII digits, matched
  against the whole string. Applied to `--outstanding` elements, SC-3 keys and
  every journal task value plan mode considers as a target (TM-2, TM-4).
- **Reason codes**: only the existing closed SC6 set; no new code (A-7). A
  re-run target mismatch is `agent-identity-unproven`; a re-run `launched_at`
  mismatch is `launch-changed`.
- **Doubt is residual (NFR3)**: an observation plan mode cannot make is passed
  as unrecognized, never as a passing value; no elapsed time or idle interval
  stands in for evidence.
- **Processing order**: targets in ascending numeric task-id order; at most one
  helper invocation per task per run; the first internal error ends the run.
- **Citation, not restatement**: implement-phase.md cites the script's
  docstring / `--help` for the evaluation order, the reason codes and the
  record vocabulary; it never restates the order or the codes (FR8).

## Cross-task Design Decisions

### CD-1: Plan mode lives in recover-orphaned-task.py

The plan is returned by `recover-orphaned-task.py --plan`, not by
queue-state.py (A-1). Unchanged by this feature: queue-state.py,
journal-append-failed.py, workflow-schema.md, `em-workflow/hooks/queue_agent_index.py`.
Affected tasks: task0001, task0002.

### CD-2: First run and re-run

- A target with no SC-3 record (first run): the Agent index target selection
  follows implement-phase.md's Orchestrator-side read - the task's latest
  agents.jsonl entry, and its first usable candidate (the first non-empty
  string of its candidate list, in recorded order) becomes a taskstop. With no
  entry or no usable candidate, the existing single-task decision runs with
  the D2 inputs and no evidence input.
- A target with a record (re-run): the record is verified first (TM-1); a
  verified record runs the existing single-task decision with the full
  evidence set - the script-observed worktree and branch, the task worktree
  path, and the record values.
- The script-observed worktree and branch never enter the decision on a first
  run, so a first run never reaches the same-session extension (FR12).
- A task with a record never gets a taskstop (FR6).
- The orchestrator re-runs once per reconcile step. A re-run can return a
  taskstop only for a task without a record, which needs the agent index to
  have changed between the runs. The orchestrator does not act on such a
  taskstop and treats the task as Residual (NFR3).

Affected tasks: task0001 (implements), task0002 (documents first run, then
TaskStop, then re-run with records).

### CD-3: Re-run values travel in a file

The taskstop target is text read from agents.jsonl. The re-run values reach
the script only through the SC-3 file, never as command-line values (TM-3).
Affected tasks: task0001 (no per-value option exists), task0002 (the protocol
says so).

### CD-4: taskstop carries launched_at

FR6 needs the orchestrator to pass back the launch identity, and FR5 makes the
script the only party that reads the journal, so the taskstop action carries
`launched_at` next to `target`. This adds one key to SPEC.md's
`{action, target}` shape. Affected tasks: task0001, task0002.

### CD-5: Non-zero exit and mixed outcomes

A non-zero exit is Residual for every target task. When appends and residuals
mix (in one run, or across an exit 1), the orchestrator re-reads queue-state.py
after the appends; Resume takes the residual first and ends, and the appended
`failed` events stay (A-8; queue-state.py's existing `resume_route` order).
Affected tasks: task0001 (exit codes), task0002 (routing).

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A doc-contract test that pins removed I.2.b wording is missed | Medium | suite failure at verify | task0002 lists every pinning module found, including the step-1 digest pin in `tests/test_resume_launched_reconcile.py`; its AC requires no new failure compared with base_commit |
| Plan-mode results drift from the existing decision | Medium | a wrong `failed` append or a missed recovery | plan mode calls the existing chain functions; task0001's tests compare plan results with the single-task CLI on the same inputs |
| A helper failure follows an earlier append in the same run | Low | exit 1 coexists with a journal write for another task | the run stops at the failing task; the caller treats the run as Residual and re-reads queue-state.py (CD-5); listed as an open question |
| The orchestrator cannot classify a TaskStop response | Medium | residual instead of recovery | unknown tokens evaluate as unproven (safe side); the protocol forbids rounding an observation up to `terminated` |
| The branch lookup is unavailable | Low | the extension ends at `task-artifacts-missing` | treated as an unrecognized observation (safe side) |

## Open Questions

- [ ] NFR2 says a non-zero exit carries no journal write. In a multi-task run,
      exit 1 at a later task can follow an append made for an earlier task.
      The plan keeps the failing task untouched, stops the run there, and has
      the caller treat the whole run as Residual and re-read queue-state.py.
- [ ] The taskstop action carries `launched_at` in addition to SPEC.md's
      `{action, target}` (CD-4).
- [ ] Plan mode takes `--feature` and `--project-root`, which SPEC.md's
      request example does not show, so the script can locate the journal,
      the agent index and `$WT_ROOT/{T}` itself (FR5, SC-1).
- [ ] NFR6 has no test scenario in SPEC.md; it is checked at verify as a diff
      check (VERIFICATION.md).
