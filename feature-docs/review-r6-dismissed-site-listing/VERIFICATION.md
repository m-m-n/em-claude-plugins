# Verification Document: review-r6-dismissed-site-listing

## Overview
**Feature**: review-r6-dismissed-site-listing / **SPEC.md**: `feature-docs/review-r6-dismissed-site-listing/SPEC.md` / **IMPLEMENTATION.md**: none (one task, so no file is shared between tasks)

All commands run from the root of the integration worktree. "base_commit" is
the `base_commit` recorded on the implement step of `workflow.yaml`.

## Build Verification
- Command: none (`build_command` is empty in `workflow.yaml`)

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with base_commit
- Coverage target: not applicable (the change is one sentence of a Markdown
  document and its tests)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run the new Phase R6 check on the real `review-phase.md`, and on the version of the file at base_commit | The real document passes: the sentence that names `dismissed_sites` has all required phrases and no severity value. The base_commit version fails | Unit |
| TS-2 | Forge the real document by bringing back "Each critical/high entry of the round record's `dismissed_sites`" in the Phase R6 sentence | The replacement hits and the check rejects the forged document | Unit |
| TS-3 | Run the tests of the three pins: the Phase R6 section, the whole file, and the file without the L2 line | All three pass with the refreshed values and unchanged constructions | Unit |
| TS-4 | Run `test_forged_phase_r6_with_a_sentence_added` with its replaced forged sentence | The real document is accepted and the forged one is rejected by the Phase R6 pin | Unit |
| TS-5 | List the changed files and the hunks of `review-phase.md` in the diff against base_commit | Only the files and the sentence that NFR1 allows are changed | Inspection |
| TS-6 | Run `python3 -m unittest discover -s tests` from the repository root | The whole suite passes | Regression |

Modules for a focused run of TS-1 to TS-4:
`tests.test_occurrence_condition_review_phase`,
`tests.test_tier_record_schema_v2` and
`tests.test_cyber_policy_refused_routing_em_workflow`.

## Code Quality Verification
- Format: none (`format_command` is empty in `workflow.yaml`)
- Static analysis: none

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Phase R6 renders every `dismissed_sites` entry as one line, without filtering by severity | TS-1; read the sentence and confirm that a record with one medium and one high dismissal selects both from the record alone |
| AC-2 | The new check fails before FR1, passes after it, and rejects the forged document | TS-1, TS-2 |
| AC-3 | The three pins match the changed document and their constructions are unchanged | TS-3; in the test diff, confirm that the digest functions and their inputs are unchanged and that each pin has its comment |
| AC-4 | The two stale sentences are gone and the forged-document test still rejects | TS-4; search `tests/test_occurrence_condition_review_phase.py` for "Phase R6 keeps rendering critical and high dismissals only" and "A medium dismissal is rendered too." and find neither |
| AC-5 | The diff stays within the NFR1 files and the FR1 sentence | TS-5 |
| AC-6 | The suite passes, no test method is removed or renamed, and the NFR2 values are unchanged | TS-6; in the test diff, confirm the method names, the NFR2 values and the imports |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1, TS-2 |
| FR3 | task0001 | TS-3, TS-6 |
| FR4 | task0001 | TS-4 |
| NFR1 | task0001 | TS-5 |
| NFR2 | task0001 | TS-6 |

### Diff Inspection (TS-5)
Files allowed in the diff against base_commit:

- `em-workflow/references/review-phase.md`
- `tests/test_occurrence_condition_review_phase.py`
- `tests/test_tier_record_schema_v2.py`
- `tests/test_cyber_policy_refused_routing_em_workflow.py`
- the workflow records of this feature under
  `feature-docs/review-r6-dismissed-site-listing/` and
  `test-docs/review-r6-dismissed-site-listing/`

The first four must all be changed. `em-workflow/references/review-phase.md`
has one hunk, and it changes the FR1 sentence only.

## Performance / Security Verification (if applicable)
Not applicable. The verdict of THREAT-MODEL.md is `no-applicable-threat`, and
SPEC.md sets no performance requirement.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit | 4 | 4 | 0 | 0 |
| Inspection | 1 | 0 | 0 | 1 |
| Regression | 1 | 1 | 0 | 0 |
