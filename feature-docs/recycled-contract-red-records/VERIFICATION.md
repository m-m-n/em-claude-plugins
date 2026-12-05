# Verification Document: recycled-contract-red-records

## Overview

- **Feature**: recycled-contract-red-records
- **SPEC.md**: `feature-docs/recycled-contract-red-records/SPEC.md`
- **IMPLEMENTATION.md**: not written. The tier is reduced and the feature has a
  single task, so no file is shared between tasks.
- **Task plan**: `feature-docs/recycled-contract-red-records/tasks/task0001.md`
- **THREAT-MODEL.md**: `feature-docs/recycled-contract-red-records/THREAT-MODEL.md`
  (verdict `no-trust-boundary`)

Terms used below:

- **task0003 record**: `test-docs/recycled-task-id-contract/task0003.tests.yaml`
- **task0001 record**: `test-docs/recycled-task-id-contract/task0001.tests.yaml`
- **new module**: `tests/test_recycled_contract_red_records.py`
- **target entries**: AC-1, AC-6, AC-7, AC-8 and AC-9 of the task0003 record
- **added IDs**: the 13 method IDs of `TestParseClassificationTableFailureModes`
  (10) and `TestNonVacuityGuards` (3) in `tests/test_hook_classification_pin.py`,
  in the form `tests.test_hook_classification_pin.<Class>.<method>`
- **checks (a) to (d)**: the four checks of SPEC.md FR4, as the task plan's
  Design section 3 defines them
- **forbidden expressions**: "unverified", "unconfirmed assumption", and the
  word red in ASCII double quotes, matched case-insensitively after whitespace
  normalization

## Build Verification

- **Command**: none. The component `main` has an empty build_command.
- **Expected**: not applicable.

## Test Verification

- **Command** (component `main`), from the repository root:
  `python3 -m unittest discover -s tests`
- **Expected**: no new failure compared with the base commit.
- **Coverage target**: no coverage tool is configured for this repository.
  Coverage is judged by the scenario-to-requirement mapping below.

### Test Scenarios from SPEC.md

TS-1 to TS-4 correspond one-to-one to SPEC.md TS-1 to TS-4. TS-5 to TS-10 are
added here so that every FR and NFR has a verifying item.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | SPEC TS-1 (FR1, FR2, FR4): the new module, run against the two records as they were before the edit | Fails. Check (a) fails on all five target entries; check (b) on AC-1, AC-6 and AC-7 of the task0003 record; check (c) on the 13 added IDs; check (d) on `TestParseClassificationTableFailureModes` | Unit (red observation) |
| TS-2 | SPEC TS-2 (FR1, FR2, FR3, FR4): after the edit, `python3 -m unittest tests.test_recycled_contract_red_records` from the repository root | Exit 0 | Unit |
| TS-3 | SPEC TS-3 (FR4): checks (a) to (d) applied to synthetic records | Rejects a target entry with `red_confirmed: true`; rejects a `red_reason` holding "unverified" in a value folded across lines, one with "unconfirmed assumption" split by a line break, and one with the double-quoted word red; rejects an AC-6 missing one FailureModes ID and one missing one NonVacuityGuards ID; rejects a `red_reason` naming a Test class with no ID in `tests`; accepts a conforming record | Unit |
| TS-4 | SPEC TS-4 (FR2, NFR1, NFR2): `python3 -m unittest discover -s tests` from the repository root | No new failure compared with the base commit. `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_recycled_task_id_contract_task0001_tests_yaml` and `tests.test_tests_yaml_id_resolution.TestRecordResolution.test_record__test_docs_recycled_task_id_contract_task0003_tests_yaml` pass, so all 13 added IDs resolve. The new module is discovered and passes | Integration |
| TS-5 | FR4: non-vacuity guards of the new module | The reader finds AC-1 to AC-9 in the task0003 record and AC-1 to AC-7 in the task0001 record; task0003's AC-4 yields 5 IDs and AC-2 yields 1; every target entry yields a non-empty `red_reason`; task0001's AC-6 starts with its 7 existing IDs in order; the expected method source returns 10 and 3 methods; the target list holds exactly the two records, with no glob or directory scan of `test-docs/` | Unit |
| TS-6 | NFR1: imports and names of the new module | Only standard-library modules are imported, with no YAML library and no other test module (asserted by a test in the module); file, class and method names follow `test/README.md` | Unit + Inspection |
| TS-7 | NFR3: `git diff --stat` of the feature against the base commit | No change under `em-workflow/`, `em-review/` or `plugin-dev/`; `.claude-plugin/marketplace.json`, `tests/test_hook_classification_pin.py` and `test-docs/recycled-task-id-contract/task0002.tests.yaml` unchanged | Command |
| TS-8 | NFR4: diff of the two records against the base commit | In the task0003 record only the `red_confirmed` and `red_reason` lines of the target entries differ. In the task0001 record only AC-6's `tests` and `red_reason` and the top-level `notes` differ. `task_id`, `baseline_failures` and `final_failures` are unchanged in both | Inspection |
| TS-9 | NFR5: search the three changed files for absolute paths under a home directory and for Notion URLs | None found | Command |
| TS-10 | FR1, FR2, FR3: wording review of the edited fields against the task plan's Design sections 1 and 2 | See the manual items below | Manual |

