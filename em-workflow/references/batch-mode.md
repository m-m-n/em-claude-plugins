# Batch Mode Protocol (em-workflow)

Referenced by `/em-workflow:develop` when the `--batch` flag is present.
This document covers the batch gates that carry NO `gate_id` at all. Any
gate that carries a `gate_id` — whether a worker returned it inside a
question packet or the orchestrator raised it directly outside of any
packet — resolves per `references/question-resolution.md`'s batch
resolution sequence against the policy table in
`references/batch-policies.yaml`; rework task synthesis is defined in
`references/rework-task-synthesis.md`. Phase protocols point to these three
documents rather than restating gate behavior.

## Purpose & activation

Batch mode exists for externally-triggered, unattended runs: an external
task-management service creates a task, marks it ready, and launches Claude
Code headlessly (e.g. `claude -p "/em-workflow:develop --batch <task>"`).
The human's job is reduced to: create the task, mark it ready, evaluate the
finished product. A rejected result becomes a NEW task — develop never waits
for a human mid-run.

- Active ONLY when the current invocation's arguments contain `--batch`.
  The `batch` block in workflow.yaml persists rework counters and the
  infra auto-resume record — it never activates the mode. A re-entry
  without `--batch` runs fully interactive again.
- In batch mode the orchestrator and every inline phase MUST NOT call
  `AskUserQuestion` (a headless run has no responder; the call would hang
  or fail). **The jurisdiction split is by gate-identifier presence, never
  by who presents the gate.** A gate that carries a `gate_id` — whether a
  worker returned it inside a question packet, or the orchestrator raised
  it directly outside of any packet (e.g. the `{phase}.artifact-overwrite`
  family, `references/contracts/spec-writer-contract.md`) — resolves per
  `references/question-resolution.md`'s batch resolution sequence and
  `references/batch-policies.yaml` (including that document's unlisted-gate
  fallback for a `gate_id` with no policy entry). A gate that carries NO
  `gate_id` at all resolves per the table below.
- Failure stops are bounded, not unconditional: batch mode removes
  confirmations on the success path and never hides a failure that needs
  a human decision. Stuck steps, YAML errors, and post-cap failures still
  stop the run with a report — the external service reads that report and
  cuts a follow-up task. The one exception is the `implement` step's
  infra auto-resume: a bounded, counted retry that resumes the run
  instead of stopping while it is admissible, and returns control the
  same way once its cap is reached. The branch and the cap's consuming
  judgment are `scripts/next-action.py`'s to define; the cap's key, its
  member names and its unset-read defaults are
  `references/workflow-schema.md`'s `batch` block's, cited there rather
  than restated here.

## Non-packet gates

