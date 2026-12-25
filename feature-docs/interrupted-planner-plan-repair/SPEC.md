# Feature: interrupted-planner-plan-repair

## Overview

When the create-plan planner is interrupted, a `--batch` resume hands the plan that planner wrote back to it as `preserve`, so a format violation in the plan cannot be repaired and create-plan stops at the same point on every resume. This feature makes a `--batch` resume adopt the plan files that the interrupted planner run is recognized to have written, so that the existing planning-lineage rule gives them `replace_own` and the planner can repair them. Files written or changed by anyone other than the planner stay protected.

Requirements document: `feature-docs/interrupted-planner-plan-repair/REQUIREMENTS.md`

## Objectives

- Let a `--batch` resume complete create-plan even when the create-plan planner was interrupted partway.
- Keep the protection that never silently overwrites a file written or changed by anyone other than the planner.

## User Stories

### US1: Resume with an interrupted plan left untracked
As an em-workflow user, I want a `--batch` resume to repair the plan an interrupted planner left untracked, so that create-plan completes.

**Acceptance Criteria:**
- [ ] AC-1 (FR1, FR2, FR4): Starting from a state where a plan containing a format violation (two backquoted parts in one Files bullet) is left untracked, `artifacts` is empty and the last run is `dispatched`, a `--batch` resume adopts the plan before the dispatch, passes it as `replace_own`, and create-plan can complete.
- [ ] AC-3 (FR2): An untracked file that lacks any one of FR2 (a) to (d) is not recognized.

### US2: Resume with an interrupted plan already committed without a record
As an em-workflow user, I want a `--batch` resume to repair an interrupted plan that was already committed and carried over, so that create-plan completes.

**Acceptance Criteria:**
- [ ] AC-2 (FR1, FR3, FR4): Starting from the state after the same plan was committed and carried over (`artifacts` empty, the interrupted run `failed`, the immediately preceding run `blocked`), a `--batch` resume adopts the plan, passes it as `replace_own`, and create-plan can complete.
- [ ] AC-4 (FR3): A tracked file that lacks any one of FR3 (a) to (f) is not recognized.

### US3: Keep files not written by the planner
As an em-workflow user, I want files that someone other than the planner wrote or changed to stay untouched in `--batch`, so that no such file is silently overwritten.

