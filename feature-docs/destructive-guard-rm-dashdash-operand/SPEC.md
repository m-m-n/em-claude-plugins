# Feature: destructive-guard-rm-dashdash-operand

## Overview

The destructive guard's `check_rm()` judges the dash-leading operands that
follow `--` in an rm invocation as deletion targets. As a result,
`rm -rf -- -targets` is no longer allowed. Only `check_rm()`'s target filter
and its descriptions change; operand numbering, recursive-flag reading and the
companion operand sets stay as they are.

## Objectives

- An rm invocation's dash-leading operands after `--` are judged as deletion
  targets, so `rm -rf -- -targets` is no longer allowed.

## Acceptance Criteria

- [ ] AC1: `rm -rf -- -targets` yields deny with reason id `rm-recursive`.
- [ ] AC2: `destructive-guard-cases.json` contains a deny case
  `rm -rf -- -targets` with `{"rule": "rm-recursive"}`, and the case runner
  passes.
- [ ] AC3: A dash-leading operand after `--` follows the same rules as other
  targets. `rm -rf -- -$X` yields ask with `rm-unresolvable`. `rm -rf -- -`
  and `rm -rf -- -- /var/x` yield deny with `rm-recursive`, and the
  designations include the dash-leading target. `rm -- -x` (non-recursive)
  stays allow.
- [ ] AC4: The recursive-flag reading is unchanged. `rm -- -rf` yields deny
  with `rm-recursive`, and `rm -f -- -r /var/x` stays deny.
- [ ] AC5: `rm_protected_operand_numbers()`, `has_qualifying_rm_operand()` and
  `write_targets()` behave as before. The existing pins in
  `tests/test_destructive_guard_mixed_rm_precedence.py` 608-617 pass
  unchanged. `rm -rf -- -=<protected self-config path>` yields deny with
  `rm-recursive`, not a self-modification ask.
- [ ] AC6: No existing deny/ask case changes to allow. Test expectations that
  conflict with FR1 are updated to the new verdicts:
  `tests/test_destructive_guard_rm_reason_positions.py` 270-273, 275-278,
  285-288, 295-298, 396-403 and 628.
- [ ] AC7: `python3 -m unittest discover -s tests` and
  `python3 em-workflow/hooks/tests/run-destructive-guard.py` both pass.

## Technical Requirements

### Functional Requirements

- **FR1: Judge dash-leading operands after --** — `check_rm()` judges every
  operand that `_number_rm_operands()` counts. This includes words after the
  first `--` that start with `-`, among them a lone `-` and any further `--`.
  Operator-syntax words stay excluded, as before. Each such operand gets
  deny / ask / allow through the same steps as any other target: root shape
  (`rm-root`), unresolvable expansion, parent reference or glob
  (`rm-unresolvable`), the safe-root exception, then `rm-recursive`.
- **FR2: Operand numbering unchanged** — Operand numbering and the position
  designations (Nth rm, Mth target) keep the existing `--` rule of
  `_number_rm_operands()`. Only the set of judged targets grows.
- **FR3: Both routes covered** — The change applies to plain `rm`
  invocations and to the substitution-headed route
  (`route_substitution_headed_statement` -> `check_rm`), under both lexer
  readings, because both reach the same `check_rm()`.
- **FR4: Recursive-flag reading unchanged** — `check_rm()`'s recursive
  detection (`short_flags(args)` and `has(args, "--recursive")` over all
  args, words after `--` included) is not changed. A non-recursive command
  shaped like `rm -- -rf` changes from allow to deny.
- **FR5: Only check_rm's filter changes** — `rm_protected_operand_numbers()`,
  `has_qualifying_rm_operand()` and `write_targets()` keep their current
  behaviour, including skipping dash-leading words. The docstrings of
  `rm_protected_operand_numbers()` and `has_qualifying_rm_operand()` are
  rewritten. They currently say their operands are "the ones check_rm()
  judges". They will instead say that their operand set is a subset of
  `check_rm()`'s judged set that leaves out dash-leading words.
- **FR6: check_rm descriptions updated** — The `check_rm()` docstring and the
  inline comment above the target filter currently say a dash-leading operand
  after `--` is "numbered and never judged". They are rewritten to describe
  FR1. The phrases that tests pin are kept: "`--`" in the `check_rm` and
  `rm_target_designation` docstrings, and "set", "operand number" and
  "_number_rm_operands" in the `rm_protected_operand_numbers` docstring.

### Non-Functional Requirements

- **NFR1 - No deny/ask to allow regression:** No existing deny/ask case
  changes to allow. This covers `destructive-guard-cases.json` and every
  unittest suite.
- **NFR2 - Hook case-file rules:** Follow `.claude/rules/hook-tests.md`. Add
  the regression case to `destructive-guard-cases.json`, with a rule id where
  the reason matters. Do not delete existing deny/ask cases. Run
  `python3 em-workflow/hooks/tests/run-destructive-guard.py` in the same
  change.
