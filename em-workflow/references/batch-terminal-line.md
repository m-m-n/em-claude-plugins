# Structured Result Contract (em-workflow batch mode)

Referenced by `references/batch-mode.md`. This document owns the
model-facing input rules of the batch structured result: the emission rule,
the rules for choosing the values the model passes, and the Stop point
coverage table that maps every terminating stop point to a reason code. The
script `scripts/emit-batch-result.py` owns the format, the escaping, the
normalization, the checks and the derivation of `state` and `reason`.

## Purpose

A batch run's terminal state must be machine-readable from the output
alone, without relying on the caller process's exit code. The absence of
a result is itself the abnormal-outcome signal: a crash or a truncated
turn produces no result, so a consumer that sees no result at the end of
a run reads that absence as an abnormal outcome rather than as success.

## Result format

In a batch-mode run, the final assistant message of a terminal batch turn
and of a non-terminal batch turn (`## Result on a non-terminal turn`) is
exactly the standard output of this command, with no code fence and nothing
else:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH
```

Everything else the turn has to say comes in earlier messages. The model
never writes or edits the lines of the result itself. The result is emitted
only in a batch-mode run — an interactive run emits nothing here.

The input document is one JSON object with exactly these seven keys, every
value a string: `stop_point`, `step`, `detail`, `resume_conditions`,
`feature`, `branch`, `pr_url`. The model writes it with the file-writing
tool to a path under `/tmp` whose file name begins with
`em-workflow-batch-result-` and ends with `.json`, outside the integration
worktree. Only that path appears on the command line (`INPUT_JSON_PATH`),
and the input document is never assembled in a shell. The model does not
pass `state` or `reason`: the script derives both from `stop_point`.

`stop_point` is one of these 19 values:

- the 14 stop points of the Stop point coverage table below:
  `stop-condition-2`, `stop-condition-3`, `stop-condition-4`,
  `stop-condition-6`, `fail-closed-abort`, `policy-option-unavailable`,
  `command-refusal`, `implement-second-failure`, `verify-rework-cap`,
  `step-c-abort`, `step-a-abort`, `docs-commit-conflict`,
  `no-work-required` and `unmapped-terminating-stop`. Each gives `state`
  `stopped` and the reason code of its row in that table;
- `completed` — Step C's normal completion. It gives `state` `completed` and
  `reason` `none`;
- `once-boundary` — a `--once`-flagged launch that ended its turn at a
  single phase boundary. It gives `state` `phase_done` and `reason` `none`.
  The review rework-pending stop (`references/review-phase.md` Phase R5,
  Rework-pending stop) also uses `once-boundary`, with `step` `review`;
- `wait`, `launch` and `wake` — the end of a non-terminal turn, chosen by the
  first-match rule of `## Result on a non-terminal turn`. Each gives `state`
  `phase_done` and `reason` `none`.

When the script exits 1, the input document broke one of its rules. stdout
is empty, and stderr is exactly one line of this form:

```
emit-batch-result: rule (<letter>) <field>: <description>
```

The model reacts to the rule the line names:

- `rule (l)` — the result would exceed 64 KiB, encoded UTF-8, in total.
  Nothing may be dropped, summarized, replaced by a count, or replaced by a
  pointer in order to satisfy the bound, and nothing is truncated to fit: an
  oversize result is never emitted. The turn emits no result, and
  `## Purpose`'s absence signal applies to it: a consumer that sees no
  result reads an abnormal outcome. This is a chosen fail-closed behaviour,
  and it adds no reason code and no row to the Stop point coverage table.
  The assembled content is not lost: it remains in the persisted audit
  sources.
- any other rule — correct the input document as the line says, and run the
  script again.

## Field values

