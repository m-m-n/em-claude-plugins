# Feature: review-accountability-findings-run-match

## Overview

The `findings` side of the evaluator accountability floor (Phase R3b of `em-workflow/references/review-phase.md`) matches the run that reported a critical/high site and the severity of the entry, in addition to `same_site`. The evaluation contract and the evaluator agent state the matching recording rule. Requirements document: `feature-docs/review-accountability-findings-run-match/REQUIREMENTS.md`.

## Objectives

- A critical/high finding whose record the evaluator omitted is restored to `findings` even when another finding remains nearby in the same file in the evaluation's `findings`, so the review phase does not complete with that finding missing.

## User Stories

Not applicable.

## Technical Requirements

### Functional Requirements

- **FR1: Findings side of the accountability floor matches the reporting run and the severity.** In Phase R3b of `em-workflow/references/review-phase.md`, the evaluator accountability floor states that an entry of the evaluation's `findings` accounts for a critical/high site a run reported only when all of the following hold:
  - (a) the entry is `same_site` with the site (the predicate step 5 defines, never a bucketed site reduction);
  - (b) the entry's `sources` name the run that reported the site;
  - (c) the entry's severity is critical or high.

  When that run reported more than one critical/high site (distinct `file` and `line` pairs) that is `same_site` with the entry, the entry accounts only for the site whose `file` and `line` equal the entry's own.
- **FR2: Values the findings side compares.** The floor states which values the findings side reads:
  - the run ids the evaluator wrote in the entry's `sources`, counting only ids the orchestrator assigned this round, before step 6 rebuilds `sources` into source identities;
  - the entry's own severity, before the dedupe merge takes the maximum.

  An entry whose `sources` name no such id accounts for no site.
- **FR3: Only entries that passed steps 1 to 3 account for a site.** The floor states that only an entry of `findings` that passed the per-finding gates of steps 1 to 3 (file check, severity, category) accounts for a site.
- **FR4: The dismissal side, the lift procedure and `same_site` stay as they are.**
  - The `dismissed_sites` side keeps its match: the reporting run's `run_id`, the exact `file` and `line`, two null lines equal, null and a number not equal, the composite `file` of a `vulnerability` site compared as is.
  - A site accounted for by neither side is lifted individually by the existing procedure with its existing values and gates, `status: completed` with `degraded: true`.
  - The floor covers critical and high only.
  - A round where every critical/high site is dismissed lifts nothing.
  - The `same_site` formula, `stable_id`, `coupling_id`, `line_bucket`, the step 5 sentence that names the `findings` side of the floor as a user of `same_site`, and the dedupe merge do not change.
- **FR5: Evaluation contract states the matching recording rule.** The `## Output Object` section of `em-workflow/references/review-evaluation-contract.md` states:
  - a critical/high site a run reported counts as carried into `findings` only under the floor's findings-side condition: a `same_site` entry of `findings` whose `sources` name the reporting run and whose severity is critical or high, with the entry's own `file` and `line` deciding when that run reported more than one such site;
  - a site kept at a severity below high is recorded in `dismissed_sites` with reason demoted in addition to its entry in `findings`;
  - a site merged into an entry that does not account for it is recorded with reason duplicate of another finding;
  - each such record carries the reporting run's `run_id`, `file` and `line`.

  The root definition of `dismissed_sites` (`every critical/high site the evaluator deliberately did not carry into findings`) is revised so that it agrees with this rule. The reason list does not change.
- **FR6: The `unverifiable` outcome agrees with the recording rule.** In the `## Reproduction Verification` section of `em-workflow/references/review-evaluation-contract.md`, the `unverifiable` outcome states that a finding reported at critical/high and carried at medium is also recorded in `dismissed_sites` with reason demoted, under the Output Object section's recording rule. The rest of the outcome does not change, including when a finding may be carried at critical/high, the choice between carrying at medium and dismissing with one of the four existing reasons, and the rule that a finding is never dismissed on the `unverifiable` ground alone.
- **FR7: Evaluator agent states the same recording rule.** Step 2 of `em-workflow/agents/review-evaluator.md` states the same rule:
  - a critical/high site counts as carried forward only when an entry of `findings` accounts for it under the contract's condition;
  - a site kept at a severity below high is also recorded in `dismissed_sites` as demoted;
  - a site merged into an entry that does not account for it is also recorded as duplicate of another finding;
  - each record carries the reporting run's `run_id`, `file` and `line`.

  The carry-or-dismiss sentence is revised so that it agrees with this rule. The reason list does not change.
