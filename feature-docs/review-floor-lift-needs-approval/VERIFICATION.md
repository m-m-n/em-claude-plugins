# Verification Document: review-floor-lift-needs-approval

## Overview
**Feature**: review-floor-lift-needs-approval / **SPEC.md**: `feature-docs/review-floor-lift-needs-approval/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/review-floor-lift-needs-approval/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests` (about 12 minutes)
- Feature module alone: `python3 -m unittest tests.test_review_floor_lift_needs_approval`
- Coverage target: not measured; the changed files are Markdown documents, and
  the tests assert on their text

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | A lifted high finding on a changed file with a lone diff and `sources` equal to the reporting run's identity | Interactive mode asks for approval; batch mode skips it; it is not auto-applicable | Unit |
| TS-2 | A lifted high finding with a prose suggestion and `sources` equal to the reporting run's identity, in batch mode | Skipped, not Apply as-is | Unit |
| TS-3 | A lifted finding merged by the Phase R3b dedupe with an unmarked finding whose text becomes the representative | The result is marked and needs approval; its skip in batch mode puts the `stable_id`s of both findings into `aborted_stable_ids` | Unit |
| TS-4 | Two byte-equivalent diffs at one site, one marked and one unmarked; the unmarked one has the smaller `stable_id` | The collapsed group needs approval and is skipped in batch mode | Unit |
| TS-5 | Two compatible prose suggestions at one site, one marked and one unmarked, in batch mode | The merged group is skipped | Unit |
| TS-6 | A marked diff and an unmarked non-equivalent diff at one site | The group is a conflict as before: asked interactively, skipped in batch mode | Unit |
| TS-7 | A marked finding at line 40 is skipped in loop 1; the in-loop re-review reports, under its own run identity, a diff at line 43 of the same file with another title and another category | It inherits the mark, needs approval, and is skipped in batch mode | Unit |
| TS-8 | The site at the time of the lift is line 40; re-review findings come at line 43 and later at line 47 | Line 43 inherits the mark; line 47 does not | Unit |
| TS-9 | A marked group of two members is skipped | Both `stable_id`s are put into `aborted_stable_ids` | Unit |
| TS-10 | An unmarked finding of an ordinary reviewer run | A lone diff is still auto-applicable; prose is still Apply as-is in batch mode | Unit |
| TS-11 | An unmarked finding whose `sources` is exactly `["claude:evaluator"]`, with a lone diff | Still forced into needs-judgment and skipped in batch mode | Unit |
| TS-12 | The document matchers run on the shipped texts, the old texts and the forged copies | The shipped texts are accepted, the old texts and forged copies are rejected; a replacement that changes nothing fails | Unit |
| TS-13 | The full test suite runs with the updated digest pins | It passes | Unit |
| TS-14 | A marked finding at line 40 is skipped in loop 1; another fix of loop 1 inserts 6 lines above it; the re-review reports a diff at line 46 with another title and category, and in a second case a diff at line 40 | Line 46 inherits the mark: asked, skipped in batch mode. Line 40 does not, and a lone diff there is still auto-applicable | Unit |
| TS-15 | A finding lifted at line 40; a fix of loop 1 inserts 6 lines above it and a fix of loop 2 inserts 4 more; the re-review after loop 2 reports a diff at line 50 | The site maps through both diffs, in order, to line 50; the finding inherits the mark: asked, skipped in batch mode | Unit |
| TS-16 | A finding lifted at line 40; a fix of loop 1 replaces line 40; the re-review reports lone diffs at lines 12 and 90 of the same file and one in another file | Both findings of the same file need approval: asked, skipped in batch mode. The finding of the other file is still auto-applicable | Unit |
| TS-17 | The site of a marked finding maps to line 40; the re-review reports two findings of one category at lines 44 and 48, and the dedupe merges them with line 48 as the representative | The merged finding is marked: asked, skipped in batch mode | Unit |
| TS-18 | Batch mode: unmarked prose whose own `sources` is exactly `["claude:evaluator"]` and compatible prose of a reviewer run at the same site, merged by the Phase R3b dedupe in one case and in Phase R4 in the other | Skipped in both cases, not Apply as-is | Unit |
| TS-19 | An unmarked diff whose own `sources` is exactly `["claude:evaluator"]` and a diff of a reviewer run at the same site, of different categories, byte-equivalent in one case and not in the other | Byte-equivalent: asked, skipped in batch mode, never auto-applied. Not equivalent: stays a conflict, asked or skipped as a conflict | Unit |

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty) / Static analysis: none

