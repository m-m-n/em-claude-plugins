# Implementation Plan: user-behavior-driven-design

## Overview

Three agent definitions, one worker contract and two document templates of
`em-workflow/` change so that behavior inference reaches the specification
documents and the presentation decided by designer. This document holds only
what two or more tasks share.

## Technology Stack

- **Documents**: Markdown agent definitions, contract and templates under
  `em-workflow/`.
- **Tests**: Python standard-library `unittest` modules under `tests/`, run by
  `python3 test/run-tests.py`.
- **New dependencies**: none. `project.license` is `none`, so there is no
  license to check.

## Layer Structure

| Layer | Document | Responsibility | Reads from |
|-------|----------|----------------|------------|
| Inference | `em-workflow/agents/requirements-analyst.md` | Decides whether the feature has a screen, infers, decides what is adopted | The dispatch input |
| Handover | `em-workflow/references/contracts/analyst-contract.md` | Owns the shape of the two handover fields | - |
| Rendering | `em-workflow/agents/spec-writer.md` and the two templates | Writes the two fields into the documents, adds nothing | Handover fields |
| Presentation | `em-workflow/agents/designer.md` | Decides the presentation from the rendered record | REQUIREMENTS.md, SPEC.md |

Each layer uses only the output of the layer above it. No layer repeats the
inference.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC-1 `behavior_record` | List field that carries the person / behavior / trouble / function correspondence of every adopted function | One entry per adopted function, with the sub-fields `person`, `behavior`, `trouble`, `function`. Entries are grouped by person and ordered from before use to after use. Present in `analysis_snapshot` and in `resolved_requirements`. Empty list when the feature has no screen | task0001, task0002 |
| SC-2 `unadopted_candidates` | List field that carries the inferred functions that are not adopted | Same four sub-fields and same ordering as SC-1. An inferred function is in exactly one of the two lists. In `analysis_snapshot`, a candidate whose choice is still open is in this list. An entry has no FR / NFR ID and does not appear in `functional_requirements`. Present in the same two places as SC-1. Empty list when there is no candidate or no screen | task0001, task0002 |
| SC-3 Behavior record place | The place in the documents where SC-1 and SC-2 are written | SPEC.md: two bold-label blocks, `**Behavior record:**` and `**Candidates not adopted:**`, inside `## User Stories`. REQUIREMENTS.md: `### 3.3 行動・困りごと・機能の対応` and `### 3.4 採用しなかった候補機能` under `## 3. ユースケース`. Both are omitted when SC-1 and SC-2 are both empty. When only SC-2 is empty, the candidates place says that there is none | task0002, task0003 |

## Conventions

- Agent definitions, the contract and the SPEC.md template are written in
  English; the REQUIREMENTS.md template is written in Japanese.
- The term is "behavior record" for SC-3 in every document. "Feature with a
  screen" means a feature that adds or changes a screen the user operates or
  views (Web, mobile or desktop GUI); a feature with command-line output only
  has no screen.
- The edited plugin documents state the rules themselves. They do not cite this
  feature's documents, requirement IDs or scenario IDs.
- New tests are written first and seen failing. They use the standard library
  only, compare whitespace-normalized text, and look inside the section the
  rule belongs to instead of the whole file.
- An edit keeps the wording that existing tests pin. When a pinned wording has
  to change, the pinning test is changed first, in the same task.

## Cross-task Design Decisions

### Adopted functions and candidates are two disjoint lists

SC-1 holds only adopted functions and SC-2 only the others, with the same
sub-fields. When the user chooses a candidate, its entry moves from SC-2 to
SC-1 and becomes a functional requirement. spec-writer writes each list to its
own place without matching entries between them. Affected tasks: task0001,
task0002.

### The two lists being empty is the only signal for "no screen"

requirements-analyst decides whether the feature has a screen. Downstream
documents look only at the two lists or at the presence of the behavior record
and do not decide it again. Affected tasks: task0001, task0002, task0003.

### Presentation boundary

The same boundary applies to requirements-analyst.md, spec-writer.md and both
templates.

- Written: what the user can do on the screen, the information needed, and the
  states needed (empty, error, loading, boundary).
- Not written: presentation, such as tables or cards.
- Exception: when the request specifies a presentation, only that specification
  is written.

Affected tasks: task0001, task0002.

### Candidates not adopted are not requirements

The place for candidates in both documents says that they are not requirements.
They have no FR / NFR ID, are not entered in `requirements` of workflow.yaml,
and designer makes no design decision for them. Affected tasks: task0002,
task0003.

### Documents that do not change

`question-packet-schema.md`, `spec-writer-contract.md`, `designer-contract.md`,
the phase documents, `validate-worker-output.py`, the TASK.md template and the
`/em-workflow:design` skill do not change. The new fields travel inside
`resolved_requirements`, which is already handed to spec-writer as a whole.
Affected tasks: all.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| An edit breaks a wording, heading list or line wrap that an existing test pins | Medium | Medium | Each task plan names the pins of its documents, and the pinning tests are in the task's `files` |
| The field names differ between the contract and spec-writer.md | Low | High | SC-1 and SC-2 fix the names; both tasks test for them |
| Candidates are read downstream as requirements | Low | Medium | The candidates place says that they are not requirements |

## Open Questions

None.
