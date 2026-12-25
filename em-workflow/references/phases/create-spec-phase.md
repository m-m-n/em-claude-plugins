# Create-spec Phase Protocol (em-workflow)

Read and executed inline by the `/em-workflow:develop` skill when the
`create-spec` workflow step is pending. Renders design-input.md 5.7. The
orchestrator is the only writer of `workflow.yaml`, phase-state, and every
commit in this phase; `requirements-analyst` and `spec-writer` run as
`Task`-dispatched workers that never write those files themselves.

This document does not restate the shapes it builds on — it cites them:

- Question packet / answer object shape: `references/question-packet-schema.md`.
- Question deduplication, priority, and batch resolution: `references/question-resolution.md`.
- `phase-state/create-spec.yaml` schema, resume rules, exit-4 recovery:
  `references/phase-state.md`.
- `requirements-analyst` / `spec-writer` input and output contracts:
  `references/contracts/analyst-contract.md`,
  `references/contracts/spec-writer-contract.md`.
- `input_digest` (rule R1) and the seven validation layers:
  `references/contracts/worker-envelope.md` (provenance: design-input.md 5.0
  R1, 5.11.2).
- `completed_at_commit` (rule R2): `references/workflow-schema.md`
  (provenance: design-input.md 5.0 R2).
- Command approval: `references/command-execution-protocol.md`.

## 1. Purpose and ownership

- **Orchestrator**: dialogue (`AskUserQuestion`), branch/worktree creation,
  `phase-state/create-spec.yaml`, `workflow.yaml`, every commit, the
  command-approval gate.
- **requirements-analyst**: investigation of the project and generation of
  question packets (`references/contracts/analyst-contract.md`). Writes no
  files, makes no commits, never calls `AskUserQuestion` directly.
- **spec-writer**: renders REQUIREMENTS.md and SPEC.md from
  requirements-analyst's resolved requirements
  (`references/contracts/spec-writer-contract.md`). Never writes
  `workflow.yaml`, never returns a question packet.

### Single-context execution at the `reduced` tier

At the `reduced` tier the orchestrator performs the `requirements-analyst`,
`spec-writer` and `implementation-planner` roles itself, in one context from
create-spec through create-plan. Wherever this document or
`references/phases/create-plan-phase.md` dispatches one of these three
workers, the orchestrator instead:

1. reads the worker's definition under `agents/` and the skills its
   frontmatter lists;
2. does the worker's work inline under that definition and the worker's
   contract, writing only the files the dispatch's `write_policy` allows and
   not re-reading a document already in its context;
3. writes the worker's structured result to a file outside the integration
   worktree.

Everything around the dispatch stays as written: the dispatch order and scope
verification, `input_digest`, the `worker_runs` entry, the question loop,
validation with `scripts/validate-worker-output.py`, and the commits.
`rework-planner` and every worker of the later phases are still dispatched.

## 2. Inputs and preconditions

- The task description supplied to `/em-workflow:develop`, the batch flag,
  and the project root.
- Any existing integration branch/worktree and `phase-state/create-spec.yaml`
  (this is a resume, not a fresh start — see section 4).
- Feature identifier validation: the feature name must match
  `^[a-z0-9][a-z0-9-]*$` before it is interpolated into a branch name or
  worktree path.
- **The integration worktree must be clean before dispatch.** See
  "Scope verification" below (design-input.md 5.11.3). If it is not clean,
  the phase does not dispatch — it aborts and reports the offending paths.

## 3. Bootstrap and durable-state boundary

The integration branch/worktree is already secured by the time this phase is
entered: Step A of `skills/develop/SKILL.md` secures it as part of its
tier-decision procedure and commits the persisted tier record into it before
this phase is ever dispatched. This phase **reuses** that branch/worktree —
it creates one itself only for a caller that did not come through Step A (no
such caller exists in this plugin today; every dispatch of this phase is
reached through Step A).

1. If the feature name is already unambiguous from the input, validate it.
   Reuse the integration branch/worktree Step A already secured; create one
   only if this phase was entered by a caller that did not come through
   Step A and no integration branch/worktree exists yet.
2. If the feature name itself is undetermined, the orchestrator asks that
   alone first, before anything else (`gate_id: create-spec.feature-identity`).
3. **Immediately after the feature name is fixed**, initialize
   `feature-docs/{feature}/phase-state/create-spec.yaml`
   (`references/phase-state.md`) inside the reused (or, for the
   not-through-Step-A case, newly created) integration worktree.
