# Verification Document: rework-review-expected-status

## Overview
**Feature**: rework-review-expected-status / **SPEC.md**: `feature-docs/rework-review-expected-status/SPEC.md` / **IMPLEMENTATION.md**: not written (no file and no component is shared between the two tasks)

## Build Verification
- Command: none (`build_command` is empty in workflow.yaml `project.components.main`)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Coverage target: no coverage tool is configured; every scenario below maps to at least one test or check

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Read the `## Workflow patch, never a direct write` section of `em-workflow/agents/rework-planner.md` (FR1; SPEC AC-1, AC-2) | The section states that `expected.status` is taken from the current status of the `workflow[]` step with the same `step_id`, that the status of the `review:` summary block is not used, that rework starting from review has `implement` at `completed` and `review` at `in_progress`, and that the docs-only round's single entry follows the same rule | Unit |
| TS-2 | Read step 1 of Section 10 of `em-workflow/references/rework-task-synthesis.md` (FR2; SPEC AC-3) | Step 1 states that `review.status = pending` writes the status of the `review:` summary block, that the review step in `workflow[]` stays `in_progress`, and that rework-planner's `step_patches` return it to `pending` | Unit |
| TS-3 | Read Phase R5 of `em-workflow/references/review-phase.md` (FR2; SPEC AC-4) | The interactive rework path, the batch paragraph and the spec-change gate abort block each state the same distinction between the summary block and the review step in `workflow[]` | Unit |
| TS-4 | Feed an `append_rework` patch whose `review` `expected.status` is `pending` to `validate-worker-output.py --dry-run-apply`, against a workflow whose review step in `workflow[]` is `in_progress` and whose `review:` summary block status is `pending` (FR3; SPEC AC-5) | Exit status 1 with an `expected-mismatch` error for the `review` entry, and no other error | Integration |
| TS-5 | Feed the same patch with `review` `expected.status` `in_progress` and `implement` `expected.status` `completed` against the same workflow (FR3, NFR1; SPEC AC-6) | Exit status 0, no error | Integration |
| TS-6 | Run `python3 -m unittest discover -s tests` (NFR2; SPEC AC-8) | No new failure compared with base_commit | Integration |
| TS-7 | Diff `em-workflow/scripts/validate-worker-output.py` between base_commit and the integration branch (NFR1; SPEC AC-7) | No diff | Diff check |
| TS-8 | Diff `em-workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` between base_commit and the integration branch (NFR3) | No diff | Diff check |

TS-7 and TS-8 are added by this plan: SPEC.md states AC-7 and NFR3 but lists no scenario that checks them directly.

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Every row of the coverage table below has at least one task and one scenario, and those scenarios pass |
| SC-2 | All test scenarios pass | TS-1 to TS-8 meet their expected results |
| SC-3 | The reproduction steps of the reported failure no longer stop the run | TS-4 and TS-5: the patch that copies the `workflow[]` value passes, the one that copies the summary-block value is rejected, and TS-1 confirms rework-planner is told to copy the `workflow[]` value |
| SC-4 | A test detects a recurrence | TS-1 to TS-5 are automated tests in `tests/` run by the test command |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0002 | TS-2, TS-3 |
| FR3 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-5 |
| NFR1 | task0001, task0002 | TS-5, TS-7 |
| NFR2 | task0001, task0002 | TS-6 |
| NFR3 | task0001, task0002 | TS-8 |

## Manual Testing (E2E Not Possible)
- None. Every scenario is checked by a test or a diff command.

## Performance / Security Verification (if applicable)
- Not applicable: THREAT-MODEL.md's verdict is `no-applicable-threat`, so there is no TM-n item.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit (document text) | 3 | 3 | 0 | 0 |
| Integration (validator dry-run, full suite) | 3 | 3 | 0 | 0 |
| Diff check | 2 | 2 | 0 | 0 |
| Total | 8 | 8 | 0 | 0 |
