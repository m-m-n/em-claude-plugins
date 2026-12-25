# Verification Document: e2e-dedicated-emulator

## Overview

Integrated verification of the runner script for connected device tests and of
the documents that call it. All commands run in the integration worktree.

## Build Verification

Not applicable: component `main` has no `build_command`.

## Test Verification

- **Command**: `python3 test/run-tests.py` (component `main`)
- **Expected**: no new failure compared with base_commit. The new modules
  `tests/test_run_connected_e2e.py` and `tests/test_connected_e2e_docs.py` run
  and pass.
- **Coverage target**: no numeric target. Every scenario below maps to at least
  one automated test.

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|---|---|---|---|
| TS-1 | A real device is connected and no emulator runs | The test command receives the serial of the emulator started by the call, not that of the real device | Integration (fake SDK) |
| TS-2 | No emulator runs, and boot completes after several polls | Start, boot check, test and stop happen in this order; exit code 0 | Integration (fake SDK) |
| TS-3 | Connected device tests in three name forms, and two other commands | The three run on the emulator; the other two start neither emulator nor command and end non-zero | Integration (fake SDK) |
| TS-4 | Not approved, refusal pattern, broken store, guard `deny`, guard without output, leading `ANDROID_SERIAL` | Neither emulator nor command starts, the store file is unchanged, a reason is printed, exit code non-zero | Integration (fake SDK) |
| TS-5 | `ANDROID_HOME` at the head, with both home forms, absent, with a command substitution, and naming a missing SDK | The assignment wins, else the environment is used; the substitution is not executed; a missing SDK or emulator ends non-zero without running the test | Integration (fake SDK) |
| TS-6 | Several AVDs in unsorted order, and no AVD | The first name in sorted order starts; without an AVD the run ends non-zero without running the test | Integration (fake SDK) |
| TS-7 | An emulator of the same AVD already runs on the default port | A new emulator starts on another port with `-read-only` and `-no-window` and is used; afterwards only the new one is stopped | Integration (fake SDK) |
| TS-8 | Approved string with assignments and quotes; command status 0 and non-zero | The executed string is byte-identical, the working directory is the integration worktree, success and failure match those of the command | Integration (fake SDK) |
| TS-9 | Test fails, boot never completes, emulator ends early | Non-zero exit in all cases, no started emulator is left; in the last two the test command does not run | Integration (fake SDK) |
| TS-10 | Contract of the merge skill and the result document | Both call forms, the condition, the failure handling, the allowed call, the exception and 28 codes are present | Document contract |
| TS-11 | Contract of the develop skill, the protocol, the schema document and the README | The condition, the ban on other forms and the exception are present, and the existing verbatim and `cd` rules remain | Document contract |
| TS-12 | The whole suite without a device or an emulator | All existing tests pass, those of `bash_guard.py` and `merge-preflight.py` included | Regression |

## Code Quality Verification

- No format command is configured for component `main`.
- `git diff --stat` against base_commit shows no change under
  `em-workflow/hooks/` and none to `em-workflow/scripts/merge-preflight.py`.
- No binary file and no bytecode directory is added.

## SPEC.md Compliance

### Success Criteria

- [ ] AC-1: the pinned serial is that of the started emulator (TS-1)
- [ ] AC-2: one call goes from no emulator to the end, and the test starts after boot (TS-2)
- [ ] AC-3: a command that is not a connected device test starts nothing (TS-3)
- [ ] AC-4: refused strings start nothing and leave the store unchanged (TS-4)
- [ ] AC-5: SDK location (TS-5)
- [ ] AC-6: AVD choice (TS-6)
- [ ] AC-7: the own emulator starts on another port with `-read-only` and `-no-window`, and a running emulator is neither used nor stopped (TS-7)
- [ ] AC-8: byte-identical string, working directory, exit code (TS-8)
- [ ] AC-9: the started emulator is stopped in every case (TS-2, TS-9)
- [ ] AC-10: merge skill step 10 (TS-10)
- [ ] AC-11: develop verify phase (TS-11)
- [ ] AC-12: the exception and the documents around it (TS-10, TS-11)
- [ ] AC-13: hooks, schema and store format unchanged (TS-12, Code Quality Verification)
- [ ] AC-14: a test fails without the pin or without the dedicated emulator (TS-1, TS-12)

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|---|---|---|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-4 |
| FR3 | task0001 | TS-5 |
| FR4 | task0001 | TS-6 |
| FR5 | task0001 | TS-1, TS-2, TS-7, TS-9 |
| FR6 | task0001 | TS-1, TS-8 |
| FR7 | task0001 | TS-2, TS-7, TS-9 |
| FR8 | task0002 | TS-10 |
| FR9 | task0003 | TS-11 |
| FR10 | task0002, task0003 | TS-10, TS-11 |
| NFR1 | task0001 | TS-4, TS-12 |
| NFR2 | task0001 | TS-12 |
| NFR3 | task0001, task0002, task0003 | TS-1, TS-10, TS-11, TS-12 |

## Manual Testing (E2E Not Possible)

These need a real Android SDK, a real Gradle project and a connected real
device, which the automated tests do not touch (NFR3).

1. In a session with neither `DISPLAY` nor `WAYLAND_DISPLAY`, with a real device
   connected and no emulator running, call the runner for a component whose
   approved `e2e_test_command` is a connected device test. Expected: the
   emulator finishes booting, the tests run on the emulator only, the
   application is not installed on the real device (assumption A1), and the
   emulator is gone afterwards.
2. Repeat it while an emulator of the first AVD is already running. Expected: a
   second emulator starts and is used, and the first one keeps running.

## Performance / Security Verification

Performance: not applicable (SPEC.md states none).

Security, one item per mitigation in THREAT-MODEL.md:

- [ ] TM-1: strings that are not approved or match a refusal pattern are not run, a broken store counts as not approved, the store file is unchanged, and the script has no way to receive a command string (TS-4, and the argument test of task0001 AC-2)
- [ ] TM-2: every answer of `destructive-guard.py` other than `allow` stops the run before the launch (TS-4, and the guard answers listed in task0001 AC-3)
- [ ] TM-3: a command substitution in the leading `ANDROID_HOME` value leaves no trace of execution (TS-5)
- [ ] TM-4: a leading `ANDROID_SERIAL` is refused, and an inherited one is replaced in the child environment (TS-1, TS-4)
- [ ] TM-5: an emulator of another owner survives the run, and only the started process is stopped (TS-7, TS-9)
- [ ] TM-6: a command that ends with the reserved code is reported with the code for a failed command, and both skills decide by the exit code (TS-8, TS-10, TS-11)

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|---|---|---|---|---|
| Test scenarios (TS-1 to TS-12) | 12 | 12 | 0 | 0 |
| Security mitigations (TM-1 to TM-6) | 6 | 6 | 0 | 0 |
| Manual testing | 2 | 0 | 0 | 2 |
| Total | 20 | 18 | 0 | 2 |
