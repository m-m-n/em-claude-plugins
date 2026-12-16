# Verification Document: yaml-load-expansion-limits

## Overview
**Feature**: yaml-load-expansion-limits / **SPEC.md**: `feature-docs/yaml-load-expansion-limits/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/yaml-load-expansion-limits/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml project.components.main.build_command is empty; the scripts are interpreted)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Focused run: `python3 -m unittest tests.test_bounded_yaml tests.test_tier_decide_record tests.test_tier_upgrade tests.test_collect_retrospect tests.test_verify_record`
- Expected: the focused run passes; the full run shows no new failure compared with the base commit
- Coverage target: no coverage tool is configured; every scenario below maps to at least one test
- Every adversarial-input test runs in a child process limited to 20 seconds and a 2 GiB address space, one child at a time (NFR4)

### Test Scenarios from SPEC.md
TS-8 and TS-9 are not in SPEC.md: they are added here so that NFR1 and NFR2 each have a verifying scenario. TS-10 and TS-11 are not in SPEC.md either: they are added by the review round 1 rework (task0002, task0003) for the work verify-record.py and collect-retrospect.py do after the read.

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Circular aliases and pending-list growth: `loop: &a [*a, *a, ...]` with thousands of elements, and multi-level wide aliases, placed in tier.yaml, workflow.yaml and roundN.yaml on every FR1 path | Each path fails with its own read-failure code inside the 20 s / 2 GiB child limits; stdout empty; one fixed-code stderr line; nothing written | Integration |
| TS-2 | Merge keys: a nested `<<: [*m, *m]` chain, an explicit `!!merge` tag and one plain merge key on every FR1 path; a quoted `'<<'` key | Every merge key is refused before construction with the path's code; the quoted key is accepted as an ordinary string key | Unit/Integration |
| TS-3 | Boundaries: 8,388,608 and 8,388,609 bytes, depth 64 and 65, 100,000 and 100,001 nodes through each script's path; a copy of the scripts whose common module has lowered limits | At each limit the document is accepted and one unit over it is refused with the path's code; with the lowered copy every FR1 path refuses a document the unmodified scripts accept | Unit/Integration |
| TS-4 | tier record round trip: a Japanese pre_survey_estimate within RECORD_MAX_CHARACTERS but over 1 MiB in UTF-8; decisions over RECORD_MAX_NODES, RECORD_MAX_DEPTH and RECORD_MAX_CHARACTERS | The record is written and the next record call returns it unchanged without record-invalid; the over-limit decisions are decision-invalid and no file is created | Integration |
| TS-5 | upgrade and upgrade-complete with the same merge-key workflow.yaml, then with the same valid workflow.yaml | Both are workflow-unreadable for the merge-key file; both succeed for the valid file | Integration |
| TS-6 | verify-record with a workflow.yaml of fan-out-2 aliases over many levels; an accepted original whose edited text exceeds a common limit | update and `--cap-status` give `workflow-invalid: --workflow` within the time limit and the file keeps its original bytes; the over-limit read-back gives edit-failed and the file keeps its original bytes | Integration |
| TS-7 | Regression: in-limit shared aliases (collect-retrospect copied aliases, the tier ac5 shared values, the verify-record refusal of an alias to an edited mapping) | The same results as before the change | Integration |
| TS-8 | No bytecode and fail-closed loading: each FR1 path run without the interpreter's no-bytecode flag; the common module absent from, or raising in, a copy of the scripts | No `__pycache__` appears under em-workflow/; with the module absent or raising, each path fails with its read-failure code and writes nothing | Integration |
| TS-9 | Dependencies: the imports of the common module, the three scripts and the test modules | The module and the scripts import only PyYAML and the standard library; the test modules import only the standard library | Unit |
| TS-10 | verify-record edit planning and emission: a verify entry member (appended case) and an existing failed_items (replaced case) made of at least 20,000 aliases to one kept block scalar ending in at least 200,000 blank lines; a flow-style batch with a nested multi-line string whose emitted text would be at least 50 times the common byte limit; the emission called in-process past and exactly at the byte limit | Both alias cases are updated with exit 0 inside the 20 s / 2 GiB child limits, every original line byte-identical; the batch case is edit-failed inside the limits with the file byte-identical; the emission stops once its output passes the byte limit by at most one piece and returns a fragment of exactly the limit unchanged | Integration |
| TS-11 | collect-retrospect output size: a 4,000-digit integer shared by aliases in tier.yaml bases and in workflow.yaml failed_items beyond MAX_COPY_BYTES when counted per reference; a nested multi-line string whose dumped text would be at least 50 times MAX_COPY_BYTES; the dump called in-process past the limit; an integer shared by a few aliases | invalid-tier-record, invalid-workflow and invalid-review-round respectively inside the 20 s / 2 GiB child limits, with empty stdout, one fixed-code stderr line and no retrospect.yaml written; the dump stops once its output passes the limit by at most one piece; the in-limit shared integer is written in full at every reference | Integration |

## Code Quality Verification
- Format: none configured (workflow.yaml format_command is empty)
- Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Circular, wide and merge-bomb YAML is refused on every FR1 path within the time and memory limits with the path's code; nothing written | TS-1, TS-2, TS-11 |
| AC-2 | The common limits and the merge-key refusal come from one definition; the three scripts agree on the same input | TS-3 (lowered-limit copy and per-path boundaries) |
| AC-3 | Each limit accepts its boundary and refuses one over (bytes, depth, nodes) | TS-3 |
| AC-4 | tier record writes a Japanese decision within RECORD_MAX_CHARACTERS and returns it on the next call; over-limit decisions are decision-invalid with nothing written | TS-4 |
| AC-5 | A merge-key workflow.yaml is workflow-unreadable for upgrade and upgrade-complete; a valid one succeeds for both | TS-5 |
| AC-6 | verify-record refuses or finishes a deeply shared workflow.yaml within the time limit | TS-6, TS-10 |
| AC-7 | The four modified test modules and `python3 -m unittest discover -s tests` pass | Test Verification commands above |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-3 |
| FR3 | task0001 | TS-3 |
| FR4 | task0001 | TS-1, TS-3 |
| FR5 | task0001 | TS-1 |
| FR6 | task0001 | TS-2, TS-5 |
| FR7 | task0001 | TS-1, TS-2 |
| FR8 | task0001, task0002, task0003 | TS-1, TS-2, TS-6, TS-10, TS-11 |
| FR9 | task0001 | TS-4 |
| FR10 | task0001, task0002 | TS-6, TS-10 |
| FR11 | task0001 | TS-5 |
| FR12 | task0001, task0002 | TS-6, TS-10 |
| FR13 | task0001, task0003 | TS-4, TS-7, TS-11 |
| NFR1 | task0001 | TS-9 |
| NFR2 | task0001 | TS-8 |
| NFR3 | task0001, task0002, task0003 | TS-1, TS-6, TS-10, TS-11 |
| NFR4 | task0001, task0002, task0003 | TS-1, TS-6, TS-10, TS-11 |
| NFR5 | task0001, task0002, task0003 | TS-3, TS-7, TS-10, TS-11 |

## Manual Testing (E2E Not Possible)
- None. No E2E framework exists in this project, and every scenario above is automated.

## Performance / Security Verification (if applicable)
- NFR4: every adversarial-input test is a single child process limited to 20 seconds and a 2 GiB address space; no parallel runs and no load tools.
- TM-1: bounded read refuses input over 8,388,608 bytes before parsing — TS-3 byte boundary on every FR1 path, and the module's bounded read consuming at most 8,388,609 bytes.
- TM-2: node counting at composition and at push time, depth limit, construction only after the checks — TS-1 (wide and circular aliases inside the child limits) and TS-3 (node and depth boundaries).
- TM-3: recursive aliases refused — TS-1 and the module cases `&a [*a]`, `&a {k: *a}`, `&a [&b [*a]]`.
- TM-4: merge-tagged nodes refused before construction on every path — TS-2.
- TM-5: verify-record comparison bounded by the node limit — TS-6 (fan-out-2 aliases refused within the time limit; in-limit shared structure updated within the time limit).
- TM-6: upgrade and upgrade-complete agree — TS-5.
- TM-7: refusals print only the fixed code — the stdout and stderr assertions of TS-1, TS-2 and TS-6 (empty stdout, one fixed-code line, no input text or path).
- TM-8: tier record validates the text it is about to write with the read-side function — TS-4.
- TM-9: verify-record reads the edited text back before writing — TS-6 edit-failed case.
- Review round 1 rework: verify-record's edit planning is bounded by the distinct nodes and lines, and its emission stops at the common byte limit — TS-10; collect-retrospect charges every scalar per reference and stops its dump at MAX_COPY_BYTES — TS-11.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 11 | 11 | 0 | 0 |
| Success criteria | 7 | 7 | 0 | 0 |
| Requirements coverage | 18 | 18 | 0 | 0 |
| Performance / security (NFR4, TM-1 to TM-9, review round 1 rework) | 11 | 11 | 0 | 0 |
