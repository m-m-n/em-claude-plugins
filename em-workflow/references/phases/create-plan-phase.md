# Create-plan Phase Protocol (em-workflow)

Read and executed inline by the `/em-workflow:develop` skill when the
`create-plan` workflow step is pending. Renders design-input.md 5.8. The
orchestrator is the only writer of `workflow.yaml`, phase-state, and every
commit in this phase; `implementation-planner` runs as a `Task`-dispatched
worker that proposes a workflow patch instead of writing `workflow.yaml`
itself.

This document does not restate the shapes it builds on — it cites them:

- Question packet / answer object shape: `references/question-packet-schema.md`.
- Question deduplication, priority, and batch resolution: `references/question-resolution.md`.
- `phase-state/create-plan.yaml` schema, resume rules, exit-4 recovery:
  `references/phase-state.md`.
- `implementation-planner`'s input and output contract:
  `references/contracts/planner-contract.md`.
- Workflow patch structure and its application rules:
  `references/workflow-patch.md`.
- `input_digest` (rule R1) and the seven validation layers:
  `references/contracts/worker-envelope.md` (provenance: design-input.md 5.0
  R1, 5.11.2).
- `completed_at_commit` (rule R2): `references/workflow-schema.md`
  (provenance: design-input.md 5.0 R2).
