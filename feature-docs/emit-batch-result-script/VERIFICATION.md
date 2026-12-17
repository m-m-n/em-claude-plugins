# Verification Document: emit-batch-result-script

## Overview
**Feature**: emit-batch-result-script / **SPEC.md**: `feature-docs/emit-batch-result-script/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/emit-batch-result-script/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; Python is not built)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with base_commit
- Coverage target: not measured (no coverage tool in the project); every acceptance criterion maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Golden, stopped: the base `## Result format` example (stop point `stop-condition-2`, step `implement`, two-line Japanese resume_conditions) | Exit 0, empty stderr, stdout byte-identical to the base example's eight lines | Unit |
| TS-2 | Golden, completed and once-boundary: the base representative samples of `tests/test_structured_result_conformance.py` | Exit 0; completed / `retrospect` / `none` and phase_done / `none` lines byte-identical to the expected eight lines | Unit |
| TS-3 | Golden, non-terminal: `wait`, `launch`, `wake` with empty and non-empty detail | detail begins with the point's fixed lead; the space, vertical bar, space delimiter and the text follow only when the text is non-empty; state phase_done, reason none, step implement | Unit |
| TS-4 | Escaping: the 14 adversarial values and the already-escaped value in each free-text position | Each line equals the escape rule applied once, with exactly eight LF-terminated lines in key order; an inadmissible value gives exit 1 under its rule | Unit |
| TS-5 | detail normalization and placeholder; resume_conditions line breaks | CR, LF, TAB and space runs collapse to single spaces and the ends are trimmed; whitespace-only detail becomes the fixed placeholder; resume_conditions keeps `\r`, `\n`, `\t` | Unit |
| TS-6 | Violations of rules (a) to (l), and a wrong argument count | Exit 1 (exit 2 for argument count), empty stdout, exactly one stderr line naming the rule and field, with no input value and no input path | Unit |
| TS-7 | Binding to the coverage table | Each of the 14 rows of `## Stop point coverage` yields state stopped and that row's reason code; the comparison fails against a forged table | Integration |
| TS-8 | Size bound | An output of exactly 65536 bytes passes; one byte more gives exit 1 naming `rule (l) output` | Unit |
| TS-9 | batch-terminal-line.md shrink | Heading set as fixed in IMPLEMENTATION.md; Result format states the single emission rule, the invocation, the input document rule and the stop_point vocabulary; the input rules are kept; no citation of a removed heading | Unit |
| TS-10 | Exit-1 handling documented | Result format states: `rule (l)` means no result (fail-closed); any other rule means correcting the input and re-running | Unit |
| TS-11 | develop SKILL.md rewired | バッチ構造化結果 and the three notes state the run-the-script rule; the Read instruction is gone; markers and the cap-reached paragraph are kept; 停止時の報告 is byte-identical | Unit |
| TS-12 | batch-mode.md and implement-phase.md rewired | Structured result runs the script; non-terminal turns name wait / launch / wake by the first-match rule; I.2.a, I.2.b and stop_unreceivable cite the new owner | Unit |
| TS-13 | merge-result.md and merge-result.py re-pointed | Both cite `scripts/emit-batch-result.py` for layout, quoting and escaping, and neither cites `## Escaping`; merge-result rendering tests pass unchanged | Unit |
| TS-14 | Script dependencies and side effects | The script imports only standard-library modules and none for processes or networking; a run creates no file in its working directory or under `em-workflow/scripts/` | Unit |
| TS-15 | Whole suite and recorded test IDs | `python3 -m unittest discover -s tests` shows no new failure compared with base_commit; every test ID named by a `test-docs` record resolves | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | The script takes the seven values and prints the escaped eight lines; a violation gives exit 1 with nothing on stdout (SPEC AC-1) | TS-1, TS-4, TS-6 |
| SC-2 | Non-terminal turns use the same script, with each point's lead at the start of detail (SPEC AC-2) | TS-3, TS-11, TS-12 |
| SC-3 | Golden tests built from the current examples exist and were seen failing before implementation (SPEC AC-3) | TS-1, TS-2, TS-3; the task0001 test record |
| SC-4 | The two documents shrank to the single rule and keep the input rules (SPEC AC-4) | TS-9, TS-10, TS-11 |
| SC-5 | The 14 stop points map to the table's reason codes, checked by a test (SPEC AC-5) | TS-7 |
| SC-6 | Byte compatibility with the consumer (SPEC AC-6) | TS-1, TS-2, TS-4 |
| SC-7 | All references point at the new owner and the suite passes (SPEC AC-7) | TS-12, TS-13, TS-15 |

### Functional Requirements Coverage
Requirement IDs are hyphen-less (`FR1`, `NFR2`) and must string-match the
workflow.yaml `requirements` keys and the SPEC.md numbering exactly —
traceability checks compare these as literal strings.
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002, task0003, task0004 | TS-1, TS-6, TS-9, TS-11, TS-12 |
| FR2 | task0001 | TS-1, TS-2, TS-7 |
| FR3 | task0001 | TS-1, TS-2, TS-4 |
| FR4 | task0001 | TS-3, TS-5 |
| FR5 | task0001 | TS-6, TS-8 |
| FR6 | task0001, task0003, task0004 | TS-3, TS-11, TS-12 |
| FR7 | task0002, task0003, task0004 | TS-9, TS-11, TS-12, TS-13 |
| FR8 | task0002, task0003 | TS-10 |
| FR9 | task0001, task0002, task0003, task0004 | TS-1, TS-2, TS-3, TS-15 |
| NFR1 | task0001 | TS-1, TS-2, TS-4 |
| NFR2 | task0001 | TS-14 |
| NFR3 | task0001 | TS-6 |
| NFR4 | task0001 | TS-14, TS-15 |

## Manual Testing (E2E Not Possible)
- [ ] Read the rewritten `## Result format`, `## Field values` and `## Result on a non-terminal turn` of `em-workflow/references/batch-terminal-line.md`. Confirm that a model can choose every input value from them alone, without the removed sections.
- [ ] Read the rewritten `## バッチ構造化結果` of `em-workflow/skills/develop/SKILL.md` and `## Structured result` of `em-workflow/references/batch-mode.md`. Confirm that both give the same invocation and input document rule, and neither tells the model to assemble the result by hand.

## Performance / Security Verification (if applicable)
- FR5 (l): the output size bound is 65536 bytes UTF-8 including line ends — TS-8.
- TM-1: values are escaped in one pass and the output is exactly eight lines in fixed order; state and reason come only from stop_point. Checked by TS-4: no adversarial value adds a line or key. Checked by TS-7: the result's state and reason follow from stop_point alone.
- TM-2: terminal-control code points in branch, pr_url, normalized detail and resume_conditions (other than CR, LF, TAB there), and line terminators in branch, pr_url and normalized detail, are rejected — checked by TS-6: exit 1 with an empty stdout for each.
- TM-3: the stderr line carries only the rule letter, a closed-set field name and fixed text — checked by TS-6: no input value, no input-supplied key name and no input path in stderr.
- TM-4: the input document is written with the file-writing tool under `/tmp`, and only its path is passed — checked by TS-9, TS-11 and TS-12: all three documents state the rule.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 15 | 15 | 0 | 0 |
| Success criteria | 7 | 7 | 0 | 0 |
| Requirements coverage | 13 | 13 | 0 | 0 |
| Manual reading checks | 2 | 0 | 0 | 2 |
| Security mitigations (TM-n) | 4 | 4 | 0 | 0 |
| Performance (size bound) | 1 | 1 | 0 | 0 |
