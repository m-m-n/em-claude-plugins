# Verification Document: destructive-guard-heredoc-trailing-command

## Overview
**Feature**: destructive-guard-heredoc-trailing-command / **SPEC.md**: `feature-docs/destructive-guard-heredoc-trailing-command/SPEC.md` / **IMPLEMENTATION.md**: not produced (reduced tier; one task, no file shared between tasks) / **THREAT-MODEL.md**: `feature-docs/destructive-guard-heredoc-trailing-command/THREAT-MODEL.md`

## Build Verification
- Command: none. `project.components.main.build_command` is empty; the changed file is a JSON case file, which is not built.
- Expected: not applicable.

## Test Verification
- Command: `python3 em-workflow/hooks/tests/run-destructive-guard.py`, run from the repository root.
- Expected: exit code 0. The last line is `N/N passed`, with both numbers equal to the number of cases in `em-workflow/hooks/tests/destructive-guard-cases.json` plus one (the unattended-demotion check).
- Related suites that read the case table (TS-5): `python3 -m unittest tests.test_destructive_guard_lexer_agreement tests.test_destructive_guard_extglob_units`, run from the repository root. Expected: `OK`, exit code 0.
- Coverage target: not applicable. The expectation suite is case-based; every case must pass.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run `python3 em-workflow/hooks/tests/run-destructive-guard.py` from the repository root and read the lines of the three added cases: A (the quoted-delimiter heredoc `cat > /tmp/p.txt <<'PEOF'` whose body is `rm -rf "$(printf /home/user/valuable)"`, followed after the `PEOF` line by the `run_codex_exec.sh readonly` line), B (the heredoc part of A alone) and C (the trailing line of A alone) | Each of the three lines begins with `ok` followed by `allow`; the last line is `N/N passed`; exit code 0 (AC-1, AC-2, AC-3 / FR1, FR2, FR3) | Integration (expectation suite) |
| TS-2 | Compare `em-workflow/hooks/tests/destructive-guard-cases.json` at `workflow.implement.base_commit` with the current one | The line diff consists of added lines only, with no removed or changed line; every base case, every deny / ask case included, is present with the same decision, label, command and fourth element, and the runner output of TS-1 shows `ok` for each existing deny / ask case (AC-4 / FR3) | Inspection (file comparison) + Integration (runner output) |

### Additional Verification Scenarios (planner-added; not in SPEC.md)
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-3 | Inspect the three cases added by this feature | The only absolute paths in their commands are `/tmp/p.txt` and `/home/user/valuable`; no `~`, no `$HOME`, no other `/home/` path; the only other path references are the `$PWD`-based ones FR1 specifies (NFR1). Each label is Japanese, in the style of the existing labels, states which false positive the case prevents, and differs from the other labels (NFR2) | Inspection (paths mechanical, labels manual) |
| TS-4 | List the files the feature's integration branch changes relative to `workflow.implement.base_commit`, leaving out `feature-docs/destructive-guard-heredoc-trailing-command/` and `test-docs/destructive-guard-heredoc-trailing-command/` | The list is exactly `em-workflow/hooks/tests/destructive-guard-cases.json`: neither `em-workflow/.claude-plugin/plugin.json` nor `.claude-plugin/marketplace.json` is in it (NFR3), and no runner, guard, package or other new file is in it (NFR4) | Inspection (changed-file list) |
| TS-5 | Run `python3 -m unittest tests.test_destructive_guard_lexer_agreement tests.test_destructive_guard_extglob_units` from the repository root; both modules iterate the case table, and the lexer agreement module also checks earlier case blocks against position floors | `OK`, exit code 0 (FR1, FR2, FR3) | Integration (unit test modules) |

## Code Quality Verification
- Format: none (`project.components.main.format_command` is empty).
- Static analysis: none configured. The case file must parse as JSON; the runner loads it before judging any case, so a malformed file fails TS-1.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | The FR1 to FR3 cases are added, and TS-1 and TS-2 pass | TS-1 and TS-2 |
| SC-2 | NFR1 to NFR4 are met | TS-3 (NFR1, NFR2), TS-4 (NFR3, NFR4) |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1: runner `ok` / `allow` for case A; TS-5 |
| FR2 | task0001 | TS-1: runner `ok` / `allow` for cases B and C; TS-5 |
| FR3 | task0001 | TS-1: full passing run; TS-2: additions-only diff against the base commit; TS-5 |
| NFR1 | task0001 | TS-3: path check of the new commands |
| NFR2 | task0001 | TS-3: label check of the new cases |
| NFR3 | task0001 | TS-4: changed-file list excludes both version files |
| NFR4 | task0001 | TS-4: changed-file list holds the case file only |

## Manual Testing (E2E Not Possible)
- [ ] TS-3: judge that the three new labels are Japanese, follow the style of the existing labels, and state which false positive each case prevents (the path part of TS-3 is a mechanical check).

## Performance / Security Verification (if applicable)
- Not applicable. THREAT-MODEL.md's verdict is `no-applicable-threat`, so there is no `TM-n` item. Existing deny cases for a real recursive delete after a heredoc terminator line stay unchanged and passing through TS-1 and TS-2.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios from SPEC.md (TS-1, TS-2) | 2 | 2 | 0 | 0 |
| Additional scenarios (TS-3 to TS-5) | 3 | 2 | 0 | 1 |
| Security (TM-n) | 0 | 0 | 0 | 0 |
| Total | 5 | 4 | 0 | 1 |
