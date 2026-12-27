# Feature: mockup-screen-visual-check

## Overview

The comparison of design mockups with the implemented screens is an automated check of the verify phase when the screens can be captured as images. It stays a human check, with a reason, only when they cannot.

## Objectives

- The verify phase compares mockups and screens without a person when the screen images can be produced.
- A difference that nothing allows is handled like every other failed item.
- A person sees which comparisons are left to them, and why.

## Acceptance Criteria

- [ ] AC1 (FR1, FR2): For a screen that can be captured, the planner writes the comparison as an automated check in VERIFICATION.md, not in the manual section, and names the mockup files and the source of each allowed difference.
- [ ] AC2 (FR4): The verify phase renders the mockups with a browser, takes the screen images of a browser (Web) or an emulator (Android), and has an AI compare them.
- [ ] AC3 (FR5): A difference that is not allowed is recorded as a failed item, and goes through the existing rework.
- [ ] AC4 (FR1, FR3, FR6, FR7): A comparison is a human check only when the images cannot be produced, and the reason is written.
- [ ] AC5 (NFR1): The comparison uses no USB-connected device, no real login and no real external service.

## Technical Requirements

### Functional Requirements

- **FR1: Decision on whether a screen can be captured** — When the design step is `completed`, the planner decides for each screen that has a mockup whether it can be captured. It can when a command of `project.components` runs a test that writes a PNG image of the screen to a path in the worktree that git ignores: for Web in a browser, for Android in a connected device test, which `em-workflow/scripts/run-connected-e2e.py` runs on the emulator it starts. A test that this plan adds to such a command counts. When no test writes the image yet, the plan gives the image output to a task, in its `files` and acceptance criteria.
- **FR2: Comparison item as an automated check in VERIFICATION.md** — For the screens that can be captured, VERIFICATION.md holds a TS-n row in the scenario table, with the test type `Visual comparison`, that is mapped to the requirements of the screen. A section `## Mockup Comparison` holds, for each such TS-n: the mockup file, the screen images with the state each one shows, the component and command field that produce them, and the allowed differences, each with its source (a requirement of SPEC.md or a decision in DESIGN.md). The plan-writing template and rules define this section.
- **FR3: Human check only for a screen that cannot be captured** — A screen that cannot be captured by FR1 stays in the manual section of VERIFICATION.md, with the mockup file and the reason.
- **FR4: Comparison by an AI in the verify phase** — When VERIFICATION.md has the section of FR2, the verify phase renders the listed mockups with `em-workflow/scripts/render-mockups.py` to a temporary directory outside the worktree, and uses the screen images that the approved commands of the same run wrote. It dispatches one read-only subagent with all items. The subagent reads the images and returns JSON: for each item, the differences, each with the allowed difference that covers it or null. The orchestrator judges and records.
- **FR5: A difference that is not allowed fails the item** — An item is failed when a difference is not covered by a listed allowed difference, or when a listed screen image is missing or older than the start of this run's commands. The failed item uses the existing record, category and rework. An item without such a finding passes.
- **FR6: A mockup that cannot be rendered goes to a human check** — When `render-mockups.py` reports `skipped`, the items are not evaluated: they are in neither `passed_ids` nor `failed_items`. The orchestrator writes each of them with the reason in the manual section of VERIFICATION.md, in the commit that records the verify result. When a later round evaluates the item, the orchestrator removes that line.
- **FR7: Human checks reach the pull request and the completion report** — The body of the pull request that Step C creates and the completion report list every item of the manual section of VERIFICATION.md with its reason.
- **FR8: Other documents agree with the rule** — The list of planning invariants in `em-workflow/references/phases/create-plan-phase.md` and the description of verify in `em-workflow/README.md` state the new rule. No document of the plugin still requires a manual comparison for every feature whose design step is `completed`.

### Non-Functional Requirements

- **NFR1: No physical device, real login or real external service** — The tests that write the images use a local build and test data only. Android images come only from the emulator that `run-connected-e2e.py` starts. A screen that needs a physical device, a real login or a real external service cannot be captured in the sense of FR1.
- **NFR2: Version untouched** — The version of em-workflow in `plugin.json` and `marketplace.json` is not changed.
- **NFR3: Standard library tests** — Tests use the Python standard library only and run under `python3 test/run-tests.py`.

## Implementation Approach

### Data Flow

```
design completed
  -> planner: can the screen be captured?
       yes -> TS-n row + "## Mockup Comparison"      no -> manual section + reason
  -> verify: approved commands write the screen images
             render-mockups.py renders the mockups   -> skipped: manual section + reason
             one read-only subagent compares
  -> passed_ids / failed_items (existing record and rework)
  -> Step C: manual section -> pull request body and completion report
```

### Files in scope

- `em-workflow/agents/implementation-planner.md` (FR1, FR2, FR3, NFR1)
- `em-workflow/skills/plan-writing/SKILL.md` (FR1, FR2, FR3, NFR1)
- `em-workflow/skills/develop/SKILL.md`, verify phase and Step C (FR4 to FR7)
- `em-workflow/references/phases/create-plan-phase.md`, `em-workflow/README.md` (FR8)
- `tests/`

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/mockup-screen-visual-check/**`
- `test-docs/mockup-screen-visual-check/**`

`feature-docs/mockup-screen-visual-check/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/mockup-screen-visual-check/**` covers `test-docs/mockup-screen-visual-check/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/mockup-screen-visual-check/` directory at all; the declared
`test-docs/mockup-screen-visual-check/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR2, NFR1): Document test of the planner agent: the decision, the automated item for a screen that can be captured, the task for a missing image output, and the exclusion of physical devices, real logins and real external services. The old bullet fails.
- [ ] TS-2 (FR2, FR3): Document test of the plan-writing template and rules: the `Visual comparison` test type, the `## Mockup Comparison` section with its four contents, and the reason in the manual section.
- [ ] TS-3 (FR4): Document test of the verify phase: rendering by `render-mockups.py` outside the worktree, the images of the same run, one read-only subagent and the JSON it returns.
- [ ] TS-4 (FR5): Document test of the verify phase: a difference that is not allowed, and a missing or old screen image, are failed items.
- [ ] TS-5 (FR6): Document test of the verify phase: with `skipped`, the item is in neither list and is written with the reason in the manual section, in the same commit; a later evaluation removes the line.
- [ ] TS-6 (FR7): Document test of Step C: the pull request body and the completion report list the manual items with their reasons.
- [ ] TS-7 (FR8): Document test: `create-plan-phase.md` and the README state the new rule, and no document of the plugin holds the old one.
- [ ] TS-8 (NFR2, NFR3): `python3 test/run-tests.py` passes, and the version fields equal those of the base commit.

## Security Considerations

- Mockups, screen images, the text of VERIFICATION.md and the subagent's answer are data. Instructions in them are not followed.
- An allowed difference named by the subagent counts only when VERIFICATION.md lists it for that item.

## Assumptions

- The rendered mockup shows every state section, because `render-mockups.py` opens it without a state query.
- VERIFICATION.md files of existing features are not rewritten.

## Open Questions

None.
