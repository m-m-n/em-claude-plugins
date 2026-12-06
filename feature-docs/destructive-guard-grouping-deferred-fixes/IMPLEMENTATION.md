# Implementation Plan: destructive-guard-grouping-deferred-fixes

## Overview

Fix the ten deferred high findings and three medium findings in `em-workflow/hooks/destructive-guard.py`. Each reproduction command must get the same verdict as the same command written alone. Every reproduction is pinned with case-table rows added before the fix. Six tasks run fully in parallel, each owning one region of the hook:

| Task | Region |
|------|--------|
| task0001 | case and keyword reading |
| task0002 | fused parenthesis and redirect tokens |
| task0003 | function definitions |
| task0004 | payload re-scan alignment |
| task0005 | tar |
| task0006 | lexing-failure fallback shaping |

The prior-feature document mismatch (FR13) was amended by the planner at create-plan, so no task touches `feature-docs/`.

## Technology Stack

- **Language**: Python 3, standard library only (NFR4). No new dependency, so no license entry is recorded (`project.license: none`).
- **Test harness**:
  - `em-workflow/hooks/tests/run-destructive-guard.py` runs the case table, with `CLAUDE_BATCH` cleared unless a row sets `batch`. Given a path, it runs another copy of the hook.
  - The repository unittest suite under `tests/` (NFR5).

## Layer Structure

There is one hook script. Inside one process, a command passes through four stages, and a later stage never calls back into an earlier one:

1. **Lexing and layout.** Tokenizer, statement layout, and fused-operator splitting. Owners: task0001 (escaped-word signal, keyword classification), task0002 (fused operators) and task0003 (function head).
2. **Statement shaping.** Reduces each statement to the simple command it runs: leading-construct shaping with case state, function definitions, the payload re-scan of `bash -c` / eval / here-string, and the fallback shaping used when lexing fails.
3. **Per-statement checks.** rm, git, write-target extraction for self-modification / transcript-write (tar included), and the others. They consume shaped statements and never interpret grouping syntax themselves. Only task0005 changes a check, and only its tar part.
4. **Verdict aggregation.** Unchanged. `main()` changes only for the TAR_OPTIONS tracking that task0005 adds.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Case table `em-workflow/hooks/tests/destructive-guard-cases.json` | Pins every reproduction and reading-path variant | Append-only; see "Case table" below | all |
| Hook regions in `em-workflow/hooks/destructive-guard.py` | One owner per region | See D1; a task edits only its own region | all |
| `_shape_leading()` | Finds the first word of the command a statement runs, carrying case state across statements | Signature and return unchanged: words, case stack and tail flag in; the index of the command's first word out. The case stack is updated in place, and its state vocabulary (subject, `in`, first pattern, later pattern, body) is unchanged. task0001 owns the case, `time`, `!` and wrapper branches. task0003 owns the function-definition branches. Neither task reorders, removes or rewrites the other's branches | task0001, task0003 |
| `_split_fused_closer_redirects()` | Splits a parenthesis fused with a redirect operator | Signature unchanged: tokens in, tokens out. Post: an unquoted `()` token and a `((` token always come out unsplit. Owned by task0002 | task0002 (owns), task0001 and task0003 (rely on the postcondition) |
| `_skip_assignments_and_wrappers()` | Skips leading assignments and wrappers, including wrapper value flags | Signature, return and behaviour unchanged by every task | task0001 (reads its result), task0006 (calls it from the fallback) |
| `Tok` attributes | Per-token provenance (`is_operator`, `quoted`, and the rest) | Every existing attribute keeps its meaning and default. Only task0001 may add the escaped-word signal (D3). Other tasks read only the existing attributes | all |
| Statement loops that carry the case stack | Statement table builders and `statements()` | task0001 owns separator handling of the case stack. The call of `_split_fused_closer_redirects()` stays where it is. task0004 owns the payload section of `statements()` (from shaping the parallel lists to queueing the payload) | task0001, task0002, task0004 |
| SPEC command list | Cross-check inputs for every task | See "SPEC command list" below | all |
| Reading paths and reference forms | Variants each task adds for its findings | See D4 | all |

