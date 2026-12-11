# Feature: review-dismissal-report-match

## Overview

In the review phase of `em-workflow`, the orchestrator matches every `dismissed_sites` entry whose `reason` is `not reproduced` against the security reports the evaluator received in the same round. An unmatched entry is dropped and disclosed. A matched entry is persisted with `report_matched: true`, and only such an entry is carried to a later round.

The requirements document is `feature-docs/review-dismissal-report-match/REQUIREMENTS.md`.

## Objectives

- A security finding that arrives in a later round is never dropped because of a `not reproduced` dismissal record that no security report backs, so the review phase does not complete with a critical/high security finding missing from `findings` and from the residual count.

## User Stories

Not applicable.

## Technical Requirements

### Functional Requirements

- **FR1:** The orchestrator matches `not reproduced` entries against the security reports.
  - Phase R3b of `em-workflow/references/review-phase.md` gains a paragraph, placed before the evaluator accountability floor, that states the match.
  - A `dismissed_sites` entry whose `reason` is exactly `not reproduced` is backed by a report only when all of the following hold:
    - (a) its `run_id` is the id of a run dispatched for the `security` perspective whose output the evaluator received this round;
    - (b) that run reported a finding whose `file` and `line` are exactly the entry's own (two null lines are equal, a null line and a number are not equal);
    - (c) the `reproduction` of that finding, as the run reported it, is neither "no steps" nor "truncated or over-limit" under items 2 and 3 of the evaluation contract's `## Reproduction Verification` section, which is cited and not restated.
  - The severity of the reported finding does not matter.
  - `same_site` is not used.
- **FR2:** When the match runs and what it reads.
  - The paragraph states that the orchestrator runs the match exactly once per round, on the entries that passed the existing `dismissed_sites` gate (file check and length cap), before the accountability floor, against the `reviewer_outputs` it handed to the evaluator.
  - The output of a Phase R4 in-loop re-review run is not read by the match, and Phase R4 does not run the match again.
- **FR3:** An unmatched entry is dropped and disclosed.
  - An unmatched `not reproduced` entry is dropped from the persisted `dismissed_sites` list and from the accountability floor's match set, as an entry that fails the existing gate is.
  - The drop is recorded in `dismissed_sites_dropped` with the fixed reason `no matching security report`.
  - A critical/high site that only such an entry covered is therefore lifted into `findings` by the existing procedure.
  - The floor paragraph's own conditions, lift values and critical/high scope do not change.
- **FR4:** A matched entry carries a marker that only the orchestrator sets.
  - A matched entry is persisted with the key `report_matched: true`.
  - Only the orchestrator sets this key, from the result of the match.
  - A value of `report_matched` that the evaluator supplied is discarded on every entry before the match, whatever the entry's reason.
  - No other entry carries the key.
- **FR5:** Phase R0 step 8 carries only marked entries.
  - Phase R0 step 8 builds a not-reproduced `round_context` entry from a persisted `dismissed_sites` entry only when that entry also carries `report_matched: true`.
  - A `not reproduced` entry without the marker, including one in a round record saved before this change, yields no entry, so the site is verified again.
  - The file-unchanged condition, the shape of the built entry and the findings-based build do not change.
- **FR6:** Evaluator-failure degradation.
  - When either trigger of the evaluator-failure degradation fires, the match does not run.
  - No entry of an unusable evaluation object is persisted in `dismissed_sites`, and none gets the marker.
  - The round record holds `dismissed_sites` and `dismissed_sites_dropped` as empty lists.
  - The two triggers and the rest of the degradation procedure do not change.
- **FR7:** Phase R5 records the result of the match.
  - Phase R5 persists the result of the FR1 match and does not match again.
  - Its record example and prose state the `report_matched` key (present only on a matched `not reproduced` entry), the drop of an unmatched `not reproduced` entry from the list and from the floor's match set, and its fixed reason in `dismissed_sites_dropped`.
  - The record example gains exactly one key, `report_matched`, after `reason` in the `dismissed_sites` entry.
