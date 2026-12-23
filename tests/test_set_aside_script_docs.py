"""Tests for task0003 (set-aside-launch-prompt-scripts): Step I.2.a's Resume
guard and set-aside paragraph, Step I.2.c's route-back cleanup and the
journal-writer citations of `em-workflow/references/implement-phase.md`,
`em-workflow/references/workflow-schema.md` and
`em-workflow/scripts/journal-append-failed.py` read as calls of
`em-workflow/scripts/set-aside-task.py` plus the decisions the orchestrator
keeps (IMPLEMENTATION.md SC-1 to SC-3, SC-5 to SC-7, D2, D4).

Call lines (SC-6). The set-aside paragraph holds two fenced lines and the
Resume guard holds one:

    python3 {set_aside_script} --project-root {project_root} --feature {feature} --task {T}
    python3 {set_aside_script} --record-failure --project-root {project_root} --feature {feature} --task {T}
    python3 {set_aside_script} --observe --project-root {project_root} --feature {feature} --task {T}

The script is named only through `{set_aside_script}`, which stands for the
script's absolute path resolved per Step I.0 step 4. When a line runs,
`{set_aside_script}` is replaced by that resolved path and the other three
placeholders by the validated literal values, and each substituted value is
first escaped for the shell as one whole argument: single-quoted, an embedded
single quote written as close-quote, escaped quote, open-quote. No
placeholder, unescaped `$` or brace is left on the line that runs.

Covers task0003 Acceptance Criteria
(feature-docs/set-aside-launch-prompt-scripts/tasks/task0003.md):

- AC-1 (FR5, TS-11): the Resume guard states the observe-mode call, routes
  `both_present` true to the Retry on the same worktree bullet and
  everything else to the Clean re-attempt bullet; the Clean bullet runs the
  set-aside mode and re-creates with `git worktree add -b` only when the
  result is not `failed`; the Step A.6 paragraph is byte-identical to the
  base commit; the matchers fail on the verbatim pre-change Resume guard
  (TestAC1ResumeGuard).
- AC-2 (FR4, TS-11, TM-11): the set-aside paragraph holds the set-aside call
  line, the terminal-or-not rule and the record-mode call line placed after
  the launch loop and before the journal re-read with its three outcome
  branches; it holds no `git rev-parse --verify`, `mkdir -p`,
  `git worktree move` or `git branch -m` span and no direct
  `journal-append-failed.py` invocation; the matchers fail on the verbatim
  pre-change paragraph (TestAC2SetAsideParagraph).
- AC-3 (FR6, TS-11, TM-11): the I.2.c route-back cleanup runs the set-aside
  mode for each task just reset, records a `failed` result with the task ID,
  `failed_op` and `git_message` in the phase report, continues with the other
  tasks and runs no record mode; route-back commit, cleanup and end-of-phase
  report keep their document order; I.2.c holds no `git worktree move` or
  `git branch -m` span (TestAC3RouteBackCleanup).
- AC-4 (NFR1, TM-7, TM-8): the shortened Step I.2.a and I.2.c text states
  that no forced operation (`--force`, `-f`, `-D`, `-M`, `worktree remove`
  each named) and no other git command runs in place of the script on any
  result or when the script cannot be resolved, and that `git_message` and
  `error` are data whose named commands are not run; a copy with either
  statement removed fails (TestAC4NoForcedOperation).
- AC-5 (FR9, TS-11): the five citation sites name the record mode of
  `set-aside-task.py` as the caller; none names the set-aside paragraph as
  the direct invoker of the helper; the writer set of workflow-schema.md is
  still the same five names; the helper differs from the base commit only
  inside its module docstring (TestAC5Citations).
- AC-6 (NFR4, TS-12, TM-9, TM-10): each of the three call lines, expanded
  with sample values and with values holding a space, a quote, a backtick,
  `$HOME`, `$(...)` and a newline, each escaped as one whole argument, splits
  into exactly the intended words, leaves no placeholder, unescaped `$` or
  brace, and passes `destructive-guard.py` and `interpreter-mismatch-guard.py`
  with `CLAUDE_BATCH` removed and set; the prose states resolution per Step
  I.0 step 4 and that no other location is tried (TestAC6CallLines).
- AC-7 (TS-11): the existing tests that pinned the replaced prose were
  re-pinned in their own modules; this module holds the shared negative
  proofs and the slice rules of IMPLEMENTATION.md D2 (TestAC7SliceRules).

This module reads `em-workflow/references/implement-phase.md`,
`em-workflow/references/workflow-schema.md` and
`em-workflow/scripts/journal-append-failed.py`, and runs the repository
copies of `em-workflow/hooks/destructive-guard.py` and
`em-workflow/hooks/interpreter-mismatch-guard.py` as child processes. It does
not need `em-workflow/scripts/set-aside-task.py` to exist (the repository
copy value set uses its path only as a string), does not run it, writes no
files, and does not import from, and is not imported by, any other test
module.

Prose assertions compare whitespace-normalized text; byte-identity
assertions (the Step A.6 paragraph) compare the raw text. The two are never
mixed in one assertion. Every matcher asserting NEW wording is paired with a
negative proof against a verbatim pre-change copy of the text, captured from
the base revision (commit d93b70a1f26094e85ede4b9f850d614fb744da0d) and never
reconstructed, plus a non-vacuity guard proving the copy is itself the old
text.

Slices follow IMPLEMENTATION.md D2: the Resume guard region ends at the
set-aside label, the set-aside paragraph ends at the blank line that closes
it, and no slice of this module starts or ends at a label that task0004
owns.

Value sets of the expansion (AC-6). Sample values are the ones
`tests/test_protocol_git_ops_pass_destructive_guard.py` defines:
`{root}` = `/home/user`, feature `some-feature`, task `task0001`.

- the sample set: the script under the module's sample plugin root, the
  sample project root, feature and task;
- the repository copy: the absolute path of `em-workflow/scripts/set-aside-task.py`
  in this repository, with the sample project root, feature and task;
- shell-special paths: for the script path and for the project root in turn,
  a value holding a space, a single quote, a double quote, a backtick, `$` (a
  variable form, a brace form, a command-substitution form), a newline, and
  every one of them together. The feature and task values stay the sample
  ones, since Step I.0 step 2 admits nothing else for them.

An expanded line is correct when no placeholder is left (nothing outside the
escaped values holds `$` or a brace) and splitting it by POSIX shell word
rules (standard library) yields exactly the intended words, each value
recovered exactly as given.

Guard invocation: the current Python interpreter, the repository copy of the
guard, stdin = one JSON object with `tool_name` `Bash` and
`tool_input.command` set to the expanded call line (no `cwd` key; a value
with a newline travels inside that JSON). "Passes" means exit status 0 and a
verdict that is neither `ask` nor `deny` (`allow` and no output both pass).
"""

import ast
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
HELPER_PATH = PLUGIN_ROOT / "scripts" / "journal-append-failed.py"
DESTRUCTIVE_GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"
INTERPRETER_GUARD_PATH = PLUGIN_ROOT / "hooks" / "interpreter-mismatch-guard.py"
GUARD_PATHS = {
    "destructive-guard.py": DESTRUCTIVE_GUARD_PATH,
    "interpreter-mismatch-guard.py": INTERPRETER_GUARD_PATH,
}

# --- Anchors (IMPLEMENTATION.md SC-7, D2) -------------------------------------

RESUME_GUARD_LABEL = "**Resume guard**"
SET_ASIDE_LABEL = "**Set-aside of a task's worktree and branch**"
RETRY_LABEL = "**Retry of a set-aside failure**"
I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast: journal, hooks, resume"
RETAINED_RETRY_BULLET_OPEN = '- Retry on the same worktree (user chose "retry" in I.2.c):'
RETAINED_CLEAN_BULLET_OPEN = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep):"
)
# Labels task0004 owns (D2): the set-aside paragraph never names them.
TASK4_LABELS = (
    "**Launch prompt**",
    "**Canonical worktree path**",
    "**Control-character check**",
    "**Plan-path check**",
)

# --- Call lines (SC-6) --------------------------------------------------------

SCRIPT_PLACEHOLDER = "{set_aside_script}"
PLACEHOLDERS = (SCRIPT_PLACEHOLDER, "{project_root}", "{feature}", "{T}")
_TAIL = "--project-root {project_root} --feature {feature} --task {T}"
SET_ASIDE_CALL_LINE = f"python3 {{set_aside_script}} {_TAIL}"
RECORD_CALL_LINE = f"python3 {{set_aside_script}} --record-failure {_TAIL}"
OBSERVE_CALL_LINE = f"python3 {{set_aside_script}} --observe {_TAIL}"
# (label, call line, the mode flag the line carries, if any)
CALL_LINES = (
    ("set-aside", SET_ASIDE_CALL_LINE, None),
    ("record", RECORD_CALL_LINE, "--record-failure"),
    ("observe", OBSERVE_CALL_LINE, "--observe"),
)
PLUGIN_ROOT_FORM_PREFIX = "${CLAUDE_PLUGIN_ROOT}/scripts/"

