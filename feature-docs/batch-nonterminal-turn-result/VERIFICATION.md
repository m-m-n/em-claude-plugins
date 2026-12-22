# Verification Document: batch-nonterminal-turn-result

## Overview
**Feature**: batch-nonterminal-turn-result / **SPEC.md**: `feature-docs/batch-nonterminal-turn-result/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/batch-nonterminal-turn-result/IMPLEMENTATION.md`

This document is the integrated verification. It runs on the integration
branch after every task is merged. Each task's own Acceptance Criteria are in
its task plan.

## Build Verification
- Command: none. `project.components.main.build_command` is empty, and the
  change is limited to Markdown documents and Python tests.
- Expected: not applicable.

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected:
  - exit code 0
  - no failure and no error
  - every skip is one the module itself declares; PyYAML is present, so
    the new conformance module does not skip
- Coverage target: not applicable. The tests are document-rule and
  conformance tests, not code coverage.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | For each of wait, launch and wake, take the non-terminal result defined by the SSOT. Run it through the raw-text shape check, a strict YAML load, the SSOT value domains, Consumer constraints 1-5 and em-workflow's own rejection rules (task0001 AC-4) | No violation. Values: state `phase_done`, reason `none`, step `implement`, a non-empty detail naming the point, empty `pr_url` and `resume_conditions` | Unit |
| TS-2 | Run the old marker line of each point through the same checker as TS-1 (task0001 AC-5) | Rejected with at least one shape violation. The same checker accepts the TS-1 result (non-vacuity) | Unit |
| TS-3 | Read the non-terminal turn sites of `batch-mode.md`, `implement-phase.md` and `develop/SKILL.md` (task0002 AC-2, AC-3; task0003 AC-1; task0004 AC-1, AC-2) | Each site cites `batch-terminal-line.md` with `## Result on a non-terminal turn` and defines no marker line as the message. Forged documents with the pre-change wording are rejected | Unit |
| TS-4 | Run the updated pins of the replaced sentences (task0001 AC-6; task0002 AC-3; task0004 AC-3, AC-4) | They pin the new wording. Forged documents are rejected when they keep any of the old wording: the unconditional 「構造化結果は 1 走行につき 1 件出力し」, 「マーカー行とは別物」, the disjoint-shape paragraph, or the wait-turn no-result rule | Unit |
| TS-5 | Read the resume reconcile rule in `implement-phase.md` (task0003 AC-3, AC-4) | The rule and the outstanding-call prohibition are present, and the Resume paragraph cites the rule. A forged document whose Resume relies only on "that first post-resume wake" is rejected | Unit |
| TS-6 | Run the whole suite with `python3 -m unittest discover -s tests` | Every test passes, the existing terminal-result tests included (`tests/test_batch_stop_contract.py`, `tests/test_structured_result_conformance.py`) | Integration |
| TS-7 | Read the resume rules in `implement-phase.md` for a task whose journal last event is `merged` while workflow.yaml does not record that merge (task0005 AC-1 to AC-6). Check these scenarios: the reconcile trigger, a resume with both `failed` and `pending` tasks, an original implementer that is still running or whose end cannot be judged, a task that is `failed` in workflow.yaml and `merged` in the journal in batch, and an interruption between the last merged commit and Step I.3 | The trigger covers that task as well as `launched` ones, and nothing defers its reconcile to a later wake. The routing order is: gate-rejected terminal, then I.2.c with no `pending` selected, then selection, then Step I.3. A live or unjudged implementer blocks Step I.3 and the `merged` update. Batch picks no retry the launch guard denies. An all-`merged` `in_progress` resume proceeds to Step I.3 instead of ABORT. A forged document is rejected in each scenario | Unit |
| TS-8 | Read the redaction-exception bullet of `## Field values` in `batch-terminal-line.md` (task0006 AC-1, AC-2) | It defines a path as a file-system path, and treats a credential in any part of a URL, path included, as a redacted secret portion. A forged document with the pre-change bullet, or with one that exempts URLs, is rejected | Unit |

