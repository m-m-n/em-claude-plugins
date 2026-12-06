# Verification Document: security-review-cyber-policy-refusal

## Overview
**Feature**: security-review-cyber-policy-refusal / **SPEC.md**: `feature-docs/security-review-cyber-policy-refusal/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/security-review-cyber-policy-refusal/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml `project.components.main.build_command` is empty; the feature changes Markdown documents and Python test modules only)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0 on the integrated branch, with no new failure compared with the implement base commit
- Coverage target: not measured (documentation checks); every task Acceptance Criterion maps to at least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | The parse fails and the output has the line `ERROR: This content was flagged for possible cybersecurity risk. ...` | The reference evaluator built from the real Step 6 gives the `cyber_policy_refused` skip | Unit |
| TS-2 | The same phrase appears only on lines that do not begin with `ERROR: ` (echoed command output, a line with leading whitespace) | The refusal rule is not applied | Unit |
| TS-3 | The phrase in different case (`Flagged For Possible Cybersecurity Risk`) on an `ERROR: ` line | Matches; gives `cyber_policy_refused` | Unit |
| TS-4 | The JSON parses and contains the phrase | Normal result | Unit |
| TS-5 | Exit code 124 together with the refusal line | Timeout skip (`harness_unavailable`) | Unit |
| TS-6 | The refusal line together with rate-limit wording | `cyber_policy_refused` (order check) | Unit |
| TS-7 | Forged Step 6 texts: rule order swapped, skip object values changed, `ERROR: `-line restriction removed, no-rephrase and no-model statement removed | The matchers reject every forgery and accept the real text | Unit |
| TS-8 | Forged texts of the retryable table, the retryable count words and the README group membership, plus a forged Skip Semantics bullet | The matchers reject every forgery and accept the real text | Unit |
| TS-9 | Forged SKILL.md texts: prohibition removed, prose statement removed, the two plugins' sections differing | The matchers reject every forgery and accept the real text | Unit |
| TS-10 | (planner-added, NFR5) The imports of each new test module of this feature | Standard-library modules only | Unit |
| TS-11 | (planner-added, NFR4) The feature's changed-file list against the implement base commit | Contains no `plugin.json` and no `.claude-plugin/marketplace.json` | Verify check |
| TS-12 | (planner-added, FR3 and NFR3) The two Step 6 sections compared after whitespace normalization, and a forged copy differing in one plugin | The real copies are equal; the forged divergence is rejected | Unit |
| TS-13 | (rework, verify SC-6) The pinned region digests of `tests/test_nonterminal_result_contract.py` checked against the current `em-workflow/references/batch-terminal-line.md`, then the full suite `python3 -m unittest discover -s tests` | Every pinned region matches its digest; the suite exits 0 with no failure | Unit |

## Code Quality Verification
- Format: none configured (workflow.yaml `format_command` is empty)
- Static analysis: none configured; additionally, `python3 em-workflow/scripts/check-plugin-invariants.py .` exits 0

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below; TS-1 to TS-9 pass |
| SC-2 | All test scenarios pass | TS-1 to TS-13 |
| SC-3 | Security requirements are satisfied | TM-1 and TM-2 items below; TS-2 and TS-7 |
| SC-4 | Documentation is complete | The ten in-scope documents carry the changes of FR1 to FR6 (TS-7, TS-8, TS-9) |
| SC-5 | Code review is completed | Review phase round record |
| SC-6 | `python3 -m unittest discover -s tests` passes (AC-7) | Test Verification command above; TS-13 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-9 |
| FR2 | task0002 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-7 |
| FR3 | task0002 | TS-6, TS-7, TS-12 |
| FR4 | task0003 | TS-8 |
| FR5 | task0004, task0005 | TS-8 |
| FR6 | task0004, task0005 | TS-8 |
| FR7 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-7, TS-8, TS-9, TS-10, TS-13 |
| NFR1 | task0002, task0003 | TS-2, TS-7 |
| NFR2 | task0002 | TS-4, TS-5 |
| NFR3 | task0001, task0002 | TS-9, TS-12 |
| NFR4 | task0001, task0002, task0003, task0004, task0005 | TS-11 |
| NFR5 | task0001, task0002, task0003, task0004, task0005 | TS-10 |

## Manual Testing (E2E Not Possible)
- [ ] Read the paragraph appended to both `## reproduction` sections and confirm it asks for prose steps and contains no example bypass input.
- [ ] Read the new Step 6 bullet of both codex-reviewer.md files and the new Skip Semantics bullets and confirm they describe the same condition and role split (IMPLEMENTATION.md C2, C3).

## Performance / Security Verification (if applicable)
- TM-1: the refusal is judged only after exit code 124 is excluded and the parse failed, only from lines beginning with `ERROR: `, and a successful parse always wins — checked by TS-2, TS-4, TS-5 and TS-7 (task0002 AC-1, AC-3, AC-5, AC-6).
- TM-2: the reviewer returns the skip object and ends, never rephrases and retries and never chooses another model; the orchestrator selects the next entry — checked by the statement matchers and their removal forgeries in TS-7 (task0002 AC-2, AC-6) and TS-8 (task0003 AC-1, AC-6).

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 13 | 13 | 0 | 0 |
| Code quality | 1 | 1 | 0 | 0 |
| Success criteria | 6 | 5 | 0 | 1 |
| Security (TM-n) | 2 | 2 | 0 | 0 |
| Manual testing | 2 | 0 | 0 | 2 |
