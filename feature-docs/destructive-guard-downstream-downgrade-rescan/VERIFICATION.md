# Verification Document: destructive-guard-downstream-downgrade-rescan

## Overview
**Feature**: destructive-guard-downstream-downgrade-rescan / **SPEC.md**: `feature-docs/destructive-guard-downstream-downgrade-rescan/SPEC.md` / **IMPLEMENTATION.md**: not written (tier `reduced`, one task, no file shared between tasks)

## Build Verification
- Command: none (Python; `project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 test/run-tests.py`
- Expected: no new failure compared with base_commit
- Coverage target: not set (no coverage tooling in `project.components`)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | The ten AC-1 forms are deny cases in `em-workflow/hooks/tests/destructive-guard-cases.json`, with one pin whose own chunk holds a sink word (AC-1, FR1, FR4, FR5) | The ten forms allow before the fix and deny after it; the pin denies before and after | Unit (hook case) |
| TS-2 | The two AC-2 forms and the three AC-3 forms are deny cases (AC-2, AC-3, FR3, FR4, FR5) | Allow before the fix, deny after it | Unit (hook case) |
| TS-3 | The three AC-4 forms are deny cases, with one outer-statement pin whose own chunk holds a sink word (AC-4, FR2, FR4, FR5) | The first form allows before the fix and denies after it; the other two forms and the pin deny before and after | Unit (hook case) |
| TS-4 | The two AC-5 forms are allow cases (AC-5, FR4, FR5) | Allow before and after the fix | Unit (hook case) |
| TS-5 | `python3 em-workflow/hooks/tests/run-destructive-guard.py` runs every case, and every command of the case table is judged by the base and the current hook (AC-6, FR6, NFR4) | Every case passes; every verdict change is checked | Integration |
| TS-6 | The existing input case of about 60KB is judged (AC-6, NFR2) | A verdict within the runner's 10-second limit | Performance |

The full case list, by the reading paths of FR5 and with the verdict of each
case before and after the fix, is in `tasks/task0001.md`, Test Notes. The
probes named below are in the same section.

## Code Quality Verification
- Format: none (`format_command` is empty)
- Static analysis: none configured

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The ten AC-1 forms deny | TS-1 cases in the runner |
| AC-2 | The two AC-2 forms deny | TS-2 cases in the runner |
| AC-3 | The three AC-3 forms deny | TS-2 cases in the runner |
| AC-4 | The first AC-4 form denies; the second and third stay deny | TS-3 cases in the runner; the base comparison |
| AC-5 | The two AC-5 forms stay allow | TS-4 cases in the runner; the base comparison |
| AC-6 | The runner passes every case; no existing deny or ask case is gone and no existing verdict changed; the verdicts that differ between base and current are only the AC-1 to AC-4 forms that allowed before the fix | TS-5: the runner on the current hook; the runner on the base_commit copy fails exactly the 16 cases marked [C]; the entries of the table at base_commit are unchanged |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-3 |
| FR2 | task0001 | TS-3; probes P-1 and P-2 |
| FR3 | task0001 | TS-1, TS-2; probes N-1 to N-6 |
| FR4 | task0001 | TS-1, TS-2, TS-3, TS-4 |
| FR5 | task0001 | TS-1, TS-2, TS-3, TS-4; the [C] cases fail on the base_commit copy |
| FR6 | task0001 | TS-5 |
| NFR1 | task0001 | Manual: code review |
| NFR2 | task0001 | TS-6; manual: code review of the added finding |
| NFR3 | task0001 | Manual: changed-files check and comment review |
| NFR4 | task0001 | TS-5 |

## E2E Testing
- Command: `python3 em-workflow/hooks/tests/run-destructive-guard.py` (`project.components.main.e2e_test_command`)
- [ ] Every case of the case table passes against the current hook, none by timeout
- [ ] Run against the base_commit copy of `em-workflow/hooks/` (in a temporary directory outside the repository, with the hook's sibling modules), the runner fails exactly the 16 cases that `tasks/task0001.md` marks [C], and no other case
- [ ] Judged by both copies, probes P-1 to P-3 change from allow to deny, and probes N-1 to N-6 give the same verdict on both

## Manual Testing (E2E Not Possible)
- [ ] Outside `feature-docs/` and `test-docs/`, the only files changed from base_commit are `em-workflow/hooks/destructive-guard.py` and `em-workflow/hooks/tests/destructive-guard-cases.json` (NFR3)
- [ ] The entries of the case table at base_commit are all present, unchanged and in order, before the new block (FR6)
- [ ] No case for a gap listed in SPEC.md, Scope Boundaries, was added to the case table
- [ ] No comment or docstring in the hook still describes the C5 mark as concerning the host statement only (NFR3)
- [ ] No import, no file-system access and no evaluation of a command or a substitution is added to the hook (NFR1, NFR3)

## Performance / Security Verification (if applicable)
- NFR2: every case, the existing input of about 60KB included, is judged within the runner's 10-second limit (TS-6)
- TM-1: A body whose downstream stage, or the stage after an enclosing group's closer, only the prior FR4 downgraded is marked and re-scanned — checked by the TS-1 and TS-2 deny cases, by the first TS-3 form and by probe P-3
- TM-2: The same holds for an outer statement and its downstream — checked by the TS-3 cases and by probes P-1 and P-2, which allow on the base copy and deny on the current hook
- TM-3: The restored reading does not replace the recorded destination — checked by the TS-1 pin and the TS-3 pin, which deny before and after
- TM-4: The restored finding adds no walk over the statement table — checked by code review and by the runner reporting no timeout (TS-6)

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios (TS-1 to TS-6) | 6 | 6 | 0 | 0 |
| Repository tests | 1 | 1 | 0 | 0 |
| E2E (runner, base copy, probes) | 3 | 0 | 3 | 0 |
| Manual checks | 5 | 0 | 0 | 5 |
| Performance / security (NFR2, TM-1 to TM-4) | 5 | 4 | 0 | 1 |
| Total | 20 | 11 | 3 | 6 |