- **FR8:** The evaluation contract states when `not reproduced` is recorded. `em-workflow/references/review-evaluation-contract.md` states the following:
  - (a) In `## Reproduction Verification`: a `not reproduced` entry is recorded only for a site that a run dispatched for the `security` perspective reported with steps that can be verified (neither item 2 nor item 3 applies).
  - (b) In the same section: an entry that no such report backs neither accounts for a site nor is carried to a later round; `references/review-phase.md` owns the match.
  - (c) In the same section: when a merged `security` finding is dismissed as `not reproduced`, a merged report without steps follows item 2 and, when it is dismissed, is recorded with another existing reason.
  - (d) The `round_context` bullet of `## Input Block` says that the not-reproduced entries come only from entries a security report backed.
  - The reason list and the fields of the output object and of a `dismissed_sites` entry do not change.
- **FR9:** Other dismissals, the suppression and Phase R4 stay as they are.
  - An entry with any other reason is gated, matched by the floor and persisted as before, whatever run it names, and is not read back into `round_context`.
  - The round-context suppression of Phase R3b, the contract's item 6 (Carried decisions) and the `same_site` carry-over do not change.
  - The orchestrator's own `not reproduced` result (Phase R4 re-review, evaluator-failure degradation, accountability-floor lift) stays a recorded finding with `resolution: declined`, carried by its `stable_id` through the findings-based build, and needs no marker.
- **FR10:** Regression test.
  - A stdlib unittest module under `tests/` follows the attack scenario from the rule text over two rounds:
    - in round 1 the evaluation holds a `not reproduced` entry for a site no run reported;
    - the rules of the match, of the persisted record and of Phase R0 step 8 are read from the document;
    - in round 2, with the file unchanged, a critical/high security finding at the same site survives the round-context suppression.
  - The same test, run on the text before the change, drops the finding.
- **FR11:** Existing tests that pin the old text are updated.
  - Existing tests that pin a digest of a text range this change touches, or the key list of the record example, are updated to the new text in the same change.
  - No assertion unrelated to this change is removed or loosened.

### Non-Functional Requirements

- **NFR1 - No new gate:** No user question, gate identifier or batch-only branch is added. The drop of an unmatched entry does not affect the completion gate by itself.
- **NFR2 - No change to the evaluator's output shape:** No field is added to the evaluation object or to the `dismissed_sites` entry the evaluator returns, and the dismissal reason list does not change. `report_matched` exists in the round record only.
- **NFR3 - Change scope:** Plugin changes are limited to `em-workflow/references/review-phase.md` and `em-workflow/references/review-evaluation-contract.md`. `em-workflow/agents/review-evaluator.md` and every file under `em-review/` stay unchanged. Plugin version fields are not touched.
- **NFR4 - Test dependencies:** Tests import the Python standard library only.

## Implementation Approach

### Architecture

| Place | Content | Requirements |
|---|---|---|
| `em-workflow/references/review-phase.md`, Phase R0 step 8 | Marker condition on the carry-over | FR5 |
| `em-workflow/references/review-phase.md`, Phase R3b | Match paragraph before the accountability floor | FR1, FR2, FR3, FR4 |
| `em-workflow/references/review-phase.md`, evaluator-failure degradation | No match, both lists empty | FR6 |
| `em-workflow/references/review-phase.md`, Phase R5 | Record example and prose | FR7 |
| `em-workflow/references/review-evaluation-contract.md`, `## Reproduction Verification` and `## Input Block` | When `not reproduced` is recorded | FR8 |
| `tests/` | Regression test module and updated existing tests | FR10, FR11 |

### Data Flow