None of the gates below carries a `gate_id` at its originating site, so
none appears in `references/batch-policies.yaml` — the split is by
identifier presence, not by whether a worker or the orchestrator raises the
gate. A gate that DOES carry a `gate_id`, even one the orchestrator raises
directly outside of any worker's packet (e.g. the `{phase}.artifact-
overwrite` family), resolves per `references/batch-policies.yaml` instead —
see that file's `create-spec.artifact-overwrite`, `design.artifact-overwrite`
and `create-plan.artifact-overwrite` entries, one source of truth for all
three phases.

| Gate (interactive behavior) | Batch behavior |
|---|---|
| Step 0 git-setup (gitleaks missing → abort) | UNCHANGED — abort with report. Unattended environments must be provisioned up front |
| Step A feature resolution (interactive path takes the task description from the conversation) | Explicit feature-name/path argument wins — resolved to its `em-workflow/{feature}/integration` branch (re-materializing the worktree via `git worktree add` if it was removed). No path argument → always a new feature: batch create-spec from the task-description argument; no task description either → abort with report. Existing branches are never enumerated, and a feature is never guessed from them — resuming requires the explicit feature name. A re-launch that continues a run which ended at a `--once` phase boundary passes the structured result's `feature` value as the path argument (value owned by `references/batch-terminal-line.md`) and does not pass the task description again |
| Review phase diff-size gate (`references/review-phase.md`) | Codex consultation per `references/question-resolution.md`'s unlisted-gate fallback procedure; no decision reached → take the option with the smallest / most reversible side effect and continue. The resolution is recorded in `feature-docs/{feature}/phase-state/batch-audit.yaml` (`references/phase-state.md`'s batch audit record file), from which the run report is assembled |
| Per-command approval fallback used when the PreToolUse hook is inactive (`references/command-execution-protocol.md`, python3 missing) | Same as the diff-size gate above: Codex consultation, falling back to the minimum-side-effect option, recorded in `feature-docs/{feature}/phase-state/batch-audit.yaml` (`references/phase-state.md`'s batch audit record file), from which the run report is assembled. Caches the resolution per literal command string within the run — matching the interactive fallback's per-literal-string cache in `references/command-execution-protocol.md` — so an identical command string is decided once, not re-consulted on every occurrence |
| `implement.failed-task` — Step I.2.c task failure after the parent-side-adoption protocol is exhausted (`references/implement-phase.md` Step I.2.c: retry / route-back-to-planning / abort via AskUserQuestion) | Auto-select **retry** once per task (kept worktree, I.2.a resume guard). A second failure on the SAME task → **abort phase**: the `implement` step's `status` is written to `failed`, and that same write also sets `failed_kind` — defined in `references/workflow-schema.md` — following the abort's classification in `references/implement-phase.md` Step I.2.c: to `decision` unless every task the abort classifies — each task reconciled `failed` and each task that workflow.yaml reports as `status: failed` — has a failure that originates from a journal `failed` event whose reason is `orphaned` or `stale-launched` and none of them carries the write-rejection marker below; exactly that write is committed. The develop skill's automatic resume (`scripts/next-action.py`) may then resume the run below its cap instead of stopping. After such a resume, each failed task whose failure originates from such an event gets its automatic retry once more (`references/implement-phase.md` Step I.2.c). Route-back-to-planning is never taken automatically. A failed task whose `tasks.{T}.notes` begins with the write-rejection marker (`report-name-write-rejected:`) consumes no automatic retry: when no retry remains to dispatch and nothing is in flight, the same abort phase runs, with `failed_kind` valued `decision`, and the stop report carries the target path, the rejection text and the resume condition — complete the final-path correction by re-running develop naming the feature. Every failure without the marker is handled as above. Full detail: `references/implement-phase.md` Step I.2.c |
| `review.auto-fix-conflict` — Phase R4 conflict group (`references/review-phase.md`: one option per sibling + `Apply all` + `Skip this site`, via AskUserQuestion) | Skip the site — abort all group members; conflicting prescriptions are not mechanically resolvable. Full detail: `references/review-phase.md` Phase R4 |
| `review.auto-fix-judgment` — Phase R4 needs-judgment finding (`references/review-phase.md`: parsed alternatives or `Apply as-is` / `Skip`, via AskUserQuestion) | Auto-select **Apply as-is (editor interprets)**, except a finding that Phase R4 forces into needs-judgment, which is skipped. The condition and full detail: `references/review-phase.md` Phase R4 |
| `review.residual-critical-high` — Phase R5 completion gate when `residual_critical_high > 0` (`references/review-phase.md`: another round / rework / explicit acceptance, via AskUserQuestion) | At most one automatic rework per launch. When the launch's rework is used up, the run stops at the Rework-pending stop and the next launch reworks the same feature. When the finding cap or the total cap is reached (Rework cap stop), the review is left `failed` for a human: nothing is filed for those findings and nothing merges. Residual findings are never marked `deferred` in batch. Full detail: `references/review-phase.md` Phase R5 |
| `verify.failed` — verify-phase failure (`skills/develop/SKILL.md` 「verify フェーズ」: rework to implement / rework to review / abort, via AskUserQuestion) | Auto-rework, gated by two independently-evaluated caps on `batch.verify_rework`: a lineage cap (per failed-item-ID recurrence) and a hard cap (round count). At either cap, `verify.status` stays `failed` and the run proceeds to retrospect without stopping. Full detail: `skills/develop/SKILL.md` 「verify フェーズ」 |
| `develop.completion` — Step C completion choice (`skills/develop/SKILL.md` Step C: merge / keep branch / open PR, via AskUserQuestion) | `--pr` given at launch → **open PR** (push + `gh pr create`, no merge); otherwise auto-select **keep branch** — no merge, no push, no PR created. Full detail: `skills/develop/SKILL.md` Step C |

The `{phase}.artifact-overwrite` family (`create-spec.artifact-overwrite`,
`design.artifact-overwrite`, `create-plan.artifact-overwrite`) is NOT a row
in this table — each carries a `gate_id`, so all three phases resolve
through `references/batch-policies.yaml` as one source of truth, even
though the orchestrator (not a worker packet) raises the question in every
case. See that file's entries, not this one.

Any other non-packet `AskUserQuestion` site not listed above, and for which
no phase protocol or `references/batch-policies.yaml` entry already states a
default, follows Codex consultation first, the minimum-side-effect option
when no decision is reached, never a silent stop on the success path. This
fallback NEVER overrides a default that a phase protocol or the policy file
already states for its own gate — the ten rows above (and every
`references/batch-policies.yaml` entry) always win over it. Failure stops
are unchanged per Purpose & activation.

## workflow.yaml `batch` block

```yaml
batch:                       # created by the orchestrator on the first
  review_rework_count: 0     #   --batch run that touches this feature
  review_rework:
    finding_counts: {}
  verify_rework:
    rounds: 0
    failed_id_counts: {}
  infra_resume:
    rounds: 0
    cap: 2
