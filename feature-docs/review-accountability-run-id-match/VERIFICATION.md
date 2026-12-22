# Verification Document: review-accountability-run-id-match

## Overview
**Feature**: review-accountability-run-id-match / **SPEC.md**: `feature-docs/review-accountability-run-id-match/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier, one task)

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- New module alone: `python3 -m unittest tests.test_review_accountability_run_id_match`
- Coverage target: not measured; the changed files are Markdown documents, and
  the tests assert on their text

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run A high at line 40; only run B's line 43 dismissal exists | The line 40 site is lifted | Unit |
| TS-2 | Run A high at line 40 and medium at line 43; only run A's line 43 dismissal exists | The line 40 site is lifted | Unit |
| TS-3 | Run A high at line 40; run A's line 40 dismissal exists | Accounted for; nothing is lifted | Unit |
| TS-4 | Runs A and B both report a high at line 40; first only run A's entry exists, then both entries exist | First, run B's site is lifted; then nothing is lifted | Unit |
| TS-5 | Same run and file, null line on both sides; then null on one side and a number on the other | Accounted for; then lifted | Unit |
| TS-6 | The `vulnerability` run reports two advisories in one manifest as composite `file` values with null lines; only one is dismissed | The other advisory is lifted | Unit |
| TS-7 | Run A high at line 40; `findings` holds an entry at line 43 of the same file | Accounted for through `same_site`, as before | Unit |
| TS-8 | The matcher and the table receive the old floor sentence, and a forged `run_id` plus `same_site` sentence | The matcher rejects both; the reproduction row fails on the old sentence and the same-run row fails on both | Unit |
| TS-9 | The contract and agent matchers receive the shipped documents and copies without the per-run rule | The shipped documents pass and the copies fail | Unit |
| TS-10 | The full suite runs after the change | All tests pass, with no new failure compared with base_commit | Unit |

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty) / Static analysis: none

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The floor paragraph states every condition of the dismissal side and no `same_site` for it | New module, floor matcher with its forged copies (TS-8) |
| AC-2 | Reproduction: run A's line 40 site is lifted | New module, decision table (TS-1); the old sentence gives accounted for (TS-8) |
| AC-3 | Same-run variant: the line 40 site is lifted | New module, decision table (TS-2); the forged sentence gives accounted for (TS-8) |
| AC-4 | Legitimate dismissals stay accounted for | New module, decision table (TS-3, TS-4, TS-5, TS-6) |
| AC-5 | The `findings` side, the scope, the lift values and the fully dismissed round stay | New module phrase checks and decision table (TS-7); existing checks in `tests/test_review_phase_llm_led.py` and `tests/test_occurrence_condition_review_phase.py` |
| AC-6 | The step 5 sentence names only the `findings` side; the formula block is unchanged | New module, sentence check and literal comparison (run in TS-10) |
| AC-7 | The contract states per-run recording | New module, contract matcher with forged copies (TS-9); existing contract checks |
| AC-8 | The evaluator agent states the same recording rule | New module, agent matcher with a forged copy (TS-9); existing agent checks |
| AC-9 | No field, user question, gate identifier or batch-only branch is added | Existing checks with their expected values unchanged (TS-10) |
| AC-10 | The full suite passes; the change set has no file under `em-review/` and no plugin manifest or marketplace change | Full suite (TS-10); file list of the branch diff against `workflow.implement.base_commit` |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6, TS-8 |
| FR2 | task0001 | TS-7, TS-10 |
| FR3 | task0001, task0002 | TS-10 |
| FR4 | task0001, task0002 | TS-9 |
| FR5 | task0001, task0002 | TS-9 |
| FR6 | task0001 | TS-1, TS-2, TS-8 |
| FR7 | task0001 | TS-10 |
| NFR1 | task0001 | TS-10 |
| NFR2 | task0001 | TS-10 |
| NFR3 | task0001, task0002 | TS-10 and the branch diff |
| NFR4 | task0001, task0002 | TS-10 |

## Performance / Security Verification (if applicable)
- TM-1: a `dismissed_sites` entry accounts for a critical/high site only with
  the reporting run's `run_id`, `file` and `line` — checked by the floor matcher
  with its forged copies (TS-8) and by the decision table rows in which a
  nearby dismissal of another finding is the only record (TS-1, TS-2)

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 10 | 10 | 0 | 0 |
| Change scope (branch diff) | 1 | 1 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
