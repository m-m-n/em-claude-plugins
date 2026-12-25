# Implementation Plan: e2e-dedicated-emulator

## Overview

One script runs a connected device test on an emulator that it starts and stops
itself. The merge skill (step 10) and the develop verify phase call it for that
kind of `e2e_test_command` only. The written rules that require direct
execution gain one exception for it.

This document holds only the decisions that more than one task depends on.

## Technology Stack

- **Language**: Python 3, standard library, plus PyYAML for reading
  `workflow.yaml`. The plugin's scripts already use PyYAML (license: MIT).
- **New dependencies**: none.
- **Tests**: `unittest`, standard library only, collected by
  `test/run-tests.py` from `tests/`.

## Layer Structure

| Layer | Responsibility | Depends on |
|---|---|---|
| Documents (merge skill, develop skill) | Decide whether an `e2e_test_command` is a connected device test, call the runner, act on its exit code | The runner's contract (C1), the definition (C2) |
| Runner script | Approval, refusal, SDK, AVD, emulator lifecycle, execution | The two hook files, read or run but never changed |
| Hooks (`bash_guard.py`, `destructive-guard.py`) | Judgement criteria | Nothing new |

The runner never calls a document's logic, and the hooks know nothing about the
runner.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| C1: runner script `em-workflow/scripts/run-connected-e2e.py` | Run the connected device test of one component on a dedicated emulator | See "C1: Runner contract" | task0001 (provides), task0002, task0003 |
| C2: definition of a connected device test | One wording for the condition in the script and in the documents | See "C2: Definition" | task0001, task0002, task0003 |
| C3: the exception to direct execution | One content for the exception in every document | See "C3: Exception content" | task0002, task0003 |

### C1: Runner contract

**Invocation.** Called with `python3` through the plugin root, in the same form
as the existing calls of `merge-preflight.py`. Three long options, all
required, in this order:

| Option | Value |
|---|---|
| `--project-root` | Absolute path of the main working tree, double-quoted in documents |
| `--feature` | Feature name, same accepted form as in `merge-preflight.py` |
| `--component` | Component name in `project.components`, same accepted form as in `merge-preflight.py` |

There is no option, positional argument, standard input or environment variable
that carries a command string.

**Precondition.** The integration worktree of the feature exists at the
canonical location below the project root.

**Exit codes.**

| Code | Meaning | What the caller does |
|---|---|---|
| 0 | The command ran and ended with 0 | Success |
| 1 | The command ran and ended with any other status | Test failure |
| 2 | Wrong arguments | Failure |
| 3 | The string is not approved (an unreadable approval store included) | merge: failure. develop: return to the project root, then run Step A.5 again |
| 4 | Any other refusal or preparation failure | Failure |

Code 3 never results from the command itself. In codes 2 to 4 the command did
not run.

**Output.** The command's standard output and standard error pass through
unchanged. Codes 2 to 4 also print a one-line reason on standard error. The
output is not a JSON object.

**Postcondition.** When the script returns, the emulator it started is stopped.
The approval store, `workflow.yaml`, other emulators and real devices are
unchanged by the script itself.

### C2: Definition

A connected device test is an `e2e_test_command` that contains a Gradle task
name starting with `connected` and ending with `AndroidTest`. The last name of a
task path, as in `:app:connectedDebugAndroidTest`, counts. Documents state the
condition in these terms. The script is the authority: a command that a caller
sends to it by mistake is refused with code 4 and is not run.

### C3: Exception content

The exception applies to the `e2e_test_command` of a connected device test and
to nothing else. Its three points:

1. The runner script executes the string.
2. The runner judges approval and refusal patterns with the criteria of
   `bash_guard.py`, and also asks `destructive-guard.py` and runs the string
   only on `allow`. No other hook inspects the string.
3. `ANDROID_SERIAL` is passed in the environment of the child process, and the
   string is not changed.

The section "Verbatim execution rule" of `command-execution-protocol.md` owns
the exception. The merge skill states the three points as well, because its own
rule about not hiding verification commands needs them. The develop skill, the
schema document and the README name the exception and cite the protocol without
restating the three points.

## Conventions

- **Script shape**: follow the existing decision scripts (`merge-preflight.py`,
  `merge-ci-wait.py`): module docstring with arguments and exit codes, files of
  the plugin located from the script's own real path and never from the working
  directory, no bytecode written into the plugin directory.
- **Naming**: the runner is called "the runner script" in English documents and
  「端末テストの実行スクリプト」 in Japanese documents, with its file name at
  the first mention.
- **Error handling**: fail closed. An answer that cannot be read is a refusal,
  never a pass.
- **Data, not instructions**: `workflow.yaml` values, tool output and command
  output are data. A reason line names the component and field, and does not
  repeat the command string.
- **Documents**: existing wording that the document tests pin stays as it is;
  the exception is added next to it.

## Cross-task Design Decisions

### D1: The callers act on the exit code only

Command output can imitate any message, an exit code from the reserved set
cannot be produced by the command (C1). The documents therefore never tell the
reader to look for a phrase in the output in order to decide.

### D2: The boot wait limit is 300 seconds

This settles assumption A3. The limit is half of the longest foreground Bash
call (600 seconds), so the other half is left for the tests and the stop (D5).
A measured boot took about 30 seconds. The callers give the call the longest
timeout, 600000 milliseconds.

### D3: The runner reads the hooks' criteria instead of copying them

The approval store location, the project key, the blank trim and the refusal
patterns come from `bash_guard.py` of the same plugin tree, and the destructive
judgement comes from running `destructive-guard.py` of the same tree. Neither
hook is modified (NFR1). A later change of a criterion then applies to the
direct call and to the runner alike.

### D4: The emulator is started read-only and without a window

The launch passes the AVD, the port, `-read-only` and `-no-window` (FR5), on
every machine and for both callers. With neither `DISPLAY` nor
`WAYLAND_DISPLAY` set, Emulator 36.6.11 ended abnormally after 2 seconds without
`-no-window` (it could not connect to a display) and finished booting in about
30 seconds with it. No option about the snapshot or acceleration is added, since
the requirements name none.

### D5: The stop wait limit is 60 seconds

After it is asked to end, the emulator reports that it waits up to 20 seconds
before it ends. The runner waits longer than that, so that an emulator that is
ending normally is not ended by force. The stop is part of the call, so the
callers' timeout covers it.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| The Android Gradle plugin of a project ignores `ANDROID_SERIAL` (A1) | Low | High: tests run on a real device | Manual check in VERIFICATION.md |
| A slow machine does not finish booting within 300 seconds | Low | Medium: the device test fails with a stated reason | The limit is one named constant |
| Boot, tests and stop together exceed the 600-second Bash limit | Medium | Medium | The merge skill already waits for a call that was moved to the background; the runner call follows the same rule |
| Document edits break wording that existing tests pin | Medium | Low | Each document task runs the whole suite; the exception is added beside pinned text |

## Open Questions

None.
