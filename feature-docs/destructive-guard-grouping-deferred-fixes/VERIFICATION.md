# Verification Document: destructive-guard-grouping-deferred-fixes

## Overview
**Feature**: destructive-guard-grouping-deferred-fixes / **SPEC.md**: `feature-docs/destructive-guard-grouping-deferred-fixes/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/destructive-guard-grouping-deferred-fixes/IMPLEMENTATION.md`

This document covers the integrated verification, run on the integration branch after every task is merged. Task-level acceptance criteria live in `tasks/task0001.md` to `tasks/task0006.md`.

## Build Verification
- Command: none. Both components in `workflow.yaml` (`hooks` and `main`) have an empty build command.
- Expected: not applicable.

## Test Verification
- Command (hooks): `python3 em-workflow/hooks/tests/run-destructive-guard.py`. Expected: every row passes, and the exit code is 0.
- Command (main): `python3 -m unittest discover -s tests`. Expected: no new failure compared with the implement base commit (`implement.base_commit` in `workflow.yaml`). This includes the test-docs record checks.
- Coverage target: not applicable. The project measures no coverage, and the case table is the test of record for the hook.

### Integrated base-versus-current comparison (NFR2)
Steps:
1. Take `em-workflow/hooks/destructive-guard.py` and `em-workflow/hooks/merge_pr_allow.py` as of `implement.base_commit`.
2. Place them side by side in one scratch directory outside the repository.
3. Run the runner with the integrated case table, passing the path of that base hook copy.

Expected results:
- The integrated hook passes every row, so the rows that fail against the base copy are exactly the case inputs whose verdict changed.
- Every failing row is a row this feature added, and some task's test record shows it as red at base.
- No pre-existing row fails against the base copy.

Then feed every entry of the SPEC command list in IMPLEMENTATION.md to the integrated hook. Each entry must get exactly the verdict SPEC.md expects.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Rows for the case word that is escaped, follows a quoted time, or follows a wrapper and a bang, with a recursive delete after the or-list operator, plus their reading-path rows (FR1, FR14) | Every row gets its expected verdict, the four SPEC commands deny; pre-existing escaped-word rows unchanged | Unit |
| TS-2 | Rows with a quoted (single or double) or escaped esac as the first pattern alternative, plus reading-path rows (FR2, FR14) | Deny; the pre-existing rows for an esac in a later alternative and for a case with no item keep their verdicts | Unit |
| TS-3 | Rows for an opening parenthesis fused with an input or output redirect (four commands) and the two arithmetic-case commands, plus reading-path rows (FR3, FR14) | Three deny and the copy into the configuration ask; both arithmetic-case commands deny; pre-existing arithmetic and function-definition rows unchanged | Unit |
| TS-4 | Rows for the parenthesis spellings, brace and subshell bodies, hyphenated names in both definition forms, and the quoted parenthesis pair as data, plus reading-path rows (FR4, FR5, FR14) | Every definition row deny; the quoted-pair echo row allow | Unit |
| TS-5 | Row for the subshell around a bash -c payload with a substitution-prefixed fd redirect that desynchronises the parallel lists, plus reading-path rows (FR6, FR14) | Deny, the same as the form without the parentheses | Unit |
| TS-6 | Rows for a closing parenthesis followed by the clobber or duplicate-output redirect, with and without a blank, and the fd duplicate and close forms (FR7, FR14) | Configuration targets ask, the transcript target deny, the fd duplicate and close forms allow | Unit |
| TS-7 | Rows for tar extract and directory abbreviations, TAR_OPTIONS assignments, remove-files, and the archive output of create, append and update modes (FR8, FR9, FR14) | Every write into the configuration ask; the existing create, list and pipeline allow rows stay allow | Unit |
| TS-8 | Rows for an eval with a numeric argument (deny and allow forms) and for lexing-failure commands with a trailing fi or done argument or a wrapper before a group (FR10, FR11, FR12, FR14) | The eval delete deny, the eval copy from a transcript allow, every fallback row deny | Unit |
| TS-9 | Rows for a quoted or escaped item terminator inside a case body followed by a recursive delete, three commands (FR14) | Deny | Unit |
| TS-10 | The runner and the unittest suite on the integrated branch, plus the integrated base-versus-current comparison above (NFR1, NFR2, NFR3, NFR5) | Runner exits 0; unittest shows no new failure compared with the implement base commit; every changed verdict is a feature row recorded red at base; no row times out | Integration |

