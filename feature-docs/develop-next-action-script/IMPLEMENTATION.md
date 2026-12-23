# Implementation Plan: develop-next-action-script

## Overview
The develop orchestrator's next-action decision (stop conditions 1-4 and 7,
the automatic re-entry carve-out of stop condition 3, the batch verify cap
exception and the `failed_kind` automatic resume) moves out of SKILL.md
prose into the read-only script `em-workflow/scripts/next-action.py`, fixed
first by a test case table. SKILL.md and four reference documents then call
or cite the script instead of restating the decision.

## Technology Stack
- **Language**: Python 3 (`python3`), like the existing scripts under
  `em-workflow/scripts/`.
- **YAML reading**: PyYAML, already a runtime dependency of the plugin.
- **Tests**: Python standard library `unittest` only (`test/README.md`);
  test code never imports PyYAML.
- **New dependencies**: none. No license entry is added (`project.license`
  is `none`, and no new dependency is introduced).

## Layer Structure
1. **Orchestrator prose** - `em-workflow/skills/develop/SKILL.md`: collects
   the facts of the current invocation, calls the script, and acts on the
   result (runs phases, writes and commits, reports stops). It keeps every
   procedure that is not the decision (SPEC A2).
2. **Decision script** - `em-workflow/scripts/next-action.py`: a function of
   (`workflow.yaml`, `phase-state/rework.yaml`, arguments) to one result. It
   reads and never writes.
3. **State files** - `workflow.yaml` and `phase-state/rework.yaml`, inputs
   only.
4. **Vocabulary SSOT** - `em-workflow/references/batch-terminal-line.md`
   (stop points, reason codes, Stop point coverage table, Precedence rule).
   The script does not read it at run time; a test checks that the two
   agree.

Allowed directions: 1 calls 2; 2 reads 3. 2 and 4 meet only in the
consistency test. Reference documents cite 2 as the place of the decision.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 next-action CLI | The script's arguments, output, exit status and side effects | Subsection C1 below | task0001 (builds), task0002 (calls and documents), task0003 (cites) |
| C2 Result vocabulary and evaluation order | Which result each situation produces | Subsection C2 below, with D2 | task0001 (implements), task0002 (documents how each result is acted on) |
| C3 Citation form | How documents name the script | Subsection C3 below | task0002, task0003 |
| C4 SKILL.md anchors | Headings and labels other documents and tests cite | Subsection C4 below | task0002 (keeps them), task0001 (reads the verify cap paragraph), task0003 (its documents' citations of them stay valid) |

### C1: next-action CLI

Signature: `python3 em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once] [--history STEP BEFORE AFTER]... [--last-commit KIND STEP] [--abort-stop-point STOP_POINT]`.
SKILL.md spells the script path as `${CLAUDE_PLUGIN_ROOT}/scripts/next-action.py`.

| Argument | Required | Values | Meaning |
|---|---|---|---|
| `--workflow W` | yes | a path | The feature's `workflow.yaml` |
| `--phase-state-dir D` | yes | a path | The feature's `phase-state/` directory; only `rework.yaml` inside it is read |
| `--batch` | no | flag | The invocation runs in batch mode |
| `--once` | no | flag | The invocation was given `--once` |
| `--history STEP BEFORE AFTER` | no; at most 2 occurrences, oldest first | a step id, a status, a status | FR2(a). One occurrence per phase execution of this invocation; only the last two executions are passed. BEFORE is the step's status when the phase execution starts (after the orchestrator's own `in_progress` update, where that update applies); AFTER is the status read back from `workflow.yaml` when the phase returns |
| `--last-commit KIND STEP` | no; at most once | KIND: `step-completed`, `retrospect-completed`, `verify-rework`, `auto-reentry`; STEP: a step id | FR2(b). Passed only when the state change committed immediately before in this invocation is one of the four `--once` boundary kinds: `step-completed` = a step other than `retrospect` reached `completed` or `skipped`; `retrospect-completed`; `verify-rework` = the rework patch applied on verify failure, document-only rounds included; `auto-reentry` = the routing patch of an automatic re-entry applied. STEP is the step whose execution made that change. The auto-resume write-set commit, `in_progress` updates, backfill commits and the verify `failed` write at a cap are never passed |
| `--abort-stop-point STOP_POINT` | no; at most once | `implement-second-failure` only | FR2(c). Passed only when the `implement` step's `failed` was written in this run by the implement phase's own abort path that has its own coverage row (the second-failure abort, including the same-cause write-rejection abort). Never passed for the `failed` written by the Control-character or Plan-path checks |

