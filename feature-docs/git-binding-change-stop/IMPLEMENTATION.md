# Implementation Plan: git-binding-change-stop

## Overview
When the only git binding difference after a worker dispatch is the content of
a git configuration file, `scope-verify.py compare` reports it as
`binding_changed: true` instead of exiting 2. `worker-return.py` turns that
into the verdict `binding_changed`, and the orchestrator removes the
unadopted output, records the run as `failed` and stops at the dedicated stop
point `git-binding-changed` (reason code `git_binding_changed`).

## Technology Stack
- **Language**: Python 3, standard library only, the same as the existing
  scripts. The protocol documents are Markdown.
- **Tests**: `unittest`, run by `python3 test/run-tests.py`.
- **New dependencies**: none, so there is no new license to record.

## Layer Structure

| Layer | Files | Responsibility |
|---|---|---|
| Orchestrator protocol | `em-workflow/references/phases/create-spec-phase.md` (owner of the stop rule), `em-workflow/references/phases/create-plan-phase.md`, `em-workflow/skills/develop/SKILL.md`, `em-workflow/references/phase-state.md` | What the orchestrator does with a `binding_changed` result |
| Return evaluation | `em-workflow/scripts/worker-return.py` | Turns `compare`'s output into a verdict at the design and create-plan sites |
| Scope comparison | `em-workflow/scripts/scope-verify.py` | `snapshot` before the dispatch, `compare` after the return |
| Terminal result | `em-workflow/scripts/emit-batch-result.py`, `em-workflow/references/batch-terminal-line.md` | Stop point to reason code |

Dependencies point downward only. The documents cite the scripts.
`worker-return.py` runs `scope-verify.py` as a subprocess and reads its stdout
JSON. The terminal-result layer depends on no other layer.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: `compare` output member `binding_changed` | Tells the caller that only the content of git configuration files changed during the dispatch | Pre: the snapshot digest matches, and the binding differs at most in the content of configuration files that exist at both times (FR1), with `core.ignorecase` and the HEAD reference unchanged. Post: every exit 0 or 1 output carries `binding_changed` as a boolean. It is `true` exactly when at least one such content difference exists, and `false` when the binding has no difference. `ok`, `head_moved`, `violations`, `change_set` and `rollback` are computed exactly as they would be without that difference. Every other binding difference, a `core.ignorecase` change, a HEAD reference change and a digest mismatch keep exit 2 with nothing on stdout. The script source spells the member name as a double-quoted string literal: the real-pair test guards look for that marker, as they already do for `rollback` | task0001 (produces), task0002 (consumes), task0004 (documents the direct sites) |
| C2: `worker-return.py` verdict `binding_changed` | Stops the return-time evaluation on a C1 `true` result | Pre: `compare` exited 0 or 1. Post: when `binding_changed` is missing or not a boolean, exit 2 with nothing on stdout. When it is `true`, exit 0 with verdict `binding_changed`, checked before `head_moved` and the violations. In that case `stale_reasons` is empty, `violations` and `rollback` are exactly what `compare` returned, `self_write_set`, `validator_failure`, `artifact_validation_failure` and `phase_state_write` are null, and no step after step 2 runs. When it is `false`, every existing outcome is unchanged. The output members and their order are unchanged | task0002 (produces), task0005 (documents) |
| C3: stop point and reason code | Lets the batch result name the stop | Stop point id `git-binding-changed`, reason code `git_binding_changed`, Source `references/phases/create-spec-phase.md`. `state` is `stopped`, and `step` follows the general rule of `## Field values` | task0003 (defines), task0004 (names the stop point) |
| C4: owner subsection | The single statement of what every `compare` site does with a C1 `true` result or a C2 verdict | An H3 titled exactly `Git binding change stop` inside `## Scope verification` of `create-spec-phase.md`, placed after `### Post-dispatch comparison (in this order)`. Other documents cite it as `references/phases/create-spec-phase.md`, "Scope verification", "Git binding change stop" and do not restate it | task0004 (writes), task0005 (cites) |

