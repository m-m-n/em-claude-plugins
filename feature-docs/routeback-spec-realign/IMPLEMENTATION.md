# Implementation Plan: routeback-spec-realign

## Overview

Three existing documents under `feature-docs/routeback-gate-postcondition/` are
revised so that they describe the Step I.2.c behaviour that PR #6 implemented.
The planner makes the whole revision at create-plan; no task is registered.

IDs of the target documents are written with the document name, as
`feature-docs/routeback-spec-realign/SPEC.md` ("Naming used in this document")
defines.

## Technology Stack

- **Markup**: Markdown - the three target documents.
- **New dependencies**: none. `project.license` is `none`, and there is no
  license to record.

## Layer Structure

| Layer | Members | Role |
|-------|---------|------|
| Baseline | `em-workflow/references/implement-phase.md` at commit 893fc6654 | The behaviour the target documents describe. Read only (ASM1). |
| Target documents | SPEC.md, REQUIREMENTS.md and VERIFICATION.md of `feature-docs/routeback-gate-postcondition/` | Revised to match the baseline. |

The target documents follow the baseline. Nothing in the baseline changes.

## Shared Components

None. No task is registered, so no component is shared between tasks.

## Conventions

- Only the places that FR1 to FR10 name, and the places that would contradict
  them, are changed. Every other line of the target documents stays as it was.
- No ID of the target documents is added, removed or renumbered (NFR2).
- No plugin version changes (NFR1).

## Cross-task Design Decisions

### D1: The revision is made at create-plan, not by a task

The three target documents belong to another feature, and a task's `files` holds
no path under `feature-docs/`. The planner amends them under the grant of
`em-workflow/references/contracts/planner-contract.md`
(`## Other-feature documents`) and declares each amendment. The amendments are
the only change of this feature, so the task set is empty
(`em-workflow/references/phases/create-plan-phase.md`, section 2a).

### D2: One wording per point in the three target documents

| Point | Content used everywhere |
|-------|-------------------------|
| Side effects of the rejected path | The route-back write set, the worktree/branch cleanup and the route-back commit are not performed. The terminal status write (setting `implement` to `failed`) and its commit are the only side effects. |
| Gate condition | Two-term conjunction: no task is `merged` AND no task is `in_progress`. The `in_progress` side is the union of the workflow.yaml status and the last-event-per-task rule of Step I.2.b, which is cited as the owner. |
| File scope | The five implementation paths of FR8, plus one evidence record per registered task under `test-docs/routeback-gate-postcondition/`. Paths under `feature-docs/` are outside the check. |
| Constraint | No executable line changes and only comments and prose change, apart from the version field (FR6 of the target documents) and the test updates (FR5 of the target documents). |

### D3: The placeholder path in File Structure of the target SPEC.md is resolved

File Structure of the target SPEC.md listed the Branch & Worktree Model as a
separate placeholder file and `tests/` as a directory. The Branch & Worktree
Model is a section of `em-workflow/references/implement-phase.md`, so the list
now names that file once and names `tests/test_implement_routeback_gate.py`.
This gives the list the same five paths as TS9 and NFR1 of the target SPEC.md.

### D4: One more sentence of the target VERIFICATION.md is corrected

The start of "Rework Round 2 Scenarios" said that none of TS1 to TS16 of the
target VERIFICATION.md is rewritten. FR10 does not list this sentence, but AC-7
allows no note saying that TS6 / TS9 of that document are not rewritten, so the
clause is removed.

### D5: The background of the union is an unnumbered paragraph

The background that FR5 requires is placed after the Decision structure diagram
of the target SPEC.md, under a heading without an ID, so the ID set does not
change (NFR2).

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The three target documents still disagree on one of the points of D2 | Low | Medium | TS-1 to TS-6 of VERIFICATION.md compare them point by point |
| Records of other features quote the target SPEC.md by line number, and the numbers moved | High | Low | Those records describe the document as it was when they were written; they are outside the change scope (NFR1) |

## Open Questions

None.