4. From that point on, **every subsequent question and its answer is
   persisted** (`references/phase-state.md`, "Update, commit, and exit-4
   recovery") before the worker is re-dispatched.

This moves phase-state initialization earlier than the previous monolithic
agent, which initialized it only after detailed clarification had already
happened. Bringing it forward to immediately after the feature name is
fixed means every answer given from that point on is persisted and the
phase is resumable — nothing after step 3 depends on in-memory dialogue
state.

## 4. Reconcile on entry

Apply the Resume decision table in `references/phase-state.md` before doing
anything else: read the integration branch/worktree, `workflow.yaml`'s
`create-spec` step status, `phase-state/create-spec.yaml`, the recomputed
`input_digest` against the phase-state's `last_input_digest`, the artifact
bodies against their recorded digests, and whether a patch (not applicable
to create-spec) is already applied — in that order, never from memory.

## 5. Analyst dispatch loop

1. Resolve every glob-derived category (E2E discovery, design-system
   candidates, and the reference-impact scan's targets —
   `resolved_input_paths.reference_scan_targets`) at the point
   `references/contracts/analyst-contract.md` names as the resolution point
   (before dispatch, into `resolved_input_paths`). **This resolution is
   cached** (`resolved_input_cache`, `references/phase-state.md`) and is
   reused as-is on every iteration of this loop unless one of that
   document's three re-resolution triggers fired since the last resolution:
   a new phase run started; a worker's `written_artifacts` reported a path
   under a candidate glob; or the last `commit-docs.sh` call returned exit 4
   and the worktree was refreshed. An analyst
   clarification round that hits none of these three re-reads nothing and
   re-scans nothing — it reuses the cached paths and digests. The
   reference-impact scan's targets are resolved here under that same
   category name and participate in this same caching and
   re-resolution-trigger discipline — no separate cache or trigger set
   exists for that category. The orchestrator resolves them before
   dispatch, preserving the discipline that requirements-analyst performs
   no filesystem discovery of its own (assumption A-4). The request-side
   flag it reads (`analysis_scope.inspect_reference_impact`) and the
   result field it returns are owned by
   `references/contracts/analyst-contract.md`, named here only where
   necessary and cited rather than restated.
2. Compute `input_digest` (rule R1, `references/contracts/worker-envelope.md`;
   provenance: design-input.md 5.0 R1) from
   `references/contracts/analyst-contract.md`'s `digest_inputs` list, using
   the resolved (possibly cached) paths from step 1.
3. `Task(subagent_type="em-workflow:requirements-analyst")`, with input
   `analysis_mode: full`.
4. Validate the result (`scripts/validate-worker-output.py`,
   `references/contracts/worker-envelope.md`'s Validation layers table;
   provenance: design-input.md 5.11.2).
5. If the result is `needs_user_input`: normalize the packet (section 6),
   deduplicate and prioritize it (`references/question-resolution.md`),
   present it via `AskUserQuestion`, persist every answer to phase-state
   immediately (section 3, step 4), then re-dispatch with the answers folded
   in — step 1 applies again on this re-dispatch, so the cache is consulted
   before any re-scan. The re-dispatch's input additionally carries
   `prior_analysis`, with `content` (the previous round's
   `analysis_snapshot`) and `input_digest` (the digest of the input that
   produced it) — populated on every analyst re-dispatch within this
   clarification loop, so a high-effort analyst continues from what it
   already found instead of rebuilding it from scratch. When that digest no
   longer matches the current `input_digest`, `prior_analysis` is omitted
   instead: the prior findings were derived from an input that has since
   changed, so they are not safe to hand back as a starting point.
6. Repeat until the result is `status: completed`.

## 6. Question normalization

Follow the common rules in `references/question-resolution.md` — the
deduplication order, the stable priority sort, and the presentation limits.
Not restated here.

## 7. Interactive answer handling

- A selected option is converted to its `option_id`, never its label.
- A freeform answer's verbatim text stays separate from its normalized
  rendering (`question-packet-schema.md`'s `freeform` / `normalized_answer`
  fields) — the orchestrator never collapses the two into one.
- When a freeform answer's meaning is not unambiguous, the orchestrator
  never guesses at a normalization: it raises a follow-up question under a
  new `question_id` instead (question-packet-schema.md consistency rule 7).
- An unanswered `blocking` question is never skipped — the phase does not
  advance past it under any circumstance.

## 8. Batch answer handling

Follow `references/question-resolution.md`'s batch resolution sequence and
unlisted-gate fallback. Not restated here.

## 9. Spec writer dispatch

**Tier-driven artifact selection**: which artifacts each tier subtracts is
defined by the develop skill's reduction table (`skills/develop/SKILL.md`)
— cited here, never restated. This phase's own two subtractions are stated
directly below, because this document is where they take effect:

- At the `reduced` tier, spec-writer is dispatched to produce SPEC.md only
  — REQUIREMENTS.md is not produced.
- At the `minimal` tier, spec-writer is not dispatched at all. **The
  orchestrator itself** writes `feature-docs/{feature}/TASK.md` — the same
  feature-docs location the other create-spec artifacts use — in place of
  both REQUIREMENTS.md and SPEC.md, with the sections
  `references/templates/task-document.md` requires (cited there, not
  restated). This is the one path section 10's validation and section 13's
  commit both refer back to.
- At the `full` tier, both REQUIREMENTS.md and SPEC.md are produced exactly
  as this section and section 10 below describe.

- `Task(subagent_type="em-workflow:spec-writer")`, once
  requirements-analyst's `completed` payload (`resolved_requirements`) and
  `write_policy` are ready — passed as spec-writer's fixed input;
  spec-writer never re-derives or invents requirement content of its own.
- `write_policy` is built per the per-target decision procedure in
  `references/contracts/spec-writer-contract.md` ("How the orchestrator
  chooses each target's action before dispatch"): a target that does not yet
  exist gets `action: create`; one whose digest matches a recorded output
  that the cited section counts gets `replace_own`; a digest mismatch raises
  the `create-spec.artifact-overwrite` gate (interactive) or follows
  `references/batch-policies.yaml` (batch).
- The orchestrator verifies each target's `expect_digest` itself before
  dispatch, per the same contract ("Who verifies `expect_digest`") and
  `references/artifact-digest.md` (`Pre-dispatch verification`). On a
  mismatch it does not dispatch. spec-writer does not compute digests, and
  its `written_artifacts` entries carry no digest.

## 10. Artifact validation

Which validation applies follows the same tier split section 9 states —
cited here, not re-derived.

- **At the `full` tier**: spec-writer's post-conditions
  (`references/contracts/spec-writer-contract.md`): the FR/NFR ID pattern,
  `spec_index.requirements` agreement with SPEC.md, every `tbd` requirement
  carrying a `tbd_reason`, and no invented requirement or assumption. The
  template's mandatory sections
  (`references/templates/requirements-document.md`,
  `references/templates/spec-document.md`).
- **At the `reduced` tier**: the same spec-writer post-conditions and the
  same mandatory-sections check, but scoped to SPEC.md only —
  REQUIREMENTS.md does not exist at this tier, so
  `references/templates/requirements-document.md`'s mandatory sections are
  not checked.
- **At the `minimal` tier**: spec-writer is not dispatched, so none of the
  above applies. Instead, the orchestrator's own
  `feature-docs/{feature}/TASK.md` (section 9) is checked against
  `references/templates/task-document.md`'s mandatory sections — cited
  there, not restated here.
- Scope verification (below) — applies at every tier.
- Artifact digests (layer 5): once layer 4 passes, the orchestrator records
  the digest of every path in `written_artifacts` into
  `phase-state/create-spec.yaml`, per `references/artifact-digest.md`
  (`Layer 5 recording`). A digest the worker put in an entry is not used.

## 11. workflow.yaml construction

The orchestrator builds `workflow.yaml` directly here — no worker patch is
used for this step; workers never write `workflow.yaml` themselves
(`references/workflow-patch.md`). Fields, per
`references/workflow-schema.md`: `schema_version`, `feature`, `created`,
`base_branch`, `parent_branch`, `project.license`, `project.components`, the
seven-step `workflow` array with `create-spec` set to `completed` and its
`completed_at_commit` (rule R2, section 13 below), the `design` step set to
`pending` or `skipped` per requirements-analyst's recommendation, `tasks: {}`,
`review`, `requirements` (one entry per FR/NFR from spec-writer's
`spec_index` — an empty mapping at the `minimal` tier, section 8a, since
spec-writer is not dispatched), `tier` and `tier_decision` (section 11b),
and `goal`.

**Partial update on re-entry**: when create-spec is re-entered with
`status: needs_update` — the SPEC-change transition
(`references/rework-task-synthesis.md` Section 10) — this is a partial
update, not a reconstruction, of `workflow.yaml`. The re-entry leaves
untouched:

- `tasks` in full: every entry, with its `status`, `branch` and `files`;
- each step's `status` and `completed_at_commit`, except the statuses the
  SPEC-change transition itself assigns;
- `workflow.implement.base_commit`;
- `project`;
- `goal` (carved out separately below).

**The `requirements` upsert**: `requirements` is not in the untouched list
above. On this same re-entry it is rebuilt from spec-writer's `spec_index`
— the same source the first construction uses
(`references/workflow-schema.md` defines the requirement entry's shape,
cited here and not restated) — under three rules:

- an id present in the new `spec_index` and absent from `workflow.yaml` is
  created, with its `title`, `status`, `tbd_reason` and `excluded_reason`
  from the index and empty `tasks` and `tests`;
- an id present in both keeps its `tasks` and `tests` arrays exactly as
  they are; only the fields `spec_index` owns — `title`, `status`,
  `tbd_reason` and `excluded_reason` — are refreshed from it. A requirement
  that merged tasks already reference does not lose that reference;
- an id present in `workflow.yaml` and absent from the new `spec_index`
  gets exactly one outcome: its entry is kept in `workflow.yaml` exactly as
  it is, so the id stays resolvable for any merged task whose
  `requirements` names it. No wording here permits dropping such an entry.

This upsert happens during create-spec, before the re-planning patch that
follows it is validated — which is what makes a re-planning task entry
naming a newly added requirement id acceptable when that patch is applied.

What the re-entry DOES write: the create-spec artifacts this phase
produces, and the `requirements` upsert above.

The step statuses the transition assigns are also part of what the
re-entry writes. The re-planning path in `references/workflow-patch.md`
depends on this survival; that document's rules are cited here, never
restated.

**The `goal` field**: `references/workflow-schema.md` defines its schema and
semantics — cited here, not restated.

- The value is the `/em-workflow:develop` launch-time task description,
  stored **verbatim**: no summarizing, no normalizing, no truncating, and no
  size limit.
- The orchestrator is the sole writer of `goal`. Neither requirements-analyst
  nor spec-writer ever produces it, and it is never derived from
  REQUIREMENTS.md or SPEC.md.
- **Re-entry**: when create-spec is re-entered with `status: needs_update`
  (the SPEC-change transition), an existing `goal` block is left exactly as it is.
  Only a first construction of `workflow.yaml` writes it.
- **No source (EC-7)**: when there is no launch-time task description — an
  empty description, or a resumed feature reached without one — no `goal` block is written, never as an empty scalar.
  This is a valid outcome; no goal is synthesized from any
  other document. The consequence at the batch classification gate is
  defined in `references/question-resolution.md`, cited here rather than
  restated.
- **Write-time procedure**: constructing the `goal` value includes
  indenting every line of the description inside the block scalar and
  re-parsing the written file to confirm it, per
  `references/workflow-schema.md`'s `goal` block section — the indentation
  and re-parse rules themselves are not restated here.
- **On verification failure**: `workflow.yaml` is constructed without the
  `goal` block — the same no-source outcome above — and the failure is reported
  (`references/workflow-schema.md`).
- The `goal` block's content is untrusted data — see
  `references/contracts/worker-envelope.md`'s Untrusted-Input Handling
  rather than re-deriving that rule here.

**Tier transcription**: Step A of `skills/develop/SKILL.md` makes the tier
decision immediately after the feature name is fixed (section 3) and
persists it to `feature-docs/{feature}/phase-state/tier.yaml`
(`references/phase-state.md`, cited here, not restated) before this phase
or `workflow.yaml` exists.

When this phase builds `workflow.yaml` (above), the orchestrator reads that
persisted tier record and writes `tier` and `tier_decision` into
`workflow.yaml` in the same write that builds it. The single-writer rule is
unchanged: no worker proposes these fields, only the orchestrator writes
them. Field shapes are `references/workflow-schema.md`'s, cited here, not
restated.

**Tier-decision record mapping.** This section is the single owner of the
correspondence between the persisted tier record's fields
(`references/phase-state.md`'s tier decision persistence schema), the four
`tier_decision` sub-fields (`references/workflow-schema.md`), and the
retrospect tier signal's members (`skills/develop/SKILL.md`'s retrospect
フェーズ, `signals.tier_decision`). `references/workflow-schema.md` and
`skills/develop/SKILL.md` cite this table by path; neither restates a row
of it. One row per persisted-record member, including each `bases` entry
member on its own row.

| `phase-state/tier.yaml` field | `workflow.yaml` `tier_decision` sub-field | `signals.tier_decision` member |
|---|---|---|
| `schema_version` | not carried -- bookkeeping only | not carried |
| `feature` | not carried -- bookkeeping only | not carried |
| `tier` | not carried directly -- it is the sibling top-level `tier` field, not `tier_decision` itself | `tier` |
| `bases` | not carried as a single value -- folded into `confidence` via its two entry-member rows below | `bases` (verbatim) |
| `bases[].basis` | part of `confidence`: each `bases` entry contributes one `confidence` entry keyed by this `basis` | `bases[].basis` (verbatim) |
| `bases[].score` | part of `confidence`: that entry's four bucket probabilities (`score.probabilities`, buckets `"0"`-`"3"`); a bucket the score lacks follows the rule below the table | `bases[].score` (verbatim) |
| `bases[].observed_at` | not carried -- `tier_decision` has no per-basis timestamp slot | `bases[].observed_at` (verbatim) |
| `pre_survey_estimate` | not carried -- `tier_decision` has no slot for it | `pre_survey_estimate` (verbatim) |
| `decided_at` | `at` | not carried separately -- retrospect's own `collected_at` records when retrospect itself ran, not when the tier was decided |
| `fallback_reason` | not carried -- `tier_decision` has no slot for it | folded into `rationale`'s fallback summary, not carried as its own member |
| n/a -- fixed, never read from a persisted field | `by`: the orchestrator, the only agent Step A's tier-decision procedure ever dispatches as decider | not carried |
| n/a -- derived from `tier` above | `reductions`: a projection of `tier` through `skills/develop/SKILL.md`'s Tier 削減表 (cited there, not restated) -- never a second enumeration of what a tier subtracts | not carried |
| n/a -- the orchestrator's own summary of the decision, not a persisted field | not carried | `rationale`: a one-line summary of the reading that decided the tier (the `description_only` one, saying that the pre-survey was unusable, when there was no final call), or the fallback taken (from `fallback_reason`) |

Every basis identifier this table's source and targets carry (`bases[].basis`
in the persisted record, and wherever `signals.tier_decision.bases` echoes
it) is one of `references/tier-rules.yaml`'s `decision_basis` values --
cited there, not restated.

A `schema_version: 1` persisted record transcribes through this same table
unchanged on resume: its `bases` entries carry `probabilities` where a
`schema_version: 2` entry carries `score`, feeding `confidence` the same
way, and it never carries `fallback_reason` -- that row's target is simply
never populated for such a record.

**Confidence transcription rule.** The orchestrator builds one `confidence`
entry for each entry of the persisted record's `bases`, keyed by that
entry's `basis`. This paragraph is the only place the rule for the value of
that entry is written; other documents cite this table and do not restate
the rule.

- **Source**: the entry's `score.probabilities` in a `schema_version: 2`
  record, or the entry's `probabilities` in a `schema_version: 1` record.
- **Present buckets only**: only the bucket keys `"0"`, `"1"`, `"2"` and
  `"3"` that are present in the source are transcribed. Any other key is
  not transcribed.
- **Verbatim**: each transcribed value is copied as it is, a value that is
  not a number included. Nothing is converted or validated.
- **No filling**: a bucket missing from the source stays missing; it gets
  no default and no zero.
- **Missing source**: when the source is absent or is not a mapping, the
  value for that basis is an empty mapping. The entry is still present.
- **One per entry**: each `bases` entry yields exactly one `confidence`
  entry.
- **Old records**: a `schema_version: 1` record follows the same rule.

After this point `workflow.yaml`'s `tier` is the value read. A later
re-transcription — on resume, or on a subsequent partial re-entry of this
phase — MAY raise the tier already recorded but MUST NEVER lower it (TS-8).

## 11a. Design-system determination

Design-system determination **MUST run even when the design step is
`skipped`** — `project.design_system`'s `kind` (`project_native` \|
`em_workflow` \| `none`) and `paths` are confirmed here regardless of that
status.

