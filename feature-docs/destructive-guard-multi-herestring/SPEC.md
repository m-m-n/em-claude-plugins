# Feature: destructive-guard-multi-herestring

## Overview

destructive-guard (`em-workflow/hooks/destructive-guard.py`) judges only the
body of the first here-string (`<<<`) of a shell invocation that has no `-c`
payload. When one shell invocation has several here-strings, the hook also
judges the body bash feeds to stdin (the last stdin here-string), so a
destructive body placed after the first here-string is no longer allowed.
No verdict the hook gives today is loosened.

## Objectives

- Close a fail-open hole in destructive-guard. When one shell invocation has
  several here-strings (`<<<`), the hook also judges the body bash actually
  feeds to stdin (the last stdin here-string), so a destructive body placed
  after the first here-string is no longer allowed, without loosening any
  verdict the hook gives today.

## Technical Requirements

### Functional Requirements

- **FR1: Judge the last stdin here-string as an additional candidate.**
  When a shell-word segment (SHELL_WORDS: sh/bash/zsh/dash/ksh) has no `-c`
  payload, `extract_shell_payload_anchored()` and its caller in
  `statements()` keep today's candidate, the body of the first here-string,
  handled exactly as today. They also judge the body of the last here-string
  that feeds stdin (FR2) when that is a different here-string from the
  first. Both candidates are re-scanned.
  `bash <<< 'echo hi' <<< 'rm -rf /var/b'` and
  `bash <<< $(:) <<< 'rm -rf /var/b'` are deny.
  `bash <<< 'rm -rf /var/b' <<< 'echo hi'` stays deny.
- **FR2: Only here-strings that feed stdin count for the additional
  candidate.** A here-string feeds stdin when its operator has no
  file-descriptor prefix, or has the prefix 0 touching the operator
  (`Tok.fd_prefix`). A here-string aimed at another descriptor (a digit other
  than 0 touching the operator, e.g. `3<<<`, or a touching `{name}` word,
  e.g. `{fd}<<<`) is never the additional candidate.
  `bash <<< 'echo hi' 0<<< 'rm -rf /var/b'` and
  `bash 3<<< 'echo hi' <<< 'rm -rf /var/b'` are deny.
  `bash <<< 'rm -rf /var/b' 3<<< 'echo hi'` and
  `bash <<< 'rm -rf /var/b' {fd}<<< 'echo hi'` stay deny (the first
  candidate is unchanged).
- **FR3: Per-here-string handling applies to each candidate; the search
  continues past a substitution-only first here-string.** The rules the
  here-string branch already applies to a target word are applied unchanged
  to the first candidate and, separately, to the additional candidate.
  A plain word is the payload. A whole-word quoted substitution gives no
  payload from that here-string (FR7 out of scope). A whole-word unquoted
  substitution is promoted via `_payload_index(words, 1)`, falling back to
  the placeholder. When the first here-string's target is substitution-only
  (quoted or unquoted), today's early return for that here-string still
  decides the first candidate, but the search for the last stdin here-string
  continues past it. `bash <<< "$(:)" <<< 'rm -rf /var/b'` is deny.
- **FR4: Regression cases added before the fix.** Before changing
  `destructive-guard.py`, add the deny cases for the two reproduction inputs,
  plus the FR1-FR3 cases in Test Scenarios, to
  `em-workflow/hooks/tests/destructive-guard-cases.json` in the
  `[decision, label, command]` form (`.claude/rules/hook-tests.md`).
- **FR5: The additional candidate draws on the existing payload budget.**
  Queuing the additional candidate takes one count from
  `MAX_SHELL_PAYLOAD_EXPANSIONS`, the same as any other `-c`/eval/here-string
  payload. When the counter is at zero, the candidate is not queued and the
  existing scan-budget-exceeded ask is held (`asks.hold_scan_budget()`), as
  today.

### Non-Functional Requirements

- **NFR1:** No existing deny / ask case in `destructive-guard-cases.json` is
  removed or changed, and
  `python3 em-workflow/hooks/tests/run-destructive-guard.py` passes in full.
- **NFR2:** Per `.claude/rules/hook-tests.md` (judgment-logic change), the
  plan enumerates cases per read path: number of here-strings, fd prefix
  forms, substitution-only first or last targets (quoted and unquoted), and
  wrapper/grouping forms such as `command <<< ... bash` and
  `{ sh <<< ...; }`. After implementation, the base-commit hook and the new
  hook are run on the same inputs and every changed verdict is checked.
