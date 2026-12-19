# Verification Document: scenario-id-canonical-form

## Overview
**Feature**: scenario-id-canonical-form / **SPEC.md**: `feature-docs/scenario-id-canonical-form/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/scenario-id-canonical-form/IMPLEMENTATION.md`

Notation: `TSn(13)` denotes the hyphen-less scenario ID made of `TS` immediately followed by the digits 13, and `TSn(1)b` denotes `TS`, the digit 1 and the letter b with nothing between them. An "ID cell" is the first cell of a scenario table row, as defined in IMPLEMENTATION.md Shared Components C1.

## Build Verification
- Command: none (`project.components.main.build_command` is empty)

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, no failures
- Coverage target: none defined for this project; every task Acceptance Criterion maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Task reproduction on the read side: a scenario table with rows TS-1 to TS-7, and `TS-8-T3` in prose, in a bullet, in a cell other than the first and in the ID cell of a second table | `extract_verification_scenario_ids` returns exactly TS-1 to TS-7; TS-8 is not taken from `TS-8-T3` | Unit |
| TS-2 | ID cells `TS-8-T3`, `TS-1b`, `TS-12abc` and `TSn(1)b`, and ID cells whose whole content is `TS-3`, `TSn(3)`, `TS-13` or `TSn(13)` | Suffixed cells yield no ID; whole cells yield their literal strings, with `TS-13` and `TSn(13)` distinct | Unit |
| TS-3 | Header row whose first cell is "ID", the separator row and bullets inside the scenario section | No ID | Unit |
| TS-4 | Task reproduction on the rework path: a post-change VERIFICATION.md whose ID cells are all non-canonical, with new_scenarios declared | One `rework-index` error naming the file and the ID form; no "is not a new VERIFICATION.md scenario" error | Unit |
| TS-5 | A readable baseline VERIFICATION.md with no valid ID cell, with new_scenarios declared | One `rework-index` ID-form error naming the baseline file; the new scenario is not accepted against an empty baseline | Unit |
| TS-6 | No baseline VERIFICATION.md | Unchanged: the baseline is the empty set and the new scenario is accepted with no error | Unit |
| TS-7 | CLI `--kind worker-result --worker rework-planner` with `--feature-dir` and `--baseline-dir`, post-change document with no valid ID cell | Exit code 1 with the ID-form `rework-index` error and no "is not a new VERIFICATION.md scenario" error | Integration |
| TS-8 | A completed implementation-planner result whose VERIFICATION.md has the ID cell `TS-8-T3` or `TS-1b` | Rejected with `scenario-id-form` naming the cell string; ID cells inside a line-start fenced block or an HTML comment are not checked | Integration |
| TS-9 | A completed implementation-planner result whose VERIFICATION.md has TS-n ID cells only | No `scenario-id-form` error | Integration |
| TS-10 | Document tests of the four rule documents | The new statements are present; the sentences, digests and structures pinned by existing tests are unchanged; the new test modules import only the standard library | Unit |
| TS-11 | Malformed scenario tables: an empty ID cell, a row with no closing pipe, a separator row with no header, a header row with no data row, a table on the last line with no line end, CRLF line ends, a lone pipe, a section with no table | Reading and both checks return without raising; the rework-index check and the CLI report errors instead of raising | Unit |

TS-1 to TS-10 are the scenarios of SPEC.md. TS-11 is added by this plan for NFR2, for which SPEC.md lists no scenario.

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | TS-1 to TS-11 |
| SC-3 | Documentation is complete | TS-10 |
| SC-4 | Code review is completed | The review phase result in `workflow.yaml` |
| SC-5 | `python3 -m unittest discover -s tests` passes, including the updated sha256 pins | The test command above |
| AC-1 | Only ID cells yield IDs; `TS-8-T3`, `TS-1b`, `TS-12abc` and `TSn(1)b` cells yield nothing | TS-1, TS-2 |
| AC-2 | Whole cells `TSn(1)`, `TSn(13)` and `TS-13` stay distinct literal IDs | TS-2 |
| AC-3 | A needed VERIFICATION.md with no valid ID cell gives the ID-form `rework-index` error and no "is not a new" error; the CLI exits 1 | TS-4, TS-5, TS-7 |
| AC-4 | An absent baseline still counts as the empty set | TS-6 |
| AC-5 | A planner VERIFICATION.md with ID cell `TS-8-T3` or `TS-1b` is rejected by `scenario-id-form` naming the cell; TS-n cells only give no error | TS-8, TS-9 |
| AC-6 | The plan-writing rule, create-plan-phase.md section 9 and rework-task-synthesis.md Section 12 state the whole-ID-cell rule and the zero-extraction rejection; existing document tests pass | TS-10 |
| AC-7 | The test suite passes with the updated sha256 pins | SC-5 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-4, TS-5, TS-6, TS-7 |
| FR3 | task0001 | TS-8, TS-9 |
| FR4 | task0002, task0003 | TS-10 |
| FR5 | task0001 | TS-1 to TS-9, and the suite run of SC-5 |
| NFR1 | task0001 | TS-2 |
| NFR2 | task0001 | TS-11 |
| NFR3 | task0001, task0002, task0003 | TS-10; inspection of the imports of the changed and new test modules |
| NFR4 | task0001, task0002, task0003 | Manual check below |
| NFR5 | task0002 | TS-10 |

## Manual Testing (E2E Not Possible)
- [ ] NFR4: the diff of the feature against `implement.base_commit` does not touch `em-workflow/.claude-plugin/plugin.json` or `.claude-plugin/marketplace.json`.

## Performance / Security Verification (if applicable)
- TM-1: scenario IDs only from whole ID cells — checked by TS-1 and TS-2 (prose, bullets, non-ID cells and suffixed cells yield no ID).
- TM-2: a needed VERIFICATION.md that yields no ID fails closed with one ID-form `rework-index` error and no acceptance — checked by TS-4, TS-5, TS-6 and TS-7.
- TM-3: malformed tables never make the validator raise — checked by TS-11.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 11 | 11 | 0 | 0 |
| Success criteria | 12 | 11 | 0 | 1 |
| Requirements coverage | 10 | 9 | 0 | 1 |
| Security (TM-n) | 3 | 3 | 0 | 0 |
