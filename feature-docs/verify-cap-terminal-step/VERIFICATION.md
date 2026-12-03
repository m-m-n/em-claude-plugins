# Verification Document: verify-cap-terminal-step

## Overview
**Feature**: verify-cap-terminal-step / **SPEC.md**: `feature-docs/verify-cap-terminal-step/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/verify-cap-terminal-step/IMPLEMENTATION.md`

## Build Verification
- Command: none (project.components.main has no build command; the change is a Markdown document and a Python test module)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Coverage target: not applicable (no coverage tool is configured; the change is a contract document and a test module that reads it)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Contract step value (AC-1): extract the value that the `step` bullet of `## Field values` in `em-workflow/references/batch-terminal-line.md` assigns to `verify-rework-cap` | The extracted value is exactly `verify` | Unit |
| TS-2 | Precedence (AC-2): the sentence naming `verify-rework-cap` states its precedence over the `no-step` sentinel rule | The precedence matcher passes on the live bullet | Unit |
| TS-3 | Agreement with SKILL.md (AC-4): compare the contract value with the value of 「cap 到達走行の実行した step は verify である」 in `em-workflow/skills/develop/SKILL.md` | Both values are non-empty and equal (`verify`); SKILL.md is byte-identical to the implement base_commit | Unit |
| TS-4 | Negative proof (AC-5): the real pre-change `step` bullet, captured verbatim from the implement base_commit, is run through the TS-1 and TS-2 matchers, and likewise through every other new matcher of the module (NFR2) | Every matcher rejects it; a non-vacuity check shows the bullet is otherwise well formed (anchor, precedence sentence and Step C statement with its two pre-existing outcomes present) | Unit |
| TS-5 | Regression (AC-5): existing checks over the contract | The no-step stop-point extraction of `tests/test_batch_stop_contract.py` equals its four-member expected set; that module is byte-identical to the implement base_commit; `python3 -m unittest discover -s tests` shows no failure that does not also occur at the implement base_commit | Unit / Regression |
| TS-6 | Step C statement (FR3): read only the statement from "Step C is not a `workflow.yaml` step" to the end of the `step` bullet | It names normal completion as `retrospect`, the cap-reached run as `verify` decided by the cap-reached exception, and `step-c-abort` as `no-step` | Unit |
| TS-7 | Test module form (NFR3): inspect `tests/test_verify_rework_cap_step_value.py` and run `python3 -m unittest tests.test_verify_rework_cap_step_value -v` | Only standard-library imports and no import of another test module; file, class and method names follow test/README.md; its tests are collected and pass | Static / Unit |
| TS-8 | Plugin version (NFR4): diff the implement base_commit against HEAD for `em-workflow/.claude-plugin/plugin.json`, `em-review/.claude-plugin/plugin.json`, `plugin-dev/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` | No change in any of the four files (a change brought in only by merging main is not counted) | Static |
| TS-9 | Redaction (NFR5, TM-1): search the lines added between the implement base_commit and HEAD, including `feature-docs/verify-cap-terminal-step/` and `test-docs/verify-cap-terminal-step/`, for the absolute path of the home directory and for Notion URLs as defined by `em-workflow/references/doc-redaction.md` | No match | Static |

## Code Quality Verification
- Format: none configured (project.components.main has no format command)
- Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The `step` bullet gives `verify` for a `verify-rework-cap` stop | TS-1 |
| AC-2 | The `step` bullet states the exception's precedence over the `no-step` sentinel rule | TS-2 |
| AC-3 | The Step C statement lists three outcomes (`retrospect`, `no-step`, `verify`) | TS-6 |
| AC-4 | The contract and SKILL.md give the same value `verify` for the cap-reached run, and the reproduction steps no longer show a split | TS-3 and the manual reproduction check below |
| AC-5 | The new test checks the value across both documents with negative proofs; the suite passes and existing expectations, including the four-member no-step set, are unchanged | TS-4, TS-5 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-3 |
| FR2 | task0001 | TS-2 |
| FR3 | task0001 | TS-6 |
| FR4 | task0001 | TS-5 |
| FR5 | task0001 | TS-3 |
| FR6 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| NFR1 | task0001 | TS-5 |
| NFR2 | task0001 | TS-4 |
| NFR3 | task0001 | TS-7 |
| NFR4 | task0001 | TS-8 |
| NFR5 | task0001 | TS-9 |

## Manual Testing (E2E Not Possible)
- [ ] Reproduction steps of the feature goal: read the `step` bullet of `## Field values` in `em-workflow/references/batch-terminal-line.md`, then the cap-reached paragraph of 「## バッチ構造化結果」 in `em-workflow/skills/develop/SKILL.md`. Both give `verify` for a `verify-rework-cap` stop, and the contract states that the exception takes precedence over the `no-step` rule, so the two documents no longer split between `no-step` and `verify`.

## Performance / Security Verification (if applicable)
- TM-1: the new test module resolves paths from its own location, and no committed content of this feature carries a home-directory absolute path or a Notion URL — checked by TS-9.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (unit / regression) | 6 (TS-1 to TS-6) | 6 | 0 | 0 |
| Static checks | 3 (TS-7 to TS-9) | 3 | 0 | 0 |
| Manual reproduction check | 1 | 0 | 0 | 1 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
| Total | 11 | 10 | 0 | 1 |
