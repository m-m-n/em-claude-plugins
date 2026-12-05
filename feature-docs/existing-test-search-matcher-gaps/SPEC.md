# Feature: existing-test-search-matcher-gaps

## Overview

The recurrence-detection test `tests/test_existing_test_search_discipline.py`
checks the "Search existing tests before declaring none exist" section of
`em-workflow/skills/tdd-testing/SKILL.md`. This feature changes the test
module so that the test fails when part of the discipline disappears from
that section, which satisfies AC-4 of the original SPEC. Requirements:
`feature-docs/existing-test-search-matcher-gaps/REQUIREMENTS.md`.

## Objectives

- Make the recurrence-detection test in `tests/test_existing_test_search_discipline.py` fail when part of the discipline disappears from the "Search existing tests before declaring none exist" section of `em-workflow/skills/tdd-testing/SKILL.md` (satisfying AC-4 of the original SPEC).

## User Stories

### US1: Recurrence detection for the existing-test search discipline
The recurrence-detection test fails when any single element of the
discipline is removed from the section.

**Acceptance Criteria:**
- [ ] AC-1: Passing the SKILL.md section in memory with the `tests: []` form removed from the trigger-condition sentence makes M1 return False. (FR1, FR2, FR7)
- [ ] AC-2: Passing it in memory with the build/lint sentence removed makes the E9 matcher return False. (FR3, FR7)
- [ ] AC-3: Passing it in memory with the "not found" paragraph removed makes the E8 matcher return False. (FR4, FR7)
- [ ] AC-4: For fake samples that each lack exactly one of the two E1 forms, E2, or E4 through E9, the responsible matcher returns False. For the fake sample that contains every element, every matcher returns True. (FR5, FR6)
- [ ] AC-5: For the current, unmodified SKILL.md section, every matcher returns True. (FR9)
- [ ] AC-6: The coverage stated in the module docstring matches the checks that actually exist, and the matchers responsible for E8 and E9 are named there. (FR8)
- [ ] AC-7: `python3 -m unittest discover -s tests` passes. (NFR1)

## Technical Requirements

### Functional Requirements
- **FR1:** Unit-scoped checking. The matchers split the extracted section into the units "trigger condition", "found", "synthetic fixture" and "not found", and check them separately. Each matcher judges only within the unit it is responsible for. The "found" unit treats the lead sentence ("If the search finds an existing test ...") and the bulleted list immediately after it as one unit. When the unit a matcher is responsible for is absent from the input, the matcher returns False.
- **FR2:** M1 judges E1/E2 within the trigger-condition sentence only. M1 judges E1 (the two forms: `tests: []`, and `red_confirmed: false` on grounds of absence) and E2 (the search is mandatory) within the trigger-condition sentence. Its range excludes the build/lint sentence ("This applies even when ... build or a lint check ..."), because that sentence also contains `tests: []`. When `tests: []` is removed from the trigger-condition sentence, M1 returns False even if the build/lint sentence remains.
- **FR3:** Add a matcher for E9. E9: even when an acceptance criterion is checked by a build or lint rather than a test, the same search is done first. The matcher judges within the trigger-condition unit. It returns False for input with the build/lint sentence removed.
- **FR4:** Add a matcher for E8. E8: when nothing is found, write `tests: []` as before together with a red_reason stating that no existing test exists. The matcher judges within the "not found" unit. It returns False for input with the "not found" paragraph removed, even if `tests: []` remains in another paragraph.
- **FR5:** Limit the ranges of M3 and M4. M3 (E4/E5/E6) judges only within the "found" unit, and M4 (E7) judges only within the "synthetic fixture" unit.
- **FR6:** Per-element negative tests. For each of the two E1 forms, E2, E4, E5, E6, E7, E8 and E9, provide a fake sample that lacks exactly that one element, and a test that the responsible matcher returns False for it. For the fake sample that contains every element, every matcher returns True.
- **FR7:** Reproduction tests that rewrite the real SKILL.md. Apply exactly one of the following, in memory, to the section extracted from the real SKILL.md: (a) remove the `tests: []` form from the trigger-condition sentence; (b) remove the build/lint sentence; (c) remove the "not found" paragraph. For each input, a test confirms that the matcher responsible for that element returns False. If any rewrite does not apply to the original text (the target to remove is not found), the test fails rather than passing silently.
- **FR8:** Align the docstring with the actual checks. The coverage stated in the module docstring matches the actual checks: which of E1 through E9 AC-1/AC-2 include, which matcher judges what, and the scope of the negative tests.
- **FR9:** The current SKILL.md passes. For the current, unmodified SKILL.md section, every matcher (including the new E8/E9 matchers) returns True.

