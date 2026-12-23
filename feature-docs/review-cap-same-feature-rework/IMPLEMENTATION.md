# Implementation Plan: review-cap-same-feature-rework

## Overview
When a batch review ends a round with residual critical/high findings, the run no longer defers them and completes: it reworks them inside the same feature, at most once per launch, stops with a resumable `phase_done` when the launch's rework is used up, and stops for a human when a per-finding cap or a per-feature total cap is reached. The residual count includes `deferred`, and triage filing neither files rework-bound findings nor files the same finding twice in one launch.

## Technology Stack
- **Documents**: Markdown phase protocols and references under `em-workflow/` (English except `skills/develop/SKILL.md`, which is Japanese).
- **Script**: `em-workflow/scripts/next-action.py` (Python 3, read-only decision script).
- **Tests**: Python standard library `unittest` only, files `tests/test_*.py`, run by `python3 -m unittest discover -s tests` (NFR4).

## Layer Structure
- `em-workflow/references/review-phase.md` Phase R5 owns the review completion decision: the residual count definition, the completion gate, the batch decision order, the cap values, the three new blocks and the counter rules. Every other document cites it and does not restate the numbers.
- `em-workflow/references/workflow-schema.md` and `em-workflow/references/batch-mode.md` show the shape of the new state and summarize the batch behaviour, citing review-phase.md Phase R5.
- `em-workflow/scripts/next-action.py` decides only whether a turn ends after a committed state change (the new `--last-commit` kinds); it never reads or decides the caps.
- `em-workflow/skills/develop/SKILL.md` wires the orchestrator: when to pass the new kinds, the new turn end, the new `--once` boundary row and the stop report of the cap stop.
- `em-workflow/references/batch-terminal-line.md` owns the structured-result values; the new turn end is stated there and nowhere else as values.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC1: `review.rework_pending_round` (workflow.yaml `review` block) | Marks that the residual critical/high findings of one round await same-feature rework in the next launch | Value: an integer round number, or absent / null meaning no pending rework. Set by the orchestrator only at the rework-pending stop, in the same commit that keeps `workflow[review].status` at `in_progress`, sets `review.needs_rework` to true and `review.status` to `in_progress`. Removed in the commit that applies the validated rework patch built from that round, and in the commit of a spec-change gate abort reached while building it. Read at the start of the review phase, before a new round starts. | task0001, task0002, task0004 |
| SC2: `batch.review_rework_count` and `batch.review_rework.finding_counts` (workflow.yaml `batch` block) | Rework history for the two caps | `review_rework_count`: cumulative number of validated review-sourced rework patches applied to the feature; absent reads as 0. `review_rework.finding_counts`: mapping from `stable_id` to the number of applied review-sourced rework patches that targeted that finding; absent block or absent key reads as empty / 0. On each application of a validated review-sourced rework patch (the in-launch auto-rework or the Pending review rework), the count gains 1 and each targeted `stable_id` gains 1, in the same commit as the patch application. Nothing else increments them; a gate abort does not. | task0001, task0002 |
| SC3: the two caps | Bound same-feature rework | Finding cap: reached when some residual critical/high finding's `finding_counts` value is greater than or equal to 2. Total cap: reached when `review_rework_count` is greater than or equal to 3. Both are evaluated, total cap first, before the per-launch check. The numerals 2 and 3 appear only in review-phase.md Phase R5, in two sentences a test can read: `finding cap: 2` and `total cap: 3` (each inside backticks or plain, but with that exact wording). | task0001 (owner), task0002 and task0004 cite without numerals |
| SC4: per-launch flag | The one automatic review rework per launch | Held in the orchestrator's memory for the current develop invocation only (like `--history`), never written to workflow.yaml. True once any validated review-sourced rework patch has been applied in this launch, the Pending review rework included. | task0001 |
| SC5: round record root field `rework_cap` | Records why and for which findings the cap stop happened | Present on every round record written after this feature; null when no cap was reached. Otherwise a mapping with exactly `reason` (`total_cap` or `finding_cap`; `total_cap` when both are reached) and `stable_ids` (for `finding_cap`, the residual critical/high `stable_id`s at or above the finding cap; for `total_cap`, every residual critical/high `stable_id`), in the order of the record's `findings`. It is the last root key of the Phase R5 record example. | task0001, task0004 |
| SC6: closing disposition values | Signal for triage filing and the batch decision | `another-round`, `complete`, `rework`, `rework-pending`, `rework-cap`, `defer`. `rework-pending` and `rework-cap` are produced only in batch. Filing still runs iff the disposition is not `another-round`. For `rework`, `rework-pending` and `rework-cap`, the filing input excludes every finding counted in `residual_critical_high`. | task0001 |
| SC7: next-action `--last-commit` kinds | Turn end after the two new committed state changes | Vocabulary becomes `step-completed`, `retrospect-completed`, `verify-rework`, `auto-reentry`, `review-rework`, `review-rework-pending`. `review-rework-pending STEP`: returns `stop` with `step` = STEP, `stop_point` null, `reason_code` `none`, with or without `--once`, decided before the workflow file is read. `review-rework STEP`: behaves exactly like the existing four (a boundary stop only with `--once`, ignored without it). The orchestrator passes `review-rework-pending review` right after committing the rework-pending stop, and `review-rework review` right after committing the patch application that removed SC1. | task0003 (owner), task0004 |
| SC8: block labels in review-phase.md Phase R5 | Citation targets for other documents | Three bold labels, each appearing exactly once: `**Rework-pending stop**`, `**Pending review rework**`, `**Rework cap stop**`. Other documents cite them as "`references/review-phase.md` Phase R5, Rework-pending stop" (and so on) and do not restate their content. | task0001 (owner), task0002, task0004 |
| SC9: the third `phase_done` turn end | Structured result at the rework-pending stop | Named "the review rework-pending stop" in English and 「review の rework 待ちの停止」 in SKILL.md. Its result is `state` `phase_done`, `reason` `none`, `step` `review`, a non-empty `detail`, an empty `resume_conditions`; the values are stated only in batch-terminal-line.md. The consumer re-launches the same feature exactly as for the other two turn ends. | task0005 (owner), task0004 |