# Sample values (see the module docstring).
SAMPLE_ROOT = "/home/user"
SAMPLE_PROJECT_ROOT = f"{SAMPLE_ROOT}/project"
SAMPLE_FEATURE = "some-feature"
SAMPLE_TASK = "task0001"
SAMPLE_PLUGIN_ROOT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
)
SAMPLE_SCRIPT = f"{SAMPLE_PLUGIN_ROOT}/scripts/set-aside-task.py"
# The repository's own location: only its path is used, as a string.
REPO_SCRIPT = str(PLUGIN_ROOT / "scripts" / "set-aside-task.py")


def _read(path=IMPLEMENT_PHASE_PATH):
    return path.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse every whitespace run (line-wrap newlines included) to one
    space, so a prose assertion never depends on where a line wraps."""
    return re.sub(r"\s+", " ", text).strip()


# --- Regions -----------------------------------------------------------------


def _resume_guard_region(text):
    """From the Resume guard label to the set-aside label."""
    start = text.index(RESUME_GUARD_LABEL)
    end = text.index(SET_ASIDE_LABEL, start)
    return text[start:end]


def _set_aside_paragraph(text):
    """From the set-aside label to the blank line that closes the paragraph
    (D2); never to a task0004 label."""
    start = text.index(SET_ASIDE_LABEL)
    end = text.find("\n\n", start)
    if end == -1:
        end = len(text)
    return text[start:end]


def _i2a_section(text):
    start = text.index(I2A_HEADING)
    return text[start : text.index(I2B_HEADING, start)]


def _i2c_section(text):
    start = text.index(I2C_HEADING)
    return text[start : text.index(SUPPORTING_CAST_HEADING, start)]


I2C_CLEANUP_START = "Only once the result's `committed` is true, clean up"
I2C_CLEANUP_END = "A task whose merge already moved the integration branch's ref"


def _i2c_cleanup_region(text):
    """The route-back cleanup sentences of I.2.c, whitespace-normalized: from
    the clean-up sentence to the merged-but-unjournaled residual."""
    section = _normalize_ws(_i2c_section(text))
    start = section.index(I2C_CLEANUP_START)
    end = section.index(I2C_CLEANUP_END, start)
    return section[start:end]


# --- Fenced blocks, code spans -----------------------------------------------

_FENCE_RE = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)
_CODE_SPAN_RE = re.compile(r"`([^`]+)`", re.DOTALL)


def _fenced_blocks(region):
    """Each fenced block's body, as a list of its non-blank lines. Only the
    layout indentation is removed: the rest of a line is kept as written, so
    a comparison with a call line is byte for byte."""
    return [
        [line.lstrip() for line in m.group(1).split("\n") if line.strip()]
        for m in _FENCE_RE.finditer(region)
    ]


def _fenced_lines(region):
    return [line for block in _fenced_blocks(region) for line in block]


def _inline_code_spans(region):
    """Inline code spans, outside fenced blocks."""
    masked = _FENCE_RE.sub(lambda m: " " * len(m.group(0)), region)
    return [_normalize_ws(m.group(1)) for m in _CODE_SPAN_RE.finditer(masked)]


def _call_line_candidates(region):
    """Fenced lines whose first word is `python3` and that hold
    `{set_aside_script}`."""
    return [
        line
        for line in _fenced_lines(region)
        if line.split()[:1] == ["python3"] and SCRIPT_PLACEHOLDER in line
    ]


def _relative_script_namings(text):
    """Offsets of every `set-aside-task.py` in TEXT named by a path relative
    to the current directory. Accepted: the occurrence written as
    `${CLAUDE_PLUGIN_ROOT}/scripts/set-aside-task.py`, the repository path
    `em-workflow/scripts/set-aside-task.py` and the bare file name."""
    offsets = []
    for m in re.finditer(r"set-aside-task\.py", text):
        before = text[: m.start()]
        if before.endswith(PLUGIN_ROOT_FORM_PREFIX):
            continue
        if before.endswith("em-workflow/scripts/") and not before.endswith(
            "/em-workflow/scripts/"
        ):
            continue
        if before.endswith(("/", "\\")):
            offsets.append(m.start())
    return offsets


# --- Verbatim pre-change excerpts (base revision) ---------------------------
# Captured with `git show d93b70a1f26094e85ede4b9f850d614fb744da0d:<path>` for the
# three files of this task and never reconstructed.

PRE_CHANGE_RESUME_GUARD = (
    '**Resume guard**: before running `git worktree add -b` for task T, check\n'
    'whether `em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist (this\n'
    'happens on re-entry after a prior failed/interrupted run whose worktree was\n'
    'kept for diagnosis per I.2.c, or an in-flight retry). This guard also routes\n'
    'a failed task selected for retry, by any of the three retry routes: the\n'
    'interactive retry of Step I.2.c, the single automatic retry of batch mode\n'
    '(`implement.failed-task`) and the retry after an infra auto-resume; each\n'
    'route\'s "kept worktree" wording is read through this rule. For such a task,\n'
    'before the worktree creation command runs, observe both sides with the\n'
    'definitions of the set-aside paragraph below: the worktree side is present\n'
    'when an entry exists at `$WT_ROOT/{T}`, and the branch side is present when\n'
    '`refs/heads/em-workflow/{feature}/{T}` resolves. The task is partial when\n'
    'either side is absent; a partial task is in one of three states: only the\n'
    'branch remains, only the worktree remains, or both are missing. The decision\n'
    "reads the observed state at retry time, not the journal's failure reason. A\n"
    'partial task is retried by the Clean re-attempt bullet below and never by\n'
    'reusing the same worktree: the set-aside paragraph below sets aside only the\n'
    'side that remains (nothing, when neither side remains), and only when that\n'
    'set-aside had no failure are the worktree and branch re-created from the\n'
    'current integration branch with the `git worktree add -b` above, after which a\n'
    'fresh implementer is launched. A set-aside failure follows the set-aside\n'
    'paragraph below as written there. A failed task with both sides present is\n'
    'retried as before, by the Retry on the same worktree bullet below; this does\n'
    'not override the paragraph of Step I.2.c on the retry of a set-aside failure,\n'
    'which sends its own task to the Clean re-attempt bullet. Do NOT run\n'
    '`git worktree add -b` blindly when either side already exists:\n'
    '- Retry on the same worktree (user chose "retry" in I.2.c): reuse the\n'
    '  existing worktree as-is and re-launch the implementer against it.\n'
    '- Clean re-attempt (fresh implementer, no prior branch state to keep): first\n'
    '  set T aside by the set-aside paragraph below, then, only when that set-aside\n'
    '  had no failure, recreate the worktree and branch from the current\n'
    '  integration branch with the `git worktree add -b` above.\n'
    '\n'
)

PRE_CHANGE_A6_PARAGRAPH = (
    'A task restored by the failed-entry restoration of `skills/develop/SKILL.md`\n'
    'Step A.6 (`## Step A.6: failed からの入口`) reuses its kept worktree and\n'
    'branch as they are: the first bullet above applies to it, the second never\n'
    'does, and uncommitted changes in that worktree are not discarded.\n'
    '\n'
)

PRE_CHANGE_SET_ASIDE_PARAGRAPH = (
    "**Set-aside of a task's worktree and branch**: Step I.2.a's Clean re-attempt\n"
    "bullet above and Step I.2.c's route-back cleanup set task T aside by this\n"
    'paragraph and by no other procedure; no operation in it is forced and none\n'
    'deletes anything. It applies when at least one of two sources is present: the\n'
    'worktree source, present when an entry exists at `$WT_ROOT/{T}`, and the\n'
    'branch source, present when `refs/heads/em-workflow/{feature}/{T}` resolves.\n'
    'When neither is present there is nothing to set aside and no step below runs.\n'
    'Otherwise run these steps in this order. Before the first step, run the parent\n'
    'check: when an entry exists at `$WT_ROOT/retired` and that entry is a symbolic\n'
    'link (whatever it points at, a link to a directory and a dangling link\n'
    'included) or is not a directory, the set-aside of T stops at the parent check,\n'
    'so `{n}` is not chosen, the parent directory is not created and nothing is\n'
    'moved or renamed; an absent entry passes the check (the parent directory step\n'
    'below creates it). The parent check is not a git command and adds none. First,\n'
    'choose `{n}`: the smallest integer of at least 1 for which the ref check\n'
    '`git rev-parse --verify --quiet "refs/heads/em-workflow/{feature}/retired/{T}-{n}"`\n'
    'exits non-zero (that non-zero exit is the expected answer, not a failure) and\n'
    'for which no file, directory or symbolic link exists at\n'
    '`$WT_ROOT/retired/{T}-{n}`; `{n}` is chosen afresh for every set-aside.\n'
    'Second, create the parent directory with `mkdir -p "$WT_ROOT/retired"` (an\n'
    'existing directory is not an error; the parent check has already ruled out a\n'
    'symbolic link or a non-directory at that path; the worktree move does not\n'
    'create a missing parent directory). Third, only when the worktree source is\n'
    'present, move the worktree with\n'
    '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`. Fourth, only\n'
    'when the branch source is present, rename the branch, with the same `{n}`, with\n'
    '`git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`.\n'
    'A source that an earlier, interrupted set-aside already set aside is absent,\n'
    'so only the remaining source moves, the moved one is not touched again, and\n'
    '`{n}` is chosen afresh. At the first operation among the second to the fourth\n'
    'that exits non-zero, the set-aside of T stops there: no later operation runs,\n'
    'nothing is retried with other flags, no forced operation and no other git\n'
    'command is run in its place, and T is not re-created in that entry. A failed\n'
    'parent check is a set-aside failure handled exactly like a failed operation:\n'
    'the set-aside of T stops at the parent check, no later step runs, no forced\n'
    'operation and no other command is run in its place, and T is not re-created in\n'
    'that entry; everything this paragraph says below about a failed operation\n'
    'applies to it, with the failed operation named as the parent check and the\n'
    "reason the check failed standing in for git's message. In Step I.2.a that\n"
    "means T is dropped from this entry's selected tasks before the Canonical\n"
    'worktree path step: no worktree is created and no implementer is\n'
    'launched for it, and the entry proceeds for the other selected tasks. In Step\n'
    "I.2.a, whether the failure is terminal is decided after the entry's launch\n"
    'loop. The failure is terminal when no task was launched in this entry (no\n'
    '`launched` event appended after the selection-time replay, that is, no task\n'
    'whose `tasks.{T}.last_launched_line` in a queue state script run made after\n'
    "the launch loop is greater than the entry's selection-time extent, as the\n"
    'launch-state section below states) and no task is in flight: the entry\n'
    'proceeds to the abort phase terminal of Step I.2.c (implement is set to\n'
    '`failed` with `failed_kind` set to `decision`), reports the task ID, the\n'
    "failed operation and git's message, and returns control to the user, and\n"
    'nothing is recorded in the journal; it does not wait for a completion\n'
    'notification that cannot arrive.\n'
    'Otherwise, when another task is launched in this entry or still running, the\n'
    'entry continues as above, and the failure is recorded so that the stop hook\n'
    '(`queue_stop_guard.py`), which reads only the journal and `tasks.{T}.status`\n'
    'in `workflow.yaml`, does not treat T as an unlaunched task and does not\n'
    'demand its launch again. For each such T, after the launch loop and before\n'
    'the journal re-read of the launch-state section below, invoke\n'
    '`${CLAUDE_PLUGIN_ROOT}/scripts/journal-append-failed.py` (resolved per Step\n'
    'I.0 step 4) exactly once, with the task ID and\n'
    '`--reason set-aside-failed`, supplying no launch identity. When its outcome\n'
    'is `appended`, T is in the set-aside-failed part of the launch-state write\n'
    'set below, so `tasks.{T}.status` is set to `failed` in that same single write\n'
    'set and launch-state commit. Any other outcome, a non-zero exit, or a helper\n'
    'that cannot be resolved (no other location, in particular no cwd-relative\n'
    'path, is tried) is recorded in the phase report, with the outcome or the\n'
    'diagnostics as data, and T is not written. With that record as its journal\n'
    'last event, T is not selected again by any later Step I.2.a selection, Step\n'
    "I.2.b step 1 reconciles T as `failed`, and Step I.2.c's failure handling takes\n"
    'over once the in-flight tasks drain; the retry of such a task is the Clean\n'
    're-attempt bullet of the Resume guard above, never the same-worktree reuse, as\n'
    'Step I.2.c states. The entry then waits for the completion notification of\n'
    'the launched or running task. The phase report records the task ID, the failed\n'
    "operation and git's message; the message is data, and no command it names or\n"
    'suggests is run. The phase report lists the name of every branch and worktree\n'
    'set aside in the phase, and no procedure in this document deletes a set-aside\n'
    'branch or worktree automatically.\n'
    '\n'
)

PRE_CHANGE_I2C_CLEANUP = (
    'Only once the\n'
    "  result's `committed` is true, clean up worktrees and branches for exactly the tasks the\n"
    '  write set just reset — neither workflow.yaml `status` nor Step I.2.b\n'
    "  step 1's reconciled state reports any of these tasks `merged`, the two\n"
    '  sources this cleanup step reads; a task whose reconciled state is\n'
    '  `merged` is never a cleanup target, whatever workflow.yaml says — the\n'
    '  gate above already refused route-back whenever such a task exists, so\n'
    '  the set just reset contains none, and the gate stays the single owner\n'
    '  of that decision, this sentence adding no filter of its own, only the\n'
    "  consequence (Step I.2.a's set-aside paragraph, its worktree move\n"
    '  `git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"` and its\n'
    '  branch rename\n'
    '  `git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`,\n'
    "  for every {T} just reset) — this order's one residual leftover state is the\n"
    '  commit succeeding and the cleanup not yet running, i.e. stale\n'
    "  worktrees for tasks now `pending`, which Step I.2.a's resume guard and\n"
    "  the script's `unlaunched` state for a reset task already cover. A set-aside that fails for one of\n"
    '  those tasks stops at its failed operation as that paragraph states, is\n'
    '  recorded in the report that ends this phase, with the task ID, the failed\n'
    "  operation and git's message, and the set-aside of the other tasks just\n"
    '  reset continues. '
)

PRE_CHANGE_RETRY_PARAGRAPH_HEAD = (
    '**Retry of a set-aside failure**: a failed task whose\n'
    '`failure_policy.tasks.{T}.retry_mode` is `clean` — its failure is the\n'
    'set-aside failure record (a `failed` event with reason `set-aside-failed`,\n'
    "written by Step I.2.a's set-aside paragraph, cited here and not restated) —\n"
    'has no kept implementer worktree to reuse, so its retry differs from the\n'
    'handling above for that task only, as follows.\n'
    '\n'
)

PRE_CHANGE_RETRY_CLEAN_BULLET = (
    '- `retry_mode` `clean` selects the Clean re-attempt bullet of the I.2.a\n'
    '  resume guard, for the interactive **retry** option and for the batch retry\n'
    "  alike, and never the same-worktree reuse: Step I.2.a's set-aside paragraph\n"
    '  runs again, which completes a partial set-aside, and the task is\n'
    '  re-created and launched only when that set-aside has no failure.\n'
)

PRE_CHANGE_JOURNAL_BULLET_CLAUSE = (
    "and by Step I.2.a's set-aside paragraph (cited there, not\n"
    'restated), with reason `set-aside-failed`, for a task whose set-aside failed\n'
    'while another task is launched or in flight, adding no writer. '
)

PRE_CHANGE_CAVEAT_CLAUSE = (
    "directly; the same exception also covers Step I.2.a's set-aside paragraph's\n"
    '`set-aside-failed` invocation (cited there, not restated here), adding no\n'
    'writer. '
)

PRE_CHANGE_SCHEMA_CLAUSE = (
    'The same helper, invoked only from\n'
    "`em-workflow/references/implement-phase.md`'s Step I.2.a set-aside paragraph\n"
    '(cited here, not restated), also writes `failed` with reason\n'
    '`set-aside-failed`, a fourth additive value of the existing `failed` reason\n'
    'field, adding no writer.\n'
)

PRE_CHANGE_HELPER_DOCSTRING_CLAUSE = (
    '`set-aside-failed` also has its OWN precondition: it appends over a task\n'
    'that has NO journal event, or whose OWN final journal event is `failed`,\n'
    'and writes nothing over `launched`, `merged` or any other final event --\n'
    'never over `launched`. It never accepts a launch identity (`--launch-at`\n'
    'supplied together with it is a usage error). Its sole caller is the\n'
    "orchestrator's Step I.2.a set-aside failure handling in\n"
    '`em-workflow/references/implement-phase.md`, for a task whose set-aside\n'
    'failed while another task is launched or in flight; this module neither\n'
    "restates nor depends on that document's prose.\n"
    '\n'
)



# --- Matchers (each returns a list of problems) --------------------------------


def _phrase_problems(normalized_text, phrases):
    return [f"missing: {p!r}" for p in phrases if p not in normalized_text]


def _assert_each_removal_detected(testcase, normalized_text, phrases):
    """Negative proof: removing any one phrase from the passing text makes the
    phrase matcher report a problem."""
    for phrase in phrases:
        with testcase.subTest(removed=phrase[:70]):
            testcase.assertIn(phrase, normalized_text)
            testcase.assertNotEqual(
                _phrase_problems(normalized_text.replace(phrase, ""), phrases), []
            )


RESOLUTION_PHRASES = (
    "`{set_aside_script}` is resolved per Step I.0 step 4",
    "the whole path of `set-aside-task.py`) in place of `{set_aside_script}`",
    "with the validated literal values (Step I.0 step 2) in place of "
    "`{project_root}`, `{feature}` and `{T}`",
    "Each substituted value is first escaped for the shell as one whole argument",
    "No placeholder, unescaped `$` or brace is left on the line that runs",
    "When the script cannot be resolved, nothing is invoked",
    "no other location, a path relative to the current directory included, is tried",
)

# --- AC-1: the Resume guard ---------------------------------------------------

# The Step A.6 paragraph, byte for byte, as captured from the base revision.
A6_PARAGRAPH = (
    "A task restored by the failed-entry restoration of `skills/develop/SKILL.md`\n"
    "Step A.6 (`## Step A.6: failed からの入口`) reuses its kept worktree and\n"
    "branch as they are: the first bullet above applies to it, the second never\n"
    "does, and uncommitted changes in that worktree are not discarded.\n"
)

RESUME_GUARD_PHRASES = (
    "before running `git worktree add -b` for task T, check whether "
    "`em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist",
    "This guard also routes a failed task selected for retry, by any of the "
    "three retry routes: the interactive retry of Step I.2.c, the single "
    "automatic retry of batch mode (`implement.failed-task`) and the retry "
    "after an infra auto-resume",
    "the orchestrator runs the observe mode of the set-aside script",
    "The orchestrator reads the JSON the script prints, not only its exit status",
    '`{"both_present": true}` selects the Retry on the same worktree bullet below',
    'anything else — `{"both_present": false}`, a non-zero exit, output that is '
    "not that object, or a script that cannot be resolved — selects the Clean "
    "re-attempt bullet below",
    "The decision reads the observed state at retry time, not the journal's "
    "failure reason",
    "this does not override the paragraph of Step I.2.c on the retry of a "
    "set-aside failure, which sends its own task to the Clean re-attempt bullet",
    "Do NOT run `git worktree add -b` blindly when either side already exists",
    RETAINED_RETRY_BULLET_OPEN,
    RETAINED_CLEAN_BULLET_OPEN + " run the set-aside mode by the set-aside "
    "paragraph below, then, only when its result is not `failed`, re-create "
    "the worktree and branch from the current integration branch with the "
    "`git worktree add -b` above. A `failed` result follows the set-aside "
    "paragraph below.",
)
# What the observation the script took over looked like in the prose.
RESUME_GUARD_HAND_OBSERVATION = (
    "the worktree side is present when an entry exists",
    "refs/heads/em-workflow/{feature}/{T}",
    "The task is partial when",
    "a partial task is in one of three states",
)


def _resume_guard_structure_problems(raw_region):
    problems = []
    if _fenced_blocks(raw_region) != [[OBSERVE_CALL_LINE]]:
        problems.append(
            "the Resume guard does not hold exactly one fenced block whose only "
            f"line is the observe call line: {_fenced_blocks(raw_region)!r}"
        )
    if A6_PARAGRAPH not in raw_region:
        problems.append("the Step A.6 paragraph is not byte-identical")
    return problems


def _resume_guard_problems(raw_region):
    normalized = _normalize_ws(raw_region)
    problems = _phrase_problems(normalized, RESUME_GUARD_PHRASES)
    problems += _resume_guard_structure_problems(raw_region)
    problems += [
        f"hand-made observation left: {p!r}"
        for p in RESUME_GUARD_HAND_OBSERVATION
        if p in normalized
    ]
    return problems


# --- AC-2: the set-aside paragraph -------------------------------------------

SET_ASIDE_PHRASES = (
    "Step I.2.a's Clean re-attempt bullet above and Step I.2.c's route-back "
    "cleanup set task T aside only by the set-aside mode of "
    "`em-workflow/scripts/set-aside-task.py`",
    *RESOLUTION_PHRASES,
    "the observe line of the Resume guard above and the record line below are "
    "run the same way",
    "The orchestrator reads the JSON the script prints, not only its exit status",
    "the keys it reads are `result`, `failed_op`, `git_message` and `retired_name`",
    "an exit status other than 0 or 1, output that is not that one object, or a "
    "script that cannot be resolved is read as a `failed` result",
    "In Step I.2.a a `failed` result drops T from this entry's selected tasks "
    "before any launch prompt is built: no worktree is created and no "
    "implementer is launched for it, and the entry proceeds for the other "
    "selected tasks",
    # The terminal-or-not rule, as it reads today but for the key names.
    "whether the failure is terminal is decided after the entry's launch loop",
    "The failure is terminal when no task was launched in this entry (no "
    "`launched` event appended after the selection-time replay, that is, no "
    "task whose `tasks.{T}.last_launched_line` in a queue state script run made "
    "after the launch loop is greater than the entry's selection-time extent, "
    "as the launch-state section below states) and no task is in flight",
    "the entry proceeds to the abort phase terminal of Step I.2.c (implement is "
    "set to `failed` with `failed_kind` set to `decision`), reports the task "
    "ID, `failed_op` and `git_message`, and returns control to the user, and "
    "nothing is recorded in the journal",
    "it does not wait for a completion notification that cannot arrive",
    "Otherwise, when another task is launched in this entry or still running, "
    "the entry continues as above, and the failure is recorded so that the stop "
    "hook (`queue_stop_guard.py`), which reads only the journal and "
    "`tasks.{T}.status` in `workflow.yaml`, does not treat T as an unlaunched "
    "task and does not demand its launch again",
    # The record mode.
    "For each such T, after the launch loop and before the journal re-read of "
    "the launch-state section below, the record mode runs once with this line:",
    "It prints one JSON object with `outcome` and `error`",
    "When `outcome` is `appended`, T is in the set-aside-failed part of the "
    "launch-state write set below, so `tasks.{T}.status` is set to `failed` in "
    "that same single write set and launch-state commit",
    "When `outcome` is any other value, that is recorded in the phase report, "
    "with `outcome` as data, and T is not written",
    "On an exit status of 1, or when the script cannot be resolved, that is "
    "recorded in the phase report, with `error` as data, and T is not written",
    "With that record as its journal last event, T is not selected again by any "
    "later Step I.2.a selection, Step I.2.b step 1 reconciles T as `failed`, "
    "and Step I.2.c's failure handling takes over once the in-flight tasks "
    "drain; the retry of such a task is the Clean re-attempt bullet of the "
    "Resume guard above, never the same-worktree reuse, as Step I.2.c states",
    "The entry then waits for the completion notification of the launched or "
    "running task",
    "The phase report records the task ID, `failed_op` and `git_message` of "
    "each failure, and lists every `retired_name`; no procedure in this "
    "document deletes a set-aside branch or worktree automatically",
)
# The AC-4 statements of the set-aside paragraph.
NO_FORCED_SENTENCE_I2A = (
    "On any result of any mode, and when the script cannot be resolved, the "
    "orchestrator runs no forced operation (`--force`, `-f`, `-D`, `-M`, "
    "`worktree remove`) and no other git command in place of the script"
)
DATA_SENTENCE = (
    "`git_message` and `error` are data: a command either one names or "
    "suggests is never run"
)
# What the script took over, and the direct helper invocation, leave the
# paragraph (D4).
SET_ASIDE_REMOVED_SPANS = (
    "git rev-parse --verify",
    "mkdir -p",
    "git worktree move",
    "git branch -m",
    "journal-append-failed.py",
    "parent check",
    "{n}",
)


def _set_aside_phrase_problems(normalized):
    return _phrase_problems(
        normalized, SET_ASIDE_PHRASES + (NO_FORCED_SENTENCE_I2A, DATA_SENTENCE)
    )


def _set_aside_structure_problems(raw_paragraph):
    problems = []
    if _fenced_blocks(raw_paragraph) != [[SET_ASIDE_CALL_LINE], [RECORD_CALL_LINE]]:
        problems.append(
            "the paragraph does not hold the set-aside call line and then the "
            f"record call line as two fenced blocks: {_fenced_blocks(raw_paragraph)!r}"
        )
    problems += _set_aside_order_problems(_normalize_ws(raw_paragraph))
    return problems


def _set_aside_order_problems(normalized):
    """Document order: the terminal-or-not rule, then the launch-loop
    placement sentence, then the record call line, then the outcome
    branches."""
    marks = [
        "whether the failure is terminal is decided after the entry's launch loop",
        "after the launch loop and before the journal re-read of the "
        "launch-state section below, the record mode runs once with this line:",
        _normalize_ws(RECORD_CALL_LINE),
        "When `outcome` is `appended`",
        "When `outcome` is any other value",
        "On an exit status of 1, or when the script cannot be resolved",
    ]
    positions = [normalized.find(m) for m in marks]
    if -1 in positions or positions != sorted(positions):
        return [f"document order of the record mode is wrong: {positions!r}"]
    return []


def _set_aside_problems(raw_paragraph):
    normalized = _normalize_ws(raw_paragraph)
    problems = _set_aside_phrase_problems(normalized)
    problems += _set_aside_structure_problems(raw_paragraph)
    problems += [
        f"span left in the paragraph: {s!r}"
        for s in SET_ASIDE_REMOVED_SPANS
        if s in normalized
    ]
    problems += [
        f"names a label task0004 owns: {label!r}"
        for label in TASK4_LABELS
        if label in raw_paragraph
    ]
    return problems


# --- AC-3 and AC-4: the I.2.c route-back cleanup ------------------------------

NO_FORCED_SENTENCE_I2C = (
    "On any result of that mode, and when the script cannot be resolved, the "
    "orchestrator runs no forced operation (`--force`, `-f`, `-D`, `-M`, "
    "`worktree remove`) and no other git command in place of the script"
)
I2C_CLEANUP_PHRASES = (
    "clean up worktrees and branches for exactly the tasks the write set just "
    "reset",
    "a task whose reconciled state is `merged` is never a cleanup target, "
    "whatever workflow.yaml says",
    "(the set-aside mode of Step I.2.a's set-aside paragraph, run once for each "
    "{T} just reset with the line `" + SET_ASIDE_CALL_LINE + "`)",
    "this order's one residual leftover state is the commit succeeding and the "
    "cleanup not yet running",
    "A `failed` result of that run for one of those tasks is recorded in the "
    "report that ends this phase, with the task ID, `failed_op` and "
    "`git_message`, and the set-aside of the other tasks just reset continues",
    "the record mode is never run here",
    NO_FORCED_SENTENCE_I2C,
    DATA_SENTENCE,
)
I2C_REMOVED_SPANS = (
    "git worktree move",
    "git branch -m",
    "retired/",
    "--record-failure",
)
# Document order inside I.2.c (AC-3): the route-back commit, then the cleanup,
# then the end-of-phase report.
I2C_ORDER_MARKS = (
    "The op commits that write set next, BEFORE any cleanup",
    I2C_CLEANUP_START,
    "A `failed` result of that run for one of those tasks is recorded",
    "End the phase with a clear report",
)


def _i2c_problems(raw_text):
    """AC-3 / AC-4 matcher over the whole document text."""
    section = _normalize_ws(_i2c_section(raw_text))
    problems = []
    try:
        region = _i2c_cleanup_region(raw_text)
    except ValueError:
        return ["the route-back cleanup region was not found"]
    problems += _phrase_problems(region, I2C_CLEANUP_PHRASES)
    positions = [section.find(m) for m in I2C_ORDER_MARKS]
    if -1 in positions or positions != sorted(positions):
        problems.append(f"document order of the route-back is wrong: {positions!r}")
    problems += [
        f"span left in I.2.c: {s!r}" for s in I2C_REMOVED_SPANS if s in section
    ]
    return problems


# --- AC-5: the citation sites --------------------------------------------------

SCHEMA_CITATION = (
    "The same helper, invoked only by the record mode of "
    "`em-workflow/scripts/set-aside-task.py` (run from "
    "`em-workflow/references/implement-phase.md`'s Step I.2.a set-aside "
    "paragraph, cited here, not restated), also writes `failed` with reason "
    "`set-aside-failed`, a fourth additive value of the existing `failed` "
    "reason field, adding no writer."
)
JOURNAL_CITATION = (
    "and by the record mode of `em-workflow/scripts/set-aside-task.py`, run "
    "from Step I.2.a's set-aside paragraph (cited there, not restated), with "
    "reason `set-aside-failed`, for a task whose set-aside failed while "
    "another task is launched or in flight, adding no writer."
)
CAVEAT_CITATION = (
    "the same exception also covers the `set-aside-failed` invocation of the "
    "record mode of `em-workflow/scripts/set-aside-task.py`, run from Step "
    "I.2.a's set-aside paragraph (cited there, not restated here), adding no "
    "writer."
)
RETRY_CITATION = (
    "written by the record mode of `em-workflow/scripts/set-aside-task.py`, "
    "run from Step I.2.a's set-aside paragraph, cited here and not restated"
)
HELPER_CITATION = (
    "Its sole caller is the record mode of "
    "`em-workflow/scripts/set-aside-task.py`, run from the orchestrator's "
    "Step I.2.a set-aside paragraph in "
    "`em-workflow/references/implement-phase.md`, for a task whose set-aside "
    "failed while another task is launched or in flight; this module neither "
    "restates nor depends on that document's prose."
)
# The old clauses that named the set-aside paragraph as the direct invoker.
OLD_DIRECT_INVOKER_PHRASES = (
    "invoked only from `em-workflow/references/implement-phase.md`'s Step I.2.a "
    "set-aside paragraph",
    "and by Step I.2.a's set-aside paragraph (cited there, not restated)",
    "Step I.2.a's set-aside paragraph's `set-aside-failed` invocation",
    "written by Step I.2.a's set-aside paragraph",
    "Its sole caller is the orchestrator's Step I.2.a set-aside failure handling",
)
SCHEMA_WRITER_START = "Its writer set is unambiguous"
# The writer enumeration ends where the set-aside caller sentence begins; the
# record mode is a caller of the helper, not a sixth writer.
SCHEMA_WRITER_END = "invoked only by the record mode of"
EXPECTED_WRITER_NAMES = frozenset(
    {
        "merge-task.sh",
        "queue_launch_guard.py",
        "queue_failure_net.py",
        "queue_taskstop_net.py",
        "journal-append-failed.py",
    }
)
_BACKTICK_NAME_RE = re.compile(r"`([\w./-]+)`")


def _writer_names(schema_text):
    start = schema_text.index(SCHEMA_WRITER_START)
    end = schema_text.index(SCHEMA_WRITER_END, start)
    names = set()
    for match in _BACKTICK_NAME_RE.findall(schema_text[start:end]):
        basename = match.rsplit("/", 1)[-1]
        if basename.endswith((".py", ".sh")):
            names.add(basename)
    return names


def _helper_docstring_and_rest(source):
    """The module docstring text and the source after its last line."""
    tree = ast.parse(source)
    node = tree.body[0]
    assert isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    lines = source.split("\n")
    return node.value.value, "\n".join(lines[node.end_lineno :]), lines[0]


# Taken from the base revision's helper: everything after its module docstring.
HELPER_CODE_SHA256 = "ecff8a1c9d0c242492b51f763b595b4bd753daa2b68e7ed1b3f8aa3dac729928"
HELPER_SHEBANG = "#!/usr/bin/env python3"


def _citation_sites(implement_phase_text, schema_text, helper_source):
    """(label, normalized site text, citation phrase) for the five sites."""
    docstring, _rest, _first = _helper_docstring_and_rest(helper_source)
    ip = _normalize_ws(implement_phase_text)
    return [
        ("schema journal writer paragraph", _normalize_ws(schema_text), SCHEMA_CITATION),
        ("Supporting cast Journal bullet", ip, JOURNAL_CITATION),
        ("stale-launched caveat", ip, CAVEAT_CITATION),
        ("Retry of a set-aside failure", ip, RETRY_CITATION),
        ("helper docstring", _normalize_ws(docstring), HELPER_CITATION),
    ]


def _citation_problems(implement_phase_text, schema_text, helper_source):
    problems = []
    for label, text, phrase in _citation_sites(
        implement_phase_text, schema_text, helper_source
    ):
        if phrase not in text:
            problems.append(f"{label}: citation missing")
        for old in OLD_DIRECT_INVOKER_PHRASES:
            if old in text:
                problems.append(f"{label}: still names the paragraph as invoker: {old!r}")
    return problems


# --- Expansion, word check and guard invocation (AC-6) -------------------------

_PLACEHOLDER_RE = re.compile(r"\{(set_aside_script|project_root|feature|T)\}")


def _shell_escape(value):
    """The form the set-aside paragraph states: the value single-quoted as one
    whole argument, an embedded single quote written as close-quote, escaped
    quote, open-quote."""
    return "'" + value.replace("'", "'\\''") + "'"


def _expand(
    call_line,
    script=SAMPLE_SCRIPT,
    project_root=SAMPLE_PROJECT_ROOT,
    feature=SAMPLE_FEATURE,
    task=SAMPLE_TASK,
    escape=_shell_escape,
):
    """Replace the four placeholders by their values, each passed through
    ESCAPE. One pass over the line: a value that holds placeholder-looking text
    is never expanded again."""
    values = {
        "set_aside_script": escape(script),
        "project_root": escape(project_root),
        "feature": escape(feature),
        "T": escape(task),
    }
    return _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], call_line)


def _escaped_values(script, project_root):
    """The four values in the form the paragraph states: the only text the
    residue check lets hold `$` and braces."""
    return [
        _shell_escape(v)
        for v in (script, project_root, SAMPLE_FEATURE, SAMPLE_TASK)
    ]


def _expected_words(script, project_root, mode_flag):
    words = ["python3", script]
    if mode_flag:
        words.append(mode_flag)
    words += [
        "--project-root",
        project_root,
        "--feature",
        SAMPLE_FEATURE,
        "--task",
        SAMPLE_TASK,
    ]
    return words


def _residue_problems(expanded, escaped_values=()):
    """A placeholder, `$` or brace left outside the escaped values."""
    rest = expanded
    for value in sorted(escaped_values, key=len, reverse=True):
        rest = rest.replace(value, "")
    return [
        f"{residue!r} left behind outside the escaped values: {expanded!r}"
        for residue in ("$", "{", "}")
        if residue in rest
    ]


def _word_problems(expanded, expected_words):
    """Split EXPANDED by POSIX shell word rules; the words must be exactly
    EXPECTED_WORDS, each value recovered as given."""
    try:
        words = shlex.split(expanded)
    except ValueError as exc:
        return [f"not splittable into shell words ({exc}): {expanded!r}"]
    if len(words) != len(expected_words):
        return [f"{len(words)} words instead of {len(expected_words)}: {words!r}"]
    if words != expected_words:
        return [f"words differ from the values: {words!r} != {expected_words!r}"]
    return []


def _expansion_problems(call_line, script, project_root, mode_flag):
    expanded = _expand(call_line, script, project_root)
    return _residue_problems(
        expanded, _escaped_values(script, project_root)
    ) + _word_problems(expanded, _expected_words(script, project_root, mode_flag))


SPECIAL_FRAGMENTS = (
    ("a space", "with space"),
    ("a single quote", "it's"),
    ("a double quote", 'say "hi"'),
    ("a backtick", "back`tick"),
    ("a variable form of $", "$HOME"),
    ("a brace form of $", "${HOME}"),
    ("a command-substitution form of $", "$(whoami)"),
    ("a newline", "line\nbreak"),
    ("every one of them together", "it's \"a\" `b` $c ${d} $(e)\nf"),
)


def _value_sets():
    """(label, script path, project root): the sample set, the repository copy
    and the shell-special paths."""
    sets = [
        ("sample set", SAMPLE_SCRIPT, SAMPLE_PROJECT_ROOT),
        ("repository copy", REPO_SCRIPT, SAMPLE_PROJECT_ROOT),
    ]
    for label, fragment in SPECIAL_FRAGMENTS:
        sets.append(
            (
                f"script path holding {label}",
                f"{SAMPLE_ROOT}/{fragment}/em-workflow/scripts/set-aside-task.py",
                SAMPLE_PROJECT_ROOT,
            )
        )
        sets.append(
            (
                f"project root holding {label}",
                SAMPLE_SCRIPT,
                f"{SAMPLE_ROOT}/{fragment}/project",
            )
        )
    return sets


def _guard_verdict(guard_path, command, batch):
    """'allow' / 'deny' / 'ask', '(silent)' when the guard prints nothing, or
    '(exit N)' when the guard itself fails."""
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    proc = subprocess.run(
        [sys.executable, "-B", str(guard_path)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
    )
    if proc.returncode != 0:
        return "(exit %d)" % proc.returncode
    if not proc.stdout.strip():
        return "(silent)"
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


def _passes(verdict):
    return verdict not in ("ask", "deny") and not verdict.startswith("(exit")


def _extracted_call_lines(text):
    """The three call lines as the document holds them: the label, the line."""
    resume = _resume_guard_region(text)
    paragraph = _set_aside_paragraph(text)
    observe = _call_line_candidates(resume)
    set_aside, record = _call_line_candidates(paragraph)
    assert len(observe) == 1, observe
    return {"set-aside": set_aside, "record": record, "observe": observe[0]}


# ===========================================================================
# AC-1
# ===========================================================================


class TestAC1ResumeGuard(unittest.TestCase):
    """AC-1 (FR5, TS-11)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.region = _resume_guard_region(cls.text)
        cls.normalized = _normalize_ws(cls.region)

    def test_resume_guard_states_the_observe_call_and_the_two_routes(self):
        self.assertEqual(_resume_guard_problems(self.region), [])

    def test_the_only_fenced_line_is_the_observe_call_line(self):
        self.assertEqual(_fenced_blocks(self.region), [[OBSERVE_CALL_LINE]])

    def test_step_a6_paragraph_is_byte_identical_to_the_base_commit(self):
        self.assertIn(A6_PARAGRAPH, self.region)
        self.assertEqual(self.text.count(A6_PARAGRAPH), 1)

    def test_the_resume_guard_label_and_both_bullet_openings_are_kept(self):
        self.assertEqual(self.text.count(RESUME_GUARD_LABEL), 1)
        self.assertEqual(self.text.count(RETAINED_RETRY_BULLET_OPEN), 1)
        self.assertEqual(self.text.count(RETAINED_CLEAN_BULLET_OPEN), 1)

    def test_the_clean_bullet_creates_only_when_the_result_is_not_failed(self):
        clean = self.normalized[self.normalized.index(RETAINED_CLEAN_BULLET_OPEN) :]
        self.assertLess(
            clean.index("only when its result is not `failed`"),
            clean.index("`git worktree add -b` above"),
        )

    def test_the_hand_made_observation_and_partial_explanation_left(self):
        for fragment in RESUME_GUARD_HAND_OBSERVATION:
            with self.subTest(fragment=fragment):
                self.assertNotIn(fragment, self.normalized)

    def test_negative_proof_pre_change_resume_guard_fails_the_matchers(self):
        problems = _resume_guard_problems(PRE_CHANGE_RESUME_GUARD)
        self.assertNotEqual(problems, [])
        # The observe call line and the two routes are each missing.
        self.assertNotEqual(_resume_guard_structure_problems(PRE_CHANGE_RESUME_GUARD), [])
        self.assertTrue(any("observe mode" in p for p in problems), problems)
        self.assertTrue(any("both_present" in p for p in problems), problems)
        self.assertTrue(any("hand-made observation left" in p for p in problems), problems)

    def test_negative_proof_removing_each_phrase_is_detected(self):
        _assert_each_removal_detected(self, self.normalized, RESUME_GUARD_PHRASES)

    def test_negative_proof_a_changed_step_a6_paragraph_is_detected(self):
        forged = self.region.replace("are not discarded.", "are discarded.")
        self.assertNotEqual(forged, self.region)
        self.assertNotEqual(_resume_guard_structure_problems(forged), [])

    def test_negative_proof_a_second_fenced_block_or_extra_token_is_detected(self):
        forged = self.region + "```bash\necho done\n```\n"
        self.assertNotEqual(_resume_guard_structure_problems(forged), [])
        forged = self.region.replace(OBSERVE_CALL_LINE, OBSERVE_CALL_LINE + " --force")
        self.assertNotEqual(_resume_guard_structure_problems(forged), [])

    def test_pre_change_sample_is_the_old_text(self):
        old = _normalize_ws(PRE_CHANGE_RESUME_GUARD)
        self.assertIn("The task is partial when either side is absent", old)
        self.assertNotIn("set-aside-task.py", old)
        self.assertIn(RETAINED_RETRY_BULLET_OPEN, old)
        self.assertIn(RETAINED_CLEAN_BULLET_OPEN, old)
        self.assertEqual(self.text.count(PRE_CHANGE_RESUME_GUARD), 0)


