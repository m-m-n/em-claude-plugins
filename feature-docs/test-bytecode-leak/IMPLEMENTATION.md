# Implementation Plan: test-bytecode-leak

## Overview

Stop bytecode cache writes under `em-workflow/` and `em-review/` that come
from the by-path loads of nine test modules and from the sibling loads of two
em-workflow entry scripts, and add a regression test that runs those targets
in child processes and fails on any such write. The feature is one task (D1).

## Technology Stack

- **Language**: Python 3 (the test environment named in test/README.md)
- **Test framework**: the standard library's unittest only (NFR2)
- **New dependencies**: none

## Layer Structure

| Layer | Location | Responsibility in this feature |
|---|---|---|
| Plugin scripts | `em-workflow/scripts/` | The two entry scripts load a sibling script by path without writing bytecode |
| Test suite | `tests/` | Nine modules load plugin files by path without writing bytecode; a new module detects a regression |

Dependency direction: tests load plugin scripts by path or run them as child
processes; plugin scripts never load anything under `tests/`.

## Shared Components

None. The feature is one task (D1), so no component is used across a task
boundary.

## Conventions

### C1: Scoped bytecode suppression for a by-path load

- Every load of a plugin file by path, in a plugin script or in a test
  module, turns the interpreter's bytecode-writing flag
  (`sys.dont_write_bytecode`) on for that load only: from locating the file
  through executing the loaded module's body.
- The value the flag had before the load is put back on every exit of the
  load, a normal return and an exception alike.
- The flag is never set process-wide (at module level, or anywhere without
  putting the previous value back).
- This is the form the repository's existing loaders already use, for
  example the validator loaders of `tests/test_report_name_entry.py` and
  `em-workflow/scripts/phase-state.py`.

### C2: No test writes under the plugins

- Probe files and script copies live in temporary directories the test
  creates.
- The regression test sends any bytecode its child processes would write into
  a cache-prefix directory it creates, so a regression never writes under
  `em-workflow/` or `em-review/` while the test runs.

### C3: Kept names and behavior (NFR1)

- `_load_sibling`, `load_validator` and `load_report_name_entry` keep their
  names, return values and error behavior.
- `em-workflow/scripts/feature-docs-entry.py` keeps naming
  `report-name-entry.py` as the owner of the failed-task selection.

## Cross-task Design Decisions

### D1: One task

- **Decision**: FR1, FR2 and FR4 are implemented by one task (task0001); FR3
  follows from them.
- **Rationale**: Tasks run in parallel without ordering. The FR4 regression
  test passes only when every FR1 and FR2 change is present:
  `tests/test_feature_docs_entry.py`, one of the FR1 targets, runs both entry
  scripts in child processes, so even the test-side targets need FR2. A split
  would leave a task whose own regression test cannot pass in its worktree.
- **Affected tasks**: task0001

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A by-path load of a plugin file outside the nine modules and two scripts writes bytecode in a full run | Low: a scan of `tests/`, `em-workflow/scripts/`, `em-workflow/hooks/` and `em-review/` at create-plan found no other load without the C1 form | FR3 fails at verify | VERIFICATION.md TS-5 and TS-6 run the whole suite from a state without `__pycache__` and look under both plugins |
| The regression test misses a write because the cache-prefix path does not match the repository root (a checkout reached through a symlink) | Low | A leak passes unnoticed | The detector matches the root both as found and fully resolved, and a non-vacuity check (task0001 AC-4) shows it reports a planted write |
| A target module fails in the child for an environmental reason | Low | The regression test fails without a leak | The failure message names the target and carries the child's exit status and output |

## Open Questions

None.