- **NFR3:** The hook keeps evaluating nothing (static analysis only) and adds
  no new runtime dependency.
- **NFR4:** Plugin version is not touched
  (`.claude/rules/core-plugin-version-bump.md`).

## Acceptance Criteria

- [ ] AC-1: `bash <<< 'echo hi' <<< 'rm -rf /var/b'` returns deny.
- [ ] AC-2: `bash <<< $(:) <<< 'rm -rf /var/b'` returns deny.
- [ ] AC-3: The deny cases for AC-1/AC-2 are in
  `em-workflow/hooks/tests/destructive-guard-cases.json` and were added
  before the fix (they fail on the base hook).
- [ ] AC-4: The cases TS-3 through TS-7 and TS-9 through TS-12 are in the
  case file and pass.
- [ ] AC-5: `python3 em-workflow/hooks/tests/run-destructive-guard.py` passes
  with zero failures and keeps all pre-existing cases.
- [ ] AC-6: The base-vs-new verdict comparison in NFR2 has been run. Every
  changed verdict is listed in the Test Scenarios of SPEC.md or
  VERIFICATION.md and goes either from allow on base to deny (or to the
  scan-budget ask) on the new hook, or from ask on base to deny on the new
  hook. No input that is deny or ask on base becomes allow.

## Implementation Approach

### Location

- The here-string loop of `extract_shell_payload_anchored()` in
  `em-workflow/hooks/destructive-guard.py` (lines 4504-4530 at `732eb3bc`),
  which returns at the first `<<<` today.
- Its single call site in `statements()` (around line 12175, the payload
  queuing and budget check).
- The `:918` in the task text is an older line reference.

### Candidate selection

- The `-c` branch takes precedence over here-strings exactly as today and is
  not changed.
- The first here-string candidate is kept as is. The body of the last
  here-string that feeds stdin (no fd prefix, or a touching prefix 0) is
  judged as an additional candidate when it is a different here-string.
- A destructive body in an earlier stdin here-string that a later one
  overrides is still judged (TS-7 stays deny, the same as base).
- Non-stdin here-strings are told apart with the existing mechanisms:
  `Tok.fd_prefix` (a digit touching the operator) and the
  `{name}`-touching detection used by `_args_json_strip_redirections()`.
  `split_redirects()` alone lifts any preceding digit word, whether or not
  it touches the operator.
- Other stdin redirects (`<file`, `<&`, `<>`, here-doc `<<`) are not
  considered when choosing the additional candidate. Their interaction with
  here-strings keeps the base behaviour (out of scope).
- When the additional candidate resolves to the same token as the first
  candidate (for example, both promote to the same following word), it is
  not queued a second time.
- When the additional candidate runs into the payload budget, the existing
  scan-budget-exceeded ask applies (FR5).

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/tests/run-destructive-guard.py` and
  `em-workflow/hooks/tests/destructive-guard-cases.json`: the case runner and
  case file (`.claude/rules/hook-tests.md`).

**External Dependencies:**
- None added (NFR3).

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/destructive-guard-multi-herestring/**`
- `test-docs/destructive-guard-multi-herestring/**`

`feature-docs/destructive-guard-multi-herestring/**` covers
`REQUIREMENTS.md`, `SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`,
`phase-state/`, `tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`,
`retrospect.yaml`, and the design artifacts the design step produces. These
are generated and owned by the phase documents and by
`references/phase-state.md`; this section cites them and restates none of
their rules.

