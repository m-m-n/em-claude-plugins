# Implementation Plan: declared-change-set-guard-margins

## Overview

The declared-change-set guards judge by sentence and paragraph instead of by a
character window, a new guard checks the templates' feature-docs enumeration
against the owning documents, and the em-review description pin becomes two
substrings. This document holds only what two or more tasks share.

## Technology Stack

- **Language**: Python 3, standard library only (unchanged).
- **New dependencies**: none. No license record is needed (`project.license`
  is `none` and nothing is added).

## Layer Structure

- **Scanned documents** — the documents NFR1 lists. Input only; no task edits
  them.
- **Templates** — `em-workflow/references/templates/spec-document.md` and
  `em-workflow/references/templates/requirements-document.md`. They hold the
  feature-docs enumeration.
- **Test modules** — each holds its own matchers and samples. A test module
  reads documents and templates and never imports another test module.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Exclusion-rule matcher (G1), `_has_verify_side_exclusion_rule` | Tells whether a text states a verify-side exclusion rule | Input: the raw document text, not whitespace-normalized. Output: true exactly when one sentence, split by the rule under "Sentence split" below, holds all three kinds. The regexes of the three kinds stay as they are | task0001 (invariants module), task0003 (deviation module) |
| Carrier matcher (G3), `_carries_default_membership_enumeration` | Tells whether a text enumerates the default membership | Input: the raw document text. Output: true exactly when both root literals appear in the same paragraph. Paragraphs are separated by blank lines only; a list item does not end a paragraph, so the two templates, whose literals are two adjacent bullets, stay carriers | task0001 (invariants module), task0003 (deviation module) |
| Invariants module, `tests/test_declared_change_set_invariants.py` | Holds the G1 to G4 guards and the new enumeration guard | Two tasks edit it in separate regions, see D2 | task0001, task0002 |

### Sentence split

1. **Blocks.** The text is split into blocks at blank lines (a line that holds
   only whitespace counts as blank) and at every line that starts a list item:
   optional indentation, then a bullet marker (`-`, `*`, `+`) or a number
   followed by `.` or `)`, then whitespace. A line that starts with an
   emphasis marker directly followed by text is not a list item.
2. **Wrapped lines.** Inside a block, a line break is ordinary whitespace.
   Whitespace may be normalized only here, after the blocks are separated.
3. **Sentence ends.** Inside a block a sentence ends
   - after the Japanese full stop `。`;
   - after an ASCII period that is followed by zero or more closing characters
     (emphasis markers, backtick, closing parenthesis or bracket, closing
     quote) and then by whitespace or the end of the block.

   The end of a block also ends a sentence. A period followed directly by
   another name character, as in `SPEC.md` or `.gitignore`, ends nothing.
4. **Known limit.** A rule written across two sentences is not detected. The
   docstring of each copy of the matcher states this.

## Conventions

- **Scanned documents stay as they are.** When a guard reports a document of
  NFR1, the matcher or the test is corrected, or the finding is reported; the
  document is not edited.
- **Test IDs.** Existing test classes and test methods keep their names and
  modules (NFR4). New checks are new methods or new classes.
- **Imports.** Each module's own import-restriction test keeps passing with
  its present allowlist; no task needs a new import (NFR2).
- **Order of work.** The changed or added test is written and seen to fail
  before the matcher or the template is changed.
- **Synthetic samples.** Each new matcher rule has one sample that matches and
  one that does not, both written as literals in the test module.

## Cross-task Design Decisions

### D1: The two copies of G1 and G3 stay copies

`tests/test_deviation_auto_addition.py` keeps its own copy of the two matchers,
as its present comment states, and both copies follow the contracts above. The
copies are aligned by their samples, not by an import. Affected: task0001,
task0003.

### D2: Regions of the invariants module

task0001 and task0002 edit `tests/test_declared_change_set_invariants.py` in
parallel.

| Region | Owner |
|--------|-------|
| Module docstring: the G1 and G3 entries of the acceptance-criteria list and of the matcher inventory, and the last paragraph (reading of raw text) | task0001 |
| Module docstring: one new inventory entry directly after the G2 entry | task0002 |
| G1 and G3 constants and matchers, in place | task0001 |
| New constants and helpers directly after the G4 helpers, before the first test class | task0002 |
| New test classes for G1 and G3 directly after `TestNewMatchersFlagSyntheticViolations`, at the end of the module | task0001 |
| New test classes for the enumeration guard directly after `TestNoRetroactiveObligationOnExistingSpecs` | task0002 |

Neither task edits the region of the other. Affected: task0001, task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The two copies of a matcher drift apart | Medium | Medium | Contracts above; both tasks test the same boundary list |
| The sentence split ends too early (abbreviations, a period inside parentheses) and a one-sentence rule is missed | Low | Medium | The closing characters are limited to the list above; one-sentence violation samples with file names and with wrapped lines must be detected |
| The two parallel edits of the invariants module conflict at merge | Medium | Low | D2 regions |
| The number of hits measured in the base revision differs from the 18 of SPEC.md | Low | Medium | task0001 names the counting rule and reports a difference instead of adjusting the samples to fit |

## Open Questions

None.
