# Verification Document: destructive-guard-quoted-heredoc-in-substitution

## Overview
**Feature**: destructive-guard-quoted-heredoc-in-substitution / **SPEC.md**: `feature-docs/destructive-guard-quoted-heredoc-in-substitution/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier, one task, no file declared by more than one task) / **THREAT-MODEL.md**: `feature-docs/destructive-guard-quoted-heredoc-in-substitution/THREAT-MODEL.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the hook is a Python script with no build step)
- Expected: not applicable

## Test Verification
- Command: `python3 em-workflow/hooks/tests/run-destructive-guard.py`
- Expected: exit code 0, every case reported as passing
- Coverage target: not measured. The suite is a table of command strings with expected verdicts; coverage is judged by the scenarios below.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Case-table case of the reported form: `./em-workflow/scripts/run_codex_exec.sh readonly -C <path>` with one double-quoted command-substitution argument running `cat` on a heredoc delimited by `'PROMPT'`, whose body holds several recursive-delete examples such as a command substitution followed by `/../tmp/scratch` | allow | Unit (case table) |
| TS-2 | Case-table case `./x.sh <<'EOF'` with body `git reset --hard HEAD` (heredoc fed straight to an extension-suffixed script's stdin) | deny, unchanged | Unit (case table) |
| TS-3 | Existing case `timeout 10 bash -c "$(cat <<'EOF' ...)"` with body `git reset --hard HEAD` (line 437 of the base-commit case table) | deny, unchanged; the case itself is not altered | Unit (case table) |
| TS-4 | Full run of `python3 em-workflow/hooks/tests/run-destructive-guard.py` | exit 0; every existing and added case passes | Integration |
| TS-5 | Added by the plan for NFR1: inspection of the `em-workflow/hooks/destructive-guard.py` diff | the added branch reads only the command string and values derived from it, starts no process, evaluates nothing and opens no file; SHELL_SINK, SINK_WORD_RE and DATA_COMMANDS definitions are unchanged | Inspection |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured
- The case table stays valid for the runner: a malformed case stops the run, so TS-4 covers it.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | FR1-FR3 are implemented and tested | Functional Requirements Coverage below; TS-1, TS-2 and TS-4 pass |
| SC-2 | TS-1 to TS-4 all pass | TS-4 run exits 0 and reports the TS-1, TS-2 and TS-3 cases as passing |
| SC-3 | SPEC.md AC1-AC3 are met | AC1 by TS-1; AC2 by the TS-1 and TS-2 cases being present in the case table; AC3 by TS-3 and TS-4 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 passes with allow |
| FR2 | task0001 | TS-2, TS-3 and TS-4 pass; the TM-1 control cases pass (see Performance / Security Verification) |
| FR3 | task0001 | TS-1 and TS-2 cases are present; the TS-1 case fails against the base-commit hook (see Performance / Security Verification) |
| NFR1 | task0001 | TS-5 |
| NFR2 | task0001 | TS-2, TS-3 and TS-4 pass; the case-table diff only adds entries |

## Manual Testing (E2E Not Possible)
- [ ] TS-5: read the `em-workflow/hooks/destructive-guard.py` diff and confirm the TS-5 expected result.

## Performance / Security Verification (if applicable)
- FR3 order check: run `python3 em-workflow/hooks/tests/run-destructive-guard.py` with the path of a base-commit copy of `em-workflow/hooks/destructive-guard.py` (the hooks directory as of the implement step's base commit, placed outside the repository with its sibling modules). The TS-1 case fails there with verdict deny and reason ID `rm-root`.
- TM-1: the exemption applies only to the FR1 shape, and every FR2 shape keeps its base-commit verdict — checked in two parts. (1) The case table holds one control case per FR2 shape in the nested form (unquoted delimiter, host command outside DATA_COMMANDS, quote-split outer sink word `b"a"s"h"`, host output piped into a shell inside the substitution), and these, the TS-2 case and the TS-3 case all pass in TS-4. (2) In the base-commit run of the FR3 order check, the only failing cases are the allow cases added for FR1, so every control case's pinned verdict is the base verdict.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 5 | 4 | 0 | 1 |
| Success criteria | 3 | 3 | 0 | 0 |
| FR3 order check | 1 | 1 | 0 | 0 |
| Security (TM-1) | 1 | 1 | 0 | 0 |
