# phase-state Schema and Persistence (em-workflow SSOT)

`feature-docs/{feature}/phase-state/` holds the dialogue and worker-execution
state that `workflow.yaml` never carries. **`workflow.yaml` carries no
dialogue history** — question packets, answers, worker run records, and the
derived input-resolution cache all live here instead.

## File layout

```text
feature-docs/{feature}/phase-state/
├── create-spec.yaml
├── design.yaml              # present only when the design step dispatches
│                             # the designer (no file when the step is
│                             # `skipped`); written by the develop skill's
│                             # 「design ステップ分岐」
├── create-plan.yaml
├── rework.yaml
├── batch-audit.yaml         # present only in a `--batch` run that
│                             # recorded one of these (see "Batch audit
│                             # record file" below)
├── backfill.yaml            # present only while a project.design_system
│                             # backfill's discovery result is unresolved
│                             # into workflow.yaml (see "Backfill discovery
│                             # persistence" below)
└── tier.yaml                # holds the Step A tier decision for the whole
                              # run, unlike backfill.yaml -- not deleted at
                              # transcription (see "tier decision
                              # persistence" below)
```

One file per phase. These files are committed to the integration branch like
every other feature-docs artifact. `commit-docs.sh`'s `ARTIFACT_PATHS`
(`scripts/commit-docs.sh:147`) already stages the whole `feature-docs`
directory, so **no script change is required** to persist them — this
applies equally to `backfill.yaml` and `tier.yaml`, neither of which is tied
to any single phase.

## Schema

```yaml
schema_version: 1
feature: example-feature
phase: create-plan
status: awaiting_answers      # initialized | dispatching | awaiting_answers | applying_patch | completed | failed
generation: 4                 # incremented each time the phase restarts from scratch
base_revision: a3c91f2...     # HEAD captured immediately before this write; informational only
last_input_digest: sha256:... # input_digest of the most recent dispatch
active_request_id: create-plan-run-0002   # current worker run; null before dispatch / after completion
packets:
  create-plan-q0001:
    status: answered          # issued | answered | obsolete
    issued_at: "2026-08-02T15:50:00+09:00"
    questions:
      - question_id: requirement.fr4.tbd-resolution
        status: answered
answers:
  requirement.fr4.tbd-resolution:
    packet_id: create-plan-q0001
    answered_at: "2026-08-02T16:00:00+09:00"
    source: user
    answer_mode: select_or_freeform
    selected_option_ids: [assume]
    freeform: "..."
    normalized_answer: "..."
worker_runs:                   # status: dispatched | needs_user_input | completed | blocked
  - request_id: create-plan-run-0001   #         | invalid_input | stale_input | failed | discarded_stale
    status: needs_user_input
    input_digest: sha256:...
    output_digest: sha256:...
  - request_id: create-plan-run-0002
    status: completed
    input_digest: sha256:...
    output_digest: sha256:...
    dispatch_digest_inputs:    # optional; per-path digest_inputs map at dispatch, written with the entry
      feature-docs/example/SPEC.md: sha256:...
    self_write_set:            # optional; written once, with this run's layer-5 artifacts entries
      - feature-docs/example/IMPLEMENTATION.md
artifacts:
  - path: feature-docs/example/IMPLEMENTATION.md
    sha256: sha256:...
    produced_by: create-plan-run-0002
other_feature_doc_fixes:       # `phase: create-plan` only; append-only
  - path: feature-docs/other-feature/SPEC.md
    change: "..."
    reason: "..."
    produced_by: create-plan-run-0002
orchestrator_doc_edits:        # `phase: create-plan` only; append-only
  - path: feature-docs/example/SPEC.md
    sha256: sha256:...
    reason: "..."
patches:
  - patch_id: create-plan-p0001
    status: proposed          # proposed | validated | applied | rejected
    base_input_digest: sha256:...
    base_workflow_blob: 8f17c04...
progress_fingerprint: sha256:...
stale_redispatch_count: 0     # consecutive re-dispatches caused by an artifact-commit exit 4 or a return-time stale verdict (cap: 1)
resolved_input_cache:          # derived cache of dynamic-input resolution (see below); initial value: empty map
  design_system_candidates:
    generation_digest: sha256:...   # digest over the sorted candidate path set + each path's blob hash
    resolved_at_generation: 4       # the phase-state `generation` this cache entry was built under
    paths:
      - src/design-system/tokens.ts
    digests:
      src/design-system/tokens.ts: sha256:...
    truncated: false                # true once the 500-file / 5 MB discovery cap was hit
last_error: null
spec_change:                   # `phase: rework` only.
  reason: "…"                  #   rework's spec-change gate records this
  origin_kind: review          #   review | verify -- the origin pair
  origin_id: abc123            #   (references/rework-task-synthesis.md)
  recorded_at_commit: a3c91f2…
  consumed: false              #   orchestrator sets true once this record
                               #   has grounded one create-spec dispatch
  replan_authorized: true      #   spec-change transition sets true when it
                               #   writes the record; set false once a
                               #   re-planning replace_all has been applied
                               #   -- never read for stop-condition-3
classification:                # `phase: rework` only, sibling of spec_change;
                               #   a list -- one entry appended per gate pass.
  - classifier: codex           #   codex | claude
    verdict: goal_not_met       #   goal_not_met | spec_gap | not_applicable
    evidence_ids: [FR14]        #   non-empty required when verdict: spec_gap
    decision: stop               #   proceed | stop
    reason: "…"                  #   mandatory whenever decision: stop
```

Every top-level field:

