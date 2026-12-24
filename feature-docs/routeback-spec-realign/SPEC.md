# Feature: routeback-spec-realign

## Overview

This feature revises three existing documents under
`feature-docs/routeback-gate-postcondition/` so that they describe the Step
I.2.c behaviour that PR #6 implemented. It changes documents only: no
implementation file, no test and no plugin version changes.

Requirements document: `feature-docs/routeback-spec-realign/REQUIREMENTS.md`.

### Naming used in this document

The IDs of this feature and the IDs inside the revised documents overlap in
spelling.

- **target SPEC.md**, **target REQUIREMENTS.md**, **target VERIFICATION.md**:
  the files of that name in `feature-docs/routeback-gate-postcondition/`.
  Together they are the **three target documents**.
- An ID that belongs to a target document is always written with the document
  name, for example "FR3 of the target SPEC.md".
- An ID written without a document name belongs to this feature (FR1–FR10,
  NFR1–NFR4, AC-1–AC-9, TS-1–TS-8, ASM1–ASM5).

## Objectives

- **OBJ1:** Make the three target documents agree with the Step I.2.c
  behaviour implemented in PR #6.
- **OBJ2:** Resolve, by revising the documents, the divergence between the
  documents and the implementation reported by the four spec findings deferred
  in review round 2 (`298809a29d50c663`, `ab26af4afc0af665`,
  `cc9c0ab026ca8a32`, `fdedc8f16de14808`).

## User Stories

Not applicable. Acceptance criteria are listed under "Success Criteria".

## Technical Requirements

### Functional Requirements

