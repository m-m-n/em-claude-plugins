# Implementation Plan: stopguard-medium-findings

## Overview

Resolve the five medium review findings on `em-workflow/hooks/queue_stop_guard.py`
(enumeration-root containment, per-Stop cost, payload cwd as the root input,
`read_journal` documentation, layout-path duplication) while the hook stays a
fail-open net. One task, task0001, carries the whole change.

## Technology Stack

- **Language**: Python 3, standard library only (NFR1).
- **Tests**: the standard library unit-test runner, run as
  `python3 -m unittest discover -s tests`.
- **New dependencies**: none. No license entry is recorded because no
  dependency is added (`project.license` is `none`).

## Layer Structure

| Layer | File | Responsibility |
|-------|------|----------------|
| Hook | `em-workflow/hooks/queue_stop_guard.py` | Stop hook: resolves the enumeration root, filters active candidates, decides whether to block the turn |
| Tests | `tests/test_queue_stop_guard.py` | Runs the hook as a subprocess and loads it as a module; existing tests stay as they are, new tests are added |

Allowed dependency direction: tests depend on the hook; the hook depends on the
standard library only. The sibling hooks `queue_launch_guard.py`,
`queue_failure_net.py` and `queue_taskstop_net.py` are neither imported nor
changed (NFR4).

## Shared Components

None. The feature has a single task, so no component is built by one task and
used by another. The components the change touches are specified in
`tasks/task0001.md`.

## Conventions

- **Error handling (fail-open, NFR2)**: every unexpected state ends with no
  output and exit 0. No change turns a condition that ended with exit 0 into
  exit 2.
- **Dependencies (NFR1)**: standard library only; no child process and no
  repository top-level query.
- **Scope (NFR4)**: ownership and ambiguity rejection, the journal and sidecar
  locations, the parallel-slot computation, the three-consecutive-block cap and
  the exclusion of reused task ids keep their current meaning.

## Cross-task Design Decisions

### D1: One task for all five findings

- **Decision**: a single task, task0001, implements FR1 to FR5 and the tests.
- **Rationale**: every finding changes `em-workflow/hooks/queue_stop_guard.py`
  and adds tests to `tests/test_queue_stop_guard.py`; FR1 and FR3 change the
  same path (the root walk and its input). A split would place parallel tasks
  on the same two files with no separable contract between them.
- **Affected tasks**: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A project whose layout sits at `$HOME` itself is no longer resolved from below `$HOME` | Low | Medium: the hook stops refilling slots for that project; it never blocks wrongly | Intended by FR1; task0001 AC-2 pins that a layout strictly below `$HOME` still resolves |
| Evaluating freshness first changes the candidate set or its order | Low | Medium | FR2 keeps set and order; the existing suite runs unchanged (TS-7) and TS-3 pins the call order |
| New subprocess tests depend on the runner's home directory | Medium | Low | New subprocess tests set `HOME` explicitly in the child environment |
| The freshness test depends on wall-clock timing | Medium | Low | The test sets the journal's modification time explicitly instead of waiting |
| Module-loading tests leave bytecode next to the hook, which is shipped with the plugin | Low | Medium | Load the hook without writing bytecode, as the existing loader does |

## Open Questions

- [ ] A start directory outside `$HOME` still walks to the filesystem root
  (FR1 keeps that walk). A layout left in a shared ancestor outside `$HOME`
  can still be adopted for a project with no layout of its own. Containment
  outside `$HOME` would need its own requirement.
- [ ] A start that reaches `$HOME` only through a symlink is treated as outside
  `$HOME` (SPEC.md assumption a2), so the same residual applies to it.
