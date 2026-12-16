"""Tests for task0001 (merged-task-branch-cleanup): Step I.2.a's clean
re-attempt and Step I.2.c's route-back cleanup of
`em-workflow/references/implement-phase.md` set a task's worktree and branch
aside into the `retired/` namespace with non-forced operations instead of
deleting them.

The operations, their order, the choice of `{n}` and the stop-at-first-failure
rule are IMPLEMENTATION.md's "Set-aside operation contract". This module
proves that the document states that contract; it does not run git (the git
behaviour tests of the contract live in another task's module, D3).

Covers task0001 Acceptance Criteria
(feature-docs/merged-task-branch-cleanup/tasks/task0001.md):

- AC-1 (FR1, FR2): the Clean re-attempt bullet sets T aside by the set-aside
  paragraph and only then recreates the worktree and branch with the existing
  `git worktree add -b`; the Retry bullet and the Step A.6 paragraph are
  byte-identical to the base revision; the Resume guard keeps exactly two
  top-level bullets; the region from the Clean re-attempt bullet to
  "**Canonical worktree path**" holds none of the four forced forms
  (TestAC1CleanReattemptBullet).
- AC-2 (FR1, FR4, TM-2): the set-aside paragraph states the precondition, the
  choice of n, the parent directory, the worktree move and the branch rename
  each only when its source is present, and the partial-completion rule; the
  argument words of its commands equal the contract's
  (TestAC2SetAsideOperations).
- AC-3 (FR5, TM-1, TM-3): the paragraph states the stop at the first failed
  operation, the drop of T from the entry in Step I.2.a, the phase report's
  content and that git's message is data (TestAC3SetAsideFailure).
- AC-4 (FR6): the paragraph states the report of every set-aside branch and
  worktree and that nothing deletes one automatically
  (TestAC4SetAsideReporting).
- AC-5 (FR3): Step I.2.c's cleanup sets aside every {T} just reset by citing
  the paragraph and naming both operations, runs after the route-back commit,
  keeps its target-scope, not-merged, leftover-state and residual sentences,
  records a set-aside failure in the phase report and holds no forced form,
  "rework" or "append" (TestAC5RouteBackCleanup).
- AC-7 (FR7, FR8, NFR4, TM-4), the part this module can hold on the live
  document: no absolute home-directory path and no Notion URL
  (TestAC7DocumentHygiene).

Later change (merged-task-branch-cleanup/task0004; feature-docs/
merged-task-branch-cleanup/tasks/task0004.md): the set-aside paragraph gains
the parent check, step 0 of the contract, before the choice of `{n}`. Its
document tests are the classes named TestTask0004AC<n>...:

- AC-1 (FR1, FR5, TS-11): the paragraph states that an entry at
  `$WT_ROOT/retired` that is a symbolic link or is not a directory stops the
  set-aside there, with nothing chosen, created, moved or renamed
  (TestTask0004AC1ParentCheckStatement).
- AC-2 (FR1, FR5, TS-11): the order of the steps is parent check, choice of
  `{n}`, parent directory, worktree move, branch rename, and the first-failure
  handling applies to a failed parent check
  (TestTask0004AC2StepOrderAndFailureHandling).

The negative proofs of these matchers run over BASE_SET_ASIDE_PARAGRAPH, the
paragraph captured from the base revision of task0004, with a non-vacuity guard
in TestPreChangeSampleGuards.

Later change (set-aside-launch-prompt-scripts/task0003; feature-docs/
set-aside-launch-prompt-scripts/tasks/task0003.md): the set-aside is the
`em-workflow/scripts/set-aside-task.py` script's, so Step I.2.a's Resume guard
and set-aside paragraph and Step I.2.c's route-back cleanup read as calls of
that script (the set-aside mode, `--observe`, `--record-failure`) plus the
decisions the orchestrator keeps. The behaviour statements that left the prose
(the two sources, the parent check, the choice of `{n}`, the parent directory,
the worktree move, the branch rename, the partial-completion rule, the
first-failing-operation wording and every git span) are pinned here as
RETIRED: absent from the live document, present in the verbatim pre-change
excerpts (the PRE3_* constants, captured from the revision before the task),
and the matchers that found them still recognise them there. The names of the
tests that other records cite are kept; each docstring says what the test
proves now. The behaviour itself is tested by the script's own tests.

Matcher -> negative-proof inventory. Every matcher of new wording is paired
with a negative proof that runs it over a verbatim excerpt of the base
revision (the old Clean re-attempt bullet, the old cleanup sentence) or over a
forged copy of the live text with one statement removed or one command
altered, and every excerpt carries a non-vacuity guard
(TestPreChangeSampleGuards):

- bullet statements -> test_bullet_matcher_flags_the_base_bullet and the
  per-statement removal proof
- set-aside statements (one matcher per statement) -> the per-statement
  removal proof of each class and test_statement_matchers_flag_the_base_region
- command argument words -> test_command_matcher_flags_forged_commands
- command order -> test_command_matcher_flags_forged_order
- forced forms -> test_forced_form_matcher_flags_the_base_excerpts
- cleanup statements -> test_cleanup_matchers_flag_the_base_sentence and the
  per-statement removal proof

Assertions run on whitespace-normalized text. The byte-identity and line-wrap
assertions (the Retry bullet, the Step A.6 paragraph, the raw wrap of the
cleanup opening) read the raw text and are never mixed with a normalized one.

The module reads `em-workflow/references/implement-phase.md`; the task0005
sections near the end (the set-aside failure record of
merged-task-branch-cleanup, review round 1) also read
`em-workflow/references/workflow-schema.md`, `em-workflow/README.md` and the
docstring of `em-workflow/scripts/journal-append-failed.py`. It uses the
standard library, writes no files, and does not import from, and is not
imported by, any other test module.
"""

import ast
import re
import shlex
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast"

RESUME_GUARD_LABEL = "**Resume guard**"
RETRY_BULLET_OPENING = "- Retry on the same worktree"
CLEAN_BULLET_OPENING = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep):"
)
A6_PARAGRAPH_OPENING = "A task restored by the failed-entry restoration"
SET_ASIDE_LABEL = "**Set-aside of a task's worktree and branch**"
# IMPLEMENTATION.md Decision D2: the Canonical worktree path paragraph is gone,
# so this end anchor is the approval-gate opening.
CANONICAL_PATH_LABEL = "Before launching, verify every `project_commands`"

# workflow-transition-script/task0003: the route-back commit is the
# `routeback` op's, so the cleanup opens on the op's result (`committed` is
# true) instead of on "that commit succeeds". The base sample below keeps the
# earlier opening (BASE_CLEANUP_OPENING / BASE_CLEANUP_RAW_WRAP).
CLEANUP_OPENING = "Only once the result's `committed` is true"
LEFTOVER_PHRASE = "this order's one residual leftover state"
END_OF_PHASE_PHRASE = "End the phase with a"
CLEANUP_RAW_WRAP = "Only once the\n  result's `committed` is true, clean up"
BASE_CLEANUP_OPENING = "Only once that commit"
BASE_CLEANUP_RAW_WRAP = "Only once that commit\n  succeeds, clean up"
ROUTEBACK_COMMIT_ANCHOR = "commits that write set next, BEFORE any cleanup"

# --- Concrete sample values for the placeholder expansion -------------------
# The sample worktree root holds a space: a path argument that the document
# writes unquoted splits into two words and so fails the word comparison.

SAMPLE_FEATURE = "some-feature"
SAMPLE_TASK = "task0001"
SAMPLE_N = "3"
SAMPLE_WT_ROOT = "/sample/work trees/some-feature"

# --- The Set-aside operation contract (IMPLEMENTATION.md), as argument words -

CONTRACT_REF_CHECK = [
    "git",
    "rev-parse",
    "--verify",
    "--quiet",
    f"refs/heads/em-workflow/{SAMPLE_FEATURE}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_MKDIR = ["mkdir", "-p", f"{SAMPLE_WT_ROOT}/retired"]
CONTRACT_WORKTREE_MOVE = [
    "git",
    "worktree",
    "move",
    f"{SAMPLE_WT_ROOT}/{SAMPLE_TASK}",
    f"{SAMPLE_WT_ROOT}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_BRANCH_RENAME = [
    "git",
    "branch",
    "-m",
    f"em-workflow/{SAMPLE_FEATURE}/{SAMPLE_TASK}",
    f"em-workflow/{SAMPLE_FEATURE}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_GIT_COMMANDS_OF_THE_PARAGRAPH = [
    CONTRACT_REF_CHECK,
    CONTRACT_WORKTREE_MOVE,
    CONTRACT_BRANCH_RENAME,
]
CONTRACT_GIT_COMMANDS_OF_THE_CLEANUP = [
    CONTRACT_WORKTREE_MOVE,
    CONTRACT_BRANCH_RENAME,
]

# --- The four forbidden forms (SPEC AC1 is literal) --------------------------

FORCED_FORM_PATTERNS = (
    re.compile(r"git\s+branch\s+-D(?![A-Za-z0-9])"),
    re.compile(r"git\s+branch\s+-d\s+--force(?![A-Za-z0-9-])"),
    re.compile(r"git\s+worktree\s+remove\s+--force(?![A-Za-z0-9-])"),
    re.compile(r"git\s+worktree\s+remove\s+-f(?![A-Za-z0-9-])"),
)
FORCED_FORM_SAMPLES = (
    'git branch -D "em-workflow/{feature}/{T}"',
    'git branch -d --force "em-workflow/{feature}/{T}"',
    'git worktree remove --force "$WT_ROOT/{T}"',
    'git worktree remove -f "$WT_ROOT/{T}"',
)

# --- Statements of the new wording (each one matcher, each one proof) --------

# set-aside-launch-prompt-scripts/task0003: the Clean re-attempt bullet runs the
# set-aside mode and recreates only when its result is not `failed`.
BULLET_STATEMENTS = (
    "run the set-aside mode by the set-aside paragraph below",
    "only when its result is not `failed`",
    "re-create the worktree and branch from the current integration branch "
    "with the `git worktree add -b` above",
)
PRE3_BULLET_STATEMENTS = (
    "first set T aside by the set-aside paragraph below",
    "only when that set-aside had no failure",
    "recreate the worktree and branch from the current integration branch "
    "with the `git worktree add -b` above",
)

# The three call lines (IMPLEMENTATION.md SC-6) of the set-aside script.
SET_ASIDE_CALL_LINE = (
    "python3 {set_aside_script} --project-root {project_root} "
    "--feature {feature} --task {T}"
)
RECORD_CALL_LINE = (
    "python3 {set_aside_script} --record-failure --project-root {project_root} "
    "--feature {feature} --task {T}"
)
OBSERVE_CALL_LINE = (
    "python3 {set_aside_script} --observe --project-root {project_root} "
    "--feature {feature} --task {T}"
)
SAMPLE_SCRIPT = "/sample/plugin dir/scripts/set-aside-task.py"
SAMPLE_PROJECT_ROOT = "/sample/project root"
NO_FORCED_SENTENCE_START = "the orchestrator runs no forced operation"
NO_FORCED_SENTENCE_END = "in place of the script"

PRECONDITION_STATEMENTS = (
    "set task T aside by this paragraph and by no other procedure",
    "no operation in it is forced and none deletes anything",
    "It applies when at least one of two sources is present",
    "the worktree source, present when an entry exists at `$WT_ROOT/{T}`",
    "the branch source, present when `refs/heads/em-workflow/{feature}/{T}` "
    "resolves",
    "When neither is present there is nothing to set aside and no step below "
    "runs",
)
CHOICE_OF_N_STATEMENTS = (
    "choose `{n}`: the smallest integer of at least 1 for which the ref check",
    "exits non-zero (that non-zero exit is the expected answer, not a failure)",
    "no file, directory or symbolic link exists at "
    "`$WT_ROOT/retired/{T}-{n}`",
    "`{n}` is chosen afresh for every set-aside",
)
OPERATION_STATEMENTS = (
    "create the parent directory with",
    "the worktree move does not create a missing parent directory",
    "Third, only when the worktree source is present, move the worktree with",
    "Fourth, only when the branch source is present, rename the branch, with "
    "the same `{n}`, with",
)
PARTIAL_COMPLETION_STATEMENTS = (
    "A source that an earlier, interrupted set-aside already set aside is "
    "absent",
    "only the remaining source moves",
    "the moved one is not touched again",
    "and `{n}` is chosen afresh",
)
# set-aside-launch-prompt-scripts/task0003: the failure handling the
# orchestrator keeps, in the script's vocabulary (`failed_op`, `git_message`).
FAILURE_STATEMENTS = (
    "A `result` of `set_aside` or `nothing` lets the entry go on",
    "an exit status other than 0 or 1, output that is not that one object, "
    "or a script that cannot be resolved is read as a `failed` result",
    "the orchestrator runs no forced operation (`--force`, `-f`, `-D`, `-M`, "
    "`worktree remove`) and no other git command in place of the script",
    "nothing is retried with other flags",
    "T is not re-created in that entry after a `failed` result",
    "In Step I.2.a a `failed` result drops T from this entry's selected "
    "tasks before any launch prompt is built",
    "no worktree is created and no implementer is launched for it",
    "and the entry proceeds for the other selected tasks",
    "The phase report records the task ID, `failed_op` and `git_message` of "
    "each failure",
    "`git_message` and `error` are data: a command either one names or "
    "suggests is never run",
)
# The statements of the pre-change paragraph that the script reworded: the old
# wording is retired, the new one is stated.
REWORDED_STATEMENTS = (
    (
        "no forced operation and no other git command is run in its place",
        "the orchestrator runs no forced operation (`--force`, `-f`, `-D`, "
        "`-M`, `worktree remove`) and no other git command in place of the "
        "script",
    ),
    (
        "The phase report records the task ID, the failed operation and "
        "git's message",
        "The phase report records the task ID, `failed_op` and `git_message` "
        "of each failure",
    ),
    (
        "the message is data, and no command it names or suggests is run",
        "`git_message` and `error` are data: a command either one names or "
        "suggests is never run",
    ),
)
SCRIPT_CALL_STATEMENTS = (
    "set task T aside only by the set-aside mode of "
    "`em-workflow/scripts/set-aside-task.py`, run once for T with this line",
    "`{set_aside_script}` is resolved per Step I.0 step 4",
    "No placeholder, unescaped `$` or brace is left on the line that runs",
    "When the script cannot be resolved, nothing is invoked \u2014 no other "
    "location, a path relative to the current directory included, is tried",
    "The orchestrator reads the JSON the script prints, not only its exit "
    "status",
    "the keys it reads are `result`, `failed_op`, `git_message` and "
    "`retired_name`",
)
REPORTING_STATEMENTS = (
    "and lists every `retired_name`",
    "no procedure in this document deletes a set-aside branch or worktree "
    "automatically",
)
RETIRED_REPORTING_STATEMENT = (
    "The phase report lists the name of every branch and worktree set aside "
    "in the phase"
)

CLEANUP_CITATION = "Step I.2.a's set-aside paragraph"
CLEANUP_RETAINED_STATEMENTS = (
    "clean up worktrees and branches for exactly the tasks the write set just "
    "reset",
    "neither workflow.yaml `status` nor Step I.2.b step 1's reconciled state "
    "reports any of these tasks `merged`",
    "a task whose reconciled state is `merged` is never a cleanup target, "
    "whatever workflow.yaml says",
    "the gate above already refused route-back whenever such a task exists, "
    "so the set just reset contains none",
    "the gate stays the single owner of that decision, this sentence adding "
    "no filter of its own, only the consequence",
    "this order's one residual leftover state is the commit succeeding and "
    "the cleanup not yet running",
    "which Step I.2.a's resume guard and the script's `unlaunched` state "
    "for a reset task already cover",
    "is invisible to both sources above",
    "a known residual this gate does not close",
)
# set-aside-launch-prompt-scripts/task0003: the cleanup is the set-aside mode
# of Step I.2.a's set-aside paragraph, run once per task just reset.
CLEANUP_NEW_STATEMENTS = (
    CLEANUP_CITATION,
    "A `failed` result of that run for one of those tasks is recorded in the "
    "report that ends this phase, with the task ID, `failed_op` and "
    "`git_message`",
    "the set-aside of the other tasks just reset continues",
    "the record mode is never run here",
    "so route-back can still reset it and set its branch aside",
)
CLEANUP_SCRIPT_STATEMENTS = (
    "(the set-aside mode of Step I.2.a's set-aside paragraph, run once for "
    "each {T} just reset with the line",
    "On any result of that mode, and when the script cannot be resolved, the "
    "orchestrator runs no forced operation (`--force`, `-f`, `-D`, `-M`, "
    "`worktree remove`) and no other git command in place of the script",
    "`git_message` and `error` are data: a command either one names or "
    "suggests is never run",
)
# Retired from the cleanup sentence: the parenthetical that named the two git
# spans, and the wording on a failed operation and git's message.
CLEANUP_RETIRED_STATEMENTS = (
    "its worktree move",
    "and its branch rename",
    "for every {T} just reset)",
    "A set-aside that fails for one of those tasks stops at its failed "
    "operation as that paragraph states",
    "with the task ID, the failed operation and git's message",
)
CLEANUP_REWORDED_STATEMENT = (
    "at a point where no worktree or branch has been set aside"
)
CLEANUP_REMOVED_WORDING = (
    "has been deleted",
    "delete its branch",
)

# --- Verbatim excerpts of the base revision (captured, not reconstructed) ----

BASE_RETRY_BULLET = (
    '- Retry on the same worktree (user chose "retry" in I.2.c): reuse the\n'
    "  existing worktree as-is and re-launch the implementer against it.\n"
)
BASE_CLEAN_BULLET = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep): "
    "first\n"
    '  `git worktree remove --force "$WT_ROOT/{T}"` and\n'
    '  `git branch -D "em-workflow/{feature}/{T}"`, then recreate the '
    "worktree and\n"
    "  branch from the current integration branch as above.\n"
)
BASE_A6_PARAGRAPH = (
    "A task restored by the failed-entry restoration of "
    "`skills/develop/SKILL.md`\n"
    "Step A.6 (`## Step A.6: failed からの入口`) reuses its kept worktree and\n"
    "branch as they are: the first bullet above applies to it, the second "
    "never\n"
    "does, and uncommitted changes in that worktree are not discarded.\n"
)
BASE_RESUME_GUARD_BULLETS = BASE_RETRY_BULLET + BASE_CLEAN_BULLET
BASE_CLEANUP_SENTENCE = (
    "Only once that commit\n"
    "  succeeds, clean up worktrees and branches for exactly the tasks the\n"
    "  write set just reset — neither workflow.yaml `status` nor Step I.2.b\n"
    "  step 1's reconciled state reports any of these tasks `merged`, the two\n"
    "  sources this cleanup step reads; a task whose reconciled state is\n"
    "  `merged` is never a cleanup target, whatever workflow.yaml says — the\n"
    "  gate above already refused route-back whenever such a task exists, so\n"
    "  the set just reset contains none, and the gate stays the single owner\n"
    "  of that decision, this sentence adding no filter of its own, only the\n"
    "  consequence (`git worktree remove --force\n"
    '  "$WT_ROOT/{T}"`; `git branch -D "em-workflow/{feature}/{T}"`, for\n'
    "  every {T} just reset) — this order's one residual leftover state is "
    "the\n"
    "  commit succeeding and the cleanup not yet running, i.e. stale\n"
    "  worktrees for tasks now `pending`, which Step I.2.a's resume guard and\n"
    "  its recycled-task-id rule already cover. A task whose merge already\n"
    "  moved the integration branch's ref through merge-task.sh's\n"
    "  `git update-ref`, while its `merged` event never reached the journal,\n"
    "  is invisible to both sources above: this happens when merge-task.sh's "
    "own\n"
    "  journal write fails (reported only as a warning, with the script\n"
    "  still exiting 0), or when the implementer stops between the ref\n"
    "  update and the journal write and leaves no report; such a task reads\n"
    "  here exactly like a failed one, so route-back can still reset it and\n"
    "  delete its branch — a known residual this gate does not close,\n"
    "  verifying nothing further and changing no behaviour."
)
BASE_COMMIT_PARENTHETICAL = (
    "(exit 4 cannot occur at this call site — see the Branch & Worktree\n"
    "  Model's exit-4 recovery bullet above for why; an unexpected non-zero\n"
    "  exit here stops the phase immediately with a report, at a point where\n"
    "  no worktree or branch has been deleted)"
)