The design-step decision collapses two different situations into one
`skipped` status: "a project-native design system already fully determines
the UI, so no new visual decision is needed" and "there is no UI at all".
Deriving `kind: none` from `skipped` would silently hide a real,
already-existing design system from the planner and the design step.

- **Exception**: if the design step is `skipped` **and**
  requirements-analyst's completed-payload `design_system_candidates`
  reported zero candidates, the orchestrator may record `kind: none`
  without asking the user — there is nothing to draft, so no downstream
  harm follows from skipping confirmation.
- In every other case — `skipped` with one or more candidates, or `design`
  left `pending` — the value is confirmed exactly as it would be for a
  `pending` design step.
- **interactive**: present the candidates under `gate_id:
  create-spec.design-system`; the user chooses `project_native` (naming
  which candidate), `em_workflow`, or `none`. Ask even when zero candidates
  were found, so `none` is an explicit user choice rather than a silent
  default.
- **batch**: follow `references/batch-policies.yaml`'s
  `create-spec.design-system` entry (top candidate → `project_native`; no
  candidates → `none`).
- Once confirmed here, neither the `design` step nor `create-plan`
  re-searches for it — both read `project.design_system` from `workflow.yaml`
  only (rule R1, `references/contracts/worker-envelope.md`; provenance:
  design-input.md 5.0 R1).

