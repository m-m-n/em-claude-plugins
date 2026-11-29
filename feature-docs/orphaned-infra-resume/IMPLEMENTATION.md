# Implementation Plan: orphaned-infra-resume

## Overview
A batch task that failed twice because of an external cause (journal reason
`orphaned` or `stale-launched`) is resumed without anyone editing
`tasks.{T}.notes`. The batch second-failure abort classifies its `failed_kind`
instead of always writing `decision`. The develop skill's existing automatic
resume accepts that value from the batch run itself. After the resume, the
implement phase gives each externally caused failed task one more automatic
retry. Only protocol documents and their tests change.

## Technology Stack
- **Language / Framework / Key libraries**: Markdown protocol documents under
  `em-workflow/`; Python 3 standard library `unittest` modules under `tests/`.
- **New dependencies**: none. `project.license` is `none`, so there is no
  license constraint and no license line to record.

## Layer Structure
There is no program layer. The documents depend on each other only through
citations, in one direction:

| Document | Owns (this feature) | Cites |
|---|---|---|
| `em-workflow/references/workflow-schema.md` | `failed_kind` vocabulary; `batch.infra_resume` key, members, unset-read rule (unchanged) | — |
| `em-workflow/references/implement-phase.md` | C1, C2, C3 below | workflow-schema.md, develop SKILL.md, batch-terminal-line.md |
| `em-workflow/skills/develop/SKILL.md` | the automatic-resume judgment (steps 1-6, cap) | workflow-schema.md, implement-phase.md Step I.2.c, batch-terminal-line.md |
| `em-workflow/references/batch-mode.md` | the `implement.failed-task` row's summary | implement-phase.md Step I.2.c, workflow-schema.md, develop SKILL.md |
| `em-workflow/references/batch-terminal-line.md` | stop-point bindings (unchanged rule; wording only) | implement-phase.md, develop SKILL.md |