## Conventions
- Cap numerals (2, 3) are written only in review-phase.md Phase R5. batch-mode.md, workflow-schema.md, SKILL.md and batch-terminal-line.md name the caps as "finding cap" and "total cap" without numerals. No document calls either review cap "hard cap", "lineage" or 「系譜」: those words belong to the verify caps, and existing tests scan for cap digits near them.
- SKILL.md names no terminal-line value: no `phase_done`, no reason-code literal, no `state=` form. It cites batch-terminal-line.md.
- Existing anchors that other tests slice on stay verbatim: `Batch mode (develop-駆動 only): no offer` (opener of the R5 batch paragraph), `**Completion gate**: the review step` (opener of the gate), the `Rework path (interactive)` paragraph, `**Spec-change gate abort (review-sourced rework)**`, `**Legacy review-failure recovery**`, and the R3b/R5 sentences "not re-marked `deferred` by the batch rework-cap step".
- A test that pins a digest or a verbatim copy of a region a task edits is refreshed in place: recompute the digest or replace the copy from the new text, add a one-line refresh comment naming this feature and the task, and keep the pre-change text as a negative sample where the test already has one. A pin is never deleted.
- New tests: standard library only, no import from another test module, no read of `feature-docs/`. Every new matcher has a negative proof built from the base_commit text of its region and a non-vacuity check of the sliced region.
- Suite-level acceptance is stated as "no new failure compared with base_commit".
- Plugin versions are not touched by any task (NFR5).

## Cross-task Design Decisions