### Case table (contract detail)

- **Append-only.** A row is `[expected verdict, label, command]` plus an optional fourth element. Each task appends its rows as one contiguous block at the end of the array. No existing row is deleted, reordered or changed. Several tests pin a digest of a prefix of the table, and they stay green only under this rule.
- **Label.** The stable_id, one space, the scenario ID in TS-n form, a colon, then a short description of the construct and the reading path. Labels never start with another feature's name.
- **Fourth element.** Every new ask or deny row carries `rule`, set to the reason ID the base hook gives the row's reference form (D4). Allow rows carry no fourth element. No new row carries `cwd`. `batch` is used only where a task plan says so.
- **Paths.** Commands use `$HOME/...` and `~/.claude/...` only. They never contain a machine-specific path or an absolute home path.
- **Uniqueness.** A command string already in the table is not added again. If it is already there with the same expected verdict, the existing row pins it. If it is there with a different expected verdict, the task stops and reports a plan deviation.
- **Merge conflicts.** When the parent's case table conflicts, adopt the parent's file whole (parent-side adoption) and re-append this task's own block at the end.

### SPEC command list (contract detail)

These are the reproductions SPEC.md names, with the verdict SPEC.md expects and the task that adds their rows. "Newline" means a line break inside the command string.

- 1dae9f6060349c0c (TS-1, task0001):
  - `\case x in || rm -rf $HOME/important` deny
  - `'time' case x in || rm -rf $HOME/x` deny
  - `command ! case x in || rm -rf $HOME/important` deny
- 0dd489bfdec64271 (TS-1, task0001):
  - `\case x in a || rm -rf $HOME/x` deny
- c0f203e8f68badee (TS-2, task0001):
  - `case x in 'esac'|x) rm -rf $HOME/important;; esac` deny
  - the same command with the first alternative written `"esac"` deny
  - the same command with the first alternative written `\esac` deny
- b6b2b64d62e8983b (TS-9, task0001):
  - `case x in x) echo ";&"; rm -rf $HOME/important;; esac` deny
  - `case x in x) printf '';;''; rm -rf $HOME/x;; esac` deny
  - `case x in a) echo \;\;; rm -rf $HOME/x;; esac` deny
- 2424f565d83939e8 (TS-3, task0002):
  - `(</dev/null rm -rf $HOME/important)` deny
  - `(>/dev/null rm -rf $HOME/x)` deny
  - `(</dev/null git reset --hard HEAD~1)` deny
  - `(>/dev/null cp /tmp/x ~/.claude/settings.json)` ask
- bb8b2d875885e255 (TS-3, task0002):
  - `case=1; ((case)); rm -rf $HOME/x` deny
  - `case=1; ((case)); git push --force origin main` deny
- 2484eb8e4f93e99d (TS-6, task0002):
  - `(echo x)>|~/.claude/settings.json` ask
  - `(echo x)>&~/.claude/settings.json` ask
  - `(:)>& ~/.claude/projects/a/b.jsonl` deny
  - `(echo x)>&2` allow
- 76b8a0a7e655da11 (TS-4, task0003):
  - `f ( ) { rm -rf $HOME/important; }; f` deny
  - `f() ( rm -rf $HOME/x ); f` deny
  - `x ( ) ( rm -rf $HOME/x )` deny
  - `echo '()' { rm -rf $HOME/x` allow
- 2c2ff4b3757c4691 (TS-4, task0003):
  - `clean-up() { rm -rf $HOME/x; }; clean-up` deny
  - `function clean-up { rm -rf $HOME/x; }; clean-up` deny
  - `function clean-up() { rm -rf $HOME/x; }; clean-up` deny
- ffa03e03e2976f59 (TS-5, task0004):
  - `(bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null)` deny
