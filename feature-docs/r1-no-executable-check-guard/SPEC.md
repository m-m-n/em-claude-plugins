# Feature: r1-no-executable-check-guard

## Overview

The R1 document-contract test in
`tests/test_implementer_tests_yaml_record_contract.py` is extended so that it
detects removal of the `em-workflow/agents/implementer.md` Step 4c sentence
that states the rule for an Acceptance Criterion with no executable check and
its record format. The change is test-only; `implementer.md` is not modified.

## Objectives

- The R1 document-contract test detects removal of the Step 4c sentence in
  `em-workflow/agents/implementer.md` that states the rule for an Acceptance
  Criterion with no executable check and its record format.

## User Stories

### US1: Detect removal of the no-executable-check sentence
As a maintainer of em-workflow, I want the R1 document-contract test to fail
when the Step 4c no-executable-check sentence is removed from
`em-workflow/agents/implementer.md`, so that the rule and its record format
cannot disappear unnoticed.

**Acceptance Criteria:**
- [ ] AC-1: With `em-workflow/agents/implementer.md` unchanged,
  `python3 -m unittest tests.test_implementer_tests_yaml_record_contract`
  passes, and the 14 existing tests still pass.
- [ ] AC-2: When the Step 4c sentence at `implementer.md` lines 193-196 is
  removed (the rest of the paragraph left in place), the R1 check fails.
- [ ] AC-3: The FR2 test fails while the R1 phrase list lacks the
  sentence-specific phrases (the pre-change list), and passes once they are
  added.

## Technical Requirements

### Functional Requirements
- **FR1:** R1 phrase check covers the no-executable-check sentence.
  `TestR1NoExecutableRedRecording.test_required_phrases_present` also checks,
  against the whitespace-normalized Step 4c section, phrases that appear in
  Step 4c only within the sentence at `em-workflow/agents/implementer.md`
  lines 193-196: the condition phrase `has no executable check` and the
  record-format phrase
  ``state why no executable red exists in `red_reason` ``. Both appear exactly
  once in `implementer.md`, at lines 193 and 195-196. The test does not rely
  on ``list the criterion in the Step 7 report's `unconfirmed_reds` `` alone,
  because the FR3 sentence (lines 223-224) contains it too.
- **FR2:** In-suite proof that the check catches the deletion. The same module
  has a test that removes that sentence (lines 193-196, "When an Acceptance
  Criterion has no executable check ... `unconfirmed_reds`.") from the
  extracted Step 4c text and shows that the R1 phrase check fails on the
  result. It follows the same pattern as the module's existing non-vacuity
  guard, `test_negative_proof_would_have_caught_the_pre_change_phrase`. Both
  this test and `test_required_phrases_present` use one shared R1 phrase list.
- **FR3:** `implementer.md` unchanged. `em-workflow/agents/implementer.md` is
  not modified by this feature.

### Non-Functional Requirements
- **NFR1 - Standard library only:** The test module keeps importing the
  standard library only (`test/README.md`; `TestOwnModuleStdlibOnly`).
- **NFR2 - Test ID stability:** Existing test class and method names in the
  module are kept, so test IDs recorded in test-docs records stay resolvable.

## Implementation Approach

### Architecture

**System Architecture:**
```
tests/test_implementer_tests_yaml_record_contract.py
  └── reads em-workflow/agents/implementer.md
        └── extracts and whitespace-normalizes the Step 4c section
              └── checks the shared R1 phrase list against it
```

**Component Diagram:**
```
shared R1 phrase list
  ├── TestR1NoExecutableRedRecording.test_required_phrases_present (FR1)
  │     checks every phrase against the unmodified Step 4c section
  └── deletion-proof test (FR2)
        removes the lines 193-196 sentence from the extracted Step 4c text
        and shows the phrase check fails on the result
```

### Data Flow

```
implementer.md → Step 4c extraction → whitespace normalization → R1 phrase check
                                    → sentence removal (FR2)  → R1 phrase check → expected failure
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `em-workflow/agents/implementer.md` Step 4c: the document the R1 check reads.
  The sentence at lines 193-196 and the FR3 sentence at lines 223-224 are read,
  not modified.

**External Dependencies:**
- Python standard library `unittest`: test runner.

### File Structure

```
tests/
└── test_implementer_tests_yaml_record_contract.py   # R1 phrase list, FR1 check, FR2 deletion-proof test
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/r1-no-executable-check-guard/**`
- `test-docs/r1-no-executable-check-guard/**`

`feature-docs/r1-no-executable-check-guard/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/r1-no-executable-check-guard/**` covers
`test-docs/r1-no-executable-check-guard/{T}.tests.yaml`, the per-task test
record. It is generated and owned by `implement-phase.md`; this section cites
it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/r1-no-executable-check-guard/` directory at all; the declared
`test-docs/r1-no-executable-check-guard/**` entry is still correct in that
case — a declared path that never materializes is not a violation.

## Test Scenarios

Targeted run command:
`python3 -m unittest tests.test_implementer_tests_yaml_record_contract`

### Unit Tests
- [ ] TS-1: Original document - all tests in the module pass.
- [ ] TS-2: Only lines 193-196 removed - the R1 check fails on the missing
  sentence-specific phrase(s). Previously all 14 passed.

### Integration Tests

None.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- [ ] TS-3: Whole paragraph lines 193-202 removed - the R1 check still fails,
  as it did before.
- [ ] TS-4: Only the FR3 sentence (lines 223-224) remains as a source of
  `unconfirmed_reds` - this does not satisfy the sentence-specific phrases.

### Performance Tests

Not applicable.

## Security Considerations

Not applicable.

## Error Handling

Not applicable.

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1, AC-2 and AC-3 are satisfied
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

None.

## Assumptions

- The test for FR2 counts as the executable red for this task. Before the
  phrase list is extended, the mutated section still passes the old phrase
  list, so the test fails. (reversible)
- Phrase-based checking is used, not a "same paragraph" structural check. The
  task description allows either approach, and phrase checks are the
  convention throughout this module. (reversible)
- The `implementer.md` sentence at lines 193-196 is a preserved invariant. Its
  current wording pins the chosen phrases. (reversible)

## References

- implementer agent prompt, Step 4c: `em-workflow/agents/implementer.md`
- R1 document-contract test: `tests/test_implementer_tests_yaml_record_contract.py`
- Test conventions: `test/README.md`