```

Structure and per-key meaning are defined in `references/workflow-schema.md`'s
`batch` block; this file shows the same keys only, not their definition.
Never used to decide whether batch mode is active (that is the `--batch`
flag's job, per-invocation).

## Structured result

A batch turn's final assistant message carries the structured result in
two cases. In the first, the turn reaches one of the terminal states
`references/batch-terminal-line.md` defines. In the second, the turn ends
as a non-terminal turn (stop condition 5's wait turn, the implement
phase's launch turn, or its wake turn). Normal completion, every
terminating stop, a turn that ends at
a `--once` phase boundary, and each non-terminal turn are occasions
on which the matching condition holds, not additional limits on it.
On every one of these occasions the final assistant message is exactly
the stdout of
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH`
and nothing else. `scripts/emit-batch-result.py` is the sole owner of the
result's format and is referenced here rather than restated; the input
values are chosen per `references/batch-terminal-line.md`. The input
document is written with the file-writing tool under `/tmp`, and only its
path is given on the command line; it is never built in a shell.

## Reporting

The final report of a batch run MUST include, beyond the normal completion
report: every auto-approved command string, every assumption recorded during
create-spec/planning, auto-rework rounds consumed (review / verify), any
deferred findings with their stable_ids, every unlisted-gate fallback
resolution (gate / options / choice / Codex consulted or not), every
autonomous fail-closed-route resolution (gate / option chosen / options not
chosen / the discussion's key points / whether Codex was consulted / whether
the Opus escalation ran, with its
reasoning), every review round's `unreviewed_perspectives` and
`partially_reviewed_perspectives`, each partial entry with its reason and its
unreviewed files, every review round whose triage filing was incomplete
(reported as "triage filing incomplete" with that round's unattempted
packages), and the kept integration branch name
with the take-over guidance (batch never merges — the human switches to the
branch in the main working tree and merges locally or pushes + opens a PR).
The external service relays this to the human evaluator — it is the only
confirmation surface batch mode has. See `## Batch quiet output`'s
audit-item source map for where each of these items is persisted.

The deferred-findings item is shown in two groups, apart from each other.
Group (a) is the findings fixed by verify pass: each is given with its
`stable_id`, its verify round (`verify_resolution.verify_round`) and its
criteria IDs (`verify_resolution.criteria_ids`). Group (b) is the findings
still deferred, each given with its `stable_id`. The item carries only those
structured values: `resolution_reason`, `previous_resolution_reason` and
finding text are not transcribed.

Per `references/batch-terminal-line.md`, every item above is carried in
full inside the result's human-facing description value, and the
stop-recovery guidance above is carried in full inside the result's
stop-recovery value, present only when the result reports a stop. A count
alone, or a pointer alone, satisfies neither requirement. No new
aggregated report artifact is written: the audit-item source map above
already binds every required item to an already-persisted location.

