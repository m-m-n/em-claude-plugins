# Verification Document: paren-unseparated-then-body

## Overview
**Feature**: paren-unseparated-then-body / **SPEC.md**: `feature-docs/paren-unseparated-then-body/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/paren-unseparated-then-body/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components` defines no build command for either component; the hook is a Python script).
- Expected: not applicable.

## Test Verification
- Command (hooks component): `python3 em-workflow/hooks/tests/run-destructive-guard.py`
- Command (main component): `python3 -m unittest discover -s tests`
- Expected: the case runner reports no failing case; the unit suite shows no new failure compared with the implement base commit.
- Coverage target: not measured (no coverage tooling is configured for the project).
- Comparison base after the merge from main: main at commit d8e35bec1 is part
  of the integration branch. For TS-49, TS-50, AC-4, AC-5 and AC-6 the base
  hook, the existing rows of the case table and the existing results of the
  unit suite are those of that commit (IMPLEMENTATION.md D5). This replaces
  the implement base commit named above and in TS-50 as the point of
  comparison.

### Test Scenarios from SPEC.md

TS-1 to TS-17 are the SPEC.md scenarios. TS-18 to TS-51 are added by this
plan: the remaining FR2 forms, every FR3 form, the reading paths NFR4 asks to
enumerate, and the unit, comparison and suite checks. TS-51 is added by
task0002, for the join with the `]]` closer support of main. In a command, `\n`
stands for a newline. "Semicolon form" is the same command with `;` written
directly before each reserved word that follows a closer.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `if (( 1 )) then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-2 | `if ( true ) then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-3 | `while (( 1 )) do git branch -D foo; done` | deny, rule `git-branch-force-delete` | Case table |
| TS-4 | `until ( false ) do rm -rf /home/user/valuable; done` | deny, rule `rm-recursive` | Case table |
| TS-5 | `if true; then ( true ) else git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-6 | `if true; then (( 0 )) elif ( true ) then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-7 | `if (true)then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-8 | `if ((1))then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-9 | `if ( ( true ) ) then git branch -D foo; fi` | deny, rule `git-branch-force-delete` | Case table |
| TS-10 | `for (( i=0; i<1; i++ )) do git branch -D foo; done` | deny, rule `git-branch-force-delete` | Case table |
| TS-11 | `bash -c 'if ( true ) then git branch -D foo; fi'` | deny, rule `git-branch-force-delete` | Case table |
| TS-12 | `echo ')' then git branch -D foo` | allow | Case table |
| TS-13 | `echo \) then git branch -D foo` | allow | Case table |
| TS-14 | `cat <(true) then git branch -D foo` | allow | Case table |
| TS-15 | `echo $(true) then git branch -D foo` | allow | Case table |
| TS-16 | `echo then git branch -D foo` | allow | Case table |
| TS-17 | `if ( true ) then echo ok; fi` | allow | Case table |
| TS-18 | `if ( (( 1 )) ) then git branch -D foo; fi` (nested arithmetic closer) | deny, same decision and rule as the semicolon form | Case table |
| TS-19 | `while ( true ) do git branch -D foo; done` | deny, same as the semicolon form | Case table |
| TS-20 | `until (( 0 )) do git branch -D foo; done` | deny, same as the semicolon form | Case table |
| TS-21 | `if true; then (( 0 )) else git branch -D foo; fi` | deny, same as the semicolon form | Case table |
| TS-22 | `if false; then ( true ) elif git branch -D foo; then :; fi` | deny, same as the semicolon form | Case table |
| TS-23 | `if ( true ) >/dev/null then git branch -D foo; fi` (redirection between closer and reserved word) | `bash -n` result recorded; when bash accepts the form, a deny row with the semicolon form's rule; otherwise no row | Case table + manual record |
| TS-24 | `true; if ( true ) then git branch -D foo; fi` (statement after `;`) | deny, same as the semicolon form | Case table |
| TS-25 | `true && if (( 1 )) then git branch -D foo; fi` (statement after `&&`) | deny, same as the semicolon form | Case table |
| TS-26 | `true\nwhile ( true ) do git branch -D foo; done` (next line) | deny, same as the semicolon form | Case table |
| TS-27 | `if true; then if (( 1 )) then git branch -D foo; fi; fi` (after a reserved word) | deny, same as the semicolon form | Case table |
| TS-28 | `( if ( true ) then git branch -D foo; fi )` (inside a subshell) | deny, same as the semicolon form | Case table |
| TS-29 | `{ if ( true ) then git branch -D foo; fi; }` (inside a brace group) | deny, same as the semicolon form | Case table |
| TS-30 | `echo $( if ( true ) then git branch -D foo; fi )` (command substitution body) | deny, same as the semicolon form | Case table |
| TS-31 | `eval 'if (( 1 )) then git branch -D foo; fi'` (eval payload) | deny, same as the semicolon form | Case table |
| TS-32 | `bash <<'EOF'\nif ( true ) then git branch -D foo; fi\nEOF` (here-document to a shell) | deny, same as the semicolon form | Case table |
| TS-33 | `if ( true ) then bash <<'EOF'\ngit branch -D foo\nEOF\nfi` (body statement hosts a here-document to a shell) | deny, same as the semicolon form | Case table |
| TS-34 | `mcp-bridge run --mcp desktop-commander --tool start_process --args-json '{"command":"if ( true ) then git branch -D example; fi"}'` | deny, same as the semicolon form | Case table |
| TS-35 | `if ( true ) then git branch -D foo; fi\necho "unterminated` (parse-failure path) | deny, same as the semicolon form | Case table |
| TS-36 | `if ( true ) then echo ok; fi; git branch -D foo` (statement after the construct) | deny, same as the semicolon form | Case table |
| TS-37 | `if { true; } then git branch -D foo; fi` (brace group closer, out of scope) | deny, the base hook's verdict unchanged | Case table |
| TS-38 | `cat >(true) then git branch -D foo` | allow, also on the base hook | Case table |
| TS-39 | `a=( x ) then git branch -D foo` | allow, also on the base hook | Case table |
| TS-40 | `case x in a) then echo ok;; esac` | allow, also on the base hook | Case table |
| TS-41 | `echo ( true ) then git branch -D foo` (group at a non-command position) | allow, also on the base hook | Case table |
| TS-42 | `echo $(( 1 )) then git branch -D foo` | allow, also on the base hook | Case table |
| TS-43 | `if ( true ) 'then' git branch -D foo; fi` | allow, also on the base hook | Case table |
| TS-44 | `if ( true ) \then git branch -D foo; fi` | allow, also on the base hook | Case table |
| TS-45 | `if ( true ) then cat <<'EOF'\ngit branch -D foo\nEOF\nfi` (here-document data in the body) | allow, also on the base hook | Case table |
| TS-46 | The lexer map's boundary record: exact offsets for every form with a qualifying closer, none for every FR3 and control form, the same for a cached and a fresh map | as stated | Unit |
| TS-47 | The statement layout and its readers give a form and its semicolon form the same statements (lexed path with the fused `((1))then` token and its continued variant, parse-failure path, statement table, parse-failure statement counter) | as stated | Unit |
| TS-48 | Linear lexer work and one boundary per unit for 200 and 400 repetitions of the closer-and-reserved-word forms, newline-joined and fused on one line | as stated | Unit |
| TS-49 | Base-vs-new comparison over the case table, the staged agreement test's commands and the semicolon forms of the added rows | every changed input holds a body boundary; the list is in the completion report | Comparison (one-off) |
| TS-50 | Case runner and unit suite | no failing case; no new unit failure compared with the implement base commit; pre-existing rows unchanged | Integration |
| TS-51 | One boundary record for the paren closers and `]]`: forms that hold both kinds (`if [[ x ]] then if ( true ) then git branch -D foo; fi; fi`, `if ( true ) then if [[ x ]] then git branch -D foo; fi; fi`, `if [[ x ]] then (( 0 )) else git branch -D foo; fi`, `if ((1))then [[ x ]] else git branch -D foo; fi`), also after a restarted and a resumed pass | exact offsets and closer kinds, each entry once, the record in the map's tuple form; statements of the semicolon form; deny, rule `git-branch-force-delete` | Unit |