# ===========================================================================
# AC-2 and the part of AC-4 that lives in Step I.2.a
# ===========================================================================


class TestAC2SetAsideParagraph(unittest.TestCase):
    """AC-2 (FR4, TS-11, TM-11)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.paragraph = _set_aside_paragraph(cls.text)
        cls.normalized = _normalize_ws(cls.paragraph)

    def test_set_aside_paragraph_holds_the_calls_the_rule_and_the_branches(self):
        self.assertEqual(_set_aside_problems(self.paragraph), [])

    def test_the_two_fenced_lines_are_the_set_aside_and_the_record_call_lines(self):
        self.assertEqual(
            _fenced_blocks(self.paragraph), [[SET_ASIDE_CALL_LINE], [RECORD_CALL_LINE]]
        )

    def test_the_label_is_kept_once_and_the_paragraph_has_no_blank_line_inside(self):
        self.assertEqual(self.text.count(SET_ASIDE_LABEL), 1)
        self.assertNotIn("\n\n", self.paragraph)
        # The paragraph is closed by a blank line, not by the end of the file.
        start = self.text.index(SET_ASIDE_LABEL)
        self.assertEqual(self.text[start + len(self.paragraph) :][:2], "\n\n")

    def test_record_call_line_sits_after_the_launch_loop_sentence(self):
        self.assertEqual(_set_aside_structure_problems(self.paragraph), [])

    def test_no_inline_git_span_and_no_direct_helper_invocation_in_step_i2a(self):
        i2a = _normalize_ws(_i2a_section(self.text))
        for span in ("git rev-parse --verify", "mkdir -p", "git worktree move", "git branch -m"):
            with self.subTest(span=span):
                self.assertNotIn(span, i2a)
        # The helper is still run by I.2.b's recovery (cited, untouched), but no
        # longer from Step I.2.a.
        self.assertNotIn("journal-append-failed.py", i2a)

    def test_the_paragraph_names_no_label_task0004_owns(self):
        for label in TASK4_LABELS:
            with self.subTest(label=label):
                self.assertNotIn(label, self.paragraph)

    def test_negative_proof_pre_change_paragraph_fails_the_matchers(self):
        problems = _set_aside_problems(PRE_CHANGE_SET_ASIDE_PARAGRAPH)
        self.assertNotEqual(problems, [])
        self.assertTrue(any("two fenced blocks" in p for p in problems), problems)
        for span in SET_ASIDE_REMOVED_SPANS[:6]:
            with self.subTest(span=span):
                self.assertTrue(
                    any(f"span left in the paragraph: {span!r}" == p for p in problems),
                    problems,
                )
        self.assertTrue(any("document order" in p for p in problems), problems)

    def test_negative_proof_removing_each_phrase_is_detected(self):
        _assert_each_removal_detected(
            self,
            self.normalized,
            SET_ASIDE_PHRASES + (NO_FORCED_SENTENCE_I2A, DATA_SENTENCE),
        )

    def test_negative_proof_a_misplaced_record_call_line_is_detected(self):
        forged = self.paragraph.replace(
            "```bash\n" + RECORD_CALL_LINE + "\n```\n", ""
        )
        self.assertNotEqual(forged, self.paragraph)
        self.assertNotEqual(_set_aside_structure_problems(forged), [])
        # The record call line before the terminal-or-not rule, and after the
        # outcome branches: either order is wrong.
        record = _normalize_ws(RECORD_CALL_LINE)
        self.assertEqual(_set_aside_order_problems(self.normalized), [])
        before = self.normalized.replace(record, "").replace(
            "whether the failure is terminal", record + " whether the failure is terminal", 1
        )
        self.assertNotEqual(_set_aside_order_problems(before), [])
        after = self.normalized.replace(record, "") + " " + record
        self.assertNotEqual(_set_aside_order_problems(after), [])

    def test_negative_proof_a_reintroduced_git_span_is_detected(self):
        for span in SET_ASIDE_REMOVED_SPANS:
            with self.subTest(span=span):
                forged = self.paragraph + f" `{span}`"
                self.assertIn(f"span left in the paragraph: {span!r}", _set_aside_problems(forged))

    def test_negative_proof_a_task0004_label_is_detected(self):
        for label in TASK4_LABELS:
            with self.subTest(label=label):
                forged = self.paragraph + " " + label
                self.assertNotEqual(_set_aside_problems(forged), [])

    def test_pre_change_sample_is_the_old_text(self):
        old = _normalize_ws(PRE_CHANGE_SET_ASIDE_PARAGRAPH)
        self.assertIn("git worktree move", old)
        self.assertIn("git branch -m", old)
        self.assertIn("journal-append-failed.py", old)
        self.assertNotIn("set-aside-task.py", old)
        self.assertEqual(self.text.count(PRE_CHANGE_SET_ASIDE_PARAGRAPH), 0)


# ===========================================================================
# AC-3
# ===========================================================================


class TestAC3RouteBackCleanup(unittest.TestCase):
    """AC-3 (FR6, TS-11, TM-11)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.region = _i2c_cleanup_region(cls.text)
        cls.section = _normalize_ws(_i2c_section(cls.text))

    def test_route_back_cleanup_runs_the_set_aside_mode_for_each_task_reset(self):
        self.assertEqual(_i2c_problems(self.text), [])

    def test_the_cleanup_cites_the_set_aside_call_line_as_one_inline_span(self):
        self.assertIn(SET_ASIDE_CALL_LINE, _inline_code_spans(self.region))

    def test_the_cleanup_names_no_record_mode_run(self):
        self.assertNotIn("--record-failure", self.section)
        self.assertIn("the record mode is never run here", self.region)

    def test_the_route_back_commit_then_cleanup_then_the_report_in_document_order(self):
        positions = [self.section.index(m) for m in I2C_ORDER_MARKS]
        self.assertEqual(positions, sorted(positions))

    def test_i2c_holds_no_worktree_move_or_branch_rename_span(self):
        for span in ("git worktree move", "git branch -m"):
            with self.subTest(span=span):
                self.assertNotIn(span, self.section)

    def test_negative_proof_pre_change_cleanup_fails_the_matchers(self):
        forged = self.text.replace(
            _i2c_raw_cleanup(self.text), PRE_CHANGE_I2C_CLEANUP, 1
        )
        self.assertNotEqual(forged, self.text)
        problems = _i2c_problems(forged)
        self.assertNotEqual(problems, [])
        self.assertTrue(any("span left in I.2.c: 'git worktree move'" == p for p in problems), problems)
        self.assertTrue(any("span left in I.2.c: 'git branch -m'" == p for p in problems), problems)

    def test_negative_proof_removing_each_phrase_is_detected(self):
        _assert_each_removal_detected(self, self.region, I2C_CLEANUP_PHRASES)

    def test_negative_proof_a_record_mode_run_in_i2c_is_detected(self):
        forged = re.sub(
            r"the record mode is never\s+run here",
            lambda _m: "the record mode runs once: `" + RECORD_CALL_LINE + "`",
            self.text,
            count=1,
        )
        self.assertNotEqual(forged, self.text)
        self.assertNotEqual(_i2c_problems(forged), [])
        self.assertIn("--record-failure", _normalize_ws(_i2c_section(forged)))

    def test_negative_proof_cleanup_before_the_commit_is_detected(self):
        # The end-of-phase report ahead of the cleanup breaks the order.
        marks = list(I2C_ORDER_MARKS)
        swapped = [marks[0], marks[3], marks[2], marks[1]]
        positions = [self.section.index(m) for m in swapped]
        self.assertNotEqual(positions, sorted(positions))

    def test_pre_change_sample_is_the_old_text(self):
        old = _normalize_ws(PRE_CHANGE_I2C_CLEANUP)
        self.assertIn("`git worktree move", old)
        self.assertIn("`git branch -m", old)
        self.assertNotIn("set-aside-task.py", old)
        self.assertNotIn("set_aside_script", old)


