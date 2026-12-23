# Implementation Plan: workflow-step-key-order

## Overview

The line editor of `em-workflow/scripts/workflow-transition.py` identifies each
`workflow` step entry by its direct `id` key on whichever line of the entry it
sits, and reads and edits direct keys written on the list-item line, so a
workflow.yaml whose steps start with a key other than `id` (the reported form)
no longer stops `--op start` with write_failed. The whole change is one task,
task0001; the fix is on the reader side only.

## Technology Stack

- **Language**: Python 3, standard library only (NFR1).
- **New dependencies**: none. No license entry is needed; `project.license` is
  `none`.

## Layer Structure

One layer is touched: the line editor inside workflow-transition.py (step
locator, key lookup, value edit). The flow around it is unchanged: derive the
write set, apply the edits in memory, run the post-edit check against the
common module's readers, write, commit. No new module and no new layer. The
common module `em-workflow/hooks/queue_state_core.py` and `queue-state.py` are
read-only for this feature (NFR2).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| (none) | The feature has a single task; no component is shared between tasks. | — | — |

## Conventions

- **Fail-closed reading**: every step-list form the reader does not read
  (the FR3 forms) is an editor error. The op maps it to stop_reason
  write_failed through the existing mapping, and nothing is written.
- **Fixed output text**: new error reasons are fixed text. No text read from
  workflow.yaml reaches stdout or stderr (NFR3).
- **Line-level editing**: workflow.yaml is never re-serialized. Only the
  value lines of edited keys change, and only the lines the op inserts are
  added. Every other byte stays, the sorted-key steps included (NFR1).

## Cross-task Design Decisions

### D1: Reader-side fix only

The change set is workflow-transition.py and its tests (NFR2, A1). Nothing
on the writer side changes: the create-spec phase document, the workflow
schema document and the common module stay as they are, and no key-order
rule is added. Affected task: task0001.

### D2: FR3 takes precedence over FR4 for an entry with two direct id keys

FR4 keeps the bytes for workflow.yaml files whose step entries all start with
`- id:`. An entry that starts with `- id:` and also has a second direct `id`
key on a later line is an FR3 form, so it stops with write_failed. Such an
entry is not a valid YAML mapping, and no writer produces one. For every
id-first entry with one direct `id` key, the new step geometry matches the
current one, so FR4 holds. Affected task: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The widened read path reads value text (a multi-line body, a nested key) as a direct `id` key and edits the wrong step | Low | High | TM-1 (THREAT-MODEL.md): direct keys only at the exact direct-key indent outside multi-line bodies, exactly one `id` per entry; checked by TS-5 |
| The new step geometry changes the bytes written for id-first files | Low | High | D2 and FR4: for id-first entries the geometry matches the current one; the existing suites, TestBytePreservation included, run unchanged (TS-6) |
| The common module reads the reported form differently from the script, so start stops at queue-state.py | Low | Medium | SPEC A3 and A4; TS-2 runs queue-state.py on the reported form. The common module is not changed (NFR2), and a failure there is reported as a plan deviation |

## Open Questions

- None.
