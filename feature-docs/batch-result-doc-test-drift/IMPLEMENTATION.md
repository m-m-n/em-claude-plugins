# Implementation Plan: batch-result-doc-test-drift

## Overview

Two documents stop restating what another owner decides. The stop
condition 5 batch note of the develop skill leaves the choice of stop point
to the SSOT's first-match rule. `## Result format` of the structured-result
SSOT keeps the `stop_point` vocabulary and the scene each value is chosen
for, and no longer states the `state` / `reason` each value gives. The tests
that pin either document change first, and are watched failing, before the
document is edited (NFR1).

## Technology Stack

- **Documents**: Markdown under `em-workflow/`: the develop skill
  (`em-workflow/skills/develop/SKILL.md`) and the structured-result SSOT
  (`em-workflow/references/batch-terminal-line.md`).
- **Script (read-only for this feature)**:
  `em-workflow/scripts/emit-batch-result.py` derives `state` and `reason`
  from `stop_point`. It is not changed (NFR2).
- **Tests**: Python 3 standard library `unittest`, run by
  `python3 -m unittest discover -s tests` from the repository root.
  Modules that already hold the named PyYAML exception keep it; no module
  gains a third-party import (NFR4).
- **New dependencies**: none, so no license is recorded
  (`project.license` is `none`).

## Layer Structure

| Layer | Owner | Owns | Allowed dependency |
|-------|-------|------|--------------------|
| Wiring | `em-workflow/skills/develop/SKILL.md` | When the result is emitted on a stop condition 5 wait turn | Cites the SSOT for how the stop point is chosen; restates no key, value or stop-point outcome |
| SSOT | `em-workflow/references/batch-terminal-line.md` | The `stop_point` vocabulary, the scene each value is chosen for, and the first-match rule of `## Result on a non-terminal turn` | States who derives `state` / `reason`, never what each value gives |
| Derivation | `em-workflow/scripts/emit-batch-result.py` | `state` and `reason` for every `stop_point` | Unchanged |
| Tests | `tests/` | Pin each owner's text from raw text, and take derived values from the script's output | A test reads the vocabulary and the selection rules from the documents, and `state` / `reason` only from the script's standard output |

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC1: first-match citation target | The SSOT text the new batch note points at | **Post:** in `em-workflow/references/batch-terminal-line.md`, the section `## Result on a non-terminal turn` (heading and body, the first-match rule for `wait`, `launch` and `wake` included) is byte-identical to the base commit. In `## Result format`, the bullet for `wait`, `launch` and `wake` keeps its selection clause "the end of a non-terminal turn, chosen by the first-match rule of `## Result on a non-terminal turn`". **Pre:** none. | task0002 keeps it while editing `## Result format`; task0001 cites the section and its first-match rule from the batch note |

## Conventions

- **TDD order (NFR1)**: within each task, change the tests first, run them
  and watch them fail against the unedited document, then edit the document.
  The task's test record carries the observed failure.
- **Test authoring (NFR4)**:
  - Standard library only, constants re-declared locally, and no import from
    another test module. A helper two modules need is written in each.
  - Every new or changed matcher carries a negative proof over a forged
    document, and a non-vacuity guard showing that the forged document is
    otherwise well formed. Forgeries are built from the real current or
    pre-change wording where SPEC.md names one.
- **Names and proofs kept (NFR3)**: no existing test class or method is
  renamed or deleted; only bodies and constants change, and new methods may
  be added. An existing negative proof is kept or re-pointed to an
  equivalent forgery, never dropped without a replacement.
- **Pinned digests**: a digest over an edited region is recomputed from the
  new text, never deleted, and carries an update note in the comment style
  the module already uses, naming this feature and the task. Each module's
  sensitivity check (a one-character edit changes the digest) still holds.
- **Cross-task safety**: a test never asserts text of a document the other
  task edits, because that task may not be merged in the worktree yet.
- **Redaction (NFR5)**: no changed file gains a Notion URL or an absolute
  path under a home directory.
- **Scope**: `em-workflow/scripts/emit-batch-result.py` is not in any
  task's files (NFR2).
- **Regression floor**: an Acceptance Criterion that requires the whole
  suite is stated as no new failure compared with `base_commit`.

## Cross-task Design Decisions

### D1: One task per document

Each document edit breaks every module that pins it at the same moment,
and tasks run in parallel with no ordering. So each task owns one document
together with every test module that pins it: task0001 owns SKILL.md and
its three pinning modules, task0002 owns `batch-terminal-line.md` and its
ten pinning modules. The two file sets are disjoint. Affects task0001,
task0002.

### D2: Documents give vocabulary and selection, the script gives outcomes

After this feature, a test takes the `stop_point` vocabulary and the scene
of each value from the documents, and the `state` / `reason` of a value
from the standard output of `emit-batch-result.py`, run as a subprocess the
way `tests/test_emit_batch_result.py` runs it. The batch note in SKILL.md
names no stop point, and `## Result format` names no outcome, so neither
task's tests can read an outcome from a document. Affects task0001,
task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A module outside a task's files pins wording the task edits | Low | Medium | The files lists come from a search of `tests/` for the edited sentences and digests; the implementer runs the whole suite and reports any other failing module as a plan deviation |
| task0002 edits the text the new batch note cites | Low | Medium | SC1 fixes that text as unchanged; verify runs the whole suite on the merged result |
| Running the script from many modules slows the suite | Low | Low | Each module runs the script at most twice per stop point per test run and caches the outcome (task0002 plan) |

## Open Questions

None.
