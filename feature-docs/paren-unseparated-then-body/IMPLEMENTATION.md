# Implementation Plan: paren-unseparated-then-body

## Overview

destructive-guard reads the word after a bare `then` / `do` / `else` / `elif`
that directly follows the closer of a command-position subshell `( ... )` or
an arithmetic command `(( ... ))` as a command position, so the body command
gets the same decision and rule ID as the form with `;` written before the
reserved word. task0001 makes the change; task0002 joins it with the `]]`
closer support that came in when main was merged. This document holds the
feature-wide structure and rules the review and verify phases rely on.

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

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Body boundary record (lexer pass, `LexMap`) | Names every reserved word at which a statement ends without a separator | One ascending record; an entry is the offset of a bare `then` / `do` / `else` / `elif` and the kind of closer before it: paren (subshell or arithmetic command) or `]]` (conditional command). One collection in the pass state, one in the resume snapshot, one field in the pass result and in the map, and part of the map's tuple form. A restarted or resumed pass leaves no entry of the abandoned reading. A cached and a fresh map carry the same record | task0001, task0002 |
| Views of the record (`LexMap`, `_MarkedText`) | Give a reader the entries of one kind of closer | Computed from the record, never recorded apart: `body_bounds` (map and marked text) and `source_bounds` hold the paren entries, `bodies` and `body_starts` the `]]` entries | task0001, task0002 |
| Statement split (`_lex_layout()`) | The only place that turns boundaries into statements | On the lexed path a statement ends directly before every boundary of either kind, with the empty string as its separator. On the parse-failure path, and in the parse-failure statement counter, at the paren entries (D4) | task0001, task0002 |

The other component contracts (the cut of a fused token, the reader rule) are
pinned in `tasks/task0001.md`, Design.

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

### D4: One record for all closers after the merge from main

dbracket-unseparated-then-body is in the integration branch since main (commit
d8e35bec1) was merged, so D3 applies: the boundaries of the paren closers and
of `]]` are entries of one record (Shared Components). The names both features
read stay as views of it, because the tests of dbracket-unseparated-then-body
expect only the `]]` entries under `bodies` and `body_starts`.

The parse-failure path keeps splitting at the paren entries only. The SPEC of
dbracket-unseparated-then-body leaves that path as it is for `]]` (its
assumption A2), and the SPEC of this feature asks for no change to `]]`.
Affected: task0001, task0002.

### D5: What the case-table checks and the comparison refer to

- The rows of main are existing rows. This feature's rows stand behind them,
  so the table is main's table followed by this feature's run of rows. After
  another merge from main the run goes back to the end.
- The tests of this feature find its rows by their label prefix and check
  their content, order and contiguity. They check neither the length of the
  table nor what other features add.
- The hook the verdicts are compared with (NFR4) is the hook of the main
  commit last merged into the integration branch, d8e35bec1. Compared with the
  older implement base commit, the changes of main would appear as changes of
  this feature.

Affected: task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A reader treats the empty separator like the end of the chunk, or counts statements on its own, so statement indexes drift between readers | Medium | High (a missed deny or a misplaced here-document body) | Only the layout splits; the unit equivalence test compares every reader's output for each form and its `;` form (task0001 AC-2) |
| The fused `))then` token is cut with wrong flags, span or value | Medium | Medium | The cut piece contract in task0001 Design; staged agreement tests run over every new row |
| A boundary is recorded after a `)` that closes no subshell or arithmetic command, or after a group opened at a non-command position | Low | High (false deny stops unattended runs) | Origin restricted to the two closers; allow rows for every FR3 form; base-vs-new comparison (task0001 AC-4, AC-6) |
| The `]]` change named in D3 lands on main with its own mechanism and both edit the same functions and the case table tail | Medium | Medium (merge conflict) | D3; rows appended in one block under a feature-specific label prefix |
| Joining the two records changes a verdict of the `]]` forms | Low | High | Each kind of closer keeps its own conditions (D4); the tests of dbracket-unseparated-then-body pass unchanged; comparison with main's hook (task0002 AC-3, AC-7) |
| Super-linear work for long inputs with many closers and reserved words | Low | Medium | Constant work per recorded word and one ordered walk in the layout; linear-work test (task0001 AC-7) |

## Open Questions

- [ ] `for (( ... )) { ...; }`: bash runs the brace group, and the current
  reading takes `for` as the command name, so a destructive command in the
  group reaches no rule. FR1 lists only `then` / `do` / `else` / `elif`, so
  this plan does not cover it.
- [ ] A numbered-descriptor redirection between the closer and the reserved
  word (`( true ) 2>/dev/null then`) is not in SPEC; task0001 records what
  `bash -n` and the lexer do with it and reports it.
- [ ] A `]]` form followed by a line the tokenizer cannot read (an
  unterminated quote): the parse-failure path does not split at the `]]`
  boundary, so the body command is not read as a statement of its own. This is
  the behaviour of main and outside this feature's SPEC (D4).