- The clean-worktree precondition, the pre-dispatch snapshot and the
  post-dispatch scope comparison: `references/phases/create-spec-phase.md`
  ("Scope verification"), run through `scripts/scope-verify.py` (`snapshot`
  before the dispatch, `compare` after the return) — identical here, so it is
  not repeated in this document. The orchestrator writes the write-policy
  document (the dispatch's `write_policy.targets` and `allowed_write_roots`)
  outside the worktree with its file-writing tool, runs `snapshot` on it
  before the dispatch, writes the result of the pinned `snapshot` as the
  snapshot document outside the worktree the same way, and keeps its
  `snapshot_digest`.
- **Minimal-tier scope-check delta** on top of that shared procedure: at the
  `minimal` tier the write-policy document carries `TASK.md` as its
  `extend_only` target, and the snapshot and `compare` apply
  `references/contracts/planner-contract.md`'s minimal-tier `TASK.md` append
  rule; the orchestrator compares nothing itself.

## 1. Purpose and ownership

- **implementation-planner**: analyzes SPEC.md / REQUIREMENTS.md / DESIGN.md
  and produces IMPLEMENTATION.md, VERIFICATION.md, THREAT-MODEL.md,
  per-task plans, and a proposed workflow patch (`tasks_patch` /
  `requirements_patch` / `step_patches` / `preserve`). Writes no
  `workflow.yaml` field directly. The THREAT-MODEL.md pass runs at every
  tier.
- **Orchestrator**: the question loop, patch validation and application,
  `workflow.yaml`, and every commit.

At the `reduced` tier the orchestrator performs the planner role itself:
`references/phases/create-spec-phase.md`, "Single-context execution at the
`reduced` tier".

## 2. Preconditions

- The `create-spec` step is `completed`.
- The `design` step is `completed` or `skipped`.
- REQUIREMENTS.md and SPEC.md exist; DESIGN.md is additionally required when
  `design` is `completed`. **Tier-aware** (section 2a; which artifacts each
  tier subtracts is the develop skill's reduction table,
  `skills/develop/SKILL.md`, cited here, never restated): at the `reduced`
  tier REQUIREMENTS.md may be absent. At the `minimal` tier SPEC.md may be
  absent too, with the task document (`feature-docs/{feature}/TASK.md`,
  `references/templates/task-document.md`) named as the planner's input in
  its place.
- `workflow.yaml`'s `requirements` agree with SPEC.md's FR/NFR set. At the
  `minimal` tier, with SPEC.md absent, an empty `requirements` map
  (`requirements: {}`) is a legitimate state, not a mismatch (TS-6).
- **The integration worktree must be clean before dispatch** — see
  `references/phases/create-spec-phase.md` ("Scope verification",
  design-input.md 5.11.3). Not clean → abort without dispatching, and
  report the offending paths. On a `--batch` resume the adoption of section 3
  ("Adoption of an interrupted planner's plan") runs before this check, and
  the check then applies as written.
- **`project.design_system`'s cross-product check must pass**
  (design-input.md 5.4.5): the combination of `kind` and whether
  `design-system/tokens.yaml` / `tokens.html` actually exist on disk must be
  one of the design's permitted combinations, not one of its two
  inconsistent cases. **These two cases are not the same branch** — each
  routes to a different outcome, and only one of them opens a gate:

  - **`kind: none` with either token file actually present**: the planner
    is **not** dispatched. Instead the orchestrator runs the
    reclassification gate (design-input.md 5.4.5, `gate_id:
    design-system.reclassify`): re-detect design-system candidates via
    `requirements-analyst` with `analysis_mode: design_system_detection`,
    resolve `kind` and `paths` again (interactive: ask the user; batch:
    `references/batch-policies.yaml`'s `design-system.reclassify` entry),
    and commit the updated `project.design_system` to `workflow.yaml`,
    **without changing the `create-plan` step's status** — after that
    commit lands, the orchestrator restarts from these preconditions,
    re-reading `workflow.yaml` and re-checking the cross-product table
    before deciding whether to dispatch the planner.
  - **`kind: em_workflow` with `design-system/tokens.yaml` absent and
    `tokens.html` present**: the planner is **not** dispatched, and the
    reclassification gate above is **not** run for this case — recomputing
    `kind` from candidates cannot restore a missing source file, so
    settling `kind` again through that gate would leave `tokens.yaml`
    still absent and re-enter this exact same inconsistency the next time
    the cross-product table is checked, never terminating. Instead the
    orchestrator **aborts create-plan dispatch outright**: it reports the
    offending paths (`design-system/tokens.yaml` missing,
    `design-system/tokens.html` present) and waits for the user to either
    delete the stale `tokens.html` or restore `tokens.yaml` before
    re-entering this phase.

## 2a. The single-task shape at the most-reducing tier

Which artifacts the `minimal` tier subtracts is defined by the develop
skill's reduction table (`skills/develop/SKILL.md`) — cited here, never
restated. Subtracting the task split is not subtracting the task record:
`implementation-planner` still registers exactly one task entry, whose
`plan` names the task document. The stored `tasks.{T}.plan` value is
relative to `feature-docs/{feature}`: `TASK.md` at the `minimal` tier,
`tasks/taskNNNN.md` otherwise. The implement phase resolves it to the
absolute path of the integration worktree's `feature-docs/{feature}/`
joined with the segments that `path_segments` of
`scripts/validate-worker-output.py` returns for that value, behind the
Plan-path check of `references/implement-phase.md` (cited, not restated
here).
This registered `tasks.{T}.plan` value is authoritative for every
downstream consumer: the implement phase resolves the plan document to
read from `tasks.{T}.plan` in `workflow.yaml`, not from a fixed
`tasks/{T}.md` convention, so at the `minimal` tier the path it reads is
this `TASK.md` path.
Because `TASK.md` carries only `## Change` and `## Expected Result`
(`references/templates/task-document.md`), the task-plan checks that
`validate-worker-output.py` applies to a task entry's `plan` document
(`### Files to Modify` reconciliation, `## Acceptance Criteria
(MANDATORY)` presence) do not apply when the plan value's final path
segment equals the task document's file name, `TASK.md` —
`validate-worker-output.py`'s own branch is expressed on that same
criterion, not the full path, so this decision uses only data this
document already fixes rather than a tier value passed into the script.
Those checks are scoped to per-task plan documents produced at tiers where
the task split is not subtracted.

That entry carries every mandatory field a task entry carries at any tier,
including its `complexity` value, and its `requirements` list may be
empty — the entry still carries execution `status` and `branch`, and task
completion is still defined by the merge into the integration branch, not
by the absence of a task split.

A planning result that registers no task entry is admitted only when the same
result declares at least one fix through the Other-feature documents route of
`references/contracts/planner-contract.md`; otherwise the validator reports
it with the code `tasks_patch.entries`. The exception applies at every tier
and, at the `minimal` tier, overrides the single-task rule above. When such a
result is admitted, `workflow.yaml` records an empty `tasks` mapping and
create-plan completes as usual. The implement entry of such a plan is the
`no_tasks` route that `references/implement-phase.md`, Step I.0, lists for it.

## 3. Reconcile on entry

Apply the Resume decision table in `references/phase-state.md`: integration
branch/worktree, `workflow.yaml`'s `create-plan` step status,
`phase-state/create-plan.yaml`, the recomputed `input_digest` against the
phase-state's `last_input_digest`, the artifact bodies against their
recorded digests, and whether the proposed patch is already applied — in
that order, never from memory.

**Adoption of an interrupted planner's plan.** This adoption applies only to a
`--batch` resume where `phase-state/create-plan.yaml` exists. Interactive
execution performs no adoption and keeps its handling. The Legacy feature
compatibility case, where that file does not exist, and the correction
dispatches of section 13 do not change.

It is the first step of the phase that can act: it runs before the clean check
of section 2, before the commit of section 2's reclassification gate, before
the `in_progress` reset of section 3, before the action choice of section 4 and
before the Precheck of the Dispatch order.

Call the decision script, where `{adoption_script}` is
`${CLAUDE_PLUGIN_ROOT}/scripts/plan-adoption.py`:

```bash
python3 {adoption_script} --worktree {integration worktree} --feature {feature}
```

Each substituted value is escaped for the shell as one whole argument, and no
placeholder is left on the line that runs. In the JSON object the script
prints, `recognized` lists the files that may be adopted, each with `path`,
`sha256` and the `request_id` of its interrupted run. `blocking` lists the paths
of the uncommitted changes and untracked files that prevent the adoption. The
script is read-only and owns the conditions of recognition; they are not
restated here.

The outcome decides what follows:

- On an exit code other than 0, adopt nothing and continue the existing
  processing, which is the clean check of section 2 and then the
  create-plan.artifact-overwrite decision.
- When `blocking` is not empty, adopt nothing, commit nothing, abort without
  dispatching and report the paths.
- When both `recognized` and `blocking` are empty, write nothing and continue
  the existing processing.
- A tracked file that was not recognized keeps the
  create-plan.artifact-overwrite decision, file by file, also when other files
  are adopted.

When `recognized` is not empty, record the adoption. The records are one
`artifact` record for each recognized file, holding the returned `path` and
`sha256`, with `produced_by` set to the returned `request_id`, and one
`worker_run` record for each interrupted run that is still `dispatched`, which
restates the stored entry in full and changes only `status`, to `failed`. The
orchestrator writes them as one document with its file-writing tool outside the
integration worktree and stores it with one `phase-state.py upsert-many` call.
Then set `active_request_id` to null when it points at the interrupted run. No
`self_write_set` is written for that run. The meaning of these records is in
`references/phase-state.md`.

On a `protocol_error` or an exit other than 0 from that call, do not commit,
stop the phase and report.

Then make one `commit-docs.sh` commit, with the expected base tip that a
phase-state write requires. The commit holds the recognized untracked files,
the `artifacts` records, the status change to `failed` and the
`active_request_id` change. On exit 4, follow the Phase-state exit-4 recovery
of `references/phase-state.md`.

After the commit, apply the Resume decision table and the Dispatch order as
`references/phases/create-spec-phase.md` gives them, and dispatch the planner
with a new `request_id`. The action of each target still comes from
`references/contracts/spec-writer-contract.md`, "How the orchestrator chooses
each target's action before dispatch".

No returned path is put on a command line by these steps. Where a path must be,
the quoting rule of `references/artifact-digest.md` applies.

**Resume after the planner's self-writes.** The orchestrator compares the
recomputed `input_digest` with `last_input_digest` through the
`substitute_only` operation of `scripts/self-write-digest.py`, given the
persisted `dispatch_digest_inputs` and `self_write_set` of the `worker_runs`
entry that `references/phase-state.md` selects (that document states the
selection, and the case where nothing is substituted). The same operation,
`substitute_only`, with the same persisted fields, serves the rule 1 check of
a pending patch on resume (`references/workflow-patch.md`, application
rule 1). The rule is the one in `references/contracts/worker-envelope.md`,
Rule R1, "Recomputation and comparison timing"; it is cited here, not
restated. The comparison of the artifact bodies with their recorded digests
still runs as the Resume decision table orders it.

**Interrupted `in_progress` on entry.** Since Step B's create-plan
exemption (`skills/develop/SKILL.md`), develop no longer writes
`in_progress` to the `create-plan` step; finding it `in_progress` on entry
can therefore only happen for a `workflow.yaml` written before that
exemption existed (legacy). Resolve the status before any dispatch
decision and before branching on whether `phase-state/create-plan.yaml`
is present, based on whether the proposed patch has already been applied:

- **Patch not applied**: reset the step to `pending`, and commit that reset
  with `commit-docs.sh`. This reset only reconciles status so that
  `replace_all`'s permission conditions are met; it is not itself a
  dispatch decision.
- **Patch already applied**: perform no reset.

With the status resolved, branch on `phase-state/create-plan.yaml`. When it
is absent for such a `workflow.yaml`, this is the Legacy feature
compatibility case `references/phase-state.md` owns, and its write-policy
handling (asking about overwrite interactively; `preserve_and_reuse` in
batch) applies as written there — not restated here; the status reset above
still applies regardless of that write-policy outcome. Otherwise, what
happens next — applying the pending patch, re-dispatching the planner, or
re-presenting an unanswered question — is decided by
`references/phase-state.md`'s Resume decision table and this document's
completion section (section 11, below). If that decision is to dispatch the
planner, the reset (when applicable) MUST be committed before the planner
is dispatched. For the already-applied-patch branch, only the transition to
`completed` is carried out, per section 11 below and `references/phase-state.md`'s
Resume decision table row for an already-applied patch (`applying_patch`,
applied).

## 4. Planner dispatch

`Task(subagent_type="em-workflow:implementation-planner")`, with:

- `input_digest` (rule R1, `references/contracts/worker-envelope.md`;
  provenance: design-input.md 5.0 R1), computed from
  `references/contracts/planner-contract.md`'s `digest_inputs` and
  `value_inputs`.
- A `workflow.yaml` snapshot.
- The source documents: SPEC.md, REQUIREMENTS.md, and DESIGN.md when
  present — the task document (`feature-docs/{feature}/TASK.md`) in their
  place at the `minimal` tier (section 2a).
- Prior answers already recorded in `phase-state/create-plan.yaml`.
- `write_policy` for the artifacts it may write: the targets that
  `references/contracts/planner-contract.md`, "Additional input:
  `planning_inputs`", lists — IMPLEMENTATION.md, VERIFICATION.md and
  THREAT-MODEL.md, each existing task plan under `tasks/` — with `tasks/` in
  `allowed_write_roots` and, at the `minimal` tier, the TASK.md `extend_only`
  target (`references/contracts/planner-contract.md`'s minimal-tier `TASK.md`
  append rule). On re-planning after a spec-change transition or a tier
  upgrade, each existing task plan is therefore a target, so a task plan that
  rework-planner rewrote is covered by the rule cited below.
- The registry paths it must consult:
  `references/impl-skills.yaml`, `references/review-rules.yaml`,
  `references/license-compat.md`, `references/workflow-schema.md`,
  `references/templates/task-plan.md`,
  `references/templates/threat-model.md` (passed as
  `planning_inputs.threat_model_template`).
- The `plugin_versioning` value, resolved by the orchestrator per
  `references/contracts/planner-contract.md`'s "### plugin_versioning
  (dispatch-resolved value)" subsection, which owns its shape and resolution
  rules (not restated here). The orchestrator resolves it at every
  `implementation-planner` dispatch — the first dispatch and every
  re-dispatch that carries answers — from the integration worktree's current
  state, passes it in `planning_inputs` (as
  `planning_inputs.plugin_versioning`), and includes it in the
  `input_digest`'s `value_inputs` under the key `plugin_versioning`. When it
  recomputes `input_digest` on the planner's return, it re-resolves the value
  from the worktree's current state the same way, so a change in exemption
  state or plugin layout during the dispatch window makes the result stale.

The order of the precheck `snapshot`, the dispatch-time phase-state write,
the pinned `snapshot`, `Pre-dispatch verification` and the `Task` call, the
interval in which nothing is written or committed in the integration
worktree, and the handling of a dispatch abandoned after the dispatch-time
commit are those of `references/phases/create-spec-phase.md` ("Scope
verification", "Dispatch order" and "Abandoned dispatch"), cited here and not
restated.

Before the `Task` dispatch, the orchestrator verifies the planner's
`write_policy.targets` per `references/artifact-digest.md`
(`Pre-dispatch verification`).

The orchestrator chooses the action of each `write_policy.targets` entry by
the rule of `references/contracts/spec-writer-contract.md`, "How the
orchestrator chooses each target's action before dispatch".

The planner run's `worker_runs` entry in `phase-state/create-plan.yaml`
carries `dispatch_digest_inputs`, the per-path `digest_inputs` map of the
dispatch's digest_source, written with the entry when it is created
(`references/phase-state.md` defines the field and when it is written).

**Other-feature document grant.** When the planner returns the stage-1
request result that `references/contracts/planner-contract.md`
(`## Other-feature documents`) defines and the result validates, the
orchestrator checks each requested path against the scope rule of that
section and confirms that the path exists as a regular file in the
integration worktree. A path that fails either check is not granted. For each
path that passes, the orchestrator adds one `amend_other_feature` target to
the `write_policy`, with `expect_digest` set to the digest the orchestrator
computes for the path now. The orchestrator verifies that target before the
dispatch per `references/artifact-digest.md` (`Pre-dispatch verification`).
It then re-dispatches the planner once, under a new `request_id`, with the
same planning inputs. That dispatch's `digest_inputs` include each granted
path, and the `worker_runs` entry's `dispatch_digest_inputs` records them. A
request result that fails validation, or none of whose paths passes both
checks, is handled like any failed planner result, and nothing is granted. A
grant lives only in the `write_policy` of the dispatch it was added to and is
not persisted, so an interrupted stage 2 resumes by running stage 1 again.
The grant asks no question and adds no gate.

## 5. Question loop

Blocking questions raised by the planner fall into these categories: TBD
resolution, license conflict, an existing file the plan would touch, and
unresolved DESIGN.md open items. Only `blocking: true` questions gate
progress (`references/question-packet-schema.md`).

## 6. Packet normalization and Ask

Follow the same common rules as create-spec —
`references/question-resolution.md`'s deduplication order, priority sort,
and presentation limits. Not restated here.

## 7. Planner completion output

On `status: completed`, the planner's payload carries: the written
artifacts (IMPLEMENTATION.md, VERIFICATION.md, THREAT-MODEL.md,
`tasks/*.md`, and TASK.md at the `minimal` tier when appended), the task
index, and the proposed workflow patch — `tasks_patch`,
`requirements_patch`, `step_patches`, and `preserve`
(`references/workflow-patch.md`).

The planner's completed output also covers the other-feature route of
`references/contracts/planner-contract.md` (`## Other-feature documents`):
the stage-1 request result, whose payload holds `other_feature_doc_requests`,
and the stage-2 `payload.other_feature_doc_fixes`. That section owns both
shapes, and this document does not restate them.

## 8. Validation

The seven validation layers, defined in full in
`references/contracts/worker-envelope.md` (provenance: design-input.md
5.11.2) — not restated in full here, but the split between them matters for
section 9 below: `scripts/validate-worker-output.py` implements layers 1 (syntax), 2
(structure), 3 (revision) and 6 (cross-artifact) — the script's own
docstring states this. Layer 4 (scope verification, `scripts/scope-verify.py`)
and layer 5's `Calculation` run in scripts too, both reached through the one
`scripts/worker-return.py` call below. Violation removal, the phase-state
write and layer 7 (state-machine postconditions) are **deliberately not
implemented in any script**; they are the orchestrator's own responsibility
(Bash), run outside the scripts. A check belonging to a layer neither side
implements does not happen at all.

Once layer 4 has passed, layer 5 records the digests of the written artifacts
per `references/artifact-digest.md` (`Layer 5 recording`), into
`phase-state/create-plan.yaml`: its `Calculation` runs inside
`scripts/worker-return.py`, and the orchestrator stores the records that call
returns.

The return-time order on the planner's result is one `scripts/worker-return.py`
call. The orchestrator computes the current digest_source from current state
exactly as at dispatch, then writes the post-return document and the
`worker-return.py` input document outside the worktree with its file-writing
tool. The post-return document is written only after the planner has
returned, and holds the `snapshot_digest` kept from the snapshot, the
result's `written_artifacts` copied verbatim and the result's
`payload.other_feature_doc_fixes`. The input document's `validator_args` hold
section 9's canonical invocation of `scripts/validate-worker-output.py` except
`--digest-source`, which the script supplies from the substituted
digest_source, so that application rule 1 compares the substituted
digest_source with the dispatch-time `input_digest`. The orchestrator then
runs `scripts/worker-return.py`, which applies
`references/contracts/worker-envelope.md`, Rule R1, "Recomputation and
comparison timing" in order, the return-time recheck included; a recheck
mismatch, or a recheck that cannot run, gives the verdict `stale`.

The orchestrator acts on the verdict of that call and on its two failure
fields, `validator_failure` and `artifact_validation_failure`, and adopts no
result unless the verdict is `ok` and both failure fields are null.

- `ok` with both failure fields null: the orchestrator writes the
  `phase_state_write` records, in order, as the `records` member of one
  document outside the worktree with its file-writing tool, and stores them
  with one `phase-state.py upsert-many` call, as the same phase-state write
  that records layer 5 (`Layer 5 recording`, `references/artifact-digest.md`)
  and `self_write_set`. A `protocol_error` result, or an exit other than 0, is
  handled by the "Failed recording write" rule of `references/phase-state.md`.
- `stale`: the orchestrator removes any returned violations and the
  `rollback` entries, each by its `removal` value, then runs the stale
  handling of `references/phases/create-spec-phase.md` ("Scope verification").
- `scope_violation`: the orchestrator removes the returned violations and the
  `rollback` entries, each by its `removal` value, then aborts the phase.
- `validator_failure` or `artifact_validation_failure`, when not null: the
  orchestrator removes the returned violations and the `rollback` entries,
  each by its `removal` value, moves the run's `worker_runs` entry to
  `failed`, resets `active_request_id` to `null` and commits the change with
  `commit-docs.sh`; the result is then handled like any failed planner
  result, and nothing is recorded.
- `binding_changed`: the orchestrator adopts nothing: it writes no
  `phase_state_write` upsert, records no layer 5 result, applies no patch and
  changes no step status. It follows `references/phases/create-spec-phase.md`,
  "Scope verification", "Git binding change stop", which covers the removal of
  the returned violations and `rollback` entries, the `failed` and `null`
  recording in one `commit-docs.sh` commit, and the stop. A `commit-docs.sh`
  exit 4 follows the existing exit-4 recovery, as the "Git binding change
  stop" subsection states.
- The removal of the `stale`, `scope_violation` and failure-field outcomes,
  and of the `binding_changed` outcome, is the one removal step of
  `references/phases/create-spec-phase.md` ("Scope verification"). A `retain`
  or `unstage` among its items ends the phase after that step, with no stale
  handling. For a `binding_changed` result, a `retain` or `unstage` item ends
  the phase with the existing abort, which takes precedence over the dedicated
  stop.
- Script exit 2: the orchestrator stops the phase and reports; it adopts
  nothing.

**Other-feature document fixes.** In scope verification (layer 4), every
observed `modified` path that is an `amend_other_feature` target of the
dispatch must be listed in `written_artifacts` and declared in
`other_feature_doc_fixes`; otherwise the result fails scope verification.
`compare` checks this from the post-return document, which carries the
declared fixes. The recording phase-state write appends one
`other_feature_doc_fixes` entry per declared fix (`path`, `change`, `reason`,
and `produced_by` set to the run's `request_id`): the fixes are
`other_feature_doc_fix` records of `phase_state_write`, stored by the one
`upsert-many` call. That is the same write that records layer 5 and
`self_write_set`; `references/phase-state.md` defines the record.

## 9. Planning invariants — the validator-implemented subset, and human review for the rest

Of the invariants a planning result could in principle be checked against,
`scripts/validate-worker-output.py` mechanically implements only the
following. This list is restricted to what the script actually does, not
to every invariant that would be desirable:

- Every task plan has a non-empty Acceptance Criteria section.
- A task's `files` and its task plan's Files section agree as a union.
- `skills` / `domains` / `complexity` match their registered vocabularies —
  **only when `--registries` is supplied**; the check silently does not run
  if it is omitted, it does not fail.
- A task's declared `requirements` already exist in `workflow.yaml` —
  **only when `--workflow` is supplied**; likewise silently skipped, not
  failed, when omitted.
- Shared contracts between parallel tasks are documented in
  IMPLEMENTATION.md, checked as: whenever more than one task declares the
  same file in `files`, IMPLEMENTATION.md must contain a `## Shared
  Components` section. This is a deliberate approximation of "a shared
  contract exists where one is needed" (same-file overlap is neither
  necessary nor sufficient for that), not a defect to fix in this task.
- Scenario-ID form of the documents a `completed` `implementation-planner`
  result newly writes — **only when `--feature-dir` is supplied**; silently
  skipped, not failed, when omitted: the feature directory's VERIFICATION.md
  and every task plan named by `tasks_patch.entries[].plan` (except a plan
  whose final path segment is `TASK.md`) contain no hyphen-less scenario ID
  outside fenced code blocks and HTML comments. A violation is reported with
  the error code `scenario-id-form`. The check runs for the `completed`
  status only, and `rework-planner` output is not checked. The authoring rule
  is owned by `skills/plan-writing/SKILL.md` (its scenario ID rule) and is
  not restated here. For the feature directory's VERIFICATION.md only, the
  same check also reports every ID cell of its scenario table whose whole
  content is not exactly one ID in the TS-n form, under the same code
  `scenario-id-form`; the error names the cell's string. The ID cell is the
  one that scenario ID rule defines; this bullet cites it and does not
  restate it. Task plans get no cell check.
- No new report-artifact name in the `files` of `tasks_patch.entries`: a name
  that `skills/plan-writing/SKILL.md`'s `## Report Artifact Names` matches, and
  that is not a regular file at the base commit, is reported with the error code
  `report-name-new-file`. Under `--dry-run-apply` the check also covers the
  `files` of carried tasks that are not `merged`. It needs `--target-repo` and
  `--base-commit` only when such a name is present.
- A patch carrying `tasks_patch.path_corrections` meets the conditions of
  `references/workflow-patch.md`'s `## Final-path correction`, checked under
  `--dry-run-apply` with `--journal` (the feature's `journal.jsonl`) added to
  the invocation below; each condition is reported under its own code, from
  `path-correction-in-flight` to `path-correction-content`. Two limits outside
  those conditions are reported under their own codes:
  `path-correction-requirements` for `requirements_patch` and
  `path-correction-entries` for the items of `tasks_patch.entries`.
- No feature-docs path in the `files` of a `tasks_patch.entries` item of a
  `replace_planning` patch: each one is reported with the error code
  `plan-task-feature-docs`. The rule is owned by `skills/plan-writing/SKILL.md`
  (`## Feature-docs Files`) and is not restated here.
- The other-feature document route: a violation of
  `references/contracts/planner-contract.md`'s `## Other-feature documents` is
  reported with `other-feature-doc-scope`, `other-feature-doc-request` or
  `other-feature-doc-fix`, the codes that section assigns.
- The Files path set of another feature's task plan: each fix that names such
  a plan is checked by reading the plan at `--base-commit` of `--target-repo`
  and in `--target-repo`, and a difference between the two Files path sets is
  reported with `other-feature-doc-fix`; a missing or unusable value is
  reported under that code instead of exiting 2. The rule is owned by
  `references/contracts/planner-contract.md`'s `## Other-feature documents`
  and is not restated here.
- A planning result with no task entry: admitted only together with a declared
  fix, and reported with `tasks_patch.entries` otherwise, as section
  `## 2a. The single-task shape at the most-reducing tier` states.
- A patch carrying `tasks_patch.feature_docs_removals` meets the conditions of
  `references/workflow-patch.md`'s `## Feature-docs correction`, checked under
  `--dry-run-apply` with `--journal` (the feature's `journal.jsonl`) added to
  the invocation below.

The following are named as planning invariants but are **not implemented
by the script** — they remain human review only, with no automated gate
blocking on them:

- Task/test mapping references resolve consistently outside the rework
  path (the script's rework-index coverage check exists, but it applies
  only to `rework-planner` output, not to a fresh `implementation-planner`
  patch).
- No `excluded` or `tbd` requirement has a task assigned to it.
- When `design` is `completed`, each screen that has a mockup has in
  VERIFICATION.md either a comparison item or a human check line with its
  reason in the manual section (`skills/plan-writing/SKILL.md`,
  `## Mockup Comparison Rules`).
- Every TM-n of a `threats-identified` model is reflected per the
  plan-writing reflection rules.

**Canonical validator invocation** for an `implementation-planner` result,
covering every invariant above that the script can check:

```
python3 scripts/validate-worker-output.py \
    --kind worker-result \
    --worker implementation-planner \
    --input {worker-output.json} \
    --input-envelope {dispatch-input.json} \
    --workflow {workflow.yaml} \
    --registries {references-dir} \
    --feature-dir {feature-docs/{feature}} \
    --phase-state {phase-state/create-plan.yaml} \
    --digest-source {digest-source.json} \
    --target-repo {integration worktree} \
    --base-commit {integration tip} \
    --dry-run-apply
```

The `--digest-source` file holds the substituted digest_source that
`scripts/self-write-digest.py` returned (section 8), never the unsubstituted
digest_source recomputed from current state.

`--target-repo` is the integration worktree. The orchestrator resolves
`--base-commit`, the full commit ID of the tip of the integration branch
(`em-workflow/{feature}/integration`), just before it validates, never from an
earlier capture. The two values are read only when a patch holds a name that
`## Report Artifact Names` of `skills/plan-writing/SKILL.md` matches or a
result declares a fix of another feature's task plan. A patch with such a name
and either value missing or unresolvable exits 2 and does not pass; a declared
fix of such a plan with either value missing or unresolvable is reported under
`other-feature-doc-fix` and does not exit 2.

`--input-envelope` is mandatory for `--kind worker-result` — the script
exits 2 without it. `--workflow`, `--registries`, `--feature-dir` and
`--phase-state` are optional in the script's own argument parser, but each
one that is omitted here silently narrows validation rather than failing loudly:
dropping `--workflow` skips the requirement-existence check, dropping
`--registries` skips the vocabulary check, dropping `--feature-dir` skips
the Acceptance-Criteria, files-union, Shared-Components and scenario-ID form
checks together (all four are read from the task plan, IMPLEMENTATION.md and
VERIFICATION.md files under `--feature-dir`), and dropping `--phase-state` skips the
duplicate-patch-identifier idempotency check. Running anything less than the
invocation above is a coverage regression, not a smaller valid invocation.

## 10. Atomic patch application

1. Validate the proposed patch against `references/workflow-patch.md`'s
   application rules (staleness, `expected` matches, operation-specific
   permission conditions, vocabulary checks, mandatory `preserve`).
2. Apply it as a single unit and write `workflow.yaml` with exactly one
   Write call — no partial or incremental writes
   (`references/workflow-patch.md`'s application rule 15).
3. Commit following rule R2's ordering: the artifact commit first, then the
   `status: completed` / `completed_at_commit` commit.

## 11. Completion or failure

- `create-plan` becomes `completed` only once the patch above has been
  applied and committed successfully.
- If the planner's artifacts exist but the patch has not yet been applied
  (the run was interrupted between artifact validation and patch
  application), this is **not** a failure — it is treated as a resumable
  partial completion. The next entry into this phase resumes at section 3
  (Reconcile on entry), applying the pending patch per
  `references/phase-state.md`'s Resume decision table
  (`applying_patch`, not yet applied).

In a `--batch` run, this phase's completion narration above is withheld
per `references/batch-mode.md`'s output-suppression discipline; the patch
application (section 10) and this section's completion / resumable-
partial-completion writes above are unchanged.

## 12. Declared change set derivation

A feature's declared change set is derived — not authored.

- **Inputs**: the union of four sources. Every `tasks.*.files` entry
  registered in `workflow.yaml` by planning; the default entries, whose
  enumeration and membership semantics live in
  `references/templates/spec-document.md` and
  `references/templates/requirements-document.md` (this document cites
  them and never restates them); the implement-derived additions
  admitted by the deviation auto-addition rule in
  `references/implement-phase.md` — cited here by path, its evidence
  condition not restated in this document; and every `path` of the
  `other_feature_doc_fixes` record in `phase-state/create-plan.yaml`, which
  `references/phase-state.md` defines.
- **Retention**: an admitted addition is retained in exactly one
  location — the `files` list of the task whose deviation was admitted, in
  `workflow.yaml`, the same list the union above is read from.
  Re-derivation reads that location, which is what makes an admitted
  addition survive every later re-derivation: a re-planning `replace_all`
  carries every already-registered task id verbatim rather than
  re-declaring it, so the task carrying the admitted path is still there,
  with its `files` unchanged, to be read
  (`references/workflow-patch.md`'s Re-planning task-id allocation section
  owns that guarantee — cited here, never restated). The audit trail of
  the admission decision stays where `references/implement-phase.md` puts
  it; this retention rule does not change that. The
  `other_feature_doc_fixes` record is append-only and survives phase
  restarts and re-planning, so a fix stays in the derived set.
- **Status**: this derivation is a guard, not a statement of the goal — it
  bounds what the implement phase may touch, and it is not itself a
  description of what the feature sets out to achieve.
- **Semantics**: the templates cited above state the superset/containment
  semantics; this document does not restate them.
- **Timing**: the derivation is available once planning's proposed patch
  has registered the task set (section 10 above), and it is re-derived
  whenever the task set changes — re-planning, a rework append, or an
  implement wake that admitted a deviation — or a fix is recorded, rather
  than being frozen at the first successful planning pass.

## 13. Final-path correction dispatch

Run from `skills/develop/SKILL.md`'s `## Step A.6: failed からの入口` when
`scripts/report-name-entry.py` returns `dispatch`. The patch contract is
`references/workflow-patch.md`'s `## Final-path correction`, cited here and not
restated.

**Pre-dispatch.** The clean-worktree precondition and the scope verification are
those of section 2 (`references/phases/create-spec-phase.md`, "Scope
verification"), unchanged. The orchestrator chooses the action of each
`write_policy.targets` entry by the rule of
`references/contracts/spec-writer-contract.md`, "How the orchestrator chooses
each target's action before dispatch". From
`references/contracts/planner-contract.md` this correction takes the target
paths; the action of each is the one chosen by the spec-writer-contract rule
above. An approved `amend_other_feature` target stays fixed as approved.

**Dispatch.** `Task(subagent_type="em-workflow:implementation-planner")` with
`planning_inputs.path_correction` (resolved by the orchestrator from the entry
script's violations: `targets`, each a `task_id` and an `old_path`), the target
paths of the `write_policy` of `references/contracts/planner-contract.md`, each
carrying the action chosen in **Pre-dispatch.**, and `tasks/` in
`allowed_write_roots`. The dispatch passes the complete `write_policy.targets`:
each target's chosen action together with its `expect_digest`. Immediately before
the Task call the orchestrator applies `references/artifact-digest.md`'s
`Pre-dispatch verification`, the same check section 4 applies.

**Record.** The run and the patch are recorded in
`phase-state/create-plan.yaml` under a new `request_id` and the next unused
`patch_id`. The `create-plan` step stays `completed`, so the Resume decision
table does not re-enter this run; an interrupted correction restarts from
Step A.6.

**Validation.** The canonical invocation of section 9, plus `--journal` (the
feature's `journal.jsonl`).

**Failure outcome.** Any result other than `completed`, any validator exit other
than 0, and any stale result ends the dispatch: the worker's writes are
discarded and `workflow.yaml` is not changed. A `binding_changed` verdict of
this dispatch follows `references/phases/create-spec-phase.md`, "Scope
verification", "Git binding change stop". The `create-plan` step stays
`completed`, and the correction restarts from Step A.6 as an interrupted
correction does.

**Apply.** On a validated patch the artifact commit comes first. The
orchestrator then applies the patch and the restoration of
`skills/develop/SKILL.md`'s `## Step A.6: failed からの入口` in memory and
writes `workflow.yaml` with one Write in one commit, after the artifact
commit, so an interruption cannot leave corrected `files` with
`implement: failed`.

### Feature-docs correction dispatch

Run from `skills/develop/SKILL.md`'s `## Step A.6: failed からの入口` when
`scripts/feature-docs-entry.py` returns `dispatch`. The patch contract is
`references/workflow-patch.md`'s `## Feature-docs correction`, cited here and
not restated.

The checks before the dispatch are those of section 2: the clean-worktree
precondition and the scope verification (`references/phases/create-spec-phase.md`,
"Scope verification"), unchanged.

The orchestrator chooses the action of each `write_policy.targets` entry by the
rule of `references/contracts/spec-writer-contract.md`, "How the orchestrator
chooses each target's action before dispatch". From
`references/contracts/planner-contract.md` this correction takes the target
paths; the action of each is the one chosen by the spec-writer-contract rule
above. An approved `amend_other_feature` target stays fixed as approved.

The dispatch is `Task(subagent_type="em-workflow:implementation-planner")` with
`planning_inputs.feature_docs_correction` copied from the entry script's `targets`
(each a `task_id` and a `path`), and with the target paths and the empty
`allowed_write_roots` of the `write_policy` of
`references/contracts/planner-contract.md`'s
`### feature_docs_correction (dispatch-resolved value)`, each target carrying the
action chosen above. No root is added to `allowed_write_roots`.
The dispatch passes the complete `write_policy.targets`: each target's chosen
action together with its `expect_digest`. Immediately before the Task call the
orchestrator applies `references/artifact-digest.md`'s `Pre-dispatch
verification`, the same check section 4 applies.

A stage-1 request result is handled by the grant rule of section 4
(`## 4. Planner dispatch`), followed by one re-dispatch.

The run and the patch are recorded the same way as the dispatch above: in
`phase-state/create-plan.yaml`, under a new `request_id` and the next unused
`patch_id`. The `create-plan` step stays `completed`, so an interrupted
correction restarts from Step A.6.

Validation is the canonical invocation of section 9, plus `--journal` (the
feature's `journal.jsonl`).

Any result other than `completed`, any validator exit other than 0 and any stale
result ends the dispatch: the worker's writes are discarded and `workflow.yaml`
is not changed. A `binding_changed` verdict of this dispatch follows
`references/phases/create-spec-phase.md`, "Scope verification", "Git binding
change stop". The `create-plan` step stays `completed`, and the correction
restarts from Step A.6 as an interrupted correction does.

On a validated patch the artifact commit comes first. The orchestrator then
applies the patch and the restoration of `skills/develop/SKILL.md`'s
`## Step A.6: failed からの入口` in memory, and writes `workflow.yaml` as its split
of the restoration states, cited here and not restated.
