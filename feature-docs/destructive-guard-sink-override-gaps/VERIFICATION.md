# Verification Document: destructive-guard-sink-override-gaps

## Overview
**Feature**: destructive-guard-sink-override-gaps / **SPEC.md**: `feature-docs/destructive-guard-sink-override-gaps/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/destructive-guard-sink-override-gaps/IMPLEMENTATION.md`

## Build Verification
- Command: none (Python; `project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with base_commit
- Coverage target: not set (no coverage tooling in `project.components`)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | The six AC-1 forms and the function-local `local PATH=` form are deny cases in `em-workflow/hooks/tests/destructive-guard-cases.json` (FR1, FR6) | Every case denies | Unit (hook case) |
| TS-2 | The two AC-2 forms are deny cases (FR3, FR6) | Every case denies | Unit (hook case) |
| TS-3 | The two AC-3 deny forms are deny cases and the `GIT_AUTHOR_DATE=$(date -R)` form is an allow case (FR4, FR6) | The deny forms deny; the `GIT_AUTHOR_DATE` form allows | Unit (hook case) |
| TS-4 | The eight AC-4 deny forms are deny cases; the `export EDITOR=vim` form and the editor setting with a Python body are cases with the base verdict (FR2, FR6) | The deny forms deny; the other two keep the base verdict | Unit (hook case) |
| TS-5 | `python3 em-workflow/hooks/tests/run-destructive-guard.py` runs every case, and every command of the case table is judged by the base and the current hook (FR7, NFR5) | Every case passes; every verdict change is checked | Integration |
| TS-6 | The existing ~60KB input case is judged (NFR3) | A verdict within the runner's 10-second limit | Performance |
| TS-7 | The AC-2 forms with a skipped-word command substitution in the eval payload (`TAG=$(date) cat`), with the construct before and after the heredoc chunk, are deny cases; the forms with no sink word or no construct are allow cases (FR3, FR6; review round 1, 46f5c10f10cf6d84) | The deny forms deny; the allow forms allow | Unit (hook case) |
| TS-8 | A data command word preceded by a command substitution (`$(printf 'bash -s') cat`) is a deny case; the forms with no sink in the chunk are allow cases, and the Python form keeps the base verdict (FR4, FR6; review round 1, ea1dbaae443dca44) | The deny forms deny; the allow forms allow; the Python form keeps the base verdict | Unit (hook case) |

The integration run covers more than the SPEC forms above. Each scenario's
full case list, with the reading paths of FR6 (prefix assignment, standalone
statement, declaration-builtin argument, `builtin` prefix, another chunk,
`&&` / `;` successor), is in `tasks/task0001.md`, Test Notes.
The case lists of TS-7 and TS-8 are in `tasks/task0002.md`, Test Notes.

## Code Quality Verification
- Format: none (`format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The AC-1 forms deny, and the function-local form still denies | TS-1 cases in the runner |
| AC-2 | The AC-2 forms deny | TS-2 cases in the runner |
| AC-3 | The AC-3 deny forms deny; the `GIT_AUTHOR_DATE` form allows | TS-3 cases in the runner |
| AC-4 | The AC-4 deny forms deny; `export EDITOR=vim` allows; the editor setting with a Python body keeps the base verdict | TS-4 cases in the runner; the base comparison |
| AC-5 | SPEC.md states that 7e700e9f9906edc7 is resolved, with grounds, and lists the residual risks (a) to (c) | Manual: read SPEC.md Resolved Findings and Accepted residual risk |
| AC-6 | The runner passes every case; no existing deny or ask case is gone and no existing verdict changed; every base-to-current verdict change matches AC-1 to AC-4 | TS-5: the runner on the current hook; the runner on the base_commit copy fails only the new cases marked as changing from base; the base entries of the case table are unchanged |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-4 |
| FR3 | task0001, task0002 | TS-2, TS-7 |
| FR4 | task0001, task0002 | TS-3, TS-8 |
| FR5 | (none) | Manual: SPEC.md Resolved Findings |
| FR6 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-7, TS-8; the new deny cases fail on the base_commit copy |
| FR7 | task0001, task0002 | TS-5 |
| FR8 | (none) | Manual: SPEC.md Accepted residual risk |
| NFR1 | task0001, task0002 | Code review: no file-system access, no evaluation added |
| NFR2 | task0001, task0002 | Code review: no import outside the standard library |
| NFR3 | task0001, task0002 | TS-6 |
| NFR4 | task0001, task0002 | Changed-files check (Manual Testing) |
| NFR5 | task0001, task0002 | TS-5 |

## E2E Testing
- Command: `python3 em-workflow/hooks/tests/run-destructive-guard.py` (`project.components.main.e2e_test_command`)
- [ ] Every case of the case table passes against the current hook, none by timeout
- [ ] Run against the base_commit copy of `em-workflow/hooks/` (in a temporary directory outside the repository, with the hook's sibling modules), the runner fails exactly the new cases that `tasks/task0001.md` marks [C] and `tasks/task0002.md` marks [C] or [C*] as changing from base, and no existing case

## Manual Testing (E2E Not Possible)
- [ ] SPEC.md Resolved Findings states that 7e700e9f9906edc7 is resolved by the unified lexer, with its grounds (FR5)
- [ ] SPEC.md Security Considerations, Accepted residual risk, lists (a) to (c) (FR8)
- [ ] Every verdict change found by the base comparison matches the intent of AC-1 to AC-4 (NFR5)
- [ ] Outside `feature-docs/` and `test-docs/`, the only files changed from base_commit are `em-workflow/hooks/destructive-guard.py` and `em-workflow/hooks/tests/destructive-guard-cases.json` (NFR4)
- [ ] The entries of the case table at base_commit are all present, unchanged and in order, before the new block (FR7)
- [ ] No import outside the standard library and no file-system access or evaluation is added to the hook (NFR1, NFR2)

## Performance / Security Verification (if applicable)
- NFR3: every case, the existing ~60KB input case included, is judged within the runner's 10-second limit (TS-6)
- TM-1: A PATH assignment through `declare` / `typeset` / `readonly` or behind a `builtin` / `command` chain counts as a command-name override — checked by the TS-1 deny cases and the TS-1 allow pins in the runner
- TM-2: An editor setting whose value matches a sink or holds a command substitution makes the command's data heredocs undetermined — checked by the TS-4 deny cases, and by the TS-4 allow pins and base-verdict cases in the runner
- TM-3: A body made undetermined by a substitution construct, or parked before one, is re-scanned once a sink word appears in any chunk, whatever the processing order — checked by the TS-2 deny cases (both orders, parked bodies) and the TS-2 allow pins in the runner
- TM-4: A skipped word holding a command substitution makes a non-sink data command word undetermined — checked by the TS-3 deny cases, and by the TS-3 allow pins and the Python base-verdict case in the runner
- TM-5: The added steps are linear and each parked body is queued at most once — checked by the runner reporting no timeout (TS-6) and by code review of the added loops
- TM-3 (review round 1, 46f5c10f10cf6d84): A body that the FR4 skipped-word substitution test downgrades from data is re-scanned by the substitution-construct re-scan as a data body is, in either chunk order — checked by the TS-7 deny cases and the TS-7 allow pins in the runner
- TM-4 (review round 1, ea1dbaae443dca44): A command substitution passed over before a non-sink data command word makes that command word undetermined — checked by the TS-8 deny cases, and by the TS-8 allow pins and the Python base-verdict case in the runner

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-8) | 8 | 8 | 0 | 0 |
| Repository tests | 1 | 1 | 0 | 0 |
| E2E (runner, current and base copy) | 2 | 0 | 2 | 0 |
| Manual checks | 6 | 0 | 0 | 6 |
| Performance / security (NFR3, TM-1 to TM-5, review round 1 TM-3 and TM-4) | 8 | 8 | 0 | 0 |
| Total | 25 | 17 | 2 | 6 |