## Code Quality Verification
- Format: none. `format_command` is empty. Static analysis: none.

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| CR-1 | AC1: each non-terminal point's final message passes the eight-key checks with the FR1 values | TS-1 |
| CR-2 | AC2: the old marker line is rejected for each point | TS-2 |
| CR-3 | AC3: no em-workflow document defines the marker line as a turn's final message. The three wiring documents point at the SSOT result, and the existing whole-file absence tests on `batch-mode.md` pass | TS-3, TS-6, IC-1 |
| CR-4 | AC4: the listed sentences are updated to be consistent with FR1, and their pins hold the new wording. The sentences are the wait-turn no-result rule, the disjoint-shape rule, 「別物」, the not-terminal no-result paragraph, the one-per-run sentence, the Scope sentence and the `phase_done` definition | TS-4 |
| CR-5 | AC5: the resume reconcile rule and the outstanding-call prohibition are in `implement-phase.md` and pinned, with a negative proof | TS-5, TS-7 |
| CR-6 | AC6: the terminal-result tests pass. `state` keeps three values, and the reason-code set is unchanged | TS-6 |
| CR-7 | AC7: the whole suite passes | TS-6 |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001, task0002, task0003, task0004, task0006 | TS-1, TS-8 |
| FR2 | task0001 | TS-4 |
| FR3 | task0001, task0002 | TS-3, TS-4 |
| FR4 | task0003, task0004 | TS-3, TS-4 |
| FR5 | task0003, task0005 | TS-5, TS-7, SEC-2 |
| FR6 | task0001 | TS-1, TS-2 |
| FR7 | task0001, task0002, task0003, task0004, task0005 | TS-4, TS-5, TS-7 |
| NFR1 | task0001 | TS-6 |
| NFR2 | task0001 | TS-6 |
| NFR3 | task0002, task0003, task0004 | IC-3 (manual; no TS-n) |
| NFR4 | task0001, task0002, task0004 | TS-3, IC-1 |
| NFR5 | task0001, task0002, task0003, task0004 | IC-2 (manual; no TS-n) |
| NFR6 | task0001, task0002, task0003, task0004, task0005, task0006 | TS-6 |

## Manual Testing (E2E Not Possible)

These checks run on the merged integration branch. SPEC.md records no E2E
framework.

- [ ] IC-1: The literal the wiring documents cite matches the SSOT heading.
  - `## Result on a non-terminal turn` exists exactly once in
    `em-workflow/references/batch-terminal-line.md`.
  - Every citation of it in `batch-mode.md`, `implement-phase.md` and
    `develop/SKILL.md` uses the same heading text.
  - No file under `em-workflow/` contains `EM_WORKFLOW_PROGRESS:` or names
    `## No result on a wait turn`.
- [ ] IC-2 (NFR5): The feature's change set compared with the base branch
  contains only these paths:
  - `em-workflow/references/batch-terminal-line.md`
  - `em-workflow/references/batch-mode.md`
  - `em-workflow/references/implement-phase.md`
  - `em-workflow/skills/develop/SKILL.md`
  - files under `tests/`
  - the feature's own `feature-docs/` and `test-docs/` entries

  No plugin manifest and no marketplace manifest is in it, and nothing
  outside this repository is written.
- [ ] IC-3 (NFR3): In the diff of the three wiring documents, every changed
  sentence is either batch-only or the FR5 resume reconcile paragraph. No
  interactive-mode output text is changed. The FR5 paragraph adds no
  interactive-mode output.

## Performance / Security Verification (if applicable)
- SEC-1 / TM-1: The non-terminal result applies the existing redaction and
  confidentiality rules unchanged. Checked by task0001 AC-1's test: the new
  SSOT section states that the secret-portion redaction exception of
  `## Field values` and the `## Responsibility boundary` rule apply
  unchanged, and the test rejects a forged section without that statement.
  Also checked by review: SC1 adds no new carriage rule.
- SEC-2 / TM-2: The resume reconcile cannot stop or fail a live implementer
  by its own judgment. Checked by task0003 AC-5's test:
  - The new I.2.a paragraph names I.2.b step 1 as the only decider of
    liveness and of the terminal `failed` append.
  - It invokes neither the harness stop tool nor the journal-append helper
    directly, and has no elapsed-time criterion.
  - I.2.b through step 1 is byte-identical to the base commit.
  - Forged paragraphs that add a direct stop-tool call or an elapsed-time
    shortcut are rejected.
  - Checked also by task0005 AC-3's test: a journal-`merged` task whose
    original implementer is still running, or whose end cannot be judged, is
    not set `merged` on resume, and the phase does not reach Step I.3 (TS-7).
- SEC-3 / TM-1: A credential carried in a URL is redacted, its path component
  included. Checked by task0006 AC-1 and AC-2's tests (TS-8):
  - The redaction-exception bullet defines a path as a file-system path.
  - It treats a credential in any part of a URL as a secret portion,
    replaced by the fixed placeholder.
  - A forged bullet that exempts URLs is rejected.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Unit tests (TS-1 to TS-5, TS-7, TS-8) | 7 | 7 | 0 | 0 |
| Integration (TS-6) | 1 | 1 | 0 | 0 |
| Manual checks (IC-1 to IC-3) | 3 | 0 | 0 | 3 |
| Security (SEC-1 / TM-1, SEC-2 / TM-2, SEC-3 / TM-1) | 3 | 3 | 0 | 0 |
| Total | 14 | 11 | 0 | 3 |