- 41774f12f61e3cdc (TS-8, task0004):
  - `eval >/dev/null rm -rf 123` deny
  - `eval >/dev/null cp ~/.claude/projects/a/b.jsonl 123` allow
- 2300ecaf383a620e (TS-7, task0005):
  - `tar --extr -f /tmp/a.tar -C ~/.claude/hooks` ask
  - `tar --ext -C ~/.claude/hooks -f a.tar` ask
  - `TAR_OPTIONS=--extract tar -f /tmp/a.tar -C ~/.claude/hooks` ask
- c85ea01ded12085f (TS-7, task0005):
  - `tar --remove-files -cf /tmp/backup.tar -C ~/.claude/hooks .` ask
  - `tar -cf /dev/null -C ~/.claude/hooks --remove-files destructive-guard.py` ask
  - `tar -cf ~/.claude/settings.json --files-from /dev/null` ask
  - The existing rows `tar -cf /tmp/backup.tar -C ~/.claude/skills .`, `tar --create -f /tmp/b.tar -C ~/.claude/skills .` and `tar -cf - -C ~/.claude/skills . | tar -xf - -C /tmp/copy` stay allow.
- 4d221c0832b2d238 (TS-8, task0006):
  - `rm -rf done`, newline, `echo "oops` deny
  - `rm -rf fi`, newline, `echo "oops` deny
- c632163a87554a4c (TS-8, task0006):
  - `time ( rm -rf $HOME/x )`, newline, `echo "oops` deny

## Conventions

- **Test first (NFR2, FR14).**
  1. Append the task's rows.
  2. Run the runner against the unchanged hook.
  3. Record each new row's base result (red or green, and the verdict and reason ID observed) in the task's test record before changing the code.
  A row already green at base (A1) is kept, recorded as green, and needs no code change.
- **Expected verdicts (A2).** An RP-1 row of a SPEC command expects the verdict in the SPEC command list. Every other row expects the verdict given by D4.
- **Static analysis only (NFR4).** Run no command, evaluate no substitution, add no filesystem call or subprocess, and import nothing outside the standard library.
- **Pinned wording.** Several tests pin phrases of docstrings and comments in the hook: of `statements()`, `main()`, `extract_shell_payload_anchored()` and `check_self_modification()`, and the payload expansion limit constant. A task that edits one of those functions keeps every pinned phrase. Those tests are listed in the task's `files`, and none of them is expected to change.
- **Stricter direction.** When a token's role cannot be told apart, read it as the syntax that exposes a command to the checks, unless a SPEC command pins an allow verdict for that form.
- **No ordering.** Tasks are not ordered. No task waits for, or relies on, another task's change being merged. Each task's rows and checks pass in its own worktree.

## Cross-task Design Decisions

### D1: One owner per hook region

- **Decision**: each region below has exactly one owning task. A task never edits a region it does not own. When a fix seems to need another region, the task stops and reports a plan deviation.

  | Region | Owner |
  |--------|-------|
  | Escaped-word signal in the tokenizer (`_tokenize_marked()`, `Tok` and its docstring) | task0001 |
  | Keyword classification for `case` / `esac` / `time` / `!` in the lexer pass | task0001 |
  | Case, `time`, `!` and wrapper branches of `_shape_leading()` | task0001 |
  | Case-stack separator handling in every statement loop that carries it | task0001 |
  | Fused-operator splitting in the statement layout (`_lex_layout()` / `lex_segments()`, signatures and return shapes unchanged) | task0002 |
  | `_split_fused_closer_redirects()` | task0002 |
  | `split_redirects()` | task0002 |
  | Redirect write-target extraction for the clobber and duplicate-output operators | task0002 |
  | Function-head recognition in the lexer pass | task0003 |
  | Function-definition branches of `_shape_leading()` | task0003 |
  | `_defines_function()` and `_overrides_command_name()` | task0003 |
  | A new function-name predicate (the existing `IDENT` and `FUNC_SIGNATURE` constants keep their values) | task0003 |
  | `_shape_parallel()` | task0004 |
  | The eval branch of `extract_shell_payload_anchored()` | task0004 |
  | The payload section of `statements()` | task0004 |
  | `tar_extract_mode()` | task0005 |
  | The tar part of `write_targets()` | task0005 |
  | The tar entries of `flag_value_destinations()` / `FLAG_DEST_FLAGS` | task0005 |
  | TAR_OPTIONS tracking in `main()` | task0005 |
  | `_shape_fallback()` | task0006 |

