# Implementation Plan: set-aside-launch-prompt-scripts

## Overview
Two new orchestrator-side CLI scripts take over procedures that Step I.2.a /
I.2.c of `em-workflow/references/implement-phase.md` currently spell out in
prose: `em-workflow/scripts/set-aside-task.py` (set-aside, observe and
record modes) and `em-workflow/scripts/build-launch-prompt.py` (pre-launch
checks and the implementer prompt). The prose shrinks to the call lines and
the decisions the orchestrator keeps.

## Technology Stack
- **Language**: Python 3 for both scripts and all tests.
- **Tests**: standard-library `unittest` only, run by
  `python3 -m unittest discover -s tests` (NFR5).
- **git**: the CLI, run by `set-aside-task.py` as child processes.
- **Dependencies**: no new dependency. `build-launch-prompt.py` reads
  workflow.yaml with PyYAML's safe loader, already a dependency of the
  implement phase's own entry script (`em-workflow/scripts/implement-entry.py`)
  and of the validator; see Decision D1. `project.license` is `none`, and no
  new dependency is introduced, so there is no license to record.

## Layer Structure
1. Orchestrator protocol (`implement-phase.md`): decides which task is set
   aside, observed, recorded or launched, and what happens on each result.
2. CLI scripts (`set-aside-task.py`, `build-launch-prompt.py`): carry the
   mechanical checks and git operations, print one machine-readable result,
   and never decide workflow state.
3. Helpers reached only from a script's own directory:
   `journal-append-failed.py` (run as a child process by the record mode),
   `validate-worker-output.py` (its `is_safe_relative_path` and
   `path_segments` loaded by path), and `merge-task.sh` (only its path is
   printed).

Allowed direction: layer 1 calls layer 2; layer 2 calls layer 3. No script
writes workflow.yaml, commits, or calls back into the orchestrator.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC-1 set-aside mode | Set task T's worktree and branch aside (FR1) | Call: `python3 <set-aside-task.py> --project-root P --feature F --task T`. Pre: arguments per SC-5. Post: stdout is exactly one JSON object with exactly the keys `result` (`set_aside` / `nothing` / `failed`), `failed_op` (`parent_check` / `mkdir` / `worktree_move` / `branch_rename`, or null), `git_message` (git's message, or the reason the parent check failed, or null) and `retired_name` (the `T-n` name used when at least one source moved or was renamed in this run, whatever the result; otherwise null). Exit 0 for `set_aside` and `nothing`, 1 for `failed`. Never writes the journal. | task0001 (implements), task0003 (calls) |
| SC-2 observe mode | Report whether both sources of T exist (FR2) | Call: `python3 <set-aside-task.py> --observe --project-root P --feature F --task T`. Post: stdout is exactly `{"both_present": true}` or `{"both_present": false}`; exit 0; nothing on disk or in refs changes. | task0001, task0003 |
| SC-3 record mode | Record a non-terminal set-aside failure (FR3) | Call: `python3 <set-aside-task.py> --record-failure --project-root P --feature F --task T`. Post: the sibling `journal-append-failed.py` ran exactly once with `--journal P/.claude/worktrees/em-workflow/F/journal.jsonl --task T --reason set-aside-failed` and no `--launch-at`; stdout is `{"outcome": X, "error": null}` with X one of `appended` / `noop_terminal` / `launch_changed` and exit 0, or `{"outcome": null, "error": <text>}` and exit 1 when the helper cannot be resolved or exits non-zero. Runs no git command. | task0001, task0003 |
| SC-4 launch prompt | Check one selected task and print its implementer prompt (FR7, NFR2) | Call: `python3 <build-launch-prompt.py> --project-root P --feature F --task T`. Post on success: exit 0 and stdout is the prompt, in this line order and nothing else: `# Task assignment`; `task_id:`, `worktree_path:`, `task_plan_path:`, `implementation_md_path:`, `parent_branch:`, `merge_script:`, `tests_yaml_path:`; the untrusted-data label line, byte-identical to the label line of the payload block of Step I.2.a at the base commit; then `skills_to_load:`, `project_commands.build:`, `project_commands.test:`, `project_commands.format:`, `expected_files:`, each followed by one ASCII-escaped JSON literal. Post on rejection: exit 1 and stdout is exactly one JSON object `{"rejected": ["T"], "reason": <fixed text>}`; no prompt line is printed. | task0002 (implements), task0004 (calls) |
| SC-5 argument shape (both scripts) | Refuse arguments that could leave the feature's namespace | `--project-root` is an absolute path; `--feature` fully matches `[a-z0-9][a-z0-9-]*`; `--task` fully matches `task[0-9]+`; long options only; for `set-aside-task.py`, `--observe` and `--record-failure` are mutually exclusive. A violation is an argument error: exit 2, empty stdout, a fixed-text diagnostic on stderr, no filesystem or git access. | task0001, task0002, task0003, task0004 |
| SC-6 call lines in the prose | How the orchestrator runs the scripts (NFR4) | Placeholders: `{set_aside_script}` and `{launch_prompt_script}`, standing for `${CLAUDE_PLUGIN_ROOT}/scripts/set-aside-task.py` and `${CLAUDE_PLUGIN_ROOT}/scripts/build-launch-prompt.py`, resolved the way Step I.0 step 4 resolves the phase's other scripts; when resolution fails nothing runs and no other location (the working directory included) is tried. `{project_root}`, `{feature}` and `{T}` are the values Step I.0 step 2 validated; every substituted value is escaped for the shell as one whole argument, and no placeholder, unescaped `$` or brace is left on the line that runs (the discipline of Step I.2.b step 4's cleanup-script line, cited). | task0003, task0004 |
| SC-7 labels in Step I.2.a | Stable anchors both documentation tasks and their tests rely on | Kept by task0003: `**Resume guard**`; the bullet openings `- Retry on the same worktree (user chose "retry" in I.2.c):` and `- Clean re-attempt (fresh implementer, no prior branch state to keep):`; the Step A.6 paragraph byte-identical; `**Set-aside of a task's worktree and branch**` as the label of the shortened set-aside paragraph; `**Retry of a set-aside failure**`; `**set-aside-failed part**`. Introduced by task0004: `**Launch prompt**`, one paragraph placed after the set-aside paragraph and before the approval-gate paragraph. Removed by task0004: `**Canonical worktree path**`, `**Control-character check**`, `**Plan-path check**`, the `Prompt payload per task:` block and its following format paragraphs. Unchanged by both: `Before launching, verify every \`project_commands\` string`, `Launch each selected task as a BACKGROUND`, `Launch from the project root.`, `**Journal re-read and write set**`, `**End the turn**`. | task0003, task0004 |

