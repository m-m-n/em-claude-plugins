# Feature: heredoc-stdin-guard-dquote-subst

## Overview

`em-workflow/hooks/heredoc-stdin-guard.py` parses command substitutions inside double quotes (`"$(...)"` and `` "`...`" ``) with the same rules as unquoted command substitutions, so that bare cat / tee readers and heredoc operators inside them are detected and the command is rewritten. Requirements: `feature-docs/heredoc-stdin-guard-dquote-subst/REQUIREMENTS.md`.

## Objectives

- An agent that writes a bare cat / tee inside a command substitution within double quotes does not hang waiting on the Bash tool's never-closing stdin.
- heredoc-stdin-guard detects command substitutions inside double quotes the same way it detects unquoted ones.

## Technical Requirements

### Functional Requirements

- **FR1:** Parsing `$(...)` inside double quotes. `em-workflow/hooks/heredoc-stdin-guard.py` parses the span from `$(` inside double quotes to its matching `)` with the same rules as an unquoted command substitution. For the commands inside, it detects, under the same conditions as outside quotes:
  - a bare cat / tee (not the receiving side of a pipe, no stdin redirection of its own, and for cat no file argument other than `-`);
  - a heredoc operator (`<<` / `<<-`, excluding `<<<`).

  Inside the substitution the quoting state starts fresh; when `)` closes the substitution, parsing resumes inside the enclosing double quotes.
- **FR2:** Parsing backquotes inside double quotes. A backquote command substitution inside double quotes (`` "`...`" ``) is parsed like FR1, with the same rules as outside quotes, and the closing backquote returns parsing to inside the double quotes.
- **FR3:** Treatment as an argument of the outer command. A command substitution inside double quotes counts as an argument of the outer command, as it does outside quotes. The outer cat in `cat "$(ls)"` and `cat "$(git rev-parse --show-toplevel)/README.md"` is treated as having input and is not rewritten.
- **FR4:** A redirection inside a substitution is not a leading redirection. A stdin redirection inside a command substitution within double quotes (e.g. `X="$(sort < /tmp/a)"`) is not treated as the script's leading stdin redirection.
- **FR5:** Non-substitutions stay literal. Inside double quotes, an escaped `\$(`, an escaped backquote, `<(` / `>(`, and `$(...)` inside single quotes are still not parsed as command substitutions.
- **FR6:** Unparseable structure is not rewritten. A command whose structure cannot be fully parsed, such as an unclosed double quote or command substitution, still produces no output and exits with code 0.
- **FR7:** Regression tests. Add cases with command substitutions inside double quotes to `BARE_READER_COMMANDS` in `tests/test_heredoc_stdin_guard.py`, and cases with input such as `echo "$(cat /tmp/in.txt)"` to `NOT_BARE_READER_COMMANDS`.

### Non-Functional Requirements

- **NFR1 - Existing verdicts unchanged:** Every existing case in `tests/test_heredoc_stdin_guard.py` passes with its current verdict. No existing case is removed.
- **NFR2 - Existing constraints kept:** The hook imports only the standard library and decides by static analysis only (no external processes, no network, no file writes). It never denies; its output is either a single updatedInput or empty, and its exit code is always 0.
- **NFR3 - Verdict-change verification:** Following "判定ロジックを変えるとき（全ガード共通）" in `.claude/rules/hook-tests.md`, enumerate cases per parsing path at the planning stage, and after implementation feed the same inputs to the base-commit hook and the current hook and check every case whose verdict changed.

## Implementation Approach

### Dependencies

**Internal Dependencies:**
- `feature-docs/heredoc-stdin-guard/SPEC.md`: existing specification of heredoc-stdin-guard (not modified by this feature).

**External Dependencies:**
- None (Python standard library only, per NFR2).

### File Structure

```
em-workflow/hooks/heredoc-stdin-guard.py   # parsing of command substitutions inside double quotes
tests/test_heredoc_stdin_guard.py          # BARE_READER_COMMANDS / NOT_BARE_READER_COMMANDS cases
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/heredoc-stdin-guard-dquote-subst/**`
- `test-docs/heredoc-stdin-guard-dquote-subst/**`