Vocabularies: step ids are the seven `workflow[]` ids (`create-spec`,
`design`, `create-plan`, `implement`, `review`, `verify`, `retrospect`);
statuses are `pending`, `in_progress`, `completed`, `failed`,
`needs_update`, `skipped`; `failed_kind` is `infra`, `decision`, or absent /
null (read as `decision`).

**Output (exit status 0).** Exactly one JSON object on stdout and nothing
else, with exactly the five members `action`, `step`, `stop_point`,
`reason_code`, `write_set`:
- `action`: one of `run_step`, `auto_resume`, `stop`, `step_c`.
- `step`: a step id or null (C2).
- `stop_point`: a stop point of the Stop point coverage table, or null.
- `reason_code`: a reason code of batch-terminal-line.md, `none`, or null.
- `write_set`: a list, empty for every action except `auto_resume`. For
  `auto_resume` it holds exactly three entries in this order, each an object
  with exactly the members `key` and `value`:
  1. `key` `workflow.implement.status`, `value` `pending`;
  2. `key` `workflow.implement.failed_kind`, `value` null;
  3. `key` `batch.infra_resume.rounds`, `value` the current `rounds`
     (unset read as 0) plus 1, an integer.

  Key notation: `workflow.implement.X` is member X of the `workflow[]`
  entry whose `id` is `implement`; `batch.infra_resume.rounds` is that
  nested key of the `batch` block.

**Undecidable input (non-zero exit).** Nothing on stdout and one line on
stderr when: W does not exist or cannot be read; W parses but is not a
mapping holding a `workflow` list whose entries carry `id` and `status`; a
step id, status or `failed_kind` is outside its vocabulary; a `batch`
member the decision reads has the wrong type; `rework.yaml` exists but
cannot be read or parsed, or its `spec_change.consumed` is neither a
boolean nor absent, when the decision needs it; an FR2 argument value is
outside its vocabulary or occurs more often than allowed. Argument-parsing
usage errors also exit non-zero. The stderr line names the offending
argument or field and never contains the offending value or any input path
(THREAT-MODEL.md TM-2, TM-3; NFR3).

**Side effects.** None: no file is created, changed or removed, no commit
is made, no git command and no network access is performed (FR1).

### C2: Result vocabulary and evaluation order

| Situation | `action` | `step` | `stop_point` | `reason_code` | `write_set` |
|---|---|---|---|---|---|
| `--once` given and `--last-commit` given (FR9) | `stop` | STEP of `--last-commit` | null | `none` | empty |
| W fails to parse as YAML (FR4) | `stop` | null | `stop-condition-4` | `workflow_yaml_unparseable` | empty |
| Every step `completed` / `skipped` (FR4) | `step_c` | null | null | `none` | empty |
| Verify cap exception and no step after `verify` remains (FR7) | `step_c` | null | `verify-rework-cap` | `verify_rework_cap_reached` | empty |
| Stop condition 3 (FR5, FR6, FR7) | `stop` | the evaluated step | `stop-condition-3` | `step_needs_intervention` | empty |
| `implement` `failed` stop with `--abort-stop-point` (FR6, FR10) | `stop` | `implement` | `implement-second-failure` | `implement_task_failed` | empty |
| Automatic resume (FR6) | `auto_resume` | `implement` | null | null | the three C1 entries |
| Stuck (FR8) | `stop` | the evaluated step | `stop-condition-2` | `step_stuck` | empty |
| Otherwise | `run_step` | the step to run | null | null | empty |

Evaluation order (FR10): (1) the `--once` boundary, decided before W is
read; (2) parsing W; (3) selecting the first step whose status is neither
`completed` nor `skipped`, or completion; (4) stop condition 3 and its
exceptions; (5) stop condition 2; (6) `run_step`. The first matching result
is returned. The interpretations in D2 are part of this contract.

