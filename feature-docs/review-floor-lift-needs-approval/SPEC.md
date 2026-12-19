# Feature: review-floor-lift-needs-approval

## Overview

Phase R3b of `em-workflow/references/review-phase.md` marks every finding the accountability floor lifts into findings, and Phase R4 forces a marked finding into the needs-judgment path whatever the value of its `sources`. Interactive mode asks for approval; batch mode skips the finding. The need for approval is judged on each finding before any merge or grouping and carries to the whole result. A finding that an in-loop re-review reports again at the site of a marked finding inherits the mark, also when fixes applied in the same round moved the lines. `em-workflow/references/review-evaluation-contract.md` and `em-workflow/references/batch-mode.md` are brought into agreement with this rule, and a test module detects a regression.

## Objectives

- **BO1:** The suggestion of a finding that the accountability floor of Phase R3b lifted into findings is never applied without approval, whatever the value of its `sources`. In batch mode it is skipped.
- **BO2:** The condition Phase R4 states agrees with the rationale text of Phase R4, with Phase R3b, with `review-evaluation-contract.md` and with `batch-mode.md`, and a test detects a regression.

## User Stories

Not applicable.

## Technical Requirements

### Functional Requirements

- **FR1 - Phase R3b marks a lifted finding:** Phase R3b of `em-workflow/references/review-phase.md` states that the orchestrator marks every finding the accountability floor lifts as floor-lifted.
  - The orchestrator holds the mark, together with the site (file and line) as it was when the finding was lifted, for the round.
  - The held site is the origin of the match in FR5. It is never rewritten during the round, neither by the line mapping of FR5 nor by a merge.
  - The mark is never read from evaluator or reviewer output, is not persisted in the round record, and is not passed to the editor.
  - The `sources` of a lifted finding stay the reporting run's orchestrator-assigned identity.
- **FR2 - The mark and the need for approval survive merging and grouping:** Whether a finding needs approval is judged on each finding before it is merged or grouped: the finding carries the floor-lifted mark, or its own `sources`, as Phase R3b step 6 rebuilt them, is exactly `["claude:evaluator"]`. A finding or group that results from the Phase R3b dedupe merge, or from a Phase R4 collapse of byte-equivalent diffs, merge of compatible prose or `same_site` group, needs approval as a whole when at least one member needs approval, whichever member becomes the representative and whatever the union of the members' `sources` is.
  - The result is treated as marked as a whole when at least one member carries the mark.
  - A merge keeps the held site of every marked member.
  - The need for approval that comes from an evaluator-only member of the Phase R3b dedupe merge is carried into Phase R4; it is not judged again on the merged `sources`.
- **FR3 - Phase R4 approval condition:** Phase R4 states an approval condition separately from the candidate conditions: a finding or group is forced into the needs-judgment path when at least one of the findings it is made of, each judged before merging or grouping (FR2), carries the floor-lifted mark OR has a `sources` that is exactly `["claude:evaluator"]`.
  - The condition overrides the classification by suggestion shape, so a singleton diff that meets it and a group of byte-equivalent diffs with a member that meets it are never auto-applicable.
  - A group that classifies as conflict stays on the conflict path, also when a member carries the mark or has the evaluator as its only source.
  - The Phase R4 text does not list an accountability-floor lift as an example of a finding whose only source is the evaluator.
- **FR4 - Handling of a finding forced into needs-judgment:** For a finding or group the approval condition of FR3 forces into needs-judgment, interactive mode asks through the existing needs-judgment `AskUserQuestion` of Phase R4, and batch mode always skips it and never auto-selects Apply as-is. The batch paragraph of Phase R4 names both halves of the condition (the mark and the `claude:evaluator` source) as the exception to Apply as-is.
  - The exception also covers a merged finding or group in which only one member meets the condition.