### D1: The rework-pending stop is decided from the last commit, not from state
The pending state (SC1, review `in_progress`) persists into the next launch, so a decision read from workflow.yaml would stop the next launch as well. The orchestrator therefore passes the new `review-rework-pending` kind after committing the stop, and next-action ends the turn from that argument alone (SC7). Affects task0001, task0003, task0004.

### D2: Batch decision order at Phase R5 when residual critical/high > 0
1. Total cap reached, or 2. finding cap reached: the Rework cap stop — `workflow[review].status` and `review.status` are written `failed`, findings stay `unresolved`, `rework_cap` is recorded, the change is committed, and stop condition 3 ends the run (reason `step_needs_intervention`, unchanged). Nothing is filed for those findings and nothing merges.
3. Per-launch flag false: the existing auto-rework (Section 10 ordering of `references/rework-task-synthesis.md`, unchanged), with SC2 increments.
4. Otherwise: the Rework-pending stop (SC1 set, SC9 result).
With residual 0 the step completes as today. Batch never marks a residual finding `deferred`. Affects task0001, task0002, task0004.

### D3: Next-launch entry
A short paragraph placed directly under the `## Phase R0` heading, before step 1, sends a review phase that starts with SC1 set to the Pending review rework block of Phase R5 instead of a new round. That block follows Section 10 unchanged, building rework tasks from the unresolved critical/high findings of the recorded round (excluding those with a `resolution_reason` beginning `unverified`), applies SC2 in the patch commit, removes SC1 there, and the orchestrator then passes `review-rework review` to next-action. The entry runs whenever SC1 is set, in either mode. Affects task0001, task0002, task0003, task0004.

### D4: Residual count and completion gate (FR6)
`residual_critical_high` counts critical/high findings whose resolution is `unresolved` or `deferred`, excluding `fixed`, `declined` and `unresolved` with a `resolution_reason` beginning `unverified`. The review step completes only when the count is 0, or, in interactive mode only, when every counted finding is `deferred` by the user's explicit acceptance recorded with its reason. Batch never takes the acceptance arm. merge-preflight.py is unchanged (NFR1). Affects task0001, task0002.

### D5: Filing exclusion and per-launch dedup (FR5, FR7)
Exclusion follows SC6. Dedup: the orchestrator keeps, for the current launch, the set of `stable_id`s of the findings it passed to `file-tasks` whose package the summary reports as filed, appended or suppressed as a duplicate; a later filing run in the same launch leaves those findings out of its input. The `file-tasks` script and the `triage_filing` receipt are unchanged. Affects task0001.

### D6: A review left failed by the cap stop is not recovered automatically
The Rework cap stop is recognized by a non-null `rework_cap` in the latest round record. The Legacy review-failure recovery does not apply to it, and its recovery (stated in the Rework cap stop block) is a human decision. SKILL.md's stop report carries that recovery instead of the legacy one. Affects task0001, task0004.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Several tests pin digests, verbatim copies or word counts of review-phase.md (whole-file digests, the text before `## Phase R5`, the completion gate, the record example keys, counts of `Batch mode` and `question`) | High | Parallel edits would conflict on the same pins | All review-phase.md edits sit in one task (task0001), which owns every such test |
| SKILL.md's turn-end list and `--once` table are pinned by digests and row counts in several tests | High | A missed pin fails the suite | task0004 lists every pinning test and refreshes it under the Conventions rule |
| The new kinds drift between next-action.py and SKILL.md | Medium | The orchestrator passes a kind the script rejects | SC7 fixes the vocabulary; each side tests against it |
| Interactive behaviour changes by accident | Low | NFR6 violation | D4 keeps the three interactive choices; the new stops and caps are batch-only except the D3 entry |

## Open Questions
- [ ] D3 runs the Pending review rework in interactive mode too when a batch stop left SC1 set; the alternative (ignore the record interactively) was not chosen.
- [ ] SC6 excludes rework-bound findings from filing for the `rework` disposition in both modes, reading FR5 ("どの起票経路でも") literally; NFR6 lists only the three interactive choices, which stay unchanged.