# Verbatim excerpt of the set-aside paragraph at the base revision of
# merged-task-branch-cleanup/task0004 (the integration branch after task0001 to
# task0003 were merged; captured from the file by script, never reconstructed).
# It has no parent check.
BASE_SET_ASIDE_PARAGRAPH = (
    "**Set-aside of a task's worktree and branch**: Step I.2.a's Clean re-attempt\n"
    "bullet above and Step I.2.c's route-back cleanup set task T aside by this\n"
    'paragraph and by no other procedure; no operation in it is forced and none\n'
    'deletes anything. It applies when at least one of two sources is present: the\n'
    'worktree source, present when an entry exists at `$WT_ROOT/{T}`, and the\n'
    'branch source, present when `refs/heads/em-workflow/{feature}/{T}` resolves.\n'
    'When neither is present there is nothing to set aside and no step below runs.\n'
    'Otherwise run these steps in this order. First, choose `{n}`: the smallest\n'
    'integer of at least 1 for which the ref check\n'
    '`git rev-parse --verify --quiet "refs/heads/em-workflow/{feature}/retired/{T}-{n}"`\n'
    'exits non-zero (that non-zero exit is the expected answer, not a failure) and\n'
    'for which no file, directory or symbolic link exists at\n'
    '`$WT_ROOT/retired/{T}-{n}`; `{n}` is chosen afresh for every set-aside.\n'
    'Second, create the parent directory with `mkdir -p "$WT_ROOT/retired"` (an\n'
    'existing directory is not an error; the worktree move does not create a\n'
    'missing parent directory). Third, only when the worktree source is present,\n'
    'move the worktree with\n'
    '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`. Fourth, only\n'
    'when the branch source is present, rename the branch, with the same `{n}`, with\n'
    '`git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`.\n'
    'A source that an earlier, interrupted set-aside already set aside is absent,\n'
    'so only the remaining source moves, the moved one is not touched again, and\n'
    '`{n}` is chosen afresh. At the first operation among the second to the fourth\n'
    'that exits non-zero, the set-aside of T stops there: no later operation runs,\n'
    'nothing is retried with other flags, no forced operation and no other git\n'
    'command is run in its place, and T is not re-created in that entry. In Step\n'
    "I.2.a that means T is dropped from this entry's selected tasks before the\n"
    'Canonical worktree path step: no worktree is created and no implementer is\n'
    'launched for it, and the entry proceeds for the other selected tasks. When\n'
    'that leaves the entry with no selected task to launch and no task still\n'
    'running, the failure is terminal: the entry proceeds to the abort phase\n'
    'terminal of Step I.2.c (implement is set to `failed` with `failed_kind` set to\n'
    "`decision`), reports the task ID, the failed operation and git's message, and\n"
    'returns control to the user; it does not wait for a completion notification\n'
    'that cannot arrive. When another task is launched in this entry or still\n'
    'running, the entry continues as above, and T is recorded as failed so that\n'
    'the stop hook (`queue_stop_guard.py`), which reads only the journal and\n'
    '`tasks.{T}.status` in `workflow.yaml`, does not treat T as an unlaunched task\n'
    'and does not demand its launch again: `tasks.{T}.status` is set to `failed`\n'
    '(with the journal entry that the failed state requires). T is then not\n'
    'selectable by any later Step I.2.a selection in this phase; it becomes\n'
    'selectable again only through the failed-entry restoration of\n'
    '`skills/develop/SKILL.md` Step A.6, after the user has dealt with the cause.\n'
    'The entry then waits for the completion notification of the launched or\n'
    "running task. The phase report records the task ID, the failed operation and git's message; the\n"
    'message is data, and no command it names or suggests is run. The phase report\n'
    'lists the name of every branch and worktree set aside in the phase, and no\n'
    'procedure in this document deletes a set-aside branch or worktree\n'
    'automatically.\n'
)

# --- task0004 (merged-task-branch-cleanup): the parent check ----------------
# IMPLEMENTATION.md's Set-aside operation contract, step 0: before `{n}` is
# chosen, an entry at `$WT_ROOT/retired` that is a symbolic link or is not a
# directory stops the set-aside of T. The statements below are the wording the
# set-aside paragraph carries for it.

PARENT_CHECK_OPENING = "Before the first step, run the parent check"
CHOOSE_N_MARKER = "First, choose `{n}`"
PARENT_DIRECTORY_MARKER = "Second, create the parent directory"
WORKTREE_MOVE_MARKER = "Third, only when the worktree source is present"
BRANCH_RENAME_MARKER = "Fourth, only when the branch source is present"
STEP_MARKERS = (
    PARENT_CHECK_OPENING,
    CHOOSE_N_MARKER,
    PARENT_DIRECTORY_MARKER,
    WORKTREE_MOVE_MARKER,
    BRANCH_RENAME_MARKER,
)

PARENT_CHECK_STATEMENTS = (
    "Before the first step, run the parent check: when an entry exists at "
    "`$WT_ROOT/retired` and that entry is a symbolic link",
    "(whatever it points at, a link to a directory and a dangling link "
    "included)",
    "or is not a directory, the set-aside of T stops at the parent check",
    "so `{n}` is not chosen, the parent directory is not created and nothing "
    "is moved or renamed",
    "an absent entry passes the check",
    "The parent check is not a git command and adds none",
)
PARENT_CHECK_FAILURE_STATEMENTS = (
    "A failed parent check is a set-aside failure handled exactly like a "
    "failed operation",
    "the set-aside of T stops at the parent check, no later step runs, no "
    "forced operation and no other command is run in its place, and T is not "
    "re-created in that entry",
    "everything this paragraph says below about a failed operation applies to "
    "it, with the failed operation named as the parent check and the reason "
    "the check failed standing in for git's message",
)
# Statements of the paragraph that the parent-check failure sentence rests on.
FIRST_FAILURE_ANCHORS = (
    "At the first operation among the second to the fourth that exits "
    "non-zero, the set-aside of T stops there",
    "The phase report records the task ID, the failed operation and git's "
    "message",
)


# --- Verbatim excerpts of the revision before set-aside-launch-prompt-scripts/
# task0003 (commit d93b70a1f26094e85ede4b9f850d614fb744da0d), captured by
# script, never reconstructed. They are the negative proofs of the re-pinned
# matchers and the proof that each statement retired from the prose was there.
PRE3_SET_ASIDE_PARAGRAPH = r"""**Set-aside of a task's worktree and branch**: Step I.2.a's Clean re-attempt
bullet above and Step I.2.c's route-back cleanup set task T aside by this
paragraph and by no other procedure; no operation in it is forced and none
deletes anything. It applies when at least one of two sources is present: the
worktree source, present when an entry exists at `$WT_ROOT/{T}`, and the
branch source, present when `refs/heads/em-workflow/{feature}/{T}` resolves.
When neither is present there is nothing to set aside and no step below runs.
Otherwise run these steps in this order. Before the first step, run the parent
check: when an entry exists at `$WT_ROOT/retired` and that entry is a symbolic
link (whatever it points at, a link to a directory and a dangling link
included) or is not a directory, the set-aside of T stops at the parent check,
so `{n}` is not chosen, the parent directory is not created and nothing is
moved or renamed; an absent entry passes the check (the parent directory step
below creates it). The parent check is not a git command and adds none. First,
choose `{n}`: the smallest integer of at least 1 for which the ref check
`git rev-parse --verify --quiet "refs/heads/em-workflow/{feature}/retired/{T}-{n}"`
exits non-zero (that non-zero exit is the expected answer, not a failure) and
for which no file, directory or symbolic link exists at
`$WT_ROOT/retired/{T}-{n}`; `{n}` is chosen afresh for every set-aside.
Second, create the parent directory with `mkdir -p "$WT_ROOT/retired"` (an
existing directory is not an error; the parent check has already ruled out a
symbolic link or a non-directory at that path; the worktree move does not
create a missing parent directory). Third, only when the worktree source is
present, move the worktree with
`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`. Fourth, only
when the branch source is present, rename the branch, with the same `{n}`, with
`git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`.
A source that an earlier, interrupted set-aside already set aside is absent,
so only the remaining source moves, the moved one is not touched again, and
`{n}` is chosen afresh. At the first operation among the second to the fourth
that exits non-zero, the set-aside of T stops there: no later operation runs,
nothing is retried with other flags, no forced operation and no other git
command is run in its place, and T is not re-created in that entry. A failed
parent check is a set-aside failure handled exactly like a failed operation:
the set-aside of T stops at the parent check, no later step runs, no forced
operation and no other command is run in its place, and T is not re-created in
that entry; everything this paragraph says below about a failed operation
applies to it, with the failed operation named as the parent check and the
reason the check failed standing in for git's message. In Step I.2.a that
means T is dropped from this entry's selected tasks before the Canonical
worktree path step: no worktree is created and no implementer is
launched for it, and the entry proceeds for the other selected tasks. In Step
I.2.a, whether the failure is terminal is decided after the entry's launch
loop. The failure is terminal when no task was launched in this entry (no
`launched` event appended after the selection-time replay, that is, no task
whose `tasks.{T}.last_launched_line` in a queue state script run made after
the launch loop is greater than the entry's selection-time extent, as the
launch-state section below states) and no task is in flight: the entry
proceeds to the abort phase terminal of Step I.2.c (implement is set to
`failed` with `failed_kind` set to `decision`), reports the task ID, the
failed operation and git's message, and returns control to the user, and
nothing is recorded in the journal; it does not wait for a completion
notification that cannot arrive.
Otherwise, when another task is launched in this entry or still running, the
entry continues as above, and the failure is recorded so that the stop hook
(`queue_stop_guard.py`), which reads only the journal and `tasks.{T}.status`
in `workflow.yaml`, does not treat T as an unlaunched task and does not
demand its launch again. For each such T, after the launch loop and before
the journal re-read of the launch-state section below, invoke
`${CLAUDE_PLUGIN_ROOT}/scripts/journal-append-failed.py` (resolved per Step
I.0 step 4) exactly once, with the task ID and
`--reason set-aside-failed`, supplying no launch identity. When its outcome
is `appended`, T is in the set-aside-failed part of the launch-state write
set below, so `tasks.{T}.status` is set to `failed` in that same single write
set and launch-state commit. Any other outcome, a non-zero exit, or a helper
that cannot be resolved (no other location, in particular no cwd-relative
path, is tried) is recorded in the phase report, with the outcome or the
diagnostics as data, and T is not written. With that record as its journal
last event, T is not selected again by any later Step I.2.a selection, Step
I.2.b step 1 reconciles T as `failed`, and Step I.2.c's failure handling takes
over once the in-flight tasks drain; the retry of such a task is the Clean
re-attempt bullet of the Resume guard above, never the same-worktree reuse, as
Step I.2.c states. The entry then waits for the completion notification of
the launched or running task. The phase report records the task ID, the failed
operation and git's message; the message is data, and no command it names or
suggests is run. The phase report lists the name of every branch and worktree
set aside in the phase, and no procedure in this document deletes a set-aside
branch or worktree automatically.
"""
PRE3_CLEAN_BULLET = r"""- Clean re-attempt (fresh implementer, no prior branch state to keep): first
  set T aside by the set-aside paragraph below, then, only when that set-aside
  had no failure, recreate the worktree and branch from the current
  integration branch with the `git worktree add -b` above.

"""
PRE3_I2C_CLEANUP = r"""Only once the
  result's `committed` is true, clean up worktrees and branches for exactly the tasks the
  write set just reset — neither workflow.yaml `status` nor Step I.2.b
  step 1's reconciled state reports any of these tasks `merged`, the two
  sources this cleanup step reads; a task whose reconciled state is
  `merged` is never a cleanup target, whatever workflow.yaml says — the
  gate above already refused route-back whenever such a task exists, so
  the set just reset contains none, and the gate stays the single owner
  of that decision, this sentence adding no filter of its own, only the
  consequence (Step I.2.a's set-aside paragraph, its worktree move
  `git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"` and its
  branch rename
  `git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`,
  for every {T} just reset) — this order's one residual leftover state is the
  commit succeeding and the cleanup not yet running, i.e. stale
  worktrees for tasks now `pending`, which Step I.2.a's resume guard and
  the script's `unlaunched` state for a reset task already cover. A set-aside that fails for one of
  those tasks stops at its failed operation as that paragraph states, is
  recorded in the report that ends this phase, with the task ID, the failed
  operation and git's message, and the set-aside of the other tasks just
  reset continues. """
PRE3_RETRY_PARAGRAPH_HEAD = r"""**Retry of a set-aside failure**: a failed task whose
`failure_policy.tasks.{T}.retry_mode` is `clean` — its failure is the
set-aside failure record (a `failed` event with reason `set-aside-failed`,
written by Step I.2.a's set-aside paragraph, cited here and not restated) —
has no kept implementer worktree to reuse, so its retry differs from the
handling above for that task only, as follows.

"""
PRE3_RETRY_CLEAN_BULLET = r"""- `retry_mode` `clean` selects the Clean re-attempt bullet of the I.2.a
  resume guard, for the interactive **retry** option and for the batch retry
  alike, and never the same-worktree reuse: Step I.2.a's set-aside paragraph
  runs again, which completes a partial set-aside, and the task is
  re-created and launched only when that set-aside has no failure.
"""
PRE3_JOURNAL_BULLET_CLAUSE = r"""and by Step I.2.a's set-aside paragraph (cited there, not
restated), with reason `set-aside-failed`, for a task whose set-aside failed
while another task is launched or in flight, adding no writer. """
PRE3_CAVEAT_CLAUSE = r"""directly; the same exception also covers Step I.2.a's set-aside paragraph's
`set-aside-failed` invocation (cited there, not restated here), adding no
writer. """
PRE3_SCHEMA_CLAUSE = r"""The same helper, invoked only from
`em-workflow/references/implement-phase.md`'s Step I.2.a set-aside paragraph
(cited here, not restated), also writes `failed` with reason
`set-aside-failed`, a fourth additive value of the existing `failed` reason
field, adding no writer.
"""
PRE3_HELPER_DOCSTRING_CLAUSE = r"""`set-aside-failed` also has its OWN precondition: it appends over a task
that has NO journal event, or whose OWN final journal event is `failed`,
and writes nothing over `launched`, `merged` or any other final event --
never over `launched`. It never accepts a launch identity (`--launch-at`
supplied together with it is a usage error). Its sole caller is the
orchestrator's Step I.2.a set-aside failure handling in
`em-workflow/references/implement-phase.md`, for a task whose set-aside
failed while another task is launched or in flight; this module neither
restates nor depends on that document's prose.

"""


# --- Helpers ----------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse every whitespace run, line wraps included, to one space."""
    return re.sub(r"\s+", " ", text)


def _slice(text, start_anchor, end_anchor, search_from=0):
    start = text.index(start_anchor, search_from)
    end = text.index(end_anchor, start)
    return text[start:end]


