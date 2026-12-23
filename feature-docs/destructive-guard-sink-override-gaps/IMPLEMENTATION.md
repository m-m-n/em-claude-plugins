# Implementation Plan: destructive-guard-sink-override-gaps

## Overview
Close four ways a bash-bound heredoc body is judged as data by
`em-workflow/hooks/destructive-guard.py` (FR1 to FR4), with test cases added
first (FR6) and every existing case kept (FR7). The work is one
implementation task, task0001. This document holds the definitions and
conventions that task0001 and any later rework task of this feature must
share; the per-change design lives in `tasks/task0001.md`.

## Technology Stack
- **Language**: Python 3, standard library only (NFR2).
- **New dependencies**: none, so no license check applies (`project.license`
  is `none`).
- **Test harness**: `em-workflow/hooks/tests/run-destructive-guard.py`
  (unchanged) reading `em-workflow/hooks/tests/destructive-guard-cases.json`;
  `python3 -m unittest discover -s tests` for the repository tests.

## Layer Structure
All changes stay inside `em-workflow/hooks/destructive-guard.py` (NFR4). The
stages involved, in the order a command flows through them:

1. **Lexing**: `lex_shell()` and the marked text (`_mark_substitutions()`,
   `_strip_unresolved_marks()`). Not changed.
2. **Statement table and heredoc destination**: `_build_statement_table()`,
   `_heredoc_destinations()`. Decides data / sink / python / undetermined per
   heredoc. FR4 changes only the table's command-word downgrade.
3. **Command traversal**: `statements()`. Holds the per-invocation state (the
   command-name override flag, the masking flags, the parked bodies) and
   queues chunks. FR2 and FR3 change this state.
4. **Readings called per statement**: the override reading
   (`_overrides_command_name()`, `_overrides_command_name_unlexed()`), the
   masking-stop reading (`_masking_stop_reached()`, `_peel_command_word()`),
   the skipped-word reading (`_skipped_words_make_undetermined()`). FR1
   changes the override reading; FR2 adds the editor-setting reading.

