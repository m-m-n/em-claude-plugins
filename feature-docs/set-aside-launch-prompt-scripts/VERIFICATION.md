# Verification Document: set-aside-launch-prompt-scripts

## Overview
**Feature**: set-aside-launch-prompt-scripts / **SPEC.md**: `feature-docs/set-aside-launch-prompt-scripts/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/set-aside-launch-prompt-scripts/IMPLEMENTATION.md`

This document covers the integrated verification run after every task has
merged into the integration branch. Task-level acceptance criteria live in
`tasks/task0001.md` to `tasks/task0004.md`.

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the
  project is Python scripts and Markdown).
- Expected: not applicable.

## Test Verification
- Command: `python3 -m unittest discover -s tests` (run from the
  integration worktree root).
- Expected: exit code 0, or no failure that is not also present at
  `implement.base_commit` (compare by test id).
- Coverage target: every scenario below has at least one test; no line
  coverage tool is used in this repository.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Set-aside with both sources present | Worktree moved to `retired/T-1`, branch renamed to `retired/T-1`, uncommitted change survives; result `set_aside`, exit 0 | Unit |
| TS-2 | Set-aside with only the branch, and with only the worktree | Only the remaining source moves; `{n}` skips names already used by a ref or an entry | Unit |
| TS-3 | Set-aside with neither source | Result `nothing`, no git write runs | Unit |
| TS-4 | `retired` parent is a symlink to a directory, a dangling symlink, or a regular file | Result `failed`, `failed_op` names the parent check, no `{n}` chosen, nothing created or moved | Unit |
| TS-5 | Worktree move fails (locked worktree) | Result `failed`, `git_message` holds git's text, branch not renamed | Unit |
| TS-6 | Move succeeds, branch rename fails | Result `failed` with `retired_name` set | Unit |
| TS-7 | Observe mode in the four states | `both_present` true only with both sources; nothing changes | Unit |
| TS-8 | Record mode over journals with no event, last `failed` / `launched` / `merged`, no journal, and an unresolvable helper | The helper's outcome, or `error` as data with exit 1 | Unit |
| TS-9 | build-launch-prompt over a clean task, control characters in the worktree path, bad plan values, 0 / 1 / many components, forging data values | A prompt in the current structure, or `{rejected: [T], reason}` with exit 1 | Unit |
| TS-10 | Script output passed unchanged to the three queue hooks | Each hook acts on the genuine task id and worktree path | Integration |
| TS-11 | Doc-contract tests of the shortened prose | `both_present` routing, set-aside-task.py calls, rejected leading to abort, and the no-forced-operation statements are pinned, each with a negative proof on the pre-change text | Integration |
| TS-12 | New call lines | Each expanded, shell-escaped call line passes `destructive-guard.py` and `interpreter-mismatch-guard.py` with `CLAUDE_BATCH` removed and set | Integration |

Test modules expected on the integrated result:
`tests/test_set_aside_task.py` (TS-1 to TS-8), `tests/test_build_launch_prompt.py`
(TS-9, TS-10), `tests/test_set_aside_script_docs.py` and
`tests/test_launch_prompt_script_docs.py` (TS-11, TS-12), plus the existing
doc-contract modules the documentation tasks re-pinned.

## Code Quality Verification
- Format: none (`format_command` is empty).
- Static analysis: none configured.
- Hygiene:
  1. Starting with no `em-workflow/scripts/__pycache__`, run
     `python3 -m unittest tests.test_set_aside_task tests.test_build_launch_prompt`;
     afterwards no `__pycache__` directory exists under
     `em-workflow/scripts/`.
  2. After the full test run, every file under
     `em-workflow/scripts/__pycache__` is also left there by the same full
     run at `implement.base_commit`, starting with no
     `em-workflow/scripts/__pycache__` (compare by file name), and no file
     name there starts with `set-aside-task.` or `build-launch-prompt.`.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Set-aside mode returns the four-key result, runs the steps in order, stops at the first failure, and never runs a forced form or `worktree remove` | TS-1 to TS-6 (task0001 AC-1 to AC-4) |
| AC-2 | Observe mode reports `both_present` correctly and changes nothing | TS-7 |
| AC-3 | Record mode calls the helper once and reports its result; errors are data; the set-aside mode never writes the journal | TS-8, task0001 AC-4 |
| AC-4 | build-launch-prompt prints the current structure or `{rejected: [T], reason}`; the validator functions are loaded, not re-implemented | TS-9, TS-10 |
| AC-5 | Resume guard routes by `both_present`; the launch prose passes output verbatim and aborts on rejection; the terminal / non-terminal record rule and route-back's no-record rule are kept | TS-11 |
| AC-6 | The shortened prose still states that no forced operation runs | TS-11 |
| AC-7 | Script tests exist and were observed failing before the scripts | The `red` records in `test-docs/set-aside-launch-prompt-scripts/task0001.tests.yaml` and `task0002.tests.yaml` |
| AC-8 | workflow-schema.md, implement-phase.md and the helper's docstring name the record mode as the caller | TS-11 |

