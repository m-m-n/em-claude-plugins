# Feature: review-accountability-run-id-match

## Overview

The evaluator accountability floor in Phase R3b of
`em-workflow/references/review-phase.md` accepts a `dismissed_sites` entry for a
critical/high site only when the entry names the run that reported the site and
the exact `file` and `line` that run reported. The evaluation contract and the
evaluator agent state the matching recording rule: one dismissal entry per
reporting run.

## Objectives

- A critical/high finding whose record the evaluator omitted is restored to
  `findings` even when another finding's dismissal record exists nearby in the
  same file, so the review phase does not complete with that finding missing.

## User Stories

Not applicable. The acceptance criteria are listed in `## Acceptance Criteria`.

## Technical Requirements

### Functional Requirements

- **FR1:** Dismissal side of the accountability floor matches the reporting run
  and the exact site. In Phase R3b of
  `em-workflow/references/review-phase.md`, the evaluator accountability floor
  states that a `dismissed_sites` entry accounts for a critical/high site only
  when the entry's `run_id` is the id of the run that reported the site and its
  `file` and `line` are exactly the ones that run reported.
  - Two null lines are equal; null and a number are not equal.
  - The composite `file` of a `vulnerability` site is compared as is.
  - `same_site` is not used on the `dismissed_sites` side.
- **FR2:** The findings side and the lift procedure stay as they are.
  - The floor still accounts for a critical/high site that is `same_site` with
    an entry of the evaluation's `findings`.
  - A site accounted for by neither side is lifted into `findings` individually
    by the existing procedure: reviewer's own text, orchestrator-assigned source
    identity, dispatching perspective as `category`, confidence `60`, the
    per-finding gates, `status: completed` with `degraded: true`.
  - The floor covers critical and high only.
- **FR3:** Scope statement of `same_site` agrees with the new rule. The sentence
  after the formula block in Phase R3b step 5, which names `same_site` as the
  one authoritative predicate for dedupe, conflict grouping and the
  accountability floor, names only the `findings` side of the floor. The
  `same_site` formula, `stable_id`, `coupling_id` and `line_bucket` do not
  change.
- **FR4:** Evaluation contract defines a dismissal per reporting run. The
  `dismissed_sites` entry definition in the `## Output Object` section of
  `em-workflow/references/review-evaluation-contract.md` states that a dismissal
  is recorded per reporting run: the entry carries that run's `run_id` and the
  `file` and `line` exactly as that run reported them (a null `line` stays
  null). A site two runs reported and the evaluator dismisses gets one entry per
  run.
- **FR5:** Evaluator agent states the same recording rule. Step 2 of
  `em-workflow/agents/review-evaluator.md` states that a dismissal is recorded
  per reporting run, with that run's `run_id` and the `file` and `line` that run
  reported, and that a site two runs reported gets one entry per run.
- **FR6:** Regression test. A stdlib unittest module under `tests/` detects a
  return of the defect. It covers the following two cases; in both, the line 40
  site is lifted. The test fails on the text before the change.
  - The reproduction: one run reports a high at line 40, and another run's
    finding at line 43 of the same file is the only dismissal.
  - The same-run variant: one run reports a high at line 40 and a medium at line
    43, and only the line 43 dismissal exists.
- **FR7:** Existing tests that pin the old text are updated. Existing tests that
  pin the old floor text or a digest of a text range containing it are updated
  to the new text in the same change. No assertion unrelated to this change is
  removed or loosened.

### Non-Functional Requirements

- **NFR1 - No new field:** No field is added to the evaluation object, to a
  `dismissed_sites` entry (`file`, `line`, `run_id`, `reason`) or to the round
  record of Phase R5. The dismissal reason list does not change.
- **NFR2 - No new gate:** No user question, gate identifier or batch-only branch
  is added.
- **NFR3 - Change scope:** Plugin changes are limited to
  `em-workflow/references/review-phase.md`,
  `em-workflow/references/review-evaluation-contract.md` and
  `em-workflow/agents/review-evaluator.md`. No file under `em-review/` changes.
  Plugin version fields are not touched.
- **NFR4 - Test dependencies:** Tests import the Python standard library only.

## Acceptance Criteria

