# Implementation Plan: destructive-guard-multi-herestring

## Overview

destructive-guard judges the last stdin here-string body of a shell invocation
as an additional payload candidate (task0001, merged). The review round 1
rework adds two tasks on the same hook: task0002 makes descriptor-prefix
recognition and here-string operator reading follow the raw command text, and
task0003 keeps the additional candidates from taking payload counts that the
base hook's candidates need.

## Technology Stack

- **Language**: Python 3, standard library only (the hook is a script run
  directly; no new import, NFR3).
- **Test harness**: `em-workflow/hooks/tests/run-destructive-guard.py` over
  `em-workflow/hooks/tests/destructive-guard-cases.json`, and
  `python3 -m unittest discover -s tests`.

## Layer Structure

1. Lexing: the command text becomes tokens; redirect operators carry their
   touching digit prefix (Tok.fd_prefix).
2. Statement splitting: statements() splits tokens into segments and walks
   each one.
3. Payload extraction: extract_shell_payload_anchored() (and any sibling
   helper) decides whether a segment is a shell-word segment and returns its
   payload candidates.
4. Queuing: statements() queues each candidate against the shell-payload
   counter (MAX_SHELL_PAYLOAD_EXPANSIONS) or holds the scan-budget ask.

Each layer reads only the output of the layer before it.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Payload candidate extraction (extract_shell_payload_anchored() and any sibling helper) | Return the payload candidates of one shell-word segment | Pre: a lexed segment of TOKS. Post: up to two candidates, in this order: the first candidate (exactly today's single return value), then the additional candidate (the last stdin here-string, when it is a different operator). Each candidate is a pair of payload text and an anchor that is one of the token objects of TOKS. The caller can tell the first candidate from the additional candidate by its position in the returned order. The first value extract_shell_payload() returns stays the first candidate | task0001 (built it), task0002 (changes which segments are shell-word segments and which here-string is the additional candidate; keeps the order and pair shape), task0003 (queues the candidates by this order) |
| Named-descriptor-prefix test | Decide whether a word is the descriptor prefix of the redirect operator after it | Pre: the word, the operator after it, and the raw command text. Post: true only when, after line continuations are removed from the raw text, the word is a digit run or a `{name}` word written with no quoting and no escaping and touches the operator with no blank. Every other word is an ordinary word of the command. One determination, owned by task0002 | task0002 (builds it and uses it for command-name determination, the feeds-stdin test and _args_json_strip_redirections()) |
| Shell-payload counter and scan-budget ask | Bound the number of re-scanned payloads | MAX_SHELL_PAYLOAD_EXPANSIONS is 25 (an existing test pins it). A queued payload takes one count; with the counter at zero a payload is not queued and the scan-budget ask is held; a blank candidate takes no count. task0002 does not change counting | task0001, task0003 |
| Case table destructive-guard-cases.json | The expectation suite of the hook | Append-only for this feature: each task appends its own cases as one block after the last entry present when it starts; no pre-existing entry is changed, moved or removed; each new label starts with `destructive-guard-multi-herestring TS-n` and is unique | task0001, task0002, task0003 |

## Conventions

- Red first: a task appends and commits its cases before its first commit
  that changes `em-workflow/hooks/destructive-guard.py`.
- Base-versus-new comparison: the base is the implement base commit's
  `em-workflow/hooks/destructive-guard.py` together with its sibling module
  `em-workflow/hooks/merge_pr_allow.py`, placed in a temporary directory
  outside the repository, run with the runner and compared with the current
  hook. A verdict may change only for a case listed in the Test Scenarios of
  SPEC.md or VERIFICATION.md, and only from allow to deny, from allow to the
  ask with reason id `scan-budget-exceeded`, or from ask to deny; no deny or
  ask on the base hook becomes allow.
- Inputs in plans use two notations: `\⏎` is a backslash followed by a
  newline character (a line continuation), and `<CR>` is one carriage-return
  character. In the case table they are written with the JSON escapes for
  those characters.

## Cross-task Design Decisions

### Base-derived and additional-derived payloads

- A base-derived payload is a `-c` payload, an eval payload, the first
  here-string candidate of a segment, or any payload found while re-scanning
  a base-derived payload. An additional-derived payload is an additional
  candidate, or any payload found while re-scanning an additional-derived
  payload.
- task0003 owns the counting order between the two kinds. task0002 must not
  change which candidate is the first and which is the additional one beyond
  what its own plan states, because task0003's order depends on that
  distinction.
- Affected tasks: task0002, task0003.

### Descriptor recognition reads the raw text

- Whether a word is a descriptor prefix is decided once, from the raw command
  text, by the Named-descriptor-prefix test. task0003 does not touch that
  decision.
- Affected tasks: task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| task0002 and task0003 both append at the end of the case table and edit the same hook file | High | Low | Append-only blocks with distinct TS labels; conflicts are resolved by the implementer's parent-side-adoption protocol |
| A new case command with a carriage return or a line continuation fails the lexer agreement test, which reads every case command | Medium | Medium | `tests/test_destructive_guard_lexer_agreement.py` is in task0002's files; unittest discovery must show no new failure |
| Unifying the touching determination changes a verdict of _args_json_strip_redirections() | Medium | High | No pre-existing case may change; the base-versus-new comparison must show no deny or ask becoming allow |

## Open Questions

- [ ] None.
