# Feature: verify-worktree-cwd-check

## Overview

The orchestrator runs an approved command and the `cd` to the integration worktree as one Bash call, so that the command cannot run in another directory. The verify phase of develop and step 10 of the merge skill use this form, and a run whose location is not established is not recorded as a pass.

## Objectives

- The verify phase records a pass only from commands that ran in the integration worktree.
- The `cd` and the approved command cannot be swapped.
- A test detects a return to the old procedure.

## Acceptance Criteria

- [ ] AC1 (FR1, FR3): The protocol gives the orchestrator the one-call form and the return in a later reply, and no longer forbids the prefix to the orchestrator.
- [ ] AC2 (FR2, FR4): The protocol states the order cd, pwd, command, one Bash call per reply, and that a run without an established location is neither a pass nor a failed item.
- [ ] AC3 (FR4, FR5): Verify steps 2 and 3 follow the protocol, confirm approval before running, and call the connected-device runner from the project root.
- [ ] AC4 (FR6): Merge step 10 uses the same form, and ends with `verification_failed` when the location is not established.
- [ ] AC5 (FR7, NFR1): The guidance text, the schema document and the README agree with the protocol, and the decisions of `bash_guard.py` are the same as at the base commit for the existing cases.
- [ ] AC6 (FR8, NFR3): The behaviour test and the document tests pass, the document tests fail on the old procedure, and `python3 test/run-tests.py` passes.

## Technical Requirements

### Functional Requirements

- **FR1: Orchestrator runs an approved string bound to the integration worktree** — The orchestrator item of the Verbatim execution rule in `em-workflow/references/command-execution-protocol.md` states that the orchestrator runs an approved string in one Bash call as `cd "{integration worktree}" && <approved string>`. Everything after `&&` is the approved string, byte for byte. The path is the absolute path built from the project root and the feature name, never from the current directory. The conditions under which the hook allows the form stay stated once, and both the orchestrator and the implementer refer to them. No text of the document still limits the form to the implementer or forbids it to the orchestrator.
- **FR2: Order for strings the bound form does not cover** — For an approved string that the hook conditions exclude from the form of FR1, the protocol states this order: a separate `cd` to the integration worktree, then `pwd`, then the approved string alone, each as the only Bash call of its reply. The approved string runs only when the output of `pwd` equals the integration worktree path. The protocol refers to its existing exclusion list and does not copy it.
- **FR3: Return to the project root** — The return to the project root stays a separate `cd` call that is the next Bash call after the approved command, whether the command succeeded, failed or was denied, with its precedence statement unchanged. The protocol states that the command and the return are never sent in the same reply.
- **FR4: A run without an established location is not a result** — The protocol and the verify phase state that when the `cd` fails, or `pwd` differs from the integration worktree path, the approved command has no result: the orchestrator records neither a pass nor a failed item for it. It repeats the procedure once; when the location is still not established, it stops and reports the cause. A command result obtained in any form other than FR1 or FR2 is not used for a pass either.
- **FR5: Verify phase of develop** — Steps 2 and 3 of the verify phase in `em-workflow/skills/develop/SKILL.md` run the build, test and format commands, and an `e2e_test_command` that is not a connected device test, by FR1 to FR4. Before the first command, the orchestrator confirms that every string it will run is in the output of `bash_guard.py --list`; when one is missing it runs Step A.5 again before running it. The call of `run-connected-e2e.py` is made from the project root without a `cd` to the worktree, because the script sets its own working directory; its component-name check, timeout and exit-code handling are unchanged.
- **FR6: Step 10 of the merge skill** — Step 10 of `em-workflow/skills/merge/SKILL.md` runs each verification command by FR1 and FR2, one Bash call per reply for the whole step. When the location is not established, the skill ends with `verification_failed` and does not merge, and the result table names this case. The `run-connected-e2e.py` call does not depend on a preceding `cd`. The separate `cd` before the closing `git status` and `git rev-parse HEAD` checks, and the final return to the project root, stay.
- **FR7: Texts that repeat the rule** — The unapproved-command guidance text of `em-workflow/hooks/bash_guard.py`, the "Command approval store" section of `em-workflow/references/workflow-schema.md`, and the runtime enforcement item of `em-workflow/README.md` state the form of FR1 for the orchestrator as well as the implementer.
- **FR8: Regression tests** — A test takes the command form from the protocol document, runs it from a directory other than the target with a command that reports its working directory, and checks that the command ran in the target directory; with a target directory that does not exist, the command does not run and the exit code is not 0. Document tests check that the protocol, the verify phase and step 10 of the merge skill state FR1 to FR6, and fail on a copy of the text that has the old procedure.

