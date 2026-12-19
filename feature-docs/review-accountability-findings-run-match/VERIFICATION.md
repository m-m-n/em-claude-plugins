# Verification Document: review-accountability-findings-run-match

## Overview

**Feature**: review-accountability-findings-run-match / **SPEC.md**: `feature-docs/review-accountability-findings-run-match/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/review-accountability-findings-run-match/IMPLEMENTATION.md`

## Build Verification

- Command: none (`project.components` has no build command)
- Expected: not applicable

## Test Verification

- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the base commit of the implement step
- Coverage target: not applicable (the change is rule text and its tests)

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run A reports a high at line 40; `findings` holds only run B's line 43 entry at medium; no dismissal | The line 40 site is lifted | Unit |
| TS-2 | Run A reports a high at line 40 and a high at line 43; `findings` holds only run A's line 43 entry at high | The line 40 site is lifted; the line 43 site is not | Unit |
| TS-3 | Run A reports a high at line 40; `findings` holds run B's line 43 entry at high | The line 40 site is lifted | Unit |
| TS-4 | Run A reports a high at line 40; `findings` holds run A's line 40 entry at medium; first without a dismissal, then with run A's line 40 demoted record | First the site is lifted; then nothing is lifted | Unit |
| TS-5 | Run A reports a high at line 40 and run B a high at line 43; `findings` holds one line 40 entry at high that names A and B | Accounted for; nothing is lifted | Unit |
| TS-6 | Runs A and B both report a high at line 40; `findings` holds a line 40 entry at high that names A only | Run B's site is lifted; run A's is not | Unit |
| TS-7 | Run A reports one high, at line 40; `findings` holds a line 43 entry at high that names A | Accounted for through `same_site` | Unit |
| TS-8 | Run A reports a high at lines 40 and 43; `findings` holds one entry at high that names A, first at line 42, then at line 40 with run A's line 43 duplicate record | First both sites are lifted; then nothing is lifted | Unit |
| TS-9 | Run `security@s1#0` reports a high at line 40; `findings` holds a line 43 entry at high that names only `security@s2#0` | The line 40 site is lifted | Unit |
| TS-10 | Run A reports a high at line 40; `findings` holds a line 40 entry at high with empty `sources`, then with only an id the orchestrator did not assign | The site is lifted in both | Unit |
| TS-11 | Run A reports a high at line 40; `findings` holds a line 40 entry at medium that names A and a line 43 entry at high that names B, which the dedupe merge joins | Run A's site is lifted | Unit |
| TS-12 | Run A reports a high at line 40; `findings` holds a line 40 entry at high that names A and is dropped by the step 3 category check | The site is lifted | Unit |
| TS-13 | The matcher and the table receive the old findings-side sentence and forged sentences that each lack the run condition, the severity condition or the exact `file` and `line` clause | The matcher rejects every one; TS-1 and TS-2 give accounted for on the old sentence, and TS-2 does on the copy without the exact clause | Unit |
| TS-14 | The contract and agent matchers receive the shipped documents and copies that each lack one statement of the recording rule | The shipped documents pass and the copies fail | Unit |
| TS-15 | The full suite runs after the change | No new failure compared with the base commit | Unit |

TS-1 to TS-13 run in `tests/test_review_accountability_findings_run_match.py`,
TS-14 in `tests/test_review_evaluation_recording_rule.py`.

## Code Quality Verification

- Format: none (`project.components` has no format command)
- Static analysis: none configured. Each new test module checks its own imports.

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The floor paragraph states every condition of the findings side | Matcher tests of the regression module, forged copies rejected |
| AC-2 | The reproduction lifts run A's site | TS-1, TS-13 |
| AC-3 | The same-run variant lifts the line 40 site only | TS-2, TS-13 |
| AC-4 | The other findings-side cases | TS-3 to TS-8; forged paragraphs without the run or the severity condition change at least one row |
| AC-5 | The compared values | TS-9 to TS-11, plus the matcher's forged copies on rebuilt sources and merged severity |
| AC-6 | A dropped entry accounts for no site | TS-12 |
| AC-7 | The dismissal side, the lift, step 5 and the dedupe merge are unchanged | Existing checks listed in SPEC.md AC-7 pass with unchanged expected values; the diff of the review phase lies inside the floor paragraph |
| AC-8 | The contract states the recording rule and an agreeing root definition | TS-14 |
| AC-9 | The `unverifiable` outcome states the demoted record and keeps its text | TS-14, existing checks of `tests/test_reproduction_evaluation_contract.py` |
| AC-10 | Step 2 of the agent states the same rule | TS-14 |
| AC-11 | No field, reason, question, gate identifier or batch-only branch is added | Existing checks listed in SPEC.md AC-11 pass with unchanged expected values |
| AC-12 | The full suite passes and the change stays inside NFR3's scope | TS-15; the list of files changed on the branch |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 to TS-8, TS-13 |
| FR2 | task0001 | TS-9, TS-10, TS-11 |
| FR3 | task0001 | TS-12 |
| FR4 | task0001 | TS-15 |
| FR5 | task0002 | TS-14 |
| FR6 | task0002 | TS-14 |
| FR7 | task0002 | TS-14 |
| FR8 | task0001 | TS-1, TS-2, TS-13 |
| FR9 | task0001, task0002 | TS-15 |
| NFR1 | task0001, task0002 | TS-15 |
| NFR2 | task0001, task0002 | TS-15 |
| NFR3 | task0001, task0002 | TS-15, and the list of files changed on the branch |
| NFR4 | task0001, task0002 | TS-15 (own-import checks of the new modules) |

## Manual Testing (E2E Not Possible)

- [ ] Compare the list of files changed on the branch with NFR3: under
  `em-workflow/` only the three documents it names, nothing under `em-review/`,
  and nothing in the plugin and marketplace manifests.
- [ ] Read the diff of the five updated existing test modules: each changed
  assertion pins the replaced text or rule, and none is removed or loosened.
- [ ] Read the floor paragraph and the contract's recording rule side by side: the
  condition for "accounts for" is the same in both.

## Performance / Security Verification (if applicable)

- TM-1: an entry accounts for a site only with the reporting run, its own severity
  at critical or high, and the exact site when several are near — TS-1, TS-2,
  TS-3, TS-6, TS-11 and TS-13 give their expected results.
- TM-2: only run ids the orchestrator assigned this round count — TS-9 and TS-10
  lift the site, and the matcher rejects the copy that reads the rebuilt source
  identities.
- TM-3: an entry dropped by steps 1 to 3 accounts for no site — TS-12 lifts the
  site, and the matcher rejects the copy without the steps 1 to 3 condition.
- TM-4: a lowered or merged site has a record with the reporting run's `run_id`,
  `file` and `line`, or is lifted — TS-14 for the rule text, TS-4 and TS-8 for the
  lift.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 15 | 15 | 0 | 0 |
| Success criteria | 12 | 12 | 0 | 0 |
| Security mitigations (TM-n) | 4 | 4 | 0 | 0 |
| Manual checks | 3 | 0 | 0 | 3 |