`feature-docs/heredoc-stdin-guard-dquote-subst/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/heredoc-stdin-guard-dquote-subst/**` covers `test-docs/heredoc-stdin-guard-dquote-subst/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/heredoc-stdin-guard-dquote-subst/` directory at all; the declared
`test-docs/heredoc-stdin-guard-dquote-subst/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

Rewritten (`BARE_READER_COMMANDS`):

- [ ] TS-1: `echo "$(cat)"` - rewritten
- [ ] TS-2: `echo "$(cat > /tmp/x)"` - rewritten
- [ ] TS-3: `` echo "`cat`" `` - rewritten
- [ ] TS-4: `echo "$(tee /tmp/out.txt)"` - rewritten
- [ ] TS-5: `echo "'$(cat)'"` - rewritten (single quotes inside double quotes are literal, so the substitution runs)
- [ ] TS-6: `echo "$(echo "$(cat)")"` - rewritten (nested)
- [ ] TS-7: `X="$(sort < /tmp/a)"` followed on the next line by `cat > /tmp/out.txt` - rewritten (the `<` inside the substitution is not a leading redirection)
- [ ] TS-8: heredoc of the form `git commit -m "$(cat <<'EOF'`, body lines containing `don't` and `"`, `EOF`, `)"` - rewritten; the heredoc body is skipped and quotes in the body do not break the structure

Not rewritten (`NOT_BARE_READER_COMMANDS`):

- [ ] TS-9: `echo "$(cat /tmp/in.txt)"` - not rewritten
- [ ] TS-10: `echo "$(echo a | cat)"` - not rewritten
- [ ] TS-11: `echo "$(cat 0<<< x)"` - not rewritten
- [ ] TS-12: `cat "$(ls)"`, `cat "$(git rev-parse --show-toplevel)/README.md"` - not rewritten
- [ ] TS-13: `echo "\$(cat)"` (escaped), `echo '$(cat)'` (single quotes), `echo "<(cat)"` (process substitution inside double quotes is literal) - not rewritten
- [ ] TS-14: `echo "$((1 + 2))"` - not rewritten, and arithmetic expansion raises no exception

No output (unparseable):

- [ ] TS-15: `echo "$(cat)` (unclosed double quote) - no output, exit code 0

### Integration Tests

- [ ] TS-16: Run the rewritten command of `echo "$(cat)"` with bash, with stdin left open and nothing written to it - it finishes within the time limit with exit code 0 (same form as the existing `TestExecutedRewriteOfBareReaderDoesNotBlock`)

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

## Success Criteria

- [ ] AC1: Passing `{"tool_name":"Bash","tool_input":{"command":"echo \"$(cat)\""}}` to the hook outputs an updatedInput (hookEventName `PreToolUse`) whose command is the original prefixed with `exec < /dev/null` and a newline
- [ ] AC2: Running the rewritten command with stdin left open and nothing written to it, cat finishes without waiting
- [ ] AC3: `echo "$(cat > /tmp/x)"` and `` echo "`cat`" `` are rewritten
- [ ] AC4: `BARE_READER_COMMANDS` contains cases with command substitutions inside double quotes, and the tests confirm they are rewritten
- [ ] AC5: `NOT_BARE_READER_COMMANDS` contains cases with input such as `echo "$(cat /tmp/in.txt)"`, and the tests confirm they are not rewritten
- [ ] AC6: `python3 -m unittest tests.test_heredoc_stdin_guard` passes in full (existing verdicts unchanged)
- [ ] AC7: Feeding the same inputs to the base-commit hook and the current hook, the only cases whose verdict changed are those involving command substitutions inside double quotes

## Assumptions

- `feature-docs/heredoc-stdin-guard/SPEC.md` FR2 is not rewritten. That FR2 already covers cat / tee inside substitutions; this defect is the implementation not following it.
- A command with a heredoc inside a command substitution within double quotes (e.g. `git commit -m "$(cat <<'EOF' ... EOF` followed by `)"`) is treated the same as outside quotes, so it becomes a rewrite target. The only effect is that stdin is closed (NFR5 of the existing SPEC).
- The rule for the leading stdin redirection (`<` / `0<` on the first command) is unchanged.
- Existing over-detection outside quotes (e.g. rewriting `echo \$(cat)`) is out of scope.
- The plugin version is not changed (Actions bumps the patch on push to main).
- "判定ロジックを変えるとき（全ガード共通）" in `.claude/rules/hook-tests.md` applies to heredoc-stdin-guard even though it is not among the hooks listed there, because it is a guard that parses shell syntax.

## Open Questions

None.

## References

- Requirements: `feature-docs/heredoc-stdin-guard-dquote-subst/REQUIREMENTS.md`
- Existing specification: `feature-docs/heredoc-stdin-guard/SPEC.md`
- Hook test rules: `.claude/rules/hook-tests.md`