### Non-Functional Requirements

- **NFR1: Hook decisions unchanged** — The decisions of `bash_guard.py` do not change. Only its guidance text changes.
- **NFR2: Version untouched** — The version of em-workflow in `plugin.json` and `marketplace.json` is not changed.
- **NFR3: Standard library tests** — Tests use the Python standard library only and run under `python3 test/run-tests.py`.

## Implementation Approach

### Data Flow

```
approved string (bash_guard.py --list)
  -> covered by the hook conditions: cd "{integration worktree}" && <approved string>   (one Bash call)
  -> excluded: cd | pwd equals the worktree | <approved string>                        (one Bash call per reply)
  -> cd to the project root                                                           (next reply)
  -> result; no result when the location is not established
```

### Files in scope

- `em-workflow/references/command-execution-protocol.md` (FR1 to FR4)
- `em-workflow/skills/develop/SKILL.md`, verify phase steps 2 and 3 (FR4, FR5)
- `em-workflow/skills/merge/SKILL.md`, step 10, the statements that govern it and the result table (FR6)
- `em-workflow/hooks/bash_guard.py`, guidance text only (FR7, NFR1)
- `em-workflow/references/workflow-schema.md`, `em-workflow/README.md` (FR7)
- `tests/` (FR8), including the existing document tests that fix the old procedure

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/verify-worktree-cwd-check/**`
- `test-docs/verify-worktree-cwd-check/**`

`feature-docs/verify-worktree-cwd-check/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/verify-worktree-cwd-check/**` covers `test-docs/verify-worktree-cwd-check/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/verify-worktree-cwd-check/` directory at all; the declared
`test-docs/verify-worktree-cwd-check/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR8): Run the form taken from the protocol from another directory: the command reports the target directory as its working directory.
- [ ] TS-2 (FR1, FR4, FR8): Run the form with a target directory that does not exist: the command does not run and the exit code is not 0.
- [ ] TS-3 (FR1, FR2, FR3, FR4, FR8): Document test of the protocol: the form, the order for excluded strings, the return in a later reply, and the rule for a run without an established location. A copy with the old orchestrator item fails.
- [ ] TS-4 (FR4, FR5, FR8): Document test of verify steps 2 and 3: the form, the approval check, the rule for a run without an established location, and the runner call without a `cd`. A copy with the old step fails.
- [ ] TS-5 (FR6, FR8): Document test of merge step 10: the form, one Bash call per reply, `verification_failed` when the location is not established, and the kept `cd` before the HEAD check. A copy with the old step fails.
- [ ] TS-6 (FR7): The guidance text of the unapproved deny, the schema section and the README item name the form for the orchestrator.
- [ ] TS-7 (NFR1): The existing hook decision tests pass without a change to their expected decisions.
- [ ] TS-8 (NFR2, NFR3): `python3 test/run-tests.py` passes, and the version fields equal those of the base commit.

## Security Considerations

- The hook does not deny a declared but unapproved string that has a `cd` prefix. The verify phase therefore confirms approval with `bash_guard.py --list` before it runs a string (FR5). The merge skill confirms approval in its preflight.

## Assumptions

- An approved string that itself changes directory or uses absolute paths is not handled.
- The hook allows the form for any existing worktree below `.claude/worktrees/em-workflow/`; the document fixes the path to the integration worktree of the feature.
- No script checks, when verify records its result, which form the orchestrator used.

## Open Questions

None.