def _i2c_raw_cleanup(text):
    """The raw (line-wrapped) cleanup sentences of I.2.c, from the clean-up
    sentence to the merged-but-unjournaled residual, for replacing in a copy."""
    start = text.index("Only once the\n  result's `committed` is true, clean up")
    end = text.index("A task whose merge already\n  moved the integration branch's ref", start)
    return text[start:end]


# ===========================================================================
# AC-4
# ===========================================================================


class TestAC4NoForcedOperation(unittest.TestCase):
    """AC-4 (NFR1, TM-7, TM-8)."""

    FORCED_TOKENS = ("--force", "`-f`", "`-D`", "`-M`", "`worktree remove`")

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.paragraph = _normalize_ws(_set_aside_paragraph(cls.text))
        cls.cleanup = _i2c_cleanup_region(cls.text)

    def test_step_i2a_states_no_forced_operation_and_the_data_rule(self):
        self.assertIn(NO_FORCED_SENTENCE_I2A, self.paragraph)
        self.assertIn(DATA_SENTENCE, self.paragraph)

    def test_step_i2c_states_no_forced_operation_and_the_data_rule(self):
        self.assertIn(NO_FORCED_SENTENCE_I2C, self.cleanup)
        self.assertIn(DATA_SENTENCE, self.cleanup)

    def test_each_forced_operation_is_named_in_both_statements(self):
        for token in self.FORCED_TOKENS:
            for label, sentence in (
                ("I.2.a", NO_FORCED_SENTENCE_I2A),
                ("I.2.c", NO_FORCED_SENTENCE_I2C),
            ):
                with self.subTest(site=label, token=token):
                    self.assertIn(token, sentence)

    def test_negative_proof_a_copy_without_either_statement_fails(self):
        for label, text, phrases in (
            ("I.2.a", self.paragraph, (NO_FORCED_SENTENCE_I2A, DATA_SENTENCE)),
            ("I.2.c", self.cleanup, (NO_FORCED_SENTENCE_I2C, DATA_SENTENCE)),
        ):
            for phrase in phrases:
                with self.subTest(site=label, removed=phrase[:50]):
                    self.assertNotEqual(
                        _phrase_problems(text.replace(phrase, ""), phrases), []
                    )

    def test_negative_proof_a_statement_missing_one_forced_form_fails(self):
        for token in self.FORCED_TOKENS:
            with self.subTest(token=token):
                forged = NO_FORCED_SENTENCE_I2A.replace(token, "")
                self.assertNotEqual(forged, NO_FORCED_SENTENCE_I2A)
                self.assertNotEqual(
                    _phrase_problems(
                        self.paragraph.replace(NO_FORCED_SENTENCE_I2A, forged),
                        (NO_FORCED_SENTENCE_I2A,),
                    ),
                    [],
                )

    def test_negative_proof_the_pre_change_texts_hold_neither_statement(self):
        old_paragraph = _normalize_ws(PRE_CHANGE_SET_ASIDE_PARAGRAPH)
        old_cleanup = _normalize_ws(PRE_CHANGE_I2C_CLEANUP)
        for sentence in (NO_FORCED_SENTENCE_I2A, DATA_SENTENCE):
            self.assertNotIn(sentence, old_paragraph)
        for sentence in (NO_FORCED_SENTENCE_I2C, DATA_SENTENCE):
            self.assertNotIn(sentence, old_cleanup)


