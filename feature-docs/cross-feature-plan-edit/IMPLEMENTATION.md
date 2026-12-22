# Implementation Plan: cross-feature-plan-edit

## Overview
Another feature's task plan (`feature-docs/{x}/tasks/{name}.md`) joins the
Other-feature documents route under an unchanged Files path set, and a feature
whose only change is such an amendment passes create-plan, implement, review
and verify with zero implementation tasks.

## Technology Stack
- **Language**: Python 3, standard library only for new code and tests;
  `scripts/implement-entry.py` keeps the PyYAML safe-load it already uses.
- **Tools**: the git CLI, already used by the validator's base-commit reads and
  by the implement scripts.
- **New dependencies**: none (no license entry to record).

## Layer Structure
- **Contract documents** — `em-workflow/references/contracts/planner-contract.md`,
  `em-workflow/agents/implementation-planner.md`,
  `em-workflow/references/phases/create-plan-phase.md`,
  `em-workflow/references/implement-phase.md`: state the rules and cite the
  script that enforces them. Where a document says a script owns a condition,
  the document names the route or code and does not restate the condition.
- **Enforcement scripts** — `em-workflow/scripts/validate-worker-output.py`,
  `em-workflow/scripts/implement-entry.py`,
  `em-workflow/scripts/workflow-transition.py`: own the mechanical
  conditions.
- **Tests** — `tests/test_*.py`: pin the scripts' behaviour and the
  documents' wording.

