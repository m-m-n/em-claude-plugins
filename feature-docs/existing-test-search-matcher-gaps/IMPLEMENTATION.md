# Implementation Plan: existing-test-search-matcher-gaps

## Overview

Make the recurrence-detection test `tests/test_existing_test_search_discipline.py`
fail when any single element of the "Search existing tests before declaring
none exist" discipline is removed from `em-workflow/skills/tdd-testing/SKILL.md`.
The change is confined to that one test module (SPEC.md, Implementation
Approach).

## Technology Stack

- **Language**: Python 3
- **Framework**: the standard library's unittest (NFR1)
- **Key libraries**: none outside the standard library
- **New dependencies**: none, so no dependency license is recorded
  (`project.license` is `none`)

## Layer Structure

One module, four layers. A layer uses only the layers above it.

| Layer | Responsibility |
|-------|----------------|
| 1. Document reading and section extraction | Read SKILL.md / implementer.md and slice a section by its heading (existing helpers, unchanged) |
| 2. Unit split | Split a heading-sliced section into the four units and the trigger-condition sentence range (new) |
| 3. Matchers | Judge elements inside their own range; text in, boolean out; never read files |
| 4. Tests | Real-document, reproduction, fake-sample and docstring tests |

## Shared Components

None. The feature has one task (task0001). Every component lives in the one
module that task changes, and its contracts are pinned in the task plan.

## Conventions

- The existing test class and method names in the module are kept (SPEC.md,
  Assumptions).
- Judgement uses identifying words and ignores letter case and line-break
  position (NFR2). It is made only inside the section sliced by its heading
  (NFR3).
- The wording of `em-workflow/skills/tdd-testing/SKILL.md` is not changed
  (REQUIREMENTS.md 1.3).

## Cross-task Design Decisions

### D1: One task

All changes fall in one test module, so the feature is one task (task0001).
Affected tasks: task0001.

### D2: M2 and M5 keep their content and range

M2 (E3) keeps its identifying words and its whole-section range, and M5
(the implementer.md reference) is not changed (SPEC.md, Assumptions).
Affected tasks: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A later rewording of the SKILL.md section changes the opening words a unit is identified by | Low | The real-section test fails although the discipline is intact | The failure is loud: the FR9 real-section test fails and shows the section. It never passes silently |
| A per-element fake sample or an in-memory rewrite does not actually remove its element, so a negative test passes for the wrong reason | Medium | A gap like the one being fixed comes back unnoticed | Each derived fake is asserted to differ from the full fake. Each reproduction fails when its removal target is absent (FR7) |

## Open Questions

None.