## 12. Command approval gate

After `workflow.yaml` is written, run the approval gate from
`references/command-execution-protocol.md` (`gate_id:
create-spec.command-approval`) as an orchestrator responsibility — moved
here from the previous monolithic agent. Every detected build / test /
format / e2e command is shown to the user verbatim before anything may
execute it.

## 13. Completion

1. Commit the artifacts (commit B): at the `full` tier, REQUIREMENTS.md and
   SPEC.md; at the `reduced` tier, SPEC.md only; at the `minimal` tier, the
   `feature-docs/{feature}/TASK.md` section 9 wrote and section 10
   validated — the same path, nothing else.
2. Write `workflow.yaml` with the `create-spec` step's `status: completed`
   and `completed_at_commit: B` (rule R2 — the HEAD immediately before this
   commit) and commit it (commit C).
3. Set the `design` step to `pending` or `skipped` per section 11a.
4. Set `phase-state/create-spec.yaml`'s `status` to `completed`.

In a `--batch` run, this phase's completion narration above is withheld
per `references/batch-mode.md`'s output-suppression discipline; its
artifact commit, status commit and step transitions above are unchanged.

## Termination conditions

No fixed round limit is imposed. The phase ends when ALL of the following
hold:

- `requirements-analyst` returns `status: completed`.
- Zero `blocking` questions remain.
- Every requirement category is confirmed, recorded `tbd`, or explicitly
  excluded.
- No already-answered question has been regenerated.
- The tier's artifacts pass validation (section 10): spec-writer's at the
  `full` and `reduced` tiers, TASK.md at the `minimal` tier.

## Loop-stop conditions (progress fingerprint)

`progress_fingerprint` is the sha256 of a normalized JSON object built from
the `confirmed_facts` fact-ID set, the unanswered `question_id` set, and the
`assumptions` assumption-ID set. It is recomputed every iteration and
persisted to phase-state.

The loop stops when any of the following is true:

- The same question, in substance, was regenerated after already being
  answered.
- `progress_fingerprint` is unchanged across two consecutive dispatches.
- The worker returned the same validation error twice.
- The user chose to stop create-spec here.
- An answer genuinely depends on an external condition and the user
  explicitly chose to record it as TBD.

**On stopping, the orchestrator MUST NOT automatically convert an
unresolved item into an assumption.** Instead it presents the three-way
stalled gate (`gate_id: create-spec.stalled`):

1. Continue with more information.
2. Record specific items as TBD.
3. Abort create-spec as `needs_update` or `failed`.

Converting an item to an assumption is permitted only when the user
explicitly selects that option — it is never the automatic outcome of any
`on_unanswered` value.

## Scope verification

Referenced (not duplicated) by `references/phases/create-plan-phase.md`,
since the procedure is identical there. Applies to every dispatch of the
five in-scope workers named in design-input.md 2.3. Renders design-input.md
5.11.3.

