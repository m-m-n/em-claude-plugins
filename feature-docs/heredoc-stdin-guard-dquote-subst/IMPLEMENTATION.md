# Implementation Plan: heredoc-stdin-guard-dquote-subst

## Overview

heredoc-stdin-guard reads command substitutions inside double quotes
(`"$(...)"` and backquotes inside double quotes) with the same rules as
unquoted ones. A bare cat / tee or a heredoc inside them then triggers the
stdin cut-off rewrite. The feature is one task, task0001.

## Technology Stack

- **Language**: Python 3, for both the hook and its tests.
- **Test framework**: the Python standard library's unit-test framework, run
  by `python3 -m unittest discover -s tests`.
- **New dependencies**: none. The hook still imports only the standard
  library (NFR2). `project.license` is `none` and no dependency is added, so
  there is no license to record.

## Layer Structure

| Layer | Element | Responsibility | Allowed dependency direction |
|---|---|---|---|
| Hook | `em-workflow/hooks/heredoc-stdin-guard.py` | Decides from the PreToolUse payload alone whether to rewrite, and emits one rewrite or nothing | Depends on nothing else in the repository |
| Test | `tests/test_heredoc_stdin_guard.py` | Runs the hook as a subprocess and asserts on its standard output, standard error and exit status | Reads the hook by path and never imports it |

## Shared Components

The feature has one task, so no task uses a component that another task
builds. Readers outside the task plan also use the contract below: VERIFICATION.md
(TS-18) and the review perspectives.

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| Rewrite verdict | The observable outcome that is compared between hook versions | **Pre**: standard input carries one PreToolUse payload. **Post**: one of two verdicts. "No output": standard output is empty. "Rewrite": standard output holds exactly one object, whose hook-specific output carries the event name `PreToolUse` and an updated input; that input's command is `exec < /dev/null`, a newline, then the original command unchanged. In both cases standard error is empty and the exit code is 0. This feature changes which commands get "rewrite". It never changes the shape of either verdict | task0001 (and the verify phase, TS-18) |

## Conventions

- **Fail open**: some shapes cannot be settled by the reading: an open quote,
  an open command substitution, or a heredoc without its terminator. Each ends
  with no output and exit code 0, the same as a non-match.
- **Test style**: tests run the hook as a subprocess with a PreToolUse payload,
  and no test imports the hook. Command cases are rows in the module's case
  lists, with one subtest per row.
- **Case content**: case commands use only `/tmp/...` placeholder paths, never
  a machine-specific or home-directory path. Existing cases are not removed or
  altered.
- **No load**: the execution test waits on one bash process under a time
  limit. No test repeats runs to provoke timing.

## Cross-task Design Decisions

### D1: One task

The hook change and its cases form one TDD unit: the cases are written first,
fail against the current reading, and pass after the change. Any split would
put both files in more than one task's `files`. So splitting gives no
parallelism and guarantees a merge conflict. Affected: task0001.

### D2: The verdict-change check runs against a base-commit copy

NFR3's check feeds the same inputs to two versions of the hook: the one at the
implement step's base commit, and the current one. The base copy is the single
hook file as of the base commit. It imports no sibling module, so the file is
all the copy needs. It is written to a temporary location outside the
repository; the working file is never overwritten to get it. The inputs are
every command string in the test module's three case lists:
`BARE_READER_COMMANDS`, `NOT_BARE_READER_COMMANDS`, and
`UNDECIDABLE_COMMANDS`, which task0001 adds. Each verdict is "rewrite" or "no
output", as the Rewrite verdict contract above defines. task0001 runs the
check before handing off, and the verify phase runs it again on the integrated
tree (VERIFICATION.md TS-18). Affected: task0001, verify phase.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| The reading closes a substitution at the wrong `)`, for example at a `case` pattern inside the substitution | Low | Low | The result is no rewrite or an undecidable command, which is the behaviour before this change. The enumerated cases in task0001 pin the common shapes |
| Commit commands of the form `git commit -m "$(cat <<'EOF' ...)"` start with the cut-off token after the rewrite. Anything that matches against the command text then sees the rewritten text | Medium | Medium | SPEC.md accepts this rewrite (Assumptions, TS-8). The same already holds for every unquoted heredoc command. This feature does not change it |
| The new reading does not finish on unusual nesting | Low | Medium | TM-2 (THREAT-MODEL.md) |

## Open Questions

None.