- **FR8: Regression test.** A stdlib unittest module under `tests/` detects a return of the defect. It covers:
  - the reproduction: a security run reports a high at line 40, another run reports a medium at line 43 of the same file, `findings` holds only the latter and `dismissed_sites` holds no record;
  - the same-run variant: one run reports a high at line 40 and a high at line 43, and `findings` holds only the line 43 entry.

  In both, the line 40 site is lifted. The test fails on the text before the change.
- **FR9: Existing tests that pin the old text are updated.** Existing tests that pin the old findings-side rule, its wording, or a digest of a text range this change touches are updated to the new text in the same change. This includes the decision table row TS-7 of `tests/test_review_accountability_run_id_match.py` and the `findings` model behind it. No assertion unrelated to this change is removed or loosened.

### Non-Functional Requirements

- **NFR1 - No new field:** No field is added to the evaluation object, to an entry of `findings` or `dismissed_sites`, or to the round record of Phase R5. The dismissal reason list does not change.
- **NFR2 - No new gate:** No user question, gate identifier or batch-only branch is added.
- **NFR3 - Change scope:** Plugin changes are limited to `em-workflow/references/review-phase.md`, `em-workflow/references/review-evaluation-contract.md` and `em-workflow/agents/review-evaluator.md`. No file under `em-review/` changes. Plugin version fields are not touched.
- **NFR4 - Test dependencies:** Tests import the Python standard library only.

## Acceptance Criteria

### AC-1

- **Requirements:** FR1, FR2, FR3
- **Criterion:** The floor paragraph states every condition of the findings side: `same_site` with the site, `sources` naming the reporting run, severity critical or high, the entry's own `file` and `line` deciding when the run reported more than one such site, the run ids read before step 6 rebuilds `sources` and limited to ids the orchestrator assigned this round, the entry's severity read before the dedupe merge, and only entries that passed steps 1 to 3.
- **Verification:** Cut the paragraph from `**Evaluator accountability floor**` to the next blank line, normalize whitespace and assert the phrase of each condition. Forged copies that each lose one condition, and a copy holding the old findings-side sentence, must be rejected by the same matcher.

### AC-2

- **Requirements:** FR1, FR8
- **Criterion:** Reproduction: run A (security) reports a high at `src/x:40`, run B reports a medium at `src/x:43`, `findings` holds only run B's line 43 entry at medium and `dismissed_sites` is empty. Run A's site is lifted.
- **Verification:** A test helper reads from the floor paragraph which conditions apply to the findings side and builds a predicate from them; a table-driven case runs the reproduction through it. A fixture holding the old findings-side sentence must give `accounted for`, which shows the test fails on the old text.

### AC-3

- **Requirements:** FR1, FR8
- **Criterion:** Same-run variant: run A reports a high at `src/x:40` and a high at `src/x:43`, and `findings` holds only run A's line 43 entry at high. The line 40 site is lifted and the line 43 site is not.
- **Verification:** Another row of the AC-2 table. A forged floor text with `same_site`, the run condition and the severity condition but without the exact `file` and `line` clause must give `accounted for` for the line 40 site.

### AC-4

- **Requirements:** FR1
- **Criterion:** Other cases of the findings side:
  - a high entry that names only another run does not account for the site;
  - a site kept at medium without a demoted record is lifted, and with a demoted record for that run, `file` and `line` is not;
  - an entry that names both reporting runs at high accounts for both sites when each run reported one critical/high site nearby;
  - when two runs reported the same site and the entry names one of them, only that run's site is accounted for;
  - an entry at line 43 that names the run at high accounts for that run's only site, at line 40;
  - an entry that lies on neither of two sites of one run accounts for neither;
  - a duplicate record accounts for a merged site.
- **Verification:** Further rows of the AC-2 table, one per case. A forged floor text without the run condition and one without the severity condition must each change the result of at least one row.

### AC-5

