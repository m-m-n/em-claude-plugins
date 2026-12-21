# Verification Document: dbracket-unseparated-then-body

## Overview
**Feature**: dbracket-unseparated-then-body / **SPEC.md**: `feature-docs/dbracket-unseparated-then-body/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/dbracket-unseparated-then-body/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml `project.components.main.build_command` is empty; the hook is an interpreted Python script)
- Expected: not applicable

## Test Verification
- Command: `python3 em-workflow/hooks/tests/run-destructive-guard.py && python3 -m unittest discover -s tests`
- Expected: exit code 0
- Coverage target: no coverage measurement is configured; coverage is judged by every requirement below mapping to at least one verification item

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Case-table deny rows with reason IDs for unseparated `then` / `do` / `else` / `elif` bodies, nested forms, statement-head forms and payload paths (REQUIREMENTS.md AC-1, AC-2, AC-3, AC-5, AC-6, AC-7) | Each row's verdict and reason ID equal those of the separated form (`;` before the reserved word); the runner reports no FAIL | Integration (case table) |
| TS-2 | Case-table control rows for forms that are not a closer (REQUIREMENTS.md AC-8) | `echo ]] then git branch -D foo`, `echo [[ x ]] then git branch -D foo` and `echo '[[ x ]] then git branch -D foo'` stay allow; the quoted, escaped, pattern-bracket and CR-stripped forms and the two rm controls keep their base-commit verdict and rule | Integration (case table) |
| TS-3 | statements() unit test (REQUIREMENTS.md AC-4) | For `if [[ true && true ]] then printf ok; fi`, a statement whose shaped command name is `printf` is returned | Unit |
| TS-4 | Unit tests in `tests/test_destructive_guard_args_json.py` (REQUIREMENTS.md AC-9, AC-10) | The nameref form and the harmless `then :` notion form give the same statement kind and judge() result in the unseparated and separated forms; the A4 redirect form and the nested-conditional deny keep their verdicts | Unit |
| TS-5 | Lexer agreement test and rm reason position test (FR3) | The agreement properties hold for every case-table command, the new rows included; rm reasons stay in document order; heredoc placement, carried case state and _statements_in_tail give the same verdict as the separated form | Unit |
| TS-6 | `python3 em-workflow/hooks/tests/run-destructive-guard.py` and `python3 -m unittest discover -s tests` (REQUIREMENTS.md AC-11) | Both exit 0, the existing linearity test and scan-cap tests included | Integration (suite) |
| TS-7 | Case-table rows and unit parity tests for closers read from the shared lexer state: `=~` right-hand sides holding a depth-0 `\|`, a `\|` next to a newline, `;` / `&&` / `]] then` inside parentheses, or a leading `]]`; `esac` read at any stage of a `case` construct, a subshell or arithmetic command as an outer `if` condition and `function a=b()` before an inner `[[ y ]] then` body; an unsettled `]]` candidate before an independent closer (review round 1 findings, task0002) | Each deny form gets the verdict and reason ID of its separated form; a `]] then` inside a regex right-hand side keeps its base-commit verdict; an unsettled candidate followed by an unseparated reserved word gets the stricter of the two readings; the boundary keeps no state tracker of its own beside the layout pass | Unit + Integration (case table) |
| TS-8 | `--args-json` unit tests for verdicts kept from the implement base commit (FR5, FR7; task0002) | A notion mcp-bridge call after an unseparated `then` body that is a nested regex conditional stays deny; inputs whose closing `]]` is spelled with a line continuation and that hold no unseparated reserved word keep their base-commit verdicts; the shared closing scan reports the closer position and the line-continuation fact separately | Unit |
| TS-9 | Case-table rows and unit tests for lexer-pass forms (review round 2 findings, task0003): a `[[` read as an operand inside an open conditional expression before `=~`; a process substitution after a `<` / `>` inside regex parentheses; a pending heredoc with a newline inside regex parentheses; a `case` item terminator spelled with a line continuation; and one row per form fixed by the round 2 auto-fix loops, labelled with its finding's stable_id | Each deny form gets the verdict and reason ID of its separated form (or of the same text with the line continuation removed) and is pinned with rule `git-branch-force-delete` or the rm reason ID; the heredoc body starts after the line on which the regex parentheses close, and a heredoc data line stays allow; a `<` / `>` not followed by `(` records no process-substitution region | Unit + Integration (case table) |

## Code Quality Verification
- Format: none configured (workflow.yaml `format_command` is empty)
- Static analysis: none configured
- Standard library only (NFR2): the imports of `em-workflow/hooks/destructive-guard.py` and of every added or changed test file name only Python standard-library modules

## SPEC.md Compliance

### Success Criteria
IDs are the acceptance criteria of REQUIREMENTS.md section 11.1.

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | `if [[ true ]] then git branch -D foo; fi` is denied with git-branch-force-delete, as its `; then` form is | TS-1 |
| AC-2 | `if [[ true && true ]] then git branch -D foo; fi` is denied with git-branch-force-delete | TS-1 |
| AC-3 | `while [[ true ]] do git branch -D foo; done` and `until [[ false ]] do git branch -D foo; done` are denied with git-branch-force-delete | TS-1 |
| AC-4 | statements() on `if [[ true && true ]] then printf ok; fi` returns a statement whose shaped command name is `printf` | TS-3 |
| AC-5 | The `elif` form and the `else`-inside-`if` form are denied with git-branch-force-delete | TS-1 |
| AC-6 | `if [[ a ]] then if [[ b ]] then git branch -D foo; fi; fi` is denied with git-branch-force-delete | TS-1 |
| AC-7 | `if [[ true ]] then rm -rf /home/user/valuable; fi` gets the same verdict and reason ID as its `; then` form | TS-1 |
| AC-8 | The three `echo` forms stay allow | TS-2 |
| AC-9 | The nameref form in an unseparated `then` body gets the same verdict as its `; then` form | TS-4 |
| AC-10 | `if [[ true && true ]] then :; fi` followed by a notion mcp-bridge call gets the same verdict as the `; then :` form | TS-4 |
| AC-11 | The case table holds the FR6 deny rows, every existing deny / ask row passes, and both test commands pass | TS-6 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002, task0003 | TS-1, TS-3, TS-4, TS-7, TS-9 |
| FR2 | task0001, task0002 | TS-1, TS-7 |
| FR3 | task0001, task0002, task0003 | TS-3, TS-5, TS-7, TS-9 |
| FR4 | task0001, task0002, task0003 | TS-2, TS-7, TS-9 |
| FR5 | task0001, task0002 | TS-4, TS-8 |
| FR6 | task0001, task0003 | TS-1, TS-2, TS-6, TS-9 |
| FR7 | task0001, task0002, task0003 | TS-6, TS-8 |
| NFR1 | task0001, task0002, task0003 | TS-6 (existing linearity test and scan-cap tests) |
| NFR2 | task0001, task0002, task0003 | Code Quality Verification, standard-library check |
| NFR3 | task0001 | Manual Testing, version locations check |
| NFR4 | task0001, task0002, task0003 | TS-6 |

## Manual Testing (E2E Not Possible)
- [ ] The docstring of _args_json_conditional_step describes exactly the branches that remain after the FR5 removal
- [ ] NFR3: the integrated diff changes neither the `version` of `em-workflow/.claude-plugin/plugin.json` nor the `version` of the em-workflow entry in `.claude-plugin/marketplace.json`

## Performance / Security Verification
- NFR1: boundary detection stays linear in command length — the existing linearity test and scan-cap tests pass (TS-6)
- TM-1: an unseparated reserved word ends the statement and the body passes every per-statement check — checked by the TS-1 deny rows, TS-3, the TS-7 deny rows and the TS-9 deny rows
- TM-2: one boundary, shared by every reader — checked by TS-5 (agreement properties over the whole case table, rm reason order, heredoc / case-state / _statements_in_tail parity, statement-table count) and by the TS-9 heredoc-placement and case-terminator tests
- TM-3: only a real closer followed by an unquoted, unescaped reserved word splits — checked by the TS-2 allow and verdict-kept rows and the TS-7 regex right-hand-side control row
- TM-4: the closer decision uses token provenance, so no word leaves its statement through a false split — checked by the two TS-2 rm controls keeping their verdict and rule
- TM-5: only the unreachable safe-side handling is removed — checked by TS-4 (the A4 redirect form and the nested-conditional deny keep their verdicts; notion parity) and TS-8 (nested regex conditional and line-continuation closer forms keep their base-commit verdicts)
- TM-6: detection runs inside the existing pass and the scan caps are unchanged — checked by the existing linearity test in TS-6

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-9) | 9 | 9 | 0 | 0 |
| Code quality (NFR2) | 1 | 0 | 0 | 1 |
| Success criteria (REQUIREMENTS.md AC-1 to AC-11) | 11 | 11 | 0 | 0 |
| Manual testing | 2 | 0 | 0 | 2 |
| Performance (NFR1) | 1 | 1 | 0 | 0 |
| Security (TM-1 to TM-6) | 6 | 6 | 0 | 0 |