| Field | Meaning |
|---|---|
| `schema_version` | Format version. Currently `1`. See "Unknown `schema_version`" below. |
| `feature` | Feature name, matches `feature-docs/{feature}/`. |
| `phase` | `create-spec` \| `design` \| `create-plan` \| `rework` — matches the file name. |
| `status` | Top-level phase status: `initialized` \| `dispatching` \| `awaiting_answers` \| `applying_patch` \| `completed` \| `failed`. |
| `generation` | Counts phase restarts from scratch (see resolved_input_cache's "new phase run", below). |
| `base_revision` | HEAD immediately before writing this phase-state. **Informational only** — never compared for staleness (that is `input_digest`'s job). |
| `last_input_digest` | `input_digest` of the most recent worker dispatch. |
| `active_request_id` | The current worker run's `request_id`, or `null`. See "active_request_id lifecycle". |
| `packets` | Map keyed by `packet_id`. Each value: `status` (`issued` \| `answered` \| `obsolete`), `issued_at`, `questions[]` (each: `question_id`, `status`). |
| `answers` | Map keyed by `question_id`. Each value: `packet_id`, `answered_at`, `source`, `answer_mode`, `selected_option_ids`, `freeform`, `normalized_answer`. |
| `worker_runs` | List. Each entry: `request_id`, `status` (see transitions below), `input_digest`, `output_digest` (digest only — see Size management), and two optional fields. `dispatch_digest_inputs` is the per-path `digest_inputs` map of the dispatch's `digest_source`; it is written with the entry when the orchestrator creates the entry at dispatch (`status: dispatched`) and never changed afterwards. `self_write_set` is the ascending list of paths the orchestrator's self-write rule (`references/contracts/worker-envelope.md`, Rule R1) identified for the run; it is absent until the run's return-time sequence completes and is then written once in the same phase-state write as the run's layer-5 `artifacts` entries (for a run with no written artifacts, the write that records its returned `status`), and never changed afterwards. An entry written before these fields existed carries neither and stays valid. A run the adoption moved to `failed` has no `self_write_set` (`references/phases/create-plan-phase.md`, section 3, "Adoption of an interrupted planner's plan"). |
| `artifacts` | List. Each entry: `path`, `sha256`, `produced_by` (a `request_id`). `sha256` is the digest `references/artifact-digest.md` "Digest definition" defines — not a git blob id; a value recorded by the earlier git-blob method is handled as `references/artifact-digest.md` "Legacy records" states. Besides the layer-5 recording, the adoption writes entries, one per adopted file (`references/phases/create-plan-phase.md`, section 3, "Adoption of an interrupted planner's plan"). For an entry the adoption writes, `produced_by` is then the `request_id` of the interrupted run (`references/phases/create-plan-phase.md`, section 3, "Adoption of an interrupted planner's plan"). |
| `other_feature_doc_fixes` | `phase: create-plan` only. An append-only list of the other-feature document fixes that planner runs declared. Each entry: `path`, `change`, `reason` and `produced_by` (the `request_id` of the run that declared the fix). The orchestrator appends one entry per declared fix in the run's recording phase-state write, the same write that records the run's layer-5 `artifacts` entries and `self_write_set` (`references/phases/create-plan-phase.md`, section 8): that write's one `upsert-many` call stores one `other_feature_doc_fix` record per declared fix. The list is never rewritten or cleared, a phase restart (`generation` increases) included. `references/phases/create-plan-phase.md`, section 12, reads every `path` into the declared change set. A file written before the field existed lacks it and stays valid. |
| `orchestrator_doc_edits` | `phase: create-plan` only. An append-only list of the changes the orchestrator itself made to the feature's own SPEC.md or REQUIREMENTS.md during create-plan and committed. Each entry: `path`, `sha256` and `reason`. `sha256` is the digest `references/artifact-digest.md` "Digest definition" defines. The writer is `skills/develop/SKILL.md`, Step B; it commits the entry in the same commit as the document change. The reader is `references/contracts/spec-writer-contract.md`, "How the orchestrator chooses each target's action before dispatch". The list is never rewritten or cleared, a phase restart (`generation` increases) included. A file written before the field existed lacks it and stays valid. |
| `patches` | List. Each entry: `patch_id`, `status` (`proposed` \| `validated` \| `applied` \| `rejected`), `base_input_digest`, `base_workflow_blob`. |
| `progress_fingerprint` | Digest summarizing dialogue+worker progress; used for the loop-termination check. |
| `stale_redispatch_count` | See "Consecutive retry limit". |
| `resolved_input_cache` | See "resolved_input_cache" below. |
| `last_error` | `null`, or the last recorded phase-state/artifact-commit failure. |
| `spec_change` | `reason`, `origin_kind`, `origin_id`, `recorded_at_commit`, `consumed`, `replan_authorized` — the interruption reason and the record's origin (the pair `origin_kind` / `origin_id` — `review` \| `verify` — defined in `references/rework-task-synthesis.md`, cited here, not restated) that rework's spec-change transition **or `skills/develop/SKILL.md`'s tier-upgrade procedure** records, plus **two independent flags** the record carries (the `spec_change` flag pair): `consumed` — written `true` by the orchestrator once the record has grounded one `create-spec` dispatch (regardless of that dispatch's outcome); never read as a re-planning permission — and `replan_authorized` — written `true` by rework's spec-change transition or by the tier-upgrade procedure, whichever writes the record, set `false` once a re-planning `replace_all` has been applied by the orchestrator's re-planning-application procedure (`references/workflow-patch.md`'s Application rules — cited here, not restated); never read as a stop-condition-3 suppressor. **Neither flag is ever read for the other's judgement.** Present only when `phase: rework`. `reason` / `origin_kind` / `origin_id` / `recorded_at_commit` are written by rework's spec-change transition **or by the tier-upgrade procedure** — the tier-upgrade procedure is this record's second writer, alongside rework's spec-change transition, introducing no new field and no new vocabulary value, and writing the record from the first stage of `scripts/tier.py upgrade`; `consumed` is written by the orchestrator; `replan_authorized` has two writers — set `true` by rework's spec-change transition or by the tier-upgrade procedure, whichever writes the record, and set `false` by the orchestrator's re-planning-application procedure (`references/workflow-patch.md`) once a re-planning `replace_all` has been applied. Every occurrence of rework's spec-change transition or the tier-upgrade procedure writes this record afresh, **replacing** any previous record including both flags' prior values — a newly written record is always unconsumed AND authorized. Which `needs_update` `consumed`'s suppression grounds, and when it triggers a stop, is `scripts/next-action.py`'s rule, not restated here. |
| `classification` | `classifier` (`codex` \| `claude`), `verdict` (`goal_not_met` \| `spec_gap` \| `not_applicable`), `evidence_ids` (list of requirement / acceptance-criterion IDs; non-empty required when `verdict: spec_gap`), `decision` (`proceed` \| `stop`), `reason` (short text; mandatory whenever `decision: stop`) — a **list**: one record per pass through the classification gate, including passes that end in a stop and passes where the gate was inapplicable. Present only when `phase: rework`, as a sibling of `spec_change`. The verdict rule that produces this record is `references/question-resolution.md`'s classification gate — cited here, not restated. Each pass **appends** one entry; an earlier entry is never rewritten or removed, so a run that passes the gate n times holds n entries in order. |

## ID uniqueness and idempotency

`packet_id` / `request_id` / `patch_id` are unique within a feature.
Re-appearance of an ID is a **re-statement of the same entity**: if the new
content matches, it is a no-op; if it diverges, it is a **protocol error**.

The orchestrator applies the rules below by running `phase-state.py upsert`
once for each record it first states or re-states: new packets, answers,
worker_runs (including their permitted `status` transitions and the one-time
`self_write_set`), artifacts, patches and classifications.

A lifecycle `status` change on an **existing** packet or patch is not an
upsert re-statement (the upsert returns `protocol_error` for it, since the
content diverges). The orchestrator writes that change directly into the
phase-state file and commits it with `commit-docs.sh`, as before. The
permitted transitions:

| Entry | From | To |
|---|---|---|
| packet | `issued` | `answered` / `obsolete` (its `questions[].status` changes with it) |
| patch | `proposed` | `validated` / `rejected` |
| patch | `validated` | `applied` / `rejected` |

The upsert command:

```bash
python3 {phase_state_script} upsert --file {phase_state_file} --record {record_file}
```

`{phase_state_script}` is `${CLAUDE_PLUGIN_ROOT}/scripts/phase-state.py`,
resolved the way `references/implement-phase.md` Step I.0 step 4 resolves its
scripts. Each substituted value is escaped for the shell as one whole
argument, and no placeholder is left on the line that runs.

`{record_file}` is a JSON document that the orchestrator writes with the Write
tool outside the integration worktree. The command line carries only its path,
never an answer, report text or entry text. The document is an object with
`kind` (`packet`, `answer`, `worker_run`, `artifact`, `other_feature_doc_fix`,
`patch` or `classification`), `key` (required for `packet`, its `packet_id`,
and for `answer`, its `question_id`; absent for the other kinds), `index`
(required for `classification`, its 0-based list position; absent for the other
kinds) and `entry` (the entry exactly as stored; an `answer` entry may omit
`question_id`, and when it carries one it equals `key`). Any other shape,
including the kinds `spec_change` and `resolved_input_cache`, is a
`protocol_error`.

An `other_feature_doc_fix` record carries no `key` and no `index`; its `entry`
holds exactly `path`, `change`, `reason` and `produced_by`, each a non-empty
string. It is allowed only in a file whose `phase` is `create-plan`; in a file
of any other phase the record answers `protocol_error`. It appends the entry to
`other_feature_doc_fixes` (created when absent). An entry equal in all four
members to a stored entry is a `noop`, and a stored entry is never rewritten or
removed.

The script prints `{"result": "<result>"}` and exits 0. `<result>` is `noop`
(the re-statement matches), `written` (the file now holds the record) or
`protocol_error`, the protocol error this section defines, with the file
untouched. A non-zero exit also leaves the file untouched.

Before writing, the script validates the candidate phase-state with
`validate-worker-output.py --kind phase-state`: it loads that validator by
path and runs its `validate_phase_state` on the in-memory candidate. The
validator owns the structural schema check; the identity and idempotency
judgments of the rules below stay in `phase-state.py`.

The upsert-many command stores a whole list of records in one validated file
replacement, for the recording write of a worker return (the `phase_state_write`
that `scripts/worker-return.py` returns):

```bash
python3 {phase_state_script} upsert-many --file {phase_state_file} --records {records_file}
```

`{phase_state_script}` and `{phase_state_file}` are substituted as for the
upsert command. `{records_file}` is a JSON document that the orchestrator writes
with the Write tool outside the integration worktree. The command line carries
only its path, never entry text. The document is an object whose only member
`records` is a non-empty list, and each element is a record document of the
upsert command. Any other shape answers `protocol_error`.

The script applies the records in list order to one in-memory candidate, each
under the identity, idempotency and `worker_runs[].status` rules below, so a
record may rest on an earlier record of the same list. It validates the final
candidate once, with the validator the upsert command uses, and replaces the file
once, atomically, only when the result is `written`. The script exits 0 and
prints `{"result": "<result>"}`, where `<result>` is `written` (at least one
record changed the candidate, so the file now holds every record of the list),
`noop` (every record re-states stored content) or `protocol_error`. A record is
a protocol error under the rules below exactly when the upsert command would
answer it with `protocol_error` for the candidate that the earlier records left.
A `protocol_error` leaves the file untouched, and no record of the list is
stored. A non-zero exit leaves the file untouched too; exit 1 and exit 2 mean
what they mean for the upsert command.

**Failed recording write.** The recording write of a worker return is the one
`upsert-many` call that stores its `phase_state_write` records. When the
`upsert-many` call returns `protocol_error` or exits with a status other than 0,
the file is untouched and nothing of the run is recorded separately: no other
command writes a record of the list or a status change. The run stays
`dispatched`, and the orchestrator stops the phase with a report to the user, so
that a resume follows the Resume decision table.

- `answers` is a map keyed by `question_id`. **Re-answering the same
  question is a protocol error, not an overwrite** — a changed answer
  requires a new question ID with `supersedes` pointing at the original.
- Appending to `artifacts` / `patches`: same ID + matching content → no-op;
  same ID + diverging content → protocol error.
- `worker_runs` follows the same rule, **except that two things may
  change**: its `status` field, along the transitions below, and the
  one-time addition of `self_write_set` (absent, then written once; a
  second write with a different value is a protocol error). Any other
  field differing is a protocol error. In addition, `output_digest` may
  be added once, from absent or null to a value, only in the same upsert
  that moves the run from `dispatched` to a returned status; after that
  it never changes.
- `spec_change` is **not** subject to this content-invariance rule: each
  occurrence of rework's spec-change transition replaces the record wholesale
  (see the `spec_change` row above), which is expected overwrite behavior,
  not a protocol error.
- `classification` has no per-entry ID; each entry's identity is its
  **position** in the list — the Nth classification-gate pass writes the
  Nth entry. A repeated write of the same pass (e.g. a retried phase-state
  commit after the Phase-state exit-4 recovery below) is a **re-statement
  of the same entity**, on the same terms as an ID-keyed record above:
  writing the Nth entry again with matching content is a no-op; writing it
  with diverging content is a **protocol error**. Because a resumed run
  never re-runs a gate pass whose entry is already recorded, it appends no
  further entry for that pass — a resumed run's `classification` list ends
  identical, in length and content, to an uninterrupted run's.

### worker_runs[].status transitions

| From | To | Trigger |
|---|---|---|
| `dispatched` | `needs_user_input` / `completed` / `blocked` / `invalid_input` / `stale_input` / `failed` | Worker returns |
| `dispatched` | `failed` | Dispatch abandoned after the dispatch-time commit: the pinned `snapshot` exits `1` or `2`, or `Pre-dispatch verification` finds a mismatch, so no worker runs (`references/phases/create-spec-phase.md`, "Scope verification", "Abandoned dispatch") |
| `dispatched` | `failed` | A worker result that is not adopted because `validator_failure` or `artifact_validation_failure` of `scripts/worker-return.py` is not null, once its violations and `rollback` entries are removed (`references/phases/create-spec-phase.md`, "Scope verification", "Post-dispatch comparison", steps 3 and 4) |
| `dispatched` | `failed` | A worker result that is not adopted because its `binding_changed` is true (a `compare` result, or the verdict `binding_changed` of `scripts/worker-return.py`), once its violations and `rollback` entries are removed (`references/phases/create-spec-phase.md`, "Scope verification", "Git binding change stop") |
| `dispatched` | `failed` | Adoption of an interrupted planner's plan: the plan files of an interrupted planner run are adopted on a `--batch` resume (`references/phases/create-plan-phase.md`, section 3, "Adoption of an interrupted planner's plan") |
| `dispatched` / `completed` | `discarded_stale` | Artifact-commit exit 4 (see below), or the return-time `stale` verdict of a worker result, whose stale handling runs the same recovery (`references/phases/create-spec-phase.md`, "Scope verification", "Post-dispatch comparison", step 5) |

`discarded_stale` is a **terminal state** — no transition leaves it.

### active_request_id lifecycle

`active_request_id` is set in the dispatch-time phase-state write of a new
`request_id`, which is committed after the precheck `snapshot` and before the
pinned `snapshot` and before the worker is dispatched
(`references/phases/create-spec-phase.md`, "Scope verification", "Dispatch
order"), and reset to `null` once that worker run reaches a terminal state
(`completed` with its artifacts committed, or `failed`). A run abandoned
after that commit, because the pinned `snapshot` exits `1` or `2` or
`Pre-dispatch verification` finds a mismatch, moves to `failed` and resets
`active_request_id` to `null` in one `commit-docs.sh` commit. A run whose
result is not adopted because `validator_failure` or
`artifact_validation_failure` is not null moves to `failed` and resets
`active_request_id` to `null` in one `commit-docs.sh` commit as well, after the
removal of its violations and `rollback` entries. A run whose result has
`binding_changed` true moves to `failed` and resets `active_request_id` to
`null` in one `commit-docs.sh` commit as well, after the removal of its
violations and `rollback` entries.

**Exception**: a run that reaches `discarded_stale` **keeps**
`active_request_id` pointing at it, from step 2 through the next dispatch
(step 4) of the Artifact-commit exit-4 recovery below — it is the only way
to tell, on resume, which run was discarded. This holds whether the trigger is
the exit 4 of the artifact commit or the return-time `stale` verdict of the
worker result.

The adoption resets `active_request_id` to `null` when it points at the
interrupted run, in the same `commit-docs.sh` commit as the records
(`references/phases/create-plan-phase.md`, section 3, "Adoption of an
interrupted planner's plan").

### resolved_input_cache

`resolved_input_cache` is a map keyed by category name (e.g.
`design_system_candidates`); the initial value is an empty map, never
`null`. Unlike `artifacts` / `patches` / `worker_runs`, **re-resolving the
same category may overwrite without a content match** — the cache is a
derived value, not a record (the content-invariance rule above does not
apply to it).

- **Reset to an empty map** when `generation` increases, or when the
  phase-state is (re-)created with `status: initialized`.
- **Staleness signal**: not HEAD (`commit-docs.sh` always advances HEAD, so
  a HEAD comparison would invalidate on every commit and defeat caching).
  Instead, each cached entry's `generation_digest` — the sha256 of the
  normalized JSON of the sorted candidate path set plus each path's blob
  hash — is what identifies "this resolution".
- **Re-resolution triggers** (re-run discovery and recompute
  `generation_digest`; otherwise reuse the cached entry no matter how many
  phase-state commits land in between):
  1. a new phase run starts (`status` becomes `initialized`, or
     `generation` increases);
  2. a worker's `written_artifacts` reports a path under the candidate
     glob since the last resolution;
  3. the most recent `commit-docs.sh` call returned exit 4 and the worktree
     was refreshed (an external commit may have changed the candidates).
- **Resume**: a resume that continues the same `generation` reuses the
  cached entry; a resume that bumps `generation` resets to an empty map.
  Each entry MUST carry `generation_digest`, `resolved_at_generation`,
  `paths`, `digests`, `truncated`; `resolved_at_generation` MUST be `<=` the
  current `generation`.
- **Discovery exclusions and extension allowlist**: `design_system_candidates`
  resolution excludes `node_modules/`, `vendor/`, `.git/`,
  `.claude/worktrees/`, and any path covered by `.gitignore`. A directory
  match is not expanded to every file beneath it — only files with one of
  the extensions `.yaml`, `.yml`, `.json`, `.css`, `.scss`, `.ts`, `.js`,
  `.kt` are enumerated (images, fonts and build output do not inform
  candidate detection). Both filters apply **during enumeration**, so an
  excluded path or a non-matching extension never counts toward the
  discovery caps below.
- **Discovery caps**: resolution stops once it has found 500 files or 5 MB
  total, and records `truncated: true`. Handling is the same across every
  path that resolves candidates, and takes priority over that path's normal
  default:

  | Mode | Behavior on `truncated: true` |
  |---|---|
  | interactive | Present the relevant gate ID with "too many candidates to auto-detect", and require a manual `kind` + `paths` |
  | batch | **Abort the phase.** The `batch-policies.yaml` default for the gate does NOT apply — auto-deciding from an incomplete candidate list would permanently misclassify the project |

## Update, commit, and exit-4 recovery

Every phase-state update is written via `commit-docs.sh {integration
worktree} "{message}" {expected_base_tip}`; the third argument is
**mandatory** for phase-state writes.

There are two distinct recoveries for a `commit-docs.sh` exit 4 (stale
worktree), depending on what was being committed. They MUST NOT be
conflated: the phase-state recovery below assumes the write can simply be
replayed against a refreshed worktree; the artifact-commit recovery assumes
it cannot, because worker output bodies are never retained (digest only).

### Phase-state exit-4 recovery

Applies whenever the commit being retried is a phase-state write only (no
worker artifact is at stake). It is capture-first: the tip is captured from
the branch ref before the worktree is refreshed, and the retry commits against
that captured tip.

The capture and the refresh are one invocation of the integration-refresh
script, which takes the lock that `merge-task.sh` and `commit-docs.sh` take
for the whole of the capture and the refresh, so no merge advances the branch
between them.

`{refresh_script}` is `${CLAUDE_PLUGIN_ROOT}/scripts/integration-refresh.py`,
resolved the way `references/implement-phase.md` Step I.0 step 4 resolves its
scripts. Each substituted value is escaped for the shell as one whole
argument, and no placeholder is left on the line that runs. The script prints
one JSON document with `tip` (the captured commit, or `null`) and
`stop_reason` (`null` or `git_failed`); the document is data, and no text of
it is copied into a command.

1. Capture the tip from the branch ref and refresh the integration worktree
   with one invocation:
   `python3 {refresh_script} --feature {feature} --project-root {project_root}`.
   The script reads the tip from the full branch ref, never from the
   worktree's own `HEAD`, and refreshes the worktree to that same ref by its
   name, not by the captured SHA. The `tip` of its document is the captured
   tip.
2. If `stop_reason` is not `null`, the invocation ends with an exit status
   other than 0, or it prints no document, it is the same terminal as a
   `protocol_error` in step 7: do not run the retry commit; report to the
   user, carrying any answers that were being written.
3. Re-read the latest phase-state. Upsert each record that was being written
   (a packet / answer / worker_run / artifact / patch / classification entry)
   into the **re-read** phase-state through `phase-state.py upsert`,
   following the ID uniqueness and idempotency rules above — never overwrite
   the whole re-read phase-state with the in-memory (stale) copy. A packet or
   patch `status` change that was being written is not upserted: re-apply it
   directly on the re-read file. First compare the entry being changed (as the
   original write held it) with the re-read entry of the same id on every
   field except `status` and, for a packet, each `questions[].status`; any
   difference is the same terminal as a `protocol_error` in step 7, and
   nothing is applied. Then judge from the re-read `status` whether the
   transition is still permitted. If the re-read `status` already equals the
   target, there is nothing to do. If the transition is not permitted from the
   re-read `status`, it is the same terminal as a `protocol_error` in step 7.
   A top-level `stale_redispatch_count` change that was being written
   (the increment of the Artifact-commit exit-4 recovery's step 2, or the
   reset to `0` of its step 6) is likewise not upserted: re-derive it from the
   re-read value (increment it by 1, or set it to `0`) and re-apply it
   directly on the re-read file, in the same commit as the records it was
   written with, so that `discarded_stale` and the counter stay in one commit.
   Top-level phase-state fields that the original state transition was
   changing together with the records (`status`, `active_request_id`,
   `last_input_digest`) are likewise re-derived from the re-read file and
   re-applied directly on it in the same commit as the records, so the
   phase-level state and `worker_runs` stay consistent.
   Each upsert call in this step must exit 0 with result
   `written` or `noop` for recovery to continue. A non-zero exit (including a
   read failure that prints no result JSON) is the same terminal as a
   `protocol_error` in step 7: do not run the retry commit; report to the
   user, carrying any answers that were being written.
4. `resolved_input_cache` takes the **freshly re-read** value, never the
   in-memory one — an exit 4 means an external commit landed, which may
   have changed the candidates. This refresh is itself re-resolution
   trigger (3) above, so re-resolve before the next dispatch.
5. Update `base_revision` to the captured tip from step 1 (the `tip` of step 1's
   document).
6. Retry `commit-docs.sh` once, with the captured tip as the third argument.
7. If the retry also returns exit 4 (a second exit 4), or an upsert in step 3
   returns `protocol_error`, abort the phase and report to the user,
   including the answer object that would otherwise be lost.

An answer received from `AskUserQuestion` MUST be written to phase-state
immediately, before the next worker dispatch — otherwise a session
interruption between the two loses the answer.

### Artifact-commit exit-4 recovery

**Does not use the phase-state recovery above.** A worker's Markdown/HTML
output body is held in neither the worker result nor phase-state (digest
only — see Size management), so it cannot be replayed after the
refresh. The conflict this handles:

1. a worker writes its artifact and returns;
2. scope verification and artifact verification succeed;
3. a concurrent `merge-task.sh` advances the integration branch;
4. the `commit-docs.sh` call committing the artifact returns exit 4.

Fixed order — **the `discarded_stale` record and its commit MUST precede
re-dispatch**:

1. Sync to the latest tip with `python3 {refresh_script} --feature {feature} --project-root {project_root}`, the invocation of step 1 of the Phase-state exit-4 recovery above (the artifact is lost). A non-null `stop_reason`, an exit status other than 0 or no document is the same terminal as a `protocol_error` in step 7 of that recovery: step 2 is not executed, and the phase is aborted and reported to the user.
2. Update the discarded `request_id`'s `worker_runs[]` entry to `status: discarded_stale` (a permitted transition) and increment `stale_redispatch_count` by 1 in that same `commit-docs.sh` call. Leave the top-level `status` as `dispatching` and `active_request_id` pointing at the discarded run.
3. Recompute `input_digest` and `write_policy`.
4. Update `active_request_id` to a new `request_id` and re-dispatch the worker.
5. Verify and commit the new artifact as usual.
6. Once the artifact commit succeeds, reset `stale_redispatch_count` to `0` in a **later, separate** phase-state commit — never combined with the artifact commit itself.

Step 2 MUST NOT be reordered after the re-dispatch in step 4:
`commit-docs.sh` stages entire directories (`feature-docs`,
`design-system` — `scripts/commit-docs.sh:147`), so a phase-state commit
made after re-dispatch would sweep in the new worker's **unverified**
artifact alongside the `discarded_stale` record.

If step 2's own commit returns exit 4, follow the Phase-state exit-4
recovery above (one retry) for that commit.

Falling back to staging the artifact in a temp location and re-applying it
onto the fresh tip is not used — it would require a second round of
conflict verification and leaves the worker's judgment based on stale
input.

### Consecutive retry limit

Re-dispatch caused by an artifact-commit exit 4 is capped at **one
consecutive** occurrence.

| Point | `stale_redispatch_count` |
|---|---|
| Phase start | `0` |
| First exit 4 (persisted at step 2 above) | `1` |
| Second exit 4 | Step 2 is NOT executed; the phase is set to `failed` with the counter left at `1` |
| After a successful artifact commit (step 6) | `0` |

The counter and the `discarded_stale` record are persisted in the **same**
commit at step 2 precisely so that an interruption between "record
persisted" and "counter incremented" cannot make a resumed run
misidentify a retry as a first attempt and bypass the cap.

If step 6's commit itself returns exit 4, follow the Phase-state exit-4
recovery (one retry). If that also fails, the counter stays at `1`, but the
artifact is already committed — a resume can tell the run is complete from
`artifacts` matching the on-disk digest (see Resume decision table).

When the phase is set to `failed` at the second exit 4, report that
concurrent merges are outpacing worker execution time. This cap mirrors the
phase-state commit's own one-retry rule.

## Resume decision table

Resume reads state in this order — never from memory:

1. integration branch / worktree
2. `workflow.yaml` step status
3. phase-state
4. recomputed `input_digest` vs. phase-state's `last_input_digest`, with
   the orchestrator applying the self-write substitution of
   `references/contracts/worker-envelope.md`, Rule R1, to the
   recomputation. It takes `dispatch_digest_inputs` and `self_write_set`
   from the last `worker_runs` entry whose `input_digest` equals
   `last_input_digest`, and there is no substitution when that entry lacks
   either field. Input 5 is unchanged, so the orchestrator still detects
   an edit made to a self-written artifact after its digest was recorded.
5. artifact bodies vs. their recorded digest
6. whether a patch is already applied

| phase-state `status` | Action |
|---|---|
| `initialized` | Start from the first worker dispatch |
| `dispatching` (no artifact; `active_request_id`'s run is `discarded_stale`) | Steps 1-2 of the Artifact-commit exit-4 recovery completed, interrupted before re-dispatch. If `stale_redispatch_count == 1`: recompute `input_digest` and `write_policy`, re-dispatch under a **new** `request_id` (do not increment the counter again). If `>= 2`: set the phase to `failed` |
| `dispatching` (no artifact; otherwise) | Recompute `input_digest`; if unchanged, re-dispatch with the same input; if changed, use a new `request_id` |
| `dispatching` (artifact present, no patch proposed) | Verify the artifact, then re-dispatch the worker |
| `awaiting_answers` | Re-present only the unanswered questions |
| `applying_patch` (not yet applied) | Apply only if the workflow-patch application rules are satisfied; otherwise re-dispatch the worker to regenerate the patch |
| `applying_patch` (applied; step not yet `completed`) | Verify workflow.yaml + artifacts, and re-run only the `completed` transition |
| `completed` | `workflow.yaml` is authoritative; reconcile phase-state to match |

**When `workflow.yaml`'s step is `completed` but phase-state lags behind,
`workflow.yaml` wins.**

The designer returns no workflow patch, so `design.yaml`'s `status` never
becomes `applying_patch`; the table's two `applying_patch` rows do not apply
to it.

## Size management

A phase is bounded to roughly 32 questions across however many iterations
that phase runs (a guideline, not a hard field) — exceeding it triggers the
phase's loop-termination condition.

`worker_runs[].output_digest` retains **only a digest**; the full worker
output body is never stored in phase-state.

## Batch audit record file

`feature-docs/{feature}/phase-state/batch-audit.yaml` holds the batch audit
records that no per-phase phase-state file owns, following the same
not-owned-by-one-phase exemption this document already grants
`backfill.yaml` above. One file per feature.

```yaml
schema_version: 1
feature: example-feature
records:
  - question_id: review.diff-size-gate
    packet_id: null
    answered_at: "2026-01-30T12:00:00+09:00"
    source: batch-safe-default
    answer_mode: freeform
    selected_option_ids: []
    freeform: "smallest / most reversible side effect option"
    normalized_answer: "smallest / most reversible side effect option"
    resolution_note: "gate: review phase diff-size gate; codex_consulted: true; no Codex suggestion mapped, fell through to the minimum-side-effect default"
```

`records` is a **list**, not a map: each writer appends one new element per
record, so there is no key to collide and no possibility of one record
silently overwriting another. Each element keeps the same per-field shape
as an answer record — `question_id`, `packet_id`, `answered_at`, `source`,
`answer_mode`, `selected_option_ids`, `freeform`, `normalized_answer`,
`resolution_note`. Of these, `question_id` and `resolution_note` are
defined by `references/question-packet-schema.md`'s answer object, not by
this document's `## Schema` `answers` row above (which defines only
`packet_id`, `answered_at`, `source`, `answer_mode`, `selected_option_ids`,
`freeform`, and `normalized_answer`); `resolution_note` is required on
every element here. This subsection's records cover every batch audit record that no
per-phase phase-state file owns, regardless of whether the record's gate
carries a `gate_id`; `gate_id` presence still decides which resolution
path a gate takes, per `references/question-resolution.md`. This section
states the `question_id` rule for each writer on its own authority; every
value it prescribes conforms to the `question_id` pattern
`references/question-packet-schema.md` owns (cited here, not restated).
For a gate with no `gate_id` — the review phase diff-size gate and the
per-command approval fallback — `question_id` is an identifying name of
the gate itself: `question_id` is `review.diff-size-gate` for the
diff-size gate, and `question_id` is
`command-execution.per-command-approval-fallback` for the per-command
approval fallback (the auto-approved command string itself is carried by
`resolution_note`, which `## Reporting` in `references/batch-mode.md`
already reads it from). Each resolves through `references/batch-mode.md`'s
Non-packet gates table, with `source` `batch-safe-default` or
`batch-codex-consultation`. For the one writer with a `gate_id` —
`skills/develop/SKILL.md` Step A.5's `create-spec.command-approval` gate,
the only writer here whose `source` is `batch-decision-table` —
`question_id` is `create-spec.command-approval`, that gate's own
`gate_id`, per `references/question-resolution.md` step 7's rule for an
orchestrator-opened gate with no worker packet and no worker-minted
`question_id`, resolved
through `references/question-resolution.md`'s batch resolution sequence
against `references/batch-policies.yaml`'s decision table. `question_id`
is `implement.wake-decline` for the implement wake decline record, which
is not a gate. `packet_id` is `null` for every writer here except the
relaxed route (its own bullet below states its rule), because every other
writer raises its record without a worker packet. For the other three
writers below, `source` is drawn from
`references/question-packet-schema.md`'s
closed `source` vocabulary: `batch-safe-default` when no Codex suggestion
mapped onto an option and the minimum-side-effect default was taken,
`batch-codex-consultation` when Codex's suggestion did map onto one, or
`batch-decision-table` for a record whose gate resolves through
`references/batch-policies.yaml`; the relaxed route's own bullet below
states its complete three-way mapping instead. `batch-codex-consultation`
also covers a non-packet gate whose decision the Opus escalation made,
including when the availability probe found no harness and no Codex
consultation turn ran; the value is read as naming the consultation route
and never asserting that Codex itself was consulted. `batch-safe-default`
stays the value when the minimum-side-effect option was taken. Both values
come from `references/question-packet-schema.md`'s closed vocabulary; no
value is added. No field of the per-phase `answers` shape changes.

A non-packet gate the Opus escalation decided, with no harness available and
no Codex consultation turn run, is recorded like this:

```yaml
records:
  - question_id: review.diff-size-gate
    packet_id: null
    answered_at: "2026-01-30T12:05:00+09:00"
    source: batch-codex-consultation
    answer_mode: freeform
    selected_option_ids: []
    freeform: "continue the review on the full changed-file list"
    normalized_answer: "continue the review on the full changed-file list"
    resolution_note: "gate: review phase diff-size gate; Codex was not consulted (no harness was available); the Opus escalation ran; its reasoning: the review step only reads the changed files, so continuing on the full list leaves no side effect to undo"
```

Four writers append to this file, each at resolution time:

- `references/batch-mode.md`'s Non-packet gates table: the review phase
  diff-size gate and the per-command approval fallback each append one
  entry, with `resolution_note` naming the gate site, the options
  considered, the choice, whether Codex was consulted, and whether the
  Opus escalation ran, together with its reasoning. Inside a phase
  step, the entry is committed by the step's next existing
  `commit-docs.sh` call, the same reach-point every other in-step writer
  below uses. The per-command approval fallback can also fire outside any
  phase step (Step 0 / Step A / Step A.5, before that run has made any
  `commit-docs.sh` call yet); there, the writer commits its own entry
  itself, immediately, via the same `commit-docs.sh` path Step A.5's
  batch branch below already uses for the same reason — an uncommitted
  record at that point would otherwise be destroyed by
  `references/implement-phase.md` I.2.b step 2's
  `git -C {integration_worktree} reset --hard`, which is exactly the loss
  this file exists to prevent.
- `references/implement-phase.md` Step I.2.b step 3: the wake phase appends
  one entry per declined `files` deviation, with `resolution_note` naming
  the `task_id` and which of the three evidence parts was missing or
  unresolved. Committed by Step I.2.b step 3's own wake commit.
- `skills/develop/SKILL.md` Step A.5's batch branch: when it auto-approves
  a command string without a human confirmation, it appends one entry
  recording the command string, with `resolution_note` naming the command
  and the basis for the auto-approval. Since this can happen before any
  step has made its own commit, Step A.5's batch branch commits the entry
  itself immediately, via the same `commit-docs.sh` path every other writer
  here uses.
- `references/question-resolution.md`'s batch resolution sequence: the
  relaxed route appends one entry for every resolution it reaches, whether
  the mapping came from the consultation, from the Opus escalation, or from
  the minimum-side-effect fallthrough. `question_id` is the question's own
  `question_id` when a worker packet exists, and the gate's own `gate_id`
  when the gate was orchestrator-opened with no worker-minted identifier —
  both conform to the `question_id` pattern
  `references/question-packet-schema.md` owns. `packet_id` is `null` in the
  orchestrator-opened case and the worker packet's own `packet_id` when a
  worker packet exists. `source` covers all three paths this route can
  take, drawn from the existing closed vocabulary with no new value
  minted: `batch-codex-consultation` when the consultation route
  produced the mapping — its consultation turns or its single
  escalation, the value naming the route and never asserting that Codex
  itself was consulted — and `batch-safe-default` when the
  minimum-side-effect branch was taken. `resolution_note` names the gate,
  the option chosen, the options not chosen, the discussion's key points,
  whether Codex was consulted, and
  whether the Opus escalation ran, together with its reasoning. Committed
  by the enclosing phase step's next existing `commit-docs.sh` call, the
  same reach-point the writers above use — no new commit is created for it.

Records are append-only: an existing element of the `records` list is
never rewritten or removed. Every writer above states its own commit
reach-point, so an appended record
never stays uncommitted; a writer's own commit is never itself the reason
to create a commit that would not otherwise happen, except for Step A.5's
immediate commit stated above and the per-command approval fallback's
immediate commit when it fires outside any phase step, stated above.
`references/batch-mode.md`'s audit-item
source map and `references/implement-phase.md`'s wake "Batch mode"
paragraph both read this file; it introduces no change to any per-phase
phase-state file's schema.

## tier decision persistence

`feature-docs/{feature}/phase-state/tier.yaml` holds the tier decision
`skills/develop/SKILL.md` Step A's tier-decision procedure makes, following
the same not-owned-by-one-phase exemption this document already grants
`backfill.yaml` above (see "## File layout"). One file per feature.
`scripts/tier.py record` is the writer: it writes the record from the result
of `scripts/tier.py decide`, and the orchestrator never writes this file
itself. `scripts/tier.py leave-direct` changes a recorded `direct` to
`minimal`, and is the only change made to an existing record.

```yaml
schema_version: 2
feature: example-feature
tier: reduced
bases:
  - basis: description_only
    score: {...}
    observed_at: "2026-01-30T12:00:00+09:00"
  - basis: description_plus_code
    score: {...}
    observed_at: "2026-01-30T12:00:05+09:00"
pre_survey_estimate: {...}
decided_at: "2026-01-30T12:00:10+09:00"
fallback_reason: "fallback_matrix:jev_unusable: ..."
```

Every field:

| Field | Meaning |
|---|---|
| `schema_version` | Format version. Currently `2`. See "schema_version 1 compatibility" below for a record written before this task. |
| `feature` | Feature name, matches `feature-docs/{feature}/`. |
| `tier` | The decided tier: `full` \| `reduced` \| `minimal` \| `direct`. |
| `bases` | Always present, may be empty. Ordered list with one entry per judgement-skill call that was made and usable: the `description_only` entry always precedes the `description_plus_code` entry when both are present; an entry is absent when its call was not made or was unusable. Each entry: `basis` (one of `references/tier-rules.yaml`'s `decision_basis` values, cited here, not restated), `score` (the judgement skill's score object, verbatim; its member definitions belong to `references/tier-rules.yaml`, cited here, not restated), `observed_at` (when that reading was observed). |
| `pre_survey_estimate` | Present only when the Codex pre-survey was usable; absent when it was not run or was unusable. The Codex readonly pre-survey's output, echoed verbatim; its member definitions belong to `references/tier-rules.yaml`, cited here, not restated. |
| `decided_at` | When the tier itself was decided. |
| `fallback_reason` | Present only when the decision was not made by a threshold row -- i.e. the evaluator's `decided_by` value does not start with `threshold_rows:`. Carries that `decided_by` value together with its reason text. |

Written by `scripts/tier.py record` immediately after the decision, before
anything else, and committed via `commit-docs.sh` (no script change needed —
see "## File layout" above, which already grants this file the same
exemption). A resume that finds this file present reads it and reuses the
recorded decision rather than re-running the tier-decision procedure.

**schema_version 1 compatibility**: an existing `tier.yaml` record at
`schema_version: 1` predates `fallback_reason` and spells the bases entry's
`score` member `probabilities` instead. Such a record remains valid on
resume: it is reused as-is, without re-decision and without rewriting.

`workflow.yaml`'s `tier` / `tier_decision` (`references/workflow-schema.md`)
becomes the authoritative tier value once create-spec transcribes this
record into it, but `tier.yaml` itself is not deleted at that point: the
retrospect phase (`skills/develop/SKILL.md`, retrospect フェーズ) reads its
`bases` and `pre_survey_estimate` for its own tier-decision signal, so the
file is retained for the whole run rather than becoming moot at
transcription the way `backfill.yaml` does.

How `bases` is transcribed into `tier_decision.confidence`, including a
basis whose score lacks buckets, is owned by the Tier-decision record
mapping table in `references/phases/create-spec-phase.md`. It is cited
here, not restated.

## tier upgrade completion record

`feature-docs/{feature}/phase-state/tier-upgrade.yaml` holds the completion
record `skills/develop/SKILL.md`'s tier-upgrade procedure writes once
create-spec / design / create-plan re-execution under the upgraded tier has
completed, following the same not-owned-by-one-phase exemption this document
already grants `backfill.yaml` above (see "## File layout"). One file per
feature.

```yaml
schema_version: 1
feature: example-feature
from_tier: reduced
to_tier: full
regenerated_at: "2026-01-30T12:30:00+09:00"
consumed: false
```

Every field:

| Field | Meaning |
|---|---|
| `schema_version` | Format version. Currently `1`. |
| `feature` | Feature name, matches `feature-docs/{feature}/`. |
| `from_tier` | The tier the run was upgraded from: `full` \| `reduced` \| `minimal`. |
| `to_tier` | The tier the run was upgraded to: `full` \| `reduced` \| `minimal`. |
| `regenerated_at` | When create-spec / design / create-plan re-execution under `to_tier` completed. |
| `consumed` | Written `true` by `references/rework-task-synthesis.md` §8a, at the point its `append_rework` patch lands. |

This is a **different record** from the `spec_change` row's `consumed` /
`replan_authorized` flag pair above and must never be conflated with them:
they are separate files with separate writers and readers.

The tier-upgrade procedure is this record's **only writer**, writing it once
after re-execution completes with `scripts/tier.py upgrade-complete`.
`references/rework-task-synthesis.md` §8a is this record's **only reader**,
and the only party that sets `consumed: true`, at the point its
`append_rework` patch lands.

Written and committed via `commit-docs.sh` under the same discipline "##
tier decision persistence" above states for `tier.yaml` (no script change
needed — see "## File layout" above, which already grants this file the
same exemption).

## Legacy feature compatibility

An existing `workflow.yaml` created before this phase-state model has no
`phase-state/` directory. Handling is fixed:

| Upstream step state | phase-state | Behavior |
|---|---|---|
| `create-spec` / `create-plan` both `completed` | absent | **Do not require phase-state.** Continue `implement` onward on the new flow |
| `create-spec` or `create-plan` is `in_progress` / `pending` | absent | Restart that phase on the new flow. Treat the existing REQUIREMENTS.md / SPEC.md / IMPLEMENTATION.md as a write-policy digest mismatch: interactive asks whether to overwrite; batch uses `preserve_and_reuse` and continues with the existing document as authoritative |
| any | present | Ordinary resume (Resume decision table, above) |

### project.design_system backfill

An existing `workflow.yaml` without `project.design_system` is backfilled,
because the orchestrator never explores for it outside this procedure (see
"resolved_input_cache" above — resolution reads `workflow.yaml` only, it
never searches at dispatch time).

**Placement inside develop's Step B.** Step B normally runs "select the
first incomplete step → set it `in_progress` → execute the phase" — except
for `create-plan`, which `skills/develop/SKILL.md` Step B exempts from that
update (that document owns the exemption and its rationale; not restated
here). Backfill is inserted **between the first and second of those**:

1. Read `workflow.yaml` and select the first incomplete step.
2. If the selected step is `design` or `create-plan` and
   `project.design_system` is unset, run backfill **before** setting the
   step `in_progress`.
3. After backfill completes, **re-read `workflow.yaml` and restart step
   selection from step 1**.
4. If backfill is unnecessary (or already done), proceed with Step B's
   normal sequence for the selected step and execute the phase as normal —
   `skills/develop/SKILL.md` Step B decides whether that sequence sets the
   step `in_progress` (it does for every step except the `create-plan`
   exemption above).

**Why not set `in_progress` first**: if the session ends while the backfill
question is unanswered, a step stuck `in_progress` with no phase-state
would be unrecoverable by the Resume decision table above.

A feature past both `design` and `create-plan` (e.g. only `implement`
onward remains) never runs this backfill.

**Interrupted backfill**: if the backfill question is answered but the
session ends before the `workflow.yaml` commit, the answer is lost (this
procedure has no phase-state of its own to persist it in). Resume re-asks
the same question — a single selection, so re-asking is cheap enough that
no dedicated persistence is added. This loss is scoped to the **answer**
only, and is an accepted trade-off about it; the **discovery result** that
produced the candidates being asked about is a separate concern, persisted
as described next, and is not re-run on resume.

### Backfill discovery persistence

Step 1 of the backfill procedure below dispatches the analyst before
`design` or `create-plan`'s own phase-state necessarily exists — the
backfill runs ahead of both — so its discovery result has no phase file of
its own to live in. It is written to
`feature-docs/{feature}/phase-state/backfill.yaml` immediately after step 1
completes, via `commit-docs.sh`, before step 2 or step 3 asks or decides
anything:

```yaml
schema_version: 1
feature: example-feature
design_system_candidates:
  generation_digest: sha256:...
  paths:
    - src/design-system/tokens.ts
  digests:
    src/design-system/tokens.ts: sha256:...
  truncated: false
```

Same fields as a `resolved_input_cache` entry (`generation_digest`, `paths`,
`digests`, `truncated`) — it is the same kind of derived value, just kept
outside any single phase-state file because backfill is not owned by one
phase.

An **ordinary resume** that finds `backfill.yaml` present and
`project.design_system` still unset reuses its `design_system_candidates`
rather than re-dispatching the analyst, and proceeds directly to step 2
(interactive) or step 3 (batch) below — the discovery itself is not
repeated. `backfill.yaml` becomes moot once `workflow.yaml` carries
`project.design_system`, since that field — not the file's presence — is
backfill's own once-only guard (see below); step 4 MAY delete
`backfill.yaml` in the same `commit-docs.sh` call that writes
`workflow.yaml`, but leaving it in place is harmless.

**Backfill procedure:**

1. Dispatch `requirements-analyst` with `analysis_mode:
   design_system_detection` to get `design_system_candidates`, then persist
   it as described above.
2. interactive: present the candidates under gate ID
   `create-spec.design-system`; ask for `kind` and `paths` even when there
   are zero candidates (forcing an explicit `none`).
3. batch: follow `batch-policies.yaml`'s `create-spec.design-system` entry
   (top candidate → `project_native`; none → `none`).
4. Write the resolved value to `workflow.yaml` and commit via
   `commit-docs.sh` with message `docs({feature}): backfill design_system`.
5. Backfill itself never re-checks the cross-product and never returns to
   step 2 or any earlier step. `references/contracts/designer-contract.md`
   owns the `project.design_system.kind` × token-existence table that
   performs this check; it runs at the next step entry — the first
   `design` or `create-plan` execution after this commit, per
   `references/phases/create-plan-phase.md`'s preconditions — not inside
   backfill. That table's two abort rows resolve to distinct outcomes
   there (one opens the reclassification gate, the other aborts dispatch
   outright and waits for the user); this procedure does not restate them.

Backfill runs **at most once** per feature; afterward the ordinary
resolution rule applies.

### Format-version compatibility

**Unknown `schema_version`**: if a phase-state file's `schema_version` is
not the value this document defines (currently `1`; anything greater is
unknown), abort and report a plugin version mismatch. Do not attempt to
interpret an unknown schema.

**Pre-change record compatibility**: `origin_kind` / `origin_id` becoming
mandatory on `spec_change`, and `classification` becoming the append-type
list defined above, were both destructive shape changes to a record this
document already owned; neither one moved `schema_version`.

1. A record written before either change is not an unknown version: it is
   still read as `schema_version: 1`, the same as any other record, and
   never triggers the abort above.
2. Being read as the current version does not make a pre-change record's
   own shape usable. Its `spec_change` — missing the origin pair
   (`references/rework-task-synthesis.md` Invariant 6, cited here, not
   restated) — is refused at the point of use: the requirement that
   `origin_kind` / `origin_id` be present and non-empty already fails
   closed on an absent or empty pair wherever it is checked. That failure
   is diagnosed here as **pre-change spec-change shape**, distinguishing a
   record that predates the pair from one that is simply missing an
   unrelated field. A pre-change `classification` entry — not the
   append-type list defined above — is refused on the same terms,
   diagnosed as **pre-change classification shape**.
3. The remedy for `spec_change` is the guarantee this document already
   states above (see "ID uniqueness and idempotency"): rework's
   spec-change transition replaces the record wholesale on its next
   occurrence, so a well-shaped record supersedes the pre-change one and
   re-entry is restored. `classification`'s own append semantics (see the
   field table above) are its remedy: a pre-change entry is never
   rewritten, but every subsequent gate pass still appends a new,
   well-shaped entry, so no later read ever depends on an earlier entry's
   shape.
4. Neither refusal is silent: each states its reason — the named
   diagnostic above — and its remedy, so an in-flight rework record is
   never left silently non-re-enterable.

This is a compatibility rule, not a migration: `schema_version` stays
unchanged, and no value for a missing pair is ever synthesized.