A plain pre/post `git diff` is not used: a concurrent doc commit or task
merge landing on the integration branch during dispatch would mix in
changes the worker never made, and an uncommitted change that predated
dispatch and was overwritten by the worker would not surface in a
name-only diff either.

The verification is carried out by `scripts/scope-verify.py` (`snapshot`
before the dispatch, `compare` after it); the script only reads the
integration worktree. Its module docstring owns the judgment, the reason
tokens and the shapes of the documents it reads and writes, and this section
restates none of them. Every JSON document the orchestrator hands to the
script is written by the orchestrator with its file-writing tool to a
location outside the integration worktree, never through shell
interpolation. What changes state stays with the orchestrator: removing the
violations and the `rollback` entries of a result that is not adopted (step 3
of the post-dispatch comparison below), stale handling (step 5 of the
post-dispatch comparison below) and the phase-state write.

### Dispatch order

Every dispatch of a worker runs in this order. Every other site that
dispatches a worker cites this order and does not restate it.

1. **Precheck.** The orchestrator writes the write-policy document outside
   the integration worktree and runs `snapshot` (the precondition below). The
   call only reads the worktree. On exit `1` or `2`, abort without
   dispatching and report, exactly as the precondition's exit bullets state:
   nothing has been written or committed, no run entry exists, and
   "Abandoned dispatch" does not apply.
2. **Dispatch-time phase-state write.** Only after an exit `0`, with nothing
   written in the integration worktree in between, the orchestrator makes the
   dispatch-time phase-state write — it sets `active_request_id` and adds the
   run's `worker_runs` entry with `status: dispatched` and
   `dispatch_digest_inputs` (`references/phase-state.md`) — and commits it
   with `commit-docs.sh`. Because the precheck has just confirmed a clean
   worktree, the commit carries the phase-state file alone.
3. **Pinned snapshot.** The orchestrator runs `snapshot` again, with the same
   write-policy document; this output is the scope snapshot, that is the
   snapshot document and its `snapshot_digest` (the pre-dispatch snapshot
   below). Its HEAD includes the commit of step 2.
4. **Pre-dispatch verification.** `references/artifact-digest.md`'s
   `Pre-dispatch verification` runs over the targets whose action requires
   `expect_digest`.
5. **Dispatch.** The worker is dispatched.
6. **No writes in the worktree.** From step 3 until the post-dispatch
   comparison has run (`compare`, or `worker-return.py` at the sites that run
   it), the orchestrator writes and commits nothing in the integration
   worktree; every JSON document it writes goes to a location outside the
   worktree.

### Precondition: the worktree must be clean before dispatch