Documents cite scripts; scripts never read documents.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 Scope predicate (`other_feature_doc_in_scope(path, own_feature)` in validate-worker-output.py) | Decide whether a path may be requested, granted and amended as another feature's document (FR1, NFR1) | Pre: any value for both arguments. Post: true only when all hold: (1) the path passes the existing safe-relative check; (2) its normalized segments (backslash read as slash, empty and `.` segments dropped) number at least three, the first is exactly `feature-docs` and the second differs from `own_feature` when `own_feature` is a non-empty string; (3) the last segment ends with `.md` (case-sensitive); (4) when the third segment is `phase-state` no further segment follows it, when the third segment is `tasks` the path has exactly four segments, and when the third and fourth segments are `design` and `mockups` no further segment follows them. Never raises; reads no file. | task0003 (owner), task0002 (documents the same rule) |
| C2 Files path-set check (validate-worker-output.py, part of validating a `completed` implementation-planner result that is not a stage-1 request result) | Reject an amended other-feature task plan whose Files path set differs from its content at dispatch (FR3, NFR2) | Applies to each item of `payload.other_feature_doc_fixes` that is a mapping whose `path` is a non-empty string of the other-feature task plan shape: it passes the safe-relative check and its normalized segments are exactly `feature-docs`, a segment that differs from the own feature (when that is a non-empty string), `tasks`, and a last segment ending with `.md`. This shape test is the check's own and does not call C1. The at-dispatch text is the regular blob at that path in commit `--base-commit` of `--target-repo`, found by walking trees (the path is never handed to git); the current text is the regular file at that path under `--target-repo`, resolved by the existing symlink-rejecting containment resolution. Both are bounded by the existing task-plan read limit and decoded as UTF-8. Pass: both texts were read, the path sets the existing Files extractor returns are equal, and every Files-bullet parse error of the current text is also one of the at-dispatch text. Otherwise exactly one error for that path, code `other-feature-doc-fix`, whose message names the declared path, contains the literal marker `Files path set` and quotes no other document text. Missing, invalid or unresolvable `--target-repo` / `--base-commit`, a read failure and a git failure give that same error (fail closed). Never raises, never exits 2; runs with and without `--dry-run-apply`; adds no option and no code. | task0001 (owner), task0003 (its tests follow C7), task0002 (documents) |
| C3 Zero-task admission (validate-worker-output.py, same scope as C2) | Admit a planning result with no task only together with an other-feature fix (FR5) | When `workflow_patch` is a mapping with operation `replace_planning` and the patch leaves the task set empty, the result passes only when `payload.other_feature_doc_fixes` is a non-empty list; otherwise exactly one error, code `tasks_patch.entries`, whose message states that a plan with no task needs a declared other-feature fix. The patch leaves the task set empty when both hold: (a) `tasks_patch.entries` is absent or is a value the patch validation and the in-memory apply read as no entry: null, false, zero, an empty string, an empty list or an empty mapping; (b) `tasks_patch.carried_task_ids` is absent or is one of those values, or, when `--workflow` is supplied, is a list none of whose items is a key of that workflow.yaml's `tasks` mapping (a `tasks` that is absent or not a mapping has no key). Without `--workflow`, a non-empty `carried_task_ids` list counts as carrying a task. An `entries` value outside (a), and a `tasks_patch` that is absent or not a mapping, never admit a result with no carried task and no fix: when the existing structural checks do not reject it, this check does. The fixes themselves are judged by the existing fix check and C2, not here. Never raises. | task0003 (owner), task0005 (the readings of (a) and (b)), task0002 (documents) |
| C4 `no_tasks` route (implement-entry.py) | Route an implement entry with an empty `tasks` mapping to Step I.3 (FR6) | Output shape unchanged: `route` is `no_tasks`, `skip_to_i3` is true, `reason` is a non-empty ASCII string. Decision order: feature shape; workflow preconditions; task id shape; git and flock probes; implement status; `no_tasks`; fresh; spec_change; all_merged; mid_resume; infra_resume; rework; protocol_error. Workflow preconditions: `create-plan` completed and `tasks` a mapping, which may be empty; `tasks` absent, null or not a mapping stays `protocol_error` with a reason naming `tasks`. `no_tasks` holds when the parsed `tasks` is an empty mapping, the implement status is one the script accepts (pending, in_progress, failed), and the common module's line reader reads no task id from the same content; a parsed-empty `tasks` whose lines yield a task id is `protocol_error`. The route reads no journal and writes nothing. | task0003 (owner), task0004 (documents in Step I.0) |
| C5 Zero-task `start` / `complete` (workflow-transition.py) | Let Step I.1 and Step I.3 write on an empty `tasks` mapping (FR6) | Empty-tasks form: the lines hold exactly one column-0 line that opens the `tasks` key, that line is the key followed by an empty flow mapping `{}` and nothing after it but whitespace, and the common module's line reader reads no task id. For `--op start` and `--op complete` on that form: queue-state.py is not run; `start` makes the edits it makes today (implement `in_progress`; `base_commit` only when absent or null; `failed_kind` cleared on an entry from `failed`); `complete` sets implement `completed` and `completed_at_commit` to the captured tip; the post-edit verification accepts edited lines that still hold the empty-tasks form and keeps every other verification. The output document, stop reasons and commit subjects are unchanged. Every other op, and `start` / `complete` on any other form, behave as before. `em-workflow/hooks/queue_state_core.py` is unchanged. | task0003 (owner), task0004 (Step I.0 states that Step I.1 and Step I.3 run on the `no_tasks` route) |
| C6 Validator byte pin (`VALIDATE_WORKER_OUTPUT_SHA256` in `tests/test_gate_option_vocabulary.py`) | Keep the whole-file pin of validate-worker-output.py true | Each task that changes validate-worker-output.py sets the pin to the sha256 of the file as that task leaves it and adds a refresh comment naming `cross-feature-plan-edit/` and its task id after the existing comment chain, keeping every existing comment. The task that merges second resolves the pin conflict with the parent-side adoption protocol of `em-workflow/skills/worktree-task-workflow/SKILL.md` and recomputes the pin over the merged file. | task0001, task0003, task0005 |
| C7 Stage-2 fixture convention for another feature's task plan (tests) | Keep tests of one check green when a sibling task's check is merged | A test that validates a stage-2 result declaring a fix of `feature-docs/{x}/tasks/{name}.md` and expects no `other-feature-doc-fix` error builds a git repository in which the plan's at-dispatch content is committed, passes that repository as the target repository and the commit's full id as the base commit, and keeps the plan's Files path set unchanged. A test about one check filters the errors by that check's code (and, for C2, by the `Files path set` marker) unless it supplies the C7 inputs. | task0001, task0003 |

## Conventions
- **Errors**: the new and changed checks reuse existing codes
  (`other-feature-doc-scope`, `other-feature-doc-fix`, `tasks_patch.entries`,
  `protocol_error`); messages name paths and never quote document text; no
  check raises on malformed input.
- **Tests**: standard-library `unittest` only, under `tests/test_*.py`, run by
  `python3 test/run-tests.py`. Existing test class and method names stay
  (records under `test-docs/` name them); an existing assertion moves only
  where the new rule changes its expected value. A suite-wide criterion means
  no new failure compared with `base_commit`.
