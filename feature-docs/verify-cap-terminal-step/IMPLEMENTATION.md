# Implementation Plan: verify-cap-terminal-step

## Overview

The `step` bullet of `em-workflow/references/batch-terminal-line.md` gains the
`verify-rework-cap` exception (value `verify`, taking precedence over the
`no-step` sentinel rule) and the cap-reached run as a third outcome of its
Step C statement. A new regression test reads the contract and
`em-workflow/skills/develop/SKILL.md` and checks that both give the same value.
The feature is one task (task0001).

## Technology Stack

- **Contract documents**: Markdown. `em-workflow/references/batch-terminal-line.md`
  is the single owner of the batch structured result's value rules.
- **Tests**: Python 3 standard library `unittest`, run by
  `python3 -m unittest discover -s tests` (test/README.md).
- **New dependencies**: none. No license entry is needed.

## Layer Structure

| Layer | Member | Responsibility |
|-------|--------|----------------|
| Contract (owner) | `em-workflow/references/batch-terminal-line.md` | States the `step` value rules, including the new exception |
| Pointer document | `em-workflow/skills/develop/SKILL.md` | States when the result is emitted and that the cap-reached run's executed step is verify; not edited |
| Tests | `tests/` modules | Read both documents as raw text; never import another test module |

Dependency direction: tests read documents; documents never refer to tests.

## Shared Components

None. The feature has one task, so no component is used across tasks.

## Conventions

No cross-task convention. The single task's conventions (placement rule for
the new wording, matcher contracts, fixture rules) are in
`tasks/task0001.md`.

## Cross-task Design Decisions

### One task for the contract edit and its regression test

- **Decision**: the contract edit and the new test module form a single task.
- **Rationale**: the test reads the edited wording. A separate test task would
  run in a worktree without the edit and could not pass on its own.
- **Affected tasks**: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| New wording enters the region that the existing no-step stop-point extraction reads, and the extracted set grows beyond four | Medium | Existing regression check fails | Placement rule in task0001 Design; the existing check fails loudly when violated |
| A re-wrap splits the `no-step` applies whenever anchor across two physical lines | Low | Existing extraction becomes empty | task0001 AC-6; the existing one-physical-line check |
| A new matcher passes vacuously | Low | A later regression goes undetected | Negative proof from the real pre-change bullet and a non-vacuity check per matcher (NFR2, task0001 AC-5) |
| New wording uses a retired phrase that a document-wide guard rejects | Low | Existing guard fails | task0001 Design names the guard |

## Open Questions

None.