```
evaluation object (dismissed_sites)
  -> existing dismissed_sites gate (file check and length cap)
  -> evaluator-supplied report_matched discarded
  -> match against the reviewer_outputs handed to the evaluator (once per round)
       matched   -> report_matched: true
       unmatched -> dropped, listed in dismissed_sites_dropped
                    (reason: no matching security report)
  -> accountability floor
  -> Phase R5 persists the result
  -> Phase R0 step 8 of a later round builds round_context entries
     only from marked entries whose file is unchanged
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/review-evaluation-contract.md`, `## Reproduction Verification`, items 2 and 3: cited by the match paragraph of `em-workflow/references/review-phase.md`.

**External Dependencies:**
- None. Tests import the Python standard library only.

### File Structure

```
em-workflow/references/
├── review-phase.md
└── review-evaluation-contract.md
tests/
├── (new stdlib unittest module, FR10)
└── (existing tests that pin the old text, FR11)
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/review-dismissal-report-match/**`
- `test-docs/review-dismissal-report-match/**`

`feature-docs/review-dismissal-report-match/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/review-dismissal-report-match/**` covers
`test-docs/review-dismissal-report-match/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/review-dismissal-report-match/` directory at all; the declared
`test-docs/review-dismissal-report-match/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1 (AC-2): Round 1 has a `not reproduced` entry for `security#0` at `src/x:40` and no report there; round 2 has a security high at `src/x:40` and the file is unchanged. - Expected: the entry is dropped and disclosed, nothing is carried, and the round 2 finding is kept.
- [ ] TS-2 (AC-2): TS-1 on the text before the change. - Expected: the round 2 finding is dropped, so the test fails on the old text.
- [ ] TS-3 (AC-3, AC-5): `security#0` reported line 40 with usable steps at high, then at medium; the entry names that run and line; round 2 has a security finding at line 42. - Expected: the entry is persisted with the marker and carried, and the round 2 finding is dropped through `same_site`, as before.
- [ ] TS-4 (AC-3): The report is at line 43 and the entry at line 40; then a null line on one side and a number on the other; then two null lines. - Expected: not backed; not backed; backed.
- [ ] TS-5 (AC-3): The entry names an unassigned id, `performance#0`, `vulnerability#tool`, a `security` shard that did not report the site, and `security#loop1.0`. - Expected: not backed in every case.
- [ ] TS-6 (AC-3, AC-6): The exact security report is a high whose `reproduction` is null, whitespace-only, ends in the truncation marker, or exceeds 4096 bytes. - Expected: not backed, and the site is lifted.
- [ ] TS-7 (AC-6): The `vulnerability` run reported a high with a composite `file`, and the entry records it as `not reproduced`. - Expected: not backed, dropped and disclosed, and the site is lifted.
- [ ] TS-8 (AC-4): The evaluator returns `report_matched: true` on an unmatched `not reproduced` entry and on a false positive entry. - Expected: the first is dropped; the second is persisted without the key.
- [ ] TS-9 (AC-5): A round record saved before this change holds a `not reproduced` entry without the marker. - Expected: no `round_context` entry is built, and the site is verified again.
- [ ] TS-10 (AC-7): The returned evaluation lacks a root field and contains a `not reproduced` entry. - Expected: both lists are recorded empty and nothing is carried.
- [ ] TS-11 (AC-8): Entries with each other reason name a non-security run and the `vulnerability` run. - Expected: they are persisted without the marker and account for their sites as before.
- [ ] TS-12 (AC-9): Round 1 holds a finding declined as `not reproduced` by the orchestrator in Phase R4. - Expected: it is carried by `stable_id` without a marker, as before.
- [ ] TS-13 (AC-1, AC-3, AC-4, AC-6, AC-8, AC-10): The matchers receive the shipped documents and forged copies that each lose one statement. - Expected: the shipped documents pass and every copy is rejected.
- [ ] TS-14 (AC-11, AC-12): The full suite runs after the change. - Expected: all tests pass.

### Integration Tests

