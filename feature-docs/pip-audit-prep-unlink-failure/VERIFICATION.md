# Verification Document: pip-audit-prep-unlink-failure

## Overview
**Feature**: pip-audit-prep-unlink-failure / **SPEC.md**: `feature-docs/pip-audit-prep-unlink-failure/SPEC.md` / **IMPLEMENTATION.md**: not created (reduced tier: one task, no file shared between tasks) / **THREAT-MODEL.md**: `feature-docs/pip-audit-prep-unlink-failure/THREAT-MODEL.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 test/run-tests.py`
- Focused command: `python3 -m unittest tests.test_sca_pip_lockfile_audit tests.test_sca_pip_manifest_prepared_audit`
- Expected: no new failure compared with base_commit, and every scenario below maps to at least one passing test
- Coverage target: not measured (the project has no coverage tool)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | `_audit_prepared_groups` is called directly with the groups `[a==1.0]` and `[a==2.0]`; only the first prepared-file removal raises a permission error; the execution step counts the files in the redirected temporary directory | One launch, one file observed at that launch, one temporary-file creation, completed false, `pip_prepared_file_removal_failed` in the reasons exactly once (SPEC AC-1) | Unit |
| TS-2 | Two groups and no failure, on the lockfile route and on the manifest route | Exactly one file in the redirected temporary directory at each launch and none afterwards; two launches in group order; the unit completes as before (SPEC AC-2) | Unit |
| TS-3 | Two groups; only the second removal fails | Two launches, the first run's findings kept, completed false, the token present (SPEC AC-3) | Unit |
| TS-4 | A full `run_scan` of a requirements.txt naming one package at two versions; the first removal fails | `skipped` true, `skip_reason` holds the token, and neither `skip_reason` nor `summary` holds the prepared file's path or the temporary directory's path (SPEC AC-4) | Integration |
| TS-5 | An execution-step exception on the first or a later launch; a failure creating or writing a prepared file; the existing tests that pinned all files existing together, rewritten | The exception propagates, at most one prepared file exists at any launch, and none remains afterwards (SPEC AC-5) | Unit |

## Code Quality Verification
- Format: none configured (`format_command` is empty)
- Static analysis: none configured
- Inspection: a failed removal is neither retried nor handed to any later cleanup (NFR1); the removal-failure signal never leaves `_audit_prepared_groups`; the docstrings of the single-group scope and of `_audit_prepared_groups` describe the one-file-at-a-time rule; the tests import the standard library only, redirect the temporary directory, and run no real pip-audit and no network (NFR2)

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | FR1 to FR4 are implemented and tested | TS-1 to TS-5 pass; see Functional Requirements Coverage |
| SC-2 | TS-1 to TS-5 pass | The focused command passes, and the full suite shows no new failure compared with base_commit |
| SC-3 | NFR1 to NFR3 hold | TS-1 (exactly one removal attempt), the Code Quality inspection, and the NFR3 diff check below |
| SC-4 | Code review is complete | The review phase finishes for this feature |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2 |
| FR2 | task0001 | TS-1, TS-3 |
| FR3 | task0001 | TS-1, TS-4 |
| FR4 | task0001 | TS-2, TS-5 |
| NFR1 | task0001 | TS-1 (exactly one removal attempt); Code Quality inspection |
| NFR2 | task0001 | Inspection of the tests behind TS-1 to TS-5 |
| NFR3 | task0001 | Diff check: the change set against base_commit touches neither `em-workflow/.claude-plugin/plugin.json` nor `.claude-plugin/marketplace.json` |

## Manual Testing (E2E Not Possible)
- [ ] Read the diff of `em-workflow/scripts/scan-dependencies.py`: a failed removal is neither retried nor handed to any later cleanup (NFR1)
- [ ] Read the diff: on no path does the removal error's text or a prepared-file path reach the reasons, `skip_reason` or `summary` (complements TS-4 for TM-3)
- [ ] The change set against base_commit touches neither `em-workflow/.claude-plugin/plugin.json` nor `.claude-plugin/marketplace.json` (NFR3)

## Performance / Security Verification
- TM-1: each group's prepared file is a fresh exclusive creation with an unpredictable name in the system temporary directory, outside the project root — checked by TS-1's creation count, the unique-name test across scans, the location tests, and the file-name pattern test in the unchanged-surfaces module (task0001 AC-7)
- TM-2: every prepared file, a leftover one included, is accessible to its owner only — checked by the owner-only mode tests and by the mode check on the file a failed removal leaves behind (task0001 AC-7)
- TM-3: a failed removal surfaces only as `pip_prepared_file_removal_failed` — checked by TS-4: neither `skip_reason` nor `summary` holds a prepared-file path, the temporary directory's path or the removal error's text (task0001 AC-4)

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 5 | 5 | 0 | 0 |
| Success criteria | 4 | 2 | 0 | 2 |
| Requirements coverage | 7 | 5 | 0 | 2 |
| Security (TM-n) | 3 | 3 | 0 | 0 |
| Manual checks | 3 | 0 | 0 | 3 |