- **Requirements:** FR2
- **Criterion:** Compared values:
  - two shards of one perspective are different runs, so an entry that names one shard's run id does not account for a site the other shard reported;
  - an entry with empty `sources`, or with only ids the orchestrator did not assign, accounts for no site;
  - an entry at medium naming run A does not account for run A's high when the dedupe merge later joins it with another run's high entry.
- **Verification:** Further rows of the AC-2 table, plus phrase assertions on the floor paragraph. Forged copies that read the rebuilt source identities, or the severity after the merge, must be rejected by the matcher.

### AC-6

- **Requirements:** FR3
- **Criterion:** An entry that fails step 1, 2 or 3 accounts for no site: the site it would otherwise account for is lifted.
- **Verification:** A row of the AC-2 table whose entry meets every other condition and is marked as dropped by the step 3 category check, plus the phrase assertion of AC-1.

### AC-7

- **Requirements:** FR4
- **Criterion:** The floor paragraph still states the dismissal side with all its conditions, critical/high scope, the lift values and that a fully dismissed round lifts nothing. The step 5 sentence, the fenced formula block and the dedupe merge text are unchanged.
- **Verification:** The following checks pass with their expected values unchanged:
  - the dismissal-side checks, the lift-value checks, the all-dismissed check, the step 5 sentence check and the formula block check of `tests/test_review_accountability_run_id_match.py`;
  - the lifted-value and all-dismissed checks of `tests/test_review_phase_llm_led.py`;
  - the critical/high-only check of `tests/test_occurrence_condition_review_phase.py`;
  - the dedupe checks of `tests/test_reproduction_dedupe_alternates.py`.

### AC-8

- **Requirements:** FR5
- **Criterion:** The contract's Output Object section states when a critical/high site counts as carried into `findings`, the demoted record for a site kept below high, the duplicate record for a site merged into an entry that does not account for it, and the reporting run's `run_id`, `file` and `line` on each record. The root definition of `dismissed_sites` agrees with it.
- **Verification:** Cut the `## Output Object` section, normalize and assert the phrases, and assert that the old root-definition sentence is absent. Forged copies that each lose one statement must be rejected. The existing field-list, reason-list, meaning-sentence, every-severity and per-run-record checks pass unchanged.

### AC-9

- **Requirements:** FR6
- **Criterion:** The `unverifiable` outcome states the demoted record for a finding reported at critical/high and carried at medium, and keeps its existing text.
- **Verification:** Cut the `unverifiable` bullet of the `## Reproduction Verification` section and assert the new statement, with a forged copy that lacks it rejected. The existing phrase checks on that outcome in `tests/test_reproduction_evaluation_contract.py` pass unchanged.

### AC-10

- **Requirements:** FR7
- **Criterion:** Step 2 of the evaluator agent states the same recording rule.
- **Verification:** Cut the `## Step 2` section, normalize and assert the phrases, with forged copies that each lack one statement rejected. The existing agent checks pass unchanged.

### AC-11

- **Requirements:** NFR1, NFR2
- **Criterion:** No field, dismissal reason, user question, gate identifier or batch-only branch is added.
- **Verification:** Existing checks pass with their expected values unchanged: the record example keys and the counts of `gate_id`, `AskUserQuestion`, `question`, `batch-only` and `Batch mode` in `tests/test_occurrence_condition_review_phase.py`, and the output field lists and reason lists in `tests/test_occurrence_condition_evaluation.py`.

### AC-12

- **Requirements:** FR9, NFR3, NFR4
- **Criterion:** The full test suite passes, and the change has no file under `em-review/` and no change to a plugin version field.
- **Verification:** Run `python3 -m unittest discover -s tests`. The new module checks its own imports against `sys.stdlib_module_names` with `ast`. The change scope is checked from the branch diff, not by a permanent unittest.

## Assumptions

### Interpretation

- **A1:** FR6 is included because the resolution note of the evaluator-side answer names the `unverifiable` outcome among the three sentences to revise. It needs a refresh of the section digest in `tests/test_occurrence_condition_evaluation.py`.
- **A2:** A critical finding kept at high meets the severity condition, so it counts as carried and needs no demoted record. The demoted record applies to a site kept below high.
- **A3:** Whether an entry accounts for a site is decided by steps 1 to 3 and its own values. An entry that round-context suppression drops later still accounts for its site, as before.