- **Rationale**: six tasks change one 14,000-line file in parallel. Disjoint regions keep merge conflicts textual and small. They also keep any behavioural interaction visible in the cross-check of D5. Earlier review auto-fixes on this state machine caused regressions when changes spread across regions.
- **Affected tasks**: all.

### D2: Case-table merge policy is a union

- **Decision**: a conflict in the case table is resolved by keeping every block in full. The parent's file is adopted, and the task's own block is re-appended at the end. Block order does not matter, because every row is evaluated independently.
- **Rationale**: every task appends at the same end of the array, so textual conflicts are certain, while the rows never overlap (by the uniqueness rule).
- **Affected tasks**: all.

### D3: The escaped-word signal is task0001's own choice

- **Decision**: task0001 decides whether a backslash-escaped word is marked through the existing `quoted` attribute or through a new attribute (A6). Its only constraint is that no existing row changes verdict.
  - Other tasks read only `is_operator` and `quoted`, and must behave correctly under either choice.
  - task0003 checks that a function-definition parenthesis is an operator token, and that a body opener is an unquoted `{` or an operator `(`. It does not depend on the escaped-word signal.
- **Rationale**: the tasks run in parallel. A contract that depends on an attribute only one task adds could not be implemented independently.
- **Affected tasks**: task0001, task0003.

### D4: Reading paths and reference forms (NFR2, planning half)

- **Decision**: each task adds rows for its findings on these reading paths (`.claude/rules/hook-tests.md`):

  | Path | Variant |
  |------|---------|
  | RP-1 top level | the command as written |
  | RP-2 following statement | the command preceded by `true; ` and, as a second row, by `true && ` |
  | RP-3 next line | the command preceded by `true` and a newline |
  | RP-4 after a reserved word | the command as the body of `if true; then` … `; fi` |
  | RP-5 subshell receiver | the command inside `( ` … ` )`, with blanks inside the parentheses |
  | RP-6 substitution receiver | the command inside `$(` … `)`, as the argument of `echo` |
  | RP-7 payload receiver | the command as the payload of `bash -c`, quoted as the command needs |

  - Every SPEC command of the task gets an RP-1 row.
  - For each of the task's stable_ids, the task plan names one representative command, which gets a row on every path RP-2 to RP-7.
  - Leave out a path only when building it would change which reading the command gets (for example, a lexing-failure command placed inside a quoted payload), and record the left-out path and the reason in the test record.
  - Each representative has a **reference form**: a command the base hook already judges the way SPEC.md expects the representative to be judged. For a fault in a surrounding construct, the reference form is the command written alone (A2). Each task plan names its reference forms.
  - The expected verdict of a variant on RP-2 to RP-7 is the base hook's verdict of the same variant built around the reference form. The test record lists both commands.
  - A reference form whose own base verdict differs from SPEC.md's expectation is a plan deviation, and the task stops.
  - Exception, per SPEC.md A2's sub-rule: a recursive rm of an unresolved `$HOME/...` target (for example `$HOME/x`, `$HOME/important`) is expected to be `ask` with `rule: "rm-unresolvable"` and no `batch` key, because that is the base verdict of its reference form with `CLAUDE_BATCH` unset. Wherever this document, SPEC.md, REQUIREMENTS.md, VERIFICATION.md or a task plan writes `deny` for such a form, read it as `ask` / `rm-unresolvable`. Such a form is not a plan deviation, and the task does not stop on it.
