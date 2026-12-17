# Verification Document: tier-verify-retrospect-scripts

## Overview
**Feature**: tier-verify-retrospect-scripts / **SPEC.md**: `feature-docs/tier-verify-retrospect-scripts/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/tier-verify-retrospect-scripts/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: nothing to build

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0
- Coverage target: no coverage tool is configured; every scenario below maps
  to at least one test module

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `tier.py decide` with a judgement-call output that exits non-zero, is not JSON, or has no single score answer (`tests/test_tier_decide_record.py`) | `jev_available` false, outcome `decided`, tier `full`, `decided_by` `fallback_matrix:jev_unusable` | Unit |
| TS-2 | `tier.py decide` with a pre-survey that exits non-zero, is not JSON, or lacks a required field (`tests/test_tier_decide_record.py`) | No `need_final_call`; outcome `decided`, tier `full`, `decided_by` `fallback_matrix:jev_only_usable` | Unit |
| TS-3 | Usable pre-survey with `work_still_required` false (`tests/test_tier_decide_record.py`) | decide returns `no_work`; `tier.py record` writes no `tier.yaml` | Unit |
| TS-4 | All three calls usable (`tests/test_tier_decide_record.py`) | Tier decided by `threshold_rows`; the record has `bases` with `description_only` then `description_plus_code`, a `pre_survey_estimate`, and no `fallback_reason` | Unit |
| TS-5 | Existing v1 and v2 `tier.yaml` (`tests/test_tier_decide_record.py`) | Returned unchanged; the file stays byte-identical | Unit |
| TS-6 | `tier.py upgrade` for `minimal`, `reduced` and `full`, each with trigger `review` and `verify`; `tier.py upgrade-complete` (`tests/test_tier_upgrade.py`) | The write_set order and contents follow FR2 (authorization record first, then tier and statuses; empty for `full`); the completion record has `consumed` false | Unit |
| TS-7 | `verify-record.py` with pass, fail and batch fail: first failure, the same ID a second time (lineage cap), the third round (hard cap), and a `workflow.yaml` without `round` / `passed_ids` (`tests/test_verify_record.py`) | Updated as FR3 states; `cap_reached` returned as FR3 states | Unit |
| TS-8 | `verify-record.py` with a category outside the vocabulary, an ID outside the format, or a broken `workflow.yaml` (`tests/test_verify_record.py`) | Non-zero exit; nothing written; stderr holds only a fixed code and an argument or field name | Unit |
| TS-9 | `collect-retrospect.py`: critical / high extraction, declined extraction, `failed_items` copy, `tier.yaml` mapping, follow-up drafts with and without cap reached (`tests/test_collect_retrospect.py`) | The skeleton is built as FR4 states | Unit |
| TS-10 | The four SKILL.md sections (`tests/test_develop_tier_script_calls.py`, `tests/test_develop_tier_upgrade_script_calls.py`, `tests/test_develop_verify_record_calls.py`, `tests/test_develop_retrospect_collect_calls.py`) | Each calls its script, and the judgement and untrusted-input statements remain | Unit |
| TS-11 | `tier.py record` reuse with a linked `phase-state`, a linked or named-pipe `tier.yaml`, a record of another feature, a record whose shared YAML values expand beyond the node, character or depth limit, and a recursive alias (`tests/test_tier_decide_record.py`) | Exit 1 with `record-invalid`, empty stdout, nothing written, no blocking; v1 / v2 records of the feature within the limits are still returned unchanged | Unit |
| TS-12 | `tier.py upgrade-complete` with `workflow.yaml` a symbolic link to another feature's `workflow.yaml` (`tests/test_tier_upgrade.py`) | Non-zero exit, empty stdout, `phase-state/tier-upgrade.yaml` not created or changed | Unit |
| TS-13 | `verify-record.py --cap-status --workflow FILE` on counters below and at each cap, after a batch fail record, with ill-typed counters and with invalid option combinations (`tests/test_verify_record.py`) | `cap_reached` as next-action.py's `verify_cap_reached` judges and equal to the record call's value; nothing written; fixed-code failures | Unit |
| TS-14 | The verify step 4 of SKILL.md: the `forbidden-content` reaction and the resume instruction (`tests/test_develop_verify_record_calls.py`) | Redact-and-rerun only for `passed_ids` / `failed_items`; stop and report for `workflow`; a recorded batch fail on resume takes `cap_reached` from `--cap-status` and the record is not run again | Unit |
| TS-15 | The script test modules with the temporary directory reached through a symbolic link (`tests/test_verify_record.py`, `tests/test_tier_decide_record.py`, `tests/test_tier_upgrade.py`, `tests/test_collect_retrospect.py`) | Fixture roots equal their real paths and one success case per module passes | Unit |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | `tier.py decide` judges usability, no_work and the tier; `tier.py record` writes schema_version 2; every evaluator test passes against tier.py | TS-1 to TS-4 pass; the migrated evaluator test modules pass; `em-workflow/scripts/decide-tier.py` is absent |
| AC2 | An existing v1 / v2 `tier.yaml` is returned without rewriting; no_work writes nothing | TS-3 and TS-5 pass |
| AC3 | `tier.py upgrade` returns the ordered write_set; `upgrade-complete` writes the completion record | TS-6 passes |
| AC4 | `verify-record.py` updates the verify step and counters, returns `cap_reached`, and writes nothing on invalid input | TS-7 and TS-8 pass |
| AC5 | `collect-retrospect.py` builds the skeleton; follow-up drafts are empty when verify is completed | TS-9 passes |
| AC6 | The SKILL.md sections call the scripts and keep the judgement and untrusted-input text | TS-10 passes |
| AC7 | New tests failed before implementation; the full suite passes afterwards | Each task's test record shows the failing run before implementation; the test command exits 0 |
| G-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| G-2 | Security requirements are satisfied | Performance / Security Verification below |
| G-3 | Documentation is complete | TS-10 passes; `references/phase-state.md`, `references/workflow-schema.md` and `references/tier-rules.yaml` comments name the new scripts and no longer name decide-tier.py |
| G-4 | Code review is completed | The review step of `workflow.yaml` is `completed` |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0004, task0008 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-10, TS-11 |
| FR2 | task0001, task0005, task0008 | TS-6, TS-10, TS-12 |
| FR3 | task0002, task0006, task0009 | TS-7, TS-8, TS-10, TS-13, TS-14 |
| FR4 | task0003, task0007 | TS-9, TS-10 |
| FR5 | task0001, task0004, task0005, task0006, task0007, task0009 | TS-10, TS-14 |
| FR6 | task0001, task0002, task0003, task0004, task0005, task0006, task0007, task0008, task0009, task0010 | TS-1 to TS-15 (each written and seen failing first) |
| NFR1 | task0001, task0004, task0008 | TS-5, TS-11 |
| NFR2 | task0001, task0002, task0003 | TS-1, TS-7, TS-9 (test modules load by path with bytecode writing off; no `__pycache__` under `em-workflow/`) |
| NFR3 | task0001, task0002, task0003, task0008 | TS-3, TS-5, TS-8, TS-11, TS-12 |
| NFR4 | task0001, task0002, task0003, task0008, task0009 | TS-8, TS-11, TS-13 |
| NFR5 | task0002, task0006, task0009 | TS-7, TS-13 |
| NFR6 | task0001, task0002, task0003 | TS-4, TS-7, TS-9 |

## Manual Testing (E2E Not Possible)
- [ ] Read the four rewritten SKILL.md sections in full and confirm that each
      script call passes the inputs IMPLEMENTATION.md SC-1 to SC-6 define, and
      that no rule a script enforces is restated in the prose.

## Performance / Security Verification (if applicable)
- NFR3 (write safety): every failure case in TS-3, TS-5 and TS-8 leaves the
  target file byte-identical or absent.
- TM-1: script writes refuse a Notion URL or a home-directory path —
  `tests/test_tier_decide_record.py`, `tests/test_verify_record.py` and
  `tests/test_collect_retrospect.py` feed such text with a placeholder home
  directory and assert `forbidden-content`, a non-zero exit and no write; the
  three doc test modules for the tier, verify and retrospect sections assert
  the orchestrator's redact-and-rerun statement.
- TM-2: verify-record.py validates before writing and re-parses the edited
  `workflow.yaml` — `tests/test_verify_record.py` asserts byte identity
  outside the edited ranges and that YAML-significant note text reads back as
  the same string without changing any other key.
- TM-3: error output carries no input value or path — the three script test
  modules assert empty stdout and a single stderr line without the unique input
  value and path on every failure case.
- TM-4: the untrusted-input statements stay in the verify and retrospect
  sections — `tests/test_develop_verify_record_calls.py` and
  `tests/test_develop_retrospect_collect_calls.py` assert each statement and
  fail on a forged copy without it.
- Feature-file reads of tier.py (IMPLEMENTATION.md SC-11): TS-11 and TS-12
  show that a linked `phase-state`, `tier.yaml` or `workflow.yaml` never lets
  another feature's record or tier be adopted, and that an existing record of
  another feature or beyond the expansion limits is refused.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 15 | 15 | 0 | 0 |
| Success criteria | 11 | 10 | 0 | 1 |
| Requirements coverage | 12 | 12 | 0 | 0 |
| Security (NFR3, TM-1 to TM-4, SC-11 reads) | 6 | 6 | 0 | 0 |
| Manual review of the rewritten sections | 1 | 0 | 0 | 1 |
