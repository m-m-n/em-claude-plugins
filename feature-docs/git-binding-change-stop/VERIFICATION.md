# Verification Document: git-binding-change-stop

## Overview
**Feature**: git-binding-change-stop / **SPEC.md**: `feature-docs/git-binding-change-stop/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/git-binding-change-stop/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the Python scripts are not built)
- Expected: not applicable

## Test Verification
- Command: `python3 test/run-tests.py`
- Coverage target: no coverage tool is configured for this project. Every scenario below maps to at least one automated test, and the run exits 0 on the integrated tree.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | In a temporary linked-worktree repository, take a snapshot, add a branch section to the common configuration file, then run `compare` | Exit 0 with `binding_changed` true. `change_set` and `rollback` are as usual, and nothing in the worktree, the index or the configuration files is changed by `compare` | Unit |
| TS-2 | After the snapshot, delete a branch section from the configuration and create an untracked worker file | Exit 1 or 0 with `binding_changed` true, and the file is in `violations` or `rollback` with removal `untracked` | Unit |
| TS-3 | Separately: add a hook, change a hook's execute bit, set `core.hooksPath`, change `info/exclude`, add a replace ref, add a configuration file by include, toggle `core.ignorecase`, switch the HEAD reference | `compare` exits 2 with empty stdout in every case | Unit |
| TS-4 | `compare` with no binding difference | Every exit 0 or 1 output carries `binding_changed` false | Unit |
| TS-5 | Give `worker-return.py` a compare output with `binding_changed` true, alone and together with `head_moved` true and with violations | Verdict `binding_changed`, `violations` and `rollback` as compare returned, `self_write_set` and `phase_state_write` null, and no step after step 2 runs | Unit |
| TS-6 | Compare output without `binding_changed`, or with a non-boolean value | `worker-return.py` exits 2 with nothing on stdout | Unit |
| TS-7 | `emit-batch-result.py` with stop point `git-binding-changed` | State `stopped` and reason `git_binding_changed`. Every test that pins the coverage table's row count, reason-code set or order agrees with the new table | Unit |
| TS-8 | Doc tests of `create-spec-phase.md`, `create-plan-phase.md`, the develop SKILL.md design step and `phase-state.md` | They state the `binding_changed` handling as FR3 and FR4 require, including the report and the re-run path | Unit (document) |

## Code Quality Verification
- Format: none configured / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | The coverage table below maps each FR to a task and to scenarios, and those scenarios pass |
| SC-2 | All test scenarios pass | TS-1 to TS-8 pass in `python3 test/run-tests.py` |
| SC-3 | Security requirements are satisfied (NFR1, NFR2, NFR3) | TS-3, TS-5, TS-6 and TS-8, and the TM-1 to TM-3 items below |
| SC-4 | Documentation is complete | TS-7 and TS-8 |
| SC-5 | Code review is completed | The review phase result of this feature |
| SC-6 | `python3 test/run-tests.py` passes (NFR4) | Run it on the integrated tree and expect exit 0 |
| SC-7 | The em-workflow version gets a minor bump in `em-workflow/.claude-plugin/plugin.json` and in the em-workflow entry of `.claude-plugin/marketplace.json` (A-11) | The marketplace version match test passes, and the diff against the implement base commit shows the minor component raised by one with the patch component zero |

### Functional Requirements Coverage
Requirement IDs are hyphen-less (`FR1`, `NFR2`) and must string-match the
workflow.yaml `requirements` keys and the SPEC.md numbering exactly —
traceability checks compare these as literal strings.
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| FR2 | task0002 | TS-5, TS-6 |
| FR3 | task0004, task0005 | TS-8 |
| FR4 | task0004, task0005 | TS-8 |
| FR5 | task0003 | TS-7 |
| FR6 | task0004, task0005 | TS-8 |
| FR7 | task0004 | TS-8 |
| NFR1 | task0001 | TS-3 |
| NFR2 | task0002, task0004, task0005 | TS-5, TS-8 |
| NFR3 | task0001, task0002 | TS-1, TS-5 |
| NFR4 | task0001, task0002, task0003, task0004, task0005 | TS-1 to TS-8, and the full suite run of SC-6 |

## Manual Testing (E2E Not Possible)
- [ ] On the integrated tree, write an input document for `emit-batch-result.py` with stop point `git-binding-changed`. Fill `detail` and `resume_conditions` as the "Git binding change stop" subsection of `create-spec-phase.md` prescribes, and read the printed result. `detail` should name the phase, the `request_id`, the cause and the cleanup. `resume_conditions` should hold one step labelled 「AI がやれる」 that re-runs develop with the feature.
- [ ] SPEC A-1: writing `detail` and `resume_conditions` back to Notion is the consumer's job and is not verified in this repository.

## Performance / Security Verification (if applicable)
- NFR1: every TS-3 case exits 2 with empty stdout.
- TM-1: `compare` tolerates only the content of a configuration file that exists at both times, judged before any change is read, from values recorded in the digest-covered snapshot. Checked by TS-3, by the task0001 tests that an edited classification or `core.ignorecase` record in the snapshot document fails the digest check, and by the task0001 test that a binding exit 2 hashes no worktree path.
- TM-2: a `binding_changed` result is never adopted. Checked by TS-5 (the verdict wins over `head_moved` and violations, `self_write_set` and `phase_state_write` are null, and only `scope-verify.py` runs), by TS-6 (a missing or non-boolean member exits 2), and by TS-8 (every site adopts nothing and records only `failed` and the `active_request_id` reset).
- TM-3: the cleanup uses only the existing removal step, with its path quoting rule and parent check, and its abort conditions keep the existing abort. Checked by the TS-8 doc tests of the "Git binding change stop" subsection and of create-plan section 8.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Success criteria (SC-1 to SC-7) | 7 | 5 | 0 | 2 |
| Non-functional security check (NFR1) | 1 | 1 | 0 | 0 |
| Threat mitigations (TM-1, TM-2, TM-3) | 3 | 3 | 0 | 0 |
| Manual checks | 2 | 0 | 0 | 2 |
