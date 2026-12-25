# Threat Model: e2e-dedicated-emulator

## Verdict
threats-identified

## Rationale

Inspected: SPEC.md, REQUIREMENTS.md, the two hooks whose judgement the new
script reuses (`em-workflow/hooks/bash_guard.py`,
`em-workflow/hooks/destructive-guard.py`), the callers (the merge skill's step
10 and the develop verify phase), and the command execution protocol. The tier
is `full`. The domains `auth`, `input-handling` and `external-io` set the
analysis depth.

The verdict holds because the feature moves the execution of a
repository-supplied shell string from a direct Bash call, which the PreToolUse
hooks inspect, into a child process of a script, which they do not. The script
therefore becomes an enforcement point of its own.

TB-2 has no attacker. It is recorded because the defect this feature corrects
is a crossing of that boundary (an application under development was installed
on a connected real device), and installing on or stopping a device that belongs
to someone else cannot be undone by the run.

Tasks `task0002` and `task0003` declare the domain `auth` because they edit the
written rules that say who enforces the approval. Their files are listed under
TB-1 and TB-3.

Known limitations. They are accepted, and no mitigation is written for them:

- **An override inside the approved string.** Only an `ANDROID_SERIAL`
  assignment at the head of the string is refused (FR2). A string that sets the
  variable in another way, such as through `export`, through `env`, or in an
  assignment in front of a later command of the string, overrides the value the
  script passes. Such a string runs only after the user approved it.
- **Hooks other than `destructive-guard.py` do not inspect the string.** The
  script applies the approval and refusal criteria of `bash_guard.py` itself and
  asks `destructive-guard.py`. The other PreToolUse hooks for Bash
  (gitleaks-precommit, kill-guard, failed-run-cleanup-guard,
  interpreter-mismatch-guard, loop-command-guard, cross-repo-write-guard,
  heredoc-stdin-guard) see only the call of the script, not the string it runs
  (FR10).
- **The pin relies on the Android Gradle plugin** honouring `ANDROID_SERIAL`
  (A1). VERIFICATION.md lists a manual check for it.
- **A forced kill of the script from outside** can leave its emulator running
  (A5).

A caller that controls the environment of the script (the location of the
approval store, the home directory) can already run shell text of its own, so
it gains nothing through the script. No threat is recorded for it.

## Trust Boundaries

### TB-1: Repository-supplied command string to execution by the script
Crossing: the `e2e_test_command` of a component in `workflow.yaml` goes from the repository to a shell child process of the script, past the PreToolUse hooks that inspect a direct Bash call
Supplied by: the author of the branch or of the cloned repository that carries `workflow.yaml`; an agent restricted by the Bash hooks, which chooses the component name it passes to the script
Boundary files: `em-workflow/scripts/run-connected-e2e.py`, `em-workflow/skills/merge/SKILL.md`, `em-workflow/skills/develop/SKILL.md`, `em-workflow/references/command-execution-protocol.md`, `em-workflow/references/workflow-schema.md`, `em-workflow/references/merge-result.md`, `em-workflow/README.md`
Depth: deep (auth, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A string that was never approved, or that matches a refusal pattern, is run through the script although the hook would deny it (FR2, NFR1) | TM-1 | The script accepts no command string as an argument. It reads the value once, judges it with the approval store, blank trim and refusal patterns of `bash_guard.py`, and runs that same value. A store that cannot be read counts as "not approved". The script never writes the store | task0001 AC-2 | VERIFICATION.md TM-1 |
| Tampering | An approved but destructive string that `destructive-guard.py` would stop is hidden from it inside the script (FR2, NFR1) | TM-2 | The script gives the string to `destructive-guard.py` with the integration worktree as the working directory and continues only on an explicit `allow`. Every other answer, no answer, an abnormal exit, a timeout or an unreadable answer is a refusal | task0001 AC-3 | VERIFICATION.md TM-2 |
| Elevation of privilege | Reading the leading `ANDROID_HOME` value evaluates shell syntax in it, so text runs outside the one approved execution (FR3) | TM-3 | The value is read statically, without a shell or an evaluation function. Only `$HOME` and `${HOME}` are expanded; any other shell syntax makes the SDK location undetermined, which is a failure | task0001 AC-4 | VERIFICATION.md TM-3 |
| Tampering | An `ANDROID_SERIAL` value at the head of the string, or one inherited from the caller, replaces the serial of the dedicated emulator, and the application is installed on a real device (FR2, FR6) | TM-4 | A string with a leading `ANDROID_SERIAL` assignment is refused, and so is a string whose leading assignments cannot be delimited statically. The script sets `ANDROID_SERIAL` in the child environment, replacing an inherited value | task0001 AC-1, AC-3 | VERIFICATION.md TM-4 |

### TB-2: The script to devices and emulators it did not start
Crossing: the script shares the adb server, the emulator ports and the AVD files with other processes of the machine, and with real devices attached to it
Supplied by: the local user and other runs on the same machine, which own the other emulators and the real devices
Boundary files: `em-workflow/scripts/run-connected-e2e.py`
Depth: deep (external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | The script uses, changes or stops an emulator that belongs to someone else, for example because its own emulator ended and another one answers on the same serial (FR5, FR7) | TM-5 | The script starts its own emulator with `-read-only` and `-no-window` on a port it found free, and requires its own process to be alive when the boot is confirmed. It stops only the process it started, through the handle it holds, and never selects a process by serial, port, AVD name or pattern | task0001 AC-6 | VERIFICATION.md TM-5 |

### TB-3: Output of the test command to the calling agent
Crossing: the output of the repository's own build and tests goes through the script into the context of the agent that runs the merge skill or the verify phase
Supplied by: the author of the branch under test, whose build scripts and tests write the output
Boundary files: `em-workflow/scripts/run-connected-e2e.py`, `em-workflow/skills/merge/SKILL.md`, `em-workflow/skills/develop/SKILL.md`
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | Command output imitates a message of the script, such as "not approved" or a success line, and the agent acts on it (FR6, FR8, FR9) | TM-6 | The callers decide by the exit code of the script only and treat the output as data. The exit code for "not approved" is reserved: every failure of the command itself is reported with one other fixed code | task0001 AC-5, task0002 AC-2, task0003 AC-2 | VERIFICATION.md TM-6 |