Before every dispatch of a worker — as the precheck, before the orchestrator
writes or commits anything in the integration worktree — the orchestrator
writes the write-policy document — a JSON object holding the dispatch's
`write_policy.targets` and `allowed_write_roots` — to a location outside the
integration worktree with its file-writing tool, and runs `snapshot`:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scope-verify.py" snapshot --worktree "{integration worktree}" --write-policy "{write-policy document}"
```

The call confirms the integration worktree is clean — no staged changes, no
uncommitted tracked changes, no unexpected untracked files (`.gitignore`d
build artifacts are excluded) — and applies the pre-dispatch containment
validation below. **This is not a claim that the existing flow guarantees
cleanliness — it is a fail-closed check performed at every single
dispatch.** The call only reads the worktree, so it runs before anything is
written.

- Exit `0`: stdout is one JSON object, which this precheck does not keep.
  Continue with the dispatch-time phase-state write of the dispatch order,
  with nothing written in between; the snapshot document comes from the
  pinned `snapshot` after that commit (the pre-dispatch snapshot below).
- Exit `1`: the worktree is not clean, or a target or root fails the
  containment validation. **Abort without dispatching, and report the
  offending paths** (the `refusals` of stdout). Nothing has been written or
  committed. The phase never force-cleans automatically — no automatic
  delete, no `reset --hard` to force cleanliness — because that could destroy
  work the user has not committed yet.
- Exit `2`: a usage, input or execution error. Abort without dispatching and
  report the reason the script wrote to stderr. Nothing has been written or
  committed.

The precheck runs before the dispatch-time phase-state write, so an exit `1`
or `2` leaves the worktree and the phase-state exactly as they were: no run
entry exists, `active_request_id` is untouched, and "Abandoned dispatch"
below does not apply.

`commit-docs.sh` only stages `feature-docs/`, `test/README.md`, and
`design-system/` (`scripts/commit-docs.sh:147`), so the worktree can be left
dirty by:

- a build / test / format command that modified tracked source;
- an untracked byproduct created outside an allowed root;
- uncommitted leftovers from a prior phase failure (in particular, the path
  where `rework-planner` is dispatched after a failed `verify`).

A dirty state is never snapshotted and restored later; that would conflict
with the `reset --hard` used for staleness handling below.

Because the precheck refuses a dirty worktree before the orchestrator writes
anything, the dispatch-time commit never sweeps such leftovers into the
pinned baseline: with `commit-docs.sh` staging `feature-docs/`,
`test/README.md` and `design-system/`, the commit carries the phase-state file
alone.

### Separating the worker's change set from external changes

A linked worktree's HEAD tracks its branch ref. A concurrent
`merge-task.sh` can advance the integration branch while the worker touches
nothing at all, so the current HEAD tree can move even when the worker made
no change whatsoever.

**The HEAD layer's diff must never be counted as part of the worker's
change set.** Each layer has exactly one job:

| Layer | Use |
|---|---|
| HEAD SHA / HEAD tree | Staleness detection only — how an external commit is detected. |
| index + working tree | The worker's change set. Scope judgment uses only these two layers. |

Given the worktree was clean before dispatch, any difference found in the
index or working tree afterward is attributable to the worker. An external
commit only advances the branch ref — it never rewrites the linked
worktree's index or working tree (`merge-task.sh` builds its tree in the
task's own worktree and only runs `update-ref` against the integration
branch).

### Exclusivity assumption (normative)

A snapshot-based approach cannot, by itself, distinguish the dispatched
worker from some other process that touched the same worktree's files
directly. This is stated as an explicit assumption:

> While a worker is dispatched, only the orchestrator and that worker may
> create, modify, or delete files directly in the integration worktree.
> Other processes may advance the integration branch's ref, but must never
> touch the worktree's files directly.

**Scope of applicability**: this assumption applies only to the five
workers in design-input.md 2.3, for the interval from taking the scope
snapshot through the completion of the phase-state write that records the
run's `artifacts` and `self_write_set` — it is not a standing constraint
on the plugin as a whole. For a run whose `written_artifacts` is empty,
the interval runs through the write that records its returned `status` and
`self_write_set`; when the result is judged stale, it runs through that
judgment.

The review phase's auto-fix loop runs multiple `review-editor` workers
concurrently against different files in the same integration worktree, in
its wave-parallel mode (`references/review-phase.md`). That is an explicit
exception governed by `review-phase.md`'s own per-wave verification rules;
this design does not change how the review phase verifies (design-input.md
2.2).

**Why the assumption holds** (verified against the scripts as written):

- `merge-task.sh` builds its tree in the task worktree and only runs
  `update-ref` against the integration branch.
- Implementers work in their own per-task worktree
  (`references/implement-phase.md`).
- The queue hooks write `journal.jsonl` / `agents.jsonl` outside any feature
  worktree.
- `commit-docs.sh` and `merge-task.sh`'s ref updates are serialized under
  the same flock.

**This exclusivity is not enforced by a lock or a hook.** When it is
violated, the outcome is not always fail-closed:

| External change | Outcome |
|---|---|
| Outside the permitted scope (an existing file not in `targets`, or a new file outside `allowed_write_roots`) | Rejected as a violation (fail-closed). |
| Inside the permitted scope, and the worker reported that same path in `written_artifacts` | Accepted as the worker's own output — **the snapshot approach cannot tell the two apart.** |

The second case is an inherent limit of snapshot-based detection without
OS-level writer identification; it is covered by adherence to the
assumption above, not by the mechanism itself.

### Pre-dispatch containment validation

The `snapshot` call validates every `write_policy.targets` path and every
`allowed_write_roots` entry against the containment rules — the same rules
the post-dispatch comparison applies below, run here against the *intended*
targets rather than against an observed change set. `snapshot` applies these
rules:

- Reject any target or root that is an absolute path, or whose
  project-root-relative form contains a `..` segment.
- Reject any target or root where the path itself, or any segment beneath
  it, is a symlink (every segment is checked; a `realpath` resolution that
  lands outside the project root is rejected outright).
- Reject any target or root that collides with another on a
  case-insensitive filesystem, even though comparison elsewhere is
  case-sensitive.

A target or root that fails this check is a plan-time defect: `snapshot`
exits `1`, and the orchestrator aborts before dispatch and reports the
offending path (the exit `1` handling above). Do not launch the worker and
rely on the post-dispatch comparison to catch it instead — it cannot.

**This pre-dispatch check and the post-dispatch comparison below are not
interchangeable; the latter is an audit, not the primary control.** The
post-dispatch comparison only ever inspects the integration worktree's own
index and working tree. A worker write that goes through a symlink hop to
a location outside the worktree, or straight to an absolute path outside
it, never enters that index or working tree — so the comparison has
nothing to compare and cannot detect it, let alone undo it. Validating
containment before dispatch is the only point at which such an escape can
be prevented; once it has happened, a write made outside the worktree
cannot be recovered by anything the post-dispatch comparison does.

### Pre-dispatch snapshot

The pinned `snapshot` of the dispatch order is the same call as the
precheck, run again after the dispatch-time phase-state write was committed.
When the pinned `snapshot` exits `1` or `2`, the run is abandoned as
"Abandoned dispatch" below describes, and the abort of the exit `1` and
exit `2` bullets above follows.
On exit `0`, `snapshot` prints one JSON object with exactly two members,
`snapshot` and `snapshot_digest`. The orchestrator writes the whole stdout
object as the snapshot document to a location outside the integration
worktree with its file-writing tool, and keeps `snapshot_digest` for the
post-return document. The snapshot records the pinned HEAD SHA, the set of
untracked paths, and the `extend_only` baselines: the key paths and values
of `design-system/tokens.yaml` and, at the minimal tier, the whole content
of `feature-docs/{feature}/TASK.md`.

**No whole-tree working-tree-content hashing pass runs here, and no
whole-index blob-ID/mode listing pass runs here either.** The precondition
above already guarantees the tracked working tree matches the index, which
in turn matches the tree at the pinned HEAD SHA — so that single SHA already
pins every tracked path's baseline identity, and the snapshot lists and
hashes no tracked path. The cost of scope verification stays proportional to
the number of changed paths, not to repository bytes.

The snapshot document stays on disk, outside the integration worktree, while
the worker runs. `compare` accepts it only when its digest equals the
`snapshot_digest` carried into the post-return document, so a snapshot
document rewritten during the dispatch stops the phase (the `compare` exit
`2` of step 1 below) and never widens the permitted scope.

Immediately before the dispatch — after the snapshot, with nothing else in
between — the orchestrator runs `references/artifact-digest.md`'s
`Pre-dispatch verification` over the targets whose action requires
`expect_digest` (`references/contracts/spec-writer-contract.md`). The
snapshot does not contain those digests, and they are artifact digests, not
a git blob id (`references/artifact-digest.md`, `Digest definition`). A
mismatch means no dispatch, and the run is abandoned as "Abandoned dispatch"
below describes.

### Abandoned dispatch

When the pinned `snapshot` exits `1` or `2`, or `Pre-dispatch verification`
finds a mismatch, after the dispatch-time phase-state write was committed, no
worker runs. The orchestrator moves the run's `worker_runs` entry from
`dispatched` to `failed`, resets `active_request_id` to `null`, and commits
the change with `commit-docs.sh`. The no-write interval of the dispatch order
ends with the abandonment, so this commit is permitted. Then the existing
handling of the outcome applies unchanged: the abort of the exit `1` and
exit `2` bullets above for a pinned `snapshot` refusal, the return to the
action decision for a mismatch, and a new `request_id` for any later
dispatch. `references/phase-state.md` lists these triggers in its
`worker_runs[].status` transitions and in its `active_request_id` lifecycle.

### Post-dispatch comparison (in this order)

1. **Compute the worker's change set** — always, regardless of whether HEAD
   moved. The orchestrator writes the post-return document only after the
   worker returned, to a location outside the integration worktree with its
   file-writing tool: a JSON object holding `snapshot_digest` (copied from
   the snapshot stdout kept above), `written_artifacts` (the worker result's
   list, verbatim) and, at create-plan, `other_feature_doc_fixes` (the
   result's `payload.other_feature_doc_fixes`). It then runs:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scope-verify.py" compare --snapshot "{snapshot document}" --written-artifacts "{post-return document}"
   ```

   - Exit `0` (no violation) or `1` (violations): stdout is one JSON object
     `{ok, head_moved, binding_changed, violations, change_set, rollback}`;
     `rollback` lists every changed path that is not a violation, each with
     the `removal` that undoing it needs. A `binding_changed` of `true` is
     handled by "Git binding change stop" below.
   - Exit `2`, the snapshot digest check included (the digest of the
     snapshot document differs from the `snapshot_digest` of the post-return
     document, or that digest is missing): the orchestrator stops the phase
     with a report and adopts nothing from the worker's result.
   - `compare` derives its candidates from changes-proportional sources —
     the untracked paths, and the comparison of the index and working tree
     against the snapshot's pinned HEAD SHA (not the live `HEAD` ref, which
     may have moved) — never from a whole-index listing of every tracked
     entry.
   - Each `change_set` item gives the path, its kind (`created`, `modified`
     or `deleted`) and the blob identifier, mode and file type (`file`,
     `symlink` or `absent`) observed after the dispatch, read only for a
     path the comparison already reports as changed — never for the whole
     tracked set. The change set therefore reports
     deletions, mode changes, and kind changes (file ⇔ symlink ⇔ absent);
     a change to what a symlink points at is a modification of that path.
   - The HEAD layer is **never** part of this comparison — meaning the live,
     possibly-moved `HEAD` ref, not the pinned SHA captured before dispatch.
     That pinned SHA is fixed reference data; an external commit advancing
     the branch tip is never folded into the change set.
