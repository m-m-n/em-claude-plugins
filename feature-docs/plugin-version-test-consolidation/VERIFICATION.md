# Verification Document: plugin-version-test-consolidation

## Overview
**Feature**: plugin-version-test-consolidation / **SPEC.md**: `feature-docs/plugin-version-test-consolidation/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/plugin-version-test-consolidation/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` in workflow.yaml is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`, run from the repository root
- Coverage target: not measured (the project uses the standard-library test runner only and has no coverage tool)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run the new version-match test module against the current tree | Passes, and every entry of the `plugins` list of `.claude-plugin/marketplace.json` (em-review, em-workflow, plugin-dev) has been checked | Unit |
| TS-2 | Run the version-match check on fake in-memory data in which one plugin's two versions differ | Fails with a message that names that plugin | Unit |
| TS-3 | Run `python3 -m unittest discover -s tests` | OK; `tests/test_tests_yaml_id_resolution.py` reports no unresolved ID and no extraction error | Integration |
| TS-4 | Search `tests/*.py` and the `tests` lists of `test-docs/**/*.tests.yaml` for the deleted module names and the FR3 class and method names | Nothing is found: no module file carries a deleted name, no FR3 class or method is defined in its module, no test module imports or loads a deleted module, and no `tests` list holds such an ID. Mentions in docstrings, comments, `red_reason` and `notes` text, and in `baseline_failures` and `final_failures`, are not findings (SPEC A4, A6, FR5) | Inspection |
| TS-5 | Plan-added from SPEC AC-1 and NFR2: compare the tree with M (the merged commit of `main`, IMPLEMENTATION.md D4) for the deleted modules, `tests/test_plugin_version_bump_workflow.py`, every `<plugin>/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` | The 34 FR1 modules and `tests/test_exit4_ac2_test_id_drift.py` are absent; the other listed files are byte-identical to M | Inspection |
| TS-6 | Plan-added from SPEC AC-2 and NFR3: for each of the 12 FR3 modules, compare the test IDs the loader collects now with those at M | The IDs now equal the IDs at M minus exactly the FR3 classes and methods; `tests/test_batch_policies.py` is byte-identical to M | Inspection |
| TS-7 | Plan-added from SPEC AC-4: diff every record against M; the affected records are the 84 of SPEC.md and those `main` added or changed that named a removed ID | In each affected record only `tests` item lines of removed IDs are deleted, and a `tests` key line becomes `tests: []` only where its AC kept no ID; no other line changes; `test-docs/codex-interactive-guard-hook/task0003.tests.yaml` and `test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml` are byte-identical to M; no record outside `test-docs/plugin-version-test-consolidation/` is added, deleted or otherwise changed | Inspection |
| TS-8 | Plan-added from NFR1: inspect the import statements of the new version-match module | Every imported top-level module belongs to the standard library; the module's own import-inspection test passes | Unit |
| TS-9 | Plan-added from review finding eeb39f125b0f576e: run the version-match check with marketplace entries whose `source` is an absolute path outside the repository root, a relative path whose `..` segments leave the root, a directory symlink to the outside, and an inside manifest that is a symlink to an outside manifest | Each plugin is reported as manifest absent, by name; the outside manifest's version string appears in no message; a `source` with `..` that stays inside the root still yields its manifest | Unit |
| TS-10 | Plan-added from review finding 384b0dfc59a87e98: for each test module that the name-only diff from the implement base commit to M lists and that is not an FR1, FR2 or FR3 module, compare the test IDs the loader collects now with those at M, and read the module | No test checks the version value of a plugin or reads a module FR1 or FR2 deletes; the IDs now equal the IDs at M minus only such tests; checks that are not about a plugin version are still there | Inspection |

## Code Quality Verification
- Format: none configured (`format_command` in workflow.yaml is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The FR1 modules and `tests/test_exit4_ac2_test_id_drift.py` do not exist; `tests/test_plugin_version_bump_workflow.py` exists unchanged | TS-5, TS-3 |
| AC-2 | The FR3 classes and methods are gone from their modules and the other tests of those modules remain | TS-6, TS-4 |
| AC-3 | The new version-match test passes on the current tree and fails naming the plugin on a fake mismatch; the plugin set comes from marketplace.json | TS-1, TS-2 |
| AC-4 | No `tests` list holds a removed ID, emptied ACs read `tests: []`, and every other field equals the base | TS-4, TS-7 |
| AC-5 | `python3 -m unittest discover -s tests` passes, `tests/test_tests_yaml_id_resolution.py` included | TS-3 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0002, task0005 | TS-3, TS-4, TS-5 |
| FR2 | task0002, task0005 | TS-3, TS-4, TS-5 |
| FR3 | task0002, task0003, task0004, task0005 | TS-3, TS-4, TS-6, TS-10 |
| FR4 | task0001, task0006 | TS-1, TS-2, TS-9 |
| FR5 | task0002, task0003, task0004, task0005 | TS-3, TS-4, TS-7 |
| FR6 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-3 |
| NFR1 | task0001, task0006 | TS-8 |
| NFR2 | task0001, task0002, task0005 | TS-5 |
| NFR3 | task0002, task0003, task0004, task0005 | TS-6 |

## Manual Testing (E2E Not Possible)
- None: every scenario is a test run or a command-based inspection against M (IMPLEMENTATION.md D4).

## Performance / Security Verification (if applicable)
- Not applicable: SPEC.md has no performance requirement, and THREAT-MODEL.md's verdict is `no-trust-boundary`, so there is no TM item to verify.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit (new version-match module) | 4 (TS-1, TS-2, TS-8, TS-9) | 4 | 0 | 0 |
| Integration (full suite) | 1 (TS-3) | 1 | 0 | 0 |
| Inspection against M | 5 (TS-4, TS-5, TS-6, TS-7, TS-10) | 5 (command-based, run at verify) | 0 | 0 |
| Total | 10 | 10 | 0 | 0 |
