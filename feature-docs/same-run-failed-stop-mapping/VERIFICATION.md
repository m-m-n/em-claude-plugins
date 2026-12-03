# Verification Document: same-run-failed-stop-mapping

## Overview

**Feature**: same-run-failed-stop-mapping / **SPEC.md**: `feature-docs/same-run-failed-stop-mapping/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier with a single task, so no file is declared by more than one task) / **THREAT-MODEL.md**: `feature-docs/same-run-failed-stop-mapping/THREAT-MODEL.md`

Integrated change: the stop-condition-3 restriction sentence of the
"Precedence rule:" paragraph in `em-workflow/references/batch-terminal-line.md`,
the regression matcher in `tests/test_batch_stop_contract.py`, and the byte pin
in `tests/test_final_path_correction_docs.py` (task0001).

## Build Verification

- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification

- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0 (NFR3)
- Coverage target: not applicable (documentation contract and test change; no coverage tool is configured)
- Focused run of the modules that read the edited paragraph: `python3 -m unittest tests.test_batch_stop_contract tests.test_final_path_correction_docs tests.test_abort_terminal_commit_precedence tests.test_control_char_abort_stop_reason tests.test_orphaned_infra_resume_batch_docs tests.test_failed_kind_batch_docs tests.test_no_work_required_stop tests.test_stop_reason_catch_all tests.test_write_rejection_parent_docs`

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Current-run review failed: the new matcher reads the live Precedence rule paragraph | The matcher finds, in the stop-condition-3 restriction sentence, the clause binding a status the current run wrote as the ordinary failure of a step other than `implement` (not through a route with its own row) to `stop-condition-3`, and the clause names `review`'s `failed` | Unit |
| TS-2 | Left by an earlier run: the new matcher reads the live paragraph | The matcher finds the clause binding a status no route of the current run produced (a `failed` left by an earlier run) to `stop-condition-3` | Unit |
| TS-3 | Negative proof on the base_commit paragraph constant | The whole matcher raises AssertionError; the earlier-run half passes and the current-run half fails | Unit |
| TS-4 | Non-vacuity of the base_commit paragraph constant | The constant begins with "Precedence rule:", contains "no route of the current run produced" and "a `failed` left by an earlier run's", and lacks the current-run clause | Unit |
| TS-5 | Implement exclusion and Control-character tail | The current-run clause names `implement` as excluded; the Control-character exception sentences are byte-identical to base_commit (existing check in `tests/test_orphaned_infra_resume_batch_docs.py`) | Unit |
| TS-6 | Whole suite | The updated PP_PRECEDENCE_PARAGRAPH byte pin, the unchanged anchor and table pins, and every other test pass | Unit |

## Code Quality Verification

- Format: none configured (`project.components.main.format_command` is empty)
- Static analysis: none configured
- Change scope (NFR4, NFR5): `git diff --name-only` from the implement step's `base_commit` to HEAD lists no `.claude-plugin/plugin.json` of any plugin, not `.claude-plugin/marketplace.json`, not `feature-docs/stop-reason-coverage/SPEC.md` and not `em-workflow/skills/develop/SKILL.md`.
- Unchanged anchor tests (AC5, NFR2): the same diff lists none of `tests/test_abort_terminal_commit_precedence.py`, `tests/test_control_char_abort_stop_reason.py`, `tests/test_orphaned_infra_resume_batch_docs.py`, `tests/test_failed_kind_batch_docs.py`, `tests/test_no_work_required_stop.py`, `tests/test_stop_reason_catch_all.py` and `tests/test_write_rejection_parent_docs.py`.

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | A stop reading the current run's review `failed`, or the current run's verify `failed` below the rework cap, binds to exactly one row, `stop-condition-3` / `step_needs_intervention`; the Fallback rule no longer reaches it | TS-1; manual reproduction check below |
| AC2 | A stop reading a `failed` / `needs_update` left by an earlier run still binds to `stop-condition-3`; the `implement` `failed_kind` and automatic-resume cap restriction is still stated | TS-2 |
| AC3 | The current-run clause applies only to steps other than `implement`; the Control-character, Plan-path and Same-cause wording is byte-identical to base_commit | TS-5, TS-6 |
| AC4 | The new matcher passes on the live document, fails on the verbatim pre-change constant, and its non-vacuity check passes | TS-1, TS-2, TS-3, TS-4 |
| AC5 | PP_PRECEDENCE_PARAGRAPH equals the live paragraph; the named anchor test modules pass unchanged | TS-6; unchanged anchor tests check above |
| AC6 | The coverage table has 14 rows, the code set has 13 codes, the `step_needs_intervention` row is unchanged, and the whole suite exits 0 | TS-6 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2 |
| FR2 | task0001 | TS-5 |
| FR3 | task0001 | TS-1 |
| FR4 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| FR5 | task0001 | TS-6 |
| NFR1 | task0001 | TS-6 |
| NFR2 | task0001 | TS-6 |
| NFR3 | task0001 | TS-6 |
| NFR4 | task0001 | Change scope check (Code Quality Verification) |
| NFR5 | task0001 | Change scope check (Code Quality Verification) |

## Manual Testing (E2E Not Possible)

- [ ] Reproduction steps of the goal: read the Precedence rule paragraph of `em-workflow/references/batch-terminal-line.md` (the sentence holding "no route of the current run produced"), set it against the develop skill's stop-condition-3 precedence block and the non-application bullet of its batch verify-cap exception (review failure and verify failure below the cap stop through stop condition 3), and confirm that a stop on the same run's review `failed` binds to the `stop-condition-3` row and to no other row, so the Fallback rule does not apply to it.

## Performance / Security Verification (if applicable)

- Not applicable: THREAT-MODEL.md's verdict is `no-applicable-threat`, so no TM-n exists; SPEC.md states no performance requirement.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-6) | 6 | 6 | 0 | 0 |
| Success criteria (AC1 to AC6) | 6 | 6 | 0 | 0 |
| Change scope and unchanged-file checks | 2 | 2 | 0 | 0 |
| Reproduction check | 1 | 0 | 0 | 1 |
| Security mitigations (TM-n) | 0 | 0 | 0 | 0 |
