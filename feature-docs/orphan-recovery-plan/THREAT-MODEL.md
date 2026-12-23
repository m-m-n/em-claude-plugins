# Threat Model: orphan-recovery-plan

## Verdict
threats-identified

## Rationale
Inspected, at the full tier:

- the plan-mode command line the orchestrator composes;
- the re-run record file the orchestrator writes from an earlier plan output
  and from harness stop-tool observations;
- the journal and agent-index lines the script reads (written by hooks,
  `merge-task.sh` and the journal helper, in a directory other processes can
  also write);
- the git ref lookup and the helper invocation the script performs.

task0001 declares input-handling, external-io and data-persistence, so TB-1
and TB-3 are analysed deep. task0002 declares input-handling, so TB-2 is
analysed deep. Each task's boundary code appears in a Boundary files line:
the script for task0001, the implement-phase protocol for task0002. Both
tasks' test files carry no boundary.

One existing exposure is left unchanged. A forged agent-index entry can steer
the stop tool at another agent: the Orchestrator-side read already allows
that before this feature, and this feature moves the read into the script
with its selection rule and its results unchanged (A-6). No mitigation is
recorded for it here.

The transcript read (timestamps only) and the existing helper lock with its
launch-identity recheck are reused as they are. Plan output carries only task
ids, codes, reasons, the agent-index target and the launch timestamp, all of
which the orchestrator could already read, so no new information disclosure
arises.

## Trust Boundaries

### TB-1: Orchestrator-composed arguments and re-run records into the plan-mode script
Crossing: the `--feature`, `--project-root` and `--outstanding` values and the session inputs, which the orchestrator model composes; and the re-run record file, whose target and launch timestamp are copied by the model from an earlier plan output, and whose stop result and launch termination are the model's classification of harness observations (another process's view of state that may have moved on).
Boundary files: em-workflow/scripts/recover-orphaned-task.py, em-workflow/references/implement-phase.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A re-run record that no longer describes the current launch makes stop evidence about one agent or launch count as proof for another, and a `failed` is appended for a launch that was never stopped. Examples: a target that is no longer the latest agent-index candidate, or a launch timestamp of an earlier launch (FR5, FR6, NFR3). | TM-1 | Before any record value is used, the target is compared with the first usable candidate of the task's current latest agent-index entry, and the launch timestamp with the task's current last `launched` `at`. A mismatch gives residual (`agent-identity-unproven` / `launch-changed`), the helper is not invoked and the journal is byte-identical. | task0001 AC-4 | VERIFICATION.md TM-1 |
| Tampering | A malformed value makes the script either build paths outside the feature's worktree root or match the wrong task. Examples: an `--outstanding` element or a record key off the task-id shape, or a `--feature` value holding a separator or a dot segment (FR2). | TM-2 | `--outstanding` elements and record keys must fully match the task-id shape. `--feature` must be a single path segment. The record file is checked structurally. Any violation exits 2 before any journal or agent-index read and with no helper invocation. | task0001 AC-1 | VERIFICATION.md TM-2 |

### TB-2: Agent-index candidate text into the orchestrator's tool calls
Crossing: the taskstop target is text a hook copied from a harness launch response into agents.jsonl. The script returns it to the orchestrator model, which passes it to the stop tool and copies it into the re-run record.
Boundary files: em-workflow/scripts/recover-orphaned-task.py, em-workflow/references/implement-phase.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | Candidate text holding shell syntax reaches a Bash command line when the orchestrator hands the re-run values back to the script, and runs with the orchestrator's permissions (FR6). | TM-3 | Re-run values travel only in the record file, which the orchestrator writes with the Write tool outside the integration worktree. Only the file's path is passed. Plan mode has no option that takes a record value on the command line. | task0001 AC-1; task0002 AC-2 | VERIFICATION.md TM-3 |

### TB-3: Journal and agent-index contents into target derivation and the helper call
Crossing: journal.jsonl and agents.jsonl lines, written by hooks, `merge-task.sh` and the journal helper, in a worktree-root directory that other processes can also write. They decide which tasks plan mode evaluates, which paths and refs it observes, and which task id it passes to the journal helper.
Boundary files: em-workflow/scripts/recover-orphaned-task.py
Depth: deep (data-persistence, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A journal line whose task value is not a task id (for example one holding a path separator or a dot segment) becomes a target. The script then builds a worktree path or a branch ref from it, or passes it to the journal helper (FR3, FR5). | TM-4 | Only journal task values that fully match the task-id shape are considered. Any other line is ignored for targeting, observation and helper invocation, and the branch lookup runs without a shell. | task0001 AC-2 | VERIFICATION.md TM-4 |