**How TS-1 is checked.** The primary evidence is this feature's task test
record, `test-docs/recycled-contract-red-records/task0001.tests.yaml`, which
records the failures observed before the edit. To reproduce: in a disposable
git worktree at the feature's base commit, place a copy of the new module
under `tests/` and run `python3 -m unittest tests.test_recycled_contract_red_records`
from that worktree's root. Expect a non-zero exit with failures from all four
checks, as listed in the TS-1 row.

## Code Quality Verification

- **Format**: none configured. format_command is empty.
- **Static analysis**: none configured.
- **Change-set containment** (SPEC NFR3): every path changed relative to the
  base commit is one of the following.
  - The task0003 record and the task0001 record, within the fields TS-8 lists.
  - The new module.
  - Files under `feature-docs/recycled-contract-red-records/` or
    `test-docs/recycled-contract-red-records/`.

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | task0003's AC-1, AC-6, AC-7, AC-8 and AC-9 have `red_confirmed: false` and `tests: []`; each `red_reason` names the check actually performed and states that no failure of it was observed before the implementation; no forbidden expression | TS-2 (checks (a), (b)), TS-10 |
| AC-2 | task0001's AC-6 `tests` holds all 10 FailureModes IDs, all 3 NonVacuityGuards IDs and the 7 existing IDs; `red_confirmed` stays `true`; `red_reason` claims no red for the added tests; every Test class named in `red_reason` has an ID in `tests` | TS-2 (checks (c), (d)), TS-4, TS-5, TS-10 |
| AC-3 | task0001's `notes` is consistent with AC-6's list | TS-10 |
| AC-4 | The new module fails against the base-revision records (observed before the edit) and passes after the edit | TS-1, TS-2 |
| AC-5 | `python3 -m unittest discover -s tests` shows no new failure, including `TestRecordResolution` for both records and `tests/test_implementer_tests_yaml_record_contract.py` | TS-4 |
| SC | All functional requirements are implemented and tested; all test scenarios pass; SPEC AC-1 to AC-5 hold | TS-1 to TS-10 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3, TS-10 |
| FR2 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-10 |
| FR3 | task0001 | TS-8, TS-10 |
| FR4 | task0001 | TS-1, TS-2, TS-3, TS-5 |
| NFR1 | task0001 | TS-4, TS-6 |
| NFR2 | task0001 | TS-4 |
| NFR3 | task0001 | TS-7 |
| NFR4 | task0001 | TS-8 |
| NFR5 | task0001 | TS-9 |

## Manual Testing (E2E Not Possible)

The project has no E2E framework, so there is no E2E section. The design step
was skipped, so there is no mockup comparison.

- [ ] **task0003 wording (FR1, TS-10)**: each target entry's `red_reason`
  names the check listed for it in the task plan's Design section 1, says what
  that check showed, and states that no failure of that check was observed
  before the implementation. It adds no fact the previous value did not
  record.
- [ ] **task0001 AC-6 wording (FR2, TS-10)**: AC-6's `red_reason` keeps the
  account of the reds observed for the 7 existing IDs. For the added IDs it
  states that the FailureModes tests were green from their first writing
  against synthetic text, that the escaped-pipe methods were added later by a
  different feature, and that no red of the NonVacuityGuards tests is recorded
  here. It claims no red for any added ID.
- [ ] **task0001 notes (FR3, TS-10)**: `notes` no longer contains "four
  pre-existing tests", names the AC-6 tests the document swap covered as AC-6's
  `red_reason` names them, and states that the IDs this feature added claim no
  observed red. It does not redefine the meaning of `tests`, `red_confirmed` or
  `red_reason`.
- [ ] **Record well-formedness**: both records still parse as YAML with the
  same top-level keys as at the base commit.

## Performance / Security Verification (if applicable)

Not applicable. The THREAT-MODEL.md verdict is `no-trust-boundary`, so there
is no TM-n to verify, and SPEC.md states no performance requirement. NFR5 is
verified as a requirement by TS-9.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Unit tests (TS-1, TS-2, TS-3, TS-5) | 4 | 4 | 0 | 0 |
| Integration (TS-4) | 1 | 1 | 0 | 0 |
| Unit + inspection (TS-6) | 1 | 1 | 0 | 0 |
| Command checks (TS-7, TS-9) | 2 | 2 | 0 | 0 |
| Inspection (TS-8, change-set containment) | 2 | 0 | 0 | 2 |
| Manual review (TS-10: three wording items, record well-formedness) | 4 | 0 | 0 | 4 |
| Security (TM-n) | 0 | 0 | 0 | 0 |
| **Total** | 14 | 8 | 0 | 6 |
