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
| TS-17 | The worker changes the ignore rules: reorders rules or removes a negation, adds an ignore file inside a newly ignored directory, creates a nested repository there, or adds a case-variant ignore file under case-insensitive mode; or removes a rule that hid a pre-existing file | Every path the worker created is in the change set and judged; a pre-existing file exposed by the removed rule is a violation with removal `retain`, never `untracked` or `staged` | Unit |
| TS-18 | A new file outside the permitted scope, added to the index or not | Removal `staged` when it has an index entry, `untracked` when it has none | Unit |
| TS-19 | During the window the worker changes git control state outside the worktree of a linked worktree (configuration, exclude file, hooks content or execute bit), switches or detaches HEAD at the same commit, or relies on the assume-unchanged or skip-worktree bit | `compare` exits 2 for control state and HEAD reference changes; a flagged path's content change is in the change set; setting a flag is a violation with removal `tracked` | Unit |
| TS-20 | tokens.yaml with integer keys, keys holding `.` and an empty-string key | Added keys ok; a removed or changed existing key, a key moved beneath an empty-string or dotted key, and an integer key replaced by the equal string key are violations | Unit |
| TS-21 | `compare` over more changed files than one hashing chunk, and over symlinks | Hashing processes bounded by the chunk count; change-set entries equal to one-by-one hashing; symlink blob ids computed without a git process | Unit |
| TS-22 | `worker-return.py` with absolute in-worktree, `./`-prefixed, `a//b` and duplicate `written_artifacts` paths, unusable paths, and a null or absent list | Same acceptance as `compare`: `ok` with one record per distinct normalized path; unusable paths are `unsafe_path`; null or absent is empty | Integration |
| TS-23 | An artifact's content differs while layer 5 reads it and is restored before the recheck | `stale` with `recheck_mismatch`, `phase_state_write` null; otherwise each recorded sha256 is that of the bytes the recheck read | Integration |
| TS-24 | `phase-state.py upsert-many` with the records of `phase_state_write`, and the two recording sites | One replacement for all records or none (file bytes unchanged on `protocol_error`); both sites store the recording with one call and cite one failure rule | Integration |
| TS-25 | Document tests of the dispatch order, the abandoned dispatch and the removal kinds | The committed dispatch-time write precedes `snapshot`, nothing is written from the snapshot until the comparison, an abandoned run moves to `failed`, and the removal step handles `staged` and `retain` | Unit |
| TS-26 | `snapshot` over a tracked file carrying the assume-unchanged or skip-worktree bit whose working-tree content, mode or file type was changed before the snapshot; and over a skip-worktree path absent from the working tree | Exit 1 with the path in `refusals` and the worktree, index and refs unchanged; the absent path is not refused; only present flagged paths are hashed | Unit |
| TS-27 | `compare` where the stage-0 index entry of a changed path disagrees with what its action allows while the working tree looks permitted: a symlink staged at a `create` or `replace_own` target, an `amend_other_feature` target deleted from the index or staged as a symlink, a conflict stage | Each is a violation; index and working tree both permitted keeps today's verdict | Unit |
| TS-28 | A new index entry for a path ignored at the snapshot (rule sources changed or not), and an index entry beneath a symlink segment | Removal `unstage`, never `staged` or `retain`; an exposed path without an index entry keeps `retain`; a new non-ignored indexed path keeps `staged` | Unit |
| TS-29 | `compare` and `worker-return.py` over a run with permitted changes, with and without violations, for every verdict and with a failure field set | `compare` lists every non-violating changed path once in `rollback` with its removal; `worker-return.py` returns that list unchanged on every exit 0; a `compare` output without a well-formed `rollback` is an exit 2 | Integration |
| TS-30 | `worker-return.py` and `phase-state.py upsert-many` for a create-plan return that declares other-feature document fixes | `phase_state_write` holds one `other_feature_doc_fix` record per declared fix between the artifact records and the `worker_run` record; one `upsert-many` stores them in `other_feature_doc_fixes`; restating them is `noop`; the kind is a `protocol_error` outside a create-plan file | Integration |
| TS-31 | `snapshot` with a generated `design-system/tokens.yaml` of 2,000 nested tokens, and with sparse-checkout paths | The serialized snapshot is at most twice the byte size of that `tokens.yaml`; each flagged path appears once; every tokens.yaml judgment of TS-9 and TS-20 is unchanged | Unit |
| TS-32 | Document tests of the precheck order | A read-only `snapshot` precheck precedes the dispatch-time write; its refusal or error aborts with nothing written or committed; the pinned `snapshot` follows the commit; "Abandoned dispatch" covers only the pinned snapshot and `Pre-dispatch verification` | Unit |
| TS-33 | Document tests of the handling of a result that is not adopted | The removal step defines `unstage` and the parent-segment check before any working-tree removal; `stale`, `scope_violation` and a failure field undo `violations` and `rollback`; a failure field moves the run to `failed`; `stale` records `discarded_stale` and syncs with `integration-refresh.py` before any re-dispatch | Unit |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- `python3 em-workflow/scripts/check-plugin-invariants.py` passes (its `dispatch_digest_wiring` check covers the edited dispatch sites; run by `tests/test_check_plugin_invariants.py`)
- After the full test run, `em-workflow/scripts/` holds no `__pycache__` directory

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; TS-1 to TS-33 pass |
| SC-2 | All test scenarios pass | `python3 -m unittest discover -s tests` exits 0 |
| SC-3 | Performance meets specified goals (NFR2) | NFR2 item under Performance / Security Verification |
| SC-4 | Security requirements are satisfied | TM-1 to TM-6 items under Performance / Security Verification |
| SC-5 | Documentation is complete | TS-16 and the manual reading of the three sites |
| SC-6 | Code review is completed | Review phase result |
| SC-7 | Same judgment as the replaced procedure for the same input (AC6) | TS-4 to TS-14, TS-20 and TS-22 pass; manual reading of the three sites |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0006, task0008, task0013, task0018, task0019 | TS-1, TS-2, TS-3, TS-19, TS-26, TS-31, TS-32 |
| FR2 | task0001, task0005, task0006, task0009, task0014, task0015 | TS-4, TS-5, TS-6, TS-7, TS-8, TS-11, TS-17, TS-18, TS-19, TS-27, TS-28, TS-29 |
| FR3 | task0001, task0007 | TS-9, TS-10, TS-20 |
| FR4 | task0002, task0004, task0010, task0011, task0016, task0017 | TS-12, TS-13, TS-14, TS-22, TS-23, TS-24, TS-29, TS-30 |
| FR5 | task0001, task0002, task0005, task0006, task0012, task0013, task0015, task0020 | TS-2, TS-15, TS-17, TS-18, TS-26, TS-28, TS-33 |
| FR6 | task0002, task0003, task0004, task0012, task0016, task0019, task0020 | TS-8, TS-12, TS-16, TS-25, TS-29, TS-32, TS-33 |
| FR7 | task0003, task0004, task0011, task0012, task0017, task0019, task0020, task0021 | TS-16, TS-24, TS-25, TS-30, TS-32, TS-33 |
| FR8 | task0001 | TS-7, TS-9, TS-10 |
| NFR1 | task0001, task0002, task0003, task0004, task0005, task0007, task0010, task0014, task0021 | TS-4, TS-5, TS-6, TS-7, TS-9, TS-10, TS-11, TS-12, TS-13, TS-16, TS-17, TS-20, TS-22, TS-27 |
| NFR2 | task0001, task0005, task0006, task0009, task0013, task0015, task0018 | TS-1, TS-7, TS-21, TS-26, TS-28, TS-31 |
| NFR3 | task0001, task0002, task0003, task0004 | TS-1, TS-12, TS-14 |
| NFR4 | task0002, task0010, task0016, task0017 | TS-13, TS-14, TS-29, TS-30 |
| NFR5 | task0003, task0004, task0011, task0012, task0019, task0020 | TS-16, TS-25, TS-32, TS-33 |

