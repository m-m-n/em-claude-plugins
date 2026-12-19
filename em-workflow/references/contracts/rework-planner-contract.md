# rework-planner Contract (em-workflow SSOT)

Input/output contract for the `rework-planner` worker. Renders
design-input.md 5.4.4. This document adds only rework-planner-specific
content; the common dispatch envelope is defined once in
`references/contracts/worker-envelope.md` and the question packet / answer
shape once in `references/question-packet-schema.md` — neither is restated
here. The shape the rework-planner's output must satisfy (grouping, task ID
allocation, metadata derivation, the `rework_index` coverage rules, state
transition ordering, the eleven invariants) is owned by
`references/rework-task-synthesis.md`; this contract states the
rework-planner's dispatch input/output around that shape without restating
its content. The common `write_policy` field's path-level model (the
actions, the `targets` / `allowed_write_roots` split, `expect_digest`
requirements) is owned by `references/contracts/spec-writer-contract.md`
and is cited by path below, not restated.

## Responsibility

Plan **only the additional tasks** arising from review findings or verify
`failed_items` — never rewrite the existing plan as a whole. The
rework-planner never calls AskUserQuestion itself and never writes
`workflow.yaml` directly; its only channel for a `workflow.yaml` change is
the `workflow_patch` it returns (operation `append_rework`, per
`references/workflow-patch.md`).

The docs-only correction route (`### Docs-only correction route` in Section 9
of `references/rework-task-synthesis.md`; cited, not restated) is the one case
in which the rework-planner rewrites existing plan documents
(`VERIFICATION.md`, `IMPLEMENTATION.md` and existing `tasks/*.md`): it
corrects them directly and creates no task for that correction.

## Additional input: `rework_source`

```yaml
rework_source:
  type: review                   # review | verify
  review_round: 2                # review-sourced only
  findings:                      # review-sourced only
    - stable_id: abc123
      severity: high
      category: security
      file: src/auth.go
      title: "…"
      description: "…"
      suggestion: "…"
  failed_items: []                # verify-sourced only
existing_tasks: {}                # workflow.yaml tasks snapshot
next_task_id: task0007
verification_index:               # VERIFICATION.md scenario IDs -> requirement IDs
  TS-1: [FR1]
  TS-2: [NFR1]
implementation_path: /absolute/.../IMPLEMENTATION.md
spec_path: /absolute/.../SPEC.md
verification_path: /absolute/.../VERIFICATION.md
plugin_versioning: {}             # orchestrator-resolved value, not a path
```

`type: review` populates `findings` (and `review_round`); `type: verify`
populates `failed_items` instead and `review_round` does not apply.
`existing_tasks`, `next_task_id`, `verification_index`, the three
document paths (`implementation_path` / `spec_path` / `verification_path`)
and `plugin_versioning` are present for both source types.

An entry of `rework_source.findings` whose `category` is `vulnerability` has a
composite value as its `file`, not a plain path. This input carries no run
identity, so the `category` alone decides it. Whenever the planner needs a path
from such an entry, for example for a task's `files`, it reads the manifest
part of that value, not the whole value. The manifest part is defined in
`references/review-phase.md`, Phase R3b, in the paragraph that begins with
"`vulnerability` site identity"; this contract does not restate it.

The `value_inputs` component of `input_digest` (rule R1) for this worker has
two members, keyed `plugin_versioning` and `rework_source`. `rework_source`
is digested itself — a content change to findings/failed_items requires a
fresh digest regardless of whether any file input changed.
`plugin_versioning` is a `value_inputs` member as well: its digest follows
rule R1's normalization applied to the value, so a change of exemption state
or plugin layout between dispatch and return makes the result stale.

## Additional input: `plugin_versioning`

The worker-specific input also carries `plugin_versioning`: the
orchestrator-resolved description of the repository's exemption state and
plugin locations, passed as a value, not a path. Its fields and its
resolution rules, including re-resolution on the worker's return, are
defined once in the subsection
`### plugin_versioning (dispatch-resolved value)` of
`em-workflow/references/contracts/planner-contract.md`; this contract cites
that definition and restates none of it.

- **Mandatory.** Every rework-planner dispatch carries it. A dispatch
  without it is answered with `invalid_input`.
- **Untrusted input.** It is untrusted input under
  `references/contracts/worker-envelope.md`'s Untrusted-Input Handling
  section, limited to the fields of the cited definition — no other text
  copied from repository files.
