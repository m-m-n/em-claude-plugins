# Verification Document: worker-scope-verify-script

## Overview
**Feature**: worker-scope-verify-script / **SPEC.md**: `feature-docs/worker-scope-verify-script/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/worker-scope-verify-script/IMPLEMENTATION.md`

## Build Verification
- Command: none configured (`project.components.main.build_command` is empty; the scripts run under `python3` without a build step)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, no new failure compared with base_commit
- Coverage target: not measured (no coverage tool configured); every Acceptance Criterion of every task maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `snapshot` on a clean worktree | Exit 0; the snapshot holds the pinned HEAD SHA, the untracked set and the extend_only baselines, with `snapshot_digest` | Unit |
| TS-2 | Staged change, uncommitted tracked change or non-ignored untracked file present | `snapshot` exits non-zero, lists the offending paths, the worktree is unchanged; ignored paths do not count | Unit |
| TS-3 | Target or root absolute, with `..`, with a symlink segment, or colliding only by case | `snapshot` refuses each | Unit |
| TS-4 | Permitted target modified and a file created under an allowed root, matching `written_artifacts` | `compare` reports ok | Unit |
| TS-5 | Non-target existing file changed, file created outside every root, a path equal to a root, a sibling such as `feature-docs/x2` beside `feature-docs/x` | Each is a violation | Unit |
| TS-6 | Written but undeclared, or declared but not written | Each is a violation | Unit |
| TS-7 | File to symlink, symlink to file, link-text change, mode-only change | Each appears as `modified` with the right blob id, mode and file type | Unit |
| TS-8 | The integration branch ref advances externally during the dispatch | The external change is not in the change set and `head_moved` is true | Unit |
| TS-9 | tokens.yaml key removed or existing value changed; keys only added; not a map, alias or merge key | Violation; ok; violation | Unit |
| TS-10 | Minimal-tier TASK.md appended without a heading; prefix changed or heading appended | ok; violation | Unit |
| TS-11 | `regenerate` target rewritten without its source changing; `amend_other_feature` change without a declared fix | Each is a violation | Unit |
| TS-12 | `worker-return.py` with violations, HEAD movement, `input_digest` mismatch, self-write-digest failure, recheck mismatch, recheck unable to run | `scope_violation` without HEAD movement, `stale` otherwise; `phase_state_write` null in every case | Integration |
| TS-13 | `worker-return.py` with a validator structure error, or a layer 5 calculation error | Not stale; reported in `validator_failure` / `artifact_validation_failure`; `phase_state_write` null | Integration |
| TS-14 | `worker-return.py` with every step passing | `ok`; `phase_state_write` holds the artifact records and the worker_run record with `self_write_set` (only the worker_run record when `written_artifacts` is empty) | Integration |
| TS-15 | Every run of either script | Worktree files, index and refs unchanged | Integration |
| TS-16 | Document tests of the three sites and the layer split | The sites call scope-verify and worker-return, keep the `Pre-dispatch verification`, `Layer 5 recording` and Rule R1 citations, `create-plan-phase.md` names neither `git hash-object` nor `gio trash` | Unit |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- `python3 em-workflow/scripts/check-plugin-invariants.py` passes (its `dispatch_digest_wiring` check covers the edited dispatch sites; run by `tests/test_check_plugin_invariants.py`)
- After the full test run, `em-workflow/scripts/` holds no `__pycache__` directory

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; TS-1 to TS-16 pass |
| SC-2 | All test scenarios pass | `python3 -m unittest discover -s tests` exits 0 |
| SC-3 | Performance meets specified goals (NFR2) | NFR2 item under Performance / Security Verification |
| SC-4 | Security requirements are satisfied | TM-1 to TM-6 items under Performance / Security Verification |
| SC-5 | Documentation is complete | TS-16 and the manual reading of the three sites |
| SC-6 | Code review is completed | Review phase result |
| SC-7 | Same judgment as the replaced procedure for the same input (AC6) | TS-4 to TS-14 pass; manual reading of the three sites |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-4, TS-5, TS-6, TS-7, TS-8, TS-11 |
| FR3 | task0001 | TS-9, TS-10 |
| FR4 | task0002, task0004 | TS-12, TS-13, TS-14 |
| FR5 | task0001, task0002 | TS-2, TS-15 |
| FR6 | task0002, task0003, task0004 | TS-8, TS-12, TS-16 |
| FR7 | task0003, task0004 | TS-16 |
| FR8 | task0001 | TS-7, TS-9, TS-10 |
| NFR1 | task0001, task0002, task0003, task0004 | TS-4, TS-5, TS-6, TS-7, TS-9, TS-10, TS-11, TS-12, TS-13, TS-16 |
| NFR2 | task0001 | TS-1, TS-7 |
| NFR3 | task0001, task0002, task0003, task0004 | TS-1, TS-12, TS-14 |
| NFR4 | task0002 | TS-13, TS-14 |
| NFR5 | task0003, task0004 | TS-16 |

## Manual Testing (E2E Not Possible)
- [ ] Read the rewritten create-spec "Scope verification" section, create-plan section 8 with lines 25-32, and the design step 4-5 side by side with the base revision, and confirm each site reaches the same outcome as before for: a clean pass, a violation without HEAD movement, HEAD movement, an `input_digest` mismatch, a self-write-digest failure, a recheck mismatch, a validator failure and a layer 5 failure.
- [ ] Confirm the design step still runs no `validate-worker-output.py` call and create-plan still passes section 9's canonical invocation (except `--digest-source`, which `worker-return.py` supplies).

## Performance / Security Verification (if applicable)
- NFR2: `compare` hashes and looks up blob ids only for candidate paths and runs no whole-index listing — checked by task0001's recorded-git-invocation test (part of TS-7); `snapshot` reads only extend_only targets (TS-1).
- TM-1: scope judgment of every changed path, declared-set equality, `scope_violation` / `stale` with null `phase_state_write`, removal by the orchestrator — checked by TS-4, TS-5, TS-6, TS-11, TS-12 and the TS-16 assertions on removal and non-adoption.
- TM-2: unsafe targets and roots refused before dispatch, symlink segments (the final one included), unnormalizable declared paths and case-only collisions reported as violations — checked by TS-3 and task0001's AC-5 tests.
- TM-3: extend_only rules for `design-system/tokens.yaml` and the minimal-tier `TASK.md`, uncomparable YAML treated as a violation — checked by TS-9 and TS-10.
- TM-4: return-time recheck of blob id, mode and file type of every self-write path, `stale` on mismatch or when it cannot run — checked by TS-12.
- TM-5: `compare` exits 2 on a snapshot digest mismatch or a missing digest, `worker-return.py` exits 2 on it, and the documents carry the digest from the snapshot into the post-return document written after the return — checked by task0001 AC-7 and task0002 AC-7 tests and the TS-16 assertions.
- TM-6: argument-list subprocesses, end-of-options separators for git, NUL-separated git output, and written paths holding a single quote, a line break or NUL kept out of every command as an artifact-validation failure — checked by task0001 AC-7 and task0002 AC-4 tests (part of TS-13).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-16) | 16 | 16 | 0 | 0 |
| Code quality | 2 | 2 | 0 | 0 |
| Success criteria | 7 | 5 | 0 | 2 |
| Manual reading | 2 | 0 | 0 | 2 |
| Performance (NFR2) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-6) | 6 | 6 | 0 | 0 |
