# Verification Document: heredoc-stdin-guard-dquote-subst

## Overview
**Feature**: heredoc-stdin-guard-dquote-subst / **SPEC.md**: `feature-docs/heredoc-stdin-guard-dquote-subst/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/heredoc-stdin-guard-dquote-subst/IMPLEMENTATION.md` / **THREAT-MODEL.md**: `feature-docs/heredoc-stdin-guard-dquote-subst/THREAT-MODEL.md`

## Build Verification
- Command: none. `project.components.main.build_command` is empty, because the hook is a Python script with no build step.
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest tests.test_heredoc_stdin_guard`
- Expected: exit code 0, and every test passes
- Command: `python3 -m unittest discover -s tests` (the project test command)
- Expected: no new failure compared with the implement step's base commit
- Coverage target: not measured. Coverage is judged by the scenarios below and by the parsing-path case enumeration in task0001's plan.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `echo "$(cat)"` | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-2 | `echo "$(cat > /tmp/x)"` | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-3 | `` echo "`cat`" `` | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-4 | `echo "$(tee /tmp/out.txt)"` | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-5 | `echo "'$(cat)'"` | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-6 | `echo "$(echo "$(cat)")"` (nested) | rewritten | Unit (BARE_READER_COMMANDS) |
| TS-7 | `X="$(sort < /tmp/a)"`, then `cat > /tmp/out.txt` on the next line | rewritten; the `<` inside the substitution is not a leading redirection | Unit (BARE_READER_COMMANDS) |
| TS-8 | Heredoc of the form `git commit -m "$(cat <<'EOF'`, then body lines holding `don't` and `"`, then `EOF`, then `)"` | rewritten; the body is skipped and its quotes do not break the structure | Unit (BARE_READER_COMMANDS) |
| TS-9 | `echo "$(cat /tmp/in.txt)"` | not rewritten | Unit (NOT_BARE_READER_COMMANDS) |
| TS-10 | `echo` of a double-quoted substitution in which `cat` receives a pipe from `echo a` | not rewritten | Unit (NOT_BARE_READER_COMMANDS) |
| TS-11 | `echo "$(cat 0<<< x)"` | not rewritten | Unit (NOT_BARE_READER_COMMANDS) |
| TS-12 | `cat "$(ls)"` and `cat "$(git rev-parse --show-toplevel)/README.md"` | not rewritten | Unit (NOT_BARE_READER_COMMANDS) |
| TS-13 | `echo "\$(cat)"`, `echo '$(cat)'` and `echo "<(cat)"` | not rewritten | Unit (NOT_BARE_READER_COMMANDS) |
| TS-14 | `echo "$((1 + 2))"` alone, and the same line followed by `cat > /tmp/out.txt` on the next line | The first is not rewritten. The second is rewritten, which shows that the arithmetic expansion is read without an exception | Unit (both lists) |
| TS-15 | `echo "$(cat)` (unclosed double quote) | no output, exit code 0 | Unit (UNDECIDABLE_COMMANDS) |
| TS-16 | The rewritten command of `echo "$(cat)"`, run by bash with stdin left open and never written to | finishes within the time limit with exit code 0 | Integration |
| TS-17 | Added by the plan for NFR1: a full run of the test module, plus a comparison of its case lists and test methods with the base commit | exit code 0; every case and test method from the base commit is present and unaltered | Unit + Inspection |
| TS-18 | Added by the plan for NFR3 (SPEC.md AC7): every command of the three case lists, fed to a base-commit copy of the hook and to the current hook | Every command whose verdict differs contains a command substitution inside double quotes. The differing commands are listed in the verify record | Integration (scripted comparison) |
| TS-19 | Added by the plan for FR6 and TM-2: `echo "$(cat`, `` echo "`cat" ``, a heredoc without its terminator inside a double-quoted substitution, and `echo "$(echo "$(cat)"` | each gives no output and exit code 0 within the time limit | Unit (UNDECIDABLE_COMMANDS) |
| TS-20 | Added by the plan for NFR2: inspection of the hook's diff | The diff adds no import, starts no process, has no file or network access, writes nothing to stderr and adds no permission decision. The rewrite output form is unchanged | Inspection |
| TS-21 | Added by the plan for NFR3: the parsing-path case enumeration in task0001's plan (Design section) | every enumerated case is in the case list that matches its expected verdict, and passes | Unit + Inspection |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | Passing the reproduction payload outputs an updatedInput (hookEventName `PreToolUse`) whose command is the original, prefixed with `exec < /dev/null` and a newline | TS-1; the module's rewrite assertion checks the full output shape |
| AC2 | The rewritten command finishes without waiting when stdin is left open and nothing is written to it | TS-16 |
| AC3 | `echo "$(cat > /tmp/x)"` and `` echo "`cat`" `` are rewritten | TS-2, TS-3 |
| AC4 | `BARE_READER_COMMANDS` holds cases with command substitutions inside double quotes, and the tests confirm they are rewritten | TS-1 to TS-8, TS-21 |
| AC5 | `NOT_BARE_READER_COMMANDS` holds cases with input, and the tests confirm they are not rewritten | TS-9 to TS-14, TS-21 |
| AC6 | `python3 -m unittest tests.test_heredoc_stdin_guard` passes in full | TS-17 |
| AC7 | Between the base-commit hook and the current hook, the only verdict changes involve command substitutions inside double quotes | TS-18 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-4, TS-5, TS-6, TS-8, TS-9, TS-10, TS-11, TS-14, TS-16, TS-21 |
| FR2 | task0001 | TS-3, TS-21 |
| FR3 | task0001 | TS-12, TS-21 |
| FR4 | task0001 | TS-7, TS-21 |
| FR5 | task0001 | TS-13, TS-21 |
| FR6 | task0001 | TS-15, TS-19 |
| FR7 | task0001 | TS-1 to TS-13, TS-16 |
| NFR1 | task0001 | TS-17 |
| NFR2 | task0001 | TS-14, TS-20 |
| NFR3 | task0001 | TS-18, TS-21 |

