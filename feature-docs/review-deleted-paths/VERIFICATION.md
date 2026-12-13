# Verification Document: review-deleted-paths

## Overview
**Feature**: review-deleted-paths / **SPEC.md**: `feature-docs/review-deleted-paths/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/review-deleted-paths/IMPLEMENTATION.md`

## Build Verification
- Command: none (no build step is configured in workflow.yaml `project.components`)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`, run from the repository root
- Expected: exit code 0, with no failure that is not also present at base_commit
- Coverage target: no coverage tool is configured; coverage is judged by the scenario table below and by the Acceptance Criteria of each task plan

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | review-shards.py in diff mode with a file tracked at `diff_base` and removed from the working tree given in `deleted_files`, alone and beside large changed files (`tests/test_review_shards.py`) | exit 0; the path is in `files` and in exactly one shard; `chars` equals the character count of its deletion diff text; it takes part in the split and the cap; the output keeps its eight members and `files` entries hold only `path` and `chars` | Unit |
| TS-2 | review-shards.py with a deleted path that exists (regular file, directory, symlink, dangling symlink, FIFO), lies under a symlinked directory pointing outside `project_root`, is lexically invalid, is duplicated within or across the lists, has an empty diff, or is given in whole-codebase mode or in a repository with no commit; the existing case with a missing `changed_files` path (`tests/test_review_shards.py`) | exit 2 with empty stdout in every case; the missing `changed_files` path is still rejected | Unit |
| TS-3 | The Workspace document helper sends `deleted_files`; an input document without `deleted_files` and one with an unknown member (`tests/test_review_shards.py`) | every existing case runs with six members; both malformed documents give exit 2 | Unit |
| TS-4 | A temporary git repository whose base commit holds files and whose next commit deletes one and renames another: the two develop-driven Phase R0 enumeration commands, then review-shards.py given both lists (`tests/test_review_shards.py`) | the deleted file and the rename's old path are in `deleted_files`, the rename's new path in `changed_files`; review-shards.py exits 0 and every path of both lists is in the manifest | Integration |
| TS-5 | Document wording tests for review-phase.md (`tests/test_review_phase_deleted_files.py`) and for review-protocol.md and review-evaluation-contract.md (`tests/test_review_deleted_files_reviewer_inputs.py`), each with copies whose pinned phrases are broken | the shipped documents pass every check; each broken copy fails its check | Unit |
| TS-6 | A temporary git repository with rename detection on in its own configuration: an unchanged rename committed after the base, given with its old and new paths to the develop-driven Phase R0 step 3 review command taken from review-phase.md, and an unchanged rename staged in the working tree, given the same way to the standalone command (`tests/test_review_phase_deleted_files.py`) | both commands show the old path as a deleted file whose lines are all removed lines; the same commands without the rename-off option show a rename and no deletion of the old path | Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- Import check: review-shards.py and its test module import standard-library modules only (task0001 AC-7)

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | A deleted file in `deleted_files` is measured by its deletion diff and placed in `files` and one shard | TS-1 |
| AC2 | A deleted path that exists in any form gives exit 2 with empty stdout | TS-2 |
| AC3 | A missing `changed_files` path is still rejected | TS-2 |
| AC4 | Empty deletion diff, whole-codebase deleted paths, duplicates across the lists, lexically invalid deleted paths and deleted paths under an outside-pointing symlinked directory give exit 2 | TS-2 |
| AC5 | An input document without `deleted_files` or with an unknown member gives exit 2 | TS-3 |
| AC6 | The enumeration commands and review-shards.py complete on a repository with a committed deletion, and the deleted path is in the manifest | TS-4 |
| AC7 | review-phase.md states the Phase R0 split and checks, `deleted_files` in Phase R2, Phase R3b steps 1 and 7, Phase R4 and the round record, pinned with broken-copy checks | TS-5 (`tests/test_review_phase_deleted_files.py`) |
| AC8 | review-protocol.md and review-evaluation-contract.md define `deleted_files` and state that deleted paths are never Read | TS-5 (`tests/test_review_deleted_files_reviewer_inputs.py`) |
| AC9 | test_review_shards, test_review_phase_shard_dispatch, test_review_phase_coverage_record and test_review_coverage pass under the updated pins and helper | the Test Verification command; these four modules show no failure |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002 | TS-4, TS-5 |
| FR2 | task0002, task0004 | TS-5, TS-6 |
| FR3 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| FR4 | task0002, task0003, task0004 | TS-5 |
| FR5 | task0002, task0003, task0004 | TS-5 |
| FR6 | task0002 | TS-5 |
| FR7 | task0002 | TS-5 |
| NFR1 | task0001, task0002 | TS-2, TS-5 |
| NFR2 | task0001 | TS-1, TS-2 |
| NFR3 | task0001 | TS-1 |
| NFR4 | task0001, task0002, task0003, task0004 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6 (each task's test record shows its new tests failing before the change) |

## E2E Testing
Not applicable: the project has no E2E framework (workflow.yaml `e2e_test_command` is empty).

## Manual Testing (E2E Not Possible)
- [ ] Read-through on the integrated tree: follow `deleted_files` in `em-workflow/references/review-phase.md` from Phase R0 step 2 through Phase R2, R3a, R3b, R4 and the Phase R5 record, and confirm no step requires a deleted path to be a regular file or to be Read
- [ ] Field agreement: the six input members named in Phase R2's measurement paragraph match the members review-shards.py accepts (its usage text), and the field name `deleted_files` is spelled the same in review-phase.md, review-protocol.md and review-evaluation-contract.md
- [ ] Wording agreement: the never-Read rule in review-protocol.md and review-evaluation-contract.md says the same thing, and review-phase.md cites it rather than restating it differently

## Performance / Security Verification (if applicable)
- TM-1: review-shards.py rejects lexically invalid, duplicated and whole-codebase deleted paths before any `git` run. Checked by task0001 AC-3 (exit 2, empty stdout, no `git` run observed).
- TM-2: review-shards.py requires each deleted path to be reported as not existing without following symlinks, and its real path to stay inside `project_root`, before any read or `git` run. Checked by task0001 AC-2 (regular file, directory, symlink, dangling symlink, FIFO and outside-pointing symlinked directory cases; the FIFO case ends within the call timeout).
- TM-3: the content-count fallback never applies to a deleted path. Checked by task0001 AC-4 (empty deletion diff and commitless repository give exit 2 without counting content).
- TM-4: Phase R0 step 3 applies the same character rejection to deleted paths and builds `diff_cmd_quoted` from both lists with the same `printf %q` quoting and command form, aborting on a violation. Checked by task0002 AC-2 (document test with broken-copy checks). The command runs with rename detection off, so the old path of a rename shows as a deletion. Checked by task0004 AC-1 and AC-2 (document test with broken-copy checks; TS-6).
- TM-5: Phase R0 step 3 requires nothing to exist at a deleted path and its real path to stay under `project_root`, and aborts before any dispatch without a round record. Checked by task0002 AC-2 (document test with broken-copy checks).
- TM-6: reviewers and the evaluator never Read a deleted path and review it through the diff. Checked by task0003 AC-2 and AC-4 (document test with broken-copy checks). When the diff of a deleted path is missing or holds content other than the deletion, a reviewer does not review that content and states it in its summary, and the evaluator does not use it as evidence; review-phase.md states that the command reads the working tree at run time and cites those rules. Checked by task0004 AC-3 to AC-5 (document test with broken-copy checks).
- TM-7: the Phase R3b step 1 existence-check exemption applies only to a `file` in the round's orchestrator-held `deleted_files`, and the lexical check still applies. Checked by task0002 AC-5 (document test with broken-copy checks).
- TM-8: the Phase R4 candidate gate stays `file ∈ changed_files`, so a finding on a deleted path is never an auto-fix candidate. Checked by task0002 AC-5 (document test with broken-copy checks).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-6) | 6 | 6 | 0 | 0 |
| Code quality (imports) | 1 | 1 | 0 | 0 |
| SPEC success criteria (AC1 to AC9) | 9 | 9 | 0 | 0 |
| Security (TM-1 to TM-8) | 8 | 8 | 0 | 0 |
| Manual checks | 3 | 0 | 0 | 3 |