### Out of Scope

- **A6:** The SPEC of `review-accountability-run-id-match` is kept as the record of that feature. Its FR2, AC-5, TS-7, Out of Scope and Data Flow describe the rule this feature replaces; only its test module is updated.

### Known Limits and Effects

- **A7:** Known limits:
  - two findings of one run at the same `file` and `line` are not told apart;
  - a merged entry placed on neither reported line, without duplicate records, causes both sites to be lifted;
  - when a run has only one critical/high site nearby, an unrelated critical/high entry that names the run still accounts for it.
- **A8:** Effect: a site that the evaluator lowers, or merges into an entry that does not account for it, without the demoted or duplicate record is lifted. An entry the evaluator originates (empty `sources`) never accounts for a reviewer's site, so that site needs its own entry or a dismissal record.

### Text That Needs No Change

- **A4:** Phase R3b text that needs no change because it stays true:
  - the step 3 category gate;
  - the step 5 sentence;
  - the step 6 rebuild;
  - the dedupe merge;
  - the `Axis 2 interoperates unchanged` paragraph;
  - the `vulnerability` site identity paragraph (advisories sharing one `file` and a null line are one `file` and `line` pair, so its reason for the composite `file` still holds);
  - the evaluator-failure degradation;
  - the reproduction verification on orchestrator paths.
- **A5:** Other text that needs no change: Phase R0 step 8, Phase R5 and Phase R6, the contract's merge rule, `## Ownership Boundary`, `## Occurrence Condition` and `## Degradation` sections. Phase R0 step 8 reads back `not reproduced` only, so demoted and duplicate records add nothing to `round_context`.

### Known Test Constraints

- **A9:** Existing tests constrain the new text.
  - The floor paragraph holds neither `medium` nor `occurrence`.
  - The floor paragraph names `same_site` within its first 400 characters.
  - The floor paragraph states the two sides in separate sentences.
  - The floor paragraph keeps the line breaks `for every\ncritical/high site a reviewer run reported this round` and `it never discards the\nevaluation itself.`.
  - In the contract, the meaning and false positive sentences directly follow the reason list, and the per-run rule follows them.
  - The contract's Output Object section gains no new root-field bullet.
  - Step 2 of the agent holds `not reproduced` exactly once.

## Implementation Approach

### Architecture

| Component | Change | Requirements |
|-----------|--------|--------------|
| `em-workflow/references/review-phase.md`, Phase R3b, evaluator accountability floor | Findings-side condition, the values it reads, the steps 1 to 3 condition | FR1, FR2, FR3, FR4 |
| `em-workflow/references/review-evaluation-contract.md`, `## Output Object` | Recording rule, root definition of `dismissed_sites` | FR5 |
| `em-workflow/references/review-evaluation-contract.md`, `## Reproduction Verification` | `unverifiable` outcome | FR6 |
| `em-workflow/agents/review-evaluator.md`, Step 2 | Recording rule, carry-or-dismiss sentence | FR7 |
| `tests/` | New regression module, updates to tests that pin the old text | FR8, FR9 |

### Data Flow

For each critical/high site a run reported:

```
findings side:   an entry that passed steps 1 to 3
                 + same_site with the site
                 + sources (as the evaluator wrote them, orchestrator-assigned ids only) name the run
                 + own severity (before the dedupe merge) critical or high
                 + exact file and line, when the run reported more than one such site
                   -> accounted for

dismissal side:  a dismissed_sites record with the run's run_id and the exact file and line
                   -> accounted for

neither side       -> lifted individually by the existing procedure
                      (status: completed, degraded: true)
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:** Not applicable.

**External Dependencies:** None. Tests import the Python standard library only (NFR4).

### File Structure

```
em-workflow/
├── agents/
│   └── review-evaluator.md                       # FR7
└── references/
    ├── review-evaluation-contract.md             # FR5, FR6
    └── review-phase.md                           # FR1, FR2, FR3, FR4
tests/
├── (new stdlib unittest module)                  # FR8
├── test_occurrence_condition_evaluation.py       # FR9 (section digest, A1)
└── test_review_accountability_run_id_match.py    # FR9 (row TS-7 and the findings model)
```

Any other existing test that pins the old text is updated under FR9.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/review-accountability-findings-run-match/**`
- `test-docs/review-accountability-findings-run-match/**`