A consumer document cites the owner by repository-relative path plus
step/section name. It never restates the owner's rule.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| C1 External-cause failure test (per task) | Decides whether one failed task's failure is externally caused | Pre: task T is in C2's classified set (its Step I.2.b step 1 reconciled state is `failed`, or workflow.yaml reports it as `status: failed`). Post: true exactly when T's journal last event is `failed` with reason `orphaned` or `stale-launched` (the abort-phase option's existing rule and the orphaned-`launched` convergence paragraph) AND T's `notes` does not begin with `report-name-write-rejected:`. Every other state is false (fail-closed): another reason, a last event other than `failed`, no journal event, a malformed or missing report. No signal outside the journal reason is read (no session exit code, no rate-limit text, no report text) (A6). | task0001 (owner of the text), task0002, task0004 (summary), task0005 (precondition scope) |
| C2 Batch abort classification | The value the batch second-failure abort writes | Pre: Step I.2.c batch abort phase runs: no retry remains to dispatch and nothing is in flight. Post: the single terminal write sets `failed_kind` to `infra` exactly when the classified set at that moment is non-empty and every member passes C1; otherwise `decision`. The classified set is the union of every task whose Step I.2.b step 1 reconciled state is `failed` and every task that workflow.yaml reports as `status: failed`, the same union the route-back write set uses; the two members can diverge (Step I.2.b step 3 owns workflow.yaml's own `failed` write). The write, its commit and its side-effect limits are unchanged: one write, one `commit-docs.sh` commit, no task status or notes write set. | task0001 (owner), task0003 (cites), task0004 (summarizes), task0005 (classified-set wording in both documents) |
| C3 Round-scoped retry consumption (batch only) | When a task's single automatic retry counts as consumed | The retry-consumed record the batch retry tracks in `tasks.{T}.notes` names the round it was dispatched in. The round is the infra auto-resume performed count (`references/workflow-schema.md`) read at dispatch time. For a task that passes C1, the retry counts as consumed only when its record names the current count. A record naming an earlier count, or an older record naming no round (read as count zero), is not counted. So after an infra auto-resume, each such task gets exactly one more automatic retry on its kept worktree (I.2.a resume guard), with no human `notes` edit. For a task that fails C1, a record of any round counts. A `notes` value beginning with the marker is never read as a record, and that task gets no retry in any round. Interactive runs are unaffected. The count only advances through the develop skill's single auto-resume write set, so a resume after the abort terminal-commit exception (count unchanged) grants no extra retry. Labeled paragraph anchor: `**Retry after an infra auto-resume**`. | task0002 (owner), task0001 (abort-exception consistency), task0003 and task0004 (cite Step I.2.c only) |

## Conventions

### Region ownership in shared files
Tasks run in parallel. Each task edits only its own regions, and no new test
byte-pins or digests a region owned by another task.

| File | Region | Owner |
|---|---|---|
| implement-phase.md | Branch & Worktree Model, bullet `- **abort terminal-commit exception**` | task0001 |
| implement-phase.md | Step I.2.c paragraph starting `Batch mode (\`references/batch-mode.md\`'s Non-packet gates table,` up to the `**Same-cause write rejection**` label | task0001 |
| implement-phase.md | new paragraph after the last bullet of the Same-cause block, before `### Supporting cast` | task0002 |
| implement-phase.md | everything else, including the interactive abort-phase option bullet and the Same-cause block | nobody (must stay byte-identical) |
| develop SKILL.md | auto-resume block, step 4's second paragraph only | task0003 |
| batch-mode.md | `implement.failed-task` row | task0004 |
| batch-terminal-line.md | `Precedence rule:` paragraph | task0004 |
| implement-phase.md | Step I.2.c `Batch mode` paragraph, the classification scope clause only (rework, after task0001 merged) | task0005 |
| batch-mode.md | `implement.failed-task` row, the classification clause only (rework, after task0004 merged) | task0005 |

### Literal discipline (enforced by existing tests; applies to every edit)
- implement-phase.md:
  - The first occurrence of `failed_kind` stays in Step I.1, so the Branch &
    Worktree Model and Step I.0 never spell `failed_kind`. Use "kind field"
    there.
  - Step I.2.c never puts the two backticked values next to each other with
    `/`, `,`, `or` or `and` between them, and never contains both gloss words
    of a pair ("external-cause" with "implementation-failure",
    "infrastructure-caused" with "decision-caused").
  - No missing-value phrasing ("absent `failed_kind`", "`failed_kind` is
    missing", ...).
- implement-phase.md, develop SKILL.md, batch-mode.md: no stop reason code
  literal (`implement_task_failed`, `step_needs_intervention`, ...). Cite stop
  points by name (`implement-second-failure`, `stop-condition-3`) or by
  document.
- develop SKILL.md auto-resume block: no backticked `infra` or `decision`,
  no `rounds: 0` or `cap: 2`, no key-name literal of `batch.infra_resume`
  (A3), no "decision table" / "決定表", no `gate_id`. The block's heading
  anchor occurs exactly once.
- batch-mode.md and batch-terminal-line.md: never a backticked `infra`, no
  gloss phrase ("infrastructure-caused failure", "decision-caused failure",
  "external-cause value", "implementation-failure value"), no restatement of
  the missing-value read rule. Both keep citing `references/workflow-schema.md`.
- No document gains a `gate_id`, a stop reason code, a coverage-table row or
  a `workflow.yaml` key (NFR1).

### Existing-test pins (NFR4)
When an existing test pins wording, bytes or a sha256 digest of a region this
feature edits, update the pinned literal or digest in place, in the same task
that edits the region. Recompute a digest over exactly the slice the test
already defines. Add a short comment naming this feature and the task. Never
remove or loosen an assertion, never delete a module, and never rename or
remove a test method whose ID appears in `test-docs/**/*.tests.yaml`. A
negative proof that only needs a pre-change sample keeps its sample.

### New detection test modules (NFR3, FR7)
- One new module per task, named `tests/test_orphaned_infra_resume_*.py`,
  standard library only, discoverable by `python3 -m unittest discover -s tests`.
- Each module reads only the document region its own task owns, plus
  regions this feature leaves byte-identical. Exact-wording constants are
  matched after whitespace normalization.
- Each module gives every matcher a negative proof against a verbatim
  pre-change sample (captured from the base revision, never paraphrased) or
  a synthetic variant, and includes non-vacuity guards (the slice is
  non-empty and its anchors exist).

## Cross-task Design Decisions

### D1: FR3 is met by round scoping, not by clearing `notes`
Clearing records inside the auto-resume write set would change FR2's
existing write set. It would also break the pinned invariant that the write
set touches no `tasks.*` key (`tests/test_failed_kind_resume_reentry.py`).
C3 keeps the write set unchanged and leaves `notes` untouched. That also
keeps the write-rejection marker intact. Affects task0002 (rule), task0001
(abort exception stays consistent), task0003 (no write-set change).

### D2: the abort-causing set is every task failed at abort time, from either source
The set is the union of every task reconciled `failed` and every task that
workflow.yaml reports as `status: failed` at abort time (C2). This is the
fail-closed reading of FR1's "multiple tasks": one non-external member makes
the value `decision`, including a task that only workflow.yaml records as
failed. Affects task0001, task0004 and task0005 (review round 1 rework,
finding `fbd52fff49fc6da2`).

### D3: the stop binding rule does not change
When the run stops (a `decision` value, or an `infra` value with the cap
reached), the existing Precedence rule decides the binding: same run →
`implement-second-failure`; earlier run → `stop-condition-3`. With an `infra`
value below the cap, the next Step B evaluation resumes instead of stopping,
so no row applies. batch-terminal-line.md states this as a clarification,
without a new row or code. Affects task0003 and task0004.

### D4: no migration (A5)
A feature already stopped with the old unconditional `decision` stays
stopped. No document describes a conversion.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A pinned literal or digest of an edited region is missed | Medium | Suite fails at merge | Owning task runs the full suite; Conventions "Existing-test pins" |
| Parallel edits to implement-phase.md conflict | Low | Merge conflict | Region ownership table; regions are about 20 lines apart |
| A new test pins a region another task edits | Low | Integrated suite fails | Region ownership; each new module reads only its own regions |
| Unbounded resume loop | Low | Quota / cost | TM-2 (cap, round scoping) |

## Open Questions
- [ ] None blocking.