- **Digest.** It is a `value_inputs` member of this worker's `input_digest`,
  as declared above.

## digest_inputs

- `SPEC.md`, `IMPLEMENTATION.md`, `VERIFICATION.md`, `workflow.yaml`
- everything under `tasks/` (existing task plans)
- `references/impl-skills.yaml`, `references/review-rules.yaml`,
  `references/license-compat.md`
- `references/templates/task-plan.md`, `skills/plan-writing/SKILL.md`
- this contract document itself

The orchestrator applies the self-write rule of
`references/contracts/worker-envelope.md`, Rule R1, "Recomputation and
comparison timing", when it recomputes `input_digest` on this worker's
return. The overlap between this worker's `digest_inputs` and the paths its
`write_policy` lets it write is `IMPLEMENTATION.md`, `VERIFICATION.md` and
`tasks/`.

## Grouping rule

Findings are not converted 1:1 into "one task per file". Findings that
share a root cause, a contract, or an Acceptance Criterion are grouped into
one task. This reuses the normal decomposition rules
(`skills/plan-writing/SKILL.md`, "Task decomposition rules") — rework does
not define a separate splitting rule.

## Plugin version handling in synthesized tasks

Every task rework-planner synthesizes — its `tasks/taskNNNN.md` plan and its
`files` — follows the "Plugin Version Handling" section of
`em-workflow/skills/plan-writing/SKILL.md`, including its `files` rule; the
`plugin_versioning` input supplies the exemption state and plugin locations
that section works from. This contract restates none of that section's rule
text.

## Plan file names in synthesized tasks

File names in every task rework-planner synthesizes follow
`em-workflow/skills/plan-writing/SKILL.md`, section `## Report Artifact
Names`, for tasks' `files`, task bodies, Acceptance Criteria and
VERIFICATION.md. This contract restates neither that rule nor the name pattern
it defines.

The rework-planner never runs the final-path correction. That correction is
implementation-planner's (`em-workflow/agents/implementation-planner.md`,
section `## Final-path correction`), and its input
(`planning_inputs.path_correction`) and patch field (`path_corrections`) are
not part of this worker's input or patch.

## Document update scope table

| Document | Update condition |
|---|---|
| `tasks/taskNNNN.md` | Always created (new task plans only) |
| `tasks/*.md` (existing) | Only through the docs-only correction route (`references/rework-task-synthesis.md`, `### Docs-only correction route`) |
| `VERIFICATION.md` | Per the verification coverage rules below, and when the docs-only correction route corrects it |
| `IMPLEMENTATION.md` | Only when a rework task introduces a new shared contract (interface, data format) with an existing task, or when the docs-only correction route corrects it; otherwise left unchanged |
| `SPEC.md` / `REQUIREMENTS.md` | Never updated by rework-planner. A rework that requires a SPEC change instead takes the specification-change transition below |

## `write_policy`

The document update scope table above is what determines each target's
`action`, applying the shared path-level model
(`references/contracts/spec-writer-contract.md`) rather than a
rework-specific one: new `tasks/taskNNNN.md` files are new-file creation
(`allowed_write_roots: [tasks/]`, `written_artifacts` reporting each path);
`VERIFICATION.md` and `IMPLEMENTATION.md` are pre-existing files being
extended, so they must be listed in `write_policy.targets` with
`action: replace_own` (same-phase rewrite of the rework-planner's own prior
output) whenever the update condition above says they are touched, and are
absent from `targets` entirely on a run that does not touch them.

Each existing `tasks/*.md` that a round rewrites through the docs-only
correction route is likewise listed in `write_policy.targets` with
`action: replace_own`; none is listed on a round that does not rewrite it —
the same treatment this section gives `VERIFICATION.md` and
`IMPLEMENTATION.md`.

Alignment with `references/contracts/spec-writer-contract.md`: that contract
defines `replace_own` as overwriting "the same-phase output the worker itself
produced earlier". The planning documents under `feature-docs/{feature}/` are
output of the planning workers (implementation-planner at create-plan,
rework-planner at rework), and this contract reads "same-phase output the
worker itself produced" as that planning lineage's output — the reading the
listing of `VERIFICATION.md` and `IMPLEMENTATION.md` above already relies on.
The orchestrator's handling of `expect_digest` and its pre-dispatch
verification are unchanged (`references/artifact-digest.md`). `SPEC.md` and
`REQUIREMENTS.md` never become `targets` of this worker.

