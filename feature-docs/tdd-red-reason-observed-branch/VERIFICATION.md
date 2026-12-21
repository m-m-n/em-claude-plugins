# Verification Document: tdd-red-reason-observed-branch

## Overview

**Feature**: tdd-red-reason-observed-branch / **SPEC.md**: `feature-docs/tdd-red-reason-observed-branch/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier with a single task, so no file is declared by more than one task) / **THREAT-MODEL.md**: `feature-docs/tdd-red-reason-observed-branch/THREAT-MODEL.md`

Integrated change (task0001): the found-case red_reason rule of the "Search
existing tests before declaring none exist" section in
`em-workflow/skills/tdd-testing/SKILL.md`. The change also adds the branch
matcher M6, its real-file test and its four self-contained fakes to
`tests/test_existing_test_search_discipline.py`.

## Build Verification

- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification

- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the implement step's base_commit (NFR2)
- Coverage target: not applicable (documentation contract and test change; no coverage tool is configured)
- Focused run: `python3 -m unittest tests.test_existing_test_search_discipline`

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Red observation: M6 applied to the "Search existing tests before declaring none exist" section of SKILL.md at base_commit | M6 rejects the base_commit section. The task's tests.yaml records the M6 real-file test with `red_confirmed: true`, and its red_reason names the failing test and the failure observed | Unit |
| TS-2 | Live document: run tests.test_existing_test_search_discipline after the SKILL.md edit | Every test of the module passes: the M6 real-file test; the M1 to M5 real-file tests and their negative cases; the heading test; the extraction helper tests | Unit |
| TS-3 | M6 on the four self-contained fakes | Branched full fake: both halves pass. Unconditional fake: both halves fail. Not-observed-only fake: the observed half fails. Observed-only fake: the not-observed half fails. Each negative fake carries the decoys named in the task plan | Unit |
| TS-4 | Whole suite | `python3 -m unittest discover -s tests` shows no new failure compared with base_commit | Integration |

## Code Quality Verification

- Format: none configured (`project.components.main.format_command` is empty)
- Static analysis: none configured
- Change scope (NFR3, SPEC A5): `git diff --name-only` from the implement step's base_commit to HEAD lists no `.claude-plugin/plugin.json` of any plugin, not `.claude-plugin/marketplace.json`, and not `em-workflow/agents/implementer.md`.
- Unchanged text (FR3, NFR4, SPEC A4): between base_commit and HEAD, the section's heading line is identical. The red_confirmed decision item ("Record `red_confirmed` as whatever you actually observed ...") is identical after whitespace normalization. The trigger, search-key, synthetic-fixture and not-found paragraphs are byte-identical.

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The three-part red_reason (with "no red state occurred for this change") is limited to `red_confirmed: false`; the red_confirmed decision wording is unchanged | TS-2; unchanged-text check |
| AC-2 | On `red_confirmed: true`, red_reason states the observed failure | TS-2 |
| AC-3 | The new matcher passes the branched fake, fails the unconditional fake and passes the edited real section; its real-file test failed against the unedited section | TS-1, TS-2, TS-3 |
| AC-4 | No new failure in the whole suite, M1 to M5 tests included | TS-4 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2 |
| FR2 | task0001 | TS-1, TS-2 |
| FR3 | task0001 | TS-2; unchanged-text check (Code Quality Verification) |
| FR4 | task0001 | TS-1, TS-2 |
| FR5 | task0001 | TS-3 |
| NFR1 | task0001 | TS-4 |
| NFR2 | task0001 | TS-2, TS-4 |
| NFR3 | task0001 | Change scope check (Code Quality Verification) |
| NFR4 | task0001 | TS-2 (heading test and M5 real-file test); unchanged-text check |

## Manual Testing (E2E Not Possible)

- [ ] Reproduction steps of the goal: read the found-case list of the edited section and follow it for an entry whose existing test was seen to fail before the change. Confirm that the rule leads to `red_confirmed: true` with a red_reason stating the observed failure. Confirm that it never leads to an entry that also says "no red state occurred for this change". Then follow it for an entry with no observed failure, and confirm that it still leads to `red_confirmed: false` with the three-part red_reason.

## Performance / Security Verification (if applicable)

- Not applicable: THREAT-MODEL.md's verdict is `no-trust-boundary`, so no mitigation is recorded; SPEC.md states no performance requirement.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-4) | 4 | 4 | 0 | 0 |
| Success criteria (AC-1 to AC-4) | 4 | 4 | 0 | 0 |
| Change scope and unchanged-text checks | 2 | 2 | 0 | 0 |
| Reproduction check | 1 | 0 | 0 | 1 |
| Security mitigations | 0 | 0 | 0 | 0 |
