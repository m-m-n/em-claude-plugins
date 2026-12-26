# Feature: merge-skip-verify-no-conflict

## Overview

The merge skill runs the verification commands (step 10 of `em-workflow/skills/merge/SKILL.md`) only when a conflict was resolved. When the base branch integrates without a conflict, the run goes on to the merge without them, on the PR route and on the local route.

## Objectives

- A merge without a conflict does not wait for the verification commands.
- A conflict resolution is never merged without the verification commands.

## Acceptance Criteria

- [ ] AC1 (FR1): On the PR route without a conflict, the verification commands are not run.
- [ ] AC2 (FR1, FR4): On the PR route without a conflict, the run waits until CI passes and then merges; when there is no CI, it merges without a CI result.
- [ ] AC3 (FR4): The PR is merged with `gh pr merge --match-head-commit`.
- [ ] AC4 (FR2, FR4): With a conflict, the flow stays resolution, verification, push, CI wait, merge.
- [ ] AC5 (FR1): On the local route without a conflict, the run merges without the verification commands.
- [ ] AC6 (FR2, FR3): When the integration branch holds a conflict resolution commit that the base branch does not hold, the verification commands run even when the current integration has no conflict.

## Technical Requirements

### Functional Requirements

- **FR1: Skip verification on a clean integration** — When `merge-git.py integrate` returns `merged_clean` or `up_to_date` and `has_resolution_commit` is false, the run does not enter step 10. It goes on to step 11 on the PR route and to step 12 on the local route. The rule is the same on the first integration and on a return from the `redo` of step 12.
- **FR2: Verify a conflict resolution** — After step 9, and when `has_resolution_commit` is true, step 10 runs as it does today, including its checks for uncommitted changes and for HEAD.
- **FR3: Report a resolution commit** — `merge-git.py integrate` outputs the key `has_resolution_commit`. With `merged_clean` and `up_to_date` it is a boolean: true when a first-parent commit of the integration tip that is not reachable from `integrated_base` has exactly the subject that step 9 gives its commit (`Merge <base_branch> into em-workflow/<feature>/integration (resolve conflicts)`), false otherwise. With every other outcome it is null. When the commits cannot be read, the outcome is `stop` with `git_failed`.
- **FR4: Keep the gates before the merge** — The base integration, the CI wait with its settle window for zero checks, the base check, the lock, the PR state check, the HEAD checks right before the merge and both merge commands are unchanged.
- **FR5: Align the descriptions** — The skill (frontmatter description, steps and result table), `references/merge-result.md` and the merge row of `em-workflow/README.md` state that the verification commands run only for a conflict resolution, and call `head_sha` the tip to be merged where it may not have been verified. The reason codes and the fixed `detail` texts are unchanged.

### Non-Functional Requirements

- **NFR1: Version untouched** — The version in plugin.json and marketplace.json is not changed.
- **NFR2: Tests** — Tests use the standard library only, are written before the change, and `python3 test/run-tests.py` shows no new failure.

## Implementation Approach

### Data Flow

```
step 8 integrate
  conflict                                          -> step 9 -> step 10 -> step 11 (PR) / step 12 (local)
  merged_clean / up_to_date, has_resolution_commit
      true                                          -> step 10 -> step 11 (PR) / step 12 (local)
      false                                         -> step 11 (PR) / step 12 (local)
```

### Files in scope

- `em-workflow/skills/merge/SKILL.md` (FR1, FR2, FR4, FR5)
- `em-workflow/scripts/merge-git.py` (FR3)
- `em-workflow/references/merge-result.md`, `em-workflow/README.md` (FR5)
- `tests/` (NFR2)

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/merge-skip-verify-no-conflict/**`
- `test-docs/merge-skip-verify-no-conflict/**`

`feature-docs/merge-skip-verify-no-conflict/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/merge-skip-verify-no-conflict/**` covers `test-docs/merge-skip-verify-no-conflict/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/merge-skip-verify-no-conflict/` directory at all; the declared
`test-docs/merge-skip-verify-no-conflict/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR2): Step 8 of the skill sends `merged_clean` / `up_to_date` to step 10 when `has_resolution_commit` is true, and to step 11 (PR route) or step 12 (local route) when it is false; `conflict` goes to step 9 and from there to step 10.
- [ ] TS-2 (FR3): integrate on a clean merge and on an up-to-date branch without a resolution commit: `has_resolution_commit` false.
- [ ] TS-3 (FR3): A resolution commit was made by an earlier run, and integrate then returns `up_to_date` or, after the base moved, `merged_clean`: `has_resolution_commit` true.
- [ ] TS-4 (FR3): The resolution commit is already in the base branch, its subject names another feature or another base branch, or the subject only contains the text: `has_resolution_commit` false.
- [ ] TS-5 (FR3): With `conflict` and `stop`, `has_resolution_commit` is null; a failed read of the commits gives `stop` with `git_failed`.
- [ ] TS-6 (FR4): The lock, CI wait, base check, PR state, HEAD check and merge command forms of the skill are unchanged.
- [ ] TS-7 (FR5): The frontmatter description, the result table, `merge-result.md` and the README row state the condition, and no text says that the verification commands always run.
- [ ] TS-8 (NFR1, NFR2): `python3 test/run-tests.py` shows no new failure, and the version fields equal those of the base commit.

## Security Considerations

- A merge into the base branch cannot be taken back in practice. A read failure in FR3 stops the run instead of skipping the verification.
- Commit subjects are data. The script compares them with a fixed string and never outputs them.

## Assumptions

- The preflight still stops with `commands_unapproved` when a command is not approved, because it runs before a conflict can be known.
- On the local route, a clean integration of a moved base branch is merged without the verification commands and without CI.

## Open Questions

None.