## SPEC.md Compliance
### Success Criteria
The IDs in this table are those of SPEC.md `### Acceptance Criteria`.

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Phase R3b states the mark with its seven statements | Feature module, Phase R3b matcher with its forged copies (TS-12) |
| AC-2 | One marked member, or one evaluator-only member, makes the whole result need approval, for the four joins; the source is judged on each finding; a merge keeps the held sites | Feature module, matcher with one forged copy per join and per statement (TS-12) |
| AC-3 | Phase R4 states the approval condition with both halves joined by OR and judged on each finding; a conflict group stays on the conflict path; a floor lift is no example of an evaluator-only finding | Feature module, Phase R4 matcher with its forged copies (TS-12) |
| AC-4 | The batch paragraph always skips both halves, also for a group in which one member meets either | Feature module, batch paragraph matcher with its forged copies (TS-12) and decision table (TS-4, TS-5, TS-18, TS-19) |
| AC-5 | Skip of every member, the findings of a dedupe merge included; inheritance, line mapping, the mapping that is not unique, and the order before the dedupe merge | Feature module, Phase R4 matcher with one forged copy per statement (TS-12) and, for the skip, the decision table (TS-3, TS-9, TS-17) |
| AC-6 | The contract keeps the reporting run's identity for a lifted site and defers to the review phase | Feature module, contract matcher with the old sentence (TS-12) |
| AC-7 | The batch mode row names the skip exception, points to Phase R4 and does not copy the condition | Feature module, row matcher over the whole row with its forged rows (TS-12) |
| AC-8 | The decision table holds; the old text reproduces the reported behaviour; each named forged copy changes its row; a text without an approval condition raises an error | Feature module, decision table (TS-1 to TS-11 and TS-14 to TS-19), its runs on the old text, on the forged copies and on a text without the condition |
| AC-9 | Counts, record example keys, Phase R6 digest and completion gate digest are unchanged | `tests/test_occurrence_condition_review_phase.py` passes, and its diff changes only the digest of the text before Phase R5 and the comment on it (TS-13) |
| AC-10 | The full suite passes; changes to existing tests are limited to digest pins and their comments; `em-review` is unchanged | Full suite (TS-13); branch diff against `workflow.implement.base_commit` |
| AC-11 | The feature module imports only the standard library | Import check in the feature module (TS-13) |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002 | TS-1, TS-2, TS-12, TS-15 |
| FR2 | task0001, task0002 | TS-3, TS-4, TS-5, TS-6, TS-12, TS-17, TS-18, TS-19 |
| FR3 | task0001, task0002 | TS-1, TS-4, TS-6, TS-11, TS-12, TS-18, TS-19 |
| FR4 | task0001, task0002 | TS-1, TS-2, TS-4, TS-5, TS-11, TS-12, TS-18, TS-19 |
| FR5 | task0001, task0002 | TS-7, TS-8, TS-9, TS-12, TS-14, TS-15, TS-16, TS-17 |
| FR6 | task0001 | TS-12 |
| FR7 | task0001 | TS-12 |
| FR8 | task0001, task0002 | TS-1 to TS-12 and TS-14 to TS-19 |
| NFR1 | task0001, task0002 | TS-13 |
| NFR2 | task0001, task0002 | TS-10, TS-11, TS-14, TS-16, TS-18, TS-19 |
| NFR3 | task0001, task0002 | TS-13 and the branch diff |
| NFR4 | task0001, task0002 | TS-13 and the branch diff |
| NFR5 | task0001, task0002 | TS-13 |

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
  inherits the mark whatever its category or title, judged before the dedupe
  merge — checked by the Phase R4 matcher (TS-12) and by the decision table
  (TS-7, TS-8, TS-9, TS-17)
- TM-5: one evaluator-only member makes a merge or group need approval — checked
  by the matchers that reject a judgment on the union of the `sources` (TS-12)
  and by the decision table (TS-18, TS-19)
- TM-6: the lifted site follows the lines through the diffs of the round, and a
  mapping that is not unique makes every re-review finding of that file need
  approval — checked by the Phase R4 matcher (TS-12) and by the decision table
  (TS-14, TS-15, TS-16)

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 19 | 19 | 0 | 0 |
| Change scope (branch diff) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-6) | 6 | 6 | 0 | 0 |
