# Verification Document: cross-feature-plan-edit

## Overview
**Feature**: cross-feature-plan-edit / **SPEC.md**: `feature-docs/cross-feature-plan-edit/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/cross-feature-plan-edit/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml `project.components.main` defines no build command)
- Expected: not applicable

## Test Verification
- Command: `python3 test/run-tests.py` (workflow.yaml `project.components.main.test_command`)
- Expected: exit code 0 on the integrated branch, with every scenario below passing
- Coverage target: no coverage tool is configured; every acceptance criterion of every task maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Scope predicate accepts other features' tasks/*.md only (AC-1; FR1, NFR1) | `other_feature_doc_in_scope` is true for `feature-docs/other/tasks/task0001.md` and its `./`, backslash and `//` spellings; false for `feature-docs/self/tasks/task0001.md` (own feature), `feature-docs/other/tasks/sub/a.md`, `feature-docs/other/tasks/task0001.txt`, `feature-docs/other/phase-state/x.md` and `feature-docs/other/design/mockups/a.md` | Unit |
| TS-2 | Contract and planner wording (AC-2; FR1, FR4) | planner-contract.md condition 4 and the out-of-scope sentence admit a Markdown file directly inside another feature's `tasks/` and keep `phase-state/` and `design/mockups/` excluded; implementation-planner.md stage 2 covers the `tasks/` case and cites the Files invariant; the updated `test_other_feature_docs_planner_contract` matchers reject the base wording | Unit |
| TS-3 | Request, grant, fix and record for a tasks/ path (AC-3; FR2) | For `feature-docs/other/tasks/task0001.md` the stage-1 request result, the stage-2 envelope with its `amend_other_feature` target and the stage-2 fix declaration each validate; phase-state.py appends the `other_feature_doc_fix` record; scope-verify accepts the observed `modified` change of the granted path | Integration |
| TS-4 | Files section change rejected (AC-4; FR3) | A stage-2 result whose amended plan changes the path set under `### Files to Create` / `### Files to Modify` is rejected with `other-feature-doc-fix`; an amendment that changes only other sections, such as acceptance criteria, is accepted | Integration |
| TS-5 | Zero-entry planning result (AC-5; FR5) | A `replace_planning` result with empty `tasks_patch.entries` and no carried task is accepted with at least one `other_feature_doc_fixes` entry and rejected with `tasks_patch.entries` without one; create-plan-phase.md section 2a states the exception | Integration |
| TS-6 | implement-entry on empty tasks (AC-6; FR6) | With create-plan completed, `tasks: {}` and implement pending the script prints `no_tasks` with `skip_to_i3` true; `tasks` absent or not a mapping gives `protocol_error`; implement-phase.md Step I.0 lists `no_tasks` and its handling | Integration |
| TS-7 | Docs-only feature end to end (AC-7; FR7, FR2) | A fixture feature whose only change amends another fixture feature's `tasks/task0001.md` runs from stage-2 validation through the `workflow.yaml` update, implement-entry, Step I.1, Step I.3 and next-action to review and verify with no hand edit; the amended path is in the declared change set and in the review `changed_files` | Integration |
| TS-8 | Full suite (AC-8; NFR1, NFR2, NFR5) | `python3 test/run-tests.py` passes; the existing tasks/ assertions are moved to in scope and the `phase-state/` and `design/mockups/` exclusion assertions remain | Unit/Integration |

## Code Quality Verification
- Format: none configured / Static analysis: none configured
- New and changed tests import the Python standard library only (NFR5)

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Scope predicate admits other features' tasks/*.md only | TS-1 |
| AC-2 | Contract and planner wording state the tasks/ case | TS-2 |
| AC-3 | Request, grant, fix and record work for a tasks/ path | TS-3 |
| AC-4 | A Files path-set change is rejected, an AC-only change accepted | TS-4 |
| AC-5 | Zero-entry planning result admitted only with a fix; section 2a states it | TS-5 |
| AC-6 | implement-entry returns a non-error route with `skip_to_i3` true on empty tasks; Step I.0 documents it | TS-6 |
| AC-7 | Docs-only feature completes end to end without hand edits | TS-7 |
| AC-8 | Existing tests updated, exclusions kept, full suite passes | TS-8 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0002, task0003 | TS-1, TS-2 |
| FR2 | task0001, task0003 | TS-3, TS-7 |
| FR3 | task0001, task0002 | TS-4 |
| FR4 | task0002 | TS-2 |
| FR5 | task0002, task0003 | TS-5 |
| FR6 | task0003, task0004 | TS-6 |
| FR7 | task0003 | TS-7 |
| NFR1 | task0002, task0003 | TS-1, TS-8 |
| NFR2 | task0001, task0003 | TS-8 |
| NFR3 | task0002, task0003 | TS-2 (new contract text adds no gate and no question), TS-7 (the chain runs without a question) |
| NFR4 | task0002 | TS-2 (the untrusted-input and Doc Redaction sentences of the route cover the tasks/ case) |
| NFR5 | task0001, task0002, task0003, task0004 | TS-8 |

## E2E Testing
The project defines no E2E command. TS-7 is an automated chain test that runs
the real scripts on a temporary git fixture inside the unit test suite
(`python3 test/run-tests.py`).
- [ ] TS-7 passes on the integrated branch

## Manual Testing (E2E Not Possible)
- [ ] None. The design step was skipped, so there is no mockup comparison.

## Performance / Security Verification (if applicable)
- TM-1: the scope predicate admits inside another feature's `tasks/` only a four-segment `.md` path and keeps `phase-state/` and `design/mockups/` excluded — checked by TS-1 (normalized spellings, deeper paths, non-`.md` files, own feature)
- TM-2: an empty `tasks_patch.entries` with no carried task is admitted only with a non-empty `other_feature_doc_fixes` — checked by TS-5 (accepted with a fix; rejected with `tasks_patch.entries` without one, with an empty list and with a non-list)
- TM-3: a changed Files path set or a new Files-bullet parse error in the amended plan is rejected with `other-feature-doc-fix`, and the contract makes the planner return `blocked` — checked by TS-4 and TS-2
- TM-4: the amended path is in the declared change set and in the review `changed_files` — checked by TS-7
- TM-5: a symlinked or non-regular current file, or a path absent or not a regular blob at the base commit, is rejected and the file a symlink points to is never compared — checked by the symlink and non-regular cases of TS-4
- TM-6: missing or unresolvable base inputs, oversized and non-UTF-8 content and git failures are reported as `other-feature-doc-fix` without raising and with exit 1, not 2 — checked by the fail-closed cases of TS-4
- TM-7: `no_tasks` is returned only for a parsed-empty `tasks` whose lines read no task id, and workflow-transition takes the zero-task path only for one exact `tasks: {}` line — checked by TS-6 (absent, null, non-mapping and repeated-key cases) and by the transition cases of TS-7

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 8 | 8 | 1 | 0 |
| Success criteria | 8 | 8 | 1 | 0 |
| Requirements coverage | 12 | 12 | 2 | 0 |
| Security (TM-n) | 7 | 7 | 1 | 0 |
| Manual | 0 | 0 | 0 | 0 |