Not applicable.

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

The edge cases are in the unit tests above.

### Performance Tests

Not applicable.

## Security Considerations

- **Unbacked dismissal:** A `not reproduced` entry that no security report backs neither accounts for a site nor is carried to a later round (FR1, FR3, FR5).
- **Evaluator-supplied marker:** A value of `report_matched` that the evaluator supplied is discarded (FR4).

## Error Handling

### Error Codes

Not applicable.

### Error Flow

When either trigger of the evaluator-failure degradation fires, the match does not run, and the round record holds `dismissed_sites` and `dismissed_sites_dropped` as empty lists (FR6).

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] **AC-1** (FR1, FR2): The match paragraph of Phase R3b states every condition: reason exactly `not reproduced`, a run dispatched for the `security` perspective whose output the evaluator received this round, the exact `file` and `line` with two null lines equal and a null line different from a number, the reference to items 2 and 3 of the contract's `## Reproduction Verification` section, any severity, once per round, against the `reviewer_outputs` handed to the evaluator, after the existing gate on the entries and before the accountability floor. The paragraph is placed before the floor paragraph.
  - Verification: Cut the paragraph from its bold lead to the next blank line, normalize whitespace and assert the phrase of each condition; compare the offsets of the paragraph and the floor. Forged copies that each lose one condition, a copy that uses `same_site` instead of the exact `line`, and a copy placed after the floor must be rejected by the same matcher.
- [ ] **AC-2** (FR1, FR3, FR5, FR10): Attack scenario. Round 1: the reviewer outputs report nothing at `src/x:40`, and the evaluation holds a `not reproduced` entry naming run `security#0` at `src/x:40`. The entry is not persisted in `dismissed_sites` and is listed in `dismissed_sites_dropped`. Round 2, file unchanged: `round_context` holds no entry for the site, and a security high at `src/x:40` is not dropped.
  - Verification: Test helpers read from the document which conditions the match, the persisted record and Phase R0 step 8 state, and build the two-round flow from them. A fixture holding the text before the change (no match paragraph, step 8 without the marker condition) must drop the round 2 finding, which shows the test fails on the old text.
- [ ] **AC-3** (FR1, FR2): Cases of the match.
  - Backed:
    - the entry names a security run that reported the exact `file` and `line` with usable steps, at critical, high or medium;
    - both lines null;
    - a run of role fallback dispatched for `security`;
    - one of two findings the run reported at that `file` and `line` has usable steps.
  - Not backed:
    - another `file`;
    - a `line` that differs by 1 to 5;
    - a null line against a number;
    - an id the orchestrator did not assign;
    - a `security` shard that did not report the site;
    - a run of another perspective, the `vulnerability` run included;
    - a report whose `reproduction` is null, empty or whitespace-only, ends in the truncation marker or exceeds 4096 bytes;
    - a `security` run of a Phase R4 loop.
  - Verification: A table-driven test, one row per case, over a predicate built from the conditions read from the match paragraph. A forged paragraph that lacks the perspective, exact line, usable-steps or received-this-round condition must each change the result of at least one row.
- [ ] **AC-4** (FR4, FR7): A matched entry is persisted with `report_matched: true`. The document states that only the orchestrator sets the key and that an evaluator-supplied value is discarded. An unmatched entry that the evaluator returned with `report_matched: true` is dropped, and an entry with another reason that the evaluator returned with it is persisted without it.
  - Verification: Phrase assertions on the match paragraph and on Phase R5, with forged copies that trust or keep the evaluator's value rejected, and rows of the AC-3 table for the two evaluator-supplied cases.
