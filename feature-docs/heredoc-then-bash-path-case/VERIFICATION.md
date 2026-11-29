# Verification Document: heredoc-then-bash-path-case

## Overview
**Feature**: heredoc-then-bash-path-case / **SPEC.md**: `feature-docs/heredoc-then-bash-path-case/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier, single task) / **THREAT-MODEL.md**: `feature-docs/heredoc-then-bash-path-case/THREAT-MODEL.md`

## Build Verification
- Command: none. Both components in workflow.yaml (`hooks`, `tests`) have an empty build command.
- Expected: not applicable.

## Test Verification
- Command (component `hooks`): `python3 em-workflow/hooks/tests/run-destructive-guard.py`
  - Expected: every case PASS, exit code 0.
- Command (component `tests`): `python3 -m unittest discover -s tests`
  - Expected: the set of failing test IDs equals the set on the base revision (NFR2). Run it once on the base revision and once on the integrated tree, then compare the two sets.
- Coverage target: not applicable. The suite is data-driven; each added case is itself the coverage of its scenario.

### Test Scenarios from SPEC.md

Commands are written in the case file's JSON string notation (`\n` is a newline).

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Case `cat > /tmp/a <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh` is in the case file | allow, PASS in the destructive-guard runner | Integration (runner) |
| TS-2 | Case `cat > a.md <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh` (relative redirect target) is in the case file | allow, PASS in the destructive-guard runner | Integration (runner) |
| TS-3 | Case `cat > /tmp/a <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh\n` (trailing newline) is in the case file | allow, PASS in the destructive-guard runner | Integration (runner) |
| TS-4 | Existing case 「bash ヒアドキュメントは実行」 (`bash <<'EOF'\nrm -rf /home/user/x\nEOF`) is still in the case file, unchanged | deny, PASS in the destructive-guard runner | Integration (runner) |
| TS-5 | Run `python3 em-workflow/hooks/tests/run-destructive-guard.py` and `python3 -m unittest discover -s tests`, and compare with the base revision | Runner: every case PASS, exit 0. Unittest: failing test ID set equals the base revision's | Integration |
| TS-6 | Diff between the base revision and the integrated tree on every plugin's `.claude-plugin/plugin.json` and the root `.claude-plugin/marketplace.json` (defined here for NFR3; SPEC.md has no scenario for it) | No `version` field changes | Static check |

## Code Quality Verification
- Format: none configured (empty format command for both components).
- Static analysis: none configured. The case file must stay valid JSON in the runner's case format; the runner stops on a malformed case, so TS-5 covers this.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The FR1 allow case is in the case file and PASSes | TS-1 |
| AC-2 | The FR2 (a) and (b) allow cases are in the case file and both PASS | TS-2, TS-3 |
| AC-3 | The deny case 「bash ヒアドキュメントは実行」 remains and PASSes; no base-revision deny / ask case is gone | TS-4, TM-1 item below |
| AC-4 | The destructive-guard runner PASSes every case | TS-5 |
| AC-5 | The unittest failing test ID set equals the base revision's | TS-5 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-5 |
| FR2 | task0001 | TS-2, TS-3, TS-5 |
| FR3 | task0001 | TS-4, TS-5; TM-1 item below |
| FR4 | task0001 | TS-1, TS-2, TS-3, TS-5; manual check of the hook diff below |
| NFR1 | task0001 | TS-1, TS-2, TS-3 (the commands fix the paths); manual check below |
| NFR2 | task0001 | TS-5 |
| NFR3 | task0001 | TS-6 |

## Manual Testing (E2E Not Possible)
- [ ] The three added entries each have exactly three elements (verdict, label, command) and no fourth element (FR1, SPEC.md A-3).
- [ ] The added commands hold no machine-specific path and no real home directory path; the only home path is `/home/user` (NFR1).
- [ ] If the three added cases pass against the base-revision `em-workflow/hooks/destructive-guard.py`, that file has no diff from the base revision (FR4).

## Performance / Security Verification (if applicable)
- TM-1: every base-revision case stays present and unchanged, and the full runner passes after any hook change — checked by comparing the base-revision case list with the integrated one (the base list is an ordered subsequence of the new list, and the remainder is exactly the three added entries; this includes the deny case 「bash ヒアドキュメントは実行」 and every other bash-addressed heredoc deny / ask case), and by the runner result of TS-5.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 6 | 6 | 0 | 0 |
| Success criteria | 5 | 5 | 0 | 0 |
| Manual inspection | 3 | 0 | 0 | 3 |
| Security (TM-n) | 1 | 1 | 0 | 0 |
| Total | 15 | 12 | 0 | 3 |