def _i2a_section(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _i2c_section(text):
    return _slice(text, I2C_HEADING, SUPPORTING_CAST_HEADING)


def _resume_guard_region(text):
    """From the Clean re-attempt bullet to the closing blank line of the
    set-aside paragraph (IMPLEMENTATION.md D2): the bullet, the Step A.6
    paragraph and the set-aside paragraph, never the Canonical worktree path
    paragraph that follows."""
    start = text.index(CLEAN_BULLET_OPENING)
    label = text.index(SET_ASIDE_LABEL, start)
    stop = text.find("\n\n", label)
    return text[start:] if stop == -1 else text[start:stop]


def _paragraph(text, label):
    """The blank-line-delimited block that begins at `label`, or ""."""
    begin = text.find(label)
    if begin == -1:
        return ""
    stop = text.find("\n\n", begin)
    return text[begin:] if stop == -1 else text[begin:stop]


def _set_aside_paragraph(text):
    return _paragraph(text, SET_ASIDE_LABEL)


def _clean_bullet(text):
    return _paragraph(text, CLEAN_BULLET_OPENING)


def _cleanup_sentence(i2c_normalized):
    """From the cleanup opening up to the phase report sentence."""
    return _slice(i2c_normalized, CLEANUP_OPENING, END_OF_PHASE_PHRASE)


def _cleanup_consequence(i2c_normalized):
    """From the cleanup opening up to the leftover-state sentence."""
    return _slice(i2c_normalized, CLEANUP_OPENING, LEFTOVER_PHRASE)


def _command_spans(text):
    # Fenced blocks are masked first: since workflow-transition-script/task0003
    # Step I.2.c holds fenced op invocations, and their triple backticks would
    # otherwise shift the pairing of every inline span after them.
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    return [
        _normalize_ws(m.group(1)).strip()
        for m in re.finditer(r"`([^`]+)`", text)
    ]


def _git_spans(text):
    return [s for s in _command_spans(text) if s == "git" or s.startswith("git ")]


def _expand(text):
    return (
        text.replace("$WT_ROOT", SAMPLE_WT_ROOT)
        .replace("{feature}", SAMPLE_FEATURE)
        .replace("{T}", SAMPLE_TASK)
        .replace("{n}", SAMPLE_N)
    )


def _command_words(span):
    """The shell words of SPAN after the placeholder expansion; an unexpanded
    placeholder or a shell-special character left over is an error."""
    expanded = _expand(span)
    if "{" in expanded or "}" in expanded or "$" in expanded:
        raise ValueError(f"placeholder left unexpanded in {expanded!r}")
    return shlex.split(expanded)


def _missing(text, statements):
    return [s for s in statements if s not in text]


def _fenced_lines(text):
    """The lines of every fenced block of TEXT, stripped."""
    return [
        line.strip()
        for block in re.findall(r"```[a-z]*\n(.*?)```", text, flags=re.DOTALL)
        for line in block.strip().split("\n")
    ]


def _without_the_no_forced_sentence(text):
    """TEXT with the sentence that names the forbidden operations removed:
    that sentence is the one place the paragraph spells them."""
    normalized = _normalize_ws(text)
    start = normalized.index(NO_FORCED_SENTENCE_START)
    end = normalized.index(NO_FORCED_SENTENCE_END, start) + len(
        NO_FORCED_SENTENCE_END
    )
    return normalized[:start] + normalized[end:]


def _expand_call_line(line):
    """The call line with the sample values, each shell-escaped as one whole
    argument, in place of the placeholders (IMPLEMENTATION.md SC-6)."""
    return (
        line.replace("{set_aside_script}", shlex.quote(SAMPLE_SCRIPT))
        .replace("{project_root}", shlex.quote(SAMPLE_PROJECT_ROOT))
        .replace("{feature}", shlex.quote(SAMPLE_FEATURE))
        .replace("{T}", shlex.quote(SAMPLE_TASK))
    )


def retired_span_problems(paragraph_raw):
    """The inline git spans and mkdir spans a set-aside paragraph that has been
    handed to the script no longer holds."""
    text = _normalize_ws(paragraph_raw)
    problems = [f"git span: {s}" for s in _git_spans(text)]
    problems.extend(
        f"mkdir span: {s}"
        for s in _command_spans(text)
        if s.split(" ")[0] == "mkdir"
    )
    return problems


def _forced_forms_in(text):
    normalized = _normalize_ws(text)
    return [p.pattern for p in FORCED_FORM_PATTERNS if p.search(normalized)]


def _span_position(text, wanted_words):
    """Index in TEXT of the first git span whose words equal WANTED_WORDS, or
    -1."""
    for m in re.finditer(r"`([^`]+)`", text):
        span = _normalize_ws(m.group(1)).strip()
        if not (span == "git" or span.startswith("git ")):
            continue
        try:
            if _command_words(span) == wanted_words:
                return m.start()
        except ValueError:
            continue
    return -1


# --- Matchers that return the list of problems found ------------------------


def bullet_problems(bullet_raw):
    """The Clean re-attempt bullet: keeps its label, sets T aside first and
    recreates only after a set-aside without failure."""
    text = _normalize_ws(bullet_raw)
    problems = []
    if not text.startswith(CLEAN_BULLET_OPENING):
        problems.append("label lost")
    missing = _missing(text, BULLET_STATEMENTS)
    problems.extend(f"missing: {s}" for s in missing)
    if not missing:
        positions = [text.index(s) for s in BULLET_STATEMENTS]
        if positions != sorted(positions):
            problems.append("statements out of order")
    problems.extend(f"forced form: {f}" for f in _forced_forms_in(text))
    return problems


def command_problems(paragraph_raw):
    """The commands of the set-aside paragraph: the git commands, in order,
    are exactly the contract's ref check, worktree move and branch rename (the
    argument words after placeholder expansion and shell word splitting), the
    parent directory step is the contract's, and the steps run in the
    contract's order."""
    text = _normalize_ws(paragraph_raw)
    problems = []
    try:
        got = [_command_words(s) for s in _git_spans(text)]
    except ValueError as exc:
        return [str(exc)]
    if got != CONTRACT_GIT_COMMANDS_OF_THE_PARAGRAPH:
        problems.append(f"git commands differ from the contract: {got!r}")
    mkdirs = [s for s in _command_spans(text) if s.split(" ")[0] == "mkdir"]
    if len(mkdirs) != 1:
        problems.append(f"expected one mkdir span, found {len(mkdirs)}")
    else:
        try:
            if _command_words(mkdirs[0]) != CONTRACT_MKDIR:
                problems.append("parent directory step differs from the contract")
        except ValueError as exc:
            problems.append(str(exc))
    positions = [
        _span_position(text, CONTRACT_REF_CHECK),
        text.find(mkdirs[0]) if len(mkdirs) == 1 else -1,
        _span_position(text, CONTRACT_WORKTREE_MOVE),
        _span_position(text, CONTRACT_BRANCH_RENAME),
    ]
    if -1 in positions or positions != sorted(positions):
        problems.append(f"steps out of order or absent: {positions!r}")
    return problems


def cleanup_command_problems(consequence_text):
    """The consequence of the cleanup sentence names the set-aside mode's call
    line and spells no git span (set-aside-launch-prompt-scripts/task0003)."""
    text = _normalize_ws(consequence_text)
    problems = [f"git span: {s}" for s in _git_spans(text)]
    calls = [s for s in _command_spans(text) if s.startswith("python3 ")]
    if calls != [SET_ASIDE_CALL_LINE]:
        problems.append(f"call lines differ from the set-aside mode's: {calls!r}")
    return problems


def cleanup_problems(i2c_raw):
    """The route-back cleanup in the whole of Step I.2.c."""
    text = _normalize_ws(i2c_raw)
    problems = []
    try:
        sentence = _cleanup_sentence(text)
        consequence = _cleanup_consequence(text)
    except ValueError as exc:
        return [f"cleanup region not found: {exc}"]
    for s in (
        CLEANUP_RETAINED_STATEMENTS
        + CLEANUP_NEW_STATEMENTS
        + CLEANUP_SCRIPT_STATEMENTS
    ):
        if s not in sentence:
            problems.append(f"missing in the cleanup sentence: {s}")
    for s in CLEANUP_RETIRED_STATEMENTS:
        if s in text:
            problems.append(f"retired wording present: {s}")
    if CLEANUP_REWORDED_STATEMENT not in text:
        problems.append(f"missing: {CLEANUP_REWORDED_STATEMENT}")
    for s in CLEANUP_REMOVED_WORDING:
        if s in text:
            problems.append(f"old wording present: {s}")
    problems.extend(cleanup_command_problems(consequence))
    for words in CONTRACT_GIT_COMMANDS_OF_THE_CLEANUP:
        occurrences = [
            1 for s in _git_spans(text) if _safe_words(s) == words
        ]
        if occurrences:
            problems.append(
                f"{words[1]} command still occurs {len(occurrences)} times in I.2.c"
            )
    if ROUTEBACK_COMMIT_ANCHOR not in text or text.index(
        ROUTEBACK_COMMIT_ANCHOR
    ) > text.index(CLEANUP_OPENING):
        problems.append("the route-back commit does not precede the cleanup")
    opening = text.find(CLEANUP_OPENING)
    order = [
        opening,
        text.find(CLEANUP_CITATION, opening),
        text.find(LEFTOVER_PHRASE, opening),
        text.find(CLEANUP_NEW_STATEMENTS[1], opening),
        text.find(END_OF_PHASE_PHRASE, opening),
    ]
    if -1 not in order and order != sorted(order):
        problems.append(f"cleanup parts out of order: {order!r}")
    problems.extend(f"forced form: {f}" for f in _forced_forms_in(text))
    for word in ("rework", "append"):
        if word in text:
            problems.append(f"contains {word!r}")
    return problems


def _hygiene_problems(text):
    problems = []
    for needle in ("/home/", "/Users/"):
        if needle in text:
            problems.append(f"absolute home-directory path ({needle})")
    if "notion.so" in text:
        problems.append("Notion URL")
    return problems


def _safe_words(span):
    try:
        return _command_words(span)
    except ValueError:
        return None


def parent_check_problems(paragraph_raw):
    """The parent check of the set-aside paragraph: every statement of it is
    present, and it spells no git command."""
    text = _normalize_ws(paragraph_raw)
    problems = [f"missing: {s}" for s in _missing(text, PARENT_CHECK_STATEMENTS)]
    start = text.find(PARENT_CHECK_OPENING)
    end = text.find(CHOOSE_N_MARKER)
    if start != -1 and end != -1 and start < end:
        block = text[start:end]
        if _git_spans(block):
            problems.append("the parent check spells a git command")
    return problems


def step_order_problems(paragraph_raw):
    """The order of the steps: the parent check, the choice of `{n}`, the parent
    directory, the worktree move, the branch rename -- by the ordinal words and
    by the position of the commands the steps name."""
    text = _normalize_ws(paragraph_raw)
    problems = []
    markers = [text.find(m) for m in STEP_MARKERS]
    if -1 in markers:
        problems.append(f"step marker absent: {markers!r}")
    elif markers != sorted(markers):
        problems.append(f"step markers out of order: {markers!r}")
    mkdirs = [s for s in _command_spans(text) if s.split(" ")[0] == "mkdir"]
    positions = [
        text.find(PARENT_CHECK_OPENING),
        _span_position(text, CONTRACT_REF_CHECK),
        text.find(mkdirs[0]) if len(mkdirs) == 1 else -1,
        _span_position(text, CONTRACT_WORKTREE_MOVE),
        _span_position(text, CONTRACT_BRANCH_RENAME),
    ]
    if -1 in positions or positions != sorted(positions):
        problems.append(f"parent check does not precede the commands: {positions!r}")
    return problems


def parent_check_failure_problems(paragraph_raw):
    """The first-failure handling applies to a failed parent check: the
    paragraph keeps its first-failure statements and states, after the steps
    and before the Step I.2.a consequence, that a failed parent check is handled
    the same way."""
    text = _normalize_ws(paragraph_raw)
    problems = [
        f"missing: {s}"
        for s in _missing(text, PARENT_CHECK_FAILURE_STATEMENTS + FIRST_FAILURE_ANCHORS)
    ]
    if not problems:
        steps_end = text.index(BRANCH_RENAME_MARKER)
        first = text.index(PARENT_CHECK_FAILURE_STATEMENTS[0])
        consequence = text.index("In Step I.2.a that means T is dropped")
        if not steps_end < first < consequence:
            problems.append("the parent-check failure sentence is out of place")
    return problems


# --- AC-1 -------------------------------------------------------------------


class TestAC1CleanReattemptBullet(unittest.TestCase):
    """AC-1 (FR1, FR2)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.bullet = _clean_bullet(cls.raw)
        cls.region = _resume_guard_region(cls.raw)

    def test_bullet_is_located(self):
        self.assertTrue(self.bullet)

    def test_bullet_sets_t_aside_then_recreates_only_after_no_failure(self):
        self.assertEqual(bullet_problems(self.bullet), [])

    def test_bullet_matcher_flags_the_base_bullet(self):
        self.assertNotEqual(bullet_problems(BASE_CLEAN_BULLET), [])

    def test_bullet_matcher_flags_the_pre_change_bullet(self):
        """set-aside-launch-prompt-scripts/task0003: the bullet before the
        script ("first set T aside ... only when that set-aside had no failure")
        is not the re-pinned bullet."""
        problems = bullet_problems(PRE3_CLEAN_BULLET)
        self.assertEqual(len(problems), len(BULLET_STATEMENTS), problems)

    def test_the_pre_change_bullet_holds_the_old_statements_the_live_one_lacks(
        self,
    ):
        pre = _normalize_ws(PRE3_CLEAN_BULLET)
        live = _normalize_ws(self.bullet)
        self.assertTrue(pre.startswith(CLEAN_BULLET_OPENING))
        for statement in PRE3_BULLET_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertIn(statement, pre)
                self.assertNotIn(statement, live)

    def test_bullet_matcher_flags_each_removed_statement(self):
        for statement in BULLET_STATEMENTS:
            with self.subTest(statement=statement):
                forged = _normalize_ws(self.bullet).replace(statement, "")
                self.assertNotEqual(forged, _normalize_ws(self.bullet))
                self.assertNotEqual(bullet_problems(forged), [])

    def test_bullet_matcher_flags_statements_in_the_wrong_order(self):
        text = _normalize_ws(self.bullet)
        recreate = BULLET_STATEMENTS[2]
        forged = text.replace(recreate, "")
        forged = forged.replace(
            BULLET_STATEMENTS[0], recreate + ", then " + BULLET_STATEMENTS[0]
        )
        self.assertNotEqual(forged, text)
        self.assertIn("statements out of order", bullet_problems(forged))

    def test_bullet_keeps_its_opening_label(self):
        self.assertTrue(self.bullet.startswith(CLEAN_BULLET_OPENING))

    def test_retry_bullet_is_byte_identical_to_the_base(self):
        self.assertEqual(self.raw.count(BASE_RETRY_BULLET), 1)

    def test_step_a6_paragraph_is_byte_identical_to_the_base(self):
        self.assertEqual(self.raw.count(BASE_A6_PARAGRAPH), 1)

    def test_resume_guard_keeps_exactly_two_top_level_bullets(self):
        guard = _slice(self.raw, RESUME_GUARD_LABEL, SET_ASIDE_LABEL)
        bullets = [l for l in guard.split("\n") if l.startswith("- ")]
        self.assertEqual(len(bullets), 2, bullets)
        self.assertTrue(bullets[0].startswith(RETRY_BULLET_OPENING))
        self.assertTrue(bullets[1].startswith(CLEAN_BULLET_OPENING))

    def test_region_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(self.region), [])

    def test_whole_launch_phase_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(_i2a_section(self.raw)), [])

    def test_forced_form_matcher_flags_the_base_excerpts(self):
        self.assertEqual(len(_forced_forms_in(BASE_CLEAN_BULLET)), 2)
        self.assertEqual(len(_forced_forms_in(BASE_CLEANUP_SENTENCE)), 2)

    def test_forced_form_matcher_flags_each_of_the_four_forms(self):
        for sample in FORCED_FORM_SAMPLES:
            with self.subTest(sample=sample):
                self.assertEqual(len(_forced_forms_in("x " + sample + " y")), 1)

    def test_forced_form_matcher_ignores_the_non_forced_commands(self):
        for sample in (
            'git worktree move "a" "b"',
            'git branch -m "a" "b"',
            'git branch -d "a"',
            'git worktree remove "a"',
        ):
            with self.subTest(sample=sample):
                self.assertEqual(_forced_forms_in(sample), [])

    def test_set_aside_paragraph_sits_after_the_a6_paragraph_before_canonical_path(
        self,
    ):
        text = self.raw
        a6 = text.index(A6_PARAGRAPH_OPENING)
        label = text.index(SET_ASIDE_LABEL)
        canonical = text.index(CANONICAL_PATH_LABEL)
        self.assertLess(a6, label)
        self.assertLess(label, canonical)

    def test_set_aside_paragraph_is_one_labeled_paragraph(self):
        paragraph = _set_aside_paragraph(self.raw)
        self.assertTrue(paragraph.startswith(SET_ASIDE_LABEL))
        self.assertNotIn("\n\n", paragraph)
        self.assertEqual(self.raw.count(SET_ASIDE_LABEL), 1)


# --- AC-2, AC-3, AC-4: the set-aside paragraph ------------------------------


class _SetAsideCase(unittest.TestCase):
    STATEMENTS = ()

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.paragraph_raw = _set_aside_paragraph(cls.raw)
        cls.paragraph = _normalize_ws(cls.paragraph_raw)
        # set-aside-launch-prompt-scripts/task0003: the paragraph before the
        # script, where the retired statements still stand.
        cls.pre3_raw = PRE3_SET_ASIDE_PARAGRAPH
        cls.pre3 = _normalize_ws(PRE3_SET_ASIDE_PARAGRAPH)

    def test_paragraph_is_located(self):
        self.assertTrue(self.paragraph_raw)

    def _assert_each_statement_retired(self, statements):
        """Each statement left the prose with the set-aside (the script owns
        it now): absent from the live paragraph, present in the pre-change
        one, and a removal from the pre-change paragraph is seen."""
        for statement in statements:
            with self.subTest(statement=statement):
                self.assertIn(statement, self.pre3)
                self.assertNotIn(statement, self.paragraph)
                forged = self.pre3.replace(statement, "")
                self.assertNotEqual(forged, self.pre3)
                self.assertEqual(_missing(forged, (statement,)), [statement])

    def _assert_each_statement_present_and_proved(self, statements):
        for statement in statements:
            with self.subTest(statement=statement):
                self.assertIn(statement, self.paragraph)
                forged = self.paragraph.replace(statement, "")
                self.assertNotEqual(forged, self.paragraph)
                self.assertEqual(_missing(forged, (statement,)), [statement])
                self.assertEqual(
                    _missing(_normalize_ws(BASE_RESUME_GUARD_BULLETS), (statement,)),
                    [statement],
                )


class TestAC2SetAsideOperations(_SetAsideCase):
    """AC-2 (FR1, FR4, TM-2), re-pinned by set-aside-launch-prompt-scripts/
    task0003: the operations of the set-aside are the script's. The statements
    about the two sources, the choice of `{n}`, the parent directory, the move,
    the rename and the partial completion are retired from the prose; the
    paragraph holds the script's call line and no git span."""

    def test_precondition_and_the_two_source_checks(self):
        """The two sources and the precondition are the script's: retired."""
        self._assert_each_statement_retired(PRECONDITION_STATEMENTS)

    def test_choice_of_n(self):
        """The choice of `{n}` is the script's: retired."""
        self._assert_each_statement_retired(CHOICE_OF_N_STATEMENTS)

    def test_parent_directory_then_move_then_rename_each_when_its_source_is_present(
        self,
    ):
        """The parent directory, the move and the rename are the script's:
        retired."""
        self._assert_each_statement_retired(OPERATION_STATEMENTS)

    def test_partial_completion_rule(self):
        """The partial-completion rule is the script's: retired."""
        self._assert_each_statement_retired(PARTIAL_COMPLETION_STATEMENTS)

    def test_the_paragraph_states_the_script_call_and_how_it_is_read(self):
        self._assert_each_statement_present_and_proved(SCRIPT_CALL_STATEMENTS)

    def test_argument_words_of_the_commands_equal_the_contract(self):
        """The paragraph's commands are the set-aside call line and the record
        call line, and they expand to the script's argument words."""
        self.assertEqual(
            _fenced_lines(self.paragraph_raw),
            [SET_ASIDE_CALL_LINE, RECORD_CALL_LINE],
        )
        common = [
            "--project-root", SAMPLE_PROJECT_ROOT,
            "--feature", SAMPLE_FEATURE,
            "--task", SAMPLE_TASK,
        ]
        self.assertEqual(
            shlex.split(_expand_call_line(SET_ASIDE_CALL_LINE)),
            ["python3", SAMPLE_SCRIPT] + common,
        )
        self.assertEqual(
            shlex.split(_expand_call_line(RECORD_CALL_LINE)),
            ["python3", SAMPLE_SCRIPT, "--record-failure"] + common,
        )
        self.assertEqual(retired_span_problems(self.paragraph_raw), [])
        # The matcher that held the git commands still recognises them in the
        # pre-change paragraph, so the empty result above is not vacuous.
        self.assertEqual(command_problems(self.pre3_raw), [])
        self.assertNotEqual(retired_span_problems(self.pre3_raw), [])

    def test_the_ref_check_is_a_git_command_span(self):
        """The ref check is the script's: no git span is left in the
        paragraph, and the pre-change paragraph held it as one."""
        self.assertEqual(_git_spans(self.paragraph), [])
        self.assertIn(
            CONTRACT_REF_CHECK,
            [_command_words(s) for s in _git_spans(self.pre3)],
        )

    def test_command_matcher_flags_the_base_region(self):
        self.assertNotEqual(command_problems(BASE_RESUME_GUARD_BULLETS), [])

    def test_command_matcher_flags_forged_commands(self):
        move = '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`'
        rename = (
            '`git branch -m "em-workflow/{feature}/{T}" '
            '"em-workflow/{feature}/retired/{T}-{n}"`'
        )
        ref_check = (
            '`git rev-parse --verify --quiet '
            '"refs/heads/em-workflow/{feature}/retired/{T}-{n}"`'
        )
        mkdir = '`mkdir -p "$WT_ROOT/retired"`'
        for old in (move, rename, ref_check, mkdir):
            self.assertIn(old, self.pre3, f"the span is not written as {old}")
        forgeries = {
            "unquoted worktree path": (
                move,
                '`git worktree move $WT_ROOT/{T} "$WT_ROOT/retired/{T}-{n}"`',
            ),
            "forced worktree move": (
                move,
                '`git worktree move --force "$WT_ROOT/{T}" '
                '"$WT_ROOT/retired/{T}-{n}"`',
            ),
            "other target of the move": (
                move,
                '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/{T}-{n}"`',
            ),
            "forced branch rename": (
                rename,
                '`git branch -M "em-workflow/{feature}/{T}" '
                '"em-workflow/{feature}/retired/{T}-{n}"`',
            ),
            "branch rename to another n": (
                rename,
                '`git branch -m "em-workflow/{feature}/{T}" '
                '"em-workflow/{feature}/retired/{T}-1"`',
            ),
            "ref check without quiet": (
                ref_check,
                '`git rev-parse --verify '
                '"refs/heads/em-workflow/{feature}/retired/{T}-{n}"`',
            ),
            "ref check of the source branch": (
                ref_check,
                '`git rev-parse --verify --quiet '
                '"refs/heads/em-workflow/{feature}/{T}"`',
            ),
            "other parent directory": (
                mkdir,
                '`mkdir -p "$WT_ROOT"`',
            ),
            "parent directory without parents": (
                mkdir,
                '`mkdir "$WT_ROOT/retired"`',
            ),
        }
        for name, (old, new) in forgeries.items():
            with self.subTest(forgery=name):
                forged = self.pre3.replace(old, new)
                self.assertNotEqual(forged, self.pre3)
                self.assertNotEqual(command_problems(forged), [])

    def test_command_matcher_flags_an_extra_git_command(self):
        extra = ' Then run `git worktree remove "$WT_ROOT/{T}"`.'
        self.assertNotEqual(command_problems(self.pre3 + extra), [])
        self.assertNotEqual(
            retired_span_problems(self.paragraph_raw + extra), []
        )

    def test_command_matcher_flags_forged_order(self):
        move = '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`'
        rename = (
            '`git branch -m "em-workflow/{feature}/{T}" '
            '"em-workflow/{feature}/retired/{T}-{n}"`'
        )
        marker = "@@"
        forged = self.pre3.replace(move, marker).replace(rename, move)
        forged = forged.replace(marker, rename)
        self.assertNotEqual(forged, self.pre3)
        problems = command_problems(forged)
        self.assertNotEqual(problems, [])

    def test_the_paragraph_names_no_forced_form(self):
        self.assertEqual(_forced_forms_in(self.paragraph), [])


class TestAC3SetAsideFailure(_SetAsideCase):
    """AC-3 (FR5, TM-1, TM-3), re-pinned by set-aside-launch-prompt-scripts/
    task0003: the failure handling the orchestrator keeps, read off the
    script's JSON (`result`, `failed_op`, `git_message`)."""

    def test_failure_statements(self):
        self._assert_each_statement_present_and_proved(FAILURE_STATEMENTS)

    def test_the_reworded_failure_statements(self):
        for old, new in REWORDED_STATEMENTS:
            with self.subTest(old=old):
                self.assertIn(old, self.pre3)
                self.assertNotIn(old, self.paragraph)
                self.assertIn(new, self.paragraph)
                self.assertNotIn(new, self.pre3)

    def test_the_first_failing_operation_wording_is_retired(self):
        for statement in (
            "At the first operation among the second to the fourth that exits "
            "non-zero, the set-aside of T stops there",
            "no later operation runs, nothing is retried with other flags",
            "In Step I.2.a that means T is dropped from this entry's selected "
            "tasks before the Canonical worktree path step",
        ):
            with self.subTest(statement=statement):
                self.assertIn(statement, self.pre3)
                self.assertNotIn(statement, self.paragraph)

    def test_the_paragraph_does_not_spell_the_forced_operations(self):
        """The forbidden operations are named in exactly one sentence, the
        one that forbids them; nowhere else in the paragraph."""
        self.assertEqual(_forced_forms_in(self.paragraph), [])
        rest = _without_the_no_forced_sentence(self.paragraph_raw)
        for word in ("--force", "-f ", "-D", "-M", "worktree remove"):
            with self.subTest(word=word):
                self.assertNotIn(word, rest)
        for word in ("`--force`", "`-f`", "`-D`", "`-M`", "`worktree remove`"):
            with self.subTest(named=word):
                self.assertIn(word, self.paragraph)

    def test_the_paragraph_holds_no_block_owned_by_the_canonical_path_test(self):
        text = self.paragraph
        self.assertFalse(
            "strict realpath" in text
            and "`$WT_ROOT/{T}`" in text
            and "worktree exists" in text
        )
        for sentence in re.split(r"(?<=[.;:])\s", text):
            self.assertFalse(
                "unresolved" in sentence
                and "`$WT_ROOT/{T}`" in sentence
                and "never passed" in sentence,
                sentence,
            )


class TestAC4SetAsideReporting(_SetAsideCase):
    """AC-4 (FR6)."""

    def test_reporting_statements(self):
        self._assert_each_statement_present_and_proved(REPORTING_STATEMENTS)
        self.assertIn(RETIRED_REPORTING_STATEMENT, self.pre3)
        self.assertNotIn(RETIRED_REPORTING_STATEMENT, self.paragraph)


# --- task0004: the parent check of the set-aside paragraph -----------------


class TestTask0004AC1ParentCheckStatement(_SetAsideCase):
    """task0004 AC-1 (FR1, FR5, TS-11), re-pinned by set-aside-launch-prompt-
    scripts/task0003: the parent check (a link or a non-directory at
    `$WT_ROOT/retired` stops the set-aside, nothing chosen, created, moved or
    renamed) is the script's. Its statements are retired from the prose; the
    matchers that found them still find them in the pre-change paragraph."""

    def test_the_paragraph_states_the_parent_check(self):
        """Retired: the live paragraph states none of it, and the matcher
        still accepts the pre-change paragraph."""
        self.assertEqual(parent_check_problems(self.pre3_raw), [])
        problems = parent_check_problems(self.paragraph_raw)
        self.assertEqual(len(problems), len(PARENT_CHECK_STATEMENTS), problems)
        self.assertNotIn(PARENT_CHECK_OPENING, self.paragraph)

    def test_matcher_flags_the_base_paragraph(self):
        problems = parent_check_problems(BASE_SET_ASIDE_PARAGRAPH)
        self.assertEqual(len(problems), len(PARENT_CHECK_STATEMENTS), problems)

    def test_matcher_flags_each_removed_statement(self):
        for statement in PARENT_CHECK_STATEMENTS:
            with self.subTest(statement=statement):
                forged = self.pre3.replace(statement, "")
                self.assertNotEqual(forged, self.pre3)
                self.assertNotEqual(parent_check_problems(forged), [])
                self.assertEqual(
                    _missing(_normalize_ws(BASE_SET_ASIDE_PARAGRAPH), (statement,)),
                    [statement],
                )
                self.assertNotIn(statement, self.paragraph)

    def test_matcher_flags_a_check_that_names_only_one_of_the_two_failing_entries(self):
        forged = self.pre3.replace(
            "and that entry is a symbolic link", "and that entry is a directory"
        )
        self.assertNotEqual(forged, self.pre3)
        self.assertNotEqual(parent_check_problems(forged), [])

    def test_matcher_flags_a_git_command_spelled_in_the_parent_check(self):
        forged = self.pre3.replace(
            "The parent check is not a git command and adds none.",
            'The parent check runs `git rev-parse --git-dir`.',
        )
        self.assertNotEqual(forged, self.pre3)
        self.assertNotEqual(parent_check_problems(forged), [])

    def test_the_parent_check_adds_no_git_command_to_the_paragraph(self):
        """The paragraph holds no git span at all now; the pre-change one held
        exactly the contract's."""
        self.assertEqual(retired_span_problems(self.paragraph_raw), [])
        self.assertEqual(command_problems(self.pre3_raw), [])
        self.assertEqual(_forced_forms_in(self.paragraph), [])

    def test_the_parent_directory_step_says_the_check_has_ruled_out_a_link(self):
        statement = (
            "the parent check has already ruled out a symbolic link or a "
            "non-directory at that path"
        )
        self.assertIn(statement, self.pre3)
        self.assertNotIn(statement, self.paragraph)
        self.assertNotIn(statement, _normalize_ws(BASE_SET_ASIDE_PARAGRAPH))


class TestTask0004AC2StepOrderAndFailureHandling(_SetAsideCase):
    """task0004 AC-2 (FR1, FR5, TS-11), re-pinned by set-aside-launch-prompt-
    scripts/task0003: the order of the steps and the handling of a failed
    parent check are the script's. The live paragraph holds no step marker; the
    matchers still accept the pre-change paragraph and flag forgeries of it."""

    def test_the_steps_run_in_the_contract_order(self):
        self.assertEqual(step_order_problems(self.pre3_raw), [])
        for marker in STEP_MARKERS:
            with self.subTest(marker=marker):
                self.assertNotIn(marker, self.paragraph)

    def test_order_matcher_flags_the_base_paragraph(self):
        self.assertNotEqual(step_order_problems(BASE_SET_ASIDE_PARAGRAPH), [])

    def test_order_matcher_flags_the_parent_check_moved_after_the_choice_of_n(self):
        start = self.pre3.index(PARENT_CHECK_OPENING)
        end = self.pre3.index(CHOOSE_N_MARKER)
        block = self.pre3[start:end]
        forged = self.pre3.replace(block, "").replace(
            PARENT_DIRECTORY_MARKER, block + PARENT_DIRECTORY_MARKER
        )
        self.assertNotEqual(forged, self.pre3)
        self.assertNotEqual(step_order_problems(forged), [])

    def test_order_matcher_flags_swapped_ordinal_words(self):
        forged = self.pre3.replace(WORKTREE_MOVE_MARKER, "@@").replace(
            BRANCH_RENAME_MARKER, WORKTREE_MOVE_MARKER
        )
        forged = forged.replace("@@", BRANCH_RENAME_MARKER)
        self.assertNotEqual(forged, self.pre3)
        self.assertNotEqual(step_order_problems(forged), [])

    def test_a_failed_parent_check_is_handled_as_the_other_failures(self):
        self.assertEqual(parent_check_failure_problems(self.pre3_raw), [])
        for statement in PARENT_CHECK_FAILURE_STATEMENTS + FIRST_FAILURE_ANCHORS:
            with self.subTest(statement=statement):
                self.assertNotIn(statement, self.paragraph)

    def test_failure_matcher_flags_the_base_paragraph(self):
        problems = parent_check_failure_problems(BASE_SET_ASIDE_PARAGRAPH)
        self.assertEqual(
            len(problems), len(PARENT_CHECK_FAILURE_STATEMENTS), problems
        )

    def test_failure_matcher_flags_each_removed_statement(self):
        for statement in PARENT_CHECK_FAILURE_STATEMENTS + FIRST_FAILURE_ANCHORS:
            with self.subTest(statement=statement):
                forged = self.pre3.replace(statement, "")
                self.assertNotEqual(forged, self.pre3)
                self.assertNotEqual(parent_check_failure_problems(forged), [])

    def test_failure_matcher_flags_the_sentence_moved_before_the_steps(self):
        sentence_start = self.pre3.index(PARENT_CHECK_FAILURE_STATEMENTS[0])
        sentence_end = self.pre3.index("In Step I.2.a that means T is dropped")
        sentence = self.pre3[sentence_start:sentence_end]
        forged = self.pre3.replace(sentence, "").replace(
            CHOOSE_N_MARKER, sentence + CHOOSE_N_MARKER
        )
        self.assertNotEqual(forged, self.pre3)
        self.assertNotEqual(parent_check_failure_problems(forged), [])


# --- AC-5 -------------------------------------------------------------------


class TestAC5RouteBackCleanup(unittest.TestCase):
    """AC-5 (FR3)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.i2c_raw = _i2c_section(cls.raw)
        cls.i2c = _normalize_ws(cls.i2c_raw)

    def test_cleanup_sets_aside_every_task_just_reset_by_the_paragraph(self):
        self.assertEqual(cleanup_problems(self.i2c_raw), [])

    def test_cleanup_matchers_flag_the_base_sentence(self):
        # The base sentence under the live opening: the forced commands it
        # held are what the matchers must flag.
        forged = self.i2c_raw.replace(
            _slice(self.i2c_raw, CLEANUP_RAW_WRAP, END_OF_PHASE_PHRASE),
            BASE_CLEANUP_SENTENCE.replace(
                BASE_CLEANUP_RAW_WRAP, CLEANUP_RAW_WRAP, 1
            )
            + " ",
        )
        self.assertNotEqual(forged, self.i2c_raw)
        problems = cleanup_problems(forged)
        self.assertNotEqual(problems, [])
        self.assertTrue(any("forced form" in p for p in problems), problems)

    def test_cleanup_matchers_flag_the_pre_change_sentence(self):
        """set-aside-launch-prompt-scripts/task0003: the sentence before the
        script (the two git spans, the failed operation and git's message) is
        flagged by the re-pinned matchers."""
        live_sentence = _slice(self.i2c_raw, CLEANUP_RAW_WRAP, END_OF_PHASE_PHRASE)
        forged = self.i2c_raw.replace(live_sentence, PRE3_I2C_CLEANUP + " ")
        self.assertNotEqual(forged, self.i2c_raw)
        problems = cleanup_problems(forged)
        self.assertNotEqual(problems, [])
        self.assertTrue(any("missing in the cleanup sentence" in p for p in problems), problems)

    def test_the_retired_statements_stood_in_the_pre_change_sentence(self):
        pre = _normalize_ws(PRE3_I2C_CLEANUP)
        self.assertTrue(pre.startswith(CLEANUP_OPENING))
        for statement in CLEANUP_RETIRED_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertIn(statement, pre)
                self.assertNotIn(statement, self.i2c)

    def test_cleanup_matchers_flag_each_removed_script_statement(self):
        sentence = _cleanup_sentence(self.i2c)
        for statement in CLEANUP_SCRIPT_STATEMENTS:
            with self.subTest(statement=statement):
                forged_sentence = sentence.replace(statement, "")
                self.assertNotEqual(forged_sentence, sentence)
                forged = self.i2c.replace(sentence, forged_sentence)
                self.assertNotEqual(cleanup_problems(forged), [])
                self.assertNotIn(statement, _normalize_ws(PRE3_I2C_CLEANUP))

    def test_cleanup_matchers_flag_each_removed_new_statement(self):
        sentence = _cleanup_sentence(self.i2c)
        for statement in CLEANUP_NEW_STATEMENTS:
            with self.subTest(statement=statement):
                forged_sentence = sentence.replace(statement, "")
                self.assertNotEqual(forged_sentence, sentence)
                forged = self.i2c.replace(sentence, forged_sentence)
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_matchers_flag_each_removed_retained_statement(self):
        sentence = _cleanup_sentence(self.i2c)
        for statement in CLEANUP_RETAINED_STATEMENTS:
            with self.subTest(statement=statement):
                forged_sentence = sentence.replace(statement, "")
                self.assertNotEqual(forged_sentence, sentence)
                forged = self.i2c.replace(sentence, forged_sentence)
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_matchers_flag_an_old_wording_left_in_place(self):
        for old in CLEANUP_REMOVED_WORDING + CLEANUP_RETIRED_STATEMENTS:
            with self.subTest(old=old):
                forged = self.i2c + " " + old
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_command_matcher_flags_forged_commands(self):
        consequence = _cleanup_consequence(self.i2c)
        call = "`" + SET_ASIDE_CALL_LINE + "`"
        self.assertIn(call, consequence)
        self.assertEqual(cleanup_command_problems(consequence), [])
        for name, new in {
            "forced argument": call.replace("--task {T}", "--force --task {T}"),
            "record mode": call.replace(
                "{set_aside_script} ", "{set_aside_script} --record-failure "
            ),
            "other task": call.replace("--task {T}", "--task T"),
            "removed": "",
            "a git worktree move span": (
                call + ' `git worktree move "$WT_ROOT/{T}" '
                '"$WT_ROOT/retired/{T}-{n}"`'
            ),
            "a git branch rename span": (
                call + ' `git branch -m "em-workflow/{feature}/{T}" '
                '"em-workflow/{feature}/retired/{T}-{n}"`'
            ),
        }.items():
            with self.subTest(forgery=name):
                forged = consequence.replace(call, new)
                self.assertNotEqual(forged, consequence)
                self.assertNotEqual(cleanup_command_problems(forged), [])

    def test_cleanup_opening_keeps_its_raw_line_wrap(self):
        self.assertEqual(self.i2c_raw.count(CLEANUP_RAW_WRAP), 1)

    def test_i2c_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(self.i2c_raw), [])

    def test_i2c_contains_neither_rework_nor_append(self):
        self.assertNotIn("rework", self.i2c)
        self.assertNotIn("append", self.i2c)

    def test_the_commit_precedes_the_cleanup_which_precedes_the_report(self):
        commit = self.i2c.index(ROUTEBACK_COMMIT_ANCHOR)
        cleanup = self.i2c.index(CLEANUP_OPENING)
        report = self.i2c.index(END_OF_PHASE_PHRASE)
        self.assertLess(commit, cleanup)
        self.assertLess(cleanup, report)

    def test_the_commit_parenthetical_says_nothing_has_been_set_aside(self):
        self.assertIn(CLEANUP_REWORDED_STATEMENT, self.i2c)
        self.assertNotIn(
            CLEANUP_REWORDED_STATEMENT, _normalize_ws(BASE_COMMIT_PARENTHETICAL)
        )

    def test_the_cleanup_runs_the_set_aside_mode_and_never_the_record_mode(self):
        cleanup = _cleanup_sentence(self.i2c)
        self.assertIn("the record mode is never run here", cleanup)
        self.assertNotIn(RECORD_CALL_LINE, self.i2c)
        self.assertNotIn("--record-failure", self.i2c)

    def test_nothing_after_the_gate_rejection_names_the_set_aside_commands(
        self,
    ):
        after_gate_rejection = self.i2c[self.i2c.index("When `routeback.admissible` is false"):]
        self.assertNotIn("git worktree move", after_gate_rejection)
        self.assertNotIn("git branch -m", after_gate_rejection)


# --- AC-7: the part held on the live document -------------------------------


class TestAC7DocumentHygiene(unittest.TestCase):
    """AC-7 (NFR4): implement-phase.md holds no absolute home-directory path
    and no Notion URL, and no line that starts with a git command names a
    commit (the whole-file invariant the existing document tests hold)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()

    def test_no_absolute_home_directory_path(self):
        self.assertEqual(
            [p for p in _hygiene_problems(self.raw) if "home" in p], []
        )

    def test_no_notion_url(self):
        self.assertEqual(
            [p for p in _hygiene_problems(self.raw) if "Notion" in p], []
        )

    def test_no_line_starting_with_a_git_command_holds_the_word_commit(self):
        for line in self.raw.splitlines():
            stripped = line.strip().strip("`")
            if re.match(r"^git\s", stripped):
                with self.subTest(line=stripped):
                    self.assertNotIn("commit", stripped)

    def test_hygiene_matcher_flags_a_forged_home_path_and_notion_url(self):
        self.assertEqual(_hygiene_problems(self.raw), [])
        self.assertNotEqual(
            _hygiene_problems(self.raw + "\n/home/someone/.claude"), []
        )
        self.assertNotEqual(
            _hygiene_problems(self.raw + "\nhttps://www." + "notion" + ".so/x"), []
        )


# --- Non-vacuity guards for the pre-change excerpts -------------------------


class TestPreChangeSampleGuards(unittest.TestCase):
    """Each excerpt carries a RETAINED anchor, present in both the excerpt and
    the live document, so a negative proof above cannot degrade into a
    tautology; each excerpt holds the old forced forms it is meant to show."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()

    def test_the_base_bullet_retains_its_label(self):
        self.assertTrue(BASE_CLEAN_BULLET.startswith(CLEAN_BULLET_OPENING))
        self.assertIn(CLEAN_BULLET_OPENING, self.raw)

    def test_the_base_bullet_holds_the_two_old_forced_forms(self):
        text = _normalize_ws(BASE_CLEAN_BULLET)
        self.assertIn('git worktree remove --force "$WT_ROOT/{T}"', text)
        self.assertIn('git branch -D "em-workflow/{feature}/{T}"', text)

    def test_the_base_cleanup_sentence_retains_its_anchors(self):
        text = _normalize_ws(BASE_CLEANUP_SENTENCE)
        self.assertTrue(text.startswith(BASE_CLEANUP_OPENING))
        self.assertIn(CLEANUP_OPENING, _normalize_ws(self.raw))
        for anchor in (
            LEFTOVER_PHRASE,
            "a known residual this gate does not close",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, text)
                self.assertIn(anchor, _normalize_ws(self.raw))
        # set-aside-launch-prompt-scripts/task0003: the git spans' parenthetical
        # ("for every {T} just reset)") is retired from the live sentence.
        self.assertIn("for every {T} just reset)", text)
        self.assertNotIn("for every {T} just reset)", _normalize_ws(self.raw))

    def test_the_base_cleanup_sentence_holds_the_two_old_forced_forms(self):
        text = _normalize_ws(BASE_CLEANUP_SENTENCE)
        self.assertIn('git worktree remove --force "$WT_ROOT/{T}"', text)
        self.assertIn('git branch -D "em-workflow/{feature}/{T}"', text)
        self.assertIn("delete its branch", text)

    def test_the_base_cleanup_sentence_matches_its_raw_wrap_literal(self):
        self.assertTrue(BASE_CLEANUP_SENTENCE.startswith(BASE_CLEANUP_RAW_WRAP))

    def test_the_base_commit_parenthetical_holds_the_old_wording(self):
        self.assertIn(
            "no worktree or branch has been deleted",
            _normalize_ws(BASE_COMMIT_PARENTHETICAL),
        )

    def test_the_base_set_aside_paragraph_retains_its_anchors_and_lacks_the_parent_check(
        self,
    ):
        # task0004: the negative proofs of the parent-check matchers run over
        # this excerpt; it must be the real paragraph (anchors that the live
        # document still has) and must hold none of the new wording.
        text = _normalize_ws(BASE_SET_ASIDE_PARAGRAPH)
        live = _normalize_ws(_set_aside_paragraph(self.raw))
        self.assertTrue(BASE_SET_ASIDE_PARAGRAPH.startswith(SET_ASIDE_LABEL))
        # set-aside-launch-prompt-scripts/task0003: the step markers and the
        # first-failure wording left the live paragraph (retired), so the
        # anchors both revisions share are the label and the retained
        # statements; the markers are asserted retired.
        for anchor in (
            SET_ASIDE_LABEL,
            "nothing is retried with other flags",
            "T is not re-created in that entry",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, text)
                self.assertIn(anchor, live)
        for marker in (
            CHOOSE_N_MARKER,
            PARENT_DIRECTORY_MARKER,
            WORKTREE_MOVE_MARKER,
            BRANCH_RENAME_MARKER,
            *FIRST_FAILURE_ANCHORS,
        ):
            with self.subTest(retired=marker):
                self.assertIn(marker, text)
                self.assertNotIn(marker, live)
        for statement in PARENT_CHECK_STATEMENTS + PARENT_CHECK_FAILURE_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertNotIn(statement, text)
        self.assertNotIn(PARENT_CHECK_OPENING, text)

    def test_the_base_retry_and_a6_excerpts_are_non_empty_and_live_anchored(self):
        for excerpt, anchor in (
            (BASE_RETRY_BULLET, RETRY_BULLET_OPENING),
            (BASE_A6_PARAGRAPH, A6_PARAGRAPH_OPENING),
        ):
            with self.subTest(anchor=anchor):
                self.assertTrue(excerpt.startswith(anchor))
                self.assertIn(anchor, self.raw)


# ===========================================================================
# task0005 (merged-task-branch-cleanup, review round 1): the set-aside failure
# record. Acceptance criteria numbering below is task0005's own
# (feature-docs/merged-task-branch-cleanup/tasks/task0005.md) and is unrelated
# to the `TestAC*` numbering above, which belongs to task0001.
#
# - AC-3 (FR5, TS-12): the set-aside paragraph states the record (helper
#   invocation with `--reason set-aside-failed`, its point after the launch
#   loop and before the journal re-read, the `appended` outcome putting T in
#   the set-aside-failed part of the launch-state write set, the other
#   outcomes recorded in the phase report with no write, the terminal case);
#   the launch-state section states the set-aside-failed part and the Empty
#   write set rule counts it (TestTask0005AC3*).
# - AC-4 (FR2, FR4, FR5, TS-13): the retry of a task whose journal last event
#   is the record is the Resume guard's Clean re-attempt, never the
#   same-worktree reuse; the sentence that made Step A.6 the only way back is
#   absent; the Resume guard's same-worktree bullet and the Step A.6 paragraph
#   stay byte-identical (TestTask0005AC4*).
# - AC-5 (FR5, TS-12): the Supporting cast Journal bullet, the Stale-launched
#   caveat's sole-exception sentence, workflow-schema.md's journal writer
#   paragraph, the README sentence and the helper's docstring name
#   `set-aside-failed` and its Step I.2.a caller as part of the one helper
#   exception, none of them adding a writer (TestTask0005AC5*).
# - AC-6 (FR5, TS-5, TM-1): the statements the set-aside paragraph keeps
#   (git's message is data, no named command is run, nothing forced or
#   alternative is run) stay; every matcher of new wording has a negative
#   proof against a verbatim excerpt of the base revision and a non-vacuity
#   guard (TestTask0005AC6*, TestTask0005BaseExcerptGuards).
# - AC-7 (NFR1, NFR4, TS-9, TM-4): the changed documents hold no absolute
#   home-directory path and no Notion URL (TestTask0005AC7DocumentHygiene).
#
# Matcher -> negative-proof inventory (task0005). Every statement tuple below
# is run through `_assert_statements`, which proves for each statement that
# (a) it is in the live text, (b) it is flagged when removed from the live
# text, and (c) it is absent from the verbatim base excerpt named next to it:
#
# - SET_ASIDE_RECORD_STATEMENTS    -> BASE_SET_ASIDE_PARAGRAPH
# - LAUNCH_STATE_STATEMENTS        -> BASE_LAUNCH_STATE_TEXT
# - RETRY_STATEMENTS               -> BASE_I2C_RETRY_TEXT
# - JOURNAL_BULLET_STATEMENTS      -> BASE_JOURNAL_BULLET
# - STALE_CAVEAT_STATEMENTS        -> BASE_STALE_LAUNCHED_CAVEAT
# - SCHEMA_STATEMENTS              -> BASE_SCHEMA_JOURNAL_PARAGRAPH
# - README_STATEMENTS              -> BASE_README_JOURNAL_BULLET
# - HELPER_DOCSTRING_STATEMENTS    -> BASE_HELPER_DOCSTRING
# - the removed Step A.6-only sentence -> test_base_paragraph_holds_the_removed_sentence
# - order of the record statements -> test_record_statements_forged_order_is_flagged
#
# The excerpts are captured, not reconstructed, from the base revision of this
# task (the revision whose documents this task edits).
# ===========================================================================

WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
README_PATH = PLUGIN_ROOT / "README.md"
HELPER_PATH = PLUGIN_ROOT / "scripts" / "journal-append-failed.py"

LAUNCH_STATE_LABEL = "**Journal re-read and write set**"
END_THE_TURN_LABEL = "**End the turn**"
RETRY_PARAGRAPH_LABEL = "**Retry of a set-aside failure**"
BATCH_OPENER = "Batch mode (`references/batch-mode.md`"
BATCH_OPENER_TEXT = (
    "Batch mode (`references/batch-mode.md`'s Non-packet gates table, "
    "`implement.failed-task`): no AskUserQuestion"
)
SAME_CAUSE_LABEL = "**Same-cause write rejection**"
INFRA_RETRY_LABEL = "**Retry after an infra auto-resume**"
JOURNAL_BULLET_LABEL = "**Journal** (`journal.jsonl`"
HOOKS_LABEL = "**The hooks**"
STALE_CAVEAT_LABEL = "**Stale-`launched` caveat**"
RESUME_LABEL = "**Resume**: a `/em-workflow:develop` re-entry"
SCHEMA_PARAGRAPH_OPENING = "Also outside feature-docs, under the worktree root"
SCHEMA_PARAGRAPH_END = "The same worktree-root directory also holds `agents.jsonl`"
README_BULLET_OPENING = "- 進捗の実体は `journal.jsonl`"

HELPER_SPAN = "${CLAUDE_PLUGIN_ROOT}/scripts/journal-append-failed.py"
REASON_SPAN = "--reason set-aside-failed"
REMOVED_ONLY_WAY_BACK = (
    "it becomes selectable again only through the failed-entry restoration of"
)

# --- Statements of the new wording ------------------------------------------

SET_ASIDE_RECORD_STATEMENTS = (
    "In Step I.2.a, whether the failure is terminal is decided after the "
    "entry's launch loop",
    # implement-queue-state-script/task0004: the terminal check measures
    # "launched after the selection-time replay" with the queue state script's
    # `last_launched_line` against the entry's recorded selection-time extent.
    "The failure is terminal when no task was launched in this entry (no "
    "`launched` event appended after the selection-time replay, that is, no "
    "task whose `tasks.{T}.last_launched_line` in a queue state script run "
    "made after the launch loop is greater than the entry's selection-time "
    "extent, as the launch-state section below states) and no task is in "
    "flight",
    "and nothing is recorded in the journal",
    # set-aside-launch-prompt-scripts/task0003: the record is the record mode of
    # the set-aside script, run once with the record call line.
    "after the launch loop and before the journal re-read of the "
    "launch-state section below, the record mode runs once with this line",
    "When `outcome` is `appended`, T is in the set-aside-failed part of "
    "the launch-state write set below, so `tasks.{T}.status` is set to "
    "`failed` in that same single write set and launch-state commit",
    "When `outcome` is any other value, that is recorded in the phase "
    "report, with `outcome` as data, and T is not written",
    "On an exit status of 1, or when the script cannot be resolved, that is "
    "recorded in the phase report, with `error` as data, and T is not "
    "written",
    "Step I.2.b step 1 reconciles T as `failed`, and Step I.2.c's failure "
    "handling takes over once the in-flight tasks drain",
    "the retry of such a task is the Clean re-attempt bullet of the Resume "
    "guard above, never the same-worktree reuse, as Step I.2.c states",
)
# Retired with the direct invocation of the helper: the paragraph no longer
# names the helper, its reason option or its "no launch identity".
SET_ASIDE_RETIRED_RECORD_STATEMENTS = (
    "invoke `${CLAUDE_PLUGIN_ROOT}/scripts/journal-append-failed.py` "
    "(resolved per Step I.0 step 4) exactly once, with the task ID and "
    "`--reason set-aside-failed`, supplying no launch identity",
    "Any other outcome, a non-zero exit, or a helper that cannot be resolved "
    "(no other location, in particular no cwd-relative path, is tried) is "
    "recorded in the phase report, with the outcome or the diagnostics as "
    "data, and T is not written",
)
SET_ASIDE_RETAINED_STATEMENTS = (
    "nothing is retried with other flags",
)

LAUNCH_STATE_STATEMENTS = (
    "after the launch loop, and after the set-aside failure record of the "
    "set-aside paragraph above has been invoked for each task whose "
    "set-aside failed in this entry, the `launch` op below re-reads the "
    "latest journal",
    "Write the launch state with the `launch` op",
    "the recorded set-aside failures of the **set-aside-failed part** below",
    "All three parts go into the one write set of this entry and the same "
    "launch-state commit",
    "**set-aside-failed part**: a task selected in this entry whose "
    "set-aside failed and whose set-aside failure record outcome (the "
    "set-aside paragraph above) was `appended`",
    # workflow-transition-script/task0008: the batch retry record is the one
    # `notes` write a retried set-aside-failed task gets.
    "It is written `tasks.{T}.status = failed`, with no `tasks.{T}.branch` "
    "and no `tasks.{T}.notes` (the batch retry record below excepted), in "
    "the same write set and the same launch-state commit",
    "A set-aside failure whose record outcome was any other, or whose helper "
    "exited non-zero, is recorded in the phase report and its task is not "
    "written",
    "which hold the in_progress part, the failed part and the "
    "set-aside-failed part together",
    "`tasks.{T}.status = failed` alone for each task of the set-aside-failed "
    "part",
    "naming every task in the write set, all three parts",
    "only when all three parts are empty, that is, no task is confirmed "
    "`launched`, no launched task has already failed at the re-read and no "
    "set-aside failure was recorded in this entry",
    "the set-aside-failed part keeps the tasks whose record outcome was "
    "`appended`, the helper not being invoked again",
)
LAUNCH_STATE_RETAINED_STATEMENTS = (
    "A partial launch still yields exactly one write set and one commit",
    "The launch-state write never sets or changes "
    "`tasks.{T}.routeback_failed_journal_line`",
    "**Empty write set**",
)

RETRY_STATEMENTS = (
    "a failed task whose `failure_policy.tasks.{T}.retry_mode` is `clean` "
    "\u2014 its failure is the set-aside failure record (a `failed` event "
    "with reason `set-aside-failed`, written by the record mode of "
    "`em-workflow/scripts/set-aside-task.py`, run from Step I.2.a's "
    "set-aside paragraph, cited here and not restated)",
    "`retry_mode` `clean` selects the Clean re-attempt bullet of the I.2.a "
    "resume guard, for the interactive **retry** option and for the batch "
    "retry alike, and never the same-worktree reuse",
    "Step I.2.a's set-aside paragraph runs again, which completes a partial "
    "set-aside, and the task is re-created and launched only when that "
    "set-aside has no failure",
    "A failure on that retry follows the terminal-or-not rule of the "
    "set-aside paragraph",
    "When it is terminal, the abort phase terminal applies unchanged; "
    "otherwise it writes a new set-aside failure record and counts as the "
    "task's next failure under the rules of this section",
    "Route back to planning and abort are unchanged. The `failed_kind` the "
    "abort phase writes is `failure_policy.abort_failed_kind` of the output",
)

JOURNAL_BULLET_STATEMENTS = (
    "and by the record mode of `em-workflow/scripts/set-aside-task.py`, run "
    "from Step I.2.a's set-aside paragraph (cited there, not restated), with "
    "reason `set-aside-failed`, for a task whose set-aside failed while "
    "another task is launched or in flight, adding no writer",
)
JOURNAL_BULLET_RETAINED_STATEMENTS = (
    "with one narrowly-scoped exception",
    "and by I.2.b step 1's ancestor-check branch (cited there, not "
    "restated), with reason `merge-unverified`",
    "The raw log is never rewritten or deleted",
)
JOURNAL_BULLET_FORBIDDEN_WORDING = (
    "a second exception",
    "another exception",
    "two exceptions",
    "a second writer",
    "a new writer",
)

STALE_CAVEAT_STATEMENTS = (
    "the same exception also covers the `set-aside-failed` invocation of the "
    "record mode of `em-workflow/scripts/set-aside-task.py`, run from Step "
    "I.2.a's set-aside paragraph (cited there, not restated here), adding no "
    "writer",
)
STALE_CAVEAT_RETAINED_STATEMENTS = (
    "is the sole exception to the Journal bullet's rule that the "
    "orchestrator never writes the journal directly",
    "A fifth mechanism closes",
)

SCHEMA_STATEMENTS = (
    "The same helper, invoked only by the record mode of "
    "`em-workflow/scripts/set-aside-task.py` (run from "
    "`em-workflow/references/implement-phase.md`'s Step I.2.a set-aside "
    "paragraph, cited here, not restated), also writes `failed` with reason "
    "`set-aside-failed`, a fourth additive value of the existing `failed` "
    "reason field, adding no writer",
)
SCHEMA_RETAINED_STATEMENTS = (
    "plus one narrowly-scoped exception",
    "also writes `failed` with reason `merge-unverified`, a third additive "
    "value of the existing `failed` reason field, adding no writer",
    "No other hook, and never the orchestrator directly, appends to "
    "`journal.jsonl` outside this one exception",
)

README_STATEMENTS = (
    "`set-aside-failed`",
    "Step I.2.a で他のタスクが起動済みまたは実行中のときに退避に失敗したタスク",
    "の 3 ケースのみ",
)
README_REMOVED_STATEMENTS = ("の 2 ケースのみ",)
README_RETAINED_STATEMENTS = (
    "（`orphaned`）",
    "（`merge-unverified`）",
    "（詳細: `references/implement-phase.md`）",
)

HELPER_DOCSTRING_STATEMENTS = (
    "`set-aside-failed`",
    "`merge-unverified`, or `set-aside-failed`",
    "Its sole caller is the record mode of "
    "`em-workflow/scripts/set-aside-task.py`, run from the orchestrator's "
    "Step I.2.a set-aside paragraph in "
    "`em-workflow/references/implement-phase.md`, for a task whose set-aside "
    "failed while another task is launched or in flight",
    "writes nothing over `launched`, `merged` or any other final event",
    "`--launch-at` supplied together with `--reason merge-unverified` or "
    "`--reason set-aside-failed` is a usage error",
)

# --- Verbatim excerpts of the base revision (captured, not reconstructed) ----

BASE_SET_ASIDE_PARAGRAPH = r"""**Set-aside of a task's worktree and branch**: Step I.2.a's Clean re-attempt
bullet above and Step I.2.c's route-back cleanup set task T aside by this
paragraph and by no other procedure; no operation in it is forced and none
deletes anything. It applies when at least one of two sources is present: the
worktree source, present when an entry exists at `$WT_ROOT/{T}`, and the
branch source, present when `refs/heads/em-workflow/{feature}/{T}` resolves.
When neither is present there is nothing to set aside and no step below runs.
Otherwise run these steps in this order. First, choose `{n}`: the smallest
integer of at least 1 for which the ref check
`git rev-parse --verify --quiet "refs/heads/em-workflow/{feature}/retired/{T}-{n}"`
exits non-zero (that non-zero exit is the expected answer, not a failure) and
for which no file, directory or symbolic link exists at
`$WT_ROOT/retired/{T}-{n}`; `{n}` is chosen afresh for every set-aside.
Second, create the parent directory with `mkdir -p "$WT_ROOT/retired"` (an
existing directory is not an error; the worktree move does not create a
missing parent directory). Third, only when the worktree source is present,
move the worktree with
`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`. Fourth, only
when the branch source is present, rename the branch, with the same `{n}`, with
`git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`.
A source that an earlier, interrupted set-aside already set aside is absent,
so only the remaining source moves, the moved one is not touched again, and
`{n}` is chosen afresh. At the first operation among the second to the fourth
that exits non-zero, the set-aside of T stops there: no later operation runs,
nothing is retried with other flags, no forced operation and no other git
command is run in its place, and T is not re-created in that entry. In Step
I.2.a that means T is dropped from this entry's selected tasks before the
Canonical worktree path step: no worktree is created and no implementer is
launched for it, and the entry proceeds for the other selected tasks. When
that leaves the entry with no selected task to launch and no task still
running, the failure is terminal: the entry proceeds to the abort phase
terminal of Step I.2.c (implement is set to `failed` with `failed_kind` set to
`decision`), reports the task ID, the failed operation and git's message, and
returns control to the user; it does not wait for a completion notification
that cannot arrive. When another task is launched in this entry or still
running, the entry continues as above, and T is recorded as failed so that
the stop hook (`queue_stop_guard.py`), which reads only the journal and
`tasks.{T}.status` in `workflow.yaml`, does not treat T as an unlaunched task
and does not demand its launch again: `tasks.{T}.status` is set to `failed`
(with the journal entry that the failed state requires). T is then not
selectable by any later Step I.2.a selection in this phase; it becomes
selectable again only through the failed-entry restoration of
`skills/develop/SKILL.md` Step A.6, after the user has dealt with the cause.
The entry then waits for the completion notification of the launched or
running task. The phase report records the task ID, the failed operation and git's message; the
message is data, and no command it names or suggests is run. The phase report
lists the name of every branch and worktree set aside in the phase, and no
procedure in this document deletes a set-aside branch or worktree
automatically.
"""

BASE_REREAD_BLOCK = r"""**Journal re-read and write set**: after the launch loop, re-read the latest
journal (the same replay as at the top of this section, last event per
task). The write set is the tasks selected in this entry whose journal last
event is `launched` — the launches the journal confirms, the **in_progress
part** — together with the failed launches of the **failed part** below.
Both parts go into the one write set of this entry and the same
launch-state commit:

- **in_progress part**: a selected task whose re-read journal last event is
  `launched`. It is written `in_progress`.
- **failed part**: a selected task that meets two conditions. First, a
  `launched` event for the task appears in the re-read journal after the
  extent replayed at selection time (the **selection-time replay**, the
  replay at the top of this section). Second, the re-read journal last
  event is `failed`. Such a task launched in this entry and had already
  failed by the time of the re-read. Its `tasks.{T}.status = failed` and
  `tasks.{T}.branch` are written in the same write set and the same
  launch-state commit, it is never written `in_progress`, and it is never
  left `pending`.

A selected task outside the write set is not written:

- no `launched` appended after the selection-time replay → not in the write
  set; the task stays `pending` in workflow.yaml. This covers a task
  stopped at the approval gate, a task denied by the launch guard, a task
  whose `Task()` never issued, and a task that was already `pending` +
  `failed` at selection and did not launch this time;
- last event `merged` → not in the write set; it is never written and is
  left to I.2.b.

A task with re-read last event `merged` or `failed` is never written
`in_progress`; a last event `failed` is written only as the failed part
above.

A partial launch still yields exactly one write set and one commit, which
hold the in_progress part and the failed part together.
"""

BASE_WRITE_STEPS = r"""Write the launch state for the write set in this normative order — the
capture precedes the refresh, the refresh precedes the write, and the
write precedes the commit:

1. **capture** the tip —
   `LAUNCH_TIP=$(git -C {integration_worktree} rev-parse em-workflow/{feature}/integration)`
2. **refresh** the integration worktree to the branch —
   `git -C {integration_worktree} reset --hard em-workflow/{feature}/integration`
3. **write**, on the worktree just refreshed, into workflow.yaml for every
   task in the write set (not every selected task) — one write set, not one
   per task: `tasks.{T}.status = in_progress` and `tasks.{T}.branch` for
   each task of the in_progress part, and `tasks.{T}.status = failed` and
   `tasks.{T}.branch` for each task of the failed part
4. **commit** that single write set — the launch-state commit — with the
   captured tip as the third argument —
   `commit-docs.sh {integration_worktree} "docs({feature}): launch {T1},
   {T2}, …"  "$LAUNCH_TIP"` (naming every task in the write set, both
   parts; the third argument is `expected_base_tip`; exit-4 recovery: Branch &
   Worktree Model above — the "a second exit 4 stops the phase" counter
   there is counted per commit attempt, i.e. per entry into this sequence,
   not per task named in the commit)
"""

BASE_EMPTY_WRITE_SET = r"""**Empty write set**: when the write set is empty — only when both parts are
empty, that is, no task is confirmed `launched` and no launched task has
already failed at the re-read — the write and the commit are omitted, and
the turn still ends after that omission.
"""

BASE_EXIT_4_RECOVERY = r"""**exit 4**: the bounded recovery is the Branch & Worktree Model's exit-4
recovery, cited here and not restated. Applied to the launch-state commit:
on the retry, the journal is re-read again after the re-capture and refresh,
and the write set is re-derived the same way: both parts are re-derived by
the same rule, so a task that reached `failed` between the first attempt
and the retry moves from the in_progress part to the failed part (an empty
re-derived write set means no retry commit). A second exit 4 stops the
phase with a report naming the call site (Step I.2.a's launch-state commit)
and the tasks in the write set; the stop keeps the journal's launch records
and the tasks' worktrees and branches — nothing is deleted or rolled back.
The in_progress-part tasks then read `pending` with journal last event
`launched` and are in-flight under the in-flight rule in the selection
rules above (cited, not restated); a failed-part task reads `pending` with
journal last event `failed`.
"""

BASE_I2C_RETRY_BULLET = r"""- **retry** — dispatch a fresh implementer on the kept worktree (I.2.a
  resume guard).
"""

BASE_I2C_BATCH_PARAGRAPH = r"""Batch mode (`references/batch-mode.md`'s Non-packet gates table,
`implement.failed-task`): no AskUserQuestion —
after the drain, auto-select **retry** ONCE per task (kept worktree, I.2.a
resume guard). A task that fails a second time → **abort phase**: refresh
the integration worktree, capture the tip, then set and commit the
`implement` step's `status` to `failed`, together with `failed_kind`
following the abort-phase option's rule above, applied to the union of
every task whose Step I.2.b step 1 reconciled state is `failed` and
every task that workflow.yaml reports as `status: failed`, at the moment
the abort runs — via `commit-docs.sh` (no `create-plan` `needs_update`,
no task status or notes write set, no worktree or branch cleanup — the
terminal status write and its own commit are the ONLY side effect), then
report and stop. The two members can diverge — Step I.2.b step 3 owns
workflow.yaml's own `failed` write, cited here not restated — as the
route-back write set above already uses the same union. The value is
`infra` only when each such task's failure
originates from a journal `failed` event whose reason is `orphaned` or
`stale-launched` and no such task's `notes` begins with
`report-name-write-rejected:`. Every other case writes `decision`: at
least one such task with another reason, a last event other than
`failed`, or no journal event, or with `notes` beginning with
`report-name-write-rejected:`. No other signal is read. A `decision`
value returns control via develop's stop condition 3, firing on the
next Step B iteration reading `implement: failed`; the run's stop is
bound as before, since `references/batch-terminal-line.md` already gives
`implement-second-failure` precedence over `stop-condition-3`. An
`infra` value is handled at that same iteration by the develop skill's
automatic resume (`skills/develop/SKILL.md`, the auto-resume block),
which resumes the phase below its cap and stops at the cap. The external
service cuts a follow-up task only when the run stops.
Route-back-to-planning is never
taken automatically. Track the retry-consumed state per task in
`tasks.{T}.notes`.
"""

BASE_JOURNAL_BULLET = r"""**Journal** (`journal.jsonl`, sibling of the per-task worktree directories
under `.claude/worktrees/em-workflow/{feature}/`): a machine-written,
append-only event log — `launched` / `merged` / `failed`, one JSON object
per line, each carrying `task` and an RFC 3339 `at`. The orchestrator never
writes it directly — every append is `merge-task.sh` or one of the
journal-writing hooks below — with one narrowly-scoped exception: the
`em-workflow/scripts/journal-append-failed.py` helper, invoked by I.2.b
step 1's orphan-recovery attempt, defined in
`em-workflow/references/implement-phase.md`'s own I.2.b Recovery / Residual
block above (cited here, not restated), on proof that a `launched`
task's launching session is provably gone, and by I.2.b step 1's
ancestor-check branch (cited there, not restated), with reason
`merge-unverified`, on proof that a task the journal claims `merged` fails
the ancestor check. The raw log is never rewritten
or deleted — it is the primary source for post-mortem diagnosis, distinct
from workflow.yaml's LLM-managed summary (full schema: IMPLEMENTATION.md's
Journal contract).
"""

BASE_STALE_LAUNCHED_CAVEAT = r"""**Stale-`launched` caveat**: the launch guard appends `launched` at allow
time, before the subagent actually starts — if the `Task()` call is then
allowed but never actually runs, a stale `launched` line can persist with no
corresponding implementer in flight. This is bounded, never silently masked:
the Stop hook's consecutive-block cap prevents an infinite blocking loop
over a wedged slot, the wake-phase git-state reconcile (worktree/branch
existence check) triggers I.2.b step 1's recovery on the next reconcile
pass — the outcome that check produces is defined there, not restated
here — and, specifically for the deliberate-stop case, the stop-tool
recorder appends `failed` as soon as the `TaskStop` call completes,
closing the gap before a reconcile pass is even needed. A fourth mechanism
closes the gap for exactly the case where the launching session itself is
gone: I.2.b step 1's orphan-recovery attempt (cited there, not restated
here) invokes `em-workflow/scripts/journal-append-failed.py`, which —
together with I.2.b step 1's ancestor-check branch's `merge-unverified`
invocation (cited there, not restated here) — is the sole exception to
the Journal bullet's rule that the orchestrator never writes the journal
directly. A fifth mechanism closes
the gap for exactly a stop that delivers neither a subagent-stop nor a
stop-tool event: the same I.2.b step 1 orphan-recovery attempt's extended
same-session branch (cited there, not restated here) closes it too,
still inside that one narrowly-scoped writer exception, adding no writer.
Such a stop is also observable as a missing diagnostics line: no
invocation ever runs to append one when no SubagentStop event is
delivered at all.
"""

BASE_SCHEMA_JOURNAL_PARAGRAPH = r"""Also outside feature-docs, under the worktree root: the implement phase's
journal, `{project_root}/.claude/worktrees/em-workflow/{feature}/journal.jsonl`
(sibling of the per-task worktree directories). Role split: `journal.jsonl`
is a machine-written, append-only raw event log (`launched` / `merged` /
`failed`; never rewritten or deleted; the primary source for post-mortem
diagnosis). Its writer set is unambiguous: `merge-task.sh` (the sole writer
of `merged`) and exactly the journal-writing hooks — `queue_launch_guard.py`
(the sole writer of `launched`), `queue_failure_net.py`, and
`queue_taskstop_net.py` (both write `failed`, independently, each idempotent
against an already-terminal last event) — plus one narrowly-scoped
exception, `em-workflow/scripts/journal-append-failed.py`: invoked by
the orchestrator's I.2.b orphan-recovery attempt
(`em-workflow/references/implement-phase.md`'s I.2.b Recovery / Residual
block — cited here as the owning section, not restated), it appends
`failed` with reason `orphaned`, an additive value of the existing `failed`
reason field (no existing event name or reason is renamed or removed). The
same helper, invoked only by that same block's extended same-session
branch, also appends `failed` with reason `stale-launched`, a second
additive value of the existing `failed` reason field, adding no writer. The
same helper, invoked only from
`em-workflow/references/implement-phase.md`'s I.2.b step 1 ancestor-check
branch (cited here, not restated), also writes `failed` with reason
`merge-unverified`, a third additive value of the existing `failed` reason
field, adding no writer.
No other hook, and never the orchestrator directly, appends to `journal.jsonl`
outside this one exception; in particular the Stop hook
(`queue_stop_guard.py`) only reads it and the agent index writer
(`queue_agent_index.py`, next paragraph) never touches it at all.
`workflow.yaml` stays the LLM-managed summary and SSOT; no script or hook
ever writes it. Details: implement-phase.md's Step I.2 "Supporting cast"
section and IMPLEMENTATION.md's Journal contract.
"""

BASE_README_JOURNAL_BULLET = r"""- 進捗の実体は `journal.jsonl`（`launched`/`merged`/`failed` を機械が追記する raw ログ、追記専用で削除されない）。`workflow.yaml` は LLM が管理する要約 SSOT であり、スクリプト・hook が書き込むことはない。同ループの規律違反（起動漏れ・二重起動・失敗の見逃し）は、複数のフェイルオープンなガード hook が機械的に検知するネットとして働く（一覧・詳細: `references/implement-phase.md`）。オーケストレーターが `TaskStop` で implementer を明示的に停止させた場合も、その停止は journal に `failed` イベントとして記録される。オーケストレーターがヘルパー経由で例外的に `failed` を追記するのは、セッション消失を証明できた `launched` 残留（`orphaned`）と、アンカー検証に失敗した `merged` タスク（`merge-unverified`）の 2 ケースのみ（詳細: `references/implement-phase.md`）。
"""

BASE_HELPER_DOCSTRING = r"""record a terminal `failed` event with reason `orphaned`, `stale-launched`,
or `merge-unverified` (SC2', feature-docs/stale-launched-retry-recovery/
IMPLEMENTATION.md; formerly SC2, feature-docs/orphaned-implementer-recovery/
IMPLEMENTATION.md; SC-1, feature-docs/routeback-deferred-findings/
IMPLEMENTATION.md).

This is a narrow write authority, not a general-purpose journal tool: the
`--reason` value is checked against a closed set -- `orphaned`,
`stale-launched` and `merge-unverified` (D5, widened; SC-1, widened again)
-- before the journal is even opened. Widening the set is a deliberate,
reviewable change to that constant, never a side effect of adding a generic
writer.

`merge-unverified` has a DIFFERENT precondition from the other two reasons:
it appends only over a task whose OWN final journal event is `merged` --
never over `launched` -- and it never accepts a launch identity
(`--launch-at` supplied together with it is a usage error, D4). Its sole
caller is the orchestrator's I.2.b step 1 ancestor-check branch in
`em-workflow/references/implement-phase.md` (IMPLEMENTATION.md SC-4 label,
feature-docs/routeback-deferred-findings/IMPLEMENTATION.md); this module
neither restates nor depends on that document's prose.

Usage:
  journal-append-failed.py --journal PATH --task TASKID --reason orphaned
  journal-append-failed.py --journal PATH --task TASKID --reason stale-launched \\
      --launch-at RAW_AT_VALUE
  journal-append-failed.py --journal PATH --task TASKID --reason merge-unverified

Preconditions (never relaxed, never silently repaired):
  - The journal file must already exist. This helper never creates it and
    never creates its parent directory -- an absent file or an absent
    parent directory is reported as an error.
  - The journal path must not be a symbolic link. Opened with O_NOFOLLOW in
    addition to the upfront check, so a symlink planted between the check
    and the open is still refused rather than followed.

Critical section: one exclusive advisory lock (flock) is held on the
journal file itself across BOTH the replay that determines the task's
current final event and the append -- so a concurrent writer (this helper,
or one of the existing `failed`/`launched` writers) can never interleave
with this one (NFR2).

Decision (re-checked independently of the caller, never trusted blindly),
made INSIDE the same lock as the replay:
  For `orphaned` and `stale-launched`:
  - the task's OWN final event is `launched` and no `--launch-at` was
    supplied -> append (today's behaviour, unchanged);
  - the task's OWN final event is `launched`, `--launch-at` was supplied,
    and that event's `at` equals the supplied value (exact string compare,
    never parsed/normalised) -> append;
  - the task's OWN final event is `launched`, `--launch-at` was supplied,
    and that event's `at` differs, is absent, or is not a string -> no
    append; the caller's launch identity no longer matches the journal's;
  - anything else (`merged`, `failed`, no event at all for this task, any
    other event name) -> no append.
  For `merge-unverified` (never accepts `--launch-at`; rejected earlier,
  before the journal is opened -- see below):
  - the task's OWN final event is `merged` -> append exactly one `failed`
    line through the same line builder the other reasons use (only the
    `reason` value differs);
  - anything else (`launched`, `failed`, no event at all for this task, any
    other event name) -> no append; never over `launched`.
This is the fail-safe direction (NFR1): doubt about the task's real state,
or about which launch is being terminated, never produces a write.

`--launch-at` supplied together with `--reason merge-unverified` is a usage
error, decided BEFORE the journal is opened (D4): the new reason has no
launch-identity semantics.

Outcome: one line of JSON on stdout with keys `outcome`
(`appended` | `noop_terminal` | `launch_changed`), `task`, `reason`. Exit 0
for all three decided outcomes. Exit non-zero (and no write) for a usage
error (argparse, the reason check, or the merge-unverified/--launch-at
combination) or an internal error (this module's own diagnostics);
diagnostics go to stderr, never stdout, in either case.
"""

BASE_LAUNCH_STATE_TEXT = (
    BASE_REREAD_BLOCK
    + "\n"
    + BASE_WRITE_STEPS
    + "\n"
    + BASE_EMPTY_WRITE_SET
    + "\n"
    + BASE_EXIT_4_RECOVERY
)
BASE_I2C_RETRY_TEXT = BASE_I2C_RETRY_BULLET + "\n" + BASE_I2C_BATCH_PARAGRAPH


# --- Helpers ----------------------------------------------------------------


def _read_path(path):
    return path.read_text(encoding="utf-8")


def _launch_state_block(text):
    return _slice(text, LAUNCH_STATE_LABEL, END_THE_TURN_LABEL)


def _retry_paragraph(i2c_text):
    """From the label to the next labeled paragraph of Step I.2.c."""
    return _slice(i2c_text, RETRY_PARAGRAPH_LABEL, INFRA_RETRY_LABEL)


def _journal_bullet(text):
    return _slice(text, JOURNAL_BULLET_LABEL, HOOKS_LABEL)


def _stale_caveat(text):
    return _slice(text, STALE_CAVEAT_LABEL, RESUME_LABEL)


def _schema_paragraph(text):
    return _slice(text, SCHEMA_PARAGRAPH_OPENING, SCHEMA_PARAGRAPH_END)


def _readme_bullet(text):
    begin = text.index(README_BULLET_OPENING)
    end = text.find("\n", begin)
    return text[begin:] if end == -1 else text[begin:end]


def _helper_docstring(text):
    return ast.get_docstring(ast.parse(text)) or ""


def _statement_problems(live, statements):
    """Each statement that `live` lacks."""
    return [f"missing: {s}" for s in statements if s not in live]


def _ordered_problems(text, statements):
    positions = [text.find(s) for s in statements]
    if -1 in positions:
        return ["a statement is absent"]
    if positions != sorted(positions):
        return [f"statements out of order: {positions!r}"]
    return []


def _spans(text):
    return [
        _normalize_ws(m.group(1)).strip() for m in re.finditer(r"`([^`]+)`", text)
    ]


class _StatementCase(unittest.TestCase):
    def _assert_statements(self, live, base, statements, anchor):
        """Every statement is in LIVE, is flagged when removed from LIVE, and
        is absent from BASE; ANCHOR is in both LIVE and BASE, so the absence
        from BASE is not a tautology of an unrelated excerpt."""
        self.assertIn(anchor, live)
        self.assertIn(anchor, base)
        for statement in statements:
            with self.subTest(statement=statement):
                self.assertEqual(_statement_problems(live, (statement,)), [])
                forged = live.replace(statement, "")
                self.assertNotEqual(forged, live)
                self.assertEqual(
                    _statement_problems(forged, (statement,)),
                    [f"missing: {statement}"],
                )
                self.assertNotIn(statement, base)

    def _assert_retained(self, live, statements):
        for statement in statements:
            with self.subTest(retained=statement):
                self.assertIn(statement, live)
                forged = live.replace(statement, "")
                self.assertNotEqual(forged, live)
                self.assertNotIn(statement, forged)


# --- AC-3: the set-aside paragraph states the record ------------------------


class TestTask0005AC3SetAsideFailureRecord(_StatementCase):
    """AC-3 (FR5, TS-12), the set-aside paragraph."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.paragraph_raw = _set_aside_paragraph(cls.raw)
        cls.paragraph = _normalize_ws(cls.paragraph_raw)
        cls.base = _normalize_ws(BASE_SET_ASIDE_PARAGRAPH)
        cls.pre3 = _normalize_ws(PRE3_SET_ASIDE_PARAGRAPH)

    def test_paragraph_and_base_excerpt_are_located(self):
        self.assertTrue(self.paragraph.startswith(_normalize_ws(SET_ASIDE_LABEL)))
        self.assertTrue(self.base.startswith(_normalize_ws(SET_ASIDE_LABEL)))

    def test_record_statements_are_stated_and_proved(self):
        self._assert_statements(
            self.paragraph,
            self.base,
            SET_ASIDE_RECORD_STATEMENTS,
            "nothing is retried with other flags",
        )

    def test_the_direct_invocation_statements_are_retired(self):
        """set-aside-launch-prompt-scripts/task0003: the helper invocation and
        the helper's diagnostics left the paragraph with the record mode."""
        for statement in SET_ASIDE_RETIRED_RECORD_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertIn(statement, self.pre3)
                self.assertNotIn(statement, self.paragraph)
                self.assertNotIn(statement, self.base)

    def test_record_statements_come_in_the_stated_order(self):
        self.assertEqual(
            _ordered_problems(self.paragraph, SET_ASIDE_RECORD_STATEMENTS), []
        )

    def test_record_statements_forged_order_is_flagged(self):
        first, second = SET_ASIDE_RECORD_STATEMENTS[0], SET_ASIDE_RECORD_STATEMENTS[5]
        marker = "@@"
        forged = self.paragraph.replace(first, marker).replace(second, first)
        forged = forged.replace(marker, second)
        self.assertNotEqual(forged, self.paragraph)
        self.assertNotEqual(
            _ordered_problems(forged, SET_ASIDE_RECORD_STATEMENTS), []
        )

    def test_the_helper_and_its_reason_are_each_one_code_span(self):
        """The helper and its reason are the record mode's now: the paragraph
        spells neither; the pre-change paragraph held each as one code span;
        the record call line is the one fenced line that records."""
        spans = _spans(self.paragraph)
        self.assertEqual(spans.count(HELPER_SPAN), 0)
        self.assertEqual(spans.count(REASON_SPAN), 0)
        pre = _spans(self.pre3)
        self.assertEqual(pre.count(HELPER_SPAN), 1)
        self.assertEqual(pre.count(REASON_SPAN), 1)
        self.assertEqual(
            _fenced_lines(self.paragraph_raw).count(RECORD_CALL_LINE), 1
        )

    def test_span_matcher_flags_the_base_paragraph(self):
        spans = _spans(self.base)
        self.assertEqual(spans.count(HELPER_SPAN), 0)
        self.assertEqual(spans.count(REASON_SPAN), 0)

    def test_the_helper_is_named_by_the_plugin_root_path_not_a_cwd_relative_one(
        self,
    ):
        """The paragraph names neither the helper nor a plugin-root path: the
        script is resolved per Step I.0 step 4 and no other location is tried."""
        self.assertNotIn("journal-append-failed.py", self.paragraph)
        self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", self.paragraph)
        self.assertIn("`{set_aside_script}` is resolved per Step I.0 step 4", self.paragraph)
        self.assertIn(
            "no other location, a path relative to the current directory "
            "included, is tried",
            self.paragraph,
        )
        self.assertEqual(self.pre3.count("journal-append-failed.py"), 1)

    def test_the_paragraph_adds_no_git_command_and_no_second_mkdir(self):
        """No git span and no mkdir span; the only python3 lines are the two
        call lines of the script."""
        self.assertEqual(retired_span_problems(self.paragraph_raw), [])
        self.assertEqual(
            [
                line
                for line in _fenced_lines(self.paragraph_raw)
                if line.startswith("python")
            ],
            [SET_ASIDE_CALL_LINE, RECORD_CALL_LINE],
        )
        self.assertEqual(
            [s for s in _command_spans(self.paragraph) if s.startswith("python")],
            [],
        )

    def test_the_paragraph_never_passes_a_launch_identity(self):
        """The record call line carries no flag beyond the mode and the three
        identifying arguments; the helper's `--launch-at` is never named."""
        self.assertNotIn("--launch-at", self.paragraph)
        flags = [
            word
            for word in shlex.split(_expand_call_line(RECORD_CALL_LINE))
            if word.startswith("--")
        ]
        self.assertEqual(
            flags, ["--record-failure", "--project-root", "--feature", "--task"]
        )
        self.assertIn("supplying no launch identity", self.pre3)
        self.assertNotIn("supplying no launch identity", self.paragraph)

    def test_the_sentence_that_made_step_a6_the_only_way_back_is_absent(self):
        self.assertNotIn(REMOVED_ONLY_WAY_BACK, self.paragraph)
        self.assertNotIn("selectable again", _normalize_ws(self.raw))

    def test_base_paragraph_holds_the_removed_sentence(self):
        # Non-vacuity of the absence above: the sentence is in the base
        # excerpt, and the excerpt shares an anchor with the live paragraph.
        self.assertIn(REMOVED_ONLY_WAY_BACK, self.base)
        anchor = "The phase report records the task ID"
        self.assertIn(anchor, self.base)
        self.assertIn(anchor, self.paragraph)

    def test_the_paragraph_no_longer_routes_the_retry_through_step_a6(self):
        self.assertNotIn("failed-entry restoration", self.paragraph)
        self.assertNotIn("Step A.6", self.paragraph)

    def test_the_paragraph_stays_one_labeled_paragraph(self):
        self.assertNotIn("\n\n", self.paragraph_raw)
        self.assertEqual(self.raw.count(SET_ASIDE_LABEL), 1)

    def test_the_terminal_case_keeps_the_abort_phase_decision(self):
        self.assertIn(
            "the entry proceeds to the abort phase terminal of Step I.2.c "
            "(implement is set to `failed` with `failed_kind` set to "
            "`decision`)",
            self.paragraph,
        )


class TestTask0005AC3LaunchStateWriteSet(_StatementCase):
    """AC-3 (FR5, TS-12), the launch-state section."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.block = _normalize_ws(_launch_state_block(cls.raw))
        cls.base = _normalize_ws(BASE_LAUNCH_STATE_TEXT)

    def test_set_aside_failed_part_and_its_neighbours_are_stated_and_proved(self):
        self._assert_statements(
            self.block,
            self.base,
            LAUNCH_STATE_STATEMENTS,
            "A partial launch still yields exactly one write set and one commit",
        )

    def test_retained_statements_stay(self):
        self._assert_retained(self.block, LAUNCH_STATE_RETAINED_STATEMENTS)

    def test_the_part_is_one_bullet_next_to_the_other_two(self):
        raw_block = _launch_state_block(self.raw)
        bullets = [
            line.split(":")[0]
            for line in raw_block.split("\n")
            if line.startswith("- **")
        ]
        self.assertEqual(
            bullets,
            [
                "- **in_progress part**",
                "- **failed part**",
                "- **set-aside-failed part**",
            ],
        )

    def test_the_old_two_part_wording_is_gone(self):
        for old in (
            "Both parts go into the one write set",
            "only when both parts are empty",
            "naming every task in the write set, both parts",
            "hold the in_progress part and the failed part together",
        ):
            with self.subTest(old=old):
                self.assertNotIn(old, self.block)
                self.assertIn(old, self.base)

    def test_the_record_is_written_before_the_journal_is_re_read(self):
        paragraph = _normalize_ws(_set_aside_paragraph(self.raw))
        self.assertIn(
            "after the launch loop and before the journal re-read", paragraph
        )
        self.assertIn(
            "after the set-aside failure record of the set-aside paragraph "
            "above has been invoked",
            self.block,
        )

    def test_the_other_parts_are_not_given_the_set_aside_failed_fields(self):
        part = self.block[self.block.index("**set-aside-failed part**"):]
        part = part[: part.index("A selected task outside the write set")]
        self.assertNotIn("`tasks.{T}.status = in_progress`", part)
        self.assertIn("with no `tasks.{T}.branch` and no `tasks.{T}.notes`", part)


# --- AC-4: the retry is the Clean re-attempt --------------------------------


class TestTask0005AC4RetryIsTheCleanReattempt(_StatementCase):
    """AC-4 (FR2, FR4, FR5, TS-13)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.i2c_raw = _i2c_section(cls.raw)
        cls.i2c = _normalize_ws(cls.i2c_raw)
        cls.paragraph = _normalize_ws(_retry_paragraph(cls.i2c_raw))
        cls.base = _normalize_ws(BASE_I2C_RETRY_TEXT)

    def test_retry_statements_are_stated_and_proved(self):
        self._assert_statements(
            self.i2c,
            self.base,
            RETRY_STATEMENTS,
            "Route-back-to-planning is never taken automatically",
        )

    def test_the_retry_paragraph_sits_in_step_i2c_between_its_two_neighbours(self):
        self.assertEqual(self.raw.count(RETRY_PARAGRAPH_LABEL), 1)
        order = [
            self.raw.index(I2C_HEADING),
            self.raw.index(SAME_CAUSE_LABEL),
            self.raw.index(RETRY_PARAGRAPH_LABEL),
            self.raw.index(INFRA_RETRY_LABEL),
            self.raw.index(SUPPORTING_CAST_HEADING),
        ]
        self.assertEqual(order, sorted(order))

    def test_the_retry_paragraph_is_set_off_by_single_blank_lines(self):
        label = self.raw.index(RETRY_PARAGRAPH_LABEL)
        infra = self.raw.index(INFRA_RETRY_LABEL)
        self.assertTrue(self.raw[:label].endswith("handled as before.\n\n"))
        self.assertTrue(
            self.raw[:infra].endswith(
                "`failure_policy.abort_failed_kind` of the output.\n\n"
            )
        )

    def test_the_paragraph_never_names_the_same_worktree_reuse_as_the_retry(self):
        self.assertNotIn("kept worktree", self.paragraph)
        self.assertNotIn("(I.2.a resume guard)", self.paragraph)

    def test_the_existing_retry_and_batch_text_is_unchanged(self):
        self.assertEqual(self.raw.count(BASE_I2C_RETRY_BULLET), 1)
        # The Batch mode paragraph reads the script output now
        # (implement-queue-state-script/task0002); what stays of it is its
        # opener, the abort-phase stop bindings and the retry-consumed record.
        batch = _normalize_ws(_slice(self.raw, BATCH_OPENER, SAME_CAUSE_LABEL))
        for kept in (
            BATCH_OPENER_TEXT,
            "A `decision` value returns control via develop's stop "
            "condition 3, firing on the next Step B iteration reading "
            "`implement: failed`",
            "Route-back-to-planning is never taken automatically.",
            # workflow-transition-script/task0008: the launch op writes the
            # retry-consumed record; the paragraph still says where it lives.
            "The retry-consumed state is tracked per task in `tasks.{T}.notes`",
        ):
            with self.subTest(kept=kept):
                self.assertIn(kept, batch)

    def test_the_resume_guard_bullet_and_the_a6_paragraph_are_byte_identical(self):
        self.assertEqual(self.raw.count(BASE_RETRY_BULLET), 1)
        self.assertEqual(self.raw.count(BASE_A6_PARAGRAPH), 1)

    def test_the_resume_guard_still_holds_exactly_two_top_level_bullets(self):
        guard = _slice(self.raw, RESUME_GUARD_LABEL, SET_ASIDE_LABEL)
        bullets = [l for l in guard.split("\n") if l.startswith("- ")]
        self.assertEqual(len(bullets), 2, bullets)

    def test_step_i2c_still_contains_neither_rework_nor_append(self):
        self.assertNotIn("rework", self.i2c)
        self.assertNotIn("append", self.i2c)

    def test_the_paragraph_adds_no_forced_form_and_no_git_command(self):
        self.assertEqual(_forced_forms_in(self.paragraph), [])
        self.assertEqual(_git_spans(self.paragraph), [])

    def test_the_retry_paragraph_head_and_bullet_name_the_record_mode(self):
        """set-aside-launch-prompt-scripts/task0003: the paragraph cites the
        record mode of the script as the writer of the failure it retries, not
        the set-aside paragraph's own invocation of the helper."""
        pre_head = _normalize_ws(PRE3_RETRY_PARAGRAPH_HEAD)
        self.assertIn(
            "written by Step I.2.a's set-aside paragraph, cited here and not "
            "restated",
            pre_head,
        )
        self.assertNotIn(
            "written by Step I.2.a's set-aside paragraph, cited here and not "
            "restated",
            self.paragraph,
        )
        self.assertIn(RETRY_STATEMENTS[0], self.paragraph)
        self.assertIn(
            "Step I.2.a's set-aside paragraph runs again",
            _normalize_ws(PRE3_RETRY_CLEAN_BULLET),
        )

    def test_the_paragraph_leaves_the_failed_kind_rule_to_the_abort_rule(self):
        # The paragraph names no value of its own: the abort phase writes the
        # `failure_policy.abort_failed_kind` the script reports.
        self.assertIn(
            "The `failed_kind` the abort phase writes is "
            "`failure_policy.abort_failed_kind` of the output",
            self.paragraph,
        )
        self.assertNotIn("`failed_kind` for such a task is", self.paragraph)


# --- AC-5: the one helper exception names the new reason --------------------


class TestTask0005AC5WriterExceptionWording(_StatementCase):
    """AC-5 (FR5, TS-12)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.journal_bullet = _normalize_ws(_journal_bullet(cls.raw))
        cls.stale_caveat = _normalize_ws(_stale_caveat(cls.raw))
        cls.schema_raw = _read_path(WORKFLOW_SCHEMA_PATH)
        cls.schema = _normalize_ws(_schema_paragraph(cls.schema_raw))
        cls.readme_raw = _read_path(README_PATH)
        cls.readme = _readme_bullet(cls.readme_raw)
        cls.helper_raw = _read_path(HELPER_PATH)
        cls.docstring = _normalize_ws(_helper_docstring(cls.helper_raw))

    def test_journal_bullet_names_the_reason_and_its_caller(self):
        self._assert_statements(
            self.journal_bullet,
            _normalize_ws(BASE_JOURNAL_BULLET),
            JOURNAL_BULLET_STATEMENTS,
            "The raw log is never rewritten or deleted",
        )
        self._assert_retained(self.journal_bullet, JOURNAL_BULLET_RETAINED_STATEMENTS)

    def test_journal_bullet_keeps_one_exception_and_adds_no_writer(self):
        self.assertEqual(self.journal_bullet.count("narrowly-scoped exception"), 1)
        for wording in JOURNAL_BULLET_FORBIDDEN_WORDING:
            with self.subTest(wording=wording):
                self.assertNotIn(wording, self.journal_bullet)

    def test_stale_launched_caveat_names_the_reason_in_the_one_exception(self):
        self._assert_statements(
            self.stale_caveat,
            _normalize_ws(BASE_STALE_LAUNCHED_CAVEAT),
            STALE_CAVEAT_STATEMENTS,
            "A fifth mechanism closes",
        )
        self._assert_retained(self.stale_caveat, STALE_CAVEAT_RETAINED_STATEMENTS)

    def test_stale_launched_caveat_still_has_one_sole_exception_sentence(self):
        self.assertEqual(self.stale_caveat.count("is the sole exception to"), 1)

    def test_workflow_schema_names_the_reason_in_the_journal_writer_paragraph(self):
        self._assert_statements(
            self.schema,
            _normalize_ws(BASE_SCHEMA_JOURNAL_PARAGRAPH),
            SCHEMA_STATEMENTS,
            "No other hook, and never the orchestrator directly",
        )
        self._assert_retained(self.schema, SCHEMA_RETAINED_STATEMENTS)

    def test_workflow_schema_keeps_one_exception(self):
        self.assertEqual(self.schema.count("narrowly-scoped"), 1)
        self.assertEqual(self.schema.count("outside this one exception"), 1)

    def test_readme_sentence_names_the_third_case(self):
        base = BASE_README_JOURNAL_BULLET.strip()
        for statement in README_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertIn(statement, self.readme)
                self.assertNotIn(statement, base)
        for statement in README_REMOVED_STATEMENTS:
            with self.subTest(removed=statement):
                self.assertNotIn(statement, self.readme)
                self.assertIn(statement, base)
        self._assert_retained(self.readme, README_RETAINED_STATEMENTS)
        self.assertIn("（`orphaned`）", base)

    def test_helper_docstring_names_the_reason_and_its_caller(self):
        self._assert_statements(
            self.docstring,
            _normalize_ws(BASE_HELPER_DOCSTRING),
            HELPER_DOCSTRING_STATEMENTS,
            "This is a narrow write authority, not a general-purpose journal "
            "tool",
        )

    def test_the_pre_change_citations_named_the_set_aside_paragraph_as_the_caller(
        self,
    ):
        """set-aside-launch-prompt-scripts/task0003: each of the five sites
        now names the record mode of the script as the caller; the pre-change
        clause of each named the set-aside paragraph (or its handling) and is
        gone from the live text."""
        sites = (
            ("journal bullet", PRE3_JOURNAL_BULLET_CLAUSE, self.journal_bullet,
             "and by Step I.2.a's set-aside paragraph (cited there, not restated)"),
            ("stale caveat", PRE3_CAVEAT_CLAUSE, self.stale_caveat,
             "also covers Step I.2.a's set-aside paragraph's `set-aside-failed` invocation"),
            ("schema paragraph", PRE3_SCHEMA_CLAUSE, self.schema,
             "invoked only from `em-workflow/references/implement-phase.md`'s Step I.2.a set-aside paragraph"),
            ("helper docstring", PRE3_HELPER_DOCSTRING_CLAUSE, self.docstring,
             "Its sole caller is the orchestrator's Step I.2.a set-aside failure handling in"),
        )
        for name, clause, live, old in sites:
            with self.subTest(site=name):
                self.assertIn(old, _normalize_ws(clause))
                self.assertNotIn(old, live)
                self.assertIn("`em-workflow/scripts/set-aside-task.py`", live)

    def test_helper_docstring_does_not_restate_the_documents_prose(self):
        self.assertIn(
            "this module neither restates nor depends on that document's prose",
            self.docstring,
        )

    def test_no_document_adds_a_writer(self):
        for name, text in (
            ("journal bullet", self.journal_bullet),
            ("stale caveat", self.stale_caveat),
            ("schema paragraph", self.schema),
        ):
            with self.subTest(document=name):
                self.assertIn("adding no writer", text)
        self.assertEqual(self.journal_bullet.count("adding no writer"), 1)


# --- AC-6: retained statements and the matcher proofs -----------------------


class TestTask0005AC6RetainedAndProved(_StatementCase):
    """AC-6 (FR5, TS-5, TM-1)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.paragraph = _normalize_ws(_set_aside_paragraph(cls.raw))

    def test_the_paragraph_keeps_its_message_is_data_and_nothing_forced_statements(
        self,
    ):
        """What the paragraph keeps word for word is "nothing is retried with
        other flags"; the other three statements are reworded in the script's
        vocabulary and pinned as such (TestAC3SetAsideFailure)."""
        self._assert_retained(self.paragraph, SET_ASIDE_RETAINED_STATEMENTS)
        for old, new in REWORDED_STATEMENTS:
            with self.subTest(statement=new):
                self._assert_retained(self.paragraph, (new,))
                self.assertNotIn(old, self.paragraph)

    def test_the_retained_statements_are_in_the_base_excerpt_too(self):
        base = _normalize_ws(BASE_SET_ASIDE_PARAGRAPH)
        for statement in SET_ASIDE_RETAINED_STATEMENTS:
            with self.subTest(statement=statement):
                self.assertIn(statement, base)
        for old, _new in REWORDED_STATEMENTS:
            with self.subTest(reworded=old):
                self.assertIn(old, base)

    def test_the_paragraph_still_names_no_forced_or_alternative_command(self):
        self.assertEqual(_forced_forms_in(self.paragraph), [])
        rest = _without_the_no_forced_sentence(_set_aside_paragraph(self.raw))
        for word in ("--force", "-f ", "-D", "-M"):
            with self.subTest(word=word):
                self.assertNotIn(word, rest)

    def test_the_forced_form_matcher_still_flags_a_forged_forced_command(self):
        forged = self.paragraph + ' Then run `git branch -D "em-workflow/{feature}/{T}"`.'
        self.assertNotEqual(_forced_forms_in(forged), [])

    def test_the_command_matcher_still_flags_an_extra_git_command_in_the_paragraph(
        self,
    ):
        forged = self.paragraph + ' Then run `git worktree remove "$WT_ROOT/{T}"`.'
        self.assertNotEqual(retired_span_problems(forged), [])
        self.assertNotEqual(command_problems(forged), [])


# --- AC-7: hygiene of the changed documents ---------------------------------


class TestTask0005AC7DocumentHygiene(unittest.TestCase):
    """AC-7 (NFR1, NFR4, TS-9, TM-4): no absolute home-directory path and no
    Notion URL in the changed documents and in the helper's docstring. For
    README.md the changed text is the one journal bullet: the README's
    gitleaks section legitimately shows `/home/...` example patterns, which
    this task neither adds nor changes."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {
            "implement-phase.md": _read(),
            "workflow-schema.md": _read_path(WORKFLOW_SCHEMA_PATH),
            "README.md journal bullet": _readme_bullet(_read_path(README_PATH)),
            "journal-append-failed.py docstring": _helper_docstring(
                _read_path(HELPER_PATH)
            ),
        }

    def test_no_changed_document_holds_a_home_path_or_a_notion_url(self):
        for name, text in self.texts.items():
            with self.subTest(document=name):
                self.assertEqual(_hygiene_problems(text), [])

    def test_hygiene_matcher_flags_a_forged_path_and_url_in_each_document(self):
        for name, text in self.texts.items():
            with self.subTest(document=name):
                self.assertNotEqual(
                    _hygiene_problems(text + "\n/home/someone/.claude"), []
                )
                self.assertNotEqual(
                    _hygiene_problems(text + "\nhttps://www." + "notion" + ".so/x"), []
                )


# --- Non-vacuity guards for the task0005 excerpts ---------------------------


class TestTask0005BaseExcerptGuards(unittest.TestCase):
    """Each base excerpt is non-empty, starts at its own label and shares a
    retained anchor with the live document, so no negative proof above can
    pass on an excerpt that came from somewhere else."""

    @classmethod
    def setUpClass(cls):
        cls.live = _normalize_ws(_read())

    def test_set_aside_excerpt(self):
        base = _normalize_ws(BASE_SET_ASIDE_PARAGRAPH)
        self.assertTrue(base.startswith(_normalize_ws(SET_ASIDE_LABEL)))
        self.assertIn("nothing is retried with other flags", base)
        self.assertIn("nothing is retried with other flags", self.live)
        self.assertIn("The phase report lists the name of every branch", base)
        self.assertNotIn("The phase report lists the name of every branch", self.live)

    def test_pre_change_excerpts(self):
        """set-aside-launch-prompt-scripts/task0003: each PRE3 excerpt starts
        at its own label or opening and shares a retained anchor with the live
        document, so no retired-statement proof runs on foreign text."""
        for name, excerpt, opening, anchor in (
            ("set-aside paragraph", PRE3_SET_ASIDE_PARAGRAPH,
             SET_ASIDE_LABEL, "nothing is retried with other flags"),
            ("clean bullet", PRE3_CLEAN_BULLET,
             CLEAN_BULLET_OPENING, "`git worktree add -b` above"),
            ("cleanup sentence", PRE3_I2C_CLEANUP,
             CLEANUP_OPENING, LEFTOVER_PHRASE),
            ("retry head", PRE3_RETRY_PARAGRAPH_HEAD,
             RETRY_PARAGRAPH_LABEL, "has no kept implementer worktree to reuse"),
            ("retry bullet", PRE3_RETRY_CLEAN_BULLET,
             "- `retry_mode` `clean` selects", "never the same-worktree reuse"),
        ):
            with self.subTest(excerpt=name):
                normalized = _normalize_ws(excerpt).strip()
                self.assertTrue(normalized.startswith(opening), normalized[:60])
                self.assertIn(anchor, normalized)
                self.assertIn(anchor, self.live)
        for name, excerpt in (
            ("journal clause", PRE3_JOURNAL_BULLET_CLAUSE),
            ("caveat clause", PRE3_CAVEAT_CLAUSE),
            ("schema clause", PRE3_SCHEMA_CLAUSE),
            ("helper docstring clause", PRE3_HELPER_DOCSTRING_CLAUSE),
        ):
            with self.subTest(excerpt=name):
                self.assertIn("set-aside", _normalize_ws(excerpt))
                self.assertNotIn("set-aside-task.py", excerpt)

    def test_launch_state_excerpt(self):
        base = _normalize_ws(BASE_LAUNCH_STATE_TEXT)
        self.assertTrue(base.startswith(_normalize_ws(LAUNCH_STATE_LABEL)))
        for anchor in (
            "A partial launch still yields exactly one write set and one commit",
            "**Empty write set**",
            "**exit 4**",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, base)
                self.assertIn(anchor, self.live)

    def test_retry_excerpt(self):
        base = _normalize_ws(BASE_I2C_RETRY_TEXT)
        self.assertTrue(base.startswith("- **retry**"))
        self.assertIn("Route-back-to-planning is never taken automatically", base)
        self.assertIn("Route-back-to-planning is never taken automatically", self.live)
        # workflow-transition-script/task0008: the base excerpt holds the old
        # last sentence; the live document states the launch op writes it.
        self.assertIn("Track the retry-consumed state per task in `tasks.{T}.notes`", base)
        self.assertNotIn(
            "Track the retry-consumed state per task in `tasks.{T}.notes`", self.live
        )
        self.assertIn(
            "The retry-consumed state is tracked per task in `tasks.{T}.notes`",
            self.live,
        )

    def test_journal_bullet_and_stale_caveat_excerpts(self):
        bullet = _normalize_ws(BASE_JOURNAL_BULLET)
        caveat = _normalize_ws(BASE_STALE_LAUNCHED_CAVEAT)
        self.assertTrue(bullet.startswith(JOURNAL_BULLET_LABEL))
        self.assertTrue(caveat.startswith(STALE_CAVEAT_LABEL))
        for excerpt, anchor in (
            (bullet, "The raw log is never rewritten or deleted"),
            (caveat, "A fifth mechanism closes"),
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, excerpt)
                self.assertIn(anchor, self.live)

    def test_schema_readme_and_helper_excerpts(self):
        schema_live = _normalize_ws(_read_path(WORKFLOW_SCHEMA_PATH))
        schema = _normalize_ws(BASE_SCHEMA_JOURNAL_PARAGRAPH)
        self.assertTrue(schema.startswith(SCHEMA_PARAGRAPH_OPENING))
        self.assertIn("No other hook, and never the orchestrator directly", schema)
        self.assertIn("No other hook, and never the orchestrator directly", schema_live)
        readme_live = _read_path(README_PATH)
        self.assertTrue(BASE_README_JOURNAL_BULLET.startswith(README_BULLET_OPENING))
        self.assertIn("（詳細: `references/implement-phase.md`）。", BASE_README_JOURNAL_BULLET)
        self.assertIn("（詳細: `references/implement-phase.md`）。", readme_live)
        helper_live = _normalize_ws(_helper_docstring(_read_path(HELPER_PATH)))
        helper = _normalize_ws(BASE_HELPER_DOCSTRING)
        self.assertIn("This is a narrow write authority", helper)
        self.assertIn("This is a narrow write authority", helper_live)
        self.assertNotIn("set-aside-failed", helper)
        self.assertNotIn("set-aside-failed", schema)
        self.assertNotIn("set-aside-failed", BASE_README_JOURNAL_BULLET)

    def test_every_excerpt_holds_no_set_aside_failed_record_wording(self):
        for name, excerpt in (
            ("set-aside paragraph", BASE_SET_ASIDE_PARAGRAPH),
            ("launch-state text", BASE_LAUNCH_STATE_TEXT),
            ("retry text", BASE_I2C_RETRY_TEXT),
            ("journal bullet", BASE_JOURNAL_BULLET),
            ("stale caveat", BASE_STALE_LAUNCHED_CAVEAT),
        ):
            with self.subTest(excerpt=name):
                self.assertNotIn("set-aside-failed", excerpt)
                self.assertNotIn("set-aside failure record", excerpt)


if __name__ == "__main__":
    unittest.main()