- [ ] **AC-1** (FR1): The floor paragraph states all conditions of the dismissal
  side: the `run_id` of the run that reported the site, the exact `file`, the
  exact `line` with two null lines equal, and the composite `file` used as is.
  It does not state `same_site` for the `dismissed_sites` side.
  - Verification: Cut the paragraph from `**Evaluator accountability floor**` to
    the next blank line, normalize whitespace and assert the phrase of each
    condition. Forged copies that each lose one condition, and a copy holding
    the old sentence, must be rejected by the same matcher.
- [ ] **AC-2** (FR1, FR6): Reproduction: run A reports a high at `src/x:40`, run
  B reports a medium at `src/x:43`, `findings` is empty and `dismissed_sites`
  holds only run B's line 43 entry with `no realistic occurrence`. Run A's site
  is lifted.
  - Verification: A test helper reads from the floor paragraph which conditions
    apply to the dismissal side and builds a predicate from them; a table-driven
    case runs the reproduction through it. A fixture holding the old floor
    sentence must give `accounted for`, which shows the test fails on the old
    text.
- [ ] **AC-3** (FR1, FR6): Same-run variant: run A reports a high at `src/x:40`
  and a medium at `src/x:43`, and `dismissed_sites` holds only run A's line 43
  entry. The line 40 site is lifted.
  - Verification: Another row of the AC-2 table. A forged floor text with
    `run_id` equality plus `same_site` must give `accounted for`, so the row
    separates the chosen rule from that one.
- [ ] **AC-4** (FR1): Legitimate dismissals stay accounted for: an entry with
  the same `run_id`, `file` and `line` accounts for its site; two null lines are
  equal; a null line and a number are not; a different composite `file` does not
  match; when two runs reported the same site, one entry accounts only for its
  own run and two entries account for both.
  - Verification: Further rows of the AC-2 table, one per case.
- [ ] **AC-5** (FR2): The floor paragraph still states `same_site` for the
  `findings` side, critical/high scope, the lift values and that a fully
  dismissed round lifts nothing.
  - Verification: Phrase assertions on the normalized paragraph. The assertions
    of `tests/test_review_phase_llm_led.py` on the lifted values and on the
    all-dismissed case, and the critical/high-only check of
    `tests/test_occurrence_condition_review_phase.py`, pass unchanged. One table
    row puts a finding at line 43 and a site at line 40 and expects
    `accounted for`.
- [ ] **AC-6** (FR3): The step 5 sentence names only the `findings` side of the
  floor as a user of `same_site`, and the formula block is unchanged.
  - Verification: Assert the new sentence in the normalized Phase R3b text,
    assert that the old sentence naming the whole floor is absent, and compare
    the fenced formula block with a literal of its current text.
- [ ] **AC-7** (FR4): The contract's Output Object section states per-run
  recording, the reporting run's `run_id`, the `file` and `line` as that run
  reported them, and one entry per run for a site two runs reported.
  - Verification: Cut the `## Output Object` section, normalize and assert the
    phrases. Forged copies without the per-run statement or without the exact
    copy of `file` and `line` must be rejected. The existing field-list,
    reason-list and meaning-sentence checks pass unchanged.
- [ ] **AC-8** (FR5): Step 2 of the evaluator agent states the same recording
  rule.
  - Verification: Cut the `## Step 2` section, normalize and assert the phrases,
    with a forged copy that lacks them rejected. The existing agent checks pass
    unchanged.
- [ ] **AC-9** (NFR1, NFR2): No field, user question, gate identifier or
  batch-only branch is added.
  - Verification: Existing checks pass with their expected values unchanged: the
    record example keys, the counts of `gate_id`, `AskUserQuestion`, `question`,
    `batch-only` and `Batch mode` in
    `tests/test_occurrence_condition_review_phase.py`, and the output field
    lists in `tests/test_occurrence_condition_evaluation.py`.
- [ ] **AC-10** (FR7, NFR3, NFR4): The full test suite passes, and the change
  has no file under `em-review/` and no change to a plugin version field.
  - Verification: Run `python3 -m unittest discover -s tests`. The new module
    checks its own imports against `sys.stdlib_module_names` with `ast`. The
    change scope is checked from the branch diff, not by a permanent unittest.

## Assumptions

### Out of Scope

- By a settled answer, a nearby entry in `findings` still hides an omitted
  critical/high site, because the findings side keeps `same_site`. It is filed
  as a separate task.

### Known Limits and Effects

- Two findings of the same run at the same `file` and `line` are not told apart.
- A dismissal whose `file` or `line` differs from what the run reported causes a
  lift, and Phase R6 can show the same line once per reporting run.

### Text That Needs No Change

