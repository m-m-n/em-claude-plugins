# Threat Model: worker-scope-verify-script

## Verdict
threats-identified

## Rationale

Inspected: SPEC.md (FR1-FR8, NFR1-NFR5, Security Considerations),
REQUIREMENTS.md, and the procedure the two new scripts replace
(`em-workflow/references/phases/create-spec-phase.md` "Scope verification",
`em-workflow/references/phases/create-plan-phase.md` section 8,
`em-workflow/skills/develop/SKILL.md` design step 4-5,
`em-workflow/references/contracts/worker-envelope.md` Rule R1). Tier: full.
The task domains `input-handling` and `external-io` (task0001, task0002)
and `data-persistence` (task0004) set deep depth for both boundaries.

The feature is the containment control for dispatched workers. A dispatched
worker is an LLM subagent restricted by `write_policy`, guard hooks and the
permission system; an attack by it that gets past those restrictions is not
excluded under the attacker-input condition of
`em-workflow/references/review-protocol.md`, so the worker is the attacker
of both boundaries below. The orchestrator itself runs with the user's
privileges and is not counted as an attacker.

Existing limits of the replaced procedure that this feature keeps unchanged
(NFR1) and does not model as new threats: writes to `.gitignore`d paths are
invisible to the clean check and the change set; a write outside the
worktree through a path the containment check did not see is not detectable
after the fact (the pre-dispatch containment check is the primary control);
the exclusivity assumption is not enforced by a lock.

Domain consistency: task0003 declares only `api-contract`; task0004's
`data-persistence` files appear under TB-2's Boundary files.

## Trust Boundaries

### TB-1: Worker-written worktree state and declared paths into the scope judgment
Crossing: the files, symlinks, modes and index entries the dispatched worker
leaves in the integration worktree, and the `written_artifacts` paths and
`other_feature_doc_fixes` it declares in its result, read by
`scope-verify.py compare` and by `worker-return.py`'s recheck.
Supplied by: the dispatched worker.
Boundary files: em-workflow/scripts/scope-verify.py, em-workflow/scripts/worker-return.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | The worker changes a path its write_policy does not permit (an existing non-target file, a new file outside every allowed root, a deletion, a `preserve` target, a `regenerate` target without its source, an undeclared `amend_other_feature` change) or writes without declaring, and the result is still adopted (FR2, FR6) | TM-1 | `compare` judges every changed path against the targets, their actions and segment-contained roots, requires the changed set to equal the declared set, and reports each violation with its removal kind; `worker-return.py` returns `scope_violation` (or `stale` when HEAD moved) with a null `phase_state_write`; the orchestrator removes the violations and never adopts the result | task0001 AC-4, task0002 AC-2, task0003 AC-3, task0004 AC-3 | VERIFICATION.md TM-1 |
| Elevation of privilege | The worker escapes containment through path forms: a symlink at the root or at any segment of a written path, an absolute path, a `..` segment, a NUL, or two paths that differ only by case and collide on a case-insensitive filesystem (FR1, FR2) | TM-2 | `snapshot` refuses unsafe targets and roots before dispatch; `compare` treats a symlink segment, an unnormalizable declared path and a case-only collision as violations | task0001 AC-2, task0001 AC-5 | VERIFICATION.md TM-2 |
| Tampering | The worker removes or changes existing keys of `design-system/tokens.yaml`, or rewrites the existing text of the minimal-tier `TASK.md` or appends a heading, under an `extend_only` target (FR3) | TM-3 | `compare` applies the YAML key-path rule and the Markdown exact-prefix and no-heading rule against the baselines recorded in the snapshot; an uncomparable YAML baseline or new content makes any change a violation | task0001 AC-6 | VERIFICATION.md TM-3 |
| Tampering | A self-write path is changed after `compare` observed it, so the recorded artifacts and self-write set describe content that was never verified (FR4) | TM-4 | `worker-return.py` re-reads each self-write path's blob id, mode and file type and compares them with the change-set entry; a mismatch, a read failure or a path missing from the change set makes the result `stale` with a null `phase_state_write` | task0002 AC-5 | VERIFICATION.md TM-4 |

### TB-2: Orchestrator-written JSON documents outside the worktree into the scripts
Crossing: the write-policy document, the snapshot document, the post-return
document and the `worker-return.py` input document, written by the
orchestrator outside the integration worktree and read by the scripts; the
snapshot document stays on disk for the whole dispatch window. Path strings
that originate in the worker result, or in file names the worker created,
reach the scripts' subprocess arguments.
Supplied by: the orchestrator; the dispatched worker can also write the
snapshot document during the dispatch window, because a location outside
the worktree is covered neither by `write_policy` nor by the cross-repository
write guard, and it chooses the file names and the `written_artifacts` path
strings.
Boundary files: em-workflow/scripts/scope-verify.py, em-workflow/scripts/worker-return.py, em-workflow/references/phases/create-spec-phase.md, em-workflow/references/phases/create-plan-phase.md, em-workflow/skills/develop/SKILL.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The worker rewrites the snapshot document during the dispatch (wider roots or targets, another pinned SHA, altered extend_only baselines) so that `compare` accepts out-of-scope writes (FR1, FR2) | TM-5 | `snapshot` emits `snapshot_digest`; the orchestrator writes the post-return document only after the worker returned and copies the digest into it; `compare` exits 2 when the snapshot's normalized digest differs or the digest is missing, `worker-return.py` then exits 2, and the orchestrator stops the phase without adopting the result | task0001 AC-7, task0002 AC-7, task0003 AC-4, task0004 AC-4 | VERIFICATION.md TM-5 |
| Elevation of privilege | A worker-chosen path string (a file name beginning with `-`, or holding a quote, a line break or NUL) is read as an option or interpreted by a shell when a script passes it to git or to a sibling script (FR4, NFR3) | TM-6 | Both scripts start subprocesses from argument lists without a shell; every path given to git follows an end-of-options separator and git's path output is read in NUL-separated form; sibling scripts that define no options receive paths verbatim; `worker-return.py` keeps a written path holding a single quote, a line break or NUL out of every command and reports it as an artifact-validation failure (the quoting rule of `references/artifact-digest.md`) | task0001 AC-7, task0002 AC-4 | VERIFICATION.md TM-6 |