## Manual Testing (E2E Not Possible)
- [ ] TS-17, inspection half: compare `BARE_READER_COMMANDS`, `NOT_BARE_READER_COMMANDS` and the test methods with the base commit. Nothing is removed or altered.
- [ ] TS-20: read the diff of `em-workflow/hooks/heredoc-stdin-guard.py` and confirm the TS-20 expected result.
- [ ] TS-21, inspection half: confirm that each case enumerated in task0001's plan is in the list that matches its expected verdict.

## Performance / Security Verification (if applicable)
- NFR3 comparison (TS-18) procedure:
  1. Write the hook file as of the implement step's base commit (`workflow.implement.base_commit` in workflow.yaml) to a temporary location outside the repository.
  2. Take every command string in `BARE_READER_COMMANDS`, `NOT_BARE_READER_COMMANDS` and `UNDECIDABLE_COMMANDS` at the integration tip.
  3. Feed each command to both copies as a Bash PreToolUse payload, and record each verdict ("rewrite" or "no output", per IMPLEMENTATION.md, Shared Components, Rewrite verdict).
  4. List every command whose verdict differs.

  Expected: each listed command contains a command substitution inside double quotes, and every command without one has the same verdict in both copies.
- TM-1: a bare cat / tee or a heredoc inside a command substitution within double quotes is detected. Checked by TS-1 to TS-8 and the rewrite cases of TS-21 passing, and by TS-16 finishing without waiting.
- TM-2: the reading finishes on nested, unbalanced and unclosed substitutions inside double quotes. Checked by TS-15 and TS-19, each giving no output and exit code 0 within the time limit of the module's guard runner. The nesting cases of TS-21, TS-6 included, also finish within the same limit.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-21) | 21 | 20 | 0 | 3 (TS-17 and TS-21 inspection halves, TS-20; TS-17 and TS-21 are counted in both columns) |
| Success criteria (AC1 to AC7) | 7 | 7 | 0 | 0 |
| NFR3 comparison | 1 | 1 | 0 | 0 |
| Security (TM-1, TM-2) | 2 | 2 | 0 | 0 |