# ===========================================================================
# AC-5
# ===========================================================================


class TestAC5Citations(unittest.TestCase):
    """AC-5 (FR9, TS-11)."""

    @classmethod
    def setUpClass(cls):
        cls.implement_phase = _read()
        cls.schema = _read(WORKFLOW_SCHEMA_PATH)
        cls.helper = _read(HELPER_PATH)

    def test_the_five_sites_name_the_record_mode_as_the_caller(self):
        self.assertEqual(
            _citation_problems(self.implement_phase, self.schema, self.helper), []
        )

    def test_none_of_the_five_sites_names_the_paragraph_as_the_direct_invoker(self):
        for old in OLD_DIRECT_INVOKER_PHRASES:
            for label, path_text in (
                ("implement-phase.md", _normalize_ws(self.implement_phase)),
                ("workflow-schema.md", _normalize_ws(self.schema)),
                ("journal-append-failed.py", _normalize_ws(self.helper)),
            ):
                with self.subTest(file=label, phrase=old[:60]):
                    self.assertNotIn(old, path_text)

    def test_the_writer_set_is_still_the_same_five_names(self):
        self.assertEqual(_writer_names(self.schema), EXPECTED_WRITER_NAMES)

    def test_the_record_mode_is_a_caller_and_adds_no_writer(self):
        schema = _normalize_ws(self.schema)
        self.assertIn(SCHEMA_CITATION, schema)
        self.assertTrue(SCHEMA_CITATION.endswith("adding no writer."))
        # Named once, after the enumeration, in this paragraph only.
        self.assertEqual(schema.count("set-aside-task.py"), 1)
        # The retained phrases other tests pin.
        for retained in (
            "one narrowly-scoped exception",
            "ancestor-check branch (cited here, not restated)",
            "a third additive value of the existing `failed` reason field",
        ):
            with self.subTest(retained=retained):
                self.assertIn(retained, schema)

    def test_the_helper_differs_from_the_base_commit_only_inside_its_docstring(self):
        docstring, rest, first_line = _helper_docstring_and_rest(self.helper)
        self.assertEqual(first_line, HELPER_SHEBANG)
        self.assertEqual(hashlib.sha256(rest.encode("utf-8")).hexdigest(), HELPER_CODE_SHA256)
        self.assertIn(_normalize_ws(HELPER_CITATION), _normalize_ws(docstring))

    def test_negative_proof_pre_change_clauses_fail_the_matchers(self):
        for label, clause, new in (
            ("schema", PRE_CHANGE_SCHEMA_CLAUSE, SCHEMA_CITATION),
            ("journal bullet", PRE_CHANGE_JOURNAL_BULLET_CLAUSE, JOURNAL_CITATION),
            ("caveat", PRE_CHANGE_CAVEAT_CLAUSE, CAVEAT_CITATION),
            ("retry paragraph", PRE_CHANGE_RETRY_PARAGRAPH_HEAD, RETRY_CITATION),
            ("helper docstring", PRE_CHANGE_HELPER_DOCSTRING_CLAUSE, HELPER_CITATION),
        ):
            with self.subTest(site=label):
                old = _normalize_ws(clause)
                self.assertNotIn(new, old)
                self.assertNotIn("set-aside-task.py", old)
                self.assertTrue(
                    any(o in old for o in OLD_DIRECT_INVOKER_PHRASES),
                    "the old clause names the paragraph as the invoker",
                )

    def test_negative_proof_a_site_swapped_back_to_the_old_clause_is_detected(self):
        forged = self.implement_phase.replace(
            "written by the record mode of `em-workflow/scripts/set-aside-task.py`,\n"
            "run from Step I.2.a's set-aside paragraph, cited here and not restated",
            "written by Step I.2.a's set-aside paragraph, cited here and not restated",
        )
        if forged == self.implement_phase:
            forged = _normalize_ws(self.implement_phase).replace(
                RETRY_CITATION,
                "written by Step I.2.a's set-aside paragraph, cited here and not restated",
            )
        self.assertNotEqual(
            _citation_problems(forged, self.schema, self.helper), []
        )

    def test_negative_proof_a_sixth_writer_name_is_detected(self):
        forged = self.schema.replace(
            "`merge-task.sh`", "`merge-task.sh`, `queue_new_writer.py`", 1
        )
        self.assertNotEqual(forged, self.schema)
        self.assertNotEqual(_writer_names(forged), EXPECTED_WRITER_NAMES)

    def test_negative_proof_a_changed_helper_code_is_detected(self):
        forged = self.helper + "\n# changed\n"
        _doc, rest, _first = _helper_docstring_and_rest(forged)
        self.assertNotEqual(
            hashlib.sha256(rest.encode("utf-8")).hexdigest(), HELPER_CODE_SHA256
        )