### Functional Requirements Coverage
Requirement IDs are hyphen-less (`FR1`, `NFR2`) and must string-match the
workflow.yaml `requirements` keys and the SPEC.md numbering exactly —
traceability checks compare these as literal strings.

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 to TS-6 |
| FR2 | task0001 | TS-7 |
| FR3 | task0001 | TS-8 |
| FR4 | task0003 | TS-8 (record outcomes), TS-11 (record timing and route-back no-record rule in prose) |
| FR5 | task0003 | TS-11 |
| FR6 | task0003 | TS-11 |
| FR7 | task0002 | TS-9 |
| FR8 | task0004 | TS-11 |
| FR9 | task0003 | TS-11 |
| NFR1 | task0001, task0003, task0004 | TS-1, TS-5, TS-6 (git argument lists), TS-11 (prose statements) |
| NFR2 | task0002, task0004 | TS-9, TS-10 |
| NFR3 | task0001, task0002 | TS-1 to TS-9, with the red records of the two script tasks |
| NFR4 | task0003, task0004 | TS-12 |
| NFR5 | task0001, task0002 | TS-1 to TS-10 run under `python3 -m unittest discover -s tests` with standard-library imports only |
| NFR6 | none | Manual check below (no scenario covers it) |

## E2E Testing
None: the repository has no E2E framework (SPEC.md Test Scenarios).

## Manual Testing (E2E Not Possible)
- [ ] Read the shortened Step I.2.a (Resume guard, set-aside paragraph,
      Launch prompt paragraph) and Step I.2.c route-back cleanup end to end
      and confirm they read as SPEC.md AC-5 states, without dangling
      references to removed paragraphs.
- [ ] Confirm the integrated diff against `implement.base_commit` changes
      no `version` in any `.claude-plugin/plugin.json` and none in
      `.claude-plugin/marketplace.json` (NFR6).
- [ ] Confirm `references/batch-terminal-line.md` and
      `references/phases/create-plan-phase.md` still find "Control-character
      check" and "Plan-path check" in Step I.2.a of the integrated
      implement-phase.md.

## Performance / Security Verification (if applicable)
- Performance: not applicable (SPEC.md Performance Optimization).
- TM-1: identity lines first, every data value one ASCII-escaped JSON literal, worktree paths with Cc / U+2028 / U+2029 rejected — checked by task0002 AC-2, AC-3 and the hook run of AC-6 (TS-9, TS-10).
- TM-2: the four plan-path rules with the validator's own functions — checked by task0002 AC-4 (TS-9).
- TM-3: no launch for any task when one is rejected, a non-zero exit or an unresolvable script counts as rejection — checked by task0004 AC-1 and AC-3 (TS-11).
- TM-4: rejection `reason` is fixed text that echoes no input value, and the prose treats it as data — checked by task0002 AC-7 and task0004 AC-6.
- TM-5: parent check before `{n}` — checked by task0001 AC-2 (TS-4).
- TM-6: argument shape checks with exit 2 and no side effect — checked by task0001 AC-7 and task0002 AC-7.
- TM-7: no forced git argument and no deletion in the script, and the prose forbids forced or other git commands in its place — checked by task0001 AC-4 and task0003 AC-4.
- TM-8: `git_message` and `error` are data in the prose — checked by task0003 AC-4.
- TM-9: own-directory resolution of the helper, the validator and `merge-task.sh`, and Step I.0 step 4 resolution of the scripts — checked by task0001 AC-6, task0002 AC-7, task0003 AC-6 and task0004 AC-5.
- TM-10: shell-escaped call lines that pass both guards with `CLAUDE_BATCH` removed and set — checked by task0003 AC-6 and task0004 AC-5 (TS-12).
- TM-11: the set-aside mode never writes the journal; the record mode runs the helper once without a launch identity, only for non-terminal Step I.2.a failures and never from route-back — checked by task0001 AC-4 and AC-6 and task0003 AC-2 and AC-3 (TS-8, TS-11).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Unit test scenarios | 9 (TS-1 to TS-9) | 9 | 0 | 0 |
| Integration test scenarios | 3 (TS-10 to TS-12) | 3 | 0 | 0 |
| Code quality | 1 | 1 | 0 | 0 |
| SPEC acceptance criteria | 8 | 8 | 0 | 0 |
| Requirements coverage | 15 | 14 | 0 | 1 |
| Manual checks | 3 | 0 | 0 | 3 |
| Security (TM-1 to TM-11) | 11 | 11 | 0 | 0 |
