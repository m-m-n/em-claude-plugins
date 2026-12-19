# Verification Document: version-bump-plugin-count-by-name

## Overview

**Feature**: version-bump-plugin-count-by-name / **SPEC.md**: `feature-docs/version-bump-plugin-count-by-name/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/version-bump-plugin-count-by-name/IMPLEMENTATION.md`

"base_commit" below means `workflow.implement.base_commit` in `feature-docs/version-bump-plugin-count-by-name/workflow.yaml`.

## Build Verification

- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification

- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, `tests/test_tests_yaml_id_resolution.py` and `tests/test_recycled_task_id_contract_version_bump.py` included
- Coverage target: not set (workflow.yaml defines no coverage command)

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | In each of the five modules, an in-memory marketplace mapping holds the module's guarded entries plus an entry named third-plugin | The module's marketplace checks pass; in the two digest modules, the canonical digest equals the digest computed without the extra entry | Unit |
| TS-2 | In each of the five modules, an in-memory mapping lacks one guarded entry, or carries a guarded entry under a changed name | The module's check raises AssertionError | Unit |
| TS-3 | batch_policy_option_id: an other-entries list holds em-review, plugin-dev and an unknown entry in an order different from OTHER_PLUGIN_ENTRIES_BASELINE | The list is accepted; a list holding only em-review is still rejected | Unit |
| TS-4 | In the two digest modules, canonicalize the repository marketplace.json | The digest equals the existing MARKETPLACE_NONVERSION_SHA256; changing a non-version field of a guarded entry changes the digest | Unit |
| TS-5 | Run tests/test_tests_yaml_id_resolution.py | The two edited records resolve the renamed test IDs | Integration |
| TS-6 | Inspect the five modules (SPEC.md AC-3 and FR7) | No EXPECTED_PLUGINS_COUNT, no equality check on the length of the plugins list, no pairing of marketplace entries by position; the comments and docstrings FR7 lists describe the name-based check | Static |
| TS-7 | Compare the test IDs and pinned values of the five modules with base_commit (SPEC.md AC-6) | Every base_commit test ID is present, except test_plugins_list_length_unchanged in the goal_vs_spec_divergence and rework_contract_drift modules, which is replaced by test_guarded_entries_found_by_name; the pinned values listed in IMPLEMENTATION.md C4 are unchanged | Static |
| TS-8 | Run the full suite (SPEC.md AC-7) | python3 -m unittest discover -s tests exits 0 | Integration |
| TS-9 | Diff the branch against base_commit (SPEC.md AC-5 and AC-7) | Changed paths are only the five modules, the two records, and this feature's feature-docs and test-docs directories; in each record only acceptance_tests.*.tests values differ; id-mapping-range2.md, marketplace.json and every plugin.json are unchanged; no plugin version changes; the five modules import only standard-library modules | Static |

Scenario details:

- TS-1 and TS-2 run per module: goal_vs_spec_divergence and rework_contract_drift guard em-workflow and em-review; batch_policy_option_id guards em-review and plugin-dev as baseline entries; the two digest modules guard em-review, em-workflow and plugin-dev (IMPLEMENTATION.md C1).
- TS-2 also covers the existing negative proofs kept by FR4, such as `test_matcher_rejects_other_entries_missing_plugin_dev`, `test_entry_lookup_flags_a_missing_entry_name` and `test_digest_check_rejects_a_mutated_nonversion_field`.
- TS-6 phrases to check as removed or rewritten: the comment block of `EXPECTED_PLUGINS_COUNT`, the `plugins-count` item of the retention-matcher lists, "The list keeps marketplace order, which the matcher pairs by", "entry order preserved (a reorder counts as a change)", and muse_consent's "no other marketplace entry changed".
- TS-7 lists test IDs with the unittest loader at base_commit and at the verified commit, and compares them.
- TS-9 compares `git diff --name-only` between base_commit and the verified commit with the allowed set: `tests/test_goal_vs_spec_divergence_version_bump.py`, `tests/test_rework_contract_drift_version_bump.py`, `tests/test_batch_policy_option_id_version_bump.py`, `tests/test_batch_structured_result_output_version_bump.py`, `tests/test_muse_consent_version_bump.py`, `test-docs/goal-vs-spec-divergence/task0011.tests.yaml`, `test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml`, `feature-docs/version-bump-plugin-count-by-name/**`, `test-docs/version-bump-plugin-count-by-name/**`.

## Code Quality Verification

- Format: none (`project.components.main.format_command` is empty)
- Static analysis: none configured; TS-6, TS-7 and TS-9 are the static checks of this feature

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Adding one unrelated entry to the marketplace mapping does not fail any of the five modules' marketplace checks | TS-1 |
| AC-2 | A missing or renamed guarded entry fails each module's marketplace check | TS-2, with the kept negative proofs |
| AC-3 | No EXPECTED_PLUGINS_COUNT, no length equality on plugins, no positional pairing of entries remains | TS-6 |
| AC-4 | MARKETPLACE_NONVERSION_SHA256 is unchanged in the two digest modules and test_marketplace_nonversion_content_unchanged passes | TS-4, TS-8 |
| AC-5 | The two records cite the renamed ID, all records pass test_tests_yaml_id_resolution, only acceptance_tests.*.tests changes, id-mapping-range2.md is unchanged | TS-5, TS-9 |
| AC-6 | Identity, anchor, key-set, version-shape, baseline and digest checks remain; only the renamed test ID changes | TS-7 |
| AC-7 | The full suite passes and the diff stays within the files NFR2 allows | TS-8, TS-9 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-6 |
| FR2 | task0002 | TS-1, TS-2, TS-3, TS-6 |
| FR3 | task0003 | TS-1, TS-2, TS-4 |
| FR4 | task0001, task0002, task0003 | TS-1, TS-2, TS-3 |
| FR5 | task0001 | TS-5, TS-9 |
| FR6 | task0001, task0002, task0003 | TS-4, TS-7 |
| FR7 | task0001, task0002, task0003 | TS-6 |
| NFR1 | task0001, task0002, task0003 | TS-9 |
| NFR2 | task0001, task0002, task0003 | TS-9 |
| NFR3 | task0001, task0002, task0003 | TS-9 |
| NFR4 | task0001, task0002, task0003 | TS-8 |

## E2E Testing

Not applicable: the project has no E2E framework (`project.components.main.e2e_test_command` is empty).

## Manual Testing (E2E Not Possible)

- [ ] FR7: read the rewritten comments and docstrings in the five modules and confirm that each describes the name-based check and none still describes a count or position contract.

## Performance / Security Verification (if applicable)

Not applicable: SPEC.md states no performance requirement, and THREAT-MODEL.md's verdict is `no-trust-boundary`, so there is no mitigation to verify.

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit and integration scenarios (TS-1 to TS-5, TS-8) | 6 | 6 | 0 | 0 |
| Static checks (TS-6, TS-7, TS-9) | 3 | 3 | 0 | 0 |
| Success criteria (AC-1 to AC-7) | 7 | 7 | 0 | 0 |
| Manual review (FR7 wording) | 1 | 0 | 0 | 1 |
| Security mitigations | 0 | 0 | 0 | 0 |