## Verification coverage rule: `payload.rework_index`

Every rework task MUST have an entry in `payload.rework_index`:

```yaml
rework_index:
  task0007:
    covered_by_existing: [TS-3]      # existing scenario IDs that already cover it
    new_scenarios: []                # newly added VERIFICATION.md scenario IDs
    rationale: "TS-3 already covers the authorization boundary; no new case needed"
```

A rework task whose `covered_by_existing` AND `new_scenarios` are **both
empty is prohibited** — every rework task must declare either existing
coverage or new scenarios (or both).

The validation script (5.11.1) performs these four checks:

1. Every rework task appears in `rework_index`.
2. Every ID in `covered_by_existing` already exists in `verification_index`;
   an ID outside `verification_index` passes only through a declared
   `scenario_renames` pair (`payload.doc_corrections`, below) that has it as
   `to`, and only when the document diff that check 3 uses is available
   (the feature directory and the pre-change directory both supplied, and a
   `VERIFICATION.md` in the feature directory). Every declared pair with that
   `to` must then have its `from` in `verification_index`, its `to` in the
   post-change `VERIFICATION.md`, its `from` in the pre-change
   `VERIFICATION.md` (the other side of that diff), and its `from` absent
   from the post-change `VERIFICATION.md`. Without the diff a rename is never
   accepted, and the rejection names the missing diff input, distinctly from
   the rejection of an ID that no declared pair renames. An ID that is the
   `from` of a declared pair never passes, even when it is a key of
   `verification_index`. When the diff is available, an ID in
   `verification_index` must also be in the post-change `VERIFICATION.md`. A
   `VERIFICATION.md` that cannot be read as text is rejected. Every rejection
   carries the code `rework-index`;
   `references/rework-task-synthesis.md` Section 12 states the full rule
   (cited, not restated).
3. Every ID in `new_scenarios` actually exists in the `VERIFICATION.md` diff
   (i.e. the scenario was really added, not merely claimed). The scenario IDs
   on both sides of that diff (the pre-change and the post-change
   `VERIFICATION.md`) are read from whole ID cells only, and a needed side that
   yields no scenario ID is rejected with the code `rework-index`;
   `references/rework-task-synthesis.md` Section 12 states both rules (cited,
   not restated).
4. If `new_scenarios` is non-empty, the same IDs also appear in the
   `workflow_patch`'s `requirements_patch.entries.*.set.tests_append`.

Check 3 depends on a supplied baseline: it establishes "really added" only
by diffing the rework-planner's `VERIFICATION.md` against a baseline copy of
that document, so it can determine newness only when both the feature
directory and a baseline directory are supplied to the validator. Without a
baseline, newness cannot be established from the current document alone —
the rework-planner itself wrote it, so its mere presence there proves
nothing.

**The most-reducing tier.** At that tier `VERIFICATION.md` does not exist —
`references/rework-task-synthesis.md` Section 8a (cited, not restated) is
the owning statement of which route into rework applies there and why. From
this worker's side, the consequence is: the rework-planner cannot declare
`new_scenarios` until the tier has been upgraded and a baseline
`VERIFICATION.md` exists to extend; declaring `new_scenarios` while the
feature directory's `VERIFICATION.md` is still absent is rejected by check 3
fail-closed, with an error naming the absent-document case distinctly from
the no-baseline-directory case.

## `payload.shared_contract_rationale`

Whether `IMPLEMENTATION.md` needed extending is not mechanically checkable,
so the rework-planner MUST always output
`payload.shared_contract_rationale`: a summary of what was added if
`IMPLEMENTATION.md` was extended, or the reason it was not, if it was left
unchanged. This is the human-readable basis reviewers use to judge that
decision.

## `payload.doc_corrections`

The declaration of every correction the rework-planner made through the
docs-only correction route (`### Docs-only correction route` in Section 9 of
`references/rework-task-synthesis.md`; cited, not restated). It is the
traceability record of each docs-only correction: which origin required it
and which documents it touched.

```yaml
doc_corrections:
  - origin_kind: verify            # review or verify
    origin_id: F-2                 # the origin's identifier
    documents:
      - VERIFICATION.md
      - tasks/taskNNNN.md
    scenario_renames:              # optional
      - from: TS1
        to: TS-1
```