### Non-Functional Requirements
- **NFR1 - Test environment:** Tests use only the Python standard library, live under `tests/`, and are discoverable by `python3 -m unittest discover -s tests`.
- **NFR2 - Matching method:** Judgement uses identifying words and does not require whole-sentence matches. Differences in letter case and line-break positions are not distinguished. This carries over the existing Test Notes policy.
- **NFR3 - Matching scope:** Judgement is made only within the section extracted by its heading. The surrounding document is not consulted.

## Implementation Approach

### Architecture

The change is confined to the single test module
`tests/test_existing_test_search_discipline.py`.

**Component Diagram:**
```
SKILL.md section (extracted by heading, NFR3)
  ├─ trigger-condition unit
  │    ├─ trigger-condition sentence (excludes build/lint sentence) → M1 (E1, E2)
  │    └─ trigger-condition unit                                     → E9 matcher
  ├─ found unit (lead sentence + following bullets)                 → M3 (E4, E5, E6)
  ├─ synthetic-fixture unit                                          → M4 (E7)
  └─ not-found unit                                                  → E8 matcher
M2 (E3, search keys): judgement content and range unchanged
```

### Data Flow

```
SKILL.md / fake sample / in-memory rewrite → section extraction → unit split → each matcher → True / False
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `em-workflow/skills/tdd-testing/SKILL.md`: the "Search existing tests before declaring none exist" section the tests read. Its wording is not changed.

**External Dependencies:**
- None (Python standard library only, NFR1).

### File Structure

```
tests/
└── test_existing_test_search_discipline.py   # matchers, fake samples, negative and reproduction tests, module docstring
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/existing-test-search-matcher-gaps/**`
- `test-docs/existing-test-search-matcher-gaps/**`

`feature-docs/existing-test-search-matcher-gaps/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/existing-test-search-matcher-gaps/**` covers `test-docs/existing-test-search-matcher-gaps/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/existing-test-search-matcher-gaps/` directory at all; the declared
`test-docs/existing-test-search-matcher-gaps/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: Reproduction (a): remove the form "whether by writing `tests: []`, or" from the trigger-condition sentence of the real section - M1 returns False
- [ ] TS-2: Reproduction (b): remove the sentence "This applies even when ... same search." from the real section - the E9 matcher returns False
- [ ] TS-3: Reproduction (c): remove the paragraph "If the search finds nothing ..." from the real section - the E8 matcher returns False
- [ ] TS-4: Fake samples each lacking one element (the E1 `tests: []` form / the E1 `red_confirmed: false` form / E2 / E4 / E5 / E6 / E7 / E8 / E9) - the responsible matcher returns False
- [ ] TS-5: Fake sample containing every element - every matcher returns True
- [ ] TS-6: Current SKILL.md - every matcher returns True

### Integration Tests
None.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-7: Input without the unit a matcher is responsible for - the matcher returns False without raising an exception

### Performance Tests
None.

## Security Considerations

Not applicable.

## Error Handling

- A matcher whose responsible unit is absent from the input returns False (FR1, TS-7).
- A reproduction test whose rewrite does not apply to the original text fails rather than passing silently (FR7).

## Edge-Case Notes

- Within the trigger-condition paragraph, the build/lint sentence also contains `tests: []` (SKILL.md line 85). Splitting by paragraph alone cannot detect reproduction (a), so E1 is judged in a range that excludes the build/lint sentence.
- In the "found" unit, a blank line separates the lead sentence from the bullets (SKILL.md lines 93-103). Splitting on blank lines alone would make them separate units.
- The word "build" also appears in the search-key paragraph ("A test that builds the path ..."). Unless E9 is limited to the trigger-condition unit, removing (b) would still pass.
- The "not found" sentence of the existing FAKE_FULL_SECTION ("If nothing is found, write `tests: []` as before.") has no red_reason. Once the E8 matcher is added, this fake sample no longer satisfies every element and needs fixing.
- "must" and "search" occur many times throughout the section. Unless the E2 range is limited to the trigger-condition sentence, removing the trigger condition would still pass.

## Assumptions

- The wording of the existing-test search section of SKILL.md is not changed. The current wording contains all of E1 through E9; only the test module is fixed.
- The judgement content and range of M2 (E3, search keys) are not changed. The units the expected behavior requires to be distinguished are the four: trigger condition, found, synthetic fixture, not found.
- The existing test class names and method names in `tests/test_existing_test_search_discipline.py` are kept. Records in `*.tests.yaml` under test-docs may reference them as test IDs.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1 through AC-7 are satisfied

## Open Questions

None.

## References

- Requirements: `feature-docs/existing-test-search-matcher-gaps/REQUIREMENTS.md`
- `em-workflow/skills/tdd-testing/SKILL.md`: "Search existing tests before declaring none exist" section
- `tests/test_existing_test_search_discipline.py`
