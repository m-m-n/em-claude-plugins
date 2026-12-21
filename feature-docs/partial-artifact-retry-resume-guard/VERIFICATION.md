# Verification Document: partial-artifact-retry-resume-guard

## Overview
**Feature**: partial-artifact-retry-resume-guard / **SPEC.md**: `feature-docs/partial-artifact-retry-resume-guard/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/partial-artifact-retry-resume-guard/IMPLEMENTATION.md`

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the changed files are a Markdown document and a Python test module that are not built)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, no new failure compared with `workflow.implement.base_commit`
- Coverage target: not measured (the project uses standard-library unittest only, NFR5); every scenario below maps to at least one test or check

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Slice the Resume guard introduction (from the Resume guard bold label up to the line that begins with the Retry on the same worktree bullet) and look for the constants stating the three partial states (only the branch remains, only the worktree remains, both are missing) and the two observation definitions (an entry at `$WT_ROOT/{T}`; `refs/heads/em-workflow/{feature}/{T}` resolves); repeat on forged copies with one constant removed and on the verbatim pre-change introduction | Every constant is present in the live introduction; every forged copy and the pre-change introduction fail the matcher | Unit (doc contract) |
| TS-2 | Look in the introduction for the statement that a partial-state retry is the Clean re-attempt bullet and not the reuse of the same worktree, and for the statement that a task with both sides present keeps the Retry on the same worktree bullet; repeat on removal forgeries and on the pre-change introduction | Both statements present in the live introduction; every forgery and the pre-change introduction fail | Unit (doc contract) |
| TS-3 | Look in the introduction for the phrases naming the interactive retry of Step I.2.c, the batch single automatic retry (`implement.failed-task`) and the retry after an infra auto-resume; repeat on removal forgeries | All three present; each removal forgery fails | Unit (doc contract) |
| TS-4 | Extract the git command spans of the introduction and search it for the four forced forms (`git branch -D`, `git branch -d --force`, `git worktree remove --force`, `git worktree remove -f`); repeat on forged copies with one forced form or one extra git command span added | Only existing worktree creation command spans and no forced form in the live introduction; every addition forgery is flagged | Unit (doc contract) |
| TS-5 | Locate the new statements relative to the first top-level bullet and count the top-level bullets from the Resume guard label to the canonical worktree path label; repeat on a forgery with a statement moved after the first bullet and on one with a third bullet added | Every new statement precedes the first bullet; exactly two top-level bullets (Retry on the same worktree, Clean re-attempt); both forgeries fail | Unit (doc contract) |
| TS-6 | Parse the new test module's source and list its imports; repeat on a forged source importing a non-standard module | Every imported top-level module is a standard-library module; the forgery is flagged | Unit (doc contract) |
| TS-7 | Run `python3 -m unittest discover -s tests` | Exit code 0 with no new failure compared with `workflow.implement.base_commit`, including the pinning modules named in task0001's plan, unchanged | Integration (suite) |
| TS-8 | Diff the integration branch against `workflow.implement.base_commit` | Outside `feature-docs/` and `test-docs/`, only `em-workflow/references/implement-phase.md` changes and only `tests/test_partial_artifact_retry_resume_guard_doc_contract.py` is added; every changed line of implement-phase.md lies inside the Resume guard introduction; `em-workflow/references/batch-mode.md`, every existing `tests/` module, every `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` are unchanged | Static (git diff) |
| TS-9 | Search the rewritten introduction and the new test module for absolute home-directory paths and Notion URLs (hosts per `em-workflow/references/doc-redaction.md`) | None found | Static (search) |

## Code Quality Verification
- Format: none configured (`project.components.main.format_command` is empty)
- Static analysis: none configured; the standard-library-only rule (NFR5) is checked by TS-6

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | The introduction, before the first bullet, holds the partial-state determination: the three states and the two observation definitions | TS-1, TS-5 |
| AC2 | The introduction routes a partial-state retry to the Clean re-attempt bullet, not the same-worktree reuse, and keeps the same-worktree reuse when both sides remain | TS-2 |
| AC3 | The introduction reads as applying to the interactive retry, the batch automatic retry and the retry after an infra auto-resume | TS-3 |
| AC4 | No new git command span and no forced form in the introduction | TS-4 |
| AC5 | The new module checks AC1 to AC4 with removal and pre-change negative proofs and imports the standard library only | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6 |
| AC6 | The whole suite passes and no existing test module changes | TS-7, TS-8 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-5 |
| FR2 | task0001 | TS-2 |
| FR3 | task0001 | TS-1, TS-5 |
| FR4 | task0001 | TS-3 |
| FR5 | task0001 | TS-2 |
| FR6 | task0001 | TS-4 |
| FR7 | task0001 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-6 |
| NFR1 | task0001 | TS-5, TS-7, TS-8 |
| NFR2 | task0001 | TS-7, TS-8 |
| NFR3 | task0001 | TS-8 |
| NFR4 | task0001 | TS-7, TS-9 |
| NFR5 | task0001 | TS-6, TS-7, TS-8 |
| NFR6 | task0001 | TS-8 |

## Manual Testing (E2E Not Possible)
- [ ] Read the integrated Resume guard (introduction, both bullets, the Step A.6 paragraph, the set-aside paragraph) together with Step I.2.c's retry bullet, its Batch mode paragraph, its retry of a set-aside failure paragraph and its retry after an infra auto-resume paragraph: each of the three partial states and the both-present state leads to exactly one route, the "kept worktree" wording of Step I.2.c reads through the introduction's rule, a task whose last journal event is the set-aside failure record still takes the Clean re-attempt bullet, and the Step A.6 paragraph is not contradicted

## Performance / Security Verification (if applicable)
- TM-1: a partial-state retry is decided from the observed state and takes only the Clean re-attempt bullet (set-aside of the remaining side by non-forced operations, re-creation only after a set-aside without failure), with no new git command, no forced option and no deletion — checked by TS-1, TS-2, TS-4 and TS-5
- TM-2: neither the rewritten introduction nor the new test module contains an absolute home-directory path or a Notion URL — checked by TS-9, and for implement-phase.md also by the existing hygiene test in TS-7

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios | 9 | 9 | 0 | 0 |
| Code quality | 0 | 0 | 0 | 0 |
| Success criteria | 6 | 6 | 0 | 0 |
| Security (TM-n) | 2 | 2 | 0 | 0 |
| Manual review | 1 | 0 | 0 | 1 |
| Total | 18 | 17 | 0 | 1 |
