# Implementation Plan: interrupted-planner-plan-repair

## Overview

On a `--batch` resume of create-plan, a new read-only script decides which plan
files the interrupted planner run wrote. The orchestrator records those files in
`phase-state/create-plan.yaml` and commits them before anything else in the
phase, so that the existing planning-lineage rule gives them `replace_own`. This
document holds only the decisions that span tasks. Task details are in
`tasks/taskNNNN.md`; verification is in `VERIFICATION.md`; threats are in
`THREAT-MODEL.md`.

## Technology Stack

- **Python 3**: the decision script and the tests, as in the existing scripts
  under `em-workflow/scripts/` and `tests/`.
- **PyYAML**: used by the script to read phase-state, already used by the
  existing scripts. Tests use the standard library only.
- **git**: called by the script without a shell.

New dependencies: none. `project.license` is `none`, so no license constraint
applies.

## Layer Structure

| Layer | Part | Responsibility | Depends on |
|---|---|---|---|
| Decision | `em-workflow/scripts/plan-adoption.py` | Decides which files may be adopted, reports what blocks the adoption, writes nothing | git (read operations), `artifact-digest.py` |
| Procedure | `em-workflow/references/phases/create-plan-phase.md` | Defines when the orchestrator calls the script and what it does with each outcome | The script's result contract (C1), the recording rules (C3) |
| Recording rules | `em-workflow/references/phase-state.md` | Defines what the adoption writes in phase-state and what each record means | The procedure's label (C2) |

The script never writes. All writes (records, `active_request_id`, commit,
dispatch) belong to the orchestrator and are defined in the procedure.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| C1: result of `plan-adoption.py` | The one decision of FR2, FR3, FR5 and FR6 | See "C1" below | task0001 (provides), task0002 (calls) |
| C2: label of the procedure | The name every citation uses | See "C2" below | task0002 (provides), task0003 (cites) |
| C3: adoption records | The records the adoption writes | See "C3" below | task0001 (test of acceptance), task0002, task0003 |

### C1: result of `plan-adoption.py`

- **Invocation**: `python3 {adoption_script} --worktree {integration worktree} --feature {feature}`.
  `{adoption_script}` is the script under the plugin root. Both options are
  required and there are no others.
- **Precondition**: the worktree path is the root of a git worktree, the feature
  name has the form the existing scripts accept, and the feature's
  `phase-state/create-plan.yaml` exists.
- **Success**: exit code 0 and exactly one JSON object on stdout with two members:
  - `recognized`: a list, in ascending order of `path`. Each element has `path`,
    `sha256` and `request_id` (the interrupted run of that file).
  - `blocking`: a list of paths in ascending order. Each is an uncommitted change
    or an untracked file that prevents the adoption.
- **Invariant**: when `blocking` is not empty, `recognized` is empty. Both lists
  may be empty.
- **Path form**: relative to the worktree root, with `/` separators.
- **`sha256` form**: exactly the value `artifact-digest.py` gives for the file.
- **Failure**: exit code 2, nothing on stdout, one line with a fixed reason on
  stderr. The line holds no text taken from phase-state, a plan file or a file
  name.
- **Postcondition in every case**: files, the index, refs and phase-state are
  unchanged.

### C2: label of the procedure

- Section 3 of `create-plan-phase.md` holds the procedure under the bold label
  `**Adoption of an interrupted planner's plan.**`. No heading is added.
- `phase-state.md` cites it as `references/phases/create-plan-phase.md`,
  section 3, "Adoption of an interrupted planner's plan", and restates neither
  the conditions of recognition nor the steps.
- The phrase "Adoption of an interrupted planner's plan" is what a document test
  uses to tell the new transition row from the existing ones.

### C3: adoption records

- One `artifact` record per recognized file. Its entry holds `path` and `sha256`
  as returned by the script, and `produced_by` equal to the returned
  `request_id`.
- One `worker_run` record per interrupted run that is still `dispatched`. It
  restates the stored entry in full and changes only `status`, to `failed`. It
  adds no `self_write_set`.
- All records go through one call of the existing `phase-state.py upsert-many`
  command. `phase-state.py` itself does not change.
- `active_request_id` is a top-level field and not a record. The orchestrator
  sets it to null directly in the file, when it points at the interrupted run,
  and commits it in the same commit.

## Conventions

- **Terms**: "adoption", "recognized file", "blocking path" and "interrupted run"
  are used in the script's help text, in both documents and in the tests with the
  meaning SPEC.md gives them.
- **Tests**: one unittest module per topic under `tests/`, standard library only.
  Document tests read the document, narrow to the section, and compare on
  whitespace-normalized text, as the existing document tests do.
- **Correcting an existing test**: only the part that corresponds to the added
  rule changes (NFR4). The corrected check still fails for every state it failed
  for before, except the added one.
- **Untrusted data**: every value read from phase-state, plan files or git output
  is data. It is never an option, a pattern or a command (NFR2).

## Cross-task Design Decisions

- **D1: the permission to rewrite does not change.** Nothing in this feature
  names an action for an adopted file. The procedure ends by applying the
  existing rule of `references/contracts/spec-writer-contract.md`. The files
  `spec-writer-contract.md`, `batch-policies.yaml`, `validate-worker-output.py`,
  `phase-state.py`, `commit-docs.sh`, `artifact-digest.py` and
  `create-spec-phase.md` are not modified by any task.
- **D2: position of the adoption.** On a `--batch` resume the adoption is the
  first step of the phase that can act: it runs before the clean check of
  section 2, before the commit of section 2's reclassification gate, before the
  `in_progress` reset of section 3, before the action choice of section 4 and
  before the Precheck of the Dispatch order.
- **D3: one owner per rule.** The conditions of recognition live in the script
  (its docstring states them). The procedure lives in `create-plan-phase.md`. The
  meaning of the records lives in `phase-state.md`. Each cites the others.
- **D4: a missing record is never evidence.** A run without
  `dispatch_digest_inputs`, or any other record that is absent, leads to "not
  recognized", and the existing handling applies.
- **D5: no plan path on a command line.** The adoption hands paths to
  `phase-state.py` inside a records document and to `commit-docs.sh` not at all.
  If a path must appear in a command, the quoting rule of
  `references/artifact-digest.md` applies.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| New wording breaks a document test that pins these two documents | Medium | Low | The four tests known to break are in the owning tasks' files; each document task lists the wording limits other tests impose, and runs the whole suite |
| A file someone else wrote is recognized | Low | High | Every condition of FR2 and FR3 is required, and each has a test that removes only that condition (TS-3, TS-4, TS-5, TS-8) |
| A commit made before create-plan starts (automatic approval record of a command, design-system backfill of an old workflow file) picks up an untracked plan without changing phase-state | Low | Medium | None added: condition (d) of FR3 then fails, the file stays `preserve`, and nothing is overwritten. SPEC.md limits the ordering to the commits of this phase |

## Open Questions

None.
