# Verification Document: security-attacker-input-reachability

## Overview
**Feature**: security-attacker-input-reachability / **SPEC.md**: `feature-docs/security-attacker-input-reachability/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/security-attacker-input-reachability/IMPLEMENTATION.md`

## Build Verification
- Command: none (workflow.yaml has no build command for this project)

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: no new failure compared with the implement base_commit
- Coverage target: not measured; the changed artifacts are documents, checked
  by document-contract tests

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Protocol `## Severity` section | Phrase checks in `tests/test_attacker_input_protocol.py` find the attacker-input condition, the two parties not counted as attackers, the rule that an undecided input is treated as reachable and kept, the narrowed exemption (a) and the kept exemption (b); a forged section missing each statement fails; the shape checks of `tests/test_occurrence_condition_protocol.py` still pass | Unit |
| TS-2 | Evaluation contract | `tests/test_attacker_input_evaluation.py` finds item 7 of `## Occurrence Condition` referring to the protocol's `## Severity` section with no C5 or C2 phrase; rule 4 and the `## Reproduction Verification` digest are unchanged (`tests/test_occurrence_condition_evaluation.py`) | Unit |
| TS-3 | review-security skill (em-workflow) | `tests/test_attacker_input_review_security.py` finds the instruction to establish who supplies the input and by which path, the reference to the `## Severity` section and the supplier in `reproduction`; the pinned never-suppress sentence stays; `## reproduction` stays byte-identical to the em-review copy (`tests/test_review_security_prose_reproduction.py`) | Unit |
| TS-4 | THREAT-MODEL template and plan-writing | `tests/test_attacker_input_threat_model.py` finds the supplier line in each TB-n skeleton and the rule that a party that can commit to the repository is not counted as an attacker; the Crossing / Boundary files / Depth order is kept (`tests/test_threat_model_template.py`) | Unit |
| TS-5 | PR #253 round 2 | Applying the new Severity text to the 12 deferred high findings gives the results listed under Manual Testing | Integration (manual) |
| TS-6 | Negative cases | An accidental home-path leak to standard error stays exempt; a temp file readable by another local OS user is kept; instructions inside external tool output that reach a model are kept | Unit + Manual |

## Code Quality Verification
- Format: none / Static analysis: none (workflow.yaml has neither command)

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| SC-1 | Every functional requirement is implemented and tested | Functional Requirements Coverage below; every listed test passes |
| SC-2 | Every test scenario passes | The test command for TS-1 to TS-4 and the automated half of TS-6; the Manual Testing items for TS-5 and TS-6 |
| SC-3 | NFR3 holds: no case where a secret leaks or a permission escape happens is dropped | Performance / Security Verification (NFR3, TM-2) |
| SC-4 | `python3 -m unittest discover -s tests` passes | Run the command; no new failure compared with the implement base_commit |
| SC-5 | NFR5: plugin versions are not changed by hand | No diff between the implement base_commit and the integration tip in any `plugin.json` or in `.claude-plugin/marketplace.json` |
| SC-6 | em-review is unchanged (SPEC A1) | No diff under `em-review/` between the implement base_commit and the integration tip |
| SC-7 | The PR #253 round records are not copied into this repository's feature documents (FR7, SPEC A6) | No file under `feature-docs/security-attacker-input-reachability/` holds content copied from that PR's review round records; only stable_ids are named |
| SC-8 | Documents are complete and the review is finished | IMPLEMENTATION.md, THREAT-MODEL.md, VERIFICATION.md and every task plan exist; the review phase has completed |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-5, TS-6 |
| FR2 | task0001, task0003 | TS-1, TS-2, TS-5 |
| FR3 | task0001 | TS-1, TS-6 |
| FR4 | task0002 | TS-3 |
| FR5 | task0003 | TS-2 |
| FR6 | task0004 | TS-4 |
| FR7 | task0001 | TS-5 |
| FR8 | task0001, task0002, task0003, task0004 | TS-1, TS-2, TS-3, TS-4 |
| NFR1 | task0001, task0002, task0003 | TS-1, TS-2, TS-3 |
| NFR2 | task0001 | TS-1 |
| NFR3 | task0001 | TS-1, TS-6, TM-2 |
| NFR4 | task0001, task0002, task0003, task0004 | TS-1, TS-2, TS-3, TS-4 (each new module is checked to import the standard library only) |
| NFR5 | task0001, task0002, task0003, task0004 | SC-5 (no test scenario) |

## Manual Testing (E2E Not Possible)
- [ ] TS-5: Read the round 2 review record of feature
      tier-verify-retrospect-scripts (PR #253) from that PR's branch, apply the
      new `## Severity` text to each of the 12 deferred high findings below,
      and record each stable_id with its result in the verify result. Do not
      copy the PR's records into this repository.
  - Dismissed (security findings that assume crafted `feature-docs/` YAML):
    216e50e99f0cd8cb, d64a32520856f752, 3c0f9463942e78ff, fa0132d769cad084
  - Dismissed by the same principle (symlinks under `feature-docs/`,
    same-user concurrent rewrite): 9d0277ca46f2c7ea, 416c6c3f9ee093a4,
    5fe78b2b38b790f3
  - Already dismissed by the existing occurrence condition (crafted cyclic
    alias, performance): f717517f2930042b
  - Unaffected (not security, no attacker assumed): 9ff87504a8c7772c,
    b2917111fc920e69, a977331af354799e, 1f09c8ac808bbfe2
- [ ] TS-6: Apply the new `## Severity` text to three findings and record the
      result: an accidental home-path leak to standard error with no attacker
      stays exempt under (b); a temp file readable by another local OS user is
      kept (that user does not already hold the privileges the read gains);
      instructions inside Codex, Antigravity or LLM output that reach a model
      are kept (the external tool is not a party excluded from attackers).

## Performance / Security Verification (if applicable)
- NFR3: no finding where a secret leaks or a permission escape happens is
  dropped — checked by TS-6 and the TM-2 item below.
- TM-1: Who supplies an input, and by which path, is decided from the
  reviewer's or the evaluator's own reading of the code; a supplier claim in
  the reviewed content, in `reproduction` or in THREAT-MODEL.md is never on its
  own the ground for not reporting or dismissing a finding; an undecided
  supplier keeps the finding — checked by the unit tests of task0001 AC-4,
  task0002 AC-3 and task0003 AC-3, and by reading the edited Severity text,
  review-security paragraph and Occurrence Condition item together to confirm
  that none of them lets such a claim alone drop a finding.
- TM-2: Exactly two parties are not counted as attackers (a party that can
  commit to the repository; a process with the same privileges as the user
  who runs the tool), the condition applies only to findings that depend on
  attacker-supplied input, and exemption (b) is unchanged for findings with no
  attacker — checked by the unit tests of task0001 AC-3 and by the TS-6
  manual item.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 6 (TS-1 to TS-6) | 5 (TS-1 to TS-4, TS-6 unit half) | 0 | 2 (TS-5, TS-6) |
| Success criteria | 8 (SC-1 to SC-8) | 2 (SC-1, SC-4) | 0 | 6 (SC-2, SC-3, SC-5, SC-6, SC-7, SC-8) |
| Security | 3 (NFR3, TM-1, TM-2) | 2 (TM-1, TM-2 unit tests) | 0 | 3 (NFR3, TM-1, TM-2) |