- **NFR3 - Judgment-logic change procedure:** Follow
  `.claude/rules/hook-tests.md` (changing judgment logic). At planning time,
  list the cases for each reading route: plain rm, substitution-headed rm,
  wrapper-prefixed rm, and rm in compound statements. After implementation,
  feed the same inputs to the base-commit hook and the new hook, and check
  every changed verdict.
- **NFR4 - Plugin version unchanged:** Do not change the plugin version in
  this change; the GitHub Actions workflow raises the patch version.

## Implementation Approach

### Scope of change

| Item | Change |
|------|--------|
| `check_rm()` target filter | Judges every operand `_number_rm_operands()` counts, dash-leading words after `--` included (FR1) |
| `check_rm()` docstring and inline comment above the target filter | Rewritten to describe FR1; pinned phrases kept (FR6) |
| `_number_rm_operands()` | Unchanged (FR2) |
| `check_rm()` recursive detection | Unchanged (FR4) |
| `rm_protected_operand_numbers()`, `has_qualifying_rm_operand()` | Behaviour unchanged; docstrings rewritten to state a subset of `check_rm()`'s judged set that leaves out dash-leading words (FR5) |
| `write_targets()` | Unchanged (FR5) |
| `destructive-guard-cases.json` | Regression case added (NFR2, AC2) |
| `tests/test_destructive_guard_rm_reason_positions.py` | Expectations at the lines listed in AC6 updated to the new verdicts |

### Data Flow

```
plain rm statement ───────────────────────────────┐
substitution-headed statement                     │
  -> route_substitution_headed_statement ─────────┤
                                                  v
                                            check_rm()
                                              ├─ recursive detection (unchanged)
                                              ├─ _number_rm_operands() (unchanged numbering)
                                              └─ judged targets = every counted operand
                                                   -> rm-root / rm-unresolvable /
                                                      safe-root exception / rm-recursive
```

### Assumptions

- **A1:** Recursive detection keeps scanning words after `--`. The
  allow->deny change for a non-recursive `rm -- -rf` shape is accepted.
  Reason: answer to `requirement.recursive-flag-after-dashdash`
  (`keep_flag_reading`). Stopping the flag scan at `--` would turn existing
  denies such as `rm -f -- -r /var/x` into allow. Impact: medium.
  Reversible: yes.
- **A2:** Only `check_rm()`'s target filter changes. The protected,
  qualifying and write-target sets keep excluding dash-leading words, and
  their docstrings say they are a subset of `check_rm`'s judged set. Reason:
  answer to `requirement.companion-dash-exclusions` (`check_rm_only`). A
  dash-leading word is a relative path and cannot name a real protected
  self-config path. The existing pin
  `test_a_dash_leading_operand_is_numbered_but_never_protected` stays valid.
  Impact: low. Reversible: yes.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/{feature}/**`
- `test-docs/{feature}/**`

`feature-docs/{feature}/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/{feature}/**` covers `test-docs/{feature}/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: `rm -rf -- -targets` - deny `rm-recursive` (regression case in
  `destructive-guard-cases.json` and a unittest).
- [ ] TS-2: `rm -rf -- -cache /tmp/scratch /var/valuable` - deny
  `rm-recursive`; designations [1番目のrmの1番目の対象,
  1番目のrmの3番目の対象].
- [ ] TS-3: `rm -rf -- -- /var/x` - deny `rm-recursive`; designations
  [1番目のrmの1番目の対象, 1番目のrmの2番目の対象].
- [ ] TS-4: `$(printf rm) -rf -- -cache /var/x` - deny `rm-recursive`; both
  operands are designated (substitution route).
- [ ] TS-5: `rm -rf -- -$X` - ask `rm-unresolvable`; `rm -rf -- -*` - ask
  `rm-unresolvable`.
- [ ] TS-6: `rm -rf -- -` - deny `rm-recursive`.
- [ ] TS-7: `rm -- -x` - allow (non-recursive; not a root shape).
- [ ] TS-8: `rm -- -rf` - deny `rm-recursive` (FR4: flag reading unchanged).
- [ ] TS-9: `rm -rf -- -=~/.claude/hooks/x` - deny `rm-recursive`;
  `rm_protected_operand_numbers` still returns an empty set for that operand.
- [ ] TS-10: A wrapper-prefixed form (for example
  `sudo rm -rf -- -targets`) and a compound statement
  (`true; rm -rf -- -targets`) - deny `rm-recursive`.

### Integration Tests

- [ ] TS-11: Compare base and new hook verdicts on the enumerated inputs -
  every allow->deny/ask change is among TS-1 to TS-10. No deny/ask->allow
  change occurs.

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC1 to AC7 are satisfied

## Open Questions

None.

## References

- Hook test rules: `.claude/rules/hook-tests.md`
- Case file: `em-workflow/hooks/tests/destructive-guard-cases.json`
- Case runner: `em-workflow/hooks/tests/run-destructive-guard.py`
- Position-designation tests: `tests/test_destructive_guard_rm_reason_positions.py`
- Mixed-rm precedence tests: `tests/test_destructive_guard_mixed_rm_precedence.py`
