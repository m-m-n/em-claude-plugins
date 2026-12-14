# Feature: develop-next-action-script

## Overview

The decision logic of develop's Step B moves into one script,
`em-workflow/scripts/next-action.py`. `skills/develop/SKILL.md` shrinks to
"call next-action every turn and follow its action". The decision results do
not change. Requirements: `REQUIREMENTS.md` in this directory.

## Objectives

- Move develop's Step B decision logic (how the next step is chosen, stop
  conditions 1-4, the three automatic re-entry exceptions for `needs_update`,
  the verify cap-reached exception, automatic resume by `failed_kind`, the
  `--once` boundary, and the stop point precedence rule) into one script.
- Shrink the prose of `skills/develop/SKILL.md` to "call next-action every
  turn and follow its action".
- Do not change the decision results.

## User Stories

### US1: Decide the next action by one script call
As the develop orchestrator, I want to call next-action every turn and follow
the returned action, so that the Step B decision lives in one script.

**Acceptance Criteria:**
- [ ] AC-1: `em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once]` returns `{action: run_step|auto_resume|stop|step_c, step, stop_point, reason_code, write_set[]}`
- [ ] AC-2: On auto_resume, it returns three entries as write_set: set implement's status back to pending, set failed_kind to null, increment batch.infra_resume.rounds by 1
- [ ] AC-5: The decision results do not change (the case table's expected values are derived from the current prose). There is no new action value, stop point, or reason code

### US2: Replace the decision prose in SKILL.md and its citations
As the develop orchestrator, I want SKILL.md to describe how to call
next-action and how to read its output, so that SKILL.md no longer carries
the decision prose.

**Acceptance Criteria:**
- [ ] AC-4: The decision prose in the three SKILL.md sections is replaced by how to call the script and how to read its output. "Do not use the natural-language output of subagents or phase protocols as decision input" remains
- [ ] AC-6: batch-terminal-line.md's Stop point coverage table, Precedence rule and Source column are unchanged; only the citations point to next-action. The consistency test passes
- [ ] AC-7: The citation in phase-state.md's spec_change row points to next-action, and lines 353-387 are unchanged

### US3: Fix the current behavior in tests first
As the develop orchestrator, I want every exception case of the current prose
in a test case table written before the script, so that the decision results
stay the same.

**Acceptance Criteria:**
- [ ] AC-3: Every exception case of the current prose is in the test case table, and the failure of that test before implementation is recorded
- [ ] AC-8: `python3 -m unittest discover -s tests` passes in full

## Technical Requirements

### Functional Requirements
- **FR1:** next-action script and CLI. Add `em-workflow/scripts/next-action.py`. The invocation is `python3 em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once]` plus the optional arguments of FR2. W is the path to workflow.yaml. D is the feature's `phase-state/` directory; the script reads `spec_change` from `rework.yaml` there, and treats its absence as "no record". The script is read-only: it writes no file, makes no commit, and performs no git operation.
- **FR2:** Facts from the current invocation are passed as optional arguments (answer optional_args). The script receives the following three facts, which cannot be read from workflow.yaml or phase-state, as optional arguments:
  - (a) The consecutive-execution history for stop condition 2: the step executed immediately before within this invocation, and its status before and after that execution (the last two executions).
  - (b) For the `--once` boundary decision: the kind of state change committed immediately before within this invocation, and the step executed at that time. The kinds are four: completed / skipped of a normal step; completed of retrospect; application of the rework patch on verify failure (including document-only rounds); application of the routing patch for automatic re-entry.
  - (c) When implement's `failed` was written by this run's implement phase through its own abort path, that path's stop point (`implement-second-failure`).
  When none of them is given, the script decides as "not applicable". The argument names are fixed at create-plan.
- **FR3:** Output. The script writes one JSON object `{action, step, stop_point, reason_code, write_set}` to stdout. `action` is one of `run_step` / `auto_resume` / `stop` / `step_c`; no other value is produced. `stop_point` and `reason_code` use only the existing vocabulary of `references/batch-terminal-line.md` (the stop points in the Stop point coverage table, the 13 reason codes, and `none`), and are null when none applies. `write_set` is an array and is empty for every action other than `auto_resume`. For `run_step` and `auto_resume`, `stop_point` and `reason_code` are null.
- **FR4:** Step selection, completion and YAML error (stop conditions 1 and 4). If W cannot be parsed, `stop` (`stop-condition-4` / `workflow_yaml_unparseable`). From the head of `workflow[]`, select the first step whose status is neither `completed` nor `skipped`; if the selected step matches none of FR5-FR7, `run_step`. If every step is `completed` / `skipped`, `step_c` (`stop_point` null / `reason_code` `none`).
- **FR5:** `needs_update` and the three automatic re-entry exceptions (stop condition 3). When the selected step is `needs_update`:
  - create-spec: if D has a `spec_change` whose `consumed` is false, `run_step`. This picks up rework's spec-change transition and tier upgrade. If there is no record or it is consumed, `stop` (`stop-condition-3` / `step_needs_intervention`).
  - create-plan: `run_step` (implement I.2.c's route back and tier upgrade; the status stays `needs_update`).
  - Any other step: `stop` (`stop-condition-3`).
- **FR6:** Automatic resume by `failed_kind`, and write_set. When implement is `failed`:
  - `failed_kind` is `decision` (including when the value is absent): `stop`.
  - `infra` without `--batch`: `stop`.
  - `infra` with `--batch`, and `batch.infra_resume.rounds` is at or above `cap` (unset values are read as rounds 0 / cap 2): `stop`.
  - Otherwise: `auto_resume`, with these three entries in `write_set`: implement's status → `pending`; `failed_kind` → null; `batch.infra_resume.rounds` → current value + 1.
  The stop_point of `stop` is the FR2(c) value when given (`implement-second-failure` / `implement_task_failed`), otherwise `stop-condition-3` / `step_needs_intervention`. A stop on reaching the cap uses the same stop_point.
- **FR7:** The verify cap-reached exception and other `failed` steps. When verify is `failed`, `--batch` is given, and `batch.verify_rework` shows that the lineage cap (the cumulative occurrence count of the same failed item ID is 2) or the hard cap (rounds is 3) has been reached, the script does not stop. In that case it returns `run_step` for the first step after verify that is not `completed` / `skipped`; when none remains, it returns `step_c` (`stop_point` `verify-rework-cap` / `reason_code` `verify_rework_cap_reached`). The orchestrator runs Step C and then emits the structured result as a stop with these values. Any other verify `failed`, and `failed` of create-spec, design, create-plan, review and retrospect, return `stop` (`stop-condition-3`).
- **FR8:** Stuck (stop condition 2). When FR2(a) shows that the selected step was executed twice in a row without its status advancing, `stop` (`stop-condition-2` / `step_stuck`).
- **FR9:** The `--once` boundary (stop condition 7). When `--once` is given and FR2(b) indicates one of the four boundary kinds, the script returns `stop` without evaluating the next step. `step` is the executed step, `stop_point` is null, and `reason_code` is `none` (`none` is the existing value that represents `phase_done` in batch-terminal-line.md). Retrospect's completed is handled the same way; Step C is carried over to the next invocation. Automatic resume and the middle of the implement phase are not boundaries. No new action value, stop point or reason code is added.
- **FR10:** Evaluation order. Evaluate in the order FR9 (`--once` boundary) → FR4 (YAML parse) → step selection and completion → FR5-FR7 (stop condition 3 and its exceptions) → FR8 (stop condition 2) → `run_step`, and return the first result that matches. When a stop point matches multiple rows, the result is the same as batch-terminal-line.md's Precedence rule (the own-phase abort path is passed via FR2(c)).
- **FR11:** Test case table (written first, failure confirmed). List every exception case of the current prose in a unittest case table under `tests/`. The scope is every branch of FR4-FR10 and the edge cases. Write the case table first, confirm it fails while the script does not exist, then implement. Also add a consistency test that every (stop_point, reason_code) pair the script can return matches a row of batch-terminal-line.md's Stop point coverage table (answer keep_ssot_cite_script).
- **FR12:** Replace the SKILL.md sections. Replace the decision prose in three SKILL.md sections — "ターンを終わらせていい唯一の条件", from the head of Step B to the end of the failed_kind block, and "`--once` のフェーズ境界" — with how to call next-action (arguments and how to pass the optional arguments) and how to read its output (what to do for each action, how to use stop_point / reason_code in the structured result and the stop report, and that write_set is made into one commit-docs.sh commit before the phase runs). "サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない" stays in the prose.
- **FR13:** Update references. In batch-terminal-line.md, leave the Stop point coverage table, Precedence rule and Source column unchanged, and change only the sentence that cites SKILL.md as the location of the automatic resume cap decision so that it cites next-action (answer keep_ssot_cite_script). In phase-state.md, change only the last sentence of the spec_change row (the sentence stating that the stop on consumed is decided by the SKILL.md Step B rule) to cite next-action, and leave lines 353-387 unchanged (answer citation_only). In batch-mode.md and workflow-schema.md, change the sentences that name SKILL.md as the location of the infra automatic resume decision under the same policy.

### Non-Functional Requirements
- **NFR1 - Unchanged decisions:** The decision results do not change. In both interactive and batch mode, the script returns the same stop, continue, automatic resume, boundary and completion results as the current prose. No new action value, stop point, reason code, workflow.yaml field or status value is added.
- **NFR2 - Runtime and test dependencies:** The script runs on python3 and reads YAML with PyYAML, as the plugin's existing scripts do. Tests use only the standard library's unittest (test/README.md).
- **NFR3 - Doc redaction:** The script output and the changed documents contain no Notion URL and no absolute path under the home directory (references/doc-redaction.md).
- **NFR4 - No concrete version values:** The SPEC, plan and acceptance criteria contain no concrete version value.

## Implementation Approach

### Architecture

**System Architecture:**
```
┌──────────────────────────────────────────────┐
│ develop orchestrator (skills/develop/SKILL.md)│
├──────────────────────────────────────────────┤
│ em-workflow/scripts/next-action.py (read-only)│
├──────────────────────────────────────────────┤
│ workflow.yaml   phase-state/rework.yaml       │
└──────────────────────────────────────────────┘
```

**Component Diagram:**
```
SKILL.md Step B ── invokes ──> next-action.py
next-action.py ── reads ──> workflow.yaml (W)
next-action.py ── reads ──> phase-state/rework.yaml spec_change (D)
next-action.py ── stdout JSON ──> SKILL.md Step B
SKILL.md Step B ── auto_resume: write_set ──> commit-docs.sh (one commit) ──> phase run
```

### Data Flow

```
orchestrator → next-action.py (W, D, --batch, --once, FR2 args)
             ← {action, step, stop_point, reason_code, write_set}
```

Evaluation order (FR10):

```mermaid
flowchart TD
    A[start] --> B{FR9: --once boundary}
    B -->|match| S1[stop / null / none]
    B -->|no match| C{FR4: YAML parse}
    C -->|fails| S2[stop / stop-condition-4 / workflow_yaml_unparseable]
    C -->|ok| D[step selection and completion]
    D -->|all completed/skipped| S3[step_c]
    D -->|step selected| E{FR5-FR7: stop condition 3 and exceptions}
    E -->|match| S4[result of FR5-FR7]
    E -->|no match| F{FR8: stop condition 2}
    F -->|match| S5[stop / stop-condition-2 / step_stuck]
    F -->|no match| G[run_step]
```

### API Design

#### CLI: next-action

**Request:**
```
python3 em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once] [FR2 optional arguments]
```

**Response (stdout, one JSON object):**
```json
{
  "action": "run_step | auto_resume | stop | step_c",
  "step": "<evaluated step, or the executed step at a --once boundary>",
  "stop_point": "<stop point from batch-terminal-line.md, or null>",
  "reason_code": "<reason code from batch-terminal-line.md, none, or null>",
  "write_set": []
}
```

- `step` is the evaluated step (the executed step at a `--once` boundary). The `step` value of the structured result (the no-step rule and so on) is decided by the orchestrator per batch-terminal-line.md (A8).
- `write_set` holds the three FR6 entries only for `auto_resume`.

**Error Response:**
- When the decision cannot be made (W is absent, a step id or status is outside the vocabulary, and so on), the script exits non-zero and prints an error (A9).

### Database Schema

Not applicable. Fields read by the script:

| Source | Field | Used by |
|--------|-------|---------|
| workflow.yaml | `workflow[]` step status | FR4-FR7 |
| workflow.yaml | implement `failed_kind` | FR6 |
| workflow.yaml | `batch.infra_resume.rounds` / `cap` (unset: 0 / 2) | FR6 |
| workflow.yaml | `batch.verify_rework` | FR7 |
| phase-state/rework.yaml | `spec_change` / `consumed` | FR5 |

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/batch-terminal-line.md`: SSOT of the stop point / reason code vocabulary, the Stop point coverage table and the Precedence rule (FR3, FR10, FR11)
- `em-workflow/skills/develop/SKILL.md`: the caller (FR12)
- `phase-state/rework.yaml` `spec_change`: input for FR5
- The verify phase: SSOT of the cap values and update rules (A5)

**External Dependencies:**
- python3
- PyYAML: YAML reading (NFR2)

### File Structure

```
em-workflow/
├── scripts/
│   └── next-action.py                 # new (FR1-FR10)
├── skills/develop/SKILL.md            # three sections replaced (FR12)
└── references/
    ├── batch-terminal-line.md         # citation only (FR13)
    └── phase-state.md                 # citation only (FR13)
tests/                                 # unittest case table and consistency test (FR11)
```

batch-mode.md and workflow-schema.md also receive citation-only changes (FR13).

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/develop-next-action-script/**`
- `test-docs/develop-next-action-script/**`

`feature-docs/develop-next-action-script/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/develop-next-action-script/**` covers `test-docs/develop-next-action-script/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/develop-next-action-script/` directory at all; the declared
`test-docs/develop-next-action-script/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: Every step is completed / skipped - step_c / null / none
- [ ] TS-2: YAML parse error - stop / stop-condition-4 / workflow_yaml_unparseable
- [ ] TS-3: create-spec is needs_update - run_step when spec_change is unconsumed; stop / stop-condition-3 when it is consumed, when spec_change is absent, or when rework.yaml is absent
- [ ] TS-4: create-plan is needs_update - run_step (route back and tier upgrade)
- [ ] TS-5: needs_update / failed of design, review, retrospect and others - stop / stop-condition-3
- [ ] TS-6: implement is failed with failed_kind decision or absent - stop-condition-3 without FR2(c); implement-second-failure / implement_task_failed with it
- [ ] TS-7: implement is failed / infra - stop in interactive mode; in batch with rounds < cap, auto_resume with the three write_set entries; in batch with rounds >= cap, stop; without the batch block, read as rounds 0 / cap 2
- [ ] TS-8: verify is failed in batch - run_step for retrospect when the lineage cap or the hard cap is reached; step_c / verify-rework-cap / verify_rework_cap_reached when retrospect is also completed; stop / stop-condition-3 when the cap is not reached or in interactive mode
- [ ] TS-9: History where two consecutive executions of the same step did not advance its status - stop / stop-condition-2 / step_stuck
- [ ] TS-10: --once with one of the four boundaries (including retrospect's completed) - stop / null / none, with step being the executed step; not a boundary without --once, or right after auto_resume

### Integration Tests
- [ ] TS-11: Consistency test - the (stop_point, reason_code) pairs the script can return match the Stop point coverage table; fails on a synthetic text with one table row rewritten (negative proof)

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
These are rows of the FR11 case table.
- [ ] No batch block or no infra_resume - read as rounds 0 / cap 2
- [ ] implement's failed without failed_kind - read as decision
- [ ] This run wrote failed / infra to implement on a second-failure abort, and the immediately following evaluation is below the cap - auto_resume (no stop). At or above the cap - implement-second-failure (with FR2(c)). When a later run reads it - stop-condition-3
- [ ] failed / decision written by the Control-character / Plan-path checks - stop-condition-3 without FR2(c) (a named exception in batch-terminal-line.md)
- [ ] Same-cause write rejection abort - implement-second-failure passed in FR2(c)
- [ ] --once and the transition from a cap-reached verify to retrospect - not a boundary, since it matches none of the four kinds (as today)
- [ ] --once and retrospect's completed - stop / none; step_c on the next invocation (verify-rework-cap for a cap-reached run)
- [ ] The new text of the auto-resume block does not include the FORBIDDEN_LITERALS of test_orphaned_infra_resume_skill_block.py (`infra`, `decision`, infra_resume, gate_id, rounds: 0, cap: 2, decision table, 決定表, every stop reason code). If it includes one, that test is fixed in the same change. decision table / 決定表 are forbidden in the whole SKILL.md as well

### Performance Tests
Not applicable.

## Security Considerations

- **Authentication:** Not applicable.
- **Authorization:** Not applicable.
- **Input Validation:** Undecidable input (W absent, a step id or status outside the vocabulary, and so on) makes the script exit non-zero with an error (A9). An unparseable W returns `stop` / `stop-condition-4` / `workflow_yaml_unparseable` (FR4).
- **Data Protection:** The script is read-only (FR1). Its output and the changed documents contain no Notion URL and no absolute path under the home directory (NFR3).
- **XSS Prevention:** Not applicable.
- **SQL Injection Prevention:** Not applicable.
- **CSRF Protection:** Not applicable.

## Error Handling

### Error Codes

| Condition | Script behavior | Orchestrator handling |
|-----------|-----------------|-----------------------|
| W cannot be parsed | `stop` / `stop-condition-4` / `workflow_yaml_unparseable` (FR4) | Stop with these values |
| W absent, step id or status outside the vocabulary, and so on | Non-zero exit with an error (A9) | Report the stop (`unmapped_stop` by the Fallback rule in batch) |

### Error Flow

```
Undecidable input → non-zero exit + error → orchestrator reports the stop
```

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1 to AC-8 are satisfied

## Assumptions

- A1: The `--once` boundary is represented by action `stop` and reason_code `none` (the existing value that represents `phase_done` in batch-terminal-line.md). Completion after reaching the cap is represented by action `step_c` and the existing `verify-rework-cap` / `verify_rework_cap_reached`. Normal completion is represented by `step_c` and `none`. All of them are expressible without new values, so no confirmation question was raised.
- A2: Only the decision prose (what to do next, whether to stop) inside the sections is replaced. Procedures inside the sections that are not decisions remain: the design-system backfill procedure, in_progress / completed updates and completed_at_commit, the exception that create-plan does not pass through in_progress, the gate call of the spec-change transition, writing consumed and replan_authorized, the commit discipline, exit-4 recovery, recording orchestrator_doc_edits, the commit order of the automatic resume write_set, the reason tasks.* is not changed, the batch note of stop condition 5, the relation to --pr, and the terminal line.
- A3: The stop condition numbers (1-8) remain in SKILL.md as short items, because stop-condition-N and "停止条件 3" are cited from other documents and from the Source column of batch-terminal-line.md. The details of items 1-4 and 7 shrink to "next-action decides". With this change, the SHA-256 pin and verbatim constants that fix this block are regenerated.
- A4: The bold labels in Step B remain as anchors with shortened bodies: "停止条件 3 との優先関係", "batch: verify の cap 到達に対する停止条件の例外" and "batch: implement の failed_kind による自動再開", because implement-phase.md, rework-task-synthesis.md and batch-mode.md cite them and tests fix those sentences verbatim.
- A5: The verify cap-reached state is read from `batch.verify_rework` by the same rule as SKILL.md's "batch 自動 rework の系譜 cap" (lineage cap 1 / hard cap 3). The SSOT of the cap values and update rules stays in the verify phase; a test confirms the script's values match it.
- A6: Every `needs_update` of create-plan is treated as an automatic re-entry exception. The current writers are only I.2.c's route back and the tier upgrade, both of which are in the exception list.
- A7: The design-system backfill decision, stop conditions 5, 6 and 8, Step A / A.5 / A.6, Legacy review-failure recovery, and the content of Step C are out of scope.
- A8: The script's `step` returns the evaluated step (the executed step at a --once boundary). The `step` value of the structured result (the no-step rule and so on) is decided by the orchestrator per batch-terminal-line.md.
- A9: When the decision cannot be made (W is absent, a step id or status is outside the vocabulary, and so on), the script exits non-zero and prints an error. The orchestrator reports that stop (unmapped_stop by the Fallback rule in batch).
- A10: Writing consumed is not part of write_set. consumed stays in the prose as the current dispatch-time write.

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

None.

## Implementation Phases (if applicable)

### Phase 1: Test case table
**Goals:** Fix the current behavior in tests before the script exists (FR11)
**Deliverables:**
- The unittest case table and the consistency test under `tests/`
- A recorded failure of these tests before implementation

### Phase 2: next-action script
**Goals:** Implement FR1-FR10
**Deliverables:**
- `em-workflow/scripts/next-action.py`

### Phase 3: Documents
**Goals:** Replace the SKILL.md sections and update citations (FR12, FR13)
**Deliverables:**
- `em-workflow/skills/develop/SKILL.md`
- batch-terminal-line.md, phase-state.md, batch-mode.md, workflow-schema.md

## References

- Requirements: `feature-docs/develop-next-action-script/REQUIREMENTS.md`
- `em-workflow/skills/develop/SKILL.md`
- `em-workflow/references/batch-terminal-line.md`
- `em-workflow/references/phase-state.md`
- `em-workflow/references/doc-redaction.md`