- **FR1:** Re-scope the side effects of the rejected path.
    - Wherever the three target documents say that the rejected path commits
      nothing and mutates nothing, state instead: the route-back write set, the
      worktree/branch cleanup and the route-back commit are not performed; the
      terminal status write (setting `implement` to `failed`) and its commit
      are the only side effects.
    - Keep the statement that the gate is evaluated before every side effect.
    - Places to change:
        - target SPEC.md: FR3, AC3, TS6 (including "leaves the worktree and git
          history untouched")
        - target REQUIREMENTS.md: the basic flow of UC02 (add the commit of the
          write) and its postconditions, the FR3 row in 4.1, FR3 in 4.2, AC3,
          TS6
        - target VERIFICATION.md: the TS6 row, the AC3 row in Success Criteria,
          the TS6 item in Manual Testing
- **FR2:** State the reason for the re-scope.
    - FR3 of the target SPEC.md states: the integration worktree carries no
      uncommitted state across turns (NFR2 of the Branch & Worktree Model in
      `implement-phase.md`), so the `implement: failed` write required by FR2
      of the target SPEC.md necessarily involves a commit.
    - The description of FR3 in the target REQUIREMENTS.md does not contradict
      that reason.
- **FR3:** Update the two diagrams of the target SPEC.md.
    - Decision structure diagram: change the "nothing committed, no cleanup
      started" line to the re-scope of FR1 of this document. Change the line
      that reads the source ("read workflow.yaml task statuses") and the gate
      condition line to the union of FR4 of this document.
    - Data Flow diagram: the input (currently only "workflow.yaml task
      statuses") shows both sources, and the reject branch ("implement: failed
      -> halt") includes the commit of the terminal status write.
- **FR4:** Describe the `in_progress` side of the gate as a union.
    - Keep the two-term conjunction of the acceptance condition: no task is
      `merged` AND no task is `in_progress`.
    - Define the `in_progress` side as the union: workflow.yaml reports the
      task as `in_progress`, or the last-event-per-task rule of Step I.2.b
      reports the task as in-flight. If either one holds, route back is
      rejected.
    - Cite Step I.2.b as the owner of the last-event-per-task rule; do not copy
      the rule's content.
    - Remove "alone" from NFR2 of the target SPEC.md, and 「のみから判定」 from
      NFR2 of the target REQUIREMENTS.md. Keep the statement that the gate is
      an independent check that does not rely on the drain.
    - Places to change:
        - target SPEC.md: FR1, AC1, NFR2
        - target REQUIREMENTS.md: the preconditions and basic flow of UC01, the
          FR1 row in 4.1, FR1 in 4.2 (description, inputs, business rules), the
          condition of the error case of FR2 in 4.2, NFR2, AC1
        - target VERIFICATION.md: the AC1 row in Success Criteria
- **FR5:** Record in the target SPEC.md why the union was required.
    - The union was added in response to the review round 1 findings
      `b3707bdad3d6bf14` (architecture) and `e28d931a8a28f55b`
      (comprehensive).
    - Step I.2.b places the authority for in-flight detection in the journal
      and treats a last event of `launched` as in-flight regardless of the
      workflow.yaml status.
    - A gate that looks only at the workflow.yaml status can miss a running
      implementer that the status does not reflect, and accept a route back.
- **FR6:** Align the preconditions of the test scenarios with the union.
    - TS1 of the three target documents also checks that the `in_progress` side
      is written as the union of the two sources.
    - TS2 and TS4 of the three target documents add this precondition for an
      accepted route back: the last-event-per-task rule of Step I.2.b reports
      no in-flight task. The current TS4 of the three target documents accepts
      when all tasks are `pending`, which contradicts TS14 of the target
      VERIFICATION.md (a `pending` task whose last event is `launched` is
      rejected).
    - The TS2 / TS3 / TS4 items in Manual Testing of the target VERIFICATION.md
      follow the same preconditions.
    - The expected result of TS3 of the three target documents does not change.
- **FR7:** Align the gate condition cited by the unreachability reason.
    - In FR4 of the target SPEC.md, FR4 of the target REQUIREMENTS.md and TS7
      of the three target documents, the part of the unreachability reason that
      states the gate condition only as "no `in_progress` task" refers to the
      union of FR4 of this document: neither the workflow.yaml status nor the
      in-flight detection of Step I.2.b reports such a task.
    - Do not change the wording that the exit-4 recovery enumeration entry is
      "removed", the handling of the carve-out, or AC4 and TS8 of the three
      target documents.
- **FR8:** Extend the declared file scope.
    - target SPEC.md: add `em-workflow/scripts/commit-docs.sh` (comments only)
      and `em-workflow/skills/develop/SKILL.md` (exit-4 recovery paragraph
      only) to "Files this change may touch" in File Structure. The file list
      of TS9 and the range of "The fix lives in ..." in NFR1 have the same
      content.
    - target REQUIREMENTS.md: the in-scope list of 1.3, NFR1 and TS9 have the
      same range.
    - target VERIFICATION.md: the TS9 row and the TS9 item in Manual Testing
      change from three implementation paths to these five:
        - `em-workflow/references/implement-phase.md`
        - `em-workflow/scripts/commit-docs.sh`
        - `em-workflow/skills/develop/SKILL.md`
        - `em-workflow/.claude-plugin/plugin.json`
        - `tests/test_implement_routeback_gate.py`
    - TS9 of the target SPEC.md, TS9 of the target REQUIREMENTS.md and File
      Structure of the target SPEC.md do not contradict what TS9 of the target
      VERIFICATION.md already allows: `feature-docs/` is outside the check, and
      each registered task adds one
      `test-docs/routeback-gate-postcondition/{taskNNNN}.tests.yaml`.
    - The list of frozen files does not change.
- **FR9:** State the "comments and prose only" constraint.
    - NFR1 of the target SPEC.md states that no executable line changes and
      that only comments and prose change: in
      `em-workflow/scripts/commit-docs.sh` only comment lines, and in
      `em-workflow/skills/develop/SKILL.md` only the text of the exit-4
      recovery paragraph.
    - NFR1 and 9.1 of the target REQUIREMENTS.md state the same constraint.
    - TS9 of the three target documents also checks this constraint.
- **FR10:** Align the rework sections of the target VERIFICATION.md.
    - Correct the statements of the target VERIFICATION.md that the revision of
      its TS6 and TS9 makes untrue:
        - "Every scenario above (TS1–TS11) stands unchanged" at the start of
          "Rework Round 1 Scenarios"
        - "neither scenario is rewritten" and the note on how to read TS6, in
          "Scope notes for TS6 and TS9 after the rework"
        - the note "TS9's three-path list is the pre-rework implementation
          scope"
        - "adds exactly two implementation paths to TS9's three" in the TS16
          row
    - After the revision, TS6 and TS12 of the target VERIFICATION.md state the
      same content, and so do TS9 and TS16 of the target VERIFICATION.md.
    - Keep the note on the per-task evidence record and the other items that
      TS16 of the target VERIFICATION.md checks.

### Non-Functional Requirements

- **NFR1 - Change scope:** Apart from this feature's own
  `feature-docs/routeback-spec-realign/` and the records the workflow
  generates, only the three target documents change. Nothing under
  `em-workflow/` (including `references/implement-phase.md`,
  `references/workflow-patch.md` and `scripts/validate-worker-output.py`),
  nothing under `tests/`, and no plugin version changes.
- **NFR2 - Preservation of IDs and past records:** The existing IDs of the
  three target documents (OBJ1–OBJ3, US1–US4, FR1–FR6, NFR1–NFR3, AC1–AC7,
  TS1–TS18 and ASM1–ASM6 of those documents) are not added to, removed or
  renumbered. workflow.yaml, IMPLEMENTATION.md, tasks/ and reviews/ in the same
  directory do not change.
- **NFR3 - Mutual consistency:** After the revision, the three target documents
  do not contradict each other on the side effects of the rejected path, the
  sources of the gate, and the file scope.
- **NFR4 - Test suite stays green:** `python3 -m unittest discover -s tests`
  exits 0.

## Implementation Approach

### Architecture

Not applicable as a system design; the change is an edit of three Markdown
documents. The three divergences map to the requirements as follows.

| Divergence | Findings | Content after the revision | Requirements |
|---|---|---|---|
| Side effects of the rejected path | `298809a29d50c663` | No route-back write set, no worktree/branch cleanup, no route-back commit; only the terminal status write and its commit | FR1, FR2, FR3 |
| Sources of the gate | `ab26af4afc0af665`, `cc9c0ab026ca8a32` | The `in_progress` side is the union of the workflow.yaml task status and the last-event-per-task rule of Step I.2.b | FR3, FR4, FR5, FR6, FR7 |
| Declared file scope | `fdedc8f16de14808` | Five implementation paths, with `commit-docs.sh` and `develop/SKILL.md` limited to comments and prose | FR8, FR9 |

FR10 aligns the rework sections of the target VERIFICATION.md with the first
and third rows.

### Assumptions

- **ASM1:** The baseline of the revision is Step I.2.c and the Branch &
  Worktree Model as PR #6 left them (commit 893fc6654). Changes made by later
  features (such as the `workflow-transition.py` ops and the third gate
  condition) are not brought into the three target documents.
- **ASM2:** The gate stays a two-term conjunction, and the union is written as
  the definition of the `in_progress` side. The source of the `merged` side
  stays the workflow.yaml status.
- **ASM3:** In FR4 of the target SPEC.md, FR4 of the target REQUIREMENTS.md and
  TS7 of the three target documents, only the gate condition cited by the
  unreachability reason is aligned with the union. The mismatch between
  "removed from the enumeration" and the carve-out (`17748248197b0ec6`) is left
  as it is.
- **ASM4:** The earlier wording that remains in IMPLEMENTATION.md and tasks/ of
  `feature-docs/routeback-gate-postcondition/` (such as "nothing committed,
  nothing cleaned up" in Shared Components of that IMPLEMENTATION.md, and
  "decided from `workflow.yaml` task statuses alone" in its task0001.md) is
  kept as the record of the plan at that time.
- **ASM5:** No new automated test is added; verification is by checking the
  documents and running the existing suite.

### Data Flow

Not applicable.

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

- `em-workflow/references/implement-phase.md` at commit 893fc6654: the
  behaviour the three target documents describe (read only).

### File Structure

Files to change:

```
feature-docs/routeback-gate-postcondition/
├── SPEC.md
├── REQUIREMENTS.md
└── VERIFICATION.md
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/routeback-spec-realign/**`
- `test-docs/routeback-spec-realign/**`

`feature-docs/routeback-spec-realign/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/routeback-spec-realign/**` covers
`test-docs/routeback-spec-realign/{T}.tests.yaml`, the per-task test record.
It is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/routeback-spec-realign/` directory at all; the declared
`test-docs/routeback-spec-realign/**` entry is still correct in that case — a
declared path that never materializes is not a violation.

## Test Scenarios

### Document Assertions

- [ ] TS-1 (AC-1, AC-7): Search the three target documents for "commits nothing
  and mutates nothing", "nothing is committed on the rejected path", "git
  history untouched", 「何もコミットせず」, 「何もコミットされ」, and statements
  that `commit-docs.sh` is not reached after a rejection. - No unqualified
  statement about the whole rejected path remains, and each place states the
  side effects after the re-scope. FR3 of the target SPEC.md carries the reason.
- [ ] TS-2 (AC-2): Read the Decision structure diagram and the Data Flow diagram
  of the target SPEC.md. - The reject side shows only the terminal status write
  and its commit as side effects, and the gate has two inputs: the
  workflow.yaml status and the rule of Step I.2.b.
- [ ] TS-3 (AC-3, AC-7): Read the gate condition in the three target documents
  (FR1 / AC1 / NFR2 of those documents, UC01 and the error case of FR2 of the
  target REQUIREMENTS.md, the AC1 row of the target VERIFICATION.md). - None
  contradicts the union, and neither "alone" nor 「のみから判定」 remains. The
  target SPEC.md carries the background from `b3707bdad3d6bf14` and
  `e28d931a8a28f55b`.
- [ ] TS-5 (AC-5, AC-6, AC-7): Compare the file lists in File Structure / NFR1 /
  TS9 of the target SPEC.md, 1.3 / NFR1 / 9.1 / TS9 of the target
  REQUIREMENTS.md, and TS9 / TS16 / Manual Testing of the target
  VERIFICATION.md with the files PR #6 changed outside `feature-docs/`. - All
  lists show the same range and the files PR #6 changed fall within it. The
  constraint is present: `commit-docs.sh` comments only, `develop/SKILL.md`
  exit-4 recovery paragraph only.
- [ ] TS-6 (AC-7): Read the start of "Rework Round 1 Scenarios", "Scope notes
  for TS6 and TS9 after the rework" and the TS16 row of the target
  VERIFICATION.md. - No statement remains that its TS6 / TS9 are not rewritten,
  or that its TS9 has three implementation paths.

### Edge Cases

- [ ] TS-4 (AC-4): For a task whose workflow.yaml status is `pending` and whose
  last journal event is `launched`, apply the revised TS1 / TS2 / TS4 of the
  three target documents, TS14 of the target VERIFICATION.md, and the reason in
  FR4 of the target SPEC.md and of the target REQUIREMENTS.md. - Every one
  leads to the same conclusion: route back is rejected.

### Diff Scope

- [ ] TS-7 (AC-8): List the files changed on the integration branch against its
  base, and compare the ID sets of the three target documents before and after
  the change. - Changes stay within NFR1, and no ID is added, removed or
  renumbered.

### Command

- [ ] TS-8 (AC-9): Run `python3 -m unittest discover -s tests` at the root of
  the integration worktree. - Exit 0.

### E2E Tests

Not applicable.

### Performance Tests

Not applicable.

## Security Considerations

Not applicable.

## Error Handling

Not applicable.

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] **AC-1** (FR1, FR2): FR3 / AC3 / TS6 of the target SPEC.md are written
  with this scope: the route-back write set, the worktree/branch cleanup and
  the route-back commit are not performed, and the terminal status write and
  its commit are the only side effects. The target SPEC.md states the reason:
  the integration worktree carries no uncommitted state across turns, so the
  write of FR2 of the target SPEC.md necessarily involves a commit.
- [ ] **AC-2** (FR3): "nothing committed, no cleanup started" does not remain in
  the Decision structure diagram of the target SPEC.md, and the reject side
  shows the side effects after the re-scope. Both the Decision structure
  diagram and the Data Flow diagram show the two sources of the gate.
- [ ] **AC-3** (FR4, FR5): NFR2 / FR1 / AC1 of the target SPEC.md include the
  union (the workflow.yaml task status and the last-event-per-task rule of Step
  I.2.b), "alone" does not remain in NFR2 of the target SPEC.md, and the target
  SPEC.md records why round 1 required the union.
- [ ] **AC-4** (FR6, FR7): TS1 / TS2 / TS4 / TS7 of the three target documents
  and the reason in FR4 of the target SPEC.md and of the target REQUIREMENTS.md
  do not contradict the union. No statement remains that can be read as
  accepting a route back when all tasks are `pending` but the rule of Step
  I.2.b reports an in-flight task.
- [ ] **AC-5** (FR8): "Files this change may touch" in File Structure of the
  target SPEC.md lists `em-workflow/scripts/commit-docs.sh` (comments only) and
  `em-workflow/skills/develop/SKILL.md` (exit-4 recovery paragraph only), and
  the file list of TS9 and NFR1 of the target SPEC.md have the same range.
- [ ] **AC-6** (FR9): NFR1 of the target SPEC.md states the constraint that no
  executable line changes and only comments and prose change.
- [ ] **AC-7** (FR1, FR4, FR6, FR7, FR8, FR9, FR10, NFR3): The revised target
  SPEC.md does not contradict the target REQUIREMENTS.md or the target
  VERIFICATION.md. In the target VERIFICATION.md, TS6 and TS12 state the same
  content, TS9 and TS16 state the same content, and no note remains saying that
  its TS6 / TS9 are not rewritten.
- [ ] **AC-8** (NFR1, NFR2): The diff contains no file under `em-workflow/`,
  `tests/` or `.claude-plugin/`. In `feature-docs/routeback-gate-postcondition/`
  only the three target documents changed. The set of existing IDs of the three
  target documents is the same as before the change.
- [ ] **AC-9** (NFR4): `python3 -m unittest discover -s tests` exits 0.

## Open Questions

None. Every requirement has `status: resolved`.

## References

- Requirements document: `feature-docs/routeback-spec-realign/REQUIREMENTS.md`
- Documents to revise: SPEC.md, REQUIREMENTS.md and VERIFICATION.md in
  `feature-docs/routeback-gate-postcondition/`
- Review record: `feature-docs/routeback-gate-postcondition/reviews/round2.yaml`
- PR #6: [https://github.com/m-m-n/em-claude-plugins/pull/6](https://github.com/m-m-n/em-claude-plugins/pull/6)
