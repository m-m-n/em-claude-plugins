# Verification Document: routeback-spec-realign

## Overview
**Feature**: routeback-spec-realign / **SPEC.md**: `feature-docs/routeback-spec-realign/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/routeback-spec-realign/IMPLEMENTATION.md` / **THREAT-MODEL.md**: `feature-docs/routeback-spec-realign/THREAT-MODEL.md`

All commands run from the root of the integration worktree.

The three target documents are SPEC.md, REQUIREMENTS.md and VERIFICATION.md in
`feature-docs/routeback-gate-postcondition/`. The planner amends them at
create-plan; no task is registered.

IDs of the target documents are always written with the document name.
**Target scenario N** is the test scenario number N of the target documents. Its
ID there is written without a hyphen, so this document refers to it by number.

## Build Verification
- Command: none. Component `main` has an empty `build_command`.
- Expected: nothing to build.

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0.
- Coverage target: not measured (no coverage tool is configured, and ASM5 adds
  no automated test). The pass criterion is every scenario below passing.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Search the three target documents for "commits nothing and mutates nothing", "nothing is committed on the rejected path", "git history untouched", 「何もコミットせず」, 「何もコミットされ」 and statements that `commit-docs.sh` is not reached after a rejection. Read FR3, AC3 and target scenario 6 of the target SPEC.md and of the target REQUIREMENTS.md, UC02 and the FR3 row of 4.1 of the target REQUIREMENTS.md, and the AC3 row, the row of target scenario 6 and its Manual Testing item in the target VERIFICATION.md. | No unqualified statement about the whole rejected path remains. Each place states that the route-back write set, the worktree/branch cleanup and the route-back commit are not performed and that the terminal status write and its commit are the only side effects. FR3 of the target SPEC.md and of the target REQUIREMENTS.md still places the gate decision before every side effect. FR3 of the target SPEC.md states the reason: the integration worktree carries no uncommitted state across turns, so the write that FR2 of the target SPEC.md requires necessarily involves a commit. | Review |
| TS-2 | Read the Decision structure diagram and the Data Flow diagram of the target SPEC.md. | "nothing committed, no cleanup started" does not remain. The reject side shows only the terminal status write and its commit as side effects. Both diagrams show two gate inputs: the workflow.yaml status and the last-event-per-task rule of Step I.2.b. | Review |
| TS-3 | Read the gate condition in the three target documents: FR1, AC1 and NFR2 of the target SPEC.md and of the target REQUIREMENTS.md; UC01, the FR1 row of 4.1 and the error case of FR2 of the target REQUIREMENTS.md; the AC1 row of the target VERIFICATION.md. | Each keeps the two-term conjunction and none contradicts the union. The rule is cited to Step I.2.b. NFR2 of the target SPEC.md has no "alone", NFR2 of the target REQUIREMENTS.md has no 「のみから判定」, and both keep the statement that the gate is an independent check. The target SPEC.md carries the background from `b3707bdad3d6bf14` and `e28d931a8a28f55b`. | Review |
| TS-4 | For a task whose workflow.yaml status is `pending` and whose last journal event is `launched`, apply target scenarios 1, 2, 4 and 7 of the three target documents, target scenario 14 of the target VERIFICATION.md, its Manual Testing item for target scenarios 2 to 4, and the reason in FR4 of the target SPEC.md and of the target REQUIREMENTS.md. | Every one leads to the same conclusion: route back is rejected. The expected result of target scenario 3, AC4 and target scenario 8 of the three target documents are the same as before the change. | Review |
| TS-5 | Compare the file lists in File Structure, NFR1 and target scenario 9 of the target SPEC.md, in 1.3, NFR1, 9.1 and target scenario 9 of the target REQUIREMENTS.md, and in target scenarios 9 and 16 and Manual Testing of the target VERIFICATION.md with the files PR #6 changed outside `feature-docs/`. | All lists show the same five implementation paths, and the files PR #6 changed fall within them plus one `test-docs/routeback-gate-postcondition/` record per registered task. The constraint is present: no executable line changes, `commit-docs.sh` comments only, `develop/SKILL.md` exit-4 recovery paragraph only. The list of frozen files is the same as before the change. | Review |
| TS-6 | Read the start of "Rework Round 1 Scenarios", the scope notes after its table, the row of target scenario 16 and the start of "Rework Round 2 Scenarios" of the target VERIFICATION.md. | No statement remains that target scenarios 6 and 9 are not rewritten, or that target scenario 9 has three implementation paths. Target scenarios 6 and 12 state the same side effects, and target scenarios 9 and 16 state the same file scope. The note on the per-task evidence record and the other items of target scenario 16 remain. | Review |
| TS-7 | List the files changed on the integration branch against its merge base with `base_branch`, and compare the ID sets of the three target documents at that merge base and now. | Only paths under `feature-docs/routeback-spec-realign/` and the three target documents changed. No path under `em-workflow/`, `tests/` or `.claude-plugin/` appears, and nothing else in `feature-docs/routeback-gate-postcondition/` changed. No ID is added, removed or renumbered. | Diff inspection |
| TS-8 | Run `python3 -m unittest discover -s tests` at the root of the integration worktree. | Exit 0. | Command |

