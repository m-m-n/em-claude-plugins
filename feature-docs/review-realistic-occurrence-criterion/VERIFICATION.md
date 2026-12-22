# Verification Document: review-realistic-occurrence-criterion

## Overview

**Feature**: review-realistic-occurrence-criterion / **SPEC.md**: `feature-docs/review-realistic-occurrence-criterion/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/review-realistic-occurrence-criterion/IMPLEMENTATION.md`

All checks run on the integrated result, from the repository root. "Base" is
`workflow.implement.base_commit` of `workflow.yaml`.

## Build Verification

- Command: none (the project defines no build command)
- Expected: not applicable

## Test Verification

- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, every test passes
- Coverage target: no line coverage target, because the change is document text. Each new check has at least one forged document that it rejects.

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Read the `medium`, `critical` and `high` items of `## Severity` in the protocol | `medium` has the occurrence condition; `critical` and `high` equal the base text; a forged document without the condition fails | Unit |
| TS-2 | Read the rule not to report in `## Severity` | The rule, the case of several special conditions, the application to all perspectives and severities, and the case of a problem without a trigger are stated; a forged document limited to one perspective fails | Unit |
| TS-3 | Read the exemptions in `## Severity` | (a), every result of (b), judgment by content, undecidable means exempt, no effect on the severity, own definitions for `critical` and `high`, and `medium` for unlikely exempt findings are stated; a forged document without any one of them fails | Unit |
| TS-4 | Read the `<task>` bullet of `codex-reviewer.md` and the Severity floor item of the codex-prompting skill | Both instruct to include the protocol's `## Severity` section verbatim; a forged document with the instruction in `<grounding_rules>` only fails | Unit |
| TS-5 | Run the existing pins of `reviewer.md` | They pass without being refreshed | Unit |
| TS-6 | Search the six referencing documents for the body phrases of the criterion and the exemptions | No phrase appears, and each document refers to the `## Severity` section by name | Unit |
| TS-7 | Read the reason lists of the evaluation contract and of `review-evaluator.md` | Four old values, `not reproduced`, `no realistic occurrence`, in this order; forged lists without the new value or with a changed order fail | Unit |
| TS-8 | Read the evaluator's judgment rules in the evaluation contract | Same condition as `## Severity`, any severity dropped from `findings`, no lowering to `medium`, own findings included, undecided findings not dismissed, no raised severity, protocol read outside the budget | Unit |
| TS-9 | Read the recording rules of the contract, `review-evaluator.md` and Phase R5 | The new reason is recorded at `medium` too; the accountability floor covers critical and high only; the three paths that bypass the evaluator have no orchestrator judgment of the condition | Unit |
| TS-10 | Read Phase R0 step 8 and the round-context suppression | Only `not reproduced` is read back; a forged document that reads the new reason back fails | Unit |
| TS-11 | Run the whole suite | All tests pass, the refreshed ones included; the forged reason lists of `tests/test_reproduction_evaluation_contract.py` (without `not reproduced`, changed order) remain and are rejected | Integration |

## Code Quality Verification

- Format: none (the project defines no format command)
- Static analysis: none

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | `medium` has the occurrence condition; `critical` and `high` are unchanged | TS-1 |
| AC-2 | The rule not to report is general, and the comprehensive skill refers to the section | TS-2, TS-6 |
| AC-3 | The evaluator drops and records findings that fail the condition, and the three documents agree; no orchestrator judgment on the bypassing paths | TS-7, TS-8, TS-9, and the manual reading below |
| AC-4 | Security findings and irreversible results are not dropped, and the exemption does not decide the severity | TS-3, TS-8 |
| AC-5 | Both kinds of reviewers get the same text, and the text is not copied elsewhere | TS-4, TS-5, TS-6 |
| AC-6 | The new reason does not enter `round_context`, and the two read-back rules equal the base text | TS-10, and the comparison with base below |
| AC-7 | Tests exist for the changed rules, refreshed tests keep their detection, and the suite passes | TS-11, and the comparison with base below |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-2 |
| FR3 | task0001 | TS-3 |
| FR4 | task0001, task0002, task0003, task0004 | TS-6 |
| FR5 | task0002 | TS-4 |
| FR6 | task0001 | TS-5 |
| FR7 | task0002 | TS-6 |
| FR8 | task0003 | TS-7 |
| FR9 | task0003 | TS-8 |
| FR10 | task0003, task0004 | TS-9 |
| FR11 | task0003 | TS-7, TS-9 |
| FR12 | task0004 | TS-9 |
| FR13 | task0004 | TS-10 |
| FR14 | task0001, task0002, task0003, task0004 | TS-11 |
| NFR1 | task0003, task0004 | TS-11 |
| NFR2 | task0004 | TS-11 |
| NFR3 | task0002, task0003 | TS-11 |
| NFR4 | task0001, task0002, task0003, task0004 | TS-11 |
| NFR5 | task0003 | TS-11 |

## Manual Testing (E2E Not Possible)

The project has no E2E tests.

- [ ] Comparison with base: `em-workflow/agents/reviewer.md`, `em-workflow/skills/review-security/SKILL.md`, `em-workflow/references/review-output-schema.json` and everything under `em-review/` have no difference. In `em-workflow/references/review-phase.md` every difference is inside Phase R5.
- [ ] Comparison with base of the changed existing tests: no check, test class or forged case is removed, and no exact comparison became a partial one.
- [ ] Reading of the integrated documents: the section names and the terms of IMPLEMENTATION.md C1 to C4 are spelled the same in all of them, every cited section exists, and the contract, `review-evaluator.md` and Phase R5 do not contradict each other on when the new reason is used and recorded.

## Performance / Security Verification

- TM-1: exempt and undecidable findings are outside the occurrence condition in `## Severity` — checked by TS-3, with one forged document per missing exemption
- TM-2: the evaluator never dismisses an exempt or undecided finding with `no realistic occurrence` — checked by TS-8, with a forged contract that permits it
- TM-3: every dismissal of a reviewer-reported finding with this reason is recorded at every severity — checked by TS-9, with forged documents that limit the record to critical and high
- TM-4: the reason never enters `round_context` — checked by TS-10, with a forged document that reads it back

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 11 | 11 | 0 | 0 |
| Manual checks | 3 | 0 | 0 | 3 |
| Security (TM-1 to TM-4) | 4 | 4 | 0 | 0 |
