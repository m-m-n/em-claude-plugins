# Verification Document: review-cap-same-feature-rework

## Overview
**Feature**: review-cap-same-feature-rework / **SPEC.md**: `feature-docs/review-cap-same-feature-rework/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/review-cap-same-feature-rework/IMPLEMENTATION.md`

## Build Verification
- Command: none configured (workflow.yaml `project.components.main.build_command` is empty; the feature changes Markdown documents, one Python script and tests)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with base_commit; every test module added by this feature passes
- Coverage target: not measured (stdlib `unittest` only, NFR4); every Acceptance Criterion of every task maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Pin the current text first (FR8): the R5 defer-at-cap sentence, the batch-mode.md `review.residual-critical-high` row and the triage disposition handling, starting from test_review_summary_status_write, test_step_c_verify_failed_default, test_batch_quiet_output_phase_wiring and test_sca_axis_triage_timing, rewritten to the new text | The rewritten and new assertions fail against the base_commit documents (recorded in each task's test record) and pass after the edit | Unit |
| TS-2 | Cap-stop text (FR1, FR5): the R5 batch paragraph and the batch-mode.md row | (a) neither says to mark residual findings deferred or to complete the step; (b) both state the same-feature rework stop; (c) neither tells the run to file the residual findings | Unit |
| TS-3 | Next-launch rework (FR2, FR3): review-phase.md (R0 entry, Pending review rework), SKILL.md (item 9, kinds, fifth boundary row) and next-action.py | The documents state that the next launch builds rework tasks from the stopped round's residual critical/high findings and runs implement, review and verify on the same integration branch; test_next_action rows pin the stop for `review-rework-pending`, the `--once` boundary for `review-rework`, and `run_step` for the committed states | Unit |
| TS-4 | Same-finding cap (FR4) | review-phase.md states the finding cap and the total cap; rows just below and exactly at each cap give rework and the Rework cap stop (review `failed`, stop condition 3, no filing, no merge); SKILL.md's stop report carries the cap-stop recovery | Unit |
| TS-5 | Residual definition (FR6) | review-phase.md Phase R5 and workflow-schema.md count `deferred` critical/high findings and name the exclusions (`fixed`, `declined`, `unresolved` with a reason beginning `unverified`); the completion gate lets interactive explicit acceptance complete the step and gives batch no acceptance arm | Unit |
| TS-6 | Triage exclusion and dedup (FR5, FR7) | R4 triage filing excludes the findings counted in `residual_critical_high` for the `rework`, `rework-pending` and `rework-cap` dispositions, and leaves out a `stable_id` already filed in the same launch | Unit |
| TS-7 | Regression (FR1, FR2, FR3) | tests/test_batch_stop_contract.py and tests/test_next_action.py pass; the result at the review rework-pending stop (`phase_done`, `review`, `none`, non-empty detail, empty resume conditions) conforms to batch-terminal-line.md | Integration |
| TS-8 | Test-record resolution after the main merge (NFR4): tests.test_tests_yaml_id_resolution over every `test-docs/**/*.tests.yaml` record, including `test-docs/tier-verify-retrospect-scripts/task0006.tests.yaml` AC-5 | Every listed test ID resolves; `tests.test_develop_verify_record_calls.TestAC5SchemaNamesTheScript.test_ac5_the_batch_block_no_longer_lists_the_counting_rule_as_skill_owned` exists and passes against the current workflow-schema.md `batch` block | Unit |

## Code Quality Verification
- Format: none configured (workflow.yaml `format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| C-1 | All functional requirements are implemented and tested | Every FR row below has a task and a passing scenario |
| C-2 | All test scenarios pass | `python3 -m unittest discover -s tests` shows no new failure compared with base_commit and TS-1 to TS-8 pass |
| C-3 | Documentation is complete | review-phase.md, batch-mode.md, workflow-schema.md, SKILL.md and batch-terminal-line.md carry the text the task plans require (covered by TS-2 to TS-7) |
| C-4 | Files outside the feature are untouched (NFR1, NFR3, NFR5) | `git diff --name-only {base_commit} HEAD` lists none of `em-workflow/scripts/merge-preflight.py`, `em-workflow/references/rework-task-synthesis.md`, anything under `em-review/`, any `plugin.json` and `.claude-plugin/marketplace.json` |
| C-5 | Code review is completed | The review step of workflow.yaml is `completed` |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002, task0004, task0005 | TS-2, TS-7 |
| FR2 | task0003, task0004, task0005 | TS-3, TS-7 |
| FR3 | task0001, task0003, task0004 | TS-3, TS-7 |
| FR4 | task0001, task0002, task0004 | TS-4 |
| FR5 | task0001 | TS-2, TS-6 |
| FR6 | task0001, task0002 | TS-5 |
| FR7 | task0001 | TS-6 |
| FR8 | task0001, task0002 | TS-1 |
| NFR1 | task0001 | TS-7 and C-4 (merge-preflight.py unchanged; its existing tests pass) |
| NFR2 | task0001, task0002, task0004 | TS-2, TS-4, TS-5 |
| NFR3 | task0005 | TS-7 (consumer constraints and the re-launch contract unchanged) |
| NFR4 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-1 to TS-8 (stdlib `unittest` only, `tests/test_*.py`) |
| NFR5 | task0001, task0002, task0003, task0004, task0005 | TS-7 and C-4 |
| NFR6 | task0001 | TS-5 |

## Manual Testing (E2E Not Possible)
- [ ] Read review-phase.md Phase R5 from the completion gate to the Legacy review-failure recovery block and confirm the batch flow matches SPEC.md's Data Flow: caps reached → Rework cap stop; caps not reached and the launch's rework used → Rework-pending stop; next launch → Pending review rework → implement, review, verify.

## Performance / Security Verification (if applicable)
- Not applicable: THREAT-MODEL.md's verdict is `no-applicable-threat`, so there is no TM item to verify.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 8 | 8 | 0 | 0 |
| Success criteria | 5 | 5 | 0 | 0 |
| Manual checks | 1 | 0 | 0 | 1 |
| Security (TM) | 0 | 0 | 0 | 0 |