- Phase R5: its example comment and prose describe the recorded fields, the gate
  on the entries and the floor's match set, and none of them states how an entry
  is matched. The round record already persists `run_id` per entry.
- The `vulnerability` site identity paragraph: its composite `file` rule stays
  true for `same_site` on the findings side and for the exact comparison on the
  dismissal side.
- The contract's merge rule, `## Reproduction Verification` section,
  `## Occurrence Condition` section and `## Degradation` section. The
  Reproduction Verification section is pinned by a digest.
- Phase R0 step 8 and the round-context suppression: two `not reproduced`
  entries for one site produce two equal `round_context` entries, which match
  the same findings as one entry does.

## Implementation Approach

### Architecture

The change is to rule text in three Markdown documents and to tests.

| File | Place | Requirements |
|------|-------|--------------|
| `em-workflow/references/review-phase.md` | Phase R3b, evaluator accountability floor | FR1, FR2 |
| `em-workflow/references/review-phase.md` | Phase R3b step 5, sentence after the formula block | FR3 |
| `em-workflow/references/review-evaluation-contract.md` | `## Output Object`, `dismissed_sites` entry definition | FR4 |
| `em-workflow/agents/review-evaluator.md` | Step 2 | FR5 |
| `tests/` | New stdlib unittest module | FR6 |
| `tests/` | Existing tests that pin the old text | FR7 |

### Data Flow

For each critical/high site a run reported, the floor decides as follows:

```
same_site with an entry of findings                        -> accounted for
dismissed_sites entry with equal run_id, file and line     -> accounted for
neither                                                    -> lifted into findings
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### User Interface

Not applicable. The design step is skipped: the change has no user interface.

### Dependencies

**Internal Dependencies:** None beyond the files listed in Architecture.

**External Dependencies:** None.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/review-accountability-run-id-match/**`
- `test-docs/review-accountability-run-id-match/**`

`feature-docs/review-accountability-run-id-match/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/review-accountability-run-id-match/**` covers
`test-docs/review-accountability-run-id-match/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/review-accountability-run-id-match/` directory at all; the declared
`test-docs/review-accountability-run-id-match/**` entry is still correct in that
case — a declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1 (AC-2): Run A high at line 40; only run B's line 43 dismissal
  exists. - The line 40 site is lifted.
- [ ] TS-2 (AC-3): Run A high at line 40 and medium at line 43; only run A's
  line 43 dismissal exists. - The line 40 site is lifted.
- [ ] TS-3 (AC-4): Run A high at line 40; run A's line 40 dismissal exists. -
  Accounted for; nothing is lifted.
- [ ] TS-4 (AC-4): Runs A and B both report a high at line 40; first only run
  A's entry exists, then both entries exist. - First, run B's site is lifted;
  then nothing is lifted.
- [ ] TS-5 (AC-4): Same run and file, null line on both sides; then null on one
  side and a number on the other. - Accounted for; then lifted.
- [ ] TS-6 (AC-4): The `vulnerability` run reports two advisories in one
  manifest as composite `file` values with null lines; only one is dismissed. -
  The other advisory is lifted.
- [ ] TS-7 (AC-5): Run A high at line 40; `findings` holds an entry at line 43
  of the same file. - Accounted for through `same_site`, as before.
- [ ] TS-8 (AC-1, AC-2, AC-3): The matcher and the table receive the old floor
  sentence, and a forged `run_id` plus `same_site` sentence. - The matcher
  rejects both. TS-1 fails on the old sentence and TS-2 fails on both.
- [ ] TS-9 (AC-7, AC-8): The contract and agent matchers receive the shipped
  documents and copies without the per-run rule. - The shipped documents pass
  and the copies fail.
- [ ] TS-10 (AC-6, AC-9, AC-10): The full suite runs after the change. - All
  tests pass.

### Integration Tests

None.

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

Covered by TS-4, TS-5 and TS-6.

### Performance Tests

Not applicable.

## Security Considerations

None.

## Error Handling

Not applicable.

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] FR1 to FR7 and NFR1 to NFR4 are satisfied.
- [ ] AC-1 to AC-10 are met by their verification methods.
- [ ] TS-1 to TS-10 pass.

## Open Questions

None.

## References

- Review phase: `em-workflow/references/review-phase.md`
- Evaluation contract: `em-workflow/references/review-evaluation-contract.md`
- Evaluator agent: `em-workflow/agents/review-evaluator.md`
