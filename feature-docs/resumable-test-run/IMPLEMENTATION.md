# Implementation Plan: resumable-test-run

## Overview

Add a repository-side test runner, `test/run-tests.py`, that runs the `tests/`
suite in sequential units, keeps a disposable resume record under the
worktree's git dir, and on the next start continues from the remaining units.
`tests/test_run_tests.py` exercises the runner in throwaway git repositories,
and `test/README.md` names the runner as the unit-test command. No file under a
plugin directory changes.

## Technology Stack

- **Language**: Python 3, run as `python3`; standard library only (NFR2).
- **External tool**: the `git` command-line client (`rev-parse`, `status`),
  already required by the repository.
- **New dependencies**: none, so there is no new license to record
  (`project.license` is `none`).

## Layer Structure

| Layer | Files | Responsibility | May depend on |
|---|---|---|---|
| Runner | `test/run-tests.py` | Splits the suite into units, runs them one at a time in child processes, keeps the record | git CLI; Python standard library |
| Runner tests | `tests/test_run_tests.py` | Exercise the runner inside throwaway git repositories | the runner, as a subprocess only |
| Documentation | `test/README.md` | States the unit-test command and the C1 behavior in short | none |
| Documentation test | `tests/test_test_readme_runner.py` | Pins the README's Unit Tests subsection | `test/README.md`, read as text |

- The runner is one self-contained file. It imports no repository module and
  never imports a test module in its own process; test modules are loaded only
  in the child processes. A run therefore leaves no bytecode cache of the
  runner's own in the work tree (NFR3).
- No test imports the runner; tests execute it.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| C1: runner command contract | The observable behavior of `python3 test/run-tests.py`, which the runner implements and the README describes | See "C1 details" below | task0001 (implements), task0002 (documents) |

### C1 details

- **Invocation**: `python3 test/run-tests.py`, with no arguments, at a git
  worktree's top-level. The target worktree is the one that contains the
  current directory, never the one that holds the script file.
- **Targets**: the `test*.py` files that `python3 -m unittest discover -s tests`
  loads from that worktree's `tests/` directory, in path order.
- **Units**: more than 20 target files give four contiguous units in path
  order whose sizes differ by at most one; 20 or fewer give one unit. Units run
  one at a time, never in parallel, each in its own child `python3` process
  started at the worktree top-level.
- **Record**: `run-tests-state.json`, directly under the worktree's own git dir
  (the output of `git rev-parse --git-dir` run inside the worktree). It holds
  the tested commit ID and each unit's files and state (`passed`, `remaining`
  or `running`). It is never written inside the work tree, never committed, and
  deleted once every unit has passed.
- **Resume**: a start whose HEAD equals the record's commit ID, with no
  uncommitted change to tracked files, skips `passed` units and runs the rest.
  A missing, unreadable or invalid record, or a different HEAD, starts over
  with a new record. Uncommitted changes to tracked files delete the record and
  run every unit without writing one.
- **Cut-off**: a unit left `running` by an earlier start is split in two, and
  the run continues from its first half. A cut-off unit with exactly one file
  is not split: the runner runs nothing, names the file, leaves the record
  unchanged and exits non-zero.
- **Failure**: a failing unit stops the run without being split; the next start
  on the same commit runs it again, unsplit.
- **Exit status**: 0 only when every unit has passed; non-zero otherwise.

## Conventions

- Paths the runner prints and stores in the record are relative to the
  worktree top-level and use `/`.
- Tests follow the `test/README.md` naming rules (`tests/test_<target>.py`,
  `Test<Behavior>` classes, `test_<condition>_<expected_result>` methods).
- The runner's tests use trivial test files only, reproduce a cut-off only with
  a prepared record, and never kill a process, apply load, rely on timing or run
  the real suite (NFR1, FR9).
- No task changes a file under `em-workflow/`, `em-review/` or `plugin-dev/`
  (FR8).

## Cross-task Design Decisions

### D1: The mechanism lives in a repository runner (AS-1)

The resume mechanism is this repository's own test command; nothing in
em-workflow changes, and merge keeps running the approved command verbatim.
This feature's `project.components.main.test_command` is already
`python3 test/run-tests.py` in `workflow.yaml`, so no task edits
`workflow.yaml`.

Affected tasks: task0001, task0002.

### D2: Whole-suite regression inside task worktrees

Tasks are implemented in parallel, and `test/run-tests.py` exists neither at
base_commit nor in task0002's worktree. A task's whole-suite "no new failure
compared with base_commit" comparison therefore runs
`python3 -m unittest discover -s tests` on both sides. task0001 additionally
runs the suite through its new runner (its AC-10). The integrated run through
`python3 test/run-tests.py` belongs to the verify phase (VERIFICATION.md TS-9).

Affected tasks: task0001, task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A test module passes only when another module was imported earlier in the same process, so it fails once units run in separate processes | Low | The suite fails under the runner | task0001 AC-10 and VERIFICATION.md TS-9 run the real suite through the runner; a coupling found there is reported as a plan deviation |
| The README text drifts from what the runner does | Low | Readers, create-spec included, take a wrong description of the test command | Both tasks work from C1; TS-9 checks the README and runs the runner |

## Open Questions

- None.
