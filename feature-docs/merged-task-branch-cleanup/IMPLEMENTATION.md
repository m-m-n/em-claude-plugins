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
| Set-aside operation contract | The git operations that set task T's worktree and branch aside, and the re-creation that follows in Step I.2.a | See "Set-aside operation contract" below | task0001 (states it in implement-phase.md and pins it in document tests), task0003 (runs it in throwaway repositories) |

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
| 1 | Choose n | For n = 1, 2, …: `rev-parse`, `--verify`, `--quiet`, `refs/heads/em-workflow/{feature}/retired/{T}-{n}`. n is the first value for which that check exits non-zero AND no file, directory or symbolic link exists at `$WT_ROOT/retired/{T}-{n}` | always (precondition holds) |
| 2 | Parent directory | Create `$WT_ROOT/retired` with its parents; an existing directory is not an error (not a git operation) | always |
| 3 | Worktree move | `worktree`, `move`, `$WT_ROOT/{T}`, `$WT_ROOT/retired/{T}-{n}` | the worktree source is present |
| 4 | Branch rename | `branch`, `-m`, `em-workflow/{feature}/{T}`, `em-workflow/{feature}/retired/{T}-{n}` | the branch source is present |
| 5 | Re-creation (Step I.2.a only) | The existing Step I.2.a form: `worktree`, `add`, `-b`, `em-workflow/{feature}/{T}`, `$WT_ROOT/{T}`, `em-workflow/{feature}/integration` | steps 2–4 all ran without a failure |

- n is chosen afresh for every set-aside, including the completion of a
  partial one (only one source present). Steps 3 and 4 of one set-aside use
  the same n.
- Stop at the first failure: a non-zero exit of step 2, 3 or 4 ends the
  set-aside of T at that step. No later step runs, nothing is retried with
  other flags, and no other git command is run in its place.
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
are available to the caller as data.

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
Affected: task0001, task0003.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| An existing test pins the old wording or a digest of an edited slice and was not found while planning | Medium | Medium | task0001 runs the whole suite against base_commit; a newly failing pin is updated in the same task and recorded as a deviation |
| The documented commands and the operations task0003 runs drift apart | Low | Medium | Both follow the Set-aside operation contract; task0001 pins the document side argument by argument (D3) |
| The installed git behaves differently for `worktree move` (parent directory, lock handling) | Low | Low | task0003 runs the real git; D2 creates the parent directory whether or not git would |

## Open Questions

- [ ] After a set-aside failure in Step I.2.a, T is not re-created in that
      entry (FR5). The SPEC does not state what happens to T on later
      entries: it stays unlaunched and is selected again, and the failure
      repeats while its cause stays. No observed case; not planned.
