# Verification Document: destructive-guard-rm-dashdash-operand

## Overview
**Feature**: destructive-guard-rm-dashdash-operand / **SPEC.md**: `feature-docs/destructive-guard-rm-dashdash-operand/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier, one task, no file declared by more than one task) / **THREAT-MODEL.md**: `feature-docs/destructive-guard-rm-dashdash-operand/THREAT-MODEL.md`

## Build Verification
- Command: none (`project.components.main.build_command` and `project.components.destructive-guard-cases.build_command` are empty; the hook is a Python script with no build step)
- Expected: not applicable

## Test Verification
- Command (workflow.yaml `project.components.destructive-guard-cases.test_command`): `python3 em-workflow/hooks/tests/run-destructive-guard.py`
- Command (workflow.yaml `project.components.main.test_command`): `python3 -m unittest discover -s tests`
- Expected: both exit 0. The runner reports every case as passing, with no case marked FAIL or timeout.
- Coverage target: not measured; no coverage tooling is configured. Every scenario below maps to at least one case-table entry, unittest or manual check.

### Test Scenarios from SPEC.md

TS-1 to TS-11 are SPEC.md's TS-1 to TS-11. TS-12 onward are derived from SPEC.md's requirements (the source is named in each row). Unless a row says otherwise, CLAUDE_BATCH is cleared, and the expected result reads decision / reason id. "Designations" are the position designations in the reason (Nth rm, Mth target).

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `rm -rf -- -targets`, and `rm -rf -- -x` (FR1; SPEC AC1, AC2) | deny / rm-recursive for both. The case table holds `rm -rf -- -targets` as a deny case pinned to rule rm-recursive | Unit (case table) + Unit |
| TS-2 | `rm -rf -- -cache /tmp/scratch /var/valuable` (FR1, FR2) | deny / rm-recursive; designations exactly 1番目のrmの1番目の対象 and 1番目のrmの3番目の対象 | Unit (case table) + Unit |
| TS-3 | `rm -rf -- -- /var/x` (FR1, FR2; SPEC AC3) | deny / rm-recursive; designations exactly 1番目のrmの1番目の対象 and 1番目のrmの2番目の対象 | Unit (case table) + Unit |
| TS-4 | `$(printf rm) -rf -- -cache /var/x` and `$(printf rm) -rf -- -targets`: substitution-headed route (FR2, FR3) | deny / rm-recursive for both; the first designates exactly the 1st and 2nd targets of the 1st rm | Unit (case table) + Unit |
| TS-5 | `rm -rf -- -$X` and `rm -rf -- -*` (FR1; SPEC AC3) | ask / rm-unresolvable for both | Unit (case table) |
| TS-6 | `rm -rf -- -` (FR1; SPEC AC3) | deny / rm-recursive; the designation names the 1st target | Unit (case table) + Unit |
| TS-7 | `rm -- -x` (non-recursive), and the control `rm -rf - /tmp/scratch` (a lone dash before any double dash stays an option word) (FR1, FR2; SPEC AC3) | allow for both | Unit (case table) |
| TS-8 | `rm -- -rf`, and `rm -f -- -r /var/x` (FR4; SPEC AC4) | deny / rm-recursive for both | Unit (case table) |
| TS-9 | `rm -rf -- -=~/.claude/hooks/x` (FR5; SPEC AC5) | deny / rm-recursive, not self-modification. `rm_protected_operand_numbers` returns the empty set for that command's arguments. `has_qualifying_rm_operand` returns false for a dash-leading, unresolvable operand after the double dash whose raw form matches the protected self-config pattern. The protected-operand numbering pins of `tests/test_destructive_guard_mixed_rm_precedence.py` pass unchanged | Unit (case table) + Unit |
| TS-10 | Wrapper-prefixed forms (`sudo`, `env`, `command`, an assignment prefix), compound forms (after a semicolon, after an and-list operator, before a pipe, subshell, brace group, after a reserved word, a `bash -c` payload, a substitution body) and the two-line extended-glob form judged under both lexer readings, each with `rm -rf -- -targets` (FR3; NFR3 route list) | deny / rm-recursive for each; the subshell form designates exactly the 1st target | Unit (case table) + Unit |
| TS-11 | Base-commit hook against the new hook on the enumerated inputs: the runner run with the path of a base-commit copy of the hooks directory, and run against the current hook (NFR1, NFR3; SPEC AC6) | Against the current hook every case passes. Against the base-commit copy, only cases this feature added fail, each changes from allow to deny or ask, and each belongs to TS-1 to TS-10. No case changes from deny or ask to allow | Integration |
| TS-12 | Descriptions, read from the hook source (derived from FR5, FR6) | The docstrings of `check_rm` and `rm_target_designation`, and the comment block above `check_rm`'s target filter, no longer say "never judged" and state that a dash-leading operand after the double dash is judged. The docstrings of `rm_protected_operand_numbers` and `has_qualifying_rm_operand` contain "subset" and name `check_rm()`. Every docstring-phrase test of the unittest suite passes | Unit (source inspection) + manual |
| TS-13 | The full suites and the diffs (derived from NFR1, NFR2; SPEC AC6, AC7) | Both test commands exit 0, with no new unittest failure compared with the implement base commit. The case-table diff only appends entries after the last pre-existing case, and every added deny / ask case carries a rule. In `tests/test_destructive_guard_rm_reason_positions.py` only the tests that SPEC.md AC6 lists change | Integration + manual (diff) |
| TS-14 | Diff of the feature against the implement base commit, limited to `em-workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (derived from NFR4) | Neither file is modified | Manual (git diff) |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured
- The case table stays valid for the runner: a malformed case stops the run, so TS-13 covers it.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | `rm -rf -- -targets` yields deny with reason id rm-recursive | TS-1 |
| AC2 | The case table holds the `rm -rf -- -targets` deny case with rule rm-recursive, and the runner passes | TS-1, TS-13 |
| AC3 | A dash-leading operand after the double dash follows the same rules as other targets; the non-recursive `rm -- -x` stays allow | TS-3, TS-5, TS-6, TS-7 |
| AC4 | The recursive-flag reading is unchanged | TS-8 |
| AC5 | The companion functions behave as before; the existing protected-operand pins pass unchanged; the dash-leading protected spelling yields deny / rm-recursive | TS-9, TS-12 |
| AC6 | No existing deny / ask case changes to allow; the listed conflicting expectations are updated | TS-11, TS-13 |
| AC7 | Both test commands pass | TS-13 |
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | TS-1 to TS-14 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3, TS-5, TS-6, TS-7 |
| FR2 | task0001 | TS-2, TS-3, TS-4 |
| FR3 | task0001 | TS-4, TS-10 |
| FR4 | task0001 | TS-8 |
| FR5 | task0001 | TS-9, TS-12 |
| FR6 | task0001 | TS-12 |
| NFR1 | task0001 | TS-11, TS-13 |
| NFR2 | task0001 | TS-1, TS-13 |
| NFR3 | task0001 | TS-11 (the inputs are the per-route cases of task0001's Design) |
| NFR4 | task0001 | TS-14 |

## Manual Testing (E2E Not Possible)
- [ ] TS-12: read the rewritten `check_rm` docstring, the comment above its target filter, the rewritten sentence of the `rm_target_designation` docstring, and the docstrings of `rm_protected_operand_numbers` and `has_qualifying_rm_operand` against the implemented behaviour. This is the positive half that the source-inspection tests cannot judge.
- [ ] TS-13: read the diff of `tests/test_destructive_guard_rm_reason_positions.py` and confirm that only the tests SPEC.md AC6 lists change, and read the case-table diff and confirm it only appends.
- [ ] TS-14: confirm that the feature diff leaves the plugin manifest and the marketplace file untouched.

## Performance / Security Verification
- TM-1: a recursive delete whose target is a dash-leading word after the double dash is no longer allowed, on every reading route. Checked by TS-1 to TS-6 (plain route), TS-4 (substitution-headed route) and TS-10 (wrapper-prefixed, compound and both lexer readings).
- TM-2: the change weakens no verdict the hook already gives. Checked by TS-8 (flag reading unchanged), TS-9 (the protected, qualifying and write-target sets still skip dash-leading words, so `rm -rf -- -=~/.claude/hooks/x` stays in the pool as deny), TS-11 (base against new: every changed verdict goes from allow to deny or ask) and TS-13 (every pre-existing deny / ask case passes unchanged).
- Cost: every case finishes within the runner's per-case timeout (GUARD_TIMEOUT_SECONDS), checked by TS-13.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-14) | 14 | 13 | 0 | 1 |
| Success criteria (AC1 to AC7, SC-1, SC-2) | 9 | 9 | 0 | 0 |
| Security verification (TM-1, TM-2) | 2 | 2 | 0 | 0 |
| Performance verification (per-case timeout) | 1 | 1 | 0 | 0 |
| Additional manual checks (description reading, test and case-table diff reading) | 2 | 0 | 0 | 2 |
