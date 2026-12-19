# Implementation Plan: dbracket-unseparated-then-body

## Overview
The destructive guard's shared statement split gains one boundary: a closing
`]]` directly followed by an unquoted, unescaped `then` / `do` / `else` /
`elif`. The body after it is checked as a new simple command by every
per-statement check, and the was_open safe-side branch the boundary makes
unreachable is removed. One task (task0001) implements the feature.

## Technology Stack
- **Language**: Python 3, standard library only, in the hook and in the tests
  (NFR2).
- **Test runners**: the case-table runner and unittest discovery, as
  workflow.yaml `project.components.main.test_command` states.
- **New dependencies**: none. `project.license` is `none`, so there is no
  license constraint and no dependency license to record.

## Layer Structure
1. **Lexing layer** — _lex_layout: the single owner of statement boundaries.
2. **Segment views** — lex_segments / _lex_segments_with_ends: derived from
   the layout; they compute no boundary of their own.
3. **Statement readers** — statements, _build_statement_table,
   _args_json_nameref_scan, _args_json_shadow_scan and the other per-chunk
   readers: consume the segment views.
4. **Checks** — the per-statement deny / ask rules, the substitution-start
   path, the `-c` / eval / here-string payload extraction and the
   `--args-json` reading: consume the readers.

Dependencies point downward only (checks to readers to segment views to
layout). The new boundary is introduced in layer 1 only; no layer above adds a
split of its own (FR3).

## Shared Components
No component is shared between tasks: the feature has a single task (D1
below). The contract task0001 builds against is stated in its own plan.

## Conventions
- New case-table row labels start with `dbracket-unseparated-then-body` and
  never with `dbracket-was-open-close-scan` (A6).
- The hook test rules of `.claude/rules/hook-tests.md` apply: the case-table
  runner runs on every hook change, a case is added before the fix it
  covers, and no existing deny / ask row is removed (A5).
- The parse-failure paths (the regex fallback split and _shape_fallback) keep
  their behaviour (A2).

## Cross-task Design Decisions

### D1: One task
Every acceptance test of the feature — the deny rows, the parity tests, the
args-json tests and the FR5 removal — depends on the new boundary. Tasks run
fully in parallel from the same base, so a split would leave each part unable
to pass its own tests. The work therefore stays in task0001.

### D2: The separated form is the oracle
The expected verdict and reason ID of an unseparated form are those the hook
gives for the same text with `;` before the reserved word, computed by the
hook itself inside the tests. This states the feature's goal (REQUIREMENTS.md
2.1) directly and keeps the expectations tied to the existing rules. Case-table
rows pin the resulting values; the parity tests keep them honest.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Existing unit tests outside task0001's files pin statement numbers or docstring sentences that the boundary changes (FR7); the create-spec reference-impact list was not among the planner's inputs, so the files prediction rests on SPEC.md's File Structure | Medium | Low | The implementer reports any such file as a plan deviation and adjusts only the pinned number or sentence, never a pinned verdict (task0001 AC-7) |
| The boundary breaks a derived position (heredoc body placement, carried case state, rm reason order, _statements_in_tail) | Medium | High | Boundary created only in the layout; parity and lexer agreement checks (task0001 AC-6, THREAT-MODEL.md TM-2) |
| A `]]` that is not a closer creates a boundary | Low | High | Closer decided from token provenance; control rows (task0001 AC-5, THREAT-MODEL.md TM-3, TM-4) |
| Boundary detection becomes superlinear | Low | Medium | Detection inside the existing pass; linearity test (task0001 AC-7, THREAT-MODEL.md TM-6) |

## Open Questions
- [ ] Which existing unit tests pin statement numbers or docstring sentences
  that the boundary changes (FR7). SPEC.md cites the create-spec
  reference-impact list for them; among existing unit test files, task0001
  lists only tests/test_destructive_guard_args_json.py.