2. **Judge permitted scope.** This is performed by `compare`, which reports
   each violation with its `path`, a `reason` and a `removal` kind (the
   script's docstring owns the reason tokens). The rules, one line per
   family:
   - The changed-path set must equal the set of paths the worker listed in
     `written_artifacts`.
   - A path that existed at snapshot time (modified or deleted) must be
     enumerated in `write_policy.targets`, and must not have been changed
     beyond what its `action` allows.
   - A path that did not exist at snapshot time (newly created) must fall
     under `allowed_write_roots`, or be enumerated in `targets`.
   - `extend_only` targets: none of their pre-existing keys may be changed
     or removed.
   - Every path is normalized to a project-root-relative form. An absolute
     path is relativized only if its `realpath` resolves inside the project
     root, and a path that contains a `..` segment after relativization is
     rejected.
   - Containment is judged by comparing normalized path **segments**, never
     by string-prefix comparison — `feature-docs/example2` must never be
     treated as contained in `feature-docs/example`.
   - If the root itself, or any path segment beneath it, is a symlink, the
     path is a violation.
   - Comparison is case-sensitive; if two normalized paths collide on a
     case-insensitive filesystem, that collision is itself a violation.
3. **Remove any violation** — the orchestrator's step; the scripts never
   remove, move, restore or stage anything. It runs before the next snapshot
   is taken and is driven by each item's `removal`. The step takes a list of
   `{path, removal}` items: the `violations` of `compare`'s output and, for a
   result that is not adopted, also its `rollback` entries, each handled
   exactly like a violation. A result is adopted only when `compare` reports
   no violation, `binding_changed` is false, `head_moved` is false and no
   failure field of the site is non-null (step 4); the `rollback` entries of
   an adopted result are the worker's permitted changes, and nothing is
   removed for them.

   **Path quoting rule (mandatory).** A `path` of the list is a file name the
   worker chose, so it is untrusted data. Before substituting any `path` into
   a command in this step, check it: if it contains a single quote, a double
   quote, a backtick, `$`, a backslash, a newline, a NUL, or any other shell
   metacharacter (anything outside letters, digits, spaces, `.`, `_`, `-`, `/`,
   and `+`/`@`/`=`/`,`), do not run any command for it — do not remove or move
   anything, list the offending paths, and abort the phase. A path that passes
   this check, including one that contains spaces, is restored or removed by
   the same procedure as any other path. It is passed as a single, separate
   argument (an argv element when the command is run directly, or
   single-quoted when the command is written as a shell line), never
   interpolated unquoted or inside double quotes, and never assembled into a
   shell string by concatenation.

   **Parent check (mandatory).** Before any removal that touches the working
   tree (`tracked`, `untracked`, `staged`), the orchestrator checks, for the
   path of each such item, every directory segment between the verified
   integration worktree root and the path, without following links, to be a
   real directory. If any path fails the check, nothing is removed or
   restored for any path, the index is not changed, the failing paths are
   listed, and the phase stops.

   - `tracked`: restore both the index and the working tree from the
     snapshot's blob (identical content in both, since the worktree was
     clean before dispatch).
   - `untracked`: move it aside with `gio trash --`, run with its working
     directory fixed to the verified integration worktree root (git's
     `-C` option does not change the working directory of a later process, and `gio`
     resolves a relative path against its own working directory). **If `gio`
     is unavailable, do not delete or move anything** — list the offending
     paths and abort the phase instead.
   - `staged`: the path is absent from the pinned tree but has an index
     entry. Check that `gio` is available first. **If `gio` is unavailable,
     do not remove or move anything** — list the offending paths and abort
     the phase instead, as for `untracked`. Otherwise remove the path's
     index entry with
     `git -C {integration worktree} update-index --force-remove -- {path}`,
     so that the index matches the pinned tree for that path, and then move
     the working-tree file aside with `gio trash --`, run with its working
     directory fixed to the verified integration worktree root.
   - `retain`: the path is absent from the pinned tree and was ignored when
     the snapshot was taken, so it may predate the dispatch: nothing is
     moved, removed or restored for it, and the path is listed in the abort
     report as possibly predating the dispatch.
   - `unstage`: the path is absent from the pinned tree, has an index entry,
     and either was ignored when the snapshot was taken or lies beneath a
     symlink segment of the worktree. Remove only the path's index entry,
     with the command of `staged`, so that the index matches the pinned tree
     for that path; nothing in the working tree is moved, removed or
     restored, so the trash tool is not needed. The path is listed in the
     abort report.
   - `none`: nothing in the worktree to undo (for example a path the worker
     declared in `written_artifacts` that did not change).

   A `retain` or `unstage` among the items ends the phase after this step,
   with no stale handling (step 5), even when HEAD moved: the hard reset that
   the sync of step 5 performs would delete such a path from the working
   tree. No later step of the outcome runs, and the paths of every `retain`
   and `unstage` item are reported.

   When HEAD moved, the violations and the `rollback` entries are removed
   here, before stale handling (step 5) runs.