### C3: Citation form
- Reference documents cite the script as `scripts/next-action.py`, the
  plugin-root-relative form they already use for `skills/develop/SKILL.md`.
- SKILL.md's invocation uses `${CLAUDE_PLUGIN_ROOT}/scripts/next-action.py`,
  the form it already uses for the other scripts.

### C4: SKILL.md anchors kept verbatim
- Headings: `### ターンを終わらせていい唯一の条件`, `## Step B: 自走ループ`,
  `` ## `--once` のフェーズ境界 ``, `## 停止時の報告（停止条件 2-4 のみ）`.
- The stop list keeps its items numbered 1 to 8 (stop-condition-N and
  「停止条件 3」 are cited from other documents and from the Source column of
  batch-terminal-line.md).
- Step B bold labels: `**停止条件 3 との優先関係**`,
  `**batch: verify の cap 到達に対する停止条件の例外**`,
  `**batch: implement の failed_kind による自動再開**` (each exactly once;
  implement-phase.md, rework-task-synthesis.md and batch-mode.md cite them),
  and the labels of the kept procedures (`**design-system backfill**`,
  `` **例外: create-plan は先に `in_progress` を経ない** ``,
  `` **create-plan が `in_progress` を経ない理由** ``,
  `**spec-change 遷移のゲート呼び出し（バッチのみ）**`, `**exit-4 リカバリ**`,
  `**create-plan 中の自 feature 文書修正の記録**`).
- `--once` section labels: `**非境界**`, `` **`--pr` との関係** ``,
  `**対話モードの終了行**`, `**batch モードの終了行**`.
- The verify-phase paragraph `**batch 自動 rework の系譜 cap**` lies outside
  every edited region and no task edits it; task0001's threshold test reads
  it.

## Conventions
- **No echo**: the script's stdout and stderr never carry an input path or
  free text from the inputs (C1; THREAT-MODEL.md TM-2, TM-3).
- **Test fixtures**: tests write `workflow.yaml` / `rework.yaml` fixtures as
  YAML text into a temporary directory; no YAML library is imported by test
  code.
- **Running the script in tests**: behavior is checked by running the script
  as a separate `python3` process. Any in-process load of the script turns
  bytecode writing off for that load and restores the caller's value
  afterwards (the discipline of the loaders listed in
  `tests/test_bytecode_free_loads_other_scripts.py`), so no `__pycache__`
  appears under `em-workflow/scripts/` (the plugin directory is shipped
  whole).
- **Matchers**: every new document matcher in a test carries a negative
  proof (a forged text it rejects) and a non-vacuity guard, as the existing
  document tests do.
- **Pinned tests**: when an edit changes text an existing test pins
  (verbatim constant, SHA-256 pin, phrase), that test is updated in place to
  pin the new text, keeps its negative proof, and records in its module
  docstring that this feature refreshed the pin. No pinned test is deleted
  or skipped.
- **Documents**: SKILL.md prose stays Japanese, references stay English. No
  Notion URL, no absolute path under the home directory (NFR3), no concrete
  version value (NFR4).

## Cross-task Design Decisions

### D1: FR2 argument names
SPEC FR2 leaves the names to create-plan. They are `--history`,
`--last-commit` and `--abort-stop-point`, with the values and cardinality of
C1. Affected: task0001 (parses them), task0002 (tells the orchestrator when
to pass each).

### D2: Evaluation semantics
- An exception of FR5 or FR7 means "stop condition 3 does not fire"; the
  evaluation then continues with stop condition 2 for the step that will
  run, so stop condition 2 still covers those steps.
- FR7's cap exception passes over `verify` and evaluates the next step that
  is neither `completed` nor `skipped` with the same rules (a `retrospect`
  that is `failed` or `needs_update` still stops with `stop-condition-3`).
  When no such step remains, the result is the `verify-rework-cap` row of C2.
- Lineage cap reached: some value of `batch.verify_rework.failed_id_counts`
  is 2 or more. Hard cap reached: `batch.verify_rework.rounds` is 3 or more.
  Unset values read as `rounds` 0 and empty counts (workflow-schema.md,
  Retired key). The exception applies only with `--batch`.
- Infra cap reached: `batch.infra_resume.rounds` is at or above
  `batch.infra_resume.cap`; unset values read as 0 and 2.
