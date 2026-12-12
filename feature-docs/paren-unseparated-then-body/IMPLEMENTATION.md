# Implementation Plan: paren-unseparated-then-body

## Overview

destructive-guard reads the word after a bare `then` / `do` / `else` / `elif`
that directly follows the closer of a command-position subshell `( ... )` or
an arithmetic command `(( ... ))` as a command position, so the body command
gets the same decision and rule ID as the form with `;` written before the
reserved word. The whole change is one task (task0001); this document holds
the feature-wide structure and rules the review and verify phases rely on.

## Technology Stack

- **Language**: Python 3, standard library only (unchanged).
- **New dependencies**: none. No license record is needed (`project.license`
  is `none` and nothing is added).

## Layer Structure

The statement pipeline of `em-workflow/hooks/destructive-guard.py`, top to
bottom. Each layer reads only the layer above it; no layer re-derives what an
upper layer decided.

1. **Lexer pass** (`lex_shell()` and its pass) — reads the raw text once,
   keeps the grammar state (command position, the after-closer state P10) and
   produces the lexical map. This is where the body boundary is decided.
2. **Lexical map / marked text** (`LexMap`, `_MarkedText`) — carry the
   decided boundary offsets to the layers below, in the coordinates each one
   reads.
3. **Statement layout** (`_lex_layout()`) — the single place that turns
   separators, and now body boundaries, into statements, on the lexed path and
   on the parse-failure path.
4. **Statement readers** — `statements()` (its main reading and its
   quoted-substitution reading), `_build_statement_table()`,
   `lex_segments()` / `_lex_segments_with_ends()`, every `--args-json` reader,
   and the parse-failure statement counter used for here-document anchoring.
   They take statements from the layout only.
5. **Checks** — command-name rules and decisions. Unchanged.

## Shared Components

None across tasks: the feature has a single task. The component contracts
(the boundary record, the layout split, the reader rule) are pinned in
`tasks/task0001.md`, Design.

## Conventions

- **Case rows**: appended at the end of
  `em-workflow/hooks/tests/destructive-guard-cases.json` in scenario order.
  Each label begins with `paren-unseparated-then-body TS-n: ` followed by a
  short description written like the existing rows. Every deny row carries a
  fourth element with `rule`; allow rows carry none. Existing rows are never
  edited, reordered or removed.
- **Equivalence reference**: the expected decision and rule ID of a row whose
  command holds a body boundary is the one the hook gives for the same command
  with `;` written directly before each boundary reserved word (FR1). A row
  that holds no boundary pins the base hook's verdict (FR3: unchanged).
- **Empty separator**: a statement that a body boundary ends has the empty
  string as its separator text. Every reader treats it as a plain statement
  end: no pipe, no list operator, no case item terminator.
- **Scratch work**: the base-commit hook copy, the comparison script and its
  output live in the session scratch directory, never in the repository.

## Cross-task Design Decisions

### D1: The boundary is decided once, in the lexer pass (NFR3)

Rationale: the lexer pass already knows whether a closer closes a subshell or
arithmetic command and whether the next word is recognized as a reserved word
(P10, `_LEX_AFTER_CLOSER_WORDS`, the RW state). The layout applies the
recorded offsets; no reader recognizes the boundary on its own. Affected:
task0001.

### D2: The new statement begins at the reserved word

Rationale: a statement beginning with `then` / `do` / `else` / `elif` is
exactly what the `;` form produces, so leading-word shaping, the statement
table, case tracking and pipeline tracking need no change, and the
equivalence with the `;` form holds by construction. Affected: task0001.

### D3: If the base already carries a closer boundary record, extend it

Another change for the `]]` closer (dbracket-unseparated-then-body) is named
in the workflow goal and is not in this base. If the base commit the
implementer starts from already carries a statement-boundary record for a
closer, the two closers of this feature are added to that record instead of a
second record (NFR3). Affected: task0001.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A reader treats the empty separator like the end of the chunk, or counts statements on its own, so statement indexes drift between readers | Medium | High (a missed deny or a misplaced here-document body) | Only the layout splits; the unit equivalence test compares every reader's output for each form and its `;` form (task0001 AC-2) |
| The fused `))then` token is cut with wrong flags, span or value | Medium | Medium | The cut piece contract in task0001 Design; staged agreement tests run over every new row |
| A boundary is recorded after a `)` that closes no subshell or arithmetic command, or after a group opened at a non-command position | Low | High (false deny stops unattended runs) | Origin restricted to the two closers; allow rows for every FR3 form; base-vs-new comparison (task0001 AC-4, AC-6) |
| The `]]` change named in D3 lands on main with its own mechanism and both edit the same functions and the case table tail | Medium | Medium (merge conflict) | D3; rows appended in one block under a feature-specific label prefix |
| Super-linear work for long inputs with many closers and reserved words | Low | Medium | Constant work per recorded word and one ordered walk in the layout; linear-work test (task0001 AC-7) |

## Open Questions

- [ ] `for (( ... )) { ...; }`: bash runs the brace group, and the current
  reading takes `for` as the command name, so a destructive command in the
  group reaches no rule. FR1 lists only `then` / `do` / `else` / `elif`, so
  this plan does not cover it.
- [ ] A numbered-descriptor redirection between the closer and the reserved
  word (`( true ) 2>/dev/null then`) is not in SPEC; task0001 records what
  `bash -n` and the lexer do with it and reports it.
