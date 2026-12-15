# Threat Model: set-aside-launch-prompt-scripts

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR9, NFR1-NFR6), REQUIREMENTS.md, the current Step
I.2.a / I.2.c prose of `em-workflow/references/implement-phase.md`, the
journal helper `em-workflow/scripts/journal-append-failed.py`, the validator
functions the launch-prompt script reuses, and the three queue hooks that
parse the implementer prompt. Tier: full. No DESIGN.md (design step
skipped).

The feature moves two security-relevant procedures from prose into scripts:
building the implementer's prompt from workflow.yaml values and an on-disk
path (text that reaches an LLM and is parsed by hooks), and mutating task
worktrees and branches with git from orchestrator-supplied arguments and
on-disk state. It also adds a script that writes the journal through the
existing helper, and four new shell call lines run by the orchestrator.
Four boundaries were found. The `input-handling` and `external-io` domains
of task0001 and task0002 set TB-1 and TB-2 to deep. task0003 and task0004
declare `external-io` and `input-handling` respectively for the
orchestrator-side handling of the same boundaries; their files appear in the
Boundary files lines below.

## Trust Boundaries

### TB-1: workflow.yaml values and the worktree path into the implementer prompt
Crossing: values of `tasks.{T}.plan`, `tasks.{T}.skills`, `tasks.{T}.files`
and `project.components` (written by planners and LLM edits, untrusted) and
the resolved on-disk path of the task worktree cross into the text of an LLM
prompt, which the queue hooks also parse for the task identity.
Boundary files: `em-workflow/scripts/build-launch-prompt.py`, `em-workflow/references/implement-phase.md`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A newline, U+2028 or a forged `task_id:` / `worktree_path:` text inside a data value or the worktree path adds a line that the queue hooks read as the task identity, so a hook acts on another task (FR7, NFR2) | TM-1 | Trusted identity lines come first; every data value is one ASCII-escaped JSON literal on its own line after the untrusted-data label; a worktree path holding a Cc character, U+2028 or U+2029 is rejected and no prompt is printed | task0002 AC-2, AC-3, AC-6 | VERIFICATION.md TM-1 |
| Elevation of privilege | A crafted `tasks.{T}.plan` (absolute, `..`, symlinked component, realpath outside `feature-docs/{feature}`) makes the implementer read an attacker-chosen file as its plan (FR7) | TM-2 | The four plan-path rules are applied with the validator's own `is_safe_relative_path` and `path_segments`; any violation is a rejection and no prompt is printed | task0002 AC-4 | VERIFICATION.md TM-2 |
| Elevation of privilege | The orchestrator launches implementers although a task was rejected, or builds the prompt by hand when the script fails, so unvalidated values reach a launch (FR8) | TM-3 | Every selected task's prompt is built before any launch; a rejection, a non-zero exit or an unresolvable script for any task aborts with `--failed-kind decision` and launches none; nothing is repaired and no prompt is built by hand | task0004 AC-1, AC-3 | VERIFICATION.md TM-3 |
| Tampering | The rejection reason echoes workflow.yaml text into the orchestrator's context, carrying instruction-shaped text into it (FR7) | TM-4 | The `reason` value is fixed text naming the failed rule; it never echoes an input value; the orchestrator treats it as data | task0002 AC-7, task0004 AC-6 | VERIFICATION.md TM-4 |

### TB-2: arguments and on-disk state into git and filesystem mutation
Crossing: the `--project-root` / `--feature` / `--task` arguments and the
filesystem entries under `.claude/worktrees/em-workflow/{feature}/` (which an
interrupted run or another process may have left or planted) cross into git
commands that move worktrees and rename branches.
Boundary files: `em-workflow/scripts/set-aside-task.py`, `em-workflow/scripts/build-launch-prompt.py`, `em-workflow/references/implement-phase.md`
Depth: deep (external-io, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | `$WT_ROOT/retired` is a symbolic link (dangling included) or a non-directory, so the move lands outside the feature's worktree root (FR1) | TM-5 | The parent check runs before `{n}` is chosen; a failed check stops the set-aside with nothing created, moved or renamed | task0001 AC-2 | VERIFICATION.md TM-5 |
| Tampering | A feature or task argument holding `/`, `..` or other off-shape text makes a script build a path or ref name outside the intended namespace | TM-6 | Both scripts check the feature shape, the task-id shape and an absolute project root before any filesystem or git access; a violation is an argument error with empty stdout and no side effect | task0001 AC-7, task0002 AC-7 | VERIFICATION.md TM-6 |
| Denial of service | A forced git form or a deletion during set-aside destroys uncommitted work in a task worktree or a branch (NFR1, FR1) | TM-7 | No git argument list contains `--force`, `-f`, `-D`, `-M` or `worktree remove`; nothing is deleted; the set-aside stops at the first failure and retries nothing; the prose states that no forced or other git command runs in place of the script on any result | task0001 AC-4, task0003 AC-4 | VERIFICATION.md TM-7 |
| Tampering | Git's message (which can name forced forms) is followed by the orchestrator as an instruction (NFR1) | TM-8 | `git_message` and `error` are reported as data; the prose states that no command they name or suggest is run | task0003 AC-4 | VERIFICATION.md TM-8 |

### TB-3: orchestrator command lines and script resolution
Crossing: placeholder values substituted into shell lines the orchestrator
runs, and the location from which each script and its helpers are loaded
(a file planted in the working directory or elsewhere would run with the
orchestrator's rights).
Boundary files: `em-workflow/references/implement-phase.md`, `em-workflow/scripts/set-aside-task.py`, `em-workflow/scripts/build-launch-prompt.py`
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | The journal helper, the validator module or the scripts themselves are resolved from the current directory or another location where a planted file runs instead (FR3, NFR4) | TM-9 | The orchestrator resolves the two scripts only the way Step I.0 step 4 resolves the phase's scripts, trying no other location; each script resolves its helper, the validator and `merge-task.sh` only from its own directory | task0001 AC-6, task0002 AC-7, task0003 AC-6, task0004 AC-5 | VERIFICATION.md TM-9 |
| Elevation of privilege | A quote, `$`, backtick or newline in a substituted value is read as shell syntax on a call line (NFR4) | TM-10 | Each value is escaped for the shell as one whole argument and no placeholder, unescaped `$` or brace is left; every expanded call line passes `destructive-guard.py` and `interpreter-mismatch-guard.py` with `CLAUDE_BATCH` removed and set | task0003 AC-6, task0004 AC-5 | VERIFICATION.md TM-10 |

### TB-4: set-aside failure into the journal
Crossing: the orchestrator's set-aside outcome crosses into the append-only
journal, the primary source for the stop hook and for post-mortem
diagnosis.
Boundary files: `em-workflow/scripts/set-aside-task.py`, `em-workflow/references/implement-phase.md`
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A `failed` event is written for a terminal failure, for a route-back cleanup failure, twice, or with a launch identity, so the journal misstates a task's state (FR3, FR4, FR6) | TM-11 | The set-aside mode never writes the journal; the record mode calls the helper exactly once with `--reason set-aside-failed` and no launch identity; the prose runs it only for a non-terminal Step I.2.a failure, after the launch loop and before the journal re-read, and never from the route-back cleanup | task0001 AC-4, AC-6, task0003 AC-2, AC-3 | VERIFICATION.md TM-11 |