- **FR5 - Skip and in-loop re-review:** Phase R4 states that skipping a marked finding or group adds the `stable_id` of every member to `aborted_stable_ids`. It also states that, in the same round, a finding of an in-loop re-review inherits the mark when it is `same_site` with the site of a marked finding, where that site is the site at the time of the lift mapped to the current lines.
  - Mapping: the origin is the held site of FR1. Its line is mapped through every diff applied to that file in the same round since the lift, in the order they were applied, up to the content the re-review read. `same_site` then compares the mapped site with the re-review finding's `file` and `line`.
  - The mapping is unique exactly when each of these diffs leaves the line in place as an unchanged line, that is, no diff removes or replaces it. The mapped line is then the line at the time of the lift plus the lines the diffs added above it minus the lines they removed above it. A site whose file no applied diff touched, and a site whose line is null, map to themselves.
  - In every other case the mapping is not unique, in particular when an applied diff removes or replaces the line.
  - When the mapping of a held site is not unique, every finding of that file that an in-loop re-review of the same round reports from then on inherits the mark, whatever its line, and so needs approval. This is the stated exception to NFR2.
  - Order: inheritance is judged on each re-review finding on its own, before the Phase R3b dedupe merge of the re-review output. FR2 then carries the mark to the merged result.
  - Neither the category nor the title is part of this condition.
  - The match always starts from the site at the time of the lift, never from the site of a finding that inherited the mark. A finding that inherited the mark adds no held site.
- **FR6 - Evaluation contract agrees with Phase R3b:** The Untrusted-Input Handling section of `em-workflow/references/review-evaluation-contract.md` does not say that a finding surfaced by lifted-site promotion is attributed to `claude:evaluator`.
  - It states that a lifted site keeps the identity of the run that reported it and that its text is untrusted, and it defers to `references/review-phase.md` for the approval a lifted finding needs.
  - Injection reports and findings of the Independent Inspection Duty stay attributed to `claude:evaluator`.
- **FR7 - batch-mode.md names the skip exception:** The `review.auto-fix-judgment` row of the Non-packet gates table in `em-workflow/references/batch-mode.md` states that Apply as-is is auto-selected except for a finding that Phase R4 forces into needs-judgment, which is skipped, and points to `references/review-phase.md` Phase R4 for the condition. The row does not copy the condition (neither the mark nor the `claude:evaluator` source).
- **FR8 - Regression test:** A test module under `tests/` checks the texts of FR1 to FR7 with matchers that accept the shipped text and reject the old text and forged copies, and runs a decision table built from the conditions read out of the Phase R3b and Phase R4 text that covers the reproduction steps, the line shift by applied fixes, the mapping that is not unique and the evaluator-only member of a merge or group.
  - The old text is the text of the three documents before this feature.

### Non-Functional Requirements

- **NFR1 - No new gate, user question or record key:** The change adds no gate id, no user question and no round-record key.
  - In `review-phase.md` the occurrence counts pinned by the existing tests stay the same: `gate_id` 0, `AskUserQuestion` 9, the case-insensitive word `question` 19, `batch-only` 1, `Batch mode` 3.
  - The key list of the Phase R5 record example, Phase R6 and the completion gate paragraph do not change.
- **NFR2 - Unmarked findings are unaffected:** The classification and dispatch of a finding or group do not change when none of the findings it is made of, each judged before merging or grouping, carries the mark or has a `sources` that is exactly `["claude:evaluator"]`. A finding whose `sources` is exactly `["claude:evaluator"]` stays forced into needs-judgment, also after it is merged or grouped with a finding of another source.
  - Exception: when the mapping of FR5 is not unique, the in-loop re-review findings of that file in the same round need approval, including findings that are not at the site of the marked finding. Findings of other files are not affected.
- **NFR3 - Existing tests:** Digest pins over the edited text are updated to the edited text with their construction unchanged. No other existing assertion is loosened or removed; in particular the candidate gate passage of Phase R4 keeps the literals `` `severity ∈ {critical, high}` AND `category != spec` `` and `` `sources != ["claude:evaluator"]` ``.
  - The test module of FR8 belongs to this feature. Its matchers and its decision table follow the requirements of this SPEC, and it is not an existing test in the sense of this requirement.
- **NFR4 - Scope:** `em-review` does not change. Besides tests and their records, only `review-phase.md`, `review-evaluation-contract.md` and `batch-mode.md` under `em-workflow/references/` change.
- **NFR5 - Test dependencies:** The test module of FR8 imports only the Python standard library and runs under `python3 -m unittest discover -s tests`.

### Acceptance Criteria

- [ ] **AC-1** (FR1, FR8): A matcher over the Phase R3b text accepts the shipped text and rejects the old text and each forged copy that loses one of:
  - the mark is set by the orchestrator on every lifted finding;
  - the site at the time of the lift is held;
  - the mark is held for the round;
  - it is never read from evaluator or reviewer output;
  - it is not persisted in the round record;
  - it is not passed to the editor;
  - the `sources` stay the reporting run's identity.