`feature-docs/review-accountability-findings-run-match/**` covers
`REQUIREMENTS.md`, `SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`,
`phase-state/`, `tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`,
`retrospect.yaml`, and the design artifacts the design step produces. These
are generated and owned by the phase documents and by
`references/phase-state.md`; this section cites them and restates none of
their rules.

`test-docs/review-accountability-findings-run-match/**` covers
`test-docs/review-accountability-findings-run-match/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1 (AC-2): Run A high at line 40; `findings` holds only run B's line 43 entry at medium; no dismissal. - The line 40 site is lifted.
- [ ] TS-2 (AC-3): Run A high at line 40 and high at line 43; `findings` holds only run A's line 43 entry at high. - The line 40 site is lifted; the line 43 site is not.
- [ ] TS-3 (AC-4): Run A high at line 40; `findings` holds run B's line 43 entry at high. - The line 40 site is lifted.
- [ ] TS-4 (AC-4): Run A high at line 40; `findings` holds run A's line 40 entry at medium; first without a dismissal, then with run A's line 40 demoted record. - First the site is lifted; then nothing is lifted.
- [ ] TS-5 (AC-4): Run A high at line 40 and run B high at line 43; `findings` holds one line 40 entry at high that names A and B. - Accounted for; nothing is lifted.
- [ ] TS-6 (AC-4): Runs A and B both report a high at line 40; `findings` holds a line 40 entry at high that names A only. - Run B's site is lifted; run A's is not.
- [ ] TS-7 (AC-4): Run A reports one high, at line 40; `findings` holds a line 43 entry at high that names A. - Accounted for through `same_site`.
- [ ] TS-8 (AC-4): Run A high at lines 40 and 43; `findings` holds one entry at high that names A, first at line 42, then at line 40 with run A's line 43 duplicate record. - First both sites are lifted; then nothing is lifted.
- [ ] TS-9 (AC-5): Run `security@s1#0` high at line 40; `findings` holds a line 43 entry at high that names only `security@s2#0`. - The line 40 site is lifted.
- [ ] TS-10 (AC-5): Run A high at line 40; `findings` holds a line 40 entry at high with empty `sources`, then with only an id the orchestrator did not assign. - The site is lifted in both.
- [ ] TS-11 (AC-5): Run A high at line 40; `findings` holds a line 40 entry at medium that names A and a line 43 entry at high that names B, which the dedupe merge joins. - Run A's site is lifted.
- [ ] TS-12 (AC-6): Run A high at line 40; `findings` holds a line 40 entry at high that names A and is dropped by the step 3 category check. - The site is lifted.
- [ ] TS-13 (AC-1, AC-2, AC-3, AC-4): The matcher and the table receive the old findings-side sentence and forged sentences that each lack the run condition, the severity condition or the exact `file` and `line` clause. - The matcher rejects every one. TS-1 and TS-2 give `accounted for` on the old sentence, and TS-2 does on the copy without the exact clause.
- [ ] TS-14 (AC-8, AC-9, AC-10): The contract and agent matchers receive the shipped documents and copies that each lack one statement of the recording rule. - The shipped documents pass and the copies fail.
- [ ] TS-15 (AC-7, AC-11, AC-12): The full suite runs after the change. - All tests pass.

### Integration Tests

Not applicable.

### E2E Tests

Not applicable.

### Edge Cases

Covered by TS-4 to TS-12.

### Performance Tests

Not applicable.

## Security Considerations

Not applicable.

## Error Handling

Not applicable.

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] AC-1 to AC-12 are met.
- [ ] TS-1 to TS-15 pass.

## Open Questions

None. No requirement has `status: tbd`.

## Implementation Phases (if applicable)

Not applicable.

## References

- Requirements document: `feature-docs/review-accountability-findings-run-match/REQUIREMENTS.md`
- Review phase: `em-workflow/references/review-phase.md`
- Evaluation contract: `em-workflow/references/review-evaluation-contract.md`
- Evaluator agent: `em-workflow/agents/review-evaluator.md`
- Earlier feature: `feature-docs/review-accountability-run-id-match/SPEC.md`
