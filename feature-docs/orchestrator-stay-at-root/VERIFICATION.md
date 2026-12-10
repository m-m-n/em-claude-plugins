# Verification Document: orchestrator-stay-at-root

## Overview
**Feature**: orchestrator-stay-at-root / **SPEC.md**: `feature-docs/orchestrator-stay-at-root/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/orchestrator-stay-at-root/IMPLEMENTATION.md`

`base_commit` below is the value of the implement step in workflow.yaml.

## Build Verification
- Command: none (workflow.yaml has no build command)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, every test passes
- Coverage target: the project measures no coverage. Every scenario below has a test or a command that decides it.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Read develop's SKILL.md and check the rule against a cd into a worktree | The rule, the use of `git -C` and absolute paths, and the single exception for approved commands are present; the same check fails on text with the rule removed | Unit |
| TS-2 | Read Step I.2.a of implement-phase.md | Launch from the project root, return with a separate cd and the precedence are present; the same check fails on text with the precedence removed | Unit |
| TS-3 | Read the orchestrator item of the Verbatim execution rule in command-execution-protocol.md | The return in the directly following Bash call, whatever the outcome, and the precedence are present; the same check fails on text with either one removed | Unit |
| TS-4 | Read the verify phase section of develop's SKILL.md | The same return rule and precedence as in TS-3 are present; the same check fails on text with either one removed | Unit |
| TS-5 | Give the launch guard an implementer launch whose working directory is the integration worktree | The decision is deny; additionalContext holds the root's path, the separate cd and the precedence; the journal has no event | Integration |
| TS-6 | Give the launch guard launches from the project root and from a directory below it | No output; the journal records one `launched` event for each launch | Integration |
| TS-7 | Run `tests/test_cd_prefix_exception_docs.py` | It passes: the verbatim rule and the bans on the cd prefix, environment prefixes, splitting, joining and quoting are still there | Unit |
| TS-8 | Run `tests/test_merge_unverified_exit_doc_contract.py` | It passes: the launch guard's content pin and the comment above it match the changed hook | Unit |
| TS-9 | Run `tests/test_nonterminal_result_develop_skill.py` | It passes with its pinned value unchanged: turn-end items 1 to 8 are unchanged | Unit |
| TS-10 | Check the imports of the added tests and run the full suite | Only standard library imports; every test passes | Integration |

## Code Quality Verification
- Format: none (workflow.yaml has no format command) / Static analysis: none

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | SKILL.md forbids a cd into a worktree for state checks, document reads and git operations, names `git -C` and absolute paths, and has one exception | TS-1 |
| AC2 | implement-phase.md states the launch from the project root, the separate cd back and the precedence | TS-2 |
| AC3 | command-execution-protocol.md and the verify phase of SKILL.md both state the return after any outcome and the precedence | TS-3, TS-4 |
| AC4 | A launch from the integration worktree is denied with the root's path, the separate cd and the precedence in additionalContext | TS-5 |
| AC5 | Removing a rule from a document, or the precedence from the hint, makes a test fail | The negative cases of TS-1 to TS-5 |
| AC6 | The existing cd prefix tests pass and bash_guard.py is unchanged | TS-7; the diff of `em-workflow/hooks/bash_guard.py` between base_commit and the integration tip is empty |
| AC7 | The existing launch guard tests pass; a denied launch leaves no event and an allowed launch leaves one | TS-5, TS-6 |
| AC8 | The content pin equals the sha256 of the changed hook and the comment names the task that set it | TS-8 |
| AC9 | The turn-end pin test passes without a change to its value | TS-9; the diff of `tests/test_nonterminal_result_develop_skill.py` between base_commit and the integration tip is empty |
| AC10 | The added tests import only the standard library and the full suite passes | TS-10 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0002 | TS-1 |
| FR2 | task0002 | TS-2 |
| FR3 | task0002 | TS-3, TS-4 |
| FR4 | task0001 | TS-5 |
| FR5 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-5 |
| NFR1 | task0002 | TS-7 |
| NFR2 | task0001 | TS-5, TS-6 |
| NFR3 | task0001 | TS-8 |
| NFR4 | task0002 | TS-9 |
| NFR5 | task0001, task0002 | TS-10 |

## Manual Testing (E2E Not Possible)

None. Every scenario above is decided by a test or a command.

## Performance / Security Verification (if applicable)
- TM-1: the approved string and the return stay separate Bash calls, and the verbatim rule and its bans stay in the text — TS-3, TS-4 and TS-7 pass, and the diff of `em-workflow/hooks/bash_guard.py` between base_commit and the integration tip is empty
- TM-2: each precedence statement covers only the return to the project root — the precedence checks of TS-2 to TS-5 pass, and they fail on a forged statement that claims precedence without naming the return

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 10 | 10 | 0 | 0 |
| Success criteria | 10 | 10 | 0 | 0 |
| Requirements coverage | 10 | 10 | 0 | 0 |
| Security mitigations (TM-1, TM-2) | 2 | 2 | 0 | 0 |
