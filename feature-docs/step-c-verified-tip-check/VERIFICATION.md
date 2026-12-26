# Verification Document: step-c-verified-tip-check

## Overview
**Feature**: step-c-verified-tip-check / **SPEC.md**: `feature-docs/step-c-verified-tip-check/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/step-c-verified-tip-check/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 test/run-tests.py`, run in the integration worktree
- Expected: exit code 0. A failure that also occurs at the implement base_commit is reported with that evidence.
- Coverage target: not measured; every scenario below maps to at least one test.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | All steps completed, `--verified-tip moved`: the action is `reverify`; the unchanged script fails this test | `reverify` after the change; the recorded run on the unchanged script fails | Unit |
| TS-2 | All steps completed, `--verified-tip unchanged`: the action is `step_c` | `step_c` as before | Unit |
| TS-3 | All steps completed without the option: non-zero exit, empty stdout, and stderr names `--verified-tip`. A value outside the vocabulary and a repeated option are refused too | Refused each time, nothing on stdout | Unit |
| TS-4 | Verify `skipped` (direct tier), verify `failed` at the cap in batch, a `--once` boundary, and an open step before the end give the same results as before, with and without the option | No difference from the earlier results | Unit |
| TS-5 | The `write_set` of `reverify` holds the three entries in order; with retrospect `skipped` it holds two. After it is applied, the next results are `run_step` verify and then `run_step` retrospect | Contracted entries and the stated next results | Unit |
| TS-6 | In a temporary repository: only commits below `feature-docs/{feature}/` after the verified commit give `unchanged`; a merge of the base branch, a direct commit to a source file, a change below another feature's `feature-docs/` and a deletion or rename give `moved` | Each case gives the stated value | Integration |
| TS-7 | A missing, null, malformed or nonexistent `verified_commit` gives `moved`. A missing branch, a missing or unparseable workflow.yaml and a verify step that is not `completed` fail with a fixed code and an empty stdout | Each case gives the stated value or code | Integration |
| TS-8 | A bad feature name is refused before git runs; `GIT_DIR` in the environment does not redirect the script; HEAD, refs, index and working tree are the same after the run | Refused before git runs; the repository is unchanged | Integration |
| TS-9 | `verify-record.py` writes `verified_commit` for pass and for fail and replaces an earlier value; a missing, malformed or repeated option and its use with `--cap-status` are refused and nothing is written | The member is recorded; refused calls leave the file byte-identical | Unit |
| TS-10 | Document tests: the verify phase, Step B, Step C, the retrospect phase and the schema state FR2 and FR6 to FR9, and the tests fail on the text without them | All statements are present; the old text fails | Unit (document) |
| TS-11 | Scripts together: record a pass, commit the completion, merge a moved base branch; the check and `next-action.py` lead to `reverify`; after the reset and a new record they lead to `step_c` | The stated sequence of results | Integration |
| TS-12 | `python3 test/run-tests.py` passes, and the version fields equal those of the base commit | Exit code 0 and equal version fields | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | A moved tip gives `reverify` | TS-1, TS-6, TS-11 |
| AC2 | develop's own commits give `step_c` | TS-2, TS-6 |
| AC3 | The reset leads to verify, retrospect and `unchanged` | TS-5, TS-11 |
| AC4 | The first test fails before and passes after the change | TS-1 |
| AC5 | The record holds the commit captured before the first command | TS-9, TS-10 |
| AC6 | Step C checks again before it merges or pushes | TS-10 |
| AC7 | A repeated retrospect keeps the implementer signals | TS-10 |
| AC8 | The suite passes and the check script changes nothing | TS-8, TS-12 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-9 |
| FR2 | task0002 | TS-10 |
| FR3 | task0001 | TS-6, TS-7, TS-8, TS-11 |
| FR4 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-11 |
| FR5 | task0001 | TS-5, TS-11 |
| FR6 | task0002 | TS-10 |
| FR7 | task0002 | TS-10 |
| FR8 | task0002 | TS-10 |
| FR9 | task0002 | TS-10 |
| NFR1 | task0001 | TS-1 |
| NFR2 | task0001 | TS-8, TS-12 |
| NFR3 | task0001, task0002 | TS-12 |

## Performance / Security Verification (if applicable)
- TM-1: a feature name or recorded commit that does not match its pattern never reaches a git command line — checked by the tests of TS-7 and TS-8

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-12) | 12 | 12 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
