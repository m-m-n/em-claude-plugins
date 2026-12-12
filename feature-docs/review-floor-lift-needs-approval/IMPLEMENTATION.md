# Implementation Plan: review-floor-lift-needs-approval

## Overview

A finding that the accountability floor lifted is never applied without
approval. task0001 (merged) stated the floor-lifted mark and the approval
condition. task0002 brings that text to the revised SPEC: the need for approval
is judged on each finding before any merge or grouping, and the site at the time
of the lift is followed when fixes of the same round move or replace the lines.

## Technology Stack

- **Documents**: Markdown rule documents under `em-workflow/references/`
- **Tests**: Python standard library only, run by the project's test command
- **New dependencies**: none, so there is no license to record

## Shared Components

Both tasks declare these files. The contracts hold for task0002 and for every
later task of this feature.

| Component | Responsibility | Contract | Used by tasks |
|-----------|----------------|----------|---------------|
| `em-workflow/references/review-phase.md`, accountability floor paragraph of Phase R3b | States the mark, the held site and what the dedupe merge carries | One paragraph. The text up to its last old sentence stays byte-identical; everything this feature states follows that sentence | task0001, task0002 |
| `em-workflow/references/review-phase.md`, Phase R4, from `Candidate gate per loop:` to `Classification (mechanical only` | States the candidate conditions, the approval condition, the joins, the skip and the in-loop re-review | Every statement on approval and on the inheritance of the mark stands here, not in the loop termination paragraph | task0001, task0002 |
| `em-workflow/references/review-phase.md`, Phase R4, batch paragraph | States what batch mode selects and skips | Names both halves of the approval condition as the exception to Apply as-is | task0001, task0002 |
| `tests/test_review_floor_lift_needs_approval.py` | Matchers, condition reader, decision procedure, decision table | Every check takes a document text as input. The old text is rebuilt from literals by replacing exactly the three regions above | task0001, task0002 |
| The digest pins in `tests/test_cyber_policy_refused_routing_em_workflow.py`, `tests/test_occurrence_condition_review_phase.py`, `tests/test_tier_record_schema_v2.py` and `tests/test_vulnerability_composite_file_rules.py` | Pin the edited text | Recomputed from the final text with the construction each check already uses; only the digest value and its comment change | task0001, task0002 |

## Cross-task Design Decisions

### D1. Old text and replaced text are two different things

- **Old text** is the text of the three documents before this feature (SPEC
  FR8). Its literals in the test module do not change, and the matchers reject
  it.
- **Replaced text** is what task0001 wrote and the revised SPEC no longer
  allows. It leaves the document in the same edit that adds the new statements,
  and it is never kept next to them. A matcher rejects a copy in which such a
  sentence is put back. It is a forged copy, not an old text, and no test calls
  it one.

| Text of task0001 | Treatment |
|------------------|-----------|
| The approval condition judged on the `sources` of the finding or group as a whole | Replaced: judged on each finding before merging or grouping |
| "No mark and `sources` not evaluator-only" judged on the finding or group as a whole | Replaced: judged on each finding it is made of |
| "Never auto-applicable" stated for marked findings only | Replaced: stated for every finding that meets the condition, and for a group with such a member |
| The conflict path stated for a marked group only | Replaced: stated for a group with a marked or an evaluator-only member |
| Re-review findings compared with the site as it was at the lift, without a mapping | Replaced: compared with that site mapped to the current lines |
| The skip that adds the `stable_id` of every member, without saying who the members of a merged finding are | Kept and completed: every finding that the Phase R3b dedupe merged into it is a member |
| The statements on who marks, the held site, the duration, the origin, the record, the editor and the `sources`; the mark passing through the four joins; the held sites of a merge; category and title | Kept |
| `em-workflow/references/review-evaluation-contract.md` and `em-workflow/references/batch-mode.md` | Kept: both already state what FR6 and FR7 ask, and no further task edits them |

### D2. Recorded test IDs stay resolvable

`tests/test_tests_yaml_id_resolution.py` resolves every test ID that a record
under `test-docs/` names. The record of task0001 names classes and methods of
`tests/test_review_floor_lift_needs_approval.py`. None of them is renamed or
removed. A method whose expected content changes keeps its name and stays true to
it; new behaviour gets new methods.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A new statement stands outside the three regions, so the rebuilt old text still holds it | Medium | The old-text checks lose their meaning | The region contracts above |
| A digest is recomputed before the text is final | Medium | Digest checks fail | The digests are the last edit |
| The new text changes an occurrence count that existing tests pin | Medium | Existing checks fail | The counts of SPEC NFR1 are checked by the test module on the shipped text |

## Open Questions

None.
