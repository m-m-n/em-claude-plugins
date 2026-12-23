# Feature: tests-yaml-stale-timeout-test-ids

## Overview

Two historical test-docs records list test IDs that no longer resolve:
`test-docs/codex-interactive-guard-hook/task0003.tests.yaml` and
`test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`. This feature
re-points the stale entries of their `tests` lists to the current test IDs
covering the same acceptance criteria. Nothing else in the records changes.

## Objectives

- `python3 -m unittest tests.test_tests_yaml_id_resolution` and
  `python3 -m unittest discover -s tests` pass with no failure from the two
  stale test-docs records, so em-workflow verify no longer has to separate a
  base failure from a real one on every run.

## Technical Requirements

All replacement IDs below share the module prefix
`tests.test_codex_wrapper_timeout_alignment.`.

### Functional Requirements

- **FR1:** Re-point codex-interactive-guard-hook task0003 AC-3 to current
  test IDs. In `test-docs/codex-interactive-guard-hook/task0003.tests.yaml`,
  AC-3's `tests` list replaces the following entries. The other IDs of the
  record stay as they are.

  | Stale entry | Replacement |
  |---|---|
  | `tests.test_codex_wrapper_timeout_alignment.TestBashToolTimeoutDeclaredAtEachInvocationSite.test_em_workflow_step5_declares_600000ms` | `tests.test_codex_wrapper_timeout_alignment.TestBackgroundLaunchAtEachInvocationSite.test_em_workflow_step5_launches_in_background` |
  | `...TestBashToolTimeoutDeclaredAtEachInvocationSite.test_em_review_step5_declares_600000ms` | `tests.test_codex_wrapper_timeout_alignment.TestBackgroundLaunchAtEachInvocationSite.test_em_review_step5_launches_in_background` |

- **FR2:** Re-point codex-wrapper-fallback-removal task0002 AC-1 to the
  current config-timeout test IDs. In
  `test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`, AC-1's
  `tests` list replaces the following entries.

  | Stale entry | Replacement |
  |---|---|
  | `TestConfigTimeoutIsWrapperValue.test_em_workflow_config_timeout_is_540` | `tests.test_codex_wrapper_timeout_alignment.TestConfigTimeoutIsWrapperValue.test_em_workflow_config_timeout_is_86400` |
  | `TestConfigTimeoutIsWrapperValue.test_em_review_config_timeout_is_540` | `tests.test_codex_wrapper_timeout_alignment.TestConfigTimeoutIsWrapperValue.test_em_review_config_timeout_is_86400` |

- **FR3:** Re-point codex-wrapper-fallback-removal task0002 AC-2 and AC-3 to
  the current invocation-site test IDs. In
  `test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`, the three
  `TestBashToolTimeoutDeclaredAtEachInvocationSite.*_declares_600000ms` IDs
  of AC-2 and the three `TestTimeoutNestingRelation.*_nesting_holds` IDs of
  AC-3 are each replaced by the following three IDs, in this order
  (em-workflow Step 5, em-review Step 5, question-resolution
  wrapper-invocation step). The other ACs of the record stay as they are.
  1. `tests.test_codex_wrapper_timeout_alignment.TestBackgroundLaunchAtEachInvocationSite.test_em_workflow_step5_launches_in_background`
  2. `tests.test_codex_wrapper_timeout_alignment.TestBackgroundLaunchAtEachInvocationSite.test_em_review_step5_launches_in_background`
  3. `tests.test_codex_wrapper_timeout_alignment.TestBackgroundLaunchAtEachInvocationSite.test_question_resolution_wrapper_invocation_launches_in_background`

- **FR4:** Only the stale `tests` entries change. Only the stale entries of
  the `tests` lists named in FR1-FR3 change. `task_id`, `baseline_failures`,
  `final_failures`, `red_confirmed`, `red_reason` and every other AC are left
  byte-for-byte unchanged. `tests/test_codex_wrapper_timeout_alignment.py`
  and `tests/test_tests_yaml_id_resolution.py` are not modified.

- **FR5:** Recurrence detection uses the existing generated per-record tests.
  Recurrence is detected by the existing generated tests
  `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_interactive_guard_hook_task0003_tests_yaml`
  and
  `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_wrapper_fallback_removal_task0002_tests_yaml`.
  Each one fails whenever any ID in its record stops resolving. No new test
  module is added. This feature's own acceptance-test record lists these two
  IDs.

### Non-Functional Requirements

- **NFR1:** No file under `em-workflow/` or `em-review/` changes, so the
  plugin version is not touched.