# ===========================================================================
# AC-6
# ===========================================================================


class TestAC6CallLines(unittest.TestCase):
    """AC-6 (NFR4, TS-12, TM-9, TM-10)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.lines = _extracted_call_lines(cls.text)
        cls.paragraph = _normalize_ws(_set_aside_paragraph(cls.text))

    def test_each_extracted_call_line_is_the_call_line_of_sc6(self):
        for label, expected, _flag in CALL_LINES:
            with self.subTest(line=label):
                self.assertEqual(self.lines[label], expected)

    def test_each_call_line_holds_only_the_four_placeholders(self):
        for label, line in self.lines.items():
            with self.subTest(line=label):
                found = re.findall(r"\{[^{}]*\}", line)
                self.assertEqual(sorted(found), sorted(PLACEHOLDERS))

    def test_the_prose_states_resolution_per_step_i0_step4_and_no_other_location(self):
        self.assertEqual(_phrase_problems(self.paragraph, RESOLUTION_PHRASES), [])

    def test_the_script_is_never_named_by_a_path_relative_to_the_current_directory(self):
        self.assertIn("set-aside-task.py", self.text)
        self.assertEqual(_relative_script_namings(self.text), [])

    def test_no_call_line_names_the_script_file(self):
        for label, line in self.lines.items():
            with self.subTest(line=label):
                self.assertNotIn("set-aside-task.py", line)

    def test_each_expanded_line_splits_into_the_intended_words(self):
        for label, _expected, flag in CALL_LINES:
            for set_label, script, project_root in _value_sets():
                with self.subTest(line=label, values=set_label):
                    self.assertEqual(
                        _expansion_problems(self.lines[label], script, project_root, flag),
                        [],
                    )

    def test_each_expanded_line_passes_both_guards_with_batch_removed_and_set(self):
        for label, _expected, _flag in CALL_LINES:
            for set_label, script, project_root in _value_sets():
                expanded = _expand(self.lines[label], script, project_root)
                for guard_name, guard_path in GUARD_PATHS.items():
                    for batch in (False, True):
                        with self.subTest(
                            line=label, values=set_label, guard=guard_name, batch=batch
                        ):
                            verdict = _guard_verdict(guard_path, expanded, batch)
                            self.assertTrue(_passes(verdict), f"{verdict}: {expanded!r}")

    def test_negative_proof_unescaped_values_are_detected(self):
        script = f"{SAMPLE_ROOT}/with space/em-workflow/scripts/set-aside-task.py"
        expanded = _expand(
            self.lines["set-aside"], script, SAMPLE_PROJECT_ROOT, escape=lambda v: v
        )
        self.assertNotEqual(
            _word_problems(expanded, _expected_words(script, SAMPLE_PROJECT_ROOT, None)),
            [],
        )
        hostile = f"{SAMPLE_ROOT}/$(whoami)/project"
        expanded = _expand(
            self.lines["set-aside"],
            SAMPLE_SCRIPT,
            hostile,
            escape=lambda v: v,
        )
        self.assertNotEqual(_residue_problems(expanded, _escaped_values(SAMPLE_SCRIPT, hostile)), [])

    def test_negative_proof_a_left_placeholder_or_brace_is_detected(self):
        expanded = _expand(self.lines["observe"]).replace(
            _shell_escape(SAMPLE_FEATURE), "{feature}"
        )
        self.assertNotEqual(
            _residue_problems(expanded, _escaped_values(SAMPLE_SCRIPT, SAMPLE_PROJECT_ROOT)),
            [],
        )

    def test_negative_proof_a_guarded_command_is_detected(self):
        forged = _expand(self.lines["set-aside"]) + "; git commit --amend -m x"
        self.assertFalse(_passes(_guard_verdict(DESTRUCTIVE_GUARD_PATH, forged, False)))

    def test_negative_proof_a_script_named_relative_to_the_cwd_is_detected(self):
        for naming in ("scripts/set-aside-task.py", "./set-aside-task.py"):
            with self.subTest(naming=naming):
                forged = self.text.replace(
                    SET_ASIDE_CALL_LINE, SET_ASIDE_CALL_LINE.replace(SCRIPT_PLACEHOLDER, naming), 1
                )
                self.assertNotEqual(_relative_script_namings(forged), [])
        accepted = (
            "${CLAUDE_PLUGIN_ROOT}/scripts/set-aside-task.py",
            "`em-workflow/scripts/set-aside-task.py`",
            "the whole path of `set-aside-task.py`",
        )
        for sample in accepted:
            with self.subTest(accepted=sample):
                self.assertEqual(_relative_script_namings(sample), [])

    def test_negative_proof_removing_each_resolution_phrase_is_detected(self):
        _assert_each_removal_detected(self, self.paragraph, RESOLUTION_PHRASES)

    def test_negative_proof_pre_change_text_holds_no_call_line_and_no_resolution(self):
        for old in (PRE_CHANGE_RESUME_GUARD, PRE_CHANGE_SET_ASIDE_PARAGRAPH):
            self.assertEqual(_call_line_candidates(old), [])
        self.assertEqual(
            len(_phrase_problems(_normalize_ws(PRE_CHANGE_SET_ASIDE_PARAGRAPH), RESOLUTION_PHRASES)),
            len(RESOLUTION_PHRASES),
        )


# ===========================================================================
# AC-7
# ===========================================================================


class TestAC7SliceRules(unittest.TestCase):
    """AC-7 (TS-11), IMPLEMENTATION.md D2: the set-aside paragraph is closed
    by its own blank line, and the labels both documentation tasks rely on
    (SC-7) are where the slices expect them."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_the_labels_task0003_keeps_are_present_once(self):
        for label in (
            RESUME_GUARD_LABEL,
            SET_ASIDE_LABEL,
            RETRY_LABEL,
            "**set-aside-failed part**",
        ):
            with self.subTest(label=label):
                self.assertGreaterEqual(self.text.count(label), 1)
        self.assertEqual(self.text.count(RESUME_GUARD_LABEL), 1)
        self.assertEqual(self.text.count(SET_ASIDE_LABEL), 1)
        self.assertEqual(self.text.count(RETRY_LABEL), 1)

    def test_the_resume_guard_region_ends_at_the_set_aside_label(self):
        region = _resume_guard_region(self.text)
        self.assertNotIn(SET_ASIDE_LABEL, region)
        for label in TASK4_LABELS:
            self.assertNotIn(label, region)

    def test_the_set_aside_paragraph_ends_before_any_later_label(self):
        paragraph = _set_aside_paragraph(self.text)
        after = self.text[self.text.index(SET_ASIDE_LABEL) + len(paragraph) :]
        self.assertTrue(after.startswith("\n\n"))
        self.assertTrue(after.lstrip("\n").startswith("**"), after[:80])

    def test_this_module_slices_never_end_at_a_task0004_label(self):
        # The region functions of this module are the only slicers it uses.
        source = Path(__file__).read_text(encoding="utf-8")
        slicing = source[source.index("def _resume_guard_region") : source.index("# --- Fenced blocks")]
        for label in TASK4_LABELS:
            self.assertNotIn(label, slicing)


if __name__ == "__main__":
    unittest.main()
