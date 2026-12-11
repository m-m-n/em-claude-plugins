# Verification Document: review-floor-lift-needs-approval

## Overview
**Feature**: review-floor-lift-needs-approval / **SPEC.md**: `feature-docs/review-floor-lift-needs-approval/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier, one task)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests` (about 12 minutes)
- New module alone: `python3 -m unittest tests.test_review_floor_lift_needs_approval`
- Coverage target: not measured; the changed files are Markdown documents, and
  the tests assert on their text

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | A lifted high finding on a changed file with a lone diff and `sources` equal to the reporting run's identity | Interactive mode asks for approval; batch mode skips it; it is not auto-applicable | Unit |
| TS-2 | A lifted high finding with a prose suggestion and `sources` equal to the reporting run's identity, in batch mode | Skipped, not Apply as-is | Unit |
| TS-3 | A lifted finding merged by the Phase R3b dedupe with an unmarked finding whose text becomes the representative | The result is marked and needs approval | Unit |
| TS-4 | Two byte-equivalent diffs at one site, one marked and one unmarked; the unmarked one has the smaller `stable_id` | The collapsed group needs approval and is skipped in batch mode | Unit |
| TS-5 | Two compatible prose suggestions at one site, one marked and one unmarked, in batch mode | The merged group is skipped | Unit |
| TS-6 | A marked diff and an unmarked non-equivalent diff at one site | The group is a conflict as before: asked interactively, skipped in batch mode | Unit |
| TS-7 | A marked finding at line 40 is skipped in loop 1; the in-loop re-review reports, under its own run identity, a diff at line 43 of the same file with another title and another category | It inherits the mark, needs approval, and is skipped in batch mode | Unit |
| TS-8 | The site at the time of the lift is line 40; re-review findings come at line 43 and later at line 47 | Line 43 inherits the mark; line 47 does not | Unit |
| TS-9 | A marked group of two members is skipped | Both `stable_id`s are put into `aborted_stable_ids` | Unit |
| TS-10 | An unmarked finding of an ordinary reviewer run | A lone diff is still auto-applicable; prose is still Apply as-is in batch mode | Unit |
| TS-11 | An unmarked finding whose `sources` is exactly `["claude:evaluator"]`, with a lone diff | Still forced into needs-judgment and skipped in batch mode | Unit |
| TS-12 | The document matchers run on the shipped texts, the old texts and the forged copies | The shipped texts are accepted, the old texts and forged copies are rejected; a replacement that changes nothing fails | Unit |
| TS-13 | The full test suite runs with the updated digest pins | No new failure compared with base_commit | Unit |

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty) / Static analysis: none

## SPEC.md Compliance
### Success Criteria
The IDs in this table are those of SPEC.md `### Acceptance Criteria`.

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Phase R3b states the mark with its seven statements | New module, Phase R3b matcher with its forged copies (TS-12) |
| AC-2 | One marked member marks the whole result, for the four joins | New module, matcher with one forged copy per join (TS-12) |
| AC-3 | Phase R4 states the approval condition with both halves joined by OR; a floor lift is no longer an example of an evaluator-only finding | New module, Phase R4 matcher with its forged copies (TS-12) |
| AC-4 | The batch paragraph always skips both halves | New module, batch paragraph matcher with its forged copies (TS-12) |
| AC-5 | Skip and in-loop re-review rules | New module, Phase R4 matcher with its forged copies (TS-12) |
| AC-6 | The contract keeps the reporting run's identity for a lifted site and defers to the review phase | New module, contract matcher with the old sentence (TS-12) |
| AC-7 | The batch mode row names the skip exception, points to Phase R4 and does not copy the condition | New module, row matcher with its forged rows (TS-12) |
| AC-8 | The decision table holds; the old text reproduces the reported behaviour; a text without an approval condition raises an error | New module, decision table (TS-1 to TS-11) and its runs on the old text and on a text without the condition |
| AC-9 | Counts, record example keys, Phase R6 digest and completion gate digest are unchanged | `tests/test_occurrence_condition_review_phase.py` passes, and its diff changes only the digest of the text before Phase R5 and the comment on it (TS-13) |
| AC-10 | The full suite passes; changes to existing tests are limited to digest pins and their comments; `em-review` is unchanged | Full suite (TS-13); branch diff against `workflow.implement.base_commit` |
| AC-11 | The new module imports only the standard library | Import check in the new module (TS-13) |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-12 |
| FR2 | task0001 | TS-3, TS-4, TS-5, TS-6, TS-12 |
| FR3 | task0001 | TS-1, TS-4, TS-6, TS-11, TS-12 |
| FR4 | task0001 | TS-1, TS-2, TS-4, TS-5, TS-11, TS-12 |
| FR5 | task0001 | TS-7, TS-8, TS-9, TS-12 |
| FR6 | task0001 | TS-12 |
| FR7 | task0001 | TS-12 |
| FR8 | task0001 | TS-1 to TS-12 |
| NFR1 | task0001 | TS-13 |
| NFR2 | task0001 | TS-10, TS-11 |
| NFR3 | task0001 | TS-13 and the branch diff |
| NFR4 | task0001 | TS-13 and the branch diff |
| NFR5 | task0001 | TS-13 |

## Performance / Security Verification (if applicable)
- TM-1: the floor-lifted mark forces a finding into needs-judgment whatever its
  `sources`, and batch mode skips it — checked by the Phase R4 and batch
  paragraph matchers (TS-12) and by the decision table (TS-1, TS-2)
- TM-2: only the orchestrator sets the mark, and it is never read from evaluator
  or reviewer output — checked by the Phase R3b matcher and its forged copies
  that lose one of these statements (TS-12)
- TM-3: a merge or group with one marked member is marked as a whole — checked
  by the matcher with one forged copy per join (TS-12) and by the decision table
  (TS-3, TS-4, TS-5)
- TM-4: a skip aborts every member, and a re-review finding at the lifted site
  inherits the mark whatever its category or title — checked by the Phase R4
  matcher (TS-12) and by the decision table (TS-7, TS-8, TS-9)

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 13 | 13 | 0 | 0 |
| Change scope (branch diff) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-4) | 4 | 4 | 0 | 0 |