- `spec_change` is unconsumed when the record exists and its `consumed` is
  false or absent; an absent `rework.yaml` or an absent `spec_change` is no
  record.
- Stop condition 2 fires when both of the last two `--history` occurrences
  name the step being evaluated and each has AFTER equal to BEFORE.
- `--last-commit` without `--once` is ignored; `--once` without
  `--last-commit` is no boundary.
- `--abort-stop-point` only changes the stop point of an `implement`
  `failed` stop; it never prevents an automatic resume below the cap.
- `step` is the evaluated step for `stop` and `run_step`, `implement` for
  `auto_resume`, the executed step at a `--once` boundary, and null for
  `step_c` and for `stop-condition-4`.

Affected: task0001 (implements), task0002 (documents what to pass and how
to read the result).

### D3: FR13 citation scope
Only the sentences that name `skills/develop/SKILL.md` as the place of the
infra automatic-resume / cap decision, or of the `spec_change` stop
decision, change to cite `scripts/next-action.py`:
- batch-terminal-line.md: the `step_needs_intervention` row's Meaning cell
  ("reached its cap per ..."), and in the Precedence rule paragraph the two
  citation spans ("automatic resume (...)" and "its cap per ..."). The
  rule's wording outside these spans, the Stop point coverage table (all
  rows and the Source column) and the other reason-code rows stay
  byte-identical.
- phase-state.md: the last sentence of the `spec_change` row only; lines
  353-387 stay byte-identical.
- batch-mode.md: the design-principle sentence "The branch and the cap's
  consuming judgment are ...'s to define" and the citation in the
  `implement.failed-task` row's Batch behavior cell.
- workflow-schema.md: the `infra_resume` comment in the Full structure block
  and the "is defined once in ..." sentence of the `infra_resume` paragraph.
  Its citations of SKILL.md 「verify フェーズ」 for `verify_rework` stay (SPEC
  A5).

Documents that cite SKILL.md's auto-resume block by its label
(implement-phase.md, rework-task-synthesis.md) are not edited: the label
stays (C4). Affected: task0003; task0001 reads the coverage table, which
does not change.

### D4: Decision / procedure split
The script decides only what SPEC FR4-FR10 list. Everything else stays in
SKILL.md as procedure (SPEC A2): the design-system backfill and its
decision, `in_progress` / `completed` updates, the create-plan exemption,
the spec-change gate call, writing `consumed` at create-spec dispatch (A10)
and `replan_authorized`, the commit discipline, exit-4 recovery, the
`orchestrator_doc_edits` record, and the write-set commit order. Out of
scope for both sides (A7): stop conditions 5, 6 and 8, Step A / A.5 / A.6,
the legacy review-failure recovery and Step C's content. The sentence
「サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない」 stays in
SKILL.md. Affected: task0001 (decides nothing outside FR4-FR10, writes
nothing), task0002 (replaces only decision prose, in the three regions:
the stop list section, Step B up to the end of the auto-resume block before
`**Tier 削減表**`, and the `--once` section).

### D5: Behavior source (NFR1)
The case table's expected results are derived from the SKILL.md prose and
the batch-terminal-line.md Precedence rule at `base_commit`; each row names
the passage it was derived from. After the change, the script is the only
place of the decision and SKILL.md describes the call. Affected: task0001,
task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| SKILL.md passes the FR2 arguments differently from what the script parses | Medium | High | C1 and D1 pinned here; task0002's criteria check every name and value against C1 |
| A behavior change hides inside the rewrite | Medium | High | D5: case table derived from base prose, written and failing before the script exists |
| Pinned tests of earlier features break on the rewritten text | High | Medium | Every pinning test is in the editing task's files; the update-in-place convention |
| The Precedence paragraph edit is read as a rule change | Low | Medium | D3 limits it to the two citation spans; byte comparison of everything else |

## Open Questions
- [ ] D3 reads FR13 as allowing the two citation spans inside the Precedence
      rule paragraph to change while the rule itself stays; confirm at review.
- [ ] D2 reads the lineage cap as "some `failed_id_counts` value is 2 or
      more" from `batch.verify_rework` alone (SPEC FR7); confirm at review.