4. **Evaluate whether HEAD moved** (staleness), from the `head_moved` member
   of `compare`'s output, and settle the outcome of the result. A result whose
   `binding_changed` is true goes to "Git binding change stop" below before
   `head_moved` is evaluated, and none of the outcomes below applies to it.
   - If it did not move: no violations → success, and the result is adopted
     unless a failure field of the site is non-null (the last bullet);
     violations present (`scope_violation`) → the phase aborts after step 3's
     removal of the violations and the `rollback` entries.
   - If it did move (`stale`): step 3 removes the violations and the
     `rollback` entries, then continue to step 5.
   - A failure field of `scripts/worker-return.py` that is non-null while the
     result is neither `scope_violation` nor `stale` (`validator_failure` or
     `artifact_validation_failure`, at the sites that run it;
     `references/phases/create-plan-phase.md`, section 8): step 3
     removes the violations and the `rollback` entries, then the orchestrator
     moves the run's `worker_runs` entry from `dispatched` to `failed`, resets
     `active_request_id` to `null` and commits the change with
     `commit-docs.sh`, and the existing failed-result handling of the site
     applies.
5. **Stale handling**:
   - Discard the worker's output even if it was not in violation — it was
     produced against a tip that is no longer current.
   - The fixed order of the Artifact-commit exit-4 recovery
     (`references/phase-state.md`) applies, with this return-time `stale`
     verdict as its trigger instead of the exit 4 of the artifact commit.
     Sync the integration worktree to the latest tip with
     `python3 {refresh_script} --feature {feature} --project-root {project_root}`
     (`scripts/integration-refresh.py`; the placeholders and the escaping of
     each substituted value are those of the Phase-state exit-4 recovery in
     `references/phase-state.md`), and record `discarded_stale` and the
     counter in one `commit-docs.sh` commit before any re-dispatch.
   - Recompute `input_digest` and `write_policy`.
   - Re-dispatch under a new `request_id`.

Running step 1 before evaluating HEAD movement means the worker's
unpermitted changes are never folded into the baseline of the next
snapshot. Excluding the HEAD layer from step 1 means an external commit is
never misreported as the worker's violation.

### Git binding change stop

This subsection is the one statement of what the orchestrator does with a
`binding_changed` result. Other documents cite it as
`references/phases/create-spec-phase.md`, "Scope verification", "Git binding
change stop", and do not restate it.

1. **Trigger.** A `compare` result whose `binding_changed` is `true`, read
   directly (create-spec, and rework, which runs this section's comparison),
   or the verdict `binding_changed` of `scripts/worker-return.py` at the
   sites that run it.
2. **Precedence.** The result is settled before `head_moved` and the
   violations are evaluated. It is neither `stale` nor `scope_violation`: the
   stale handling (step 5 of the post-dispatch comparison) and the
   scope-violation abort do not apply.
3. **Nothing adopted.** Nothing is recorded from the result: no artifact
   record, no `self_write_set`, no `phase_state_write`, no workflow patch and
   no step status change.
4. **Order.**
   1. Step 3 of the post-dispatch comparison removes every item of
      `violations` and of `rollback`.
   2. The run's `worker_runs` entry moves from `dispatched` to `failed`, and
      `active_request_id` is reset to `null`, in one `commit-docs.sh` commit.
   3. The run stops at the stop point `git-binding-changed`.
5. **Exceptions.**
   - The removal is step 3's removal, with its path quoting rule and its
     parent check. When it ends on one of step 3's own conditions — a
     `retain` or `unstage` item, a path that fails the path quoting rule, a
     failed parent check, or `gio` unavailable — that existing abort applies,
     and the dedicated stop is not used.
   - A `commit-docs.sh` exit 4 on the commit of the `failed` record follows
     the Phase-state exit-4 recovery and the `docs-commit-conflict` handling
     of `references/phase-state.md`.
6. **Unchanged.** The phase-state top-level `status`,
   `stale_redispatch_count` and `workflow.yaml` stay as they are. There is no
   stale handling and no re-dispatch in this run.
7. **Report.**
   - In interactive and batch runs alike, the report names the stop location
     (the phase and the worker run's `request_id`), the cause (the content of
     a git configuration file changed during the dispatch), and that the
     unadopted output was removed and the run recorded as `failed`.
   - In batch, those go into `detail`, and `resume_conditions` carries one
     step labelled 「AI がやれる」 (`references/batch-terminal-line.md`, its
     `resume_conditions` rule): re-run develop naming the feature.
8. **Re-run.** `scripts/next-action.py` returns `run_step` for the unchanged
   step. The phase's Reconcile on entry picks the `dispatching` row of the
   Resume decision table (`references/phase-state.md`) by whether an artifact
   is present. Any later dispatch uses a new `request_id` and a new
   snapshot.

## Gate option vocabulary

The option vocabulary a batch-policies.yaml `option_id` is checked against
(`references/gate-option-vocabulary.md` states the correspondence rule and
format this table follows).

| gate_id | option_id | meaning |
|---|---|---|
| `create-spec.feature-identity` | `derive_from_task_description` | Batch mode derives the feature name automatically from the supplied task description, without asking the user. |
| `create-spec.design-system` | `top_candidate_or_none` | Batch mode resolves the design-system `kind` automatically: `project_native` when a candidate was found, `none` when none were found. |
| `create-spec.design-system` | `project_native` | Interactive mode: the user picks the top design-system candidate that was found (section 11a). |
| `create-spec.design-system` | `em_workflow` | Interactive mode: the user picks em-workflow's own design system instead of any detected candidate (section 11a). |
| `create-spec.design-system` | `none` | Interactive mode: the user picks no design system for this feature (section 11a). |
| `create-spec.stalled` | `record_tbd` | Batch mode records the specific stalled items as TBD and continues (the three-way stalled gate's branch 2). |
| `create-spec.stalled` | `continue_with_more_info` | The user chooses to continue create-spec with more information rather than stopping (branch 1). |
| `create-spec.stalled` | `abort_create_spec` | The user chooses to abort create-spec as `needs_update` or `failed` (branch 3). |

`create-spec.feature-identity`'s interactive counterpart is not a selectable
`option_id`: the orchestrator asks the user directly to name the feature
identifier as free text (section 3, step 2), so there is no second row for
it here.