## Batch quiet output

**Activation.** Active exactly when the current invocation's arguments
contain `--batch`, per `## Purpose & activation`'s activation rule. The
`batch` block in workflow.yaml never activates it. An interactive launch's
output is unaffected.

**What is suppressed.** Main-context assistant text loses these eight
kinds of output:

- phase start/completion narration
- forwarding of sub-agent reports (implementer / reviewer / each worker)
- per-step interim summaries
- the review phase's Phase R6 report body
- the reconcile results the implement wake turn enumerates
- the verify result-summary body
- design-step progress
- the running presentation of Step A.5's command-approval results

**What suppression does NOT touch.** Suppression targets main-context
assistant text only — file writes and commits, gate resolution, the
auto-rework caps, the counters and workflow.yaml status transitions all
follow the same path as before.

**Non-terminal turns.** A turn that ends without the run reaching any
terminal state `references/batch-terminal-line.md` defines emits, as its
final assistant message, ONLY the output of `scripts/emit-batch-result.py`
for that turn, and nothing else. The stop point is `wait`, `launch` or
`wake`, chosen by the first-match rule of
`references/batch-terminal-line.md`'s `## Result on a non-terminal turn`.
The turns in scope: stop condition 5's wait turn (both forms), the
implement phase's launch turn, and its wake turn. The script owns the
result's format, and `references/batch-terminal-line.md` owns the input
values; neither is restated here. The suppression of such a turn's
narration is unchanged.

A consumer that sees no result at the end of a run reads that absence as
an abnormal outcome.

**Exceptions.**

- A turn that reaches any stop point in the structured-result contract's
  stop-point coverage table keeps its full output — cause, affected
  paths, recovery hints — unsuppressed, in the messages preceding the
  final one.
- Step C's completion processing emits its final report in full in a
  message preceding the final one; the final assistant message is the
  result alone, per `references/batch-terminal-line.md`.
- A `--once` phase-boundary turn emits the result and withholds
  all other narration.

**Audit-item source map.** Every audit item `## Reporting` requires
resolves to a persisted source:

| Audit item | Persisted source |
|---|---|
| Every auto-approved command string | `create-spec.command-approval` gate resolution recorded to `feature-docs/{feature}/phase-state/batch-audit.yaml` `records[]` / `records[].resolution_note`, written by Step A.5's batch branch when it auto-records (`references/phase-state.md`'s batch audit record file) |
| Every assumption recorded during create-spec/planning | `feature-docs/{feature}/phase-state/*.yaml` `answers` / resolution notes |
| Auto-rework rounds consumed (review / verify) | `workflow.yaml`'s `batch` block |
| Any deferred findings with their stable_ids | `feature-docs/{feature}/reviews/roundN.yaml` `resolution` / `stable_id`: the still-deferred group is the findings with resolution `deferred`; the fixed-by-verify-pass group is the latest review round record's findings with `resolution: fixed` and a `verify_resolution` (`stable_id`, `verify_resolution.verify_round`, `verify_resolution.criteria_ids`; `references/review-phase.md` Phase R5) |
| Every unlisted-gate fallback resolution | `feature-docs/{feature}/phase-state/batch-audit.yaml` `records[]` / `records[].resolution_note` (`references/phase-state.md`'s batch audit record file) |
| Every autonomous fail-closed-route resolution | `feature-docs/{feature}/phase-state/batch-audit.yaml` `records[]` / `records[].resolution_note` (`references/phase-state.md`'s batch audit record file) |
| Every review round's `unreviewed_perspectives` and `partially_reviewed_perspectives` | `feature-docs/{feature}/reviews/roundN.yaml` `unreviewed_perspectives` / `partially_reviewed_perspectives` (`references/review-phase.md` Phase R5) |
| Every review round reported as "triage filing incomplete" | `feature-docs/{feature}/reviews/roundN.yaml` `triage_filing.unattempted_packages` / `triage_filing.failed_package` (`references/review-phase.md`'s triage-filing receipt) |
| The kept integration branch name | `workflow.yaml` `parent_branch` plus the feature name |
