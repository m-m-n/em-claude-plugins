# Verification Document: classify-codex-output

## Overview
**Feature**: classify-codex-output / **SPEC.md**: `feature-docs/classify-codex-output/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/classify-codex-output/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml `project.components.main.build_command` is empty; the feature adds a Python script and changes Markdown documents and Python test modules)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0 on the integrated branch, with no new failure compared with the implement base commit
- Coverage target: not measured; every task Acceptance Criterion maps to at least one test, and every rule of the classification script is exercised on both copies

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Exit 124 and the output holds a valid Codex JSON object with a `findings` array | Timeout skip (`harness_unavailable`), byte-exact | Unit |
| TS-2 | Exit 124 and the output holds a cyber_policy `ERROR: ` line | Timeout skip | Unit |
| TS-3 | Exit 0 and a `findings` object at the start whose text holds `rate limit`, `429` and `flagged for possible cybersecurity risk` | That object returned exactly as written | Unit |
| TS-4 | Exit 1, a valid JSON object at the start, followed by a stderr banner and an `[exited with code N]` line | That object returned exactly as written | Unit |
| TS-5 | The parse fails and an `ERROR: ` line holds the cyber_policy phrase, also in mixed case | cyber_policy refusal skip (`cyber_policy_refused`) | Unit |
| TS-6 | The parse fails and the cyber_policy phrase appears only on lines that do not begin with `ERROR: `, or after leading whitespace | Not the refusal skip | Unit |
| TS-7 | The parse fails and both a cyber_policy `ERROR: ` line and rate-limit wording are present | cyber_policy refusal skip | Unit |
| TS-8 | The parse fails and the output holds `usage limit`, `rate limit` or `too many requests`, in any case | Rate-limit skip (`rate_limited`) | Unit |
| TS-9 | The parse fails and the output holds `429` alone | Non-JSON skip, not the rate-limit skip | Unit |
| TS-10 | The parse fails, a model is passed, exit 1, and an `ERROR: ` line holds `model is not supported`, `unsupported model`, or `does not exist` with the model name | Unsupported-model skip (`harness_unavailable`) | Unit |
| TS-11 | The same `ERROR: ` lines with no model passed, or with exit 0 | Not the unsupported-model skip | Unit |
| TS-12 | The parse fails and no rule matches; empty output; a JSON object whose `findings` is not an array; a JSON array; a missing output file | Non-JSON skip, exit 0 | Unit |
| TS-13 | Every case above run against both script copies, and the two files compared | Identical results; the two files are byte-identical | Integration |
| TS-14 | (planner-added, TM-1) Exit 1 and the output holds the wrapper's `CODEX_TIMEOUT` marker line and no JSON | Not the timeout skip (non-JSON skip) | Unit |
| TS-15 | (planner-added, TM-3) A model name holding pattern metacharacters, with an `ERROR: ` line holding `does not exist` and a different name the model would match only as a pattern; an empty model argument with an `ERROR: ` line holding `does not exist` | Not the unsupported-model skip in either case | Unit |
| TS-16 | (planner-added, TM-5, FR1) Output with undecodable bytes and no JSON; valid JSON at the start followed by undecodable bytes; an output path that names a directory; for each skip outcome, an output carrying a distinctive marker text; a wrong argument count; a non-integer exit code | Non-JSON skip with exit 0; the JSON returned exactly; non-JSON skip with exit 0; each skip equals its literal and holds no marker text; non-zero exit with empty stdout for both argument errors | Unit |
| TS-17 | (planner-added, NFR1) The imports of both script copies, and one input run twice | Standard library only and no network module; identical stdout | Unit |
| TS-18 | (planner-added, FR4, FR7) Step 6 of both agents, and forged Step 6 texts: a hand rule restored, the fallback or the no-rephrase rule dropped, the script's object rewritten, the two plugins differing | The real text runs the script with the exit code the task notification reports, the output file path and the supplied model, returns its object verbatim, falls back to the non-JSON skip, keeps the no-rephrase rule and holds no hand-rule wording; every forgery is rejected | Unit |
| TS-19 | (planner-added, FR5, FR7) Both agents after the temp-file branch is removed | No temp-file heading, `mktemp`, `XXXXXX`, fixed-name ban or `scratchpad_unavailable` skip object; Step 5 holds the no-file instruction and the standard-input warning; the fenced wrapper lines and the background-launch sentences are unchanged | Unit |
| TS-20 | (planner-added, FR6, FR7) Skip Semantics of both protocols, and forged protocols that restore a hand condition or drop the script statement | The codex part of the harness_unavailable entry and the cyber_policy_refused bullet name the classification script; skip values, skip objects, the four retryable values, the Phase R2b statement and the `scratchpad_unavailable` entry are unchanged; every forgery is rejected | Unit |
| TS-21 | (planner-added, FR9) `tests/test_tests_yaml_id_resolution.py` and every re-pointed test module | Every test ID named in a test record resolves; each re-pointed matcher still rejects its forged texts | Unit |
| TS-22 | (planner-added, NFR4) Both `run_codex_exec.sh` copies against the implement base commit | Byte-identical | Verify check |
| TS-23 | (planner-added, FR8 assumption) Both `agy-reviewer.md` files and both `run_agy_exec.py` files against the implement base commit | Byte-identical | Verify check |
| TS-24 | (planner-added, NFR5) The feature's changed-file list against the implement base commit | Contains no `plugin.json` and no `.claude-plugin/marketplace.json` | Verify check |
| TS-25 | (planner-added, NFR3) `python3 -m unittest discover -s tests` on the integrated branch | Exits 0 with no failure | Unit |

## Code Quality Verification
- Format: none configured (workflow.yaml `format_command` is empty)
- Static analysis: none configured; additionally, `python3 em-workflow/scripts/check-plugin-invariants.py .` exits 0

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; TS-1 to TS-21 pass |
| SC-2 | All test scenarios pass | TS-1 to TS-25 |
| SC-3 | Documentation is complete | Both agents and both protocols carry the changes of FR4 to FR7 (TS-18, TS-19, TS-20) |
| SC-4 | Code review is completed | Review phase round record |
| SC-5 | AC-1: both script copies exist and are byte-identical | TS-13 |
| SC-6 | AC-2: the script tests fix every FR2 rule and every case of the base-commit reference evaluator, and their failure before implementation is recorded | TS-1 to TS-12; the task0001 test record shows the failing run |
| SC-7 | AC-3: Step 6 of both agents runs the script and holds no hand classification wording | TS-18 |
| SC-8 | AC-4: no temp-file branch remains in either agent | TS-19 |
| SC-9 | AC-5: Skip Semantics points codex at the script; skip values and the four retryable values unchanged | TS-20 |
| SC-10 | AC-6: both `run_codex_exec.sh` copies unchanged | TS-22 |
| SC-11 | AC-7: `python3 -m unittest discover -s tests` passes | TS-25 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-3, TS-12, TS-13, TS-16 |
| FR2 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6, TS-7, TS-8, TS-9, TS-10, TS-11, TS-12, TS-14, TS-15 |
| FR3 | task0001 | TS-2, TS-3, TS-5, TS-6, TS-7, TS-8, TS-10, TS-12, TS-13 |
| FR4 | task0001 | TS-18 |
| FR5 | task0001 | TS-19 |
| FR6 | task0002 | TS-20 |
| FR7 | task0001, task0002 | TS-13, TS-18, TS-19, TS-20 |
| FR8 | none (assumed: agy is not changed, IMPLEMENTATION.md D1) | TS-23 |
| FR9 | task0001, task0002 | TS-21 |
| NFR1 | task0001 | TS-17 |
| NFR2 | task0001 | TS-1, TS-2, TS-3, TS-6, TS-9, TS-11, TS-14, TS-15 |
| NFR3 | task0001, task0002 | TS-25 |
| NFR4 | task0001 | TS-22 |
| NFR5 | task0001, task0002 | TS-24 |

## Manual Testing (E2E Not Possible)
- [ ] Read Step 6 of both codex-reviewer.md files and confirm that the agent passes the exit code, the output file path and the model to the script, does not read the output file itself, and returns the non-JSON skip when the script fails.
- [ ] Read the two edited Skip Semantics entries of both review-protocol.md files and confirm they name the script's results with the outcome names of IMPLEMENTATION.md and restate no detection condition.

## Performance / Security Verification (if applicable)
- TM-1: the timeout skip is decided from exit code 124 alone, never from output text — checked by TS-1, TS-2 and TS-14 (task0001 AC-2).
- TM-2: a JSON object with a `findings` array read from the start of the output is returned verbatim and no string rule runs — checked by TS-3 and TS-4 (task0001 AC-2).
- TM-3: the refusal and unsupported-model rules read only lines beginning exactly with `ERROR: `, the model name is matched literally and an empty model counts as none — checked by TS-6, TS-11 and TS-15 (task0001 AC-2).
- TM-4: a bare `429` never gives the rate-limit skip — checked by TS-9 (task0001 AC-2).
- TM-5: the script never fails on the output's content, skip objects carry no output text, and the agent returns the non-JSON skip when the script fails — checked by TS-12 and TS-16 (task0001 AC-3) and TS-18 (task0001 AC-4).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 25 | 25 | 0 | 0 |
| Code quality | 1 | 1 | 0 | 0 |
| Success criteria | 11 | 10 | 0 | 1 |
| Security (TM-n) | 5 | 5 | 0 | 0 |
| Manual testing | 2 | 0 | 0 | 2 |