## Manual Testing (E2E Not Possible)
- [ ] Read the rewritten create-spec "Scope verification" section, create-plan section 8 with lines 25-32, and the design step 4-5 side by side with the base revision, and confirm each site reaches the same outcome as before for: a clean pass, a violation without HEAD movement, HEAD movement, an `input_digest` mismatch, a self-write-digest failure, a recheck mismatch, a validator failure and a layer 5 failure.
- [ ] Confirm the design step still runs no `validate-worker-output.py` call and create-plan still passes section 9's canonical invocation (except `--digest-source`, which `worker-return.py` supplies).

## Performance / Security Verification (if applicable)
- NFR2: `compare` hashes and looks up blob ids only for candidate paths and runs no whole-index listing — checked by task0001's recorded-git-invocation test (part of TS-7); `snapshot` reads only extend_only targets (TS-1); hashing processes grow with the chunk count, not the candidate count (TS-21); the ignore-rule and index-flag checks hash nothing beyond candidate and flagged paths (task0005 AC-5, task0006 AC-5); `snapshot` hashes only present flagged paths (TS-26); the snapshot grows with the size of the extend_only sources (TS-31).
- TM-1: scope judgment of every changed path, declared-set equality, `scope_violation` / `stale` with null `phase_state_write`, removal by the orchestrator — checked by TS-4, TS-5, TS-6, TS-11, TS-12 and the TS-16 assertions on removal and non-adoption; writes hidden by changed ignore rules, staged new files, git control state outside the worktree, HEAD reference changes and index flags — checked by TS-17, TS-18, TS-19 and TS-25; pre-existing edits under index flags refused before the dispatch — checked by TS-26; index-side kind changes — checked by TS-27; index entries of possibly pre-existing files and of paths beneath a symlink undone without touching the working tree, and every write of a result that is not adopted undone before the next dispatch — checked by TS-28, TS-29 and TS-33; the clean check before the orchestrator's own dispatch-time commit — checked by TS-32.
- TM-2: unsafe targets and roots refused before dispatch, symlink segments (the final one included), unnormalizable declared paths and case-only collisions reported as violations — checked by TS-3 (case collisions with existing names and at parent segments included, task0008) and task0001's AC-5 tests.
- TM-3: extend_only rules for `design-system/tokens.yaml` and the minimal-tier `TASK.md`, uncomparable YAML treated as a violation — checked by TS-9 and TS-10; key paths that keep every level — checked by TS-20.
- TM-4: return-time recheck of blob id, mode and file type of every self-write path, `stale` on mismatch or when it cannot run — checked by TS-12; the recorded sha256 taken from the bytes the recheck read — checked by TS-23.
- TM-5: `compare` exits 2 on a snapshot digest mismatch or a missing digest, `worker-return.py` exits 2 on it, and the documents carry the digest from the snapshot into the post-return document written after the return — checked by task0001 AC-7 and task0002 AC-7 tests and the TS-16 assertions.
- TM-6: argument-list subprocesses, end-of-options separators for git, NUL-separated git output, and written paths holding a single quote, a line break or NUL kept out of every command as an artifact-validation failure — checked by task0001 AC-7 and task0002 AC-4 tests (part of TS-13).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-33) | 33 | 33 | 0 | 0 |
| Code quality | 2 | 2 | 0 | 0 |
| Success criteria | 7 | 5 | 0 | 2 |
| Manual reading | 2 | 0 | 0 | 2 |
| Performance (NFR2) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-6) | 6 | 6 | 0 | 0 |