## Code Quality Verification
- Format: none configured (`workflow.yaml` has an empty format command for both components).
- Static analysis: none configured. `tests/test_destructive_guard_command_substitution.py` checks that the hook stays standard-library-only and free of subprocess and filesystem-probe calls.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | FR1 commands deny | Runner rows of TS-1 |
| AC-2 | FR2 commands deny | Runner rows of TS-2 |
| AC-3 | FR3 commands deny or ask as listed, arithmetic-case commands deny | Runner rows of TS-3 |
| AC-4 | FR4 commands deny, quoted pair allow | Runner rows of TS-4 |
| AC-5 | FR5 commands deny | Runner rows of TS-4 |
| AC-6 | FR6 command deny | Runner row of TS-5 |
| AC-7 | FR7 commands ask, deny or allow as listed | Runner rows of TS-6 |
| AC-8 | FR8 commands ask, tar allow rows unchanged | Runner rows of TS-7 |
| AC-9 | FR9 commands ask, tar allow rows unchanged | Runner rows of TS-7 |
| AC-10 | FR10 commands deny and allow | Runner rows of TS-8 |
| AC-11 | FR11 commands deny | Runner rows of TS-8 |
| AC-12 | FR12 command deny | Runner rows of TS-8 |
| AC-13 | Prior feature documents classify cp and ln under (c) in the diagram, risk table and glossary, matching FR2 | Manual Testing item 1 |
| AC-14 | Case table holds the rows of every stable_id, labels carrying the stable_id | Read the labels of the appended rows; every stable_id in the SPEC command list appears |
| AC-15 | Runner and unittest green, no pre-existing row deleted or changed | TS-10; the prefix-digest tests in the unittest suite |
| AC-16 | Every changed verdict between base and current hooks listed and intended | TS-10 integrated comparison; the task test records |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-2 |
| FR3 | task0002 | TS-3 |
| FR4 | task0003 | TS-4 |
| FR5 | task0003 | TS-4 |
| FR6 | task0004 | TS-5 |
| FR7 | task0002 | TS-6 |
| FR8 | task0005 | TS-7 |
| FR9 | task0005 | TS-7 |
| FR10 | task0004 | TS-8 |
| FR11 | task0006 | TS-8 |
| FR12 | task0006 | TS-8 |
| FR13 | none (amended by the planner at create-plan) | Manual Testing item 1 |
| FR14 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-1 to TS-9 |
| NFR1 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-10 |
| NFR2 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-10 |
| NFR3 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-10 |
| NFR4 | task0001, task0002, task0003, task0004, task0005, task0006 | Manual Testing item 2 |
| NFR5 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-10 |

## Manual Testing (E2E Not Possible)
- [ ] 1. FR13: In `feature-docs/destructive-guard-write-target-scoping/SPEC.md`, the write-target diagram lists the cp / ln last positional or `-t` value under (c), and (d) holds only rsync, git clone, tar `-C` (extract mode only), unzip `-d`, curl `-o` and wget `-O`. In `feature-docs/destructive-guard-write-target-scoping/REQUIREMENTS.md`, the risk-table row on write-target omissions and the glossary entry for the write-target path set place the cp / ln destination under (c) and leave only the command-specific destinations under (d). Both match FR2 of those documents.
- [ ] 2. NFR4: The feature diff against the implement base commit adds no import outside the Python standard library to the hook or the tests. It changes neither `em-workflow/.claude-plugin/plugin.json` nor `.claude-plugin/marketplace.json`.

## Performance / Security Verification (if applicable)
- NFR3: no row exceeds the runner's per-evaluation limit of 10 seconds. A timeout fails the row, so a green TS-10 runner run is the check.
- TM-1: a case is opened or closed only by a plain reserved word; a wrapper or quoted time keeps the rest plain; an open pattern is dropped at a list operator. Checked by the TS-1, TS-2 and TS-9 rows (deny) on the integrated hook.
- TM-2: a fused opening parenthesis plus redirect is read as opener and redirect, with arithmetic and function pairs unsplit. Checked by the TS-3 rows on the integrated hook.
- TM-3: the clobber and duplicate-output redirects after a closing parenthesis put their path target in the write-target set. Checked by the TS-6 ask and deny rows on the integrated hook.
- TM-4: function definitions are recognised for every unquoted parenthesis spelling, both body kinds and every default-mode name, and their bodies are checked. Checked by the TS-4 deny rows on the integrated hook.
- TM-5: the parallel-list shaper never hands the payload extraction a word list that starts with a removed grouping token. Checked by the TS-5 row on the integrated hook.
- TM-6: eval words and redirects are handed over separately, so a digit word stays a word. Checked by the TS-8 eval deny row on the integrated hook.
- TM-7: tar abbreviations, TAR_OPTIONS, remove-files and the archive output of the create, append and update modes reach the write-target set. Checked by the TS-7 ask rows on the integrated hook.
- TM-8: the fallback strips a trailing fi or done only after a leading compound keyword, and alternates wrapper and grouping stripping. Checked by the TS-8 fallback rows on the integrated hook.
- TM-9: no allow form regresses. Checked by every allow row (the quoted parenthesis pair, the fd duplicate and close, the eval copy, the tar allow rows), by every pre-existing row passing, and by the integrated base-versus-current comparison listing only intended changes.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-10) | 10 | 10 | 0 | 0 |
| Success criteria (AC-1 to AC-16) | 16 | 15 | 0 | 1 |
| Requirements coverage (FR1 to FR14, NFR1 to NFR5) | 19 | 17 | 0 | 2 |
| Performance (NFR3) | 1 | 1 | 0 | 0 |
| Security mitigations (TM-1 to TM-9) | 9 | 9 | 0 | 0 |
| Manual testing items | 2 | 0 | 0 | 2 |
