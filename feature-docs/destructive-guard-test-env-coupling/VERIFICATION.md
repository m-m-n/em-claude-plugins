# Verification Document: destructive-guard-test-env-coupling

## Overview
**Feature**: destructive-guard-test-env-coupling / **SPEC.md**: `feature-docs/destructive-guard-test-env-coupling/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier; one task, no file shared between tasks) / **THREAT-MODEL.md**: `feature-docs/destructive-guard-test-env-coupling/THREAT-MODEL.md`

All commands run from the repository root.

## Build Verification
- Command: none (`project.components.main.build_command` is empty; Python, no build step)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Coverage target: not measured (no coverage tool; NFR1 limits test code to the standard library)

### Test Scenarios from SPEC.md

TS-1 to TS-3 come from SPEC.md. TS-4 to TS-6 are added by this document so
that NFR1, NFR2 (CLAUDE_BATCH) and NFR3 each have a verifying scenario.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run `python3 -m unittest tests.test_destructive_guard_command_substitution` with a PATH that reaches `python3` and `git` but not `gio`: a scratch directory holding links to those two programs only. `git` stays reachable because the module's expectation-runner test builds a git fixture. (SPEC AC-1) | Every test passes, `TestUnflaggedTargetReasonTextUnchanged` included | Integration |
| TS-2 | Run `python3 -m unittest tests.test_destructive_guard_command_substitution.TestUnflaggedTargetReasonTextUnchanged` twice: once with HOME set to a directory under the scratch area, once with HOME set to `/`. (SPEC AC-2) | Both runs pass | Integration |
| TS-3 | In the normal environment (`gio` on PATH, usual HOME), run `python3 -m unittest discover -s tests`. Diff `em-workflow/hooks/destructive-guard.py`, and the expected reason-string literal of the target test, against the base commit. (SPEC AC-3, AC-4) | The suite passes; the guard has no diff; the expected literal is unchanged byte for byte | Integration |
| TS-4 | Run the target class (same command as TS-2) with CLAUDE_BATCH set to `1` in the running environment. (NFR2) | Passes | Integration |
| TS-5 | Read the diff of `tests/test_destructive_guard_command_substitution.py` against the base commit. (FR1, FR2, FR4, NFR1, NFR3) | The target test's guard environment has exactly HOME and PATH, built from test constants and a test-created temporary directory holding only an executable `gio` stub, with no CLAUDE_BATCH and nothing taken from the running environment. HOME is not `/` and not under `/tmp` or `/var/tmp`. The delete target is under the fixed HOME, not under the running user's home. The module-wide `run_guard()` / `decision()` and the environment handling of every other test are unchanged. Imports are standard library only. No machine-specific path or real home-directory path appears | Manual (code inspection) |
| TS-6 | Run the target class (same command as TS-2) with TMPDIR set to an empty scratch directory. (NFR3) | The run passes, and the directory is empty afterwards | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | FR1-FR4 are implemented and tested | TS-1, TS-2, TS-3, TS-5 |
| SC-2 | TS-1 to TS-3 all pass | Run TS-1, TS-2 and TS-3 |
| SC-3 | SPEC AC-1 to AC-4 are met | TS-1 (AC-1), TS-2 (AC-2), TS-3 (AC-3, AC-4) |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-5 |
| FR2 | task0001 | TS-2, TS-5 |
| FR3 | task0001 | TS-3 |
| FR4 | task0001 | TS-3, TS-5 |
| NFR1 | task0001 | TS-5 |
| NFR2 | task0001 | TS-1, TS-2, TS-4 |
| NFR3 | task0001 | TS-5, TS-6 |

## Manual Testing (E2E Not Possible)
- [ ] TS-5: code inspection of the diff, as stated in the scenario table

## Performance / Security Verification (if applicable)
- Not applicable: THREAT-MODEL.md's verdict is `no-trust-boundary` (no TM-n), and SPEC.md states no performance requirement.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 6 | 5 | 0 | 1 |
| Code quality | 0 | 0 | 0 | 0 |
| Security (TM-n) | 0 | 0 | 0 | 0 |
| Total | 6 | 5 | 0 | 1 |
