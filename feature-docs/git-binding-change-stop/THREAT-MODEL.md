# Threat Model: git-binding-change-stop

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR7, NFR1-NFR3) and REQUIREMENTS.md; the `snapshot` and
`compare` subcommands of `em-workflow/scripts/scope-verify.py` (the git binding
record and its check); step 2 of `em-workflow/scripts/worker-return.py`; the
removal step of `em-workflow/references/phases/create-spec-phase.md` ("Scope
verification", "Post-dispatch comparison", step 3), which the feature reuses for
the cleanup. Tier: full. The domains `input-handling` (task0001, task0002),
`data-persistence` and `external-io` (task0004, task0005) set both boundaries
below to deep.

The feature narrows one fail-closed exit (`compare`'s exit 2 on any git binding
difference) into a non-adopting stop for one kind of difference, and sends the
unadopted change set into the orchestrator's cleanup. Two boundaries carry
realistic threats: the git control state that other processes can change during
the dispatch (TB-1), and the worker-chosen path names that reach the cleanup's
commands (TB-2). Who counts as an attacker follows the attacker-input condition
of `references/review-protocol.md`, `## Severity`: the dispatched worker is a
process restricted by the permission system, the guard hooks and the scope
verification itself, so an attack by which it gets past them is counted.

Residual exposure, not mitigated by this feature: configuration content that
FR1 tolerates can itself define commands that git runs, or change where git
reads the worktree (for example a filter driver, a signing program or the
work-tree location). Once such content is tolerated, the git commands that run
later in the same turn read it: `compare`'s reads of the worktree, the cleanup's
restore and the `commit-docs.sh` commit. The same configuration is read by every
git command the orchestrator runs after any stop, and by the next run, before
this feature as well: the earlier exit 2 never removed it, and NFR3 keeps the
scripts from reverting it. SPEC.md does not limit FR1's tolerance by
configuration key, so no mitigation is written for this; it is carried as an
open question in IMPLEMENTATION.md.

## Trust Boundaries

### TB-1: Git control state changed by another process during the dispatch
Crossing: the git configuration files, the hooks and the hooks directory, the exclude and attributes files, the replace refs, `core.ignorecase` and the HEAD reference, changed between the pinned snapshot and `compare` by a process other than the orchestrator, into `compare`'s scope verdict, and from it into the orchestrator's decision to adopt the worker's result
Supplied by: the dispatched worker subagent (restricted by the permission system, the guard hooks and the scope verification); another em-workflow run or git process of the same user that shares the common git directory
Boundary files: em-workflow/scripts/scope-verify.py, em-workflow/scripts/worker-return.py, em-workflow/references/phases/create-spec-phase.md, em-workflow/references/phases/create-plan-phase.md, em-workflow/skills/develop/SKILL.md, em-workflow/references/phase-state.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A difference other than the content of a configuration file that exists at both times (a hook or its owner-execute bit, the hooks directory, an exclude or attributes file, a configuration file that appears or vanishes, a replace ref, `core.ignorecase`, the `.git` binding, the HEAD reference) is let through as a tolerated difference, so `compare` judges the worker's changes under other ignore, attribute, case or hook rules and misses one of them (FR1, NFR1) | TM-1 | `compare` tolerates exactly the FR1 condition. It judges it from the configuration-file classification and the `core.ignorecase` value that the snapshot records inside its digest-covered `snapshot` member, before it reads any change. Every other difference keeps exit 2 with nothing on stdout | task0001 AC-2, AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Tampering | A result whose change set was computed under a configuration other than the snapshot's is adopted, or a `compare` output that lacks the member is read as "no change": an artifact, a `self_write_set`, a workflow patch or a step status is recorded from it (FR2, FR3, NFR2) | TM-2 | `worker-return.py` decides `binding_changed` before `head_moved` and the violations. It stops with null `self_write_set` and `phase_state_write` and runs no later step, and it exits 2 when the member is missing or not a boolean. Every `compare` site adopts nothing from such a result and records only the run's `failed` status and the `active_request_id` reset | task0002 AC-1, AC-2, AC-3, AC-4; task0004 AC-2; task0005 AC-1, AC-3, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-2 |

### TB-2: Worker-chosen paths reaching the cleanup of an unadopted result
Crossing: the paths in `violations` and `rollback` of a `binding_changed` result, which are file names the worker created or changed, into the commands the orchestrator runs to restore them or move them aside
Supplied by: the dispatched worker subagent, whose output can be steered by untrusted text it read
Boundary files: em-workflow/references/phases/create-spec-phase.md, em-workflow/references/phases/create-plan-phase.md, em-workflow/skills/develop/SKILL.md
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A crafted path in the change set of a `binding_changed` result (a shell metacharacter, a symlinked parent directory) makes the cleanup run an unintended command, or restore or move something outside the integration worktree (FR3, FR4) | TM-3 | The cleanup runs only the existing removal step of `create-spec-phase.md`, with its path quoting rule and its parent check. Each of that step's abort conditions (a `retain` or `unstage` item, a quoting failure, a parent-check failure, `gio` unavailable) keeps its existing abort, and the dedicated stop is not used then. No other removal route is written | task0004 AC-3; task0005 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-3 |
