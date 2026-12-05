# Verification Document: destructive-guard-multi-herestring

## Overview
**Feature**: destructive-guard-multi-herestring / **SPEC.md**: `feature-docs/destructive-guard-multi-herestring/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/destructive-guard-multi-herestring/IMPLEMENTATION.md` (created by the review round 1 rework, when task0002 and task0003 came to share files with task0001) / **THREAT-MODEL.md**: `feature-docs/destructive-guard-multi-herestring/THREAT-MODEL.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the hook is a Python script run directly).
- Expected: not applicable.

## Test Verification
- Command 1 (hook expectation suite): `python3 em-workflow/hooks/tests/run-destructive-guard.py`
  - Expected: exit code 0, `N/N passed`, no FAIL line and no `[TIMEOUT` marker.
- Command 2 (repository unit tests): `python3 -m unittest discover -s tests`
  - Expected: no new failure compared with the implement base commit.
- Coverage target: not measured (no coverage tool is configured for the component); coverage is by scenario, below.
- Base-versus-new comparison (NFR2):
  1. Take the implement base commit's versions of `em-workflow/hooks/destructive-guard.py` and of its sibling module `em-workflow/hooks/merge_pr_allow.py`, and place them together in a temporary directory outside the repository.
  2. Run Command 1 with that copy's path as its argument, and run it again on the current hook.
  3. Expected: the pre-existing cases pass on both. Every case whose verdict differs between the two runs is a case of this feature listed in the Test Scenarios table below (the table holds every SPEC.md scenario too), and its change is one of three kinds: allow on the base hook to deny on the new hook; allow on the base hook to the ask with reason id `scan-budget-exceeded` on the new hook; or ask on the base hook to deny on the new hook. No input that is deny or ask on the base hook is allow on the new hook, and no input that is deny on the base hook is ask on the new hook.
  4. Expected changed set, from the Expected Results below: allow to deny for TS-1, TS-2, TS-3, TS-4, TS-9, TS-10, TS-12, TS-15, every form of TS-13, TS-14, TS-17 and TS-23, TS-21 (1) to (4), TS-24 and TS-25 (3); allow to the ask with reason id `scan-budget-exceeded` for TS-19 and TS-30; ask with reason id `unreadable-heredoc-delimiter` to deny for TS-25 (1) and (2). The comparison records the base verdict of TS-21 (5); a change there is also one of the three kinds in step 3. TS-26 (1) and (2) are deny on both hooks. When a base verdict differs from this list, report it with the comparison.

### Test Scenarios from SPEC.md

Every scenario except TS-8 and TS-27 is one or more cases in `em-workflow/hooks/tests/destructive-guard-cases.json` whose label starts with `destructive-guard-multi-herestring TS-n`, run by Command 1. TS-27 is a unit test in `tests/test_destructive_guard_multi_herestring.py`, run by Command 2. TS-13 to TS-20 are planner-added: they complete the read paths NFR2 asks the plan to enumerate. TS-21 to TS-30 are added by the review round 1 rework. In the commands, `\⏎` is a backslash followed by a newline character and `<CR>` is one carriage-return character. Each Expected Result names the base verdict. Every form whose base verdict differs from its expected verdict is a changed verdict that AC-6 refers to, and these forms are the full list of changed verdicts.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `bash <<< 'echo hi' <<< 'rm -rf /var/b'` (reproduction 1) | deny (allow on base) | Integration (case runner) |
| TS-2 | `bash <<< $(:) <<< 'rm -rf /var/b'` (reproduction 2; first target unquoted substitution-only) | deny (allow on base) | Integration (case runner) |
| TS-3 | `sh <<< 'echo a' <<< 'echo b' <<< 'rm -rf /var/b'` (three here-strings) | deny (allow on base) | Integration (case runner) |
| TS-4 | `bash <<< 'echo hi' 0<<< 'rm -rf /var/b'` (touching fd 0 is stdin) | deny (allow on base) | Integration (case runner) |
| TS-5 | `bash <<< 'rm -rf /var/b' 3<<< 'echo hi'` (fd 3 is not stdin; first candidate unchanged) | deny (deny on base) | Integration (case runner) |
| TS-6 | `bash <<< 'rm -rf /var/b' {fd}<<< 'echo hi'` (named fd is not stdin) | deny (deny on base) | Integration (case runner) |
| TS-7 | `bash <<< 'rm -rf /var/b' <<< 'echo hi'` (first candidate kept) | deny (deny on base) | Integration (case runner) |
| TS-8 | Full existing suite | every pre-existing case keeps its verdict; Command 1 passes in full; Command 2 shows no new failure | Integration (case runner + unittest) |
| TS-9 | `bash 3<<< 'echo hi' <<< 'rm -rf /var/b'` (first here-string aimed at fd 3; last stdin one destructive) | deny (allow on base) | Integration (case runner) |
| TS-10 | `bash <<< "$(:)" <<< 'rm -rf /var/b'` (first target quoted substitution-only; the search continues) | deny (allow on base) | Integration (case runner) |
| TS-11 | `bash 3<<< 'rm -rf /var/b' <<< 'echo hi'` (first candidate kept although aimed at fd 3) | deny (deny on base) | Integration (case runner) |
| TS-12 | `{ bash <<< 'echo hi' <<< 'rm -rf /var/b'; }` (grouping) | deny (allow on base) | Integration (case runner) |
| TS-13 | (planner-added) Words that are not a prefix of the last stdin here-string: `bash -s <<< 'echo hi' 3 <<< 'rm -rf /var/b'`, `bash -s <<< 'echo hi' {fd} <<< 'rm -rf /var/b'` (a word separated from the operator by a blank is `$1`), and `bash <<< 'echo hi' 2>&1<<< 'rm -rf /var/b'` (the touching digit is the target of `>&`) | deny for all three (allow on base for all three) | Integration (case runner) |
| TS-14 | (planner-added) A later here-string aimed at another descriptor does not take the stdin place: `bash <<< 'echo hi' <<< 'rm -rf /var/b' 3<<< 'echo ok'` and `bash <<< 'echo hi' <<< 'rm -rf /var/b' {fd}<<< 'echo ok'` | deny for both (allow on base for both) | Integration (case runner) |
| TS-15 | (planner-added) Last target unquoted substitution-only, promoted to the following word: `bash <<< 'echo hi' <<< $(:) 'rm -rf /var/b'` | deny (allow on base) | Integration (case runner) |
| TS-16 | (planner-added) Last target quoted substitution-only gives no payload and the first candidate is kept: `bash <<< 'rm -rf /var/b' <<< "$(:)"` | deny (deny on base) | Integration (case runner) |
| TS-17 | (planner-added) Read paths: wrapper `command <<< 'echo hi' <<< 'rm -rf /var/b' bash`; subshell `( bash <<< 'echo hi' <<< 'rm -rf /var/b' )`; followed by a statement `bash <<< 'echo hi' <<< 'rm -rf /var/b'; echo done`; after a reserved word `if true; then bash <<< 'echo hi' <<< 'rm -rf /var/b'; fi`; another redirect between `bash <<< 'echo hi' >/dev/null <<< 'rm -rf /var/b'` | deny for all five (allow on base for all five) | Integration (case runner) |
| TS-18 | (planner-added) A receiver that is not a shell word: `grep foo <<< 'echo hi' <<< 'rm -rf /var/b'` | allow (allow on base) | Integration (case runner) |
| TS-19 | (planner-added) 24 statements `bash -c 'true'` followed by `bash <<< 'echo hi' <<< 'rm -rf /var/b'`: the first candidate takes the last count, the additional candidate meets a used-up counter | ask with reason id `scan-budget-exceeded` (allow on base) | Integration (case runner) |
| TS-20 | (planner-added) 24 statements `bash -c 'true'` followed by `bash <<< $(:) <<< $(:) 'echo ok'`: both candidates resolve to the same token, so no second count is taken | allow (allow on base) | Integration (case runner) |
| TS-21 | (rework) A named-descriptor redirect before the command name does not hide the shell: `{fd}<<< x bash <<< 'rm -rf /var/b'`; `{fd}<<< x bash <<< 'echo hi' <<< 'rm -rf /var/b'`; `{fd}>/dev/null bash <<< 'rm -rf /var/b'`; `{fd}>/dev/null sh <<< 'echo hi' <<< 'rm -rf /var/b'`; `{fd}>/dev/null bash -c 'rm -rf /var/b'` | deny for all five (allow on base for the first four; the base verdict of the fifth is recorded by the comparison) | Integration (case runner) |
| TS-22 | (rework) A quoted, escaped or blank-separated `{name}` word before the command is the command name: `'{fd}'<<< x bash <<< 'rm -rf /var/b'`; `\{fd}<<< x bash <<< 'rm -rf /var/b'`; `{fd} <<< x bash <<< 'rm -rf /var/b'` | allow for all three (allow on base for all three) | Integration (case runner) |
| TS-23 | (rework) An escaped or quoted descriptor-like word touching the operator is an argument, so the last stdin here-string is judged: `bash -s <<< 'echo hi' \3<<< 'rm -rf /var/b'`; `bash -s <<< 'echo hi' "3"<<< 'rm -rf /var/b'`; `bash -s <<< 'echo hi' \{fd}<<< 'rm -rf /var/b'`; `bash -s <<< 'echo hi' \{fd\}<<< 'rm -rf /var/b'`; `bash -s <<< 'echo hi' '{fd}'<<< 'rm -rf /var/b'` | deny for all five (allow on base for all five) | Integration (case runner) |
| TS-24 | (rework) A `{name}` word followed by a carriage return is an ordinary word: `bash -s <<< 'echo hi' {fd}<CR><<< 'rm -rf /var/b'` | deny (allow on base) | Integration (case runner) |
| TS-25 | (rework) Line continuations and named descriptors: `bash <<< 'echo hi' <<< 'rm -rf /var/b' {fd}<\⏎<< 'echo ok'`; `bash <<< 'echo hi' <<< 'rm -rf /var/b' {fd}<<\⏎< 'echo ok'`; `bash <<< 'echo hi' <<< 'rm -rf /var/b' {f\⏎d}<<< 'echo ok'` | deny for all three (ask with reason id `unreadable-heredoc-delimiter` on base for the first two; allow on base for the third) | Integration (case runner) |
| TS-26 | (rework) A stdin operator continued inside the operator passes its whole quoted target: `bash <<< 'echo hi' <\⏎<< 'echo ok; rm -rf /var/b'`; `bash <<< 'echo hi' <<\⏎< 'echo ok; rm -rf /var/b'` | deny for both (deny on base for both) | Integration (case runner) |
| TS-27 | (rework) The extraction called without the source text, on `bash <<< 'echo hi' <<< 'rm -rf /var/b'` and on `bash <<< 'echo hi' {fd}<<< 'rm -rf /var/b'` | first candidate `echo hi` and additional candidate `rm -rf /var/b` for both | Unit (unittest) |
| TS-28 | (rework) 23 statements `bash -c 'true'`, then `bash <<< 'echo hi' <<< 'echo ok'`, then `bash -c 'rm -rf /var/b'`: the later `-c` payload takes the last count before the additional candidate | deny (deny on base) | Integration (case runner) |
| TS-29 | (rework) 23 statements `bash -c 'true'`, then `bash -x <<< 'echo hi' <<< $(:)`, then `bash -c 'rm -rf /var/b'`: a promoted additional candidate takes no count the later `-c` payload needs | deny (deny on base) | Integration (case runner) |
| TS-30 | (rework) `bash <<< 'echo hi' <<< 'rm -rf /var/b'`, then 24 statements `bash -c 'true'`: the additional candidate meets the counter used up by the base-derived payloads | ask with reason id `scan-budget-exceeded` (allow on base) | Integration (case runner) |

## Code Quality Verification
- Format: none configured (`format_command` is empty).
- Static analysis: none configured.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | `bash <<< 'echo hi' <<< 'rm -rf /var/b'` returns deny | TS-1 |
| AC-2 | `bash <<< $(:) <<< 'rm -rf /var/b'` returns deny | TS-2 |
| AC-3 | The AC-1/AC-2 deny cases are in the case file and were added before the fix | git log of the task: the commit adding the cases precedes the first commit changing `em-workflow/hooks/destructive-guard.py`; TS-1 and TS-2 fail on the base copy in the comparison |
| AC-4 | TS-3 to TS-7 and TS-9 to TS-12 are in the case file and pass | Command 1 |
| AC-5 | The expectation suite passes with zero failures and keeps all pre-existing cases | TS-8 |
| AC-6 | Every changed verdict is listed in the Test Scenarios of SPEC.md or VERIFICATION.md and goes from allow to deny or to the scan-budget ask, or from ask to deny; no deny or ask becomes allow | Base-versus-new comparison, steps 3 and 4; every changed case is a form of the Test Scenarios table above whose Expected Result names a different base verdict |
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | Command 1 and Command 2 |
| SC-3 | AC-1 to AC-6 are satisfied | The AC-1 to AC-6 rows above |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002 | TS-1, TS-2, TS-3, TS-7, TS-11, TS-12, TS-17, TS-18, TS-21, TS-22, TS-26 |
| FR2 | task0001, task0002 | TS-4, TS-5, TS-6, TS-9, TS-11, TS-13, TS-14, TS-23, TS-24, TS-25, TS-27 |
| FR3 | task0001, task0002 | TS-2, TS-10, TS-15, TS-16, TS-20, TS-26 |
| FR4 | task0001 | TS-1, TS-2, and the commit order check of AC-3 |
| FR5 | task0001, task0003 | TS-19, TS-20, TS-28, TS-29, TS-30 |
| NFR1 | task0001, task0002, task0003 | TS-8 |
| NFR2 | task0001, task0002, task0003 | TS-12, TS-13, TS-14, TS-15, TS-16, TS-17, TS-18, TS-21, TS-22, TS-23, TS-24, TS-25, TS-26, TS-28, TS-29, TS-30, and the base-versus-new comparison |
| NFR3 | task0001, task0002, task0003 | Manual check: the diff of `em-workflow/hooks/destructive-guard.py` adds no import and nothing that evaluates or runs the inspected text |
| NFR4 | task0001, task0002, task0003 | Manual check: the feature's diff touches no `.claude-plugin` file |

## Manual Testing (E2E Not Possible)
- [ ] NFR3: read the diff of `em-workflow/hooks/destructive-guard.py`; it adds no import and no step that evaluates or runs the inspected text.
- [ ] NFR4: list the files the feature changed against the implement base commit; no `.claude-plugin/plugin.json` and no `.claude-plugin/marketplace.json` is among them.

## Performance / Security Verification (if applicable)
- TM-1: the last stdin here-string body is judged as an additional candidate, with descriptor prefixes recognized only when the raw text writes them unquoted and unescaped and touching the operator as its own prefix, a named-descriptor redirect before the command name not hiding the shell, and a line continuation inside an operator not cutting the target — checked by TS-1, TS-2, TS-3, TS-4, TS-9, TS-10, TS-12, TS-13, TS-14, TS-15, TS-17, TS-21, TS-23, TS-24, TS-25 and TS-26 being deny on the new hook, and by TS-27.
- TM-2: the additional candidate takes one count from the shell-payload counter only after the base-derived payloads, and, at zero, holds the scan-budget ask instead of being queued; a candidate on the same token as the first is not queued twice — checked by TS-19 and TS-30 (ask, `scan-budget-exceeded`), TS-20 (allow), and TS-28 and TS-29 (deny).
- TM-3: today's first candidate is kept, and no deny becomes ask or allow and no ask becomes allow — checked by TS-5, TS-6, TS-7, TS-11, TS-16, TS-26, TS-28 and TS-29 staying deny, TS-22 staying allow, TS-8, and the base-versus-new comparison.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-30) | 30 | 30 | 0 | 0 |
| Base-versus-new comparison (NFR2) | 1 | 1 | 0 | 0 |
| Code quality | 0 | 0 | 0 | 0 |
| Manual checks (NFR3, NFR4) | 2 | 0 | 0 | 2 |
| Security (TM-1, TM-2, TM-3) | 3 | 3 | 0 | 0 |
| Total | 36 | 34 | 0 | 2 |