- **NFR2:** The edited records stay within the record notation read by the
  record check (`test/README.md`, "Record notation read by the record
  check"): spaces-only indentation, one single-line scalar per
  block-sequence item.

## Acceptance Criteria

- [ ] **AC-1** (covers FR1, FR5):
  `python3 -m unittest tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_interactive_guard_hook_task0003_tests_yaml`
  passes. Before the change it fails, listing 2 unresolved IDs.
- [ ] **AC-2** (covers FR2, FR3, FR5):
  `python3 -m unittest tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_codex_wrapper_fallback_removal_task0002_tests_yaml`
  passes. Before the change it fails, listing 8 unresolved IDs.
- [ ] **AC-3** (covers FR1, FR2, FR3, FR4):
  `python3 -m unittest tests.test_tests_yaml_id_resolution`, run from the
  repository root, passes every test, including the per-record test for this
  feature's own record.
- [ ] **AC-4** (covers FR4, NFR1): The diff against base touches only the two
  records named in FR1-FR3 (plus this feature's own `feature-docs/` and
  `test-docs/` artifacts). Inside the two records, only `tests` list entries
  change.

## Implementation Approach

### File Structure

Files edited by this feature:

```
test-docs/
├── codex-interactive-guard-hook/
│   └── task0003.tests.yaml        # FR1
└── codex-wrapper-fallback-removal/
    └── task0002.tests.yaml        # FR2, FR3
```

Not modified (FR4):

- `tests/test_codex_wrapper_timeout_alignment.py`
- `tests/test_tests_yaml_id_resolution.py`

### Dependencies

**Internal Dependencies:**
- `tests/test_tests_yaml_id_resolution.py`: generates the per-record tests
  that resolve every ID in a test-docs record (FR5).
- `tests/test_codex_wrapper_timeout_alignment.py`: defines the replacement
  test IDs (FR1-FR3).

**External Dependencies:**
- None.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/tests-yaml-stale-timeout-test-ids/**`
- `test-docs/tests-yaml-stale-timeout-test-ids/**`

`feature-docs/tests-yaml-stale-timeout-test-ids/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/tests-yaml-stale-timeout-test-ids/**` covers
`test-docs/tests-yaml-stale-timeout-test-ids/{T}.tests.yaml`, the per-task
test record. It is generated and owned by `implement-phase.md`; this section
cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/tests-yaml-stale-timeout-test-ids/` directory at all; the declared
`test-docs/tests-yaml-stale-timeout-test-ids/**` entry is still correct in
that case — a declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1 (AC-1, AC-2): Red: before editing, run
  `python3 -m unittest tests.test_tests_yaml_id_resolution` and confirm that
  exactly the two per-record tests fail, with 2 and 8 "attribute not found"
  errors naming the removed classes and methods. Green: after editing, the
  same command passes.

### Integration Tests
- [ ] TS-2 (AC-3): `python3 -m unittest discover -s tests` shows no failure
  in `tests.test_tests_yaml_id_resolution`.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-3 (AC-4):
  `git diff <base> -- test-docs/codex-interactive-guard-hook/task0003.tests.yaml test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`
  shows changes only to lines inside `tests:` lists.

## Assumptions

- **A1:** Historical test-docs records may be edited so that they point at
  the current test IDs covering the same acceptance criterion. Deleting the
  stale IDs without a replacement is not chosen.
- **A2:** The removed `TestBashToolTimeoutDeclaredAtEachInvocationSite` and
  `TestTimeoutNestingRelation` checks are superseded by
  `TestBackgroundLaunchAtEachInvocationSite`. That class checks the same
  three invocation sites, each in its own section, and also fails when a
  foreground Bash-tool timeout is still declared. So it is the replacement
  for codex-wrapper-fallback-removal AC-2/AC-3 and for
  codex-interactive-guard-hook AC-3's Step 5 timeout entries, even though
  the asserted value changed (600000 ms nesting -> background launch). The
  old numeric nesting relation itself is retired and no current test checks
  it.
- **A3:** `TestConfigTimeoutIsWrapperValue.test_*_config_timeout_is_86400`
  replaces `test_*_config_timeout_is_540` for codex-wrapper-fallback-removal
  AC-1. Both check the same config `timeout:` key, now at 86400.
- **A4:** `red_reason` texts that mention 540 / 600000 ms stay unchanged as a
  historical description of the red state at that time. No explanatory
  comment is added to the records.
- **A5:** "A test that detects recurrence" (definition of done) is met by
  the existing generated per-record tests of
  `tests/test_tests_yaml_id_resolution.py`, which already caught this
  defect. No additional mechanism is added.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass

## Open Questions

None.

## References

- Record notation read by the record check: `test/README.md`
