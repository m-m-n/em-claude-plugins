# Verification Document: declared-change-set-guard-margins

## Overview
**Feature**: declared-change-set-guard-margins / **SPEC.md**: `feature-docs/declared-change-set-guard-margins/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/declared-change-set-guard-margins/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components` defines no build command).
- Expected: not applicable.

## Test Verification
- Command (`project.components`): `python3 test/run-tests.py`
- Command (SPEC.md AC-10): `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the implement base commit. Both commands run the same test modules.
- Modules this feature changes, for a quick run: `python3 -m unittest tests.test_declared_change_set_invariants tests.test_deviation_auto_addition tests.test_llm_led_review_user_docs tests.test_spec_template_declared_change_set tests.test_requirements_template_declared_change_set tests.test_tests_yaml_id_resolution`
- Coverage target: not measured (no coverage tooling is configured for the project).

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | G1 over the six named documents and everything under `references/contracts/`, and over a synthetic sample with all three kinds in one sentence | No document is reported; the synthetic sample is detected | Unit |
| TS-2 | Sentence boundaries of G1: a one-sentence violation with a file name such as `SPEC.md`, and samples whose three kinds are split across a `。`, a period followed by an emphasis marker, a blank line or a list item | The one-sentence violation is detected; no split sample is detected | Unit |
| TS-3 | The regression samples of the 2-of-3 places, as is and with a token of the missing kind in an adjacent sentence | Not detected in either form; the samples cover 18 hits: `review-phase.md` 8, `create-spec-phase.md` 4, `create-plan-phase.md` 5, `rework-task-synthesis.md` 1 | Unit |
| TS-4 | The three paragraph samples that hold all three kinds, from `implement-phase.md`, `review-phase.md` and `create-plan-phase.md` | Not detected | Unit |
| TS-5 | G3 on a sample whose two root literals stand in separate paragraphs | Not a carrier | Unit |
| TS-6 | G3 on both templates, on the sample with both literals in one sentence, and over the plugin directory | Both templates and the sample are carriers; the plugin holds no other carrier | Unit |
| TS-7 | The copied matchers in `tests/test_deviation_auto_addition.py` on split samples and on the module's existing samples | Split samples match neither G1 nor G3; existing violation and carrier samples match | Unit |
| TS-8 | The enumeration guard on the current owning documents and templates | The extracted set is not empty, contains `IMPLEMENTATION.md`, `TASK.md` and `THREAT-MODEL.md`, and does not contain `CLAUDE.md` or `SKILL.md`; both enumerations cover it | Unit |
| TS-9 | The enumeration guard on a synthetic template whose enumeration lacks `IMPLEMENTATION.md` | `IMPLEMENTATION.md` is reported as missing | Unit |
| TS-10 | A synthetic em-review entry that keeps the two substrings and rewrites the rest of the description | Accepted | Unit |
| TS-11 | Synthetic em-review entries with an unrelated description, a changed name, author, category or source, an added key or a removed key | Rejected | Unit |
| TS-12 | Every member of the updated member constant against the section of its template, for both templates | Every member appears, `TASK.md` and `THREAT-MODEL.md` included | Unit |
| TS-13 | The diff between the implement base commit and the integration branch | It holds none of the NFR1 documents and no change to the version in `plugin.json` or `marketplace.json` | Integration |
| TS-14 | The whole test suite, the import-restriction tests and `tests/test_tests_yaml_id_resolution.py` included | No new failure compared with the implement base commit | Integration |

## Code Quality Verification
- Format: none configured. / Static analysis: none configured.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | G1 detects nothing in the current documents and detects one-sentence violations | TS-1 |
| AC-2 | Sentence splitting works as specified, and the docstring states the two-sentence limit | TS-2; the docstring test of task0001; reading the docstring of the copy |
| AC-3 | All 18 hits are in a sample, undetected in both forms; the three paragraph samples are undetected | TS-3, TS-4; the hit list in the completion report of task0001 |
| AC-4 | Distant co-listing is no carrier; only the two templates are | TS-5, TS-6 |
| AC-5 | The copied matchers follow the same rules, and the existing samples keep their judgement | TS-7 |
| AC-6 | The guard extracts the right set, passes on both templates and fails on the synthetic one | TS-8, TS-9 |
| AC-7 | The em-review check accepts a rewrite that keeps the substrings and rejects every other change | TS-10, TS-11 |
| AC-8 | `TASK.md` and `THREAT-MODEL.md` are in both sections and both member constants | TS-12 |
| AC-9 | No NFR1 document and no version changed | TS-13 |
| AC-10 | The whole suite passes | TS-14 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-14 |
| FR2 | task0001 | TS-3, TS-4, TS-14 |
| FR3 | task0001 | TS-5, TS-6, TS-14 |
| FR4 | task0003 | TS-7, TS-14 |
| FR5 | task0002 | TS-8, TS-9, TS-14 |
| FR6 | task0004 | TS-10, TS-11, TS-14 |
| FR7 | task0002 | TS-8, TS-12, TS-14 |
| NFR1 | task0001, task0002, task0003 | TS-1, TS-13 |
| NFR2 | task0001, task0002, task0003, task0004 | TS-14 |
| NFR3 | task0002, task0004 | TS-13 |
| NFR4 | task0001, task0002, task0003, task0004 | TS-14 |

## Manual Testing (E2E Not Possible)
- [ ] TS-3: compare the hit list in the completion report of task0001 (document, line on the base revision, missing kind) with the sample records, and confirm that every hit has a record.
- [ ] TS-13: list the changed files of the diff and confirm that they are the seven files of SPEC.md's File Structure, plus the workflow's own entries under `feature-docs/declared-change-set-guard-margins/` and `test-docs/declared-change-set-guard-margins/`.
- [ ] FR4, FR6: read the changed comments and docstrings of `tests/test_deviation_auto_addition.py` and `tests/test_llm_led_review_user_docs.py` and confirm that none still describes the former window, the former normalization or a full-text description pin.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit | 12 (TS-1 to TS-12) | 12 | 0 | 1 (TS-3 hit list) |
| Integration | 2 (TS-13, TS-14) | 1 (TS-14) | 0 | 1 (TS-13) |
| Documentation text | 1 (FR4, FR6 comments and docstrings) | 0 | 0 | 1 |