- [ ] **AC-2** (FR2, FR8): A matcher accepts the shipped text and rejects each forged copy that loses one of:
  - one marked member marks the whole result, for the dedupe merge, the collapse of byte-equivalent diffs, the merge of compatible prose and the `same_site` group;
  - one member whose own `sources` is exactly `["claude:evaluator"]` makes the whole result need approval, for the same four joins;
  - the evaluator-only source is judged on each finding before merging or grouping, not on the union of the `sources`;
  - a merge keeps the held site of every marked member.
- [ ] **AC-3** (FR3, FR8): A matcher over the Phase R4 text accepts the shipped text and rejects each of the texts listed below. The shipped Phase R4 text does not list an accountability-floor lift among the findings whose only source is the evaluator.
  - the old text;
  - a forged copy whose approval condition names only the `claude:evaluator` source;
  - a forged copy that names only the mark;
  - a forged copy that joins the two with AND;
  - a forged copy that judges the `claude:evaluator` source on the merged or grouped result instead of on each finding;
  - a forged copy that loses the statement that a conflict group with a marked or an evaluator-only member stays on the conflict path.
- [ ] **AC-4** (FR4, FR8): A matcher over the batch paragraph of Phase R4 accepts the shipped text and rejects the old text and a forged copy in which a marked finding is auto-selected as Apply as-is. The shipped text states that both halves of the approval condition are always skipped in batch mode, for a finding and for a group, and the decision table skips a merged finding or group in which only one member meets either half.
- [ ] **AC-5** (FR5, FR8, NFR2): A matcher over the Phase R4 text accepts the shipped text and rejects a forged copy that loses one of:
  - a skip of a marked finding or group adds the `stable_id` of every member to `aborted_stable_ids`;
  - a `same_site` finding of an in-loop re-review of the same round inherits the mark;
  - the match starts from the site at the time of the lift, never from the site of a finding that inherited the mark;
  - that site is mapped to the current lines through the diffs applied to the file in the same round since the lift;
  - the mapping is unique only when no applied diff removes or replaces the line;
  - when the mapping is not unique, the in-loop re-review findings of that file in the same round need approval;
  - inheritance is judged on each finding before the dedupe merge;
  - neither the category nor the title is part of the condition.
- [ ] **AC-6** (FR6, FR8): A matcher over the Untrusted-Input Handling section of `review-evaluation-contract.md` accepts the shipped text and rejects the old sentence that attributes lifted-site promotion to `claude:evaluator`. The shipped section states that a lifted site keeps the reporting run's identity, refers to `references/review-phase.md` for the approval, and still attributes injection reports and Independent Inspection Duty findings to `claude:evaluator`.
- [ ] **AC-7** (FR7, FR8): A matcher over the `review.auto-fix-judgment` row of `batch-mode.md` accepts the shipped row and rejects the old row, a forged row without the skip exception, a forged row without the pointer to Phase R4, and a forged row that copies the condition.
- [ ] **AC-8** (FR2, FR3, FR4, FR5, FR8, NFR2): The decision table (TS-1 to TS-11 and TS-14 to TS-19) gives its expected result with the conditions read from the shipped text. With the old text, TS-1 comes out as auto-applied and TS-2 as Apply as-is, which is the reported behaviour. The reader raises an error on a text that states no approval condition instead of returning a default.
  - A forged copy that loses the line mapping changes the result of TS-14.
  - A forged copy that loses the rule for a mapping that is not unique changes the result of TS-16.
  - A forged copy that judges inheritance after the dedupe merge changes the result of TS-17.
  - A forged copy that judges the evaluator-only source on the merged or grouped result changes the result of TS-18 and TS-19.
- [ ] **AC-9** (NFR1): The occurrence counts of NFR1 in `review-phase.md`, the Phase R5 record example keys, the Phase R6 digest and the completion gate digest equal the values the existing tests pin before this change.
- [ ] **AC-10** (NFR3, NFR4): `python3 -m unittest discover -s tests` passes. The changes to existing tests are limited to the digest pins over edited text and their comments, and no file under `em-review` changes.
- [ ] **AC-11** (NFR5): The test module of FR8 imports only the standard library.

## Implementation Approach

### Architecture