`doc_corrections` is a list; each entry is a mapping with these fields:

- `origin_kind` and `origin_id` — the origin pair that
  `references/rework-task-synthesis.md` Section 11 Invariant 6 defines (cited,
  not restated): `origin_kind` is `review` or `verify`, and `origin_id` is the
  finding's `stable_id` or the failed item's ID accordingly.
- `documents` — a non-empty list of feature-directory-relative paths of the
  documents the correction rewrote; each is `VERIFICATION.md`,
  `IMPLEMENTATION.md` or an existing `tasks/taskNNNN.md`.
- `scenario_renames` — optional; a list of pairs, each a mapping with `from`
  and `to`, present when the correction renames a scenario ID.

**Obligation.** The rework-planner declares every docs-only correction: the
list is non-empty on every `completed` result that corrected documents through
the docs-only correction route (a docs-only round and a mixed round alike), and
absent or empty on a result that did not.

The key is not among the validation script's required payload keys. The
validation script reads only `scenario_renames`, for check 2 above; a malformed
entry contributes nothing to that check and never raises.

## Specification-change transition

If the rework-planner determines a SPEC.md change is required, it creates
**no tasks**. Instead it returns `status: needs_user_input` with
`gate_id: rework.spec-change` asking the user whether to change the
specification. If the user chooses to change the specification, the
orchestrator's follow-up sequence is fixed to these five steps:

1. Set the `create-spec` step to `needs_update`.
2. Set the `create-plan` / `implement` / `review` / `verify` steps to `pending`.
3. Preserve `workflow.implement.base_commit`.
4. Record the `spec_change` record in the `rework.yaml` phase-state —
   `reason`, `origin_kind`, `origin_id`, `recorded_at_commit` and
   `replan_authorized: true`; field definitions are owned by
   `references/phase-state.md` and are not restated here.
5. The `develop` state machine re-enters at `create-spec`.

In batch mode, `rework.spec-change` is resolved through the classification
gate defined in `references/question-resolution.md`, which this document
does not restate. Interactive mode is unchanged: the user is asked
directly.

The question packet returned for `gate_id: rework.spec-change` names its
origin(s) — the `origin_kind` / `origin_id` pair
`references/rework-task-synthesis.md`'s Invariant 6 defines (cited, not
restated) — via `evidence[].origin_id`, and does not name the
review round record path or the `workflow.yaml` path either kind's bound
set lives in: the gate's origin verification
(`references/question-resolution.md`) locates its own bound set itself.

These declared origins are traceability only — untrusted, exactly like the
rest of the rework-planner's output. They never select what the
classification gate's security / license / irreversible check runs over:
that check target is the orchestrator's own bound set for this dispatch,
never `evidence[]` or any other worker-supplied field. This document
restates neither that check's abort arms nor its verification procedure;
both belong to `references/question-resolution.md`, cited here and not
restated.

## Gate identifiers

The rework-planner raises exactly one `gate_id`: `rework.spec-change`, via
the Specification-change transition above. Unlike the gate identifiers
named in other contracts' equivalent sections, this one carries no entry in
`references/batch-policies.yaml` — it is an orchestrator-side resolution
step, not a new user-facing policy gate, so batch resolution goes entirely
through the classification gate defined in
`references/question-resolution.md` (cited, not restated), never through a
batch-policy lookup. This section is what attributes `rework.spec-change`
to `rework-planner`, which is what puts it into the validator's gate
registry (`em-workflow/scripts/validate-worker-output.py`), binding it to
the `spec-change` category and to this worker.

## Other conditions under which a question packet may be returned

Outside the specification-change transition, the rework-planner returns a
`question_packet` only under these three conditions:

1. Mutually exclusive fix approaches remain for the same finding.
2. A requirement exclusion or a license change is required.
3. The review finding alone is not enough to make the Acceptance Criteria
   objectively verifiable.

An `assumptions[].reversible` entry is `false` only for an assumption
about an operation that cannot be undone once applied; it is `true` for a
preserved constraint, an invariant, or a fact pinned by an existing test
(`references/question-packet-schema.md`).

## Scope & concurrency assumption

During dispatch, only the orchestrator and the dispatched worker may create,
modify or delete files in the integration worktree (design-input.md
5.11.3); this assumption applies for the interval from scope-snapshot
capture through scope verification, and is not a permanent constraint on
the plugin as a whole.