**Acceptance Criteria:**
- [ ] AC-6 (FR5): A file that is not a target path (`TASK.md`, `SPEC.md`, a file in a directory under `tasks/`, another feature's document, and so on) is not recognized.
- [ ] AC-7 (FR6): When there is an uncommitted change or an untracked file besides the recognized untracked files, neither adoption nor a commit takes place, and the phase aborts reporting those paths.
- [ ] AC-8 (FR6, FR3): A file written and committed by anyone other than the planner, or changed and committed by anyone other than the planner after the carry-over commit, is not recognized, is passed as `preserve` in `--batch`, and its content does not change.
- [ ] AC-9 (FR6): When recognized and unrecognized tracked files are mixed, the decision is made per file.

### Acceptance criteria for the script, documents and tests

- [ ] AC-5 (FR4, FR8): The adoption procedure states that the recognized untracked files, the `artifacts` records, the change of the interrupted run to `failed` and the change of `active_request_id` to null go into one commit, and that this commit is made before the planner dispatch.
- [ ] AC-10 (FR7): The working tree, index, refs and phase-state are unchanged by running the script.
- [ ] AC-11 (FR7): On invalid input, or when git or a read fails, the script returns a failure without returning any recognized file. The documents state that in this case nothing is adopted and the existing processing continues.
- [ ] AC-12 (FR1, FR8): The documents state that adoption applies only to a `--batch` resume and that interactive handling does not change.
- [ ] AC-13 (FR8): `create-plan-phase.md` and `phase-state.md` define the procedure, the execution position and the recording rules of FR8.
- [ ] AC-14 (FR9): The FR9 tests exist, fail before the fix and pass after it.
- [ ] AC-15 (NFR1): The planning-lineage rule, the `create-plan.artifact-overwrite` decision, the fixed actions and the plan format validation are the same as before the change.
- [ ] AC-16 (NFR2): A candidate that is a symlink, or that has a symlink as an intermediate path component, is not recognized. A file name containing shell special characters is never interpreted as a command.
- [ ] AC-17 (NFR3): The digest the script returns equals the result of running `artifact-digest.py` on the same file.
- [ ] AC-18 (NFR4): `python3 test/run-tests.py` passes.

## Technical Requirements

### Functional Requirements

- **FR1:** Adoption and rewriting of an interrupted planner's plan
  - When a `--batch` resume enters create-plan, the orchestrator adopts the plan files that the interrupted planner run is recognized to have written (those that satisfy the conditions of FR2 or FR3).
  - Adoption means recording `path`, the current digest and `produced_by` (the interrupted run's request_id) in `artifacts` of `phase-state/create-plan.yaml`.
  - The permission to rewrite comes unchanged from the planning-lineage rule of `spec-writer-contract.md` (`replace_own` when the digest matches the last `artifacts` entry). No new action and no other condition that gives `replace_own` is added.
  - The planner can repair the format violations of the adopted plan and complete create-plan.
  - Interactive execution performs no adoption. It keeps using the abort by the untracked-file check and the `create-plan.artifact-overwrite` question as before.
- **FR2:** Conditions for recognizing a plan left untracked
  - A file left untracked is recognized for adoption only when all of the following hold:
    - (a) The status of the last run in `worker_runs` of `phase-state/create-plan.yaml` is `dispatched` (no result is recorded).
    - (b) That run has `dispatch_digest_inputs`, and the path is not in it.
    - (c) The file is untracked in git and is a regular file.
    - (d) The path is a target path of FR5.
  - The interrupted run is this last run.
  - In this state, an already tracked file without a record is not recognized by these conditions (it is judged by the FR3 conditions only).
- **FR3:** Conditions for recognizing a plan already carried over without a record
  - When the interrupted plan is already committed and `artifacts` has no record of it (including the case where the immediately preceding `worker_runs` entry is `blocked`), only the tracked files that satisfy all of the following are recognized for adoption:
    - (a) The interrupted run is determined. It is the last run in `worker_runs` whose `dispatch_digest_inputs` does not have the path, and its status is `failed` or `dispatched`.
    - (b) Every run after that run has the path in its `dispatch_digest_inputs` with a value equal to the current digest.
    - (c) `artifacts` of `phase-state/create-plan.yaml` has no record of the path.
    - (d) The commit that last added the file also changes `phase-state/create-plan.yaml` in the same commit.
    - (e) The current content is the same as the content added by the commit of (d).
    - (f) The file is a regular file and the path is a target path of FR5.
  - When any one of them is missing, or a record needed to check them (such as `dispatch_digest_inputs`) is absent, the file is not recognized.
- **FR4:** Recording and committing the adoption
  - The orchestrator performs the adoption of the recognized files before the planner dispatch, in one commit made with `commit-docs.sh`.
  - That commit contains:
    - the recognized files that are untracked
    - the `artifacts` records
    - the change of the interrupted run's status from `dispatched` to `failed` (when it is still `dispatched`)
    - the change that sets `active_request_id` pointing at that run back to null
  - The `artifacts` and `worker_runs` records are written through `phase-state.py`.
  - No `self_write_set` is written to the interrupted run.
  - When the recording results in `protocol_error` or a non-zero exit code, the orchestrator does not commit, stops the phase and reports.
  - When the commit returns exit 4, the orchestrator follows Phase-state exit-4 recovery in `phase-state.md`.
  - After the commit, the orchestrator follows the Resume decision table and the Dispatch order of `create-spec-phase.md`, and dispatches the planner with a new request_id.
- **FR5:** Target paths of the adoption
  - The adoption targets only the ordinary planning artifacts in the feature's feature-docs directory: `IMPLEMENTATION.md`, `VERIFICATION.md`, `THREAT-MODEL.md`, and the task plans directly under `tasks/` (`tasks/taskNNNN.md`).
  - `TASK.md`, `SPEC.md`, `REQUIREMENTS.md`, other features' documents and any other file are not targets.
- **FR6:** Protection of files not written by the planner
  - The decision is made per file.
  - When the integration worktree has even one uncommitted change or untracked file (excluding `.gitignore` targets) other than the untracked files recognized for adoption, the orchestrator adopts nothing, commits nothing, aborts without dispatching as before, and reports those paths.
  - When the worktree is not in that condition, a tracked file that was not recognized keeps using the `create-plan.artifact-overwrite` decision (`preserve_and_reuse` in `--batch`) as before.
  - A file that a person changed and committed after the adoption does not match the digest of the `artifacts` record, so the existing rule makes it `preserve`.
- **FR7:** Adoption decision script
  - One script decides which files may be adopted, covering FR2, FR3, FR5 and FR6.
  - The script is read-only: it does not change files, the index, refs or phase-state.
  - It returns, for each recognized file, the path, the current digest and the interrupted run's request_id, and it returns the paths of the uncommitted changes and untracked files that prevent the adoption.
  - When the input is invalid (phase-state cannot be read, phase is not create-plan, feature does not match, and so on), or when running git or a read fails, it returns a failure without returning any recognized file.
  - The orchestrator performs the commit, the phase-state writes and the dispatch.
  - When the script fails, the orchestrator adopts nothing and continues the existing processing (the abort by the clean check, or the `create-plan.artifact-overwrite` decision).
- **FR8:** Update of the documents that define the procedure
  - Section 3 of `create-plan-phase.md` defines the adoption procedure for a `--batch` resume when `phase-state/create-plan.yaml` exists: the script call, the recording, the commit, and the handling when files are not recognized and when the script fails.
  - The execution position is before every other commit of this phase (including the return to `in_progress` in section 3), before the action decision of section 4 and before the Precheck of the Dispatch order. The order relative to the clean precondition of section 2 is also made clear.
  - `phase-state.md` defines that:
    - `artifacts` entries are written by the adoption as well as by the layer 5 recording
    - that run has no `self_write_set`
    - the `worker_runs` transition from `dispatched` to `failed` has the adoption as a trigger
    - `active_request_id` returns to null at that time
  - The handling when `phase-state/create-plan.yaml` does not exist (Legacy feature compatibility) and the correction dispatches of section 13 of `create-plan-phase.md` do not change.
- **FR9:** Tests that detect a recurrence
  - The tests of the decision script create a real git repository in a temporary directory, reproduce the state left untracked, the state carried over without a record, and the state where someone other than the planner wrote or changed a file, run the script and check the decision.
  - The existing form of document tests checks that the documents of FR8 define the calling procedure.

### Non-Functional Requirements

- **NFR1 - Preservation of the existing decision rules:** The planning-lineage rule, the `create-plan.artifact-overwrite` decision in `batch-policies.yaml`, the targets with a fixed action (`extend_only` for `TASK.md`, `amend_other_feature`), the action decisions of create-spec and design, and the plan format validation of `validate-worker-output.py` do not change.
- **NFR2 - Safe handling of paths and input:** Paths obtained from phase-state, plan files and git are treated as untrusted data. The script calls git without a shell, and checks that every path used in the decision is inside the feature's directory and is not a symlink, intermediate components included. When the orchestrator puts a path in a command, it follows the quoting rules of `artifact-digest.md`. The range where rewriting is permitted is not wider than the write destinations already permitted to the create-plan planner.
- **NFR3 - Consistent digest calculation:** The digest used for the decision and the recording uses the definition in `artifact-digest.md` (sha256 of the file's raw bytes) and the calculation of `artifact-digest.py`, its calculation means. No other definition or calculation is created.
- **NFR4 - Existing tests pass:** The whole existing test suite passes. When an added document rule makes an existing document test no longer hold, only the part corresponding to the added rule is corrected, and no other check is weakened.

## Implementation Approach

### Architecture

| Component | Role |
|-----------|------|
| Decision script (new, read-only) | Decides which files may be adopted (FR2, FR3, FR5, FR6) and returns the result (FR7) |
| Orchestrator | Calls the script, records through `phase-state.py`, commits with `commit-docs.sh`, dispatches the planner (FR4) |
| `create-plan-phase.md` | Defines the adoption procedure and its position (FR8) |
| `phase-state.md` | Defines the recording rules of the adoption (FR8) |
| Planning-lineage rule (unchanged) | Gives `replace_own` to an adopted file |

### Data Flow

```
--batch resume of create-plan (phase-state/create-plan.yaml exists)
  -> decision script (read-only)
       -> failure: adopt nothing, continue the existing processing
       -> blocking paths: adopt nothing, commit nothing, abort and report the paths
       -> recognized files: path, current digest, interrupted run's request_id
  -> phase-state.py: artifacts records, interrupted run -> failed, active_request_id -> null
       -> protocol_error or non-zero exit: no commit, stop the phase and report
  -> commit-docs.sh: one commit
       -> exit 4: Phase-state exit-4 recovery
  -> action decision (planning-lineage rule gives replace_own)
  -> planner dispatch with a new request_id
```

### API Design

Not applicable. The script's result is defined in FR7.

### Database Schema

Not applicable. The adoption writes to the existing `phase-state/create-plan.yaml` as FR1 and FR4 state.

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/contracts/spec-writer-contract.md`: planning-lineage rule
- `em-workflow/references/batch-policies.yaml`: `create-plan.artifact-overwrite` decision
- `em-workflow/references/phase-state.md`: Resume decision table, Phase-state exit-4 recovery
- `em-workflow/references/phases/create-spec-phase.md`: Dispatch order
- `em-workflow/references/artifact-digest.md` and `artifact-digest.py`: digest definition, calculation and quoting rules
- `phase-state.py`: writes the `artifacts` and `worker_runs` records
- `commit-docs.sh`: makes the adoption commit

**External Dependencies:**
- git

### File Structure

The feature-specific paths are derived at create-plan (see Declared Change Set).

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/interrupted-planner-plan-repair/**`
- `test-docs/interrupted-planner-plan-repair/**`

`feature-docs/interrupted-planner-plan-repair/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/interrupted-planner-plan-repair/**` covers
`test-docs/interrupted-planner-plan-repair/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/interrupted-planner-plan-repair/` directory at all; the declared
`test-docs/interrupted-planner-plan-repair/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Decision Script Tests

Each scenario runs the script against a real git repository created in a temporary directory.

- [ ] TS-1 (FR1, FR2, FR9): The last run is `dispatched` and untracked plans containing a format violation (`IMPLEMENTATION.md` and part of `tasks/`) exist - all of them are recognized, with the current digest and the interrupted run's request_id.
- [ ] TS-2 (FR1, FR3, FR9): The addition of the plan and the change of the interrupted run from `dispatched` to `failed` are in the same commit, and the following run is `blocked` with the current digest in its `dispatch_digest_inputs` - the plan is recognized and the request_id is the interrupted run's.
- [ ] TS-3 (FR2): An untracked plan exists, and the last run's status is not `dispatched`, or it has no `dispatch_digest_inputs`, or its `dispatch_digest_inputs` has the path - the plan is not recognized in each case.
- [ ] TS-4 (FR3): From the carried-over state, remove one condition at a time (the interrupted run's status is neither `failed` nor `dispatched`; a later run's digest differs; a later run has no `dispatch_digest_inputs`; `artifacts` has a record; the adding commit does not change phase-state) - the plan is not recognized in each case.
- [ ] TS-5 (FR3, FR6): After the carry-over commit and before the next dispatch, a person corrects the plan and commits it, and the following run's `dispatch_digest_inputs` has the corrected digest - the plan is not recognized.
- [ ] TS-6 (FR5): An untracked or tracked `TASK.md`, a file in a directory under `tasks/`, a file directly under `tasks/` whose name is not a task plan name, and another feature's plan - none is recognized.
- [ ] TS-7 (FR6): A recognizable untracked plan exists together with an unrelated untracked file or an uncommitted change to a tracked file - the adoption does not hold and the blocking paths are returned.
- [ ] TS-8 (FR6): A clean worktree has a file that satisfies the FR3 conditions and a file a person added in a separate commit - only the former is recognized.
- [ ] TS-9 (FR7): Compare the git state and the file contents before and after running the script in each state - they are the same.
- [ ] TS-10 (FR7): phase-state is broken, phase or feature does not match, or the target is not a git worktree - the script returns a failure and no recognized file.
- [ ] TS-11 (NFR2): The candidate path is a symlink, or `tasks/` is a symlink - it is not recognized. An untracked file name contains shell special characters - it is returned as a blocking path without side effects.
- [ ] TS-12 (NFR3): Compare the digest the script returned with the output of `artifact-digest.py` - they are equal.

### Document Tests

- [ ] TS-13 (FR4, FR8): Check `create-plan-phase.md` - it defines the script call, the application to `--batch` only, the execution position, what goes into the one commit, and the handling when files are not recognized and when the script fails.
- [ ] TS-14 (FR4, FR8): Check `phase-state.md` - it defines the `artifacts` recording by the adoption, the trigger of the transition from `dispatched` to `failed`, and the return of `active_request_id` to null.

### Integration Tests

- [ ] TS-15 (FR1, FR4): Write the `artifacts` and `worker_runs` records built from the script's result with `phase-state.py` - they are accepted, the last `artifacts` record after the write matches the current digest, and the interrupted run becomes `failed`.
- [ ] TS-16 (NFR1, NFR4): Run the whole existing test suite (`python3 test/run-tests.py`) - it passes.

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

- An old record where the interrupted run has no `dispatch_digest_inputs`: not recognized; the existing processing handles it.
- An interruption during re-planning that leaves a plan existing at dispatch time half-written: the refresh on resume discards uncommitted changes to tracked files, so the existing decision handles it. FR2 applies to untracked plans newly created in the same interruption.
- The planner is interrupted again after an adoption: the refresh discards uncommitted changes to the adopted files, so they match the record. FR2 applies to new untracked plans.
- The planner returned its result but the run stopped before the recording: the last run is still `dispatched`, so FR2 handles it.
- No run exists after the interrupted run in FR3: (b) is regarded as satisfied, and the remaining conditions decide.

### Performance Tests

Not applicable.

## Security Considerations

- **Authentication:** Not applicable.
- **Authorization:** The range where rewriting is permitted is not wider than the write destinations already permitted to the create-plan planner.
- **Input Validation:** The contents of phase-state and plan files are treated as untrusted data, and a path obtained from them is never put into a command without a check (NFR2).
- **Data Protection:** The content of every adopted file is always committed before it is rewritten.
- **XSS Prevention / SQL Injection Prevention / CSRF Protection:** Not applicable.

## Error Handling

| Condition | Handling |
|-----------|----------|
| The script's input is invalid, or git or a read fails | The script returns a failure without any recognized file. The orchestrator adopts nothing and continues the existing processing (FR7) |
| An uncommitted change or untracked file other than the recognized untracked files exists | Adopt nothing, commit nothing, abort without dispatching and report the paths (FR6) |
| The phase-state recording results in `protocol_error` or a non-zero exit code | Do not commit; stop the phase and report (FR4) |
| The commit returns exit 4 | Follow Phase-state exit-4 recovery in `phase-state.md` (FR4) |

## Performance Optimization

Not applicable.

## Assumptions

- **A-1:** When a person corrected an untracked plan before the first resume (or, for a manual carry-over, before the carry-over commit), it cannot be told apart from what the planner wrote and becomes a target of the adoption. Because a commit is always made before the rewrite, the corrected content can be restored from the git history. Reason: only the dispatch-time record is used as evidence, so changes made while the file is untracked are not recorded. Impact: medium. Reversible: yes.
- **A-2:** FR3 (e) (the current content is the same as the content of the adding commit) is a condition added to the four conditions of the answer. Reason: the four conditions alone would also recognize a file a person corrected and committed after the carry-over commit and before the next dispatch, which fails the completion definition that files changed by anyone other than the planner are not overwritten in `--batch`. The second state of the completion definition is still satisfied with this condition added. Impact: medium. Reversible: yes.
- **A-3:** The interrupted run of FR3 is identified as the last run whose `dispatch_digest_inputs` does not have the path. Reason: it is the only run that can satisfy the answer's condition that the path is absent from the interrupted run's `dispatch_digest_inputs` and present in every later run's. Impact: low. Reversible: yes.
- **A-4:** The adoption applies only to a `--batch` resume, and interactive execution does not change. Reason: this is the scope the answer decided. Impact: low. Reversible: yes.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] All acceptance criteria (AC-1 to AC-18) are satisfied

## Open Questions

None.

## References

- Requirements document: `feature-docs/interrupted-planner-plan-repair/REQUIREMENTS.md`
- Action decision: `em-workflow/references/contracts/spec-writer-contract.md`
- Phase procedure: `em-workflow/references/phases/create-plan-phase.md`
- Phase-state: `em-workflow/references/phase-state.md`
- Plan format validation: `em-workflow/scripts/validate-worker-output.py` (`extract_task_plan_files`)