- `state` — derived by the script from `stop_point`, never passed.
  `phase_done` marks one of three turn ends: a `--once`-flagged launch that
  ended its turn at a single phase boundary; the end of a non-terminal turn
  (`## Result on a non-terminal turn`); or the review rework-pending stop
  (`references/review-phase.md` Phase R5, Rework-pending stop), whose result
  carries `step` `review`. A consumer that sees `state` as `phase_done`
  re-launches the same feature to continue it: it passes the result's
  `feature` value as the path argument and does not pass the task
  description again.
- `step` — a closed value domain: one of the seven `workflow.yaml` step
  ids (`create-spec`, `design`, `create-plan`, `implement`, `review`,
  `verify`, `retrospect`), or the single sentinel `no-step`. The general
  rule: `step` names the step EXECUTED in that turn, never the step the
  next launch resumes at; at the verify-fail rework boundary the value is
  `verify`, even though the next launch resumes at `implement`. Two rules
  take precedence over the general rule: the single sentinel `no-step`,
  and the rule for `state` `completed`. A stop bound to the
  `verify-rework-cap` stop point takes `verify`, even though that run (the
  cap-reached run) continues through retrospect and Step C and emits its
  result after Step C, outside Step B; this cap-reached exception takes
  precedence over the `no-step` sentinel rule. Every other stop keeps the
  `no-step` condition that follows. `no-step` applies whenever no
  `workflow.yaml` step was executed in that turn, or the stop occurs
  outside Step B; this condition governs, and the stop points named below
  are examples, not an exhaustive list: `stop-condition-6` (Step 0's
  git-setup abort), `step-a-abort` (Step A's feature-resolution failure),
  and `step-c-abort` (Step C's abort; every workflow step has already
  completed). A `stop-condition-4` stop takes `no-step` when no step was
  executed in that turn; otherwise the general rule applies. A stop
  raised in Step A.5, including the command-approval refusal-pattern hard
  fail, also takes `no-step`.
  When `state` is `completed` the value is always `retrospect` — the
  final workflow step, which a completed run has always reached. Because
  Step C is not a `workflow.yaml` step, a turn that executes Step C takes
  its value from whichever precedence rule applies rather than from the
  general rule: normal completion is `retrospect` (the `state` `completed`
  rule), the cap-reached run is `verify` (the cap-reached exception),
  while `step-c-abort` is `no-step` (the sentinel rule) — this asymmetry
  is intentional, not an omission.
- `detail` — a human-facing, non-empty description. Items carried in
  `detail` are separated by a fixed textual delimiter — a space, a vertical
  bar (`|`), and a space — so their boundaries remain readable in the single
  line the script writes. `detail` is not a byte-verbatim record: the
  script normalizes the whitespace inside a carried command string. The
  verbatim record stays in the persisted audit source that `batch-mode.md`'s
  `## Batch quiet output` audit-item source map already names for that
  item; stating this is a disclosure, not a licence to replace an item with
  that pointer.
- `feature` — the feature slug: the confirmed slug once the feature is
  resolved; empty before resolution, except at Step 0's git-setup abort
  when a supplied name matches the slug pattern `^[a-z0-9][a-z0-9-]*$`,
  in which case `feature` carries that supplied name. A supplied name
  that fails the slug pattern is never used, and no value is ever guessed
  from a task description or from an existing branch — those cases, and
  Step A's feature-resolution abort, leave `feature` empty.
- `branch` — the integration branch name: empty until this run has
  created or confirmed an integration branch; from that point on, the
  branch name, including at every later abort or stop in the same run.
- `pr_url` — the created pull request's bare URL once this run has
  created one; empty otherwise, for the remainder of the run once set.
- `resume_conditions` — the stop-recovery guidance: non-whitespace
  whenever `state` is `stopped` — never empty and never whitespace-only —
  empty for every other `state`. The script does not normalize it as it
  does `detail`: any Markdown newlines, indentation and trailing spaces it
  carries are kept, never collapsed.
  Every recovery step the value carries begins with exactly one of two
  fixed labels, whatever the language of the step text: 「AI がやれる」, or
  「人の判断が要る（理由: X）」 where X is exactly one of
  「物理的に人しかできない」, 「戻せない変更の承認」 and 「価値判断」. A step
  is a human step only when one of those three reasons applies; every
  other step is an AI step. Approval of a change that cannot be undone is
  always a human step, with the reason 「戻せない変更の承認」.
  Every AI step comes before every human step, without exception: no
  human step is followed by an AI step. AI work that can only run after a
  human decision is not a step of its own; it is written inside that
  human step as 「判断の後、AI が ... を実行する」. Each step starts on its
  own line; the script keeps the line break as an escape. Alternatives
  that a guidance joins with "or" are separate steps, each with its own
  label. A guidance that names no step carries no label.
- Every audit item `batch-mode.md`'s `## Reporting` enumerates is carried
  in full inside `detail`; the stop-recovery guidance above is carried in
  full inside `resume_conditions`. A count alone, or a pointer alone,
  satisfies neither. The item list stays `batch-mode.md`'s `## Reporting`
  to own and is not reproduced here — this document names the section,
  not its contents.
- One named exception, and only one: where an item's text carries a
  secret, exactly that portion is replaced by a fixed placeholder. This is
  the confidentiality rule of `## Responsibility boundary` taking
  precedence over the in-full rule above; it is a redaction, never a count
  or a pointer substitution, and it never applies to a path. A path, here
  and in `## Responsibility boundary`'s "beyond paths", means a file-system
  path. A URL is not a path in this sense. A credential carried in any part
  of a URL, its path component included, is a secret portion under this
  exception, whether it sits in the path, the query or the user
  information. Exactly that portion is replaced by the fixed placeholder. A
  webhook URL whose path segments are the credential is one example. This
  adds no second exception: the case falls under the one exception above.

## Stop point coverage

Every batch-terminating stop binds to exactly one code by construction:
the code of the row below that names it, with the Precedence rule
settling a stop that two named rows match, or otherwise `unmapped_stop`,
through the Fallback rule below, when no other row names it. The Reason
code column below, with the reserved `context_budget_reached`, is the closed
set of stop reason codes. The third column names the document where the stop
point is specified; this table only maps it to a reason code, it does not
redefine it.

| Stop point | Reason code | Source |
|---|---|---|
| `stop-condition-2` | `step_stuck` | `skills/develop/SKILL.md` |
| `stop-condition-3` | `step_needs_intervention` | `skills/develop/SKILL.md` |
| `stop-condition-4` | `workflow_yaml_unparseable` | `skills/develop/SKILL.md` |
| `stop-condition-6` | `git_setup_aborted` | `skills/develop/SKILL.md` |
| `fail-closed-abort` | `gate_fail_closed` | `references/question-resolution.md` |
| `policy-option-unavailable` | `gate_option_unavailable` | `references/batch-policies.yaml` |
| `command-refusal` | `gate_fail_closed` | `references/batch-policies.yaml` |
| `implement-second-failure` | `implement_task_failed` | `references/implement-phase.md` |
| `verify-rework-cap` | `verify_rework_cap_reached` | `skills/develop/SKILL.md` |
| `step-c-abort` | `completion_aborted` | `skills/develop/SKILL.md` |
| `step-a-abort` | `feature_resolution_aborted` | `skills/develop/SKILL.md` |
| `docs-commit-conflict` | `docs_commit_conflict_aborted` | `references/phase-state.md` |
| `no-work-required` | `no_work_required` | `skills/develop/SKILL.md` |
| `unmapped-terminating-stop` | `unmapped_stop` | `references/batch-terminal-line.md` |

Precedence rule: when a stop matches more than one row above, the
phase-specific stop point takes precedence over the generic
`stop-condition-N` rows, so exactly one code applies.
`implement-second-failure` and `verify-rework-cap` write a step's status
`failed`, which is `stop-condition-3`'s own trigger; `docs-commit-conflict`
aborts without writing any status, because the failed status write is
itself its stop cause. A phase-specific row wins when the current run
reaches the stop through that phase's own abort route. This includes
`implement-second-failure`, which the same run realizes through its next
Step B evaluation when that evaluation reads the `failed` the run wrote.
When the develop skill's automatic resume (`scripts/next-action.py`)
admits that `failed` below its cap, the evaluation resumes the phase and
reaches no stop, so no row applies; at the cap, the stop binds as this
rule already states: `implement-second-failure` for the run that wrote
the `failed`, `stop-condition-3` for a later run that reads it.
Correspondingly, the `stop-condition-3` row's meaning binds a stop at Step
B's entry evaluation that reads a `failed` / `needs_update` status no
route of the current run produced — for example, a `failed` left by an
earlier run's `implement-second-failure` — or a status the current run
wrote as the ordinary failure of a step other than `implement` (for
example, `review`'s `failed`, or `verify`'s `failed` below the rework
cap), when it was not written through a route that has a row of its own
(a phase-specific stop point or a gate's abort); and, for the `implement`
step's `failed`, further restricted to the cases where `failed_kind`
reads `decision` (including the missing-value case per
`references/workflow-schema.md`), or where the automatic-resume attempt
count has reached its cap per `scripts/next-action.py`. The one such
collision: the batch second-failure abort's terminal status commit (Step
I.2.c abort-phase terminal status commit) returns exit 4 on its first
attempt and exit 4 again on its single exit-4 retry.
That stop matches both `implement-second-failure` and
`docs-commit-conflict`. The row whose commit failure directly caused the
stop wins, and this stop binds to `docs_commit_conflict_aborted`, not to
`implement_task_failed`. This stop ends the run: the run never reaches a
Step B entry evaluation that reads the uncommitted `implement: failed`,
so neither `implement-second-failure` nor `stop-condition-3` applies to
that run. A first exit 4 followed by a successful retry instead commits
the terminal status write, and that stop keeps `implement_task_failed`.
In this collision's case, the terminal status write — `implement: failed`
together with the `failed_kind` value the abort's classification chose
(`references/implement-phase.md` Step I.2.c) — exists in the
integration worktree but stays uncommitted and never reaches the
branch; this is distinct from "no status written". How that leftover is
disposed of and handled by the next run is defined by the abort
terminal-commit exception in implement-phase.md's Branch & Worktree
Model. This resolution is confined to that one collision: the Step I.1
baseline, Step I.2.a launch, Step I.2.b wake and Step I.3 completion
exit-4 stops keep their binding to `docs_commit_conflict_aborted` alone.
The batch stop raised by the Control-character check of Step I.2.a in
`references/implement-phase.md` is a named exception to the `stop-condition-3`
row's current-run exclusion above. In the current run, that check writes
`implement: failed` / `failed_kind: decision`, the stop has no
phase-specific row of its own, and control returns through develop's stop
condition 3. This stop binds to the `stop-condition-3` row,
`step_needs_intervention`, and not to `unmapped_stop`. The exception covers
this one stop only; it is not a general rule for other current-run routes
that write `implement: failed` / `failed_kind: decision`.

The batch stop raised by the Plan-path check of Step I.2.a in
`references/implement-phase.md` is a second named exception to the
`stop-condition-3` row's current-run exclusion above, on the same terms as
the Control-character check's exception in the paragraph above. In the
current run, that check writes `implement: failed` /
`failed_kind: decision`, the stop has no phase-specific row of its own, and
control returns through develop's stop condition 3. This stop binds to the
`stop-condition-3` row, `step_needs_intervention`, and not to
`unmapped_stop`. The exception covers this one stop only; the table above
gains no row and no code.

The batch abort that the Same-cause write rejection paragraph of Step I.2.c
in `references/implement-phase.md` raises binds to the
`implement-second-failure` row, `implement_task_failed`, though the task
failed once: the stop is reached through the implement phase's own abort
route, and that route needs no second failure. `detail` carries the
target path and the rejection text, and `resume_conditions` carries the
resume condition: complete the final-path correction by re-running develop
naming the feature. The table above gains no row and no code.

Exactly one code of the closed reason-code set, `context_budget_reached`,
has no stop point in the table above: the consumer defines and reserves it
and em-workflow never emits it, so this asymmetry is intentional, not an
omission.

Fallback rule: a batch-terminating stop that no other row above names
binds to `unmapped_stop`. Every other row takes precedence over this
catch-all, including the generic `stop-condition-N` rows and the
`command-refusal` row; the catch-all applies last, after the Precedence
rule above has settled any match among named rows. Non-exhaustive
examples this catch-all reaches: `references/contracts/designer-contract.md`'s
`kind: none` × token-present abort, including its batch abort when
candidate discovery is truncated; that same contract's `em_workflow` ×
`tokens.html`-only abort before dispatch; `references/phase-state.md`'s
unknown `schema_version` abort; and the remaining untabled aborts of
`references/question-resolution.md` and `references/batch-policies.yaml`.

Scope: the fallback applies only to a stop that ends a batch run with
`state` `stopped`. It never applies to: a `phase_done` that is not a
stop — the end of a non-terminal turn (develop's stop condition 5, or
implement's launch and wake turns; see `## Result on a non-terminal
turn`), a `--once` phase boundary, or the review rework-pending stop
(`references/review-phase.md` Phase R5, Rework-pending stop); normal
completion; the infra auto-resume, which is not a stop; or the 64 KiB
size-collision outcome, which emits no result and, per the exit-1 handling
in `## Result format`, adds no reason code and no coverage row.

Catch-all result: when `reason` is `unmapped_stop`, `detail` names the
stop site — the owning document, and the step or section where the stop
occurred — and the concrete cause. `resume_conditions` stays mandatory
and non-whitespace, as for every `stopped` result.

## Result on a non-terminal turn

A non-terminal turn is a batch turn that ends while the run has not reached
any terminal state of this contract. The final assistant message of such a
turn is the script's output for the turn's point (`## Result format`), and
nothing else. As with every other result, it is emitted only in a batch-mode
run.

A non-terminal turn end takes exactly one of three points, the first rule
below that applies:

1. `wake` — a wake turn whose Step I.2.b step 5 re-enters Step I.2.a and ends
   the turn (`references/implement-phase.md`).
2. `launch` — any other turn that ends at Step I.2.a's turn end, including
   an entry from Step I.1 such as the resume entry
   (`references/implement-phase.md`).
3. `wait` — any other turn end of develop's stop condition 5 (waiting for an
   implementer notification), in either of its forms; for example, the drain
   after a `failed`.

The wake turn whose Step I.2.b step 5 proceeds to Step I.3 does not end the
turn. It takes no point and is outside this section.

The turn's point is the `stop_point` of the input document, and the other
input values are the same for all three points: `step` is `implement`, the
step executed in that turn, per the general rule of `## Field values`;
`feature` and `branch` carry the confirmed feature slug and the integration
branch name; `pr_url` and `resume_conditions` are empty. The script writes
the point's fixed lead at the start of `detail`, so the `detail` input
carries only the text that follows the lead, under the `detail` rules of
`## Field values`, and may be empty.

A consumer reads this result as any other `phase_done`: it re-launches the
same feature to continue it (`## Field values`, the `state` bullet).
`## Purpose`'s absence signal is unchanged: a crash or a truncated turn still
produces no result, and a consumer that sees no result at the end of a run
still reads that absence as an abnormal outcome.

## Responsibility boundary

em-workflow declares the stop in its own output only. It performs no
status operation against the external task-management service — it does
not edit that service's task page body or status property. The relay
from this structured result to a human reviewer happens through that
external service, in one direction only (outbound). This is also why
`detail`, `resume_conditions`, `branch` and `pr_url` carry no confidential
information beyond paths: once emitted, the result's content is relayed
outside of em-workflow's own process boundary.