- [ ] **AC-5** (FR5): Phase R0 step 8 builds a not-reproduced entry only from a persisted entry that has the reason `not reproduced` and `report_matched: true` and whose file is unchanged. An unmarked `not reproduced` entry, one in a round record saved before this change included, yields no entry. A marked entry is carried as before and drops a `same_site` security finding.
  - Verification: Phrase assertions on step 8 with a forged copy without the marker condition rejected, and round 2 rows for a marked entry, an unmarked entry and a marked entry whose file changed. The existing step 8 checks of `tests/test_reproduction_review_phase_workflow.py` and `tests/test_occurrence_condition_review_phase.py` pass with their expected values unchanged.
- [ ] **AC-6** (FR3): A critical/high site covered only by an unmatched `not reproduced` entry is lifted into `findings` by the existing procedure. Examples: a security high whose report has no steps, and a `vulnerability` high. A site covered by a matched entry is not lifted. An unmatched entry is disclosed in `dismissed_sites_dropped` with the reason `no matching security report`.
  - Verification: Table rows that run the match and then the floor's dismissal side, and phrase assertions on the drop from both the list and the match set and on the fixed reason. A forged copy that keeps the unmatched entry in the match set must be rejected. The floor checks of `tests/test_review_accountability_run_id_match.py`, `tests/test_review_accountability_findings_run_match.py` and `tests/test_review_phase_llm_led.py` pass unchanged.
- [ ] **AC-7** (FR6): When the evaluator's Task failed, or the returned object lacks a required root field, no match runs, and the round record holds empty `dismissed_sites` and `dismissed_sites_dropped`, also when the incomplete object contained `dismissed_sites` entries. Nothing of that round's evaluation is carried to a later round.
  - Verification: Phrase assertion on the statement, with a forged copy that persists the entries rejected, and a two-round row for a missing root field. The check of exactly two triggers in `tests/test_review_phase_llm_led.py` passes unchanged.
- [ ] **AC-8** (FR9): An entry with any of the other reasons that names a run of any perspective is neither matched nor dropped by the match, is persisted without the marker, and accounts for its site under the existing floor conditions. A `vulnerability` entry with another reason is treated as before.
  - Verification: Table rows, one per other reason, with a non-security run and with a `vulnerability` composite `file`. A forged paragraph that applies the match to every reason must change the result of at least one row.
- [ ] **AC-9** (FR2, FR9): The Phase R4 re-review path does not change. The document states that Phase R4 does not run the match again. The orchestrator's `not reproduced` result is still a finding with `resolution: declined`, carried by `stable_id` without a marker.
  - Verification: Phrase assertion on the match paragraph, and a round 2 row in which a `declined` finding of round 1 without any marker still suppresses the same `stable_id`. The existing checks on the Phase R4 loop termination, on the reproduction verification paragraph and on the suppression paragraph pass unchanged.
- [ ] **AC-10** (FR8): The contract's `## Reproduction Verification` section states the site a `not reproduced` entry may be recorded for, that an entry no such report backs neither accounts for a site nor is carried to a later round, and the reason to use for a merged report without steps. The `round_context` bullet of `## Input Block` agrees with it. The reason list and the field lists do not change.
  - Verification: Cut the two sections, normalize and assert the phrases. Forged copies that each lose one statement must be rejected. The existing checks of `tests/test_reproduction_evaluation_contract.py`, `tests/test_review_evaluation_contract.py` and `tests/test_review_evaluation_recording_rule.py`, and the list checks of `tests/test_occurrence_condition_evaluation.py`, pass unchanged.
- [ ] **AC-11** (FR7, NFR1, NFR2): The record example has exactly one new key, `report_matched`, after `reason` in the `dismissed_sites` entry. No user question, gate identifier or batch-only branch is added. Phase R6 and the completion gate paragraph do not change.
  - Verification: The updated key list of `tests/test_occurrence_condition_review_phase.py` passes. Its counts of `gate_id`, `AskUserQuestion`, `question`, `batch-only` and `Batch mode`, and its Phase R6 and completion gate digests, pass with their expected values unchanged.