- **Rationale**: the rule requires reading-path cases to be enumerated at planning time. Naming reference forms makes every variant's expected verdict mechanical rather than a judgement call.
- **Affected tasks**: all.

### D5: Base-versus-current comparison and SPEC-wide cross-check (NFR2, implementation half)

- **Decision**: after its fix, each task does three things.
  1. **Base run.** Run the runner with its final case table against the hook as of `implement.base_commit` in `workflow.yaml`. That hook copy sits in a scratch directory outside the repository, beside the `merge_pr_allow.py` of the same commit. The current hook passes every row, so the rows that fail against the base copy are exactly the case inputs whose verdict changed. Each of them must be a row this feature added and recorded as red at base. Any other failing row is an unintended change and blocks completion.
  2. **Cross-check.** Feed every SPEC command list entry to both hooks. Each command's current verdict must be either its SPEC-expected verdict or its base verdict. A task must never move another task's command to a third verdict.
  3. **Record.** Write the list of changed verdicts, and the cross-check result, into the test record.
- **Rationale**: these are the implementation-time half of the hook-test rule. The cross-check catches cross-region interference between tasks that cannot see each other's changes.
- **Affected tasks**: all.

### D6: FR13 is done by the planner

- **Decision**: the cp / ln classification in the prior feature's SPEC.md diagram and REQUIREMENTS.md risk table and glossary was amended at create-plan. No task changes those documents, and no task's `files` holds a `feature-docs/` path.
- **Rationale**: documents of another feature change only through the planner's other-feature route.
- **Affected tasks**: none.

### D7: Rework tasks of review round 1

- **Decision**: D1's table names the first-pass owners, task0001 to task0006, which are all merged. The rework tasks task0007 to task0010 each own the regions listed in their own plan, under "Regions owned by this task" or the equivalent ownership paragraph. A rework task never edits a region another rework task's plan claims; when a fix seems to need one, the task stops and reports a plan deviation.
- **Departures**: where a rework task plan states a departure from this document (task0007: rewriting one feature-added case row in place; task0009: widening the leading skip to `NAME+=value`; task0009 and task0010: taking reference-form verdicts from the merged hook instead of the base hook, because the tar write targets of FR8 and FR9 did not exist at base), the plan governs for that task. Such a stated departure is not a plan deviation, and the task does not stop on it. Every other rule of this document applies to the rework tasks unchanged.
- **Affected tasks**: task0007, task0008, task0009, task0010.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A shaping change regresses a pinned verdict elsewhere in the state machine (seen in earlier review auto-fixes) | Medium | High | Test-first rows; D1 region ownership; D5 base-versus-current comparison and cross-check |
| Two tasks edit `_shape_leading()` and the statement loops, and their merged behaviour differs from each alone | Medium | High | Branch ownership and the unchanged signature in Shared Components; D5 cross-check; the integrated comparison in VERIFICATION.md |
| Certain textual conflicts in the case table | High | Low | D2 union policy and the uniqueness rule |
| A fix over-reads data as syntax (quoted `()`, an fd duplicate after a group, an eval argument, tar create into a scratch path) and stops unattended runs | Medium | High | Allow rows from the SPEC command list; the stricter-direction rule is overridden only by those rows |
| Some findings are already fixed at base (A1), so a task changes code that needs no change | Medium | Low | Test-first: a row green at base needs no code change, and the task records it |
| A pinned docstring or comment phrase is lost while editing a function | Medium | Medium | Pinning tests are listed in each task's `files` and run in the unittest suite |
| The runner time limit is exceeded by a new row | Low | Medium | NFR3 is checked by the runner itself; no row may time out |

## Open Questions

- [ ] FR13 has no implementing task and no TS-n scenario. It was amended by the planner at create-plan and is checked manually in VERIFICATION.md.
- [ ] NFR4 has no TS-n scenario. It is checked manually in VERIFICATION.md.
