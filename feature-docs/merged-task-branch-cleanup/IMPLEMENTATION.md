# Implementation Plan: merged-task-branch-cleanup

## Overview

Step I.2.a's clean re-attempt and Step I.2.c's route-back cleanup in
`em-workflow/references/implement-phase.md` stop deleting a task's worktree
and branch and instead set them aside into the `retired/` namespace with
non-forced git operations. The worktree-task-workflow skill gains FR9's rule.
destructive-guard, I.2.b step 4 and `cleanup-task.py` stay unchanged.

## Technology Stack

- **Documents**: Markdown procedure text — `em-workflow/references/implement-phase.md`
  (orchestrator protocol) and `em-workflow/skills/worktree-task-workflow/SKILL.md`
  (implementer discipline).
- **Tests**: Python 3 standard library `unittest` only, collected by
  `python3 -m unittest discover -s tests` (NFR1).
- **git CLI**: `worktree move`, `branch -m`, `worktree add -b`, `rev-parse`.
  Already a dependency; this feature adds no new dependency (no license
  entry to record; `project.license` is `none`).

## Layer Structure

| Layer | Responsibility | May depend on |
|-------|----------------|---------------|
| Procedure documents | Normative text the orchestrator and the implementer follow | nothing in this feature |
| Document tests | Read the documents and assert their statements; the extraction test also runs the repository copy of `em-workflow/hooks/destructive-guard.py` as a child process | documents, the guard |
| Git behaviour tests | Build throwaway repositories under a temporary directory and run git there | the Set-aside operation contract below (never the real repository, never `~/.claude`, NFR2) |

Documents never reference tests.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Set-aside operation contract | The git operations that set task T's worktree and branch aside, and the re-creation that follows in Step I.2.a | See "Set-aside operation contract" below | task0001 (states it in implement-phase.md and pins it in document tests), task0003 (runs it in throwaway repositories), task0004 (adds step 0 to the document and to the throwaway-repository helper) |
| Set-aside failure record | How a set-aside failure in Step I.2.a, while another task is launched or in flight, is persisted, and how the queue reads and retries it | See "Set-aside failure record" below | task0005 (helper, implement-phase.md, workflow-schema.md, README and their tests); task0004's parent-check failure is one of the failures it records |

### Set-aside operation contract

**Names.** Placeholders are spelled `{feature}`, `{T}`, `{n}` and `$WT_ROOT`
in every document and test; `$WT_ROOT` keeps its existing meaning in
implement-phase.md. Sources: the task worktree `$WT_ROOT/{T}` and the task
branch `em-workflow/{feature}/{T}`. Targets: the set-aside worktree
`$WT_ROOT/retired/{T}-{n}` and the set-aside branch
`em-workflow/{feature}/retired/{T}-{n}`.

**Precondition.** At least one source is present. The worktree source is
present when an entry exists at `$WT_ROOT/{T}`; the branch source is present
when `refs/heads/em-workflow/{feature}/{T}` resolves. When neither is
present there is nothing to set aside and no step runs.

**Steps, in this order** (argument words listed after `git`; each path or
ref argument is one shell word, written double-quoted in the document as the
existing `git worktree add -b` line of Step I.2.a is):

| # | Step | Operation | Runs when |
|---|------|-----------|-----------|
| 0 | Parent check | When an entry exists at `$WT_ROOT/retired`, it must be a directory and must not be a symbolic link (a link to a directory and a dangling link both fail); an absent entry passes. Not a git operation | always (precondition holds) |
| 1 | Choose n | For n = 1, 2, …: `rev-parse`, `--verify`, `--quiet`, `refs/heads/em-workflow/{feature}/retired/{T}-{n}`. n is the first value for which that check exits non-zero AND no file, directory or symbolic link exists at `$WT_ROOT/retired/{T}-{n}` | always (precondition holds) |
| 2 | Parent directory | Create `$WT_ROOT/retired` with its parents; an existing directory is not an error (not a git operation) | always |
| 3 | Worktree move | `worktree`, `move`, `$WT_ROOT/{T}`, `$WT_ROOT/retired/{T}-{n}` | the worktree source is present |
| 4 | Branch rename | `branch`, `-m`, `em-workflow/{feature}/{T}`, `em-workflow/{feature}/retired/{T}-{n}` | the branch source is present |
| 5 | Re-creation (Step I.2.a only) | The existing Step I.2.a form: `worktree`, `add`, `-b`, `em-workflow/{feature}/{T}`, `$WT_ROOT/{T}`, `em-workflow/{feature}/integration` | steps 2–4 all ran without a failure |