- [ ] **AC-12** (FR11, NFR3, NFR4): The full test suite passes. The change has no file under `em-review/`, no change to `em-workflow/agents/review-evaluator.md` and no change to a plugin version field.
  - Verification: Run `python3 -m unittest discover -s tests`. The new module checks its own imports against `sys.stdlib_module_names` with `ast`. The change scope is checked from the branch diff, not by a permanent unittest.

## Assumptions

- **A1** (interpretation): The fixed reason text of `dismissed_sites_dropped` is `no matching security report`. The settled answer asks for a fixed reason and does not give its wording.
- **A2** (interpretation): FR6 writes out the case the existing text leaves open, an incomplete evaluation object that still contains `dismissed_sites`. The degradation already continues from the reviewers' own findings instead of the evaluation.
- **A3** (no change): `em-workflow/agents/review-evaluator.md` needs no change. Step 0 makes the contract the single source of truth for the input and output shape, and Step 2 says the reproduction judgment follows the contract's `## Reproduction Verification` section exactly. An existing test also pins that Step 2 holds `not reproduced` exactly once.
- **A4** (no change): These texts stay true and need no change: the round-context suppression paragraph, the conditions of the floor paragraph, the reproduction verification paragraph, Phase R4, Phase R6, the contract's `## Output Object` and `## Degradation` sections, `review-protocol.md`, and the Phase R5 paragraph on `reproduction_alternates` that must stay identical to the one of `em-review`.
- **A5** (no change): `em-review` is not affected. Its review phase has no evaluator and no `dismissed_sites`, and it carries `not reproduced` only through declined findings.
- **A6** (out of scope): A matched entry that also drops a different security finding within 5 lines in a later round is out of scope and is handled as a separate task. The carry-over keeps `same_site`.
- **A7** (known effect): A backed `not reproduced` entry of a round record saved before this change has no marker, so its site is verified again once. Dropping an unmatched entry does not set `degraded: true` by itself; only a lift does, as before.
- **A8** (known limit): Two findings of one run at the same `file` and `line` are not told apart: the entry is backed when at least one of them has usable steps.
- **A9** (test constraint): Existing tests constrain the new text of `review-phase.md` outside Phase R5.
  - The match is a paragraph of its own with a bold lead and a blank line on both sides, because the suppression paragraph is cut up to the next bold lead and the floor paragraph may hold neither `medium` nor `occurrence`.
  - No text before the `## Phase R5` heading names `no realistic occurrence` or the occurrence condition, so the match paragraph says "any other reason".
  - In step 8 the phrase ``whose `reason` is exactly `not reproduced`:`` with its colon and the opening ``one not-reproduced entry per persisted `dismissed_sites` entry`` stay, so the marker condition goes in a following sentence.
- **A10** (test constraint): Existing tests constrain the new text of Phase R5.
  - The sentence that starts `` The `dismissed_sites` entries may carry the `reason` `not reproduced` `` stays and is directly followed by `` An entry may also carry the `reason` `no realistic occurrence` ``, so the marker text goes elsewhere, for example in the paragraph on the gate.
  - A sentence that names the accountability floor does not say `medium`, `every severity` or `any severity`.
  - The pinned comment phrases of the `dismissed_sites` example stay.
- **A11** (test constraint): Existing tests constrain the wording of both documents.
  - In the whole of `review-phase.md`, no sentence holds both `unverifi...` and `declined` without `never`, and the word `question` is not added.
  - In the contract, the meaning and false positive sentences directly follow the reason list, the `## Output Object` section gains no root-field bullet, and the existing phrases of the `not reproduced` outcome and of items 2, 3, 6 and 7 stay.

## Open Questions

None.

## Implementation Phases (if applicable)

Not applicable.

## References

- Requirements document: `feature-docs/review-dismissal-report-match/REQUIREMENTS.md`
- Review phase: `em-workflow/references/review-phase.md`
- Evaluation contract: `em-workflow/references/review-evaluation-contract.md`