## Code Quality Verification
- Format: none configured (component `main` has an empty `format_command`).
- Static analysis: none configured.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | FR3, AC3 and target scenario 6 of the target SPEC.md carry the re-scoped side effects, and the reason is stated | TS-1 |
| AC-2 | The two diagrams of the target SPEC.md show the re-scoped reject side and the two sources of the gate | TS-2 |
| AC-3 | NFR2, FR1 and AC1 of the target SPEC.md include the union, "alone" does not remain in its NFR2, and the background is recorded | TS-3 |
| AC-4 | Target scenarios 1, 2, 4 and 7 and the reason in FR4 of the target documents do not contradict the union | TS-4 |
| AC-5 | File Structure, target scenario 9 and NFR1 of the target SPEC.md have the same range, with `commit-docs.sh` and `develop/SKILL.md` added | TS-5 |
| AC-6 | NFR1 of the target SPEC.md states the comments-and-prose-only constraint | TS-5 |
| AC-7 | The three target documents do not contradict each other, and the rework sections of the target VERIFICATION.md are aligned | TS-1, TS-3, TS-5, TS-6 |
| AC-8 | The diff stays within the three target documents and this feature's own records, and the ID sets are unchanged | TS-7 |
| AC-9 | `python3 -m unittest discover -s tests` exits 0 | TS-8 |

### Functional Requirements Coverage
Every amendment is made by the planner at create-plan, so no requirement has a task.

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | none (planner amendment at create-plan) | TS-1 |
| FR2 | none (planner amendment at create-plan) | TS-1 |
| FR3 | none (planner amendment at create-plan) | TS-2 |
| FR4 | none (planner amendment at create-plan) | TS-3 |
| FR5 | none (planner amendment at create-plan) | TS-3 |
| FR6 | none (planner amendment at create-plan) | TS-4 |
| FR7 | none (planner amendment at create-plan) | TS-4 |
| FR8 | none (planner amendment at create-plan) | TS-5 |
| FR9 | none (planner amendment at create-plan) | TS-5 |
| FR10 | none (planner amendment at create-plan) | TS-5, TS-6 |
| NFR1 | none (scope of the planner amendment) | TS-7 |
| NFR2 | none (scope of the planner amendment) | TS-7 |
| NFR3 | none (planner amendment at create-plan) | TS-1, TS-3, TS-5, TS-6 |
| NFR4 | none (no implementation or test changes) | TS-8 |

## Manual Testing (E2E Not Possible)
- [ ] TS-1 to TS-6: read the named places of the three target documents and confirm the expected results in the table above.
- [ ] TS-7: inspect the changed-file list and the ID sets.

## Performance / Security Verification (if applicable)
Not applicable. SPEC.md declares no performance and no security requirement, and
the verdict of THREAT-MODEL.md is `no-trust-boundary`.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Review scenarios (TS-1 to TS-6) | 6 | 0 | 0 | 6 |
| Diff inspection (TS-7) | 1 | 0 | 0 | 1 |
| Command (TS-8) | 1 | 1 | 0 | 0 |
| Success criteria (AC-1 to AC-9) | 9 | 1 | 0 | 8 |