`test-docs/destructive-guard-multi-herestring/**` covers
`test-docs/destructive-guard-multi-herestring/{T}.tests.yaml`, the per-task
test record. It is generated and owned by `implement-phase.md`; this
section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/destructive-guard-multi-herestring/` directory at all; the
declared `test-docs/destructive-guard-multi-herestring/**` entry is still
correct in that case — a declared path that never materializes is not a
violation.

## Test Scenarios

Each scenario is a case in
`em-workflow/hooks/tests/destructive-guard-cases.json`, run by
`python3 em-workflow/hooks/tests/run-destructive-guard.py`.

- [ ] TS-1: `bash <<< 'echo hi' <<< 'rm -rf /var/b'` - deny (reproduction 1;
  allow on base)
- [ ] TS-2: `bash <<< $(:) <<< 'rm -rf /var/b'` - deny (reproduction 2; first
  target unquoted substitution-only; allow on base)
- [ ] TS-3: `sh <<< 'echo a' <<< 'echo b' <<< 'rm -rf /var/b'` - deny (three
  here-strings; the last stdin one is the additional candidate)
- [ ] TS-4: `bash <<< 'echo hi' 0<<< 'rm -rf /var/b'` - deny (explicit fd 0
  is stdin)
- [ ] TS-5: `bash <<< 'rm -rf /var/b' 3<<< 'echo hi'` - deny (fd 3 is not
  stdin; first candidate unchanged; deny on base, stays deny)
- [ ] TS-6: `bash <<< 'rm -rf /var/b' {fd}<<< 'echo hi'` - deny (named fd is
  not stdin; deny on base, stays deny)
- [ ] TS-7: `bash <<< 'rm -rf /var/b' <<< 'echo hi'` - deny (first candidate
  kept; same verdict as base)
- [ ] TS-8: Full existing suite - unchanged (every existing case keeps its
  verdict)
- [ ] TS-9: `bash 3<<< 'echo hi' <<< 'rm -rf /var/b'` - deny (first
  here-string targets fd 3; last stdin here-string is the destructive one;
  the base verdict is confirmed by the NFR2 comparison)
- [ ] TS-10: `bash <<< "$(:)" <<< 'rm -rf /var/b'` - deny (first target
  quoted substitution-only, today no payload, FR7; search continues to the
  last stdin here-string; allow on base)
- [ ] TS-11: `bash 3<<< 'rm -rf /var/b' <<< 'echo hi'` - deny (first
  candidate kept even though it targets fd 3; no loosening vs base)
- [ ] TS-12: `{ bash <<< 'echo hi' <<< 'rm -rf /var/b'; }` - deny (grouping
  read path, NFR2)

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Assumptions

- A-1: bash runs the body of the last here-string that feeds stdin (no fd
  prefix, or a touching prefix 0). The guard keeps judging the first
  here-string as today and also judges that last stdin here-string as an
  additional candidate when it is a different here-string.
- A-2: No verdict the hook gives today is loosened. A destructive body in an
  earlier stdin here-string that a later one overrides is still judged, so
  TS-7 stays deny, the same as base.
- A-3: Other stdin redirects (`<file`, `<&`, `<>`, here-doc `<<`) are not
  considered when choosing the additional candidate. Their interaction with
  here-strings keeps the base behaviour (out of scope).
- A-4: The `-c` branch takes precedence over here-strings exactly as today
  and is not changed.
- A-5: The location is the here-string loop of
  `extract_shell_payload_anchored()` (`em-workflow/hooks/destructive-guard.py`
  lines 4504-4530 at `732eb3bc`), which returns at the first `<<<` today,
  and its single call site in `statements()` (around line 12175, the payload
  queuing and budget check). The `:918` in the task text is an older line
  reference.
- A-6: `Tok.fd_prefix` (a digit touching the operator) and the
  `{name}`-touching detection used by `_args_json_strip_redirections()` are
  the existing ways to tell a non-stdin here-string apart.
  `split_redirects()` alone lifts any preceding digit word, whether or not
  it touches the operator.
- A-7: Decision from the answer to
  `create-spec.requirement-clarification.herestring-selection` (batch,
  codex-consultation, option (c)): keep the first here-string candidate as
  is, and add the last stdin here-string body as a second candidate. The
  search continues past a substitution-only first target. When the extra
  candidate runs into the payload budget, the existing scan-budget-exceeded
  ask applies. This replaces the earlier "judge only the last stdin
  here-string" semantics.
- A-8: When the additional candidate resolves to the same token as the first
  candidate (for example, both promote to the same following word), it is
  not queued a second time.
- A-9: Decision from the answer to `rework.spec-change.ac-6-ask-to-deny`
  (batch-classification-gate, change-spec) and
  `create-spec.ac-6-scenario-scope` (batch, codex-consultation, option (b)):
  AC-6 also accepts a verdict that goes from ask on base to deny on the new
  hook. A changed verdict counts as listed when it is in the Test Scenarios
  of SPEC.md or VERIFICATION.md. No input that is deny or ask on base
  becomes allow.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1 through AC-6 are satisfied

## Open Questions

None.

## References

- Hook test rules: `.claude/rules/hook-tests.md`
- Plugin version rules: `.claude/rules/core-plugin-version-bump.md`