## Conventions
- Names: the `compare` member and the `worker-return.py` verdict are both
  `binding_changed`. The stop point is `git-binding-changed`, and the reason
  code is `git_binding_changed`.
- `skills/develop/SKILL.md` names no reason-code literal. It cites the owner
  subsection (C4).
- The sites cite the owner subsection and restate neither the removal
  procedure nor the report contents.
- The scripts stay read-only (NFR3): they write nothing to the worktree, the
  index or any git configuration file, and they revert no configuration
  change.
- Every edit to a document keeps the phrases and digests that existing doc
  tests pin. A test whose row or sentence selector would pick up the new text
  is adjusted in the same task that adds the text.
- Each task is test-first (NFR4). A task is done when its new tests pass and
  `python3 test/run-tests.py` shows no new failure compared with base_commit.

## Cross-task Design Decisions

### D1: `binding_changed` is decided before `head_moved` and violations
SPEC A-7. A `binding_changed` result is never `stale` or `scope_violation`, so
neither the stale handling nor the scope-violation abort applies. Its removal
still covers every `violations` and `rollback` item. Affects task0002,
task0004 and task0005.

### D2: one owner rule, cited by every site
The stop rule (C4) lives in `create-spec-phase.md`, which already owns the
removal step and the failure-field pattern. The create-spec site reads
`compare` directly, so its rule is this subsection. Rework reads `compare`
through the same "Scope verification" section
(`references/rework-task-synthesis.md`, section 10) and does not run
`worker-return.py`, so the subsection covers it without an edit to that file.
The design step, create-plan section 8 and create-plan section 13 run
`worker-return.py` and cite C4 for the C2 verdict. Affects task0004 and
task0005.

### D3: the cleanup reuses the removal step and the failure-field recording
The cleanup is the removal step (Post-dispatch comparison, step 3) over every
`violations` and `rollback` item. Then the run's `worker_runs` entry moves from
`dispatched` to `failed` and `active_request_id` is reset to `null` in one
`commit-docs.sh` commit, the same recording that the non-null failure-field
outcome already uses. The removal step's own abort conditions take precedence
over the dedicated stop (FR4). A `commit-docs.sh` exit 4 follows the existing
exit-4 recovery and the `docs-commit-conflict` handling. Affects task0004 and
task0005.

### D4: re-running needs no script or table change
The stop leaves `workflow.yaml`, the phase-state top-level `status` and
`stale_redispatch_count` unchanged. `scripts/next-action.py` therefore returns
`run_step` for the same step, and the Resume decision table's existing
`dispatching` rows (chosen by whether an artifact is present) re-dispatch. Any
later dispatch uses a new `request_id` and a new snapshot, as after an
abandoned dispatch. Neither `next-action.py` nor the Resume decision table is
edited. Affects task0004.

### D5: guards for the real-pair tests while the tasks run in parallel
task0001 and task0002 are implemented in separate worktrees. In task0002's
worktree, the real `scope-verify.py` does not report `binding_changed` yet. The
real-pair test classes of the `worker-return.py` tests therefore run only when
the real `scope-verify.py` source carries the C1 marker, the same pattern they
already use for `rollback`. On the integrated tree they run. Affects task0001
(provides the marker) and task0002 (adds the guard).

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A test that pins the coverage table's row count, codes or order is missed | medium | low | task0003 lists every pinning test found, and TS-7 runs them |
| A doc test selects a row or sentence by tokens, and the new text changes which one it picks | medium | low | task0004 and task0005 name the affected selectors and keep the pinned phrases |
| Tolerated configuration content defines commands that git runs later in the same turn (THREAT-MODEL.md, Rationale) | low | high | Not mitigated by SPEC.md as written; carried as the open question below |

## Open Questions
- [ ] Configuration content that FR1 tolerates can define commands that git
  runs, or redirect where git reads the worktree (for example a filter driver,
  a signing program or the work-tree location). The `compare` reads, the
  cleanup and the `commit-docs.sh` commit of the same turn then run under it.
  SPEC.md does not limit FR1 by configuration key. Should a later change
  limit it?