- n is chosen afresh for every set-aside, including the completion of a
  partial one (only one source present). Steps 3 and 4 of one set-aside use
  the same n.
- Stop at the first failure: a failed check at step 0, or a non-zero exit of
  step 2, 3 or 4, ends the set-aside of T at that step. No later step runs,
  nothing is retried with other flags, and no other git command is run in its
  place. A step 0 failure leaves both sources untouched and creates nothing.
- No step carries `--force`, `-f`, `-M`, `-D` or `-d --force`, and no step
  is a `worktree remove` (FR1, FR5).
- The operations are run from the same working directory as the existing
  `git worktree add -b` of Step I.2.a (no `-C`); none of them depends on
  which worktree's HEAD is current.

**Postcondition (no failure).** Nothing exists at `$WT_ROOT/{T}` and
`refs/heads/em-workflow/{feature}/{T}` does not resolve. The set-aside branch
points at the old branch tip. The set-aside worktree is a registered worktree
holding the old working tree, uncommitted changes and untracked files
included. When both sources were set aside together, its HEAD is attached to
the set-aside branch.

**Postcondition (failure at step k).** Every step before k stays done; step k
and every later step did not happen. The failed operation and git's message
(for step 0, the reason the check failed) are available to the caller as
data.

### Set-aside failure record

Added in review round 1. Applies to a set-aside failure (any step 0 to 4 of
the contract above) of a task T selected in an entry into Step I.2.a.

**Terminal or not.** Decided after the entry's launch loop: when no task of
the entry was launched (no `launched` event appended after the selection-time
replay) and no task is in flight, the failure is terminal and the existing
terminal path applies unchanged (abort phase, `failed_kind` `decision`, no
record). Otherwise the record below is written.

