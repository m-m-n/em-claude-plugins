# Verification Document: pre-survey-raw-output

## Overview
**Feature**: pre-survey-raw-output / **SPEC.md**: `feature-docs/pre-survey-raw-output/SPEC.md` / **IMPLEMENTATION.md**: not written (reduced tier; no two tasks declare the same file) / **THREAT-MODEL.md**: `feature-docs/pre-survey-raw-output/THREAT-MODEL.md` (verdict `no-applicable-threat`)

## Build Verification
- Command: none (`project.components.main.build_command` is empty; the Python sources are not built)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`, run from the root of the integration worktree
- Expected: exit code 0 (SPEC.md AC4). A failure that also occurs at the implement base_commit is reported with that evidence and is not attributed to this feature.
- Targeted run: `python3 -m unittest tests.test_tier_decide_fenced_pre_survey tests.test_develop_pre_survey_raw_output tests.test_develop_tier_script_calls tests.test_agy_reviewer_docs tests.test_develop_tier_staged_procedure`
- Coverage target: not measured (no coverage tool is configured for the component); every scenario below maps to at least one test.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | A complete pre-survey object with `work_still_required` false, wrapped in a Markdown code fence and followed by the `[exited with code 0]` line, is given to `tier.py decide` with pre-survey status 0 and a usable description call | outcome decided (not no_work), tier full, decided_by fallback_matrix:jev_only_usable, codex_available false, pre_survey_estimate null | Unit (decide as a child process) |
| TS-2 | The same fenced output with the description call unusable (status 1, no output file) | outcome decided (not no_work), decided_by fallback_matrix:jev_unusable | Unit (decide as a child process) |
| TS-3 | Control: the same object without the fence, followed by the `[exited with code 0]` line, with a usable description call | outcome no_work, codex_available true; the fence alone changes the result | Unit (decide as a child process) |
| TS-4 | A sentence before the object, and separately a sentence after it | outcome decided (not no_work), codex_available false, pre_survey_estimate null | Unit (decide as a child process) |
| TS-5 | The step 3 region of `em-workflow/skills/develop/SKILL.md` is checked for the extraction instruction and the raw-handoff instruction; a frozen base-commit step 3 and a copy with the extraction sentence put back go through the same predicates | the real region has neither extraction phrase and states that only the known diagnostic lines are removed and the rest is handed to decide unchanged; both forged regions fail | Unit (document) |
| TS-6 | The existing step 3 tests (TestStep3SavedOutputCitation, the remaining phrases of the step 3 phrase list, the background-launch wording) run on the edited SKILL.md | all pass; `tests/test_develop_tier_staged_procedure.py` passes without being edited | Unit (document) |
| TS-7 | Derived from SPEC.md AC2: step 3 is checked for the statement that an output that cannot be read as a JSON object after the diagnostic lines are removed (fenced output included) makes the pre-survey unusable | the statement and its attribution to `scripts/tier.py` are present; the frozen base-commit step 3 fails the same predicate; no usability-rule phrase pinned by the existing absence checks appears in the tier section | Unit (document) |
| TS-8 | Derived from SPEC.md NFR5: the headings and order of the tier decision steps | "3. **Codex 事前調査**" and "4. **no-work 停止**" each appear once, and the bold labels of steps 1 to 8 are in order (existing TestOrdering and TestAC1CallOrder pass) | Unit (document) |
| TS-9 | Derived from SPEC.md NFR1 and NFR4: `git diff --stat {implement base_commit}..HEAD -- em-workflow/scripts/tier.py em-workflow/.claude-plugin/plugin.json .claude-plugin/marketplace.json` | empty output | Integration (diff check) |

## Code Quality Verification
- Format: none configured (`format_command` is empty) / Static analysis: none configured

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | Step 3 has no instruction to extract the JSON object part, and instructs removing only the known diagnostic lines and handing the rest to decide unchanged (FR1, FR3, NFR5) | TS-5, TS-6, TS-8 |
| AC2 | Step 3 states that output not readable as a JSON object (fenced output included) makes the pre-survey unusable (FR2) | TS-7 |
| AC3 | A fenced complete pre-survey object with `work_still_required` false gives decided, not no_work, from `tier.py decide`, pinned by a regression test (FR4, NFR1) | TS-1, TS-2, TS-3, TS-9 |
| AC4 | A procedure test fails if the extraction instruction returns; the old-wording tests are moved to the new wording; the full suite passes (FR5, NFR2, NFR3) | TS-5, TS-6, full discover run |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-4, TS-5 |
| FR2 | task0001 | TS-4, TS-7 |
| FR3 | task0001 | TS-6 |
| FR4 | task0002 | TS-1, TS-2, TS-3 |
| FR5 | task0001 | TS-5, TS-6 |
| NFR1 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-9 |
| NFR2 | task0001 | TS-6 |
| NFR3 | task0001, task0002 | TS-1, TS-2, TS-3, TS-4, TS-5, TS-7 |
| NFR4 | task0001 | TS-9 |
| NFR5 | task0001 | TS-8 |

## Manual Testing (E2E Not Possible)
- [ ] Read the edited step 3 as a whole and confirm it reads as one consistent instruction: no sentence still refers to a file holding only the JSON object, and the citation sentence for the saved output's placement still fits the file the step now saves.

## Performance / Security Verification (if applicable)
- Not applicable: THREAT-MODEL.md's verdict is `no-applicable-threat`, so no TM-n exists.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-9) | 9 | 9 | 0 | 0 |
| Full test suite | 1 | 1 | 0 | 0 |
| Code quality | 0 | 0 | 0 | 0 |
| Manual reading of step 3 | 1 | 0 | 0 | 1 |
| Security (TM-n) | 0 | 0 | 0 | 0 |
