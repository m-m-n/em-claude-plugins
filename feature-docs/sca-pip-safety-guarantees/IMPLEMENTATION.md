# Implementation Plan: sca-pip-safety-guarantees

## Overview

The pip axis of `em-workflow/scripts/scan-dependencies.py` gets three
guarantees: a registry entry without the required pip-audit flags is rejected
(task0001), and a pip unit prepares its files only outside the reviewed tree,
reports a preparation failure as its own fixed reason, and stops at a fixed
deadline (task0002). Only the script and its tests change.

## Technology Stack

- **Language**: Python 3 (existing script, existing test suite)
- **Test framework**: standard-library `unittest`, run by `python3 test/run-tests.py`
- **Key libraries**: none added
- **New dependencies and licenses**: none. No new dependency is introduced, so
  there is no license to record. `project.license` is `none`.

## Layer Structure

The call path stays as it is:

1. Planning: `build_scan_jobs` validates each registry entry with
   `validate_ecosystem_entry` and gives either a plan or that ecosystem's
   reason. task0001 changes this layer only.
2. Running: `run_scan` hands a pip plan to one of the two routes
   (`_scan_pip_lockfile`, `_scan_pip_manifest`), which run their existing checks
   and then the shared launch loop `_audit_prepared_groups`. The loop uses the
   prepared-file scope `prepared_requirements_file`, the job construction
   `build_scan_job` and the execution step `run_ecosystem_command`. task0002
   changes this layer only.

Allowed dependency direction: planning never calls the running layer, and the
running layer never re-validates the registry entry. `build_scan_job` stays
pure and follows the form it is given; it names no required flag and takes no
time or temporary-directory decision.

## Shared Components

Both tasks declare `em-workflow/scripts/scan-dependencies.py`. Neither task
calls code the other one builds, so no placeholder and no wiring step is needed.
The table fixes who owns which part of the file and the one property the running
layer relies on.

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Registry entry validation (`validate_ecosystem_entry` and the target-form check it calls) | Decide whether a registry entry may be turned into a command | Input: one registry entry. Result: no reason, or one fixed reason. After it accepts a pip entry, the entry's `prepared_requirements` form has the flag `-r` and holds `--no-deps` and `--disable-pip` as separate arguments. Its signature and the order of its checks stay as they are | task0001 changes it; task0002 leaves it unchanged and only relies on a plan existing for accepted entries |
| Pip running layer (`prepared_requirements_file`, `_audit_prepared_groups`, the two routes, `run_ecosystem_command`, the pip reason and limit constants, the docstring of `run_scan`) | Prepare, launch and report one pip unit | Input: an accepted pip entry. Result: the unit's findings, reasons, counts and completed flag. `run_ecosystem_command` keeps the job as its only parameter | task0002 changes it; task0001 leaves it unchanged |

Each task edits only the part of the script it owns, docstrings and comments
included. A merge conflict outside its own part is resolved in favor of the
owner.

## Conventions

- **Reason policy**: every not-completed reason is a fixed token held in one
  place in the script. `run_scan` collects the reasons of all units,
  de-duplicates and sorts them and joins them with `+`, as today. No path,
  package name, version, count, elapsed time or exception text enters
  `skip_reason` or `summary` (NFR1).
- **Error-handling policy**: only failures the SPEC names become a reason. Every
  other exception keeps propagating as today, after the current prepared file is
  cleaned up (FR4).
- **Order of checks**: an existing check keeps its place and its reason. A new
  check runs after the existing ones (FR1, FR7).
- **Test policy**: standard library only, a stub `pip-audit` on a search path
  that holds nothing else, a test-owned temporary directory, no network, no long
  sleep and no CPU load (NFR5). A test that pins behaviour the SPEC changes is
  changed first and seen failing before the script is changed.
- **Existing tests**: only the tests SPEC.md lists under "Existing Tests" as to
  be changed, or as changeable under a condition that is met, are edited. The
  tests it lists as not to be changed stay byte for byte.

## Cross-task Design Decisions

### D1: Two tasks, split at the planning / running border

- **Decision**: task0001 holds FR1. task0002 holds FR2 to FR7.
- **Rationale**: FR2 to FR6 all change the same two functions, the prepared-file
  scope and the launch loop, and the same two pip test modules; splitting them
  would give two parallel tasks that rewrite the same loop. FR1 changes other
  functions and another test module, so it can run beside task0002 with no
  expected conflict and gets its own review as a security check of its own.
- **Affected tasks**: task0001, task0002.

### D2: The required-flag check lives in validation only

- **Decision**: the running layer adds no second flag check and
  `build_scan_job` stays unchanged.
- **Rationale**: SPEC.md places the check in `validate_ecosystem_entry`, and two
  existing tests pin that the job construction follows the given form and names
  neither flag.
- **Affected tasks**: task0001, task0002.

### D3: npm, cargo and go keep their paths

- **Decision**: a change in a part that every ecosystem uses (the entry
  validation, the execution step) takes effect for pip only. For the other
  ecosystems the per-run timeout stays the value of `SCAN_TIMEOUT_SECONDS` read
  at the time of the call.
- **Rationale**: NFR3, and an existing isolation test that replaces that value
  for npm and cargo.
- **Affected tasks**: task0001, task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Both tasks edit the same script and a merge drops one side's change | Low | High | Ownership per part under Shared Components; the full suite runs on the integrated branch (TS-7) |
| An exception of the execution step that belongs to the operating-system error family is reported as a preparation failure, because the run happens inside the prepared-file scope | Medium | High (FR4 broken, a real error hidden) | The scope signals a preparation failure with its own private signal; TS-4 covers the execution-step case |
| The token-rule cases of the existing validation tests pass only because the required flags are missing, so the token rule is no longer covered | Medium | Medium | task0001 keeps cases that hold both required flags and differ only in the bad token |
| The deadline test depends on how often the clock is read and breaks on a harmless change | Medium | Low | The controlled clock is advanced by the stand-in execution step, not by reads |
| Four slow but healthy runs take more than 600 seconds together and are cut off | Low | Medium (unit reported as not completed) | Accepted as specified (SPEC assumption A-6); the skip is visible through `pip_unit_deadline_exceeded` |
| The reused temporary-parent rule lets the standard selection probe a directory inside the reviewed tree in two rare environments (THREAT-MODEL.md, Rationale) | Low | Medium | Accepted: SPEC.md FR2 fixes the existing rule, and changing it would change the npm / cargo isolation, which is out of scope |
| A docstring edit drops a phrase an existing docstring test pins | Medium | Low | The pinned phrases are listed in the task plan; the full suite runs (TS-7) |

## Open Questions

- [ ] NFR6 (plugin version) has no test scenario in SPEC.md. VERIFICATION.md
      checks it by comparing the version values with the base commit; the
      requirement's `tests` list stays empty.