**Writer.** `em-workflow/scripts/journal-append-failed.py` with `--journal`
(the feature's `journal.jsonl`), `--task {T}` and `--reason set-aside-failed`,
invoked once per such T after the launch loop and before the journal re-read
of the launch-state write set. `set-aside-failed` becomes the fourth member of
the helper's closed reason set; this is the same single helper exception to
"the orchestrator never writes the journal", adding no writer.

| Pre (inside the helper's lock) | Result |
|---|---|
| T has no journal event, or T's own last event is `failed` | one line appended: `event` `failed`, `task`, `at`, `reason` `set-aside-failed`, in that key order (the existing line builder); outcome `appended` |
| T's own last event is `launched`, `merged` or any other event | no write; outcome `noop_terminal` |
| `--launch-at` given with this reason | usage error, non-zero exit, decided before the journal is opened; no write |

The journal path preconditions (exists, not a symbolic link) and the outcome
JSON are the helper's existing ones.

**Launch-state write set.** A third part, the **set-aside-failed part**: each
T whose record outcome in this entry was `appended`. It is written
`tasks.{T}.status = failed` (no `branch`, no `notes`) in the entry's one write
set and one launch-state commit, named in the commit subject with the other
parts; the Empty write set rule counts it. Any other outcome, or a non-zero
exit, is recorded in the phase report (outcome or diagnostics as data) and T
is not written.

**Readers (no code change).** With the record as T's last event: Step I.2.a
does not select T as unlaunched (it has an event, and the event's line matches
no route-back record); Step I.2.b step 1 reconciles T as `failed`, whatever
workflow.yaml says, so Step I.2.c's failure handling takes over once the
in-flight tasks drain; `queue_stop_guard.py` classifies T as failed and does
not block naming T; `queue_launch_guard.py` admits a later launch of T (a
launch after `failed`).

**Retry.** For a task whose journal last event is this record, the retry of
Step I.2.c (offered interactively, auto-selected once in batch) is the Resume
guard's Clean re-attempt: the set-aside runs again (completing a partial one,
FR4) and T is re-created and launched only when it has no failure. A failure
on the retry follows the terminal-or-not rule above: terminal, it takes the
existing terminal path; otherwise it writes a new record (the helper appends
over a last `failed` event) and counts as the task's next failure under the
existing Step I.2.c rules. The same-worktree
retry bullet and the Step A.6 paragraph are not edited (FR2). `failed_kind`
for this reason is `decision` under the existing abort rule.

## Conventions

- **Terminology**: English documents and test names say "set aside" /
  "set-aside" for 退避. The word `retired` appears only inside the namespace
  names above, apart from implement-phase.md's existing "retired task id".
- **Document tests**: assertions run on whitespace-normalized text; raw-text
  assertions are used only for byte identity and line-wrap literals, never
  mixed with normalized ones. Every matcher of new wording has a negative
  proof against a verbatim excerpt captured from base_commit plus a
  non-vacuity guard, following the existing document tests under `tests/`.
- **Pins invalidated by an edit**: a wording or digest pin in an existing
  test that the same task's edit invalidates is updated in that task. A
  recomputed digest carries a comment naming this feature and the task, as
  the existing pin comments do. Pre-change sample constants are history and
  stay unchanged.
- **Plugin version**: the repository is exempt (versions are raised by the
  repository's Actions workflow); no task touches a plugin version.
- **Redaction**: no changed document contains an absolute path under a home
  directory or a Notion URL (NFR4; `em-workflow/references/doc-redaction.md`).

## Cross-task Design Decisions

### D1: The set-aside is git command steps in implement-phase.md

Written as steps of the procedure document; no new script (SPEC A1).
Affected: task0001, task0003.

### D2: Order — parent directory, worktree move, branch rename; stop at the first failure

`git worktree move` does not create a missing parent directory, so
`$WT_ROOT/retired` is created first. The worktree move carries the realistic
failure modes (a locked worktree, initialized submodules), so it runs before
the rename: when it fails, T is left untouched. A rename failure after a
successful move leaves "worktree set aside, branch still present", which the
next set-aside of T completes (FR4). Settles SPEC A2. Affected: task0001,
task0003.

### D3: "As written in the procedure" is proven in two halves

SPEC AC4 asks that the set-aside run as the procedure states it. task0001's
document tests prove that implement-phase.md states exactly the Set-aside
operation contract (the argument words of its commands, after placeholder
expansion and shell word splitting, equal the contract's). task0003's tests
prove that the contract's operations behave as FR1, FR2, FR4 and FR5 require
in throwaway repositories. Neither task reads the other's test module.
Affected: task0001, task0003. The same split holds for step 0: task0004
states it in the document and runs it in the throwaway-repository helper.

### D4: The parent check comes first

The check of `$WT_ROOT/retired` runs before n is chosen and before the
parent directory is created, so a link or a non-directory at that path stops
the set-aside before anything is created or moved. The parent-directory step
then only ever creates a missing real directory. Affected: task0004, and
task0005 through the failure record (a step 0 failure is recorded like any
other).

### D5: A pre-launch set-aside failure is persisted as a journal `failed` event

The record goes into the journal through the existing narrow helper rather
than into workflow.yaml alone, because every reader of queue state (Step
I.2.a's selection, Step I.2.b step 1, the stop hook, the launch guard) already
classifies a task by its journal last event, and a task with no event is
unlaunched to all of them. A workflow.yaml-only record would need every hook
changed. Affected: task0005.

### D6: The retry of a set-aside-failed task is the clean re-attempt

A task whose set-aside failed has no kept implementer worktree to reuse, and
a partial set-aside has to be completed before the task is re-created (FR4).
The way back is Step I.2.c's ordinary failure handling, not Step A.6, which
restores only its two corrections. Affected: task0005.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| An existing test pins the old wording or a digest of an edited slice and was not found while planning | Medium | Medium | task0001 runs the whole suite against base_commit; a newly failing pin is updated in the same task and recorded as a deviation |
| The documented commands and the operations task0003 runs drift apart | Low | Medium | Both follow the Set-aside operation contract; task0001 pins the document side argument by argument (D3) |
| The installed git behaves differently for `worktree move` (parent directory, lock handling) | Low | Low | task0003 runs the real git; D2 creates the parent directory whether or not git would |
| task0004 and task0005 both edit the set-aside paragraph of implement-phase.md and its document test module | Medium | Low | They edit different sentences (the step list vs. the failure handling); the parent-side adoption protocol resolves a conflict |
| The helper call of the Set-aside failure record does not return `appended` (journal missing, I/O error) | Low | Medium | Reported in the phase report; T stays unlaunched, and the stop hook's consecutive-block cap bounds any repeated demand to launch it |

## Open Questions

None. The question of a later entry re-selecting a task whose set-aside
failed is settled by the Set-aside failure record (review round 1).