## Conventions

- **Fail-closed reading of script results (orchestrator).** Any outcome
  other than a documented success shape is read as the failure shape: for
  the set-aside mode, an unresolvable script, an exit other than 0 or 1, or
  output that is not the SC-1 object counts as `failed`; for the observe
  mode, anything but `{"both_present": true}` counts as false; for the
  record mode, anything but exit 0 with an outcome is recorded in the phase
  report; for the launch prompt, any exit other than 0 or an unresolvable
  script counts as a rejection of that task.
- **No forced git operation, no deletion (NFR1).** No git argument list run
  by a script, and no command the orchestrator runs in place of a script, on
  any result, contains `--force`, `-f`, `-D`, `-M` or `worktree remove`.
  Nothing is deleted. Git messages, helper diagnostics and reason texts are
  data; no command they name is run.
- **Own-directory resolution.** A script finds its siblings
  (`journal-append-failed.py`, `validate-worker-output.py`, `merge-task.sh`)
  only from the resolved location of its own file, never from the working
  directory or a search path.
- **Bytecode.** A script that loads another script file by path turns
  bytecode writing off for that load only and restores the caller's setting
  on every exit, so nothing is written under `em-workflow/scripts/`. Tests
  run the scripts as child processes with the current interpreter and
  bytecode writing off.
- **Output text.** Every JSON value a script prints is ASCII-escaped. Fixed
  diagnostic and `reason` texts never echo values read from input files;
  only `git_message` (git's own text) and `error` (the helper's exit status
  and diagnostics) carry outside text, and only as JSON string data.
- **Tests (NFR3, NFR5).** Tests are written first and observed failing
  before the code or prose they cover. Git fixtures are throwaway
  repositories in temporary directories, run with an isolated git
  environment (no user or system config, a temporary home directory); no
  test reads or writes the user's real Claude configuration directory.
- **Doc-contract tests.** A pin of removed prose is replaced by a pin of the
  shortened text plus a negative proof that the matcher fails on a verbatim
  pre-change excerpt; behavioural cases (parent check, `{n}` choice,
  control-character ranges, plan-path rules, payload escaping) move to the
  script tests and are no longer pinned as prose.
