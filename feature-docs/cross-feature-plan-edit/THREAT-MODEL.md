# Threat Model: cross-feature-plan-edit

## Verdict
threats-identified

## Rationale
Inspected SPEC.md and REQUIREMENTS.md of this feature (tier `full`; no
DESIGN.md, the design step was skipped). The feature widens what the
Other-feature documents route may write (another feature's `tasks/*.md`),
adds a mechanical check that reads that document from the worktree and from
the base commit, lets a planning result register no task, and lets the
implement phase enter and complete on an empty `tasks` mapping. Four trust
boundaries are crossed: the planner result reaching the validator gate, the
planner-written amendment reaching another feature's implementer, the
worker-supplied paths reaching the validator's file and git reads, and the
`workflow.yaml` content reaching the implement entry and transition scripts.

The planner is an LLM worker whose inputs include repository documents and
requirement sources that are attacker-influenceable; its result crosses the
validator, the restriction it could get past, so its output is treated as
attacker-influenced input under the attacker-input condition of
`references/review-protocol.md` (`## Severity`). `workflow.yaml` is
repository-controlled and attacker-influenceable in a cloned repository, the
same reading `references/implement-phase.md` Step I.0 item 2 gives task ids.

Depth is deep on every boundary: the tasks declare `input-handling`,
`external-io` and `data-persistence` (task0001, task0003). Consistency
re-check after decomposition: task0001 and task0003 are the only tasks that
declare one of the four depth domains, and each of their non-test files
appears in a `Boundary files` line below (their test modules implement no
boundary). task0002 and task0004 declare only `api-contract`.

## Trust Boundaries

### TB-1: Planner result to the validator gate
Crossing: the implementation-planner's `completed` result (the request and
fix declarations, `written_artifacts` and the `replace_planning` patch)
crosses from the worker into `scripts/validate-worker-output.py`, which
decides whether the orchestrator applies and commits it.
Supplied by: the implementation-planner subagent, whose inputs include attacker-influenceable repository documents and requirement sources.
Boundary files: em-workflow/scripts/validate-worker-output.py, em-workflow/references/contracts/planner-contract.md, em-workflow/references/phases/create-plan-phase.md
Depth: deep (input-handling, api-contract)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A request, grant or fix names a path the route must never write — a file deeper under another feature's `tasks/`, a file inside `phase-state/` or `design/mockups/`, `workflow.yaml`, `feature-docs/LESSONS.md` or the own feature's directory — possibly in a spelling (`./`, backslash, `//`) that a plain string comparison would miss (FR1, NFR1) | TM-1 | The scope predicate judges normalized segments: inside another feature's `tasks/` only a path of exactly four segments ending in `.md` is admitted; `phase-state/` and `design/mockups/` stay excluded by their own checks; a violation is `other-feature-doc-scope` | task0003 AC-1 | VERIFICATION.md TM-1 |
| Tampering | A planning result registers no task and declares no other-feature fix, so `create-plan` completes with nothing to implement and the implement phase is skipped for a feature that needed code (FR5) | TM-2 | The validator admits an empty `tasks_patch.entries` with no carried task only when `payload.other_feature_doc_fixes` is a non-empty list, and otherwise rejects the result with `tasks_patch.entries` | task0003 AC-3 | VERIFICATION.md TM-2 |

### TB-2: Planner-written amendment to another feature's implementer
Crossing: text the planner of this feature writes into another feature's
task plan crosses into the instructions that feature's implementer reads,
and that implementer's scope is bounded by that feature's own
`workflow.yaml` `tasks.*.files`.
Supplied by: the implementation-planner subagent of this feature, whose text may carry content derived from attacker-influenceable inputs.
Boundary files: em-workflow/scripts/validate-worker-output.py, em-workflow/references/contracts/planner-contract.md, em-workflow/agents/implementation-planner.md
Depth: deep (input-handling, api-contract)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The amendment changes the Files sections of another feature's task plan, so that feature's implementer is steered to files outside that feature's authoritative files record while its scope tracking still reads the old record (FR3) | TM-3 | The validator compares the Files path set of the amended plan with its content at the base commit and rejects any difference, and any Files-bullet parse error absent at dispatch, with `other-feature-doc-fix`; the planner contract makes the planner write nothing and return `blocked` instead | task0001 AC-1, AC-2; task0002 AC-2 | VERIFICATION.md TM-3 |
| Tampering | Instruction-shaped text carried from untrusted inputs into the amended acceptance criteria reaches the other feature's implementer without passing review (FR2, NFR4) | TM-4 | The amended path enters the declared change set through the `other_feature_doc_fixes` record and stays in the review `changed_files` (only the own feature's feature-docs are excluded), proven end to end for a `tasks/` path | task0003 AC-6 | VERIFICATION.md TM-4 |

### TB-3: Worker-supplied paths to the validator's file and git reads
Crossing: the `path` of each declared fix, taken from the worker result,
crosses into the Files path-set check, which reads that path from the
integration worktree and from the base commit.
Supplied by: the implementation-planner subagent (the fix paths) and the orchestrator (`--target-repo`, `--base-commit`).
Boundary files: em-workflow/scripts/validate-worker-output.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A fix path with a symlink component, or one that is not a regular file, makes the check read a different file than the amended one, so a Files change passes unnoticed (FR3) | TM-5 | The current content is read only through the existing symlink-rejecting, containment-checked resolution under `--target-repo`; the at-dispatch content is read by walking the base commit's trees, never by handing the path to git; a failure to read either side is reported as `other-feature-doc-fix` (fail closed) | task0001 AC-3 | VERIFICATION.md TM-5 |
| Denial of service | An oversized or malformed amended plan, missing base inputs or a git failure makes the validator raise or exhaust memory instead of reporting, which stops the gate (NFR2) | TM-6 | Reads are bounded by the existing task-plan read limit before content is loaded; malformed input, missing or unresolvable `--target-repo` / `--base-commit`, non-UTF-8 content and git failures are reported under the check's own code, and the check never raises | task0001 AC-4 | VERIFICATION.md TM-6 |

### TB-4: workflow.yaml to the implement entry and transition scripts
Crossing: the `tasks` mapping and the implement step of `workflow.yaml`
cross into `scripts/implement-entry.py` (which decides whether Step I.2 is
skipped) and `scripts/workflow-transition.py` (which writes the implement
start and completion).
Supplied by: repository content of the integration worktree, written by the orchestrator's patch application and attacker-influenceable in a cloned repository.
Boundary files: em-workflow/scripts/implement-entry.py, em-workflow/scripts/workflow-transition.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A `workflow.yaml` whose parsed `tasks` is empty while the line readers still read a task id (a repeated top-level `tasks` key), or whose `tasks` is absent or not a mapping, takes the zero-task path: Step I.2 is skipped and `complete` marks the phase completed while registered tasks never ran (FR6) | TM-7 | implement-entry returns `no_tasks` only when the parsed `tasks` is an empty mapping and the line reader reads no task id, and keeps `protocol_error` for an absent or non-mapping `tasks`; workflow-transition treats `start` and `complete` as zero-task only for exactly one top-level `tasks: {}` line with no task id read, and keeps every other check | task0003 AC-4, AC-5 | VERIFICATION.md TM-7 |
