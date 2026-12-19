# Verification Document: decide-tier-nonfinite-rule-guard

## Overview
**Feature**: decide-tier-nonfinite-rule-guard / **SPEC.md**: `feature-docs/decide-tier-nonfinite-rule-guard/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/decide-tier-nonfinite-rule-guard/IMPLEMENTATION.md` / **THREAT-MODEL.md**: `feature-docs/decide-tier-nonfinite-rule-guard/THREAT-MODEL.md`

## Build Verification
- Command: none (Python; `project.components.main.build_command` is empty)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, no failures and no errors
- Coverage target: no coverage tooling is configured (standard-library unittest only). Every scenario below maps to at least one test or static check.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Rule tables with `probability_sum_tolerance` set to NaN, +Infinity, -Infinity and -0.01; probabilities 0.9 in each of the four buckets. Non-vacuity: the same probabilities against the real table | Each defective table gives `full` / `fallback_matrix:malformed_input`, and the reason contains `probability_sum_tolerance`. The real table rejects the same probabilities on the sum, and the reason contains the sum | Unit |
| TS-2 | Minimal row's `bucket0_floor` set to NaN, +Infinity and -Infinity; probabilities {0:0,1:0,2:0,3:1.0}. Reduced row's `bucket0_1_sum_floor` non-finite with the same input. Non-vacuity: the unmodified table | `full` / `fallback_matrix:malformed_input`, and the reason contains `bucket0_floor` (or `bucket0_1_sum_floor` for the reduced-row cases). The unmodified table gives `threshold_rows:full` | Unit |
| TS-3 | Real table: {0:0.80,1:0.18,2:0,3:0}; further inputs summing to 0.98 and 1.02; inputs summing to 0.97 and 1.03 | The first input gives `threshold_rows:minimal`. Inputs summing to 0.98 and 1.02 get a `threshold_rows:` decision. Inputs summing to 0.97 and 1.03 give `full` / `fallback_matrix:malformed_input`, and the reason contains the sum | Unit |
| TS-4 | CLI run as a subprocess with a temporary rule-table file whose tolerance is NaN, and with one whose minimal-row floor is NaN | Exit code 0. Exactly one line of output, which parses with a strict JSON parser that rejects NaN and Infinity constants. The result is `full` / `fallback_matrix:malformed_input`, and the reason names the member | Integration |
| TS-5 | Text checks over create-spec-phase.md's Tier-decision record mapping section, phase-state.md's tier decision persistence section and SKILL.md Step A step 8 | The mapping section states the rule: present buckets "0"-"3" only, values verbatim, missing buckets not filled, empty mapping when probabilities is absent or not a mapping, one entry per basis, schema_version 1 included. The existing fixed phrases remain. The other two regions cite the table by path. The rule's phrases appear in the owning document only | Unit |
| TS-6 | `python3 -m unittest discover -s tests` | Every test passes. This includes the docstring and comment checks (FR5), the static numeric-literal check (NFR1), and the four existing tier modules named by NFR5, which are unmodified | Regression |
| TS-7 | Diff of the integrated branch against `base_commit` for `em-workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` | No change | Static |
| TS-8 | Rule table with `probability_sum_tolerance` set to 0; probabilities whose decimal sum is exactly 1 | Decided by a threshold row (decided_by starts with `threshold_rows:`), not treated as a defect | Unit |
| TS-9 | Rule table whose reduced-row floor is NaN; input {0:0.9,1:0.05,2:0.03,3:0.02}, which the minimal row decides | `threshold_rows:minimal`: a non-finite floor on a row that is not reached is not detected | Unit |

TS-7 to TS-9 are added by this plan. TS-7 makes NFR4 checkable. TS-8 and
TS-9 check the SPEC.md edge cases (a tolerance of 0 is valid; a row that
is not reached is not inspected).

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | A NaN, +Infinity, -Infinity or negative tolerance gives `full` / `fallback_matrix:malformed_input` naming `probability_sum_tolerance` | TS-1, TS-4 |
| AC2 | A non-finite `bucket0_floor` or `bucket0_1_sum_floor` on a reached row gives `full` naming the member | TS-2, TS-4 |
| AC3 | {0:0.80,1:0.18,2:0,3:0} gives `threshold_rows:minimal`; sums 0.98 and 1.02 pass; sums 0.97 and 1.03 give `full` with the sum in the reason | TS-3 |
| AC4 | create-spec-phase.md's mapping table states the FR4 rule; phase-state.md and SKILL.md step 8 cite it with no conflicting statement | TS-5, plus the manual reading below |
| AC5 | The docstring and the tier-rules.yaml comments state the new defects | TS-6 (task0001 AC-5 checks) |
| AC6 | `python3 -m unittest discover -s tests` passes | TS-6 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-4, TS-8 |
| FR2 | task0001 | TS-2, TS-4, TS-9 |
| FR3 | task0001 | TS-3, TS-4 |
| FR4 | task0002 | TS-5 |
| FR5 | task0001 | TS-6 |
| NFR1 | task0001 | TS-6 |
| NFR2 | task0001 | TS-4, TS-6 |
| NFR3 | task0001, task0002 | TS-6 |
| NFR4 | task0001, task0002 | TS-7 |
| NFR5 | task0001, task0002 | TS-6 |

## Manual Testing (E2E Not Possible)
- [ ] Read create-spec-phase.md's Tier-decision record mapping section, phase-state.md's tier decision persistence section and SKILL.md's Step A tier decision procedure together. Confirm that neither citing document states anything about `tier_decision.confidence` that conflicts with the rule in the table, such as filling a missing bucket or converting a value (SPEC AC4, "規則と食い違う記述が無い").

## Performance / Security Verification (if applicable)
- TM-1: a non-finite or negative `probability_sum_tolerance` is a rule-table defect, detected before the sum is compared; zero remains valid. Checked by:
  - TS-1: the NaN, +Infinity, -Infinity and -0.01 tables give `full` / `fallback_matrix:malformed_input` naming `probability_sum_tolerance`, where the base revision returned `minimal` for NaN and +Infinity.
  - TS-4: the same through the CLI, as strict JSON.
  - TS-8: a tolerance of 0 is not a defect.
- TM-2: a non-finite floor on a reached threshold row is a rule-table defect, detected on the missing-floor path. Checked by:
  - TS-2: NaN, +Infinity and -Infinity floors on the minimal and reduced rows give `full` naming the member, where the base revision returned `minimal` for NaN and -Infinity.
  - TS-4: the CLI case.
  - TS-9: a row that is not reached is not inspected.
- TM-3: the sum boundary is judged on exact decimal values, so nothing beyond the tolerance is admitted. Checked by TS-3: sums 0.98 and 1.02 pass, and sums 0.97 and 1.03 are still rejected with the sum in the reason. TS-6's static numeric-literal check shows no margin literal was added.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Unit scenarios (TS-1, TS-2, TS-3, TS-5, TS-8, TS-9) | 6 | 6 | 0 | 0 |
| Integration scenario (TS-4) | 1 | 1 | 0 | 0 |
| Regression suite (TS-6) | 1 | 1 | 0 | 0 |
| Static check (TS-7) | 1 | 1 | 0 | 0 |
| Manual reading (no conflicting statement, SPEC AC4) | 1 | 0 | 0 | 1 |
| Security (TM-1, TM-2, TM-3) | 3 | 3 | 0 | 0 |
| **Total** | 13 | 12 | 0 | 1 |
