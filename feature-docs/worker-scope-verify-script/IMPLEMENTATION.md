# Implementation Plan: worker-scope-verify-script

## Overview

Move the layer 4 scope verification and the return-time comparison of a
worker dispatch out of orchestrator prose into two scripts,
`em-workflow/scripts/scope-verify.py` (snapshot / compare) and
`em-workflow/scripts/worker-return.py` (one call per return), and shrink the
three prose sites (create-spec "Scope verification", create-plan section 8
and lines 25-32, the develop skill's design step 4-5) to calls of those
scripts. Every judgment stays what the replaced prose decides (NFR1).

## Technology Stack

- **Language**: Python 3, standard library, run with `python3` like every
  other script under `em-workflow/scripts/`.
- **PyYAML**: already required by `validate-worker-output.py` and
  `phase-state.py`; used only for the `design-system/tokens.yaml`
  extend_only comparison. No new dependency is introduced, so no license
  line is added.
- **git**: read-only queries of the integration worktree (HEAD, index,
  working tree, untracked set, blob ids).

## Layer Structure

| Layer | Members | Responsibility | May call |
|---|---|---|---|
| Orchestrator procedure (documents) | `create-spec-phase.md` "Scope verification", `create-plan-phase.md` section 8 and lines 25-32, `skills/develop/SKILL.md` design step 4-5 | Writes the JSON input documents, runs the scripts, acts on their results: violation removal, stale handling, the phase-state write, layer 7 | the two new scripts, `phase-state.py` |
| Return script | `worker-return.py` | Runs the return-time steps in the fixed order and classifies the outcome | `scope-verify.py compare`, `self-write-digest.py`, `validate-worker-output.py`, `artifact-digest.py`, read-only git |
| Scope script | `scope-verify.py` | Clean check, containment check, snapshot record, change set, scope judgment | read-only git only |
| Existing scripts | `self-write-digest.py`, `validate-worker-output.py`, `artifact-digest.py` | Unchanged judgment and CLI (NFR4) | — |

Dependencies point downward only. `scope-verify.py` never calls
`worker-return.py`; neither new script calls `phase-state.py` or writes a
phase-state file.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| `scope-verify.py snapshot` | Clean check, pre-dispatch containment check, snapshot record | Invocation `python3 scope-verify.py snapshot --worktree P --write-policy J`. P is the integration worktree root (the project root for every path rule). J is a JSON document written outside the worktree with members `targets` (the dispatch's `write_policy.targets` entries verbatim) and `allowed_write_roots`. Exit 0: stdout is one object with exactly two members, `snapshot` (opaque to everyone except `compare`) and `snapshot_digest`. Exit 1: refusal (dirty worktree or containment failure); stdout is one object `{refusals: [{path, reason}]}`; nothing is cleaned. Exit 2: usage, input or execution error; nothing on stdout. | task0001 (implements), task0003, task0004 (document the call) |
| `snapshot_digest` | Integrity anchor of the snapshot document between dispatch and return | `sha256:` followed by 64 lowercase hex digits, the sha256 of the `snapshot` member serialized with Rule R1's normalization procedure (`references/contracts/worker-envelope.md`). The orchestrator writes the whole snapshot stdout object as the snapshot document S and keeps `snapshot_digest` for the post-return document. | task0001, task0002, task0003, task0004 |
| Post-return document (the written-artifacts document) | Input of `compare`, written by the orchestrator only after the worker has returned | JSON object: `snapshot_digest` (required, copied from the snapshot stdout); `written_artifacts` (required list copied verbatim from the worker result: each element is a path string or an object whose string `path` member is the path; other members are ignored); `other_feature_doc_fixes` (create-plan only, the result's `payload.other_feature_doc_fixes` list of `{path, change, reason}`; absent elsewhere). A null or absent `written_artifacts` is the empty list. Every declared path is normalized by one rule that `compare` and `worker-return.py` both apply: an absolute path is made relative only when its real path lies inside the worktree root; empty and `.` segments are dropped; equal normalized paths are one path, kept at its first occurrence. A path that is empty after normalization, holds NUL, has a `..` segment or is absolute outside the root is unusable: `compare` reports it as a violation with removal `none`, and `worker-return.py` reports it as `unsafe_path`. | task0001, task0002, task0003, task0004, task0010 |
| `scope-verify.py compare` | Change set and scope judgment | Invocation `python3 scope-verify.py compare --snapshot S --written-artifacts J2`. Precondition: the normalized digest of S's `snapshot` member equals J2's `snapshot_digest`; otherwise exit 2. Exit 0 (no violation) or 1 (violations): stdout is one object `{ok, head_moved, violations, change_set}`; `ok` is true exactly when `violations` is empty; `head_moved` is true when the worktree's current HEAD differs from the pinned SHA; `violations` items are `{path, reason, removal}`; `change_set` items are `{path, kind, blob_id, mode, file_type}`; both lists sorted by path. Exit 2: error, nothing on stdout; a change during the window to the git control state the worktree uses (configuration, exclude and attributes files, hooks) or to the reference HEAD points at is an exit 2 as well. | task0001 (implements), task0002 (calls), task0003 (documents), task0006 (extends exit 2) |
| `removal` values | What the orchestrator must undo for one violation | `tracked`: the path exists in the pinned tree; restore index and working tree from the pinned blob. `untracked`: the path is absent from the pinned tree and from the index, and was not ignored under the ignore rules in effect at the snapshot; move it aside with the trash tool. `staged`: the path is absent from the pinned tree but has an index entry; remove that index entry, so that the index matches the pinned tree for the path, and move the working-tree file aside with the trash tool; without the trash tool nothing is removed or moved, as for `untracked`. `retain`: the path is absent from the pinned tree and was ignored under the ignore rules in effect at the snapshot, so it may predate the dispatch; nothing is moved, removed or restored for it, and the orchestrator lists it in its abort report. `none`: nothing in the worktree to undo (for example a path declared in `written_artifacts` that did not change). Precedence when several apply: `retain`, then `staged`, then `tracked` or `untracked`. | task0001, task0003, task0004, task0005, task0006, task0012 |
| Observed entry state | The post-dispatch state recorded per change-set entry and re-read by the recheck | `file_type`: `file` (regular file), `symlink`, or `absent` (nothing at the path, or an entry that is neither a regular file nor a symlink). `mode`: `100755` for a regular file whose owner-execute bit is set, `100644` for any other regular file, `120000` for a symlink, null when absent. `blob_id`: the git blob id of the file bytes, or of the link text for a symlink (the link is never followed), null when absent. `kind`: `created` (absent from the pinned tree, present now), `deleted` (present in the pinned tree, absent now), `modified` (present in both, with a different working-tree state or index entry). | task0001 (produces), task0002 (recheck compares) |
| `worker-return.py` | The whole return-time comparison in one call | Invocation `python3 worker-return.py INPUT`, exactly one argument, the path of one JSON input document written outside the worktree; no options. Input members: `worktree`, `snapshot` (path of S), `written_artifacts_document` (path of J2), `dispatch_digest_source`, `current_digest_source`, `input_digest` (dispatch-time), `write_policy` (the dispatch envelope's object), `allowed_write_roots`, `validator_args` (null, or an object mapping a validator long-option name without dashes to its string value, with `dry-run-apply` mapped to true; `digest-source` is not allowed), `worker_run` (the run's `worker_runs` entry as it is to be stored on return; its `request_id` is the `produced_by` of every artifact record). Exit 0: stdout is one object `{verdict, stale_reasons, violations, self_write_set, validator_failure, artifact_validation_failure, phase_state_write}`. Exit 2: usage or input error, or a step failure the contract does not classify (a `compare` exit 2 included); nothing on stdout, reason on stderr. | task0002 (implements), task0004 (documents) |
| `phase_state_write` | Records the orchestrator stores after an accepted return | Null unless `verdict` is `ok` and both failure fields are null. Otherwise an ordered list of records, each passable unchanged as the record document of `phase-state.py upsert`: one `{kind: artifact, entry: {path, sha256, produced_by}}` per distinct normalized `written_artifacts` path (the post-return document's normalization) in first-occurrence order, then one `{kind: worker_run, entry}` whose entry is `worker_run` plus `self_write_set`. With empty `written_artifacts` only the `worker_run` record is present. Each `sha256` is the layer 5 `Calculation` value for the path, present only when it equals the sha256 of the bytes that the return-time recheck read from the path in the same read that gave the blob id it compared; otherwise the verdict is `stale` and the member is null. The whole list is stored with one `phase-state.py upsert-many` call. | task0002, task0004, task0010, task0011 |
| `phase-state.py upsert-many` | Stores a list of records in one validated file replacement | Invocation `python3 phase-state.py upsert-many --file F --records J`. J is a JSON document written outside the worktree: an object whose only member `records` is a non-empty list, each element shaped as the record document of `upsert`. The records are applied in list order to one in-memory candidate under `upsert`'s identity, idempotency and status-transition rules; the final candidate is validated once and the file is replaced once. Result on stdout, exit 0: `written` when at least one record changed the candidate, `noop` when every record restates stored content, `protocol_error` when any record is a protocol error or the final candidate fails validation, with the file untouched. Exit 1 and exit 2 mean what they mean for `upsert`, with the file untouched. `upsert` itself is unchanged. | task0011 (implements and documents), task0010 (its output feeds it) |

### Shared test files

`tests/test_phase_protocols.py`, `tests/test_artifact_digest_docs.py` and
`tests/test_self_write_digest_docs.py` are listed by both task0003 and
task0004. Each task edits only the test classes whose assertions read a
document that task edits:

- task0003 owns the classes that read `create-spec-phase.md` or
  `worker-envelope.md` (in `test_phase_protocols.py`:
  `TestScopeVerificationCleanPreconditionAndChangeSet`,
  `TestScopeVerificationPathRulesAndTrash`,
  `TestScopeVerificationSnapshotCost`,
  `TestScopeVerificationPreDispatchContainment`,
  `TestScopeVerificationCandidateDerivedEnumeration`; in
  `test_artifact_digest_docs.py`: `TestCreateSpecPhaseWiring`).
- task0004 owns the classes that read `create-plan-phase.md` or the develop
  skill (in `test_phase_protocols.py`:
  `TestCreatePlanValidatorImplementedSubset`; in
  `test_artifact_digest_docs.py`: `TestEverySiteCitesTheOwner`,
  `TestDesignStepBranchDigestWiring`; in `test_self_write_digest_docs.py`:
  the site checks for create-plan section 8 and the design branch).
- `TestScopeVerificationOwnershipAndReference` stays unchanged; both tasks
  keep it passing.
- Neither task adds, removes or renames a module-level helper or constant
  in a shared test file; new assertions go into the task's own new test
  module.
- The review round 1 rework tasks follow the same rule. task0005 to task0009
  all change `em-workflow/scripts/scope-verify.py` and list
  `tests/test_scope_verify.py`; task0010 lists `tests/test_worker_return.py`;
  task0011 and task0012 share several document tests. Each task puts its new
  tests in its own new test module and edits a shared test file only where
  an existing assertion contradicts the behavior its plan sets.

## Conventions

- **Docstring as CLI owner**: each new script's module docstring follows
  `self-write-digest.py`'s layout (purpose, CLI contract, input document,
  member shapes, output, exit codes, isolation) and is the single owner of
  its reason and stale-reason token vocabularies. Documents cite the script
  by path and never restate a token list.
- **Output**: on exit 0 and exit 1, stdout carries exactly one JSON object
  (UTF-8, non-ASCII unescaped, trailing newline). On exit 2, stdout is
  empty. stderr carries a fixed reason text and the path concerned, never
  file content.
- **Input documents**: every JSON input document is written by the
  orchestrator with its file-writing tool to a location outside the
  integration worktree; no path taken from a document appears on a shell
  command line (NFR3).
- **Subprocesses**: argument lists only, never a shell. Every git command
  receives its path arguments after an end-of-options separator, runs with
  optional locks disabled so that no index refresh is written, and is a
  read-only query. Sibling scripts are run with the interpreter that runs
  the caller.
- **No worktree mutation** (FR5): neither script writes, deletes, moves,
  restores or stages anything in the integration worktree, and neither
  moves a ref. `worker-return.py` keeps its intermediate documents in one
  private temporary directory outside the worktree and removes it on every
  exit path.
- **Paths in JSON**: project-root-relative, `/`-separated, as git reports
  them.
- **Tests**: each test builds its own temporary git repository (fixed
  author and committer identity through the environment, no dependency on
  the user's git configuration) and never touches the real repository. A
  test module loads nothing at import time; an in-process load of a script
  turns bytecode writing off while the module body runs and restores the
  previous value afterwards, so nothing under `em-workflow/scripts/` gains a
  `__pycache__`.

## Cross-task Design Decisions

### D1: What the scripts own and what the orchestrator keeps

Scripts own the judgment: the clean check, containment, the snapshot
record, the change set, the scope judgment (extend_only rules and the
minimal-tier `TASK.md` append rule included), the self-write substitution
call, the `input_digest` comparison, the validator call, layer 5's
`Calculation`, and the return-time recheck. The orchestrator keeps
everything that changes state: violation removal, stale handling
(`create-spec-phase.md` "Stale handling" and `references/phase-state.md`),
the phase-state write through `phase-state.py upsert`, and layer 7.
`worker-return.py` is run only at the design step and at create-plan
(as-4); create-spec and rework reach `scope-verify.py` through the
create-spec "Scope verification" section they already cite. Affected:
all tasks.

### D2: The snapshot document is integrity-checked across the dispatch window

The snapshot document S stays on disk outside the worktree while the worker
runs. `compare` accepts S only when the normalized digest of its `snapshot`
member equals the `snapshot_digest` the orchestrator carries into the
post-return document, which is written after the worker returned. A
mismatch, or a missing digest, is an exit 2, so a rewritten S can never
widen the permitted scope. The normalization makes the check independent
of whitespace and key order when the orchestrator writes S. Affected:
task0001 (check), task0002 (passes S and J2 through), task0003 and task0004
(procedure).

### D3: Verdict precedence and failure fields

`worker-return.py` runs its steps in Rule R1's order. A step that makes the
verdict `stale` or `scope_violation` ends the run; later steps do not run.
`compare` with `head_moved` true gives `stale` and still returns its
violations; `compare` violations without HEAD movement give
`scope_violation`. A self-write-digest exit other than 0, an `input_digest`
mismatch, a validator `stale-input-digest` error, a recheck mismatch, and a
recheck that cannot run all give `stale`. Every other validator error (a
validator exit 2 included) goes to `validator_failure` and every layer 5
failure goes to `artifact_validation_failure`; neither changes the verdict
nor stops the later steps. The orchestrator adopts a result only when the
verdict is `ok` and both failure fields are null. For `stale` with
violations it removes the violations first and then runs stale handling;
for `scope_violation` it removes them and aborts the phase; a failure field
is handled the way each site handles that failure today; a script exit 2
stops the phase with a report. Affected: task0002, task0003, task0004.

### D4: The design step runs no validator

The design step validates no designer result with `validate-worker-output.py`
today, so it passes `validator_args: null` and `worker-return.py` skips the
validator step, leaving `validator_failure` null. create-plan passes
section 9's canonical invocation, every argument except `--digest-source`,
which `worker-return.py` supplies from the substituted digest_source.
Affected: task0002, task0004.

### D5: Documents keep their anchors

The H2 heading "Scope verification" of `create-spec-phase.md`, its
"Exclusivity assumption (normative)" subsection, the five-step post-dispatch
order with the "Stale handling" step and its reset literal, every H2 heading
of `create-plan-phase.md`, section 9 of `create-plan-phase.md`, steps 1-3
of the design branch and its batch clause stay as they are. Each dispatch
site keeps its citations of `references/artifact-digest.md`
(`Pre-dispatch verification` / `Layer 5 recording`) and of Rule R1
"Recomputation and comparison timing". Rule R1's text,
`references/artifact-digest.md`, `rework-task-synthesis.md` section 10 and
`review-phase.md` are not edited. Affected: task0003, task0004.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A script judges a case differently from the replaced prose (NFR1) | Medium | High | Boundary tests written first (FR8) for symlinks, modes and extend_only; every SPEC scenario TS-4 to TS-14 is a test; the verify phase's manual reading of the three sites |
| `worker-return.py` is written against stubs while `scope-verify.py` is built in parallel | Medium | Medium | The contracts above; task0002 adds a real-pair test that runs once both scripts sit side by side in the integrated tree |
| Many existing document tests pin the replaced wording | High | Medium | The tasks list those tests in `files`; D5 keeps the anchors most of them use |
| The orchestrator transcribes the snapshot stdout into S imperfectly | Low | Medium | D2's normalized digest: a transcription error stops the phase (fail-closed) instead of widening scope |
| A git status query refreshes and rewrites the index (FR5) | Medium | Medium | Optional locks disabled on every git call; tests compare the index file bytes before and after each run |

## Open Questions

- [ ] "Unexpected untracked files" in the clean check is read as every
      untracked path that is not ignored, so the recorded untracked set is
      empty after a passing check.
- [ ] A `deleted` path is never permitted under any action, matching the
      self-write table in which `deleted` is never a member.
- [ ] A changed path whose final segment is a symlink is a violation (the
      symlink rule covers every segment beneath the root).
- [ ] A heading line in the minimal-tier `TASK.md` append rule is an ATX
      heading line; setext underlines are not counted.
- [ ] A validator `stale-workflow-blob` error is a non-stale layer 3 error
      and goes to `validator_failure` (FR4 makes only the `input_digest`
      mismatch stale).