## Code Quality Verification
- Format: none configured. / Static analysis: none configured.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The two forms of the goal are denied with `git-branch-force-delete` | TS-1, TS-2 |
| AC-2 | Every FR2 form gets the decision and rule of its semicolon form | TS-3 to TS-10, TS-18 to TS-23 |
| AC-3 | FR3 forms and `echo then git branch -D foo` stay allow | TS-12 to TS-16, TS-38 to TS-44 |
| AC-4 | Deny rows with `rule` and the FR5 allow rows are at the end of the case table | TS-1 to TS-45 rows, checked in the case table file |
| AC-5 | Both suites pass | TS-50 |
| AC-6 | Only inputs with an unseparated body change verdict | TS-49 |
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | TS-1 to TS-51 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002 | TS-1 to TS-11, TS-17, TS-24 to TS-36, TS-45, TS-46, TS-47, TS-51 |
| FR2 | task0001 | TS-3 to TS-10, TS-18 to TS-23 |
| FR3 | task0001, task0002 | TS-12 to TS-15, TS-38 to TS-44, TS-46 |
| FR4 | task0001, task0002 | TS-1 to TS-11, TS-18 to TS-37 (deny rows with `rule`) |
| FR5 | task0001, task0002 | TS-12 to TS-17, TS-38 to TS-45 |
| NFR1 | task0001, task0002 | TS-50 |
| NFR2 | task0001, task0002 | TS-50 |
| NFR3 | task0001, task0002 | TS-11, TS-30 to TS-35, TS-47, TS-51 |
| NFR4 | task0001, task0002 | TS-24 to TS-37 (reading-path enumeration), TS-49 (comparison) |
| NFR5 | task0001 | TS-48 |

## Manual Testing (E2E Not Possible)
- [ ] TS-23: the completion report states whether `bash -n` accepts the redirect form and the numbered-descriptor variant, and whether the lexer records a boundary for each; the case table holds the TS-23 row exactly when bash accepts the form.
- [ ] TS-49: read the comparison list in the completion report and confirm that every changed input has a bare `then` / `do` / `else` / `elif` directly after a command-position subshell or arithmetic-command closer, and that no FR3 or control form appears in it.

## Performance / Security Verification (if applicable)
- NFR5: linear lexer work for long repeated closer-and-reserved-word inputs — TS-48.
- TM-1: the body after an unseparated reserved word is split into its own statement for every reader — the deny rows TS-1 to TS-11, TS-18 to TS-36 pass with the rule of their semicolon form, and TS-46 / TS-47 pass.
- TM-2: no boundary after a closer that is not a command-position subshell or arithmetic-command closer — the allow rows TS-12 to TS-17, TS-38 to TS-45 pass on both hooks, and TS-49 lists no input without a body boundary.
- TM-3: boundary recording and the layout split stay linear — TS-48.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Case table rows | 45 (TS-1 to TS-45) | 45 | 0 | 1 (TS-23 record) |
| Unit | 4 (TS-46 to TS-48, TS-51) | 4 | 0 | 0 |
| Comparison | 1 (TS-49) | 1 | 0 | 1 (review of the list) |
| Suites | 1 (TS-50) | 1 | 0 | 0 |
| Security (TM-1 to TM-3) | 3 | 3 | 0 | 0 |
