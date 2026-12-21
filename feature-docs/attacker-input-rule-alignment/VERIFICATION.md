# Verification Document: attacker-input-rule-alignment

## Overview
**Feature**: attacker-input-rule-alignment / **SPEC.md**: `feature-docs/attacker-input-rule-alignment/SPEC.md` / **IMPLEMENTATION.md**: not produced (tier `reduced`; no file is declared by more than one task)

Tasks: task0001 (plan-writing and the threat-model template), task0002
(evaluation contract item 7), task0003 (review-security and its byte pins).

## Build Verification
- Command: none (`project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the base commit (NFR4)
- Coverage target: not measured (the changed tests are document-contract
  checks over Markdown files)
- Modules this feature edits: `tests/test_attacker_input_threat_model.py`,
  `tests/test_attacker_input_evaluation.py`,
  `tests/test_attacker_input_review_security.py`,
  `tests/test_review_security_prose_reproduction.py`,
  `tests/test_reproduction_reviewer_instructions.py`
- Module that must pass unchanged: `tests/test_attacker_input_protocol.py`
  (NFR1)

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Read the shipped Finding trust boundaries subsection of plan-writing (task0001) | It cites the attacker-input condition of the Severity section of review-protocol.md and holds neither the unconditional committer sentence nor the unconditional file sentence | Unit |
| TS-2 | Forged plan-writing with the citation removed, or with the unconditional committer sentence restored (task0001) | The check rejects it | Unit |
| TS-3 | Citation present only outside the Finding trust boundaries subsection, for example under the Picking applicable STRIDE categories subsection (task0001) | The check rejects it | Unit |
| TS-4 | Read the filling-rules comment of the threat-model.md template (task0001) | Same citation as plan-writing; the Supplied-by rule kept; short-form skeleton unchanged | Unit |
| TS-5 | Read evaluation contract item 7 (task0002), the review-security attacker-input paragraph (task0003) and the protocol Attacker-supplied input paragraph | All three carry the same scope description; none keeps "input an attacker supplies" | Unit |
| TS-6 | Forged evaluation contract or review-security with the old scope wording or a narrowed scope (task0002, task0003) | The check rejects it | Unit |
| TS-7 | Read item 7 for the reproduced-finding rule (task0002) | It states that the condition is applied also to a reproduced finding, that a failing one is dismissed with "no realistic occurrence" and recorded in dismissed_sites, and that "reproduced" shows only that the steps hold | Unit |
| TS-8 | Forged item 7: reproduced rule removed, a reproduced finding exempted, routed to another reason, or moved after the section (task0002) | The check rejects it | Unit |
| TS-9 | C2/C5 phrase checks over the evaluation contract (task0002) and review-security (task0003) after the edit | No C2 or C5 phrase is present | Unit |
| TS-10 | Refreshed pins in test_review_security_prose_reproduction.py and test_reproduction_reviewer_instructions.py (task0003) | em-workflow entries match the edited skill; em-review entries unchanged; the comment block directly above each constant still names the security-attacker-input-reachability task0002 plan and FR8 and also names this feature's task0003 plan | Unit |
| TS-11 | Full suite run of python3 -m unittest discover -s tests | No new failure compared with the base commit | Integration |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none
  configured
- Each edited test module imports only the standard library and no other test
  module (NFR3); the modules' own import checks verify this

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | plan-writing excludes a committer only within the range of the attacker-input condition, which it cites; a path beyond the party's own privileges is not excluded; the file rule follows the same range | TS-1, TS-2, TS-3 |
| AC2 | The template filling rules state the same as plan-writing | TS-4 |
| AC3 | The scope description is the same in the protocol, item 7 and review-security; the protocol text is unchanged | TS-5, TS-6, TS-11 (`tests/test_attacker_input_protocol.py` passes unchanged) |
| AC4 | The reproduced-finding rule is checked with negative proofs | TS-7, TS-8 |
| AC5 | Scope alignment and the plan-writing/template citation are checked with negative proofs | TS-1 to TS-6 |
| AC6 | Affected pins and phrase constants are updated and existing refresh comments kept | TS-10, TS-11 |
| AC7 | No new failure compared with the base commit | TS-11 |
| SC-1 | All functional requirements are implemented and tested | Functional Requirements Coverage below |
| SC-2 | All test scenarios pass | TS-1 to TS-11 |
| SC-3 | Code review is completed | Review phase result |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-1, TS-2 |
| FR3 | task0001 | TS-4 |
| FR4 | task0002, task0003 | TS-5, TS-6 |
| FR5 | task0002 | TS-7, TS-8 |
| FR6 | task0001, task0002, task0003 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6 |
| FR7 | task0001, task0002, task0003 | TS-1, TS-5, TS-10, TS-11 |
| NFR1 | task0001, task0002, task0003 | TS-9, TS-11 |
| NFR2 | task0001, task0002, task0003 | TS-5, TS-11 |
| NFR3 | task0001, task0002, task0003 | TS-2, TS-3, TS-6, TS-8 |
| NFR4 | task0001, task0002, task0003 | TS-11 |
| NFR5 | task0001, task0002, task0003 | TS-4, TS-10, TS-11 |

## Manual Testing (E2E Not Possible)
- [ ] Read item 7, the review-security attacker-input paragraph and the
      protocol `**Attacker-supplied input.**` paragraph side by side: the
      scope means the same in all three, and the reworded closing parenthetical
      of item 7 does not change what a `reproduced` verification establishes.
- [ ] Read plan-writing `### Finding trust boundaries` and the template
      filling rules: both cite the condition rather than restate it, and the
      limits they state (a path beyond the party's own privileges, a
      restricted process that gets past its restriction) match the protocol's
      without adding or dropping an excluded party (NFR2).

## Performance / Security Verification (if applicable)
- TM-1: item 7 and the review-security attacker-input paragraph keep the
  statement that a supplier claim is never on its own the reason a finding is
  dismissed or not reported, and keep the route for a finding whose supplier
  cannot be decided or established. Checked by the claim-and-route checks of
  `tests/test_attacker_input_evaluation.py` and the supplier-claim matchers of
  `tests/test_attacker_input_review_security.py` passing on the edited
  documents with their constants unchanged (automated, TS-11), and by the
  first manual item above.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 11 | 11 | 0 | 0 |
| Success criteria | 10 | 9 | 0 | 1 |
| Manual review | 2 | 0 | 0 | 2 |
| Security (TM-n) | 1 | 1 | 0 | 0 |
