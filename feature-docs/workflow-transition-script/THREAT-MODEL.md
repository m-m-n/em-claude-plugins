# Threat Model: workflow-transition-script

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR11, NFR1-NFR6, Security Considerations),
REQUIREMENTS.md, and the code paths the feature adds or replaces. These are
the two new scripts (`em-workflow/scripts/workflow-transition.py` and
`em-workflow/scripts/phase-state.py`), the `validate_phase_state` change in
`em-workflow/scripts/validate-worker-output.py`, and the orchestrator prose
that will invoke them (`em-workflow/references/implement-phase.md`,
`em-workflow/references/phase-state.md`,
`em-workflow/skills/develop/SKILL.md`). The tier is full. The tasks declare
`input-handling`, `data-persistence` and `external-io`, so every boundary
below is analysed at deep depth.

What the feature handles:
- text from implementer reports, which is untrusted (notes, deviation paths,
  write-rejection text);
- repository-controlled files (workflow.yaml, the journal, phase-state YAML);
- CLI arguments that become git targets and filesystem paths;
- a branch ref that other processes advance at the same time.

`em-workflow/references/workflow-schema.md` (task0004) only gains a citation
of the script's name. Test modules are not boundary code. Neither appears
under any `Boundary files` line.

## Trust Boundaries

### TB-1: Report-derived text into workflow.yaml and batch-audit.yaml
Crossing: the orchestrator relays implementer-authored text (report notes,
admitted deviation paths, write-rejection path and text, wake decline audit
records) as JSON data through the `--input` file into line-level writes of
workflow.yaml and `phase-state/batch-audit.yaml`, which are then committed.
Boundary files: em-workflow/scripts/workflow-transition.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A newline, quote, `#`, `: ` or leading YAML indicator inside a relayed value ends its scalar and injects keys. For example, it could add a `status` or a `routeback_failed_journal_line` to another task, which queue_state_core, the hooks and later phases then read as real state (FR3, NFR2, NFR3). | TM-1 | Every string value taken from the input is written as one single-line double-quoted scalar, with backslash, double quote and every control character escaped. The edited text is checked by queue_state_core's unread-form reader before anything is written, and a candidate with an unread form stops with `write_failed` and nothing written. | task0002 AC-7 | VERIFICATION.md Performance / Security Verification TM-1 |
| Tampering | A malformed or crafted input document (unknown keys, wrong types, a task id that is not registered) makes the script write into the wrong task or write fields outside the op's write set (FR3, NFR3). | TM-2 | The input is validated against the closed schema of IMPLEMENTATION.md C3/C4 (exact key sets, types, registered task ids) before any write. On violation the script stops with `input_invalid`, and nothing is written or committed. | task0002 AC-7 | VERIFICATION.md Performance / Security Verification TM-2 |
| Information disclosure | The script echoes text read from workflow.yaml, the journal, the input file or a child process's output to stdout or stderr. That text reaches the orchestrator's context and the run logs (FR4, NFR3). | TM-3 | stdout carries only the four-key result document, whose values come from fixed vocabularies, booleans and a validated commit SHA. stderr carries only fixed text and path names. The output of queue-state.py, commit-docs.sh and git is captured and never forwarded. | task0002 AC-7 | VERIFICATION.md Performance / Security Verification TM-3 |

### TB-2: CLI arguments into git targets and filesystem paths
Crossing: argument values supplied by the orchestrator (`--feature`,
`--project-root`, task ids, `--input`) become the integration worktree path,
the branch name passed to `git rev-parse` / `git reset --hard`, and child
process arguments.
Boundary files: em-workflow/scripts/workflow-transition.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A feature or task id containing `/`, `..`, whitespace or a leading `-` aims `reset --hard` at another worktree or branch, or is read by git as an option. That discards someone else's uncommitted state or ref (FR1, NFR4). | TM-4 | `--feature` must match the Step I.0 feature shape and task ids the task-id shape. Abbreviated and unknown options are rejected. Every child process runs from an argument vector with no shell. Any violation exits 2 with empty stdout before any git command runs. | task0002 AC-1 | VERIFICATION.md Performance / Security Verification TM-4 |

### TB-3: Concurrent implementer merges into the integration branch
Crossing: implementer processes (`merge-task.sh`) advance
`em-workflow/{feature}/integration` while the script holds a refreshed tree
and is about to commit.
Boundary files: em-workflow/scripts/workflow-transition.py
Depth: deep (data-persistence, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A refresh to a captured SHA rewinds the branch ref and drops a merge, or a commit built on a stale tree overwrites merged work. Either loses implemented tasks (FR2, FR5). | TM-5 | The capture is read from the branch ref before the refresh. The refresh always targets the literal branch name, never a SHA or `HEAD`. Every commit passes the captured tip as commit-docs.sh's expected base tip, so a concurrent advance surfaces as exit 4. Recovery is the bounded re-capture, refresh, re-derive and single retry, and `--on-exit4 stop` disables the retry. | task0002 AC-2, task0002 AC-3 | VERIFICATION.md Performance / Security Verification TM-5 |

### TB-4: Record files and repository phase-state YAML into phase-state.py
Crossing: the orchestrator writes a JSON record that carries answers and
worker-run data, and the repository holds a phase-state YAML file that a
merged branch could have altered. Both are parsed by `phase-state.py`, which
writes the audit record the protocol relies on.
Boundary files: em-workflow/scripts/phase-state.py, em-workflow/scripts/validate-worker-output.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | An upsert silently rewrites recorded history. Examples: overwriting an answer (re-answer), changing an artifact digest to mask an edited artifact, moving a worker run out of `discarded_stale`, or rewriting the Nth classification entry. The result is a corrupt phase-state that later steps trust (FR7, FR8). | TM-6 | Identity and idempotency rules: a diverging re-statement and a transition outside the table give `protocol_error`, and the file is not touched. The full candidate document passes `validate_phase_state` before the single write. A record outside the closed record schema gives `protocol_error`. | task0001 AC-1, task0001 AC-2, task0001 AC-3, task0001 AC-4 | VERIFICATION.md Performance / Security Verification TM-6 |
| Elevation of privilege | A phase-state YAML file carrying a language-object tag makes the loader construct arbitrary objects or run code inside the orchestrator's process (FR7). | TM-7 | The phase-state file is read only by a safe YAML load that constructs plain data. A file the safe load rejects exits 1 with the file untouched. | task0001 AC-5 | VERIFICATION.md Performance / Security Verification TM-7 |

### TB-5: Report-derived text into orchestrator command lines
Crossing: the orchestrator, following the edited prose, turns report-derived
values into script invocations it runs through the Bash tool.
Boundary files: em-workflow/references/implement-phase.md, em-workflow/references/phase-state.md, em-workflow/skills/develop/SKILL.md, em-workflow/scripts/workflow-transition.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | Untrusted text (notes, paths, rejection text, answers) placed on a command line breaks shell quoting and runs attacker-chosen commands, or trips a guard and stalls an unattended run (NFR3, NFR4). | TM-8 | The prose directs every untrusted value into a JSON file the orchestrator writes with the Write tool outside the integration worktree, and passes only that file's path. The scripts take no free-text argument: their CLIs accept only ids, integers, closed tokens and paths. workflow-transition.py rejects an `--input` path inside the integration worktree with exit 2. | task0002 AC-1, task0003 AC-4, task0004 AC-5 | VERIFICATION.md Performance / Security Verification TM-8 |