| Component | Change | Requirements |
|---|---|---|
| `em-workflow/references/review-phase.md`, Phase R3b | States the floor-lifted mark with the held site, and that a dedupe merge keeps the mark, the held sites and the need for approval of an evaluator-only member | FR1, FR2 |
| `em-workflow/references/review-phase.md`, Phase R4 | States the approval condition judged on each finding, grouping of members that need approval, batch skip, `aborted_stable_ids`, mark inheritance with the line mapping, and the rule for a mapping that is not unique | FR2, FR3, FR4, FR5 |
| `em-workflow/references/review-evaluation-contract.md`, Untrusted-Input Handling | States the attribution of a lifted site and defers to `references/review-phase.md` for the approval | FR6 |
| `em-workflow/references/batch-mode.md`, Non-packet gates table, `review.auto-fix-judgment` row | Names the skip exception and points to Phase R4 | FR7 |
| `tests/test_review_floor_lift_needs_approval.py` | Document matchers and decision table | FR8, NFR5 |
| Existing tests with digest pins over the edited text | Digest pins and their comments updated | NFR3 |

The design step is skipped: the change edits workflow rule documents and unit tests only; there is no user interface. The existing needs-judgment and conflict prompts of Phase R4 are used as they are.

### Data Flow

```
Phase R3b: accountability floor lifts a finding
  -> orchestrator marks it floor-lifted and holds the mark and the site at the time of the lift (origin)
  -> each finding, before the merge: needs approval when it is marked OR its own sources is exactly ["claude:evaluator"]
  -> dedupe merge: the result is marked / needs approval when any member is / does
Phase R4: collapse / prose merge / same_site grouping: the result is marked / needs approval when any member is / does
  -> conflict group: existing conflict path
  -> needs approval: needs-judgment
       interactive: existing needs-judgment AskUserQuestion
       batch: skip
  -> skip of a marked finding or group: stable_id of every member added to aborted_stable_ids
in-loop re-review of the same round, each finding before the dedupe merge:
  -> map the origin through the diffs applied to the file since the lift
       unique: a finding that is same_site with the mapped site inherits the mark
       not unique: every re-review finding of that file inherits the mark
  -> dedupe merge and Phase R4 as above
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `tests/test_reproduction_review_phase_workflow.py` and `tests/test_reproduction_unverified_not_declined.py`: assert the literal `` `sources != ["claude:evaluator"]` `` in the candidate gate passage of Phase R4.
- `tests/test_occurrence_condition_review_phase.py`: pins the occurrence counts of NFR1, the Phase R5 record example keys, the Phase R6 digest, the completion gate digest and a digest of the text before Phase R5.
- `tests/test_vulnerability_composite_file_rules.py`: pins a digest of the accountability floor paragraph of Phase R3b.
- `tests/test_tier_record_schema_v2.py` and `tests/test_cyber_policy_refused_routing_em_workflow.py`: pin digests over the whole of `review-phase.md`.

**External Dependencies:**
- None. The test module of FR8 imports only the Python standard library (NFR5).

### File Structure

```
em-workflow/references/
├── review-phase.md                              # FR1 to FR5
├── review-evaluation-contract.md                # FR6
└── batch-mode.md                                # FR7
tests/
├── test_review_floor_lift_needs_approval.py     # FR8
└── (existing tests)                             # digest pins over the edited text only (NFR3)
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/review-floor-lift-needs-approval/**`
- `test-docs/review-floor-lift-needs-approval/**`

`feature-docs/review-floor-lift-needs-approval/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/review-floor-lift-needs-approval/**` covers
`test-docs/review-floor-lift-needs-approval/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/review-floor-lift-needs-approval/` directory at all; the declared
`test-docs/review-floor-lift-needs-approval/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1 (AC-3, AC-4, AC-8): A lifted high finding on a changed file with a lone diff suggestion and `sources` equal to the reporting run's identity - interactive mode asks for approval; batch mode skips it. It is not auto-applicable.
- [ ] TS-2 (AC-4, AC-8): A lifted high finding with a prose suggestion and `sources` equal to the reporting run's identity, in batch mode - skipped, not Apply as-is.
- [ ] TS-3 (AC-2, AC-8): A lifted finding merged by the Phase R3b dedupe with an unmarked finding whose text becomes the representative - the result is marked and needs approval.
- [ ] TS-4 (AC-2, AC-8): Two byte-equivalent diffs at one site, one marked and one unmarked, where the unmarked one has the smaller `stable_id` - the collapsed group needs approval and is skipped in batch mode.
- [ ] TS-5 (AC-2, AC-8): Two compatible prose suggestions at one site, one marked and one unmarked, in batch mode - the merged group is skipped.
- [ ] TS-6 (AC-2, AC-3, AC-8): A marked diff and an unmarked non-equivalent diff at one site - the group is a conflict as before, asked interactively and skipped in batch mode.
- [ ] TS-7 (AC-5, AC-8): A marked finding at line 40 is skipped in loop 1. The in-loop re-review reports, under its own run identity, a diff at line 43 of the same file with another title and another category - it inherits the mark, needs approval, and is skipped in batch mode.
- [ ] TS-8 (AC-5, AC-8): The site at the time of the lift is line 40 - a re-review finding at line 43 inherits the mark; a later re-review finding at line 47, within 5 lines of line 43 but not of line 40, does not inherit it.
- [ ] TS-9 (AC-5, AC-8): Skipping a marked group of two members - both `stable_id`s are put into `aborted_stable_ids`.
- [ ] TS-10 (AC-8): An unmarked finding from an ordinary reviewer run - a lone diff is still auto-applicable, and prose is still Apply as-is in batch mode.
- [ ] TS-11 (AC-3, AC-8): An unmarked finding whose `sources` is exactly `["claude:evaluator"]` with a lone diff - still forced into needs-judgment and skipped in batch mode.
- [ ] TS-12 (AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7): The document matchers of AC-1 to AC-7 run on the shipped texts, the old texts and the forged copies - the shipped texts are accepted, and the old texts and the forged copies are rejected. Every forged copy is produced by a replacement that fails when it changes nothing.
- [ ] TS-13 (AC-9, AC-10, AC-11): The full test suite runs with the updated digest pins - it passes.
- [ ] TS-14 (AC-5, AC-8): A finding is lifted at line 40 and skipped in loop 1. Another fix applied in loop 1 inserts 6 lines above line 40 of the same file. The in-loop re-review reports, under its own run identity, a diff at line 46 with another title and another category, and in a second case a diff at line 40 - the site maps to line 46. The finding at line 46 inherits the mark, is asked in interactive mode and skipped in batch mode. The finding at line 40, which is more than 5 lines from line 46, does not inherit it and a lone diff there is still auto-applicable.
- [ ] TS-15 (AC-5, AC-8): A finding is lifted at line 40. A fix applied in loop 1 inserts 6 lines above it and a fix applied in loop 2 inserts 4 more lines above it. The re-review after loop 2 reports a diff at line 50 - the site at the time of the lift maps through both diffs, in order, to line 50; the finding inherits the mark, is asked in interactive mode and skipped in batch mode.
- [ ] TS-16 (AC-5, AC-8): A finding is lifted at line 40. Another fix applied in loop 1 replaces line 40, so the mapping is not unique. The in-loop re-review reports lone diffs at lines 12 and 90 of the same file and a lone diff in another file - both findings of the same file need approval: asked in interactive mode, skipped in batch mode. The finding of the other file is still auto-applicable.
- [ ] TS-17 (AC-2, AC-5, AC-8): The site of a marked finding maps to line 40. The in-loop re-review reports two findings of the same category, one at line 44 and one at line 48. The Phase R3b dedupe merges them and the finding at line 48 becomes the representative - the finding at line 44 inherits the mark before the merge, so the merged finding is marked although line 48 is not `same_site` with line 40. It is asked in interactive mode and skipped in batch mode.
- [ ] TS-18 (AC-2, AC-3, AC-4, AC-8): In batch mode, an unmarked prose finding whose own `sources` is exactly `["claude:evaluator"]` and a compatible prose finding of a reviewer run at the same site: in one case both have the same category and are merged by the Phase R3b dedupe, in the other case they have different categories and are merged in Phase R4 - the result is skipped in both cases, not Apply as-is, although the union of the `sources` is no longer exactly `["claude:evaluator"]`.
- [ ] TS-19 (AC-2, AC-3, AC-8): An unmarked diff finding whose own `sources` is exactly `["claude:evaluator"]` and a diff of a reviewer run at the same site, of different categories: in one case the diffs are byte-equivalent, in the other case they are not - the byte-equivalent group is asked in interactive mode and skipped in batch mode, never auto-applied. The non-equivalent group stays on the conflict path: asked as a conflict in interactive mode, skipped as a conflict in batch mode.

### Integration Tests

Not applicable.

### E2E Tests

Not applicable.

### Edge Cases

- A marked security finding that reproduction verification judges reproduced stays a target and still needs approval; the verification outcome does not clear the mark.
- A vulnerability finding is already never auto-applicable; in batch mode a marked one is skipped instead of Apply as-is.
- A skipped marked finding keeps counting in the residual critical/high count under the existing rules.
- The evaluator-failure degradation is not a lift; its findings carry no mark.
- `same_site` covers 5 lines, so an unrelated nearby fix grouped with a marked finding is skipped in batch mode too (accepted cost).
- When the user approves the fix of a marked finding and that fix replaces the line of the lift, the mapping is not unique, and the rule of FR5 for that file applies to the later in-loop re-reviews of the round.
- A merged marked finding can hold more than one site. Each held site is mapped and matched on its own; one match, or one mapping that is not unique, is enough.
- A marked finding whose line is null keeps the null line, so only a re-review finding of the same file with a null line is `same_site` with it.

### Performance Tests

Not applicable.

## Security Considerations

- **Authorization:** The suggestion of a lifted finding is never applied without approval (BO1, FR3, FR4), also when an in-loop re-review reports it again at shifted lines (FR5). An evaluator-only finding does not leave the approval condition by being merged or grouped with a finding of another source (FR2, FR3).
- **Input Validation:** The mark is never read from evaluator or reviewer output (FR1). The text of a lifted site is untrusted (FR6).
- **Authentication, Data Protection, XSS Prevention, SQL Injection Prevention, CSRF Protection:** Not applicable.

## Error Handling

### Error Codes

Not applicable.

### Error Flow

- The decision-table reader of the test module raises an error on a text that states no approval condition instead of returning a default (AC-8).
- The replacement that produces a forged copy fails when it changes nothing (TS-12).

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] FR1 to FR8 and NFR1 to NFR5 are satisfied.
- [ ] AC-1 to AC-11 are met.
- [ ] TS-1 to TS-19 pass.

## Assumptions

- **A1:** The mark lasts for one round only; a later round that reports or lifts the site again is judged on its own.
  - Basis: The settled answer holds the mark for the round and does not persist it.
  - Impact: low. Reversible: yes.
- **A3:** The literal `` `sources != ["claude:evaluator"]` `` stays in the candidate gate passage of Phase R4.
  - Basis: `tests/test_reproduction_review_phase_workflow.py` and `tests/test_reproduction_unverified_not_declined.py` assert it.
  - Impact: low. Reversible: yes.
- **A4:** The findings that need approval because a mapping is not unique are treated as marked, so the approval condition keeps its two halves and the batch paragraph needs no third case.
  - Basis: The settled answer says that these findings need approval and names no separate ground for it.
  - Impact: low. Reversible: yes.
- **A5:** Mark inheritance in an in-loop re-review applies to the sites of marked findings only. An unmarked finding whose only source is the evaluator has no held site, and nothing inherits from it.
  - Basis: The settled answers state inheritance for the site at the time of the lift only.
  - Impact: low. Reversible: yes.
- **A6:** The rule that a skip adds the `stable_id` of every member to `aborted_stable_ids` is stated for a marked finding or group. A skipped result that needs approval only because of an evaluator-only member follows the existing skip handling of Phase R4.
  - Basis: The settled answer names marked findings only.
  - Impact: low. Reversible: yes.
- **A7:** A merge keeps the held site of every marked member, and a held site with a null line maps to itself.
  - Basis: The current Phase R3b text already states the first part; a null line has no line number that an applied diff could move.
  - Impact: low. Reversible: yes.
- **A8:** In TS-7, TS-8 and TS-17 no applied diff shifts or replaces the line of the held site.
  - Basis: TS-7 and TS-8 keep their text, and their line numbers are compared without a shift.
  - Impact: low. Reversible: yes.

## Open Questions

None. No requirement has `status: tbd`.

## Implementation Phases (if applicable)

Not applicable.

## References

- Review phase: `em-workflow/references/review-phase.md`
- Review evaluation contract: `em-workflow/references/review-evaluation-contract.md`
- Batch mode: `em-workflow/references/batch-mode.md`