- **Documents**: cite the owner by path and heading; keep every phrase,
  heading list and byte pin that an existing doc test holds; new text carries
  no gate id, no question, no `AskUserQuestion`, no Notion URL and no
  home-directory path.
- **Plugin version**: this repository is exempt; no task changes any plugin
  version.

## Cross-task Design Decisions

### D1 — The at-dispatch content of an amended plan comes from the base commit (FR3)
The canonical validator invocation of create-plan-phase.md section 9 already
passes `--target-repo` (the integration worktree) and `--base-commit` (the
integration tip resolved just before validation). The planner never commits,
and the pre-dispatch clean check of scope verification leaves the worktree
equal to that tip, so the blob at the base commit is the plan as it was at
dispatch. No new input, snapshot or protocol step is added.
Affects task0001, task0002, task0003.

### D2 — C2 fails closed without raising (NFR2)
Missing or unusable base inputs are reported as `other-feature-doc-fix`, not
as the exit 2 the report-name check uses. create-plan-phase.md section 9
states both behaviours next to each other.
Affects task0001, task0002.

### D3 — Zero-task rejection reuses `tasks_patch.entries` (FR2, FR5)
FR2 forbids a new validator code; `tasks_patch.entries` is the existing code
for the entries field.
Affects task0002, task0003.

### D4 — A distinct `no_tasks` route (FR6)
`all_merged` is not reused: its conditions need `implement` in_progress and a
non-empty, all-merged task set, and its `skip_to_i3` false form is a terminal.
`no_tasks` is decided after the implement status check and before `fresh`,
so a pending, in_progress (a resumed entry after Step I.1) or failed entry
with an empty mapping always reaches it. Its handling equals the `skip_to_i3`
true handling of Step I.0 item 5.
Affects task0003, task0004.

### D5 — The empty-tasks form is recognised inside workflow-transition.py only (FR6)
`workflow_has_unread_form` of the common module keeps answering true for no
task, because queue-state.py, the Stop hook and implement-entry's journal
routes rely on that answer. Only `start` and `complete`, the two ops Step I.1
and Step I.3 run, gain the zero-task path; Step I.1 and Step I.3 of the
implement phase document therefore need no change.
Affects task0003, task0004.

### D6 — Ownership of the end-to-end chain (FR7)
Tasks run fully in parallel, so the task owning the end-to-end test also owns
every piece of code the chain exercises: C1, C3, C4 and C5 (task0003). C2
(task0001) joins the chain after merge without breaking it, because the chain
follows C7.
Affects task0001, task0003.

### D7 — Step I.0 wording (FR6)
Step I.0 item 5 keeps its seven-route phrase and its `skip_to_i3` true bullet
verbatim, which several doc tests pin; `no_tasks` is added to the route list
without breaking that phrase and gets its own handling bullet before the
Step A.6 paragraph. The route's conditions stay owned by the script.
Affects task0004.

### D8 — Change set, review and verify need no code change (FR2, FR7)
The declared change set already takes every recorded `other_feature_doc_fixes`
path (create-plan-phase.md section 12, which stays unchanged); the review
target list excludes only the own feature's feature-docs (review-phase.md
Phase R0); with no task metadata the review floor is the one
review-rules.yaml gives for no domain (`baseline`, plus `spec` when it is
available); next-action.py reads steps only; the verify phase reads no task
(assumption A4, confirmed). The end-to-end test of task0003 proves the chain.
Affects task0002, task0003.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| task0001 and task0003 both change validate-worker-output.py and its byte pin | High | Low | C6: the second merger adopts the parent version and recomputes the pin |
| A merged C2 turns a sibling test red because the test validates a tasks/ fix without base inputs | Medium | Medium | C7 for every such test in task0001 and task0003 |
| Rewording Step I.0 item 5 or create-plan-phase.md sections 2a / 9 breaks a phrase another doc test pins | Medium | Medium | D7 and the Conventions; the affected test modules are listed in the tasks' files |
| An empty-looking `tasks` hides registered tasks and skips implementation | Low | High | TM-7: C4 cross-checks the line reader, C5 accepts only one exact form |
| The zero-task path is reached by a plan that simply forgot its tasks | Low | High | TM-2: C3 requires a declared other-feature fix |

## Open Questions
- [ ] None.