Dependencies point downward only: a reading never reads traversal state, and
the statement table never reads traversal state.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 Builtin-chain reading | The effective command word of one statement, and its arguments, once the `builtin` and wrapper words in front of it are passed over | Pre: the shaped words of one statement. Post: starting from the word `head()` finds, each `builtin` word and each WRAPPERS word is passed over together with its option words (a word starting with `-` other than `-` alone; `--` is passed over and ends that word's options; the value word of a value-taking wrapper option is passed over too), any number of levels deep, each word visited once. The result is the first other word and the words after it, or no word when none is left. The pass-over vocabulary is the one `_peel_command_word()` uses; words are compared as the override reading compares them today (no as-written restoration). Linear in the number of words. One definition, used by every caller below | task0001 (override reading, lexed and parse-failure; editor-setting reading) |
| C2 Command-substitution word test | Whether one token holds a command substitution (`$(...)`, backticks) | Pre: one token after `_strip_unresolved_marks()`. Post: true exactly when the token carries `.substitution_only` or `.unresolved`, or still holds a substitution marker character. A word whose only dynamic part is a variable expansion (`$VAR`) gives false (SPEC A4; FR8 (b)). Reads the token only. One definition, used by both callers | task0001 (editor-setting value test of FR2, skipped-word test of FR4) |
| C3 Substitution-construct state | What one hook invocation has seen that can make a data command run a shell | Two flags in `statements()`, each raised at most once per invocation and never lowered, whichever chunk raises it. (1) Command-name override flag (existing): raised by the override reading, widened by FR1. Effects unchanged: a heredoc judged data becomes undetermined, the parked data bodies are released, Python literal masking is skipped for bodies judged afterwards, and masking stops. (2) Editor-setting flag (new, FR2): raised by the editor-setting reading. Effects: only the two data-judgment effects (data becomes undetermined, parked data bodies are released). It never skips or stops Python literal masking, and `_args_json_shadow_scan()` never sees it. "A substitution construct has been seen" means either flag is up | task0001 |
| C4 Command-wide sink flag | Whether a sink word appears anywhere in the command outside heredoc bodies, for re-scanning bodies made undetermined by a substitution construct | Raised once SHELL_SINK matches the contribution text of any chunk the invocation processes, as written or with every `'`, `"` and backslash removed (the same two forms the per-chunk fallback matches). Contribution text: the chunk after heredoc stripping, minus the text of each argument word from which one of its statements queues a shell payload chunk through the shell-payload extraction (an `eval` argument, a `-c` script, a here-string to a shell). That payload contributes as its own chunk, after its own heredoc stripping. Computed for every chunk, with or without heredocs, until the flag is up. The per-chunk fallback itself is unchanged | task0001 |
| C5 Skipped-word downgrade mark | Which heredoc bodies the statement table downgraded from data to undetermined through the FR4 skipped-word substitution test, so that the traversal applies the C3 data effects and the C4 re-scan to them (review round 1, 46f5c10f10cf6d84) | Pre: the statement table's destination decision for one heredoc. Post: a body is marked exactly when its command word is a non-sink data word and the FR4 test (C2 over the skipped words, including a command substitution passed over before the command word) is what made it undetermined. A body downgraded only by the existing FR6 sink test, or undetermined because the host cannot be settled, is not marked. Produced in stage 2, read in stage 3 (`statements()`); the statement table still reads no traversal state, and the pinned shape of `_build_statement_table()` is kept. In `statements()` a marked body is handled as a data body by C3 and C4, except that a marked body the per-chunk fallback of its own chunk already queued is neither parked nor queued again | task0002 |

## Conventions

- **Code scope (NFR4)**: code changes touch only
  `em-workflow/hooks/destructive-guard.py` and
  `em-workflow/hooks/tests/destructive-guard-cases.json`. A test elsewhere
  that fails because of the change is reported as a plan deviation, not
  fixed by editing another file.
- **Pinned internals**: tests under `tests/` call some internals directly.
  `_build_statement_table(chunk, marked_chunk)` keeps its two parameters and
  its three-part result. `statements()` keeps the shape of what it yields.
  `head()` is mirrored by `failed-run-cleanup-guard.py` and is not changed.
- **Case table (FR6, FR7)**:
  - New cases form one contiguous block appended after the last existing
    entry. No existing entry is removed, edited or moved: several tests
    under `tests/` pin a digest of the leading entries, and appending keeps
    them valid.
  - Each new case uses the three-element form `[verdict, label, command]`.
  - Each label starts with `destructive-guard-sink-override-gaps TS-n: `
    (the SPEC scenario it belongs to). The rest is written in Japanese like
    the existing labels, and names the finding's stable id when the case
    reproduces it.
  - Commands use `/tmp/...` paths only, with no machine-specific or home
    directory path.
- **Base comparison (NFR5)**: the base_commit copy of `em-workflow/hooks/`
  (the hook together with its sibling modules) is extracted into a temporary
  directory outside the repository. The unchanged runner is run against that
  copy with the new case table. The cases the base copy fails are exactly
  the verdict changes. Each one must be a new case that the task plan marks
  as changing from base. Existing cases pass on both copies by construction
  once the current hook passes them all.
- **Error handling**: unchanged. A reading that cannot settle a word stays
  fail-closed, as the existing readings are.

## Cross-task Design Decisions

### D1: One implementation task
FR1, FR2 and FR3 all change the substitution-construct state of
`statements()` (C3, C4). FR2 and FR4 share the substitution test (C2), and
FR1 and FR2 share the builtin-chain reading (C1). Tasks run in parallel with
no ordering, so splitting would need the same new helper defined by two
tasks in one file. Affected: task0001.

### D2: The editor-setting reading is not part of the override reading
`_overrides_command_name()` also feeds the masking stop and
`_args_json_shadow_scan()`. An editor setting does not change what a command
name runs (SPEC FR2, A3). It is therefore a separate reading, called only
from `statements()`, raising only the editor-setting flag of C3. FR1's
widening stays inside the override reading, so it also reaches
`_args_json_shadow_scan()`, which is the stricter direction. Affected:
task0001.

### D3: Editor assignments are counted as standalone statements and declaration-builtin arguments
A prefix assignment on another command (`GIT_EDITOR=bash true; ...`) does not
persist to later statements, so the editor-setting reading does not count it
(SPEC FR2 lists standalone assignments, declaration builtins and the
`builtin` prefix). A prefix on the heredoc's own statement stays the job of
the existing skipped-word check (existing FR6) and of FR4. In a statement read
through the parse-failure fallback, an editor assignment anywhere in the
statement counts, the stricter reading the PATH check already uses there.
Affected: task0001.

### D4: FR5 and FR8 need no task
SPEC.md already holds the Resolved Findings entry for 7e700e9f9906edc7 and
the Accepted residual risk (a) to (c). They are verified by reading SPEC.md
(VERIFICATION.md, manual section). No task edits a feature document.

### D5: Review round 1 rework is one task, task0002
Findings 46f5c10f10cf6d84 and ea1dbaae443dca44 both concern bodies that the
FR4 skipped-word substitution test downgrades: the second widens which words
that test sees, and the first makes the bodies it downgrades reach the C3 /
C4 re-scan through the C5 mark. Without the first, the second would drop
substitution-headed payload bodies out of the construct re-scan. Both change
the same statement-table and traversal code in one file, so they are one
task. Affected: task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A new rule denies benign commands, which stalls unattended runs | medium | high | Editor settings count only with a sink or substitution value (SPEC A2); prefix assignments to other commands are not counted (D3); allow cases pin the benign forms; base comparison reviews every verdict change |
| FR1's widening of the override reading also lifts the mcp-bridge notion-pair exclusion for the new PATH forms | low | low | Stricter direction only; every existing case must still pass; base comparison |
| Re-scanned bodies make `statements()` yield more statements for some commands that unit tests feed it | low | medium | `python3 -m unittest discover -s tests` must show no new failure compared with base_commit |
| The added bookkeeping slows large commands past the 10-second hook timeout | low | high | TM-5: linear steps, each body queued at most once; the runner's per-case timeout and the existing ~60KB case |
| A case the plan predicts to change from base already denies at base | medium | low | The implementer confirms each prediction against the base copy and reports any mismatch |

## Open Questions
- [ ] FR5 and FR8 have no implementing task and no TS-n scenario (D4).
- [ ] NFR1, NFR2 and NFR4 have no TS-n scenario. They are verified by review
      and by the changed-files check in VERIFICATION.md.
- [ ] No command form may exist whose verdict depends only on the
      parse-failure override reading. If none is found, that reading's
      change is covered by review only (task0001 Test Notes).
