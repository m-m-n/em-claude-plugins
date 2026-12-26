# Feature: failure-net-background-wait

## Overview

The SubagentStop failure net (`queue_failure_net.py`) no longer records `failed` for an implementer that ended its turn only to wait for its own background run. The implement-phase protocol treats the notification of such a stop as interim, so that the waiting implementer is neither recovered nor stopped.

## Objectives

- An implementer that stops only to wait for its own background run is not recorded as `failed`.
- An implementer that ended without a merge is still recorded as `failed`.
- A test detects a recurrence.

## Acceptance Criteria

- [ ] AC1 (FR1, FR2): With a payload and a transcript that reproduce the incident, the hook leaves the journal unchanged, and the task's last event stays `launched`.
- [ ] AC2 (FR3, FR4): An implementer that stops without a merge and without a running background run of its own gets exactly one `failed` line, also when an earlier stop of the same implementer was a wait.
- [ ] AC3 (FR3): While only other agents or the parent session have running background tasks, a stop without a merge is recorded as `failed`.
- [ ] AC4 (FR5): The protocol states that a waiting notification is not a completion, that the task stays outstanding, and what a turn with only waiting notifications does.
- [ ] AC5 (FR6): The hook's docstring and the protocol name the same ten outcome codes.
- [ ] AC6 (FR7, NFR3): The new tests fail on the code and text of the base commit, and `python3 test/run-tests.py` passes.

## Technical Requirements

### Functional Requirements

- **FR1: Waiting judgement** — `em-workflow/hooks/queue_failure_net.py` judges an implementer's stop to be a wait when both of the following hold for one id: the payload's `background_tasks` is a list with an entry whose `status` is `running` and whose `id` is that non-empty string, and a line of the stopping agent's own transcript (`agent_transcript_path`) carries that string as the structured value `toolUseResult.backgroundTaskId`. The id is never taken from message text, command text or tool output text. The whole transcript is searched, whichever source identified the task.
- **FR2: A wait is not a failure** — When the stop is a wait and the task's last journal event is neither `merged` nor `failed`, the hook appends nothing to the journal and records the diagnostics outcome `waiting-on-background`. When the last event is `merged` or `failed`, the outcome stays `already-terminal`.
- **FR3: Every other stop keeps today's behaviour** — When `background_tasks` is absent or not a list, when the transcript is missing or unreadable, or when no id satisfies FR1, the hook appends `failed` under the same conditions as before. Malformed entries and malformed transcript lines are skipped. Running background tasks that the agent did not start do not make the stop a wait.
- **FR4: Each stop is judged on its own** — No state is kept between stops. A later stop of the same implementer without a merge and without a running background run of its own is recorded as `failed`.
- **FR5: Waiting notifications in the implement phase** — `em-workflow/references/implement-phase.md` states the following for a notification that says the implementer is waiting on its own background work:
  - It is not the return of the `Task()` call. The call stays outstanding, the task is listed in `--outstanding` of every reconcile until a later notification reports that the implementer finished, and the text delivered with it is not a completion report.
  - Step I.2.b is not run for that task. When the same turn also holds a completion of another task, Step I.2.b runs for the other task.
  - A turn that holds only waiting notifications changes no state and ends as a wait; in a `--batch` run its result is the `wait` point of `references/batch-terminal-line.md`.
  - It is not a positive end signal in the Resume paragraph.
- **FR6: Failure net description** — The SubagentStop failure net bullet of `em-workflow/references/implement-phase.md` and the module docstring of the hook describe FR1 to FR3 and list `waiting-on-background` among the outcome codes.
- **FR7: Regression tests** — Tests run the hook with payloads and transcripts that have the shape observed in the incident and cover FR1 to FR4. Document tests cover FR5 and FR6 and fail on a copy of the text without the statements.

### Non-Functional Requirements

- **NFR1: Fail-open and bounded** — The hook always exits 0. The transcript search for FR1 runs before the journal lock is taken.
- **NFR2: Journal and log contents** — The journal keeps its three event kinds. Prompt text, command text and background task ids are not written to the diagnostics log.
- **NFR3: Standard library tests** — Tests use the Python standard library only and run under `python3 test/run-tests.py`.
- **NFR4: Version untouched** — The version of em-workflow in `plugin.json` and `marketplace.json` is not changed.

## Implementation Approach

### Data Flow

```
SubagentStop payload -> identify the task (unchanged)
  -> running ids of background_tasks  ∩  toolUseResult.backgroundTaskId of the agent's own transcript
  -> journal lock: last event merged / failed -> already-terminal
                   otherwise, not empty       -> waiting-on-background (no append)
                   otherwise, empty           -> appended (`failed`)
```

### Files in scope

- `em-workflow/hooks/queue_failure_net.py` (FR1 to FR4, FR6)
- `em-workflow/references/implement-phase.md` (FR5, FR6)
- `tests/test_queue_failure_net.py`, `tests/test_subagentstop_failure_net_doc_contract.py` (FR7)

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/failure-net-background-wait/**`
- `test-docs/failure-net-background-wait/**`

`feature-docs/failure-net-background-wait/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/failure-net-background-wait/**` covers `test-docs/failure-net-background-wait/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/failure-net-background-wait/` directory at all; the declared
`test-docs/failure-net-background-wait/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR2, FR7): The agent's own background run is `running` and its id is in the agent's transcript: no journal line is added and the outcome is `waiting-on-background`, with the task identified from an inline prompt, from the transcript and from the agent index.
- [ ] TS-2 (FR3, FR7): `background_tasks` holds only the stopping agent itself, other agents and shells whose ids are not in the agent's transcript: one `failed` line is added.
- [ ] TS-3 (FR3, FR4, FR7): A stop that is a wait is followed by a stop whose `background_tasks` no longer holds the id: the second stop adds one `failed` line.
- [ ] TS-4 (FR3, FR7): `background_tasks` absent, not a list, or with malformed entries; an entry with the agent's id but a status other than `running`; a missing or unreadable transcript; malformed transcript lines: each case without a valid match adds one `failed` line and exits 0.
- [ ] TS-5 (FR1, FR7): The running id appears in the transcript only in message text or tool output text: one `failed` line is added.
- [ ] TS-6 (FR2, FR7): The stop is a wait and the last event is `merged` or `failed`: nothing is added and the outcome is `already-terminal`.
- [ ] TS-7 (NFR1, NFR2): The diagnostics line of a wait holds no command text and no background task id, and the wait judgement is finished before the journal is locked.
- [ ] TS-8 (FR5, FR7): Document test of the implement phase: the four statements of FR5. A copy without them fails.
- [ ] TS-9 (FR6, FR7): The docstring and the failure net bullet list the ten outcome codes and state the waiting judgement.
- [ ] TS-10 (NFR3, NFR4): `python3 test/run-tests.py` passes, and the version fields equal those of the base commit.

## Assumptions

- An implementer that ends for good while a background run of its own is still running is recorded as `failed` only when a later stop fires, or through the existing recovery of Step I.2.b.
- When the harness writes the transcript line of a background start after the hook has read the transcript, the stop is recorded as `failed` as before.

## Open Questions

None.