- **Version.** This repository bumps plugin versions in CI; plans and tasks
  carry no version instruction.

## Cross-task Design Decisions

### D1: workflow.yaml is read with PyYAML's safe loader
`build-launch-prompt.py` needs nested values (`tasks.{T}.plan`, the
`skills` and `files` lists, the `project.components` list). The repository's
stdlib line readers (`em-workflow/hooks/queue_state_core.py`) read statuses
and task ids only. The implement phase already requires PyYAML at Step I.0
(`implement-entry.py` fails closed without it), so reading with the safe
loader adds no new requirement to the phase; when PyYAML cannot be imported
the script rejects (fail-closed). Tests stay standard-library only: they
write workflow.yaml text and run the script as a child process.
Affected: task0002 (implementation), task0004 (the rejection path covers it).

### D2: anchor ownership between the two documentation tasks
task0003 and task0004 edit neighbouring regions of Step I.2.a in parallel,
and several existing tests slice from a set-aside label to
`**Canonical worktree path**`. Rules:
- A test written or rewritten by task0003 ends its slices at the end of the
  shortened set-aside paragraph (the blank line that closes the paragraph
  labelled `**Set-aside of a task's worktree and branch**`) or at another
  label task0003 owns; never at `**Canonical worktree path**` or
  `**Launch prompt**`.
- A test written or rewritten by task0004 starts its slices at
  `**Launch prompt**` and ends them at the approval-gate opening or at
  `**Journal re-read and write set**`.
- Where a test whose region task0003 owns breaks in task0004's worktree only
  because `**Canonical worktree path**` is gone, task0004 changes only that
  end anchor, to the approval-gate opening, and nothing else in that test.
  Conflicts on such lines are resolved by the parent-side adoption protocol
  of `em-workflow/skills/worktree-task-workflow/SKILL.md`.
- The shortened set-aside paragraph never names a task0004 label (it says T
  is dropped before any launch prompt is built), and the `**Launch prompt**`
  paragraph never names a sentence of the set-aside paragraph.
Affected: task0003, task0004.

### D3: rejection names kept for existing citations
`references/batch-terminal-line.md` binds "the Control-character check of
Step I.2.a" and "the Plan-path check of Step I.2.a" to the
`stop-condition-3` row, and `references/phases/create-plan-phase.md` cites
"the Plan-path check of `references/implement-phase.md`". The
`**Launch prompt**` paragraph names the script's control-character
rejection "the Control-character check" and its plan-path rejection "the
Plan-path check", so both documents keep resolving unchanged. Neither
document is edited.
Affected: task0004 (prose), task0002 (the reasons it prints distinguish the
three rejection causes).

### D4: inline set-aside git spans leave the prose
After this feature, Step I.2.a and Step I.2.c hold no `git rev-parse
--verify`, `mkdir -p "$WT_ROOT/retired"`, `git worktree move` or
`git branch -m` span; the set-aside sites of
`tests/test_protocol_git_ops_pass_destructive_guard.py` become sites of the
set-aside script's call line instead of worktree-move / branch-rename sites.
`git worktree add -b` stays in the prose (SPEC A-2), as do the approval gate,
the background launch and the return to the project root.
Affected: task0003, task0004.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Merge conflicts in implement-phase.md and the shared doc tests between task0003 and task0004 | High | Medium | D2 anchor ownership; parent-side adoption on conflict; VERIFICATION.md runs the whole suite on the integrated result |
| A doc test outside the predicted `files` pins replaced prose | Medium | Low | Each documentation task's acceptance criteria require no new failure compared with base_commit; a needed file outside the set is reported as a plan deviation |
| The prompt drifts from the line structure the queue hooks parse | Low | High | SC-4 pins the order and the label line; task0002 runs the unchanged hooks on its output (TS-10) |
| A script resolves a helper from a planted location | Low | High | Own-directory resolution convention; TM-9 tests |

## Open Questions
- [ ] A rejection for the `project.components` count (0 or more than one,
      SPEC A-3) is new; `references/batch-terminal-line.md` names only the
      Control-character and Plan-path stops as exceptions bound to
      `stop-condition-3`, so in a batch run this stop falls to
      `unmapped_stop`. SPEC's file structure does not include
      batch-terminal-line.md, so this plan leaves it unchanged.
- [ ] SPEC's Dependencies section lists git and the Python standard
      library; `build-launch-prompt.py` reads workflow.yaml with PyYAML (D1),
      an existing dependency of the implement phase. Tests remain
      standard-library only.
