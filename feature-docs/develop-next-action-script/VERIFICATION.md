# Verification Document: develop-next-action-script

## Overview
**Feature**: develop-next-action-script / **SPEC.md**: `feature-docs/develop-next-action-script/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/develop-next-action-script/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty).
- Expected: not applicable.

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, no failure and no error in the whole suite.
- Coverage target: not measured (standard library unittest without a
  coverage tool). Branch coverage of the decision is enforced by the case
  table instead (FR11: a row for every branch of FR4-FR10 and every SPEC.md
  Edge Case row).

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Every step is `completed` / `skipped` | `step_c` / null / `none` | Unit |
| TS-2 | `workflow.yaml` has a YAML parse error | `stop` / `stop-condition-4` / `workflow_yaml_unparseable` | Unit |
| TS-3 | `create-spec` is `needs_update` | `run_step` when `spec_change` is unconsumed; `stop` / `stop-condition-3` when it is consumed, when `spec_change` is absent, or when `rework.yaml` is absent | Unit |
| TS-4 | `create-plan` is `needs_update` | `run_step` (route back and tier upgrade) | Unit |
| TS-5 | `needs_update` / `failed` of `design`, `review`, `retrospect` and the other non-`implement` steps | `stop` / `stop-condition-3` | Unit |
| TS-6 | `implement` is `failed` with `failed_kind` `decision` or absent | `stop-condition-3` without the FR2(c) argument; `implement-second-failure` / `implement_task_failed` with it | Unit |
| TS-7 | `implement` is `failed` / `infra` | `stop` in interactive mode; in batch below the cap, `auto_resume` with the three `write_set` entries; in batch at or above the cap, `stop`; without the `batch` block, read as rounds 0 / cap 2 | Unit |
| TS-8 | `verify` is `failed` in batch | `run_step` for `retrospect` at the lineage cap or the hard cap; `step_c` / `verify-rework-cap` / `verify_rework_cap_reached` when `retrospect` is also `completed`; `stop` / `stop-condition-3` below the caps or in interactive mode | Unit |
| TS-9 | Two consecutive executions of the same step without status advance | `stop` / `stop-condition-2` / `step_stuck` | Unit |
| TS-10 | `--once` with each of the four boundary kinds, `retrospect` completed included | `stop` / null / `none` with `step` the executed step; no boundary without `--once` or right after an automatic resume | Unit |
| TS-11 | Consistency of the returnable (stop_point, reason_code) pairs with the Stop point coverage table | Every pair matches a row; the check fails on a synthetic copy with one row rewritten (negative proof) | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The script returns `{action, step, stop_point, reason_code, write_set}` with `action` one of `run_step`, `auto_resume`, `stop`, `step_c` | Automated: task0001's CLI contract checks (TS-1 to TS-10) |
| AC-2 | `auto_resume` returns the three `write_set` entries (implement status to `pending`, `failed_kind` to null, `batch.infra_resume.rounds` plus 1) | Automated: TS-7 |
| AC-3 | Every exception case of the current prose is in the case table, and its failure before implementation is recorded | Manual: inspect task0001's test record for the failing run before the script existed, and compare the case table rows with the SPEC.md Edge Cases |
| AC-4 | The three SKILL.md regions describe the call and the reading of the result; 「サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない」 remains | Manual: read the three regions against task0002's criteria; Automated: the refreshed SKILL.md tests |
| AC-5 | Decision results are unchanged; no new action value, stop point or reason code | Automated: TS-1 to TS-10 (rows derived from the base_commit prose) and TS-11 |
| AC-6 | batch-terminal-line.md's coverage table, Precedence rule and Source column are unchanged and only the citations point at next-action; the consistency test passes | Automated: TS-11 and the refreshed byte pins; Manual: the base_commit diff of batch-terminal-line.md shows only the three citation spans |
| AC-7 | phase-state.md's `spec_change` row cites next-action and lines 353-387 are unchanged | Manual: the base_commit diff of phase-state.md shows only that sentence |
| AC-8 | `python3 -m unittest discover -s tests` passes in full | Automated: the Test Verification command |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-3 (CLI, reading `rework.yaml`); read-only check of task0001 AC-2 |
| FR2 | task0001 | TS-6, TS-9, TS-10 (the three optional arguments) |
| FR3 | task0001 | TS-7 (write_set), TS-11 (vocabulary) |
| FR4 | task0001 | TS-1, TS-2 |
| FR5 | task0001 | TS-3, TS-4, TS-5 |
| FR6 | task0001 | TS-6, TS-7 |
| FR7 | task0001 | TS-5, TS-8 |
| FR8 | task0001 | TS-9 |
| FR9 | task0001 | TS-10 |
| FR10 | task0001 | TS-6 (abort stop point precedence), TS-9, TS-10 (boundary first) |
| FR11 | task0001 | TS-1 to TS-11; Success Criteria AC-3 |
| FR12 | task0002 | Success Criteria AC-4 (manual read and refreshed SKILL.md tests); no SPEC.md scenario |
| FR13 | task0003 | TS-11; Success Criteria AC-6, AC-7 |
| NFR1 | task0001, task0002, task0003 | TS-1 to TS-10; Success Criteria AC-5 |
| NFR2 | task0001 | TS-2 (PyYAML reading); manual check of the test modules' imports |
| NFR3 | task0001, task0002, task0003 | TM-1 to TM-3 below; manual search of the changed documents; no SPEC.md scenario |
| NFR4 | task0001, task0002, task0003 | Manual search of the plan and the changed documents; no SPEC.md scenario |

## Manual Testing (E2E Not Possible)
- [ ] SKILL.md, stop list: items 1 to 8 in order, items 5, 6, 8 and the batch note unchanged against base_commit, the natural-language sentence kept (FR12, SPEC A3).
- [ ] SKILL.md, Step B: every argument name and `--last-commit` kind matches IMPLEMENTATION.md C1; each action value and the non-zero exit has its handling; every SPEC A2 procedure and the three bold labels are present (FR12, NFR1, SPEC A2, A4).
- [ ] SKILL.md, `--once` section: the four boundary kinds map to the `--last-commit` kinds; the 非境界, `--pr` and closing-line paragraphs remain (FR12).
- [ ] Reference documents: the base_commit diffs of batch-terminal-line.md, phase-state.md, batch-mode.md and workflow-schema.md contain only the citation changes of IMPLEMENTATION.md D3 (FR13).
- [ ] task0001's test record shows the case-table modules failing before the script existed (FR11, Success Criteria AC-3).
- [ ] The changed documents and the script's outputs contain no Notion URL and no absolute path under the home directory (NFR3).
- [ ] The plan, the changed documents and the acceptance criteria contain no concrete version value (NFR4).

## Performance / Security Verification (if applicable)
- TM-1: safe-mode YAML loading — a `workflow.yaml` carrying a language-specific object-construction tag returns `stop` / `stop-condition-4` / `workflow_yaml_unparseable`, and such a `rework.yaml` returns a non-zero exit (automated, task0001 AC-7).
- TM-2: closed-vocabulary output — every undecidable-input fixture (unknown step id, status, `failed_kind`, FR2 value) exits non-zero with empty stdout, and every stdout value of the case table belongs to the vocabularies of IMPLEMENTATION.md C1, an integer or null (automated, task0001 AC-7).
- TM-3: no value or path in errors — the stderr line of every undecidable-input fixture contains neither the offending value nor the fixture directory path (automated, task0001 AC-7).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-11) | 11 | 11 | 0 | 0 |
| Success criteria (AC-1 to AC-8) | 8 | 5 | 0 | 3 |
| Functional requirements coverage | 17 | 14 | 0 | 3 |
| Manual testing | 7 | 0 | 0 | 7 |
| Security (TM-1 to TM-3) | 3 | 3 | 0 | 0 |
