#!/usr/bin/env python3
"""set-aside-task.py -- set one task's worktree and branch aside, observe whether
both exist, or record a set-aside failure in the journal.

Usage (long options only, each exactly once; the three value options are
required in every mode):

  set-aside-task.py --project-root P --feature F --task T
  set-aside-task.py --observe --project-root P --feature F --task T
  set-aside-task.py --record-failure --project-root P --feature F --task T

  --project-root  Absolute path of the project root (the main repository)
  --feature       Feature name, whole-string match of [a-z0-9][a-z0-9-]*
  --task          Task ID, whole-string match of task[0-9]+
  --observe       Observe mode; cannot be given together with --record-failure
  --record-failure
                  Record mode; cannot be given together with --observe

WT_ROOT is P/.claude/worktrees/em-workflow/F. The worktree source of T is
present when an entry of any kind (directory, file, symbolic link, dangling
link included) exists at WT_ROOT/T. The branch source of T is present when the
ref refs/heads/em-workflow/F/T resolves in the repository at P.

Set-aside mode (no mode option). Prints one JSON object with exactly the keys

  result       set_aside | nothing | failed
  failed_op    parent_check | mkdir | worktree_move | branch_rename, or null
  git_message  git's own message, or the reason the parent check failed, or
               the operating system's message when the directory cannot be
               created; null otherwise
  retired_name the name T-n used when at least one source was moved or renamed
               in this run, whatever the result; null otherwise

and exits 0 for set_aside and nothing, 1 for failed. Flow, stopping at the
first failure and retrying nothing:

  1. Neither source present: result nothing; no git write runs.
  2. Parent check: an entry at WT_ROOT/retired that is a symbolic link
     (whatever it points at) or not a directory fails the set-aside with
     failed_op parent_check; nothing is created, moved or renamed and n is
     not chosen. An absent entry passes.
  3. n is the smallest integer of at least 1 for which refs/heads/em-workflow/
     F/retired/T-n does not resolve and no entry exists at WT_ROOT/retired/T-n.
     It is chosen afresh on every run.
  4. WT_ROOT/retired is created when absent (failed_op mkdir on a failure).
  5. Only when the worktree source is present: git worktree move
     WT_ROOT/T WT_ROOT/retired/T-n (failed_op worktree_move on a failure).
  6. Only when the branch source is present: git branch -m em-workflow/F/T
     em-workflow/F/retired/T-n with the same n (failed_op branch_rename on a
     failure).

No forcing option, no worktree removal and no deletion is ever run, and this
mode never opens the journal.

Observe mode (--observe). Prints {"both_present": true} or
{"both_present": false} and exits 0. Only reads: ref resolutions and the
existence of one path.

Record mode (--record-failure). Runs journal-append-failed.py, resolved only
from the directory of this script's own file, exactly once, as a child process
of the current interpreter with

  --journal P/.claude/worktrees/em-workflow/F/journal.jsonl --task T
  --reason set-aside-failed

and no --launch-at, and prints {"outcome": X, "error": null} with X one of
appended | noop_terminal | launch_changed (exit 0). When the helper file is
missing, or the helper exits non-zero, or its standard output carries no such
outcome, it prints {"outcome": null, "error": TEXT} (exit 1), TEXT holding the
helper's exit status and diagnostics as data. No git command runs in this mode.

Exit status 2 (empty standard output, a fixed diagnostic on standard error,
no filesystem or git access) is an argument error. Exit status 3 (empty
standard output) is a git failure that left a source unobserved: git could not
be started, timed out, or failed to resolve a ref for a reason other than the
ref being absent; no git write ran after it.

Every JSON value printed is ASCII-escaped. git: every git command runs as
`git -C P ...`, so the current directory does not affect the outcome, with the
environment variables that would redirect git to another repository removed.
Messages of git and of the helper are data; no command they name is run.
"""

import json
import os
import re
import subprocess
import sys

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
TASK_RE = re.compile(r"task[0-9]+")

VALUE_OPTIONS = ("--project-root", "--feature", "--task")
FLAG_OPTIONS = ("--observe", "--record-failure")

HELPER_NAME = "journal-append-failed.py"
OUTCOMES = ("appended", "noop_terminal", "launch_changed")

# Environment variables that would redirect git to a repository other than the
# one at the project root.
REPO_LOCATION_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
    "GIT_NAMESPACE",
)

# Time limits of the child processes, in seconds.
REF_TIMEOUT = 60.0
MOVE_TIMEOUT = 300.0
RENAME_TIMEOUT = 60.0
HELPER_TIMEOUT = 120.0

PARENT_LINK_REASON = "the retired parent directory is a symbolic link"
PARENT_NOT_DIRECTORY_REASON = "the retired parent path is not a directory"
MKDIR_REASON = "the retired parent directory could not be created"
HELPER_MISSING_ERROR = "journal-append-failed.py was not found in the directory of this script"
HELPER_NO_OUTCOME_ERROR = "journal-append-failed.py printed no outcome"
HELPER_TIMEOUT_ERROR = "journal-append-failed.py did not finish in time"
HELPER_START_ERROR = "journal-append-failed.py could not be started"


class ArgumentError(Exception):
    """The command line broke the argument shape; the text is fixed."""


class GitError(Exception):
    """git could not be started, timed out, or answered unexpectedly."""


# --------------------------------------------------------------------------
# Arguments
# --------------------------------------------------------------------------


def parse_arguments(argv):
    """Return (mode, project_root, feature, task); raise ArgumentError.

    Nothing is read from the filesystem and no git command runs here.
    """
    values = {}
    flags = set()
    i = 0
    while i < len(argv):
        name, equals, attached = argv[i].partition("=")
        if name in FLAG_OPTIONS:
            if equals:
                raise ArgumentError("a mode option takes no value")
            if name in flags:
                raise ArgumentError("a mode option is repeated")
            flags.add(name)
            i += 1
        elif name in VALUE_OPTIONS:
            if name in values:
                raise ArgumentError("a value option is repeated")
            if equals:
                value = attached
                i += 1
            else:
                if i + 1 >= len(argv):
                    raise ArgumentError("a value option has no value")
                value = argv[i + 1]
                i += 2
            if value.startswith("-"):
                raise ArgumentError("a value starts with a hyphen")
            values[name] = value
        else:
            raise ArgumentError("unknown option or positional argument")
    if len(flags) > 1:
        raise ArgumentError("--observe and --record-failure cannot be combined")
    for name in VALUE_OPTIONS:
        if name not in values:
            raise ArgumentError("a required option is missing")

    project_root = values["--project-root"]
    feature = values["--feature"]
    task = values["--task"]
    if not project_root.startswith("/"):
        raise ArgumentError("--project-root is not an absolute path")
    if FEATURE_RE.fullmatch(feature) is None:
        raise ArgumentError("--feature is not a feature name")
    if TASK_RE.fullmatch(task) is None:
        raise ArgumentError("--task is not a task ID")
    mode = flags.pop() if flags else "--set-aside"
    return mode, project_root, feature, task


# --------------------------------------------------------------------------
# git
# --------------------------------------------------------------------------


class Git:
    """Runs git against the repository at the project root, whatever the current directory is."""

    def __init__(self, project_root):
        self.project_root = project_root
        self.env = {key: value for key, value in os.environ.items() if key not in REPO_LOCATION_VARS}
        self.env["GIT_TERMINAL_PROMPT"] = "0"
        self.env["LC_ALL"] = "C"

    def run(self, args, timeout):
        """Return (returncode, stderr text); raise GitError when git cannot be run."""
        command = ["git", "-C", self.project_root] + list(args)
        try:
            proc = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=self.env,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise GitError("git %s timed out" % args[0])
        except OSError:
            raise GitError("git could not be started")
        return proc.returncode, proc.stderr.decode("utf-8", errors="replace")

    def ref_resolves(self, ref):
        """True when the exact ref resolves, False when it is absent; raise GitError otherwise."""
        returncode, _ = self.run(["rev-parse", "--verify", "--quiet", ref], REF_TIMEOUT)
        if returncode == 0:
            return True
        if returncode == 1:
            return False
        raise GitError("git rev-parse failed with exit status %d" % returncode)

    def operate(self, args, timeout, name):
        """Run one state-changing operation: return None on success, git's message on a failure."""
        try:
            returncode, stderr = self.run(args, timeout)
        except GitError as exc:
            return str(exc)
        if returncode == 0:
            return None
        return stderr.strip() or "git %s failed with exit status %d" % (name, returncode)


# --------------------------------------------------------------------------
# Locations and sources
# --------------------------------------------------------------------------


def worktree_root(project_root, feature):
    return os.path.join(project_root, ".claude", "worktrees", "em-workflow", feature)


def branch_name(feature, task):
    return "em-workflow/%s/%s" % (feature, task)


def worktree_source_present(project_root, feature, task):
    """An entry of any kind, a dangling symbolic link included, exists at WT_ROOT/T."""
    return os.path.lexists(os.path.join(worktree_root(project_root, feature), task))


def branch_source_present(git, feature, task):
    return git.ref_resolves("refs/heads/" + branch_name(feature, task))


# --------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def set_aside_result(result, failed_op=None, git_message=None, retired_name=None):
    return {"result": result, "failed_op": failed_op, "git_message": git_message, "retired_name": retired_name}


def parent_check_reason(retired_parent):
    """The reason the parent check fails, or None when it passes."""
    if not os.path.lexists(retired_parent):
        return None
    if os.path.islink(retired_parent):
        return PARENT_LINK_REASON
    if not os.path.isdir(retired_parent):
        return PARENT_NOT_DIRECTORY_REASON
    return None


def choose_n(git, wt_root, feature, task):
    """The smallest n of at least 1 free as a retired ref and as an entry under WT_ROOT/retired."""
    n = 1
    while True:
        name = "%s-%d" % (task, n)
        ref = "refs/heads/em-workflow/%s/retired/%s" % (feature, name)
        if not git.ref_resolves(ref) and not os.path.lexists(os.path.join(wt_root, "retired", name)):
            return n
        n += 1


def set_aside(project_root, feature, task):
    git = Git(project_root)
    wt_root = worktree_root(project_root, feature)
    worktree_present = worktree_source_present(project_root, feature, task)
    branch_present = branch_source_present(git, feature, task)
    if not worktree_present and not branch_present:
        return set_aside_result("nothing")

    retired_parent = os.path.join(wt_root, "retired")
    reason = parent_check_reason(retired_parent)
    if reason is not None:
        return set_aside_result("failed", "parent_check", reason)

    n = choose_n(git, wt_root, feature, task)
    retired_name = "%s-%d" % (task, n)

    try:
        os.makedirs(retired_parent, exist_ok=True)
    except OSError as exc:
        detail = exc.strerror or exc.__class__.__name__
        return set_aside_result("failed", "mkdir", "%s: %s" % (MKDIR_REASON, detail))

    changed = False
    if worktree_present:
        message = git.operate(
            [
                "worktree",
                "move",
                os.path.join(wt_root, task),
                os.path.join(retired_parent, retired_name),
            ],
            MOVE_TIMEOUT,
            "worktree move",
        )
        if message is not None:
            return set_aside_result("failed", "worktree_move", message)
        changed = True
    if branch_present:
        message = git.operate(
            [
                "branch",
                "-m",
                branch_name(feature, task),
                "em-workflow/%s/retired/%s" % (feature, retired_name),
            ],
            RENAME_TIMEOUT,
            "branch -m",
        )
        if message is not None:
            return set_aside_result(
                "failed", "branch_rename", message, retired_name if changed else None
            )
    return set_aside_result("set_aside", retired_name=retired_name)


def observe(project_root, feature, task):
    git = Git(project_root)
    both = worktree_source_present(project_root, feature, task) and branch_source_present(git, feature, task)
    return {"both_present": both}


def helper_outcome(stdout):
    """The outcome the helper printed, or None when its standard output carries none."""
    try:
        parsed = json.loads(stdout.decode("utf-8", errors="replace"))
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    outcome = parsed.get("outcome")
    if isinstance(outcome, str) and outcome in OUTCOMES:
        return outcome
    return None


def record_failure(project_root, feature, task):
    """Return (printed object, exit status) of the record mode."""
    helper = os.path.join(os.path.dirname(os.path.realpath(__file__)), HELPER_NAME)
    if not os.path.isfile(helper):
        return {"outcome": None, "error": HELPER_MISSING_ERROR}, 1
    journal = os.path.join(worktree_root(project_root, feature), "journal.jsonl")
    command = [
        sys.executable,
        helper,
        "--journal",
        journal,
        "--task",
        task,
        "--reason",
        "set-aside-failed",
    ]
    try:
        proc = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=HELPER_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return {"outcome": None, "error": HELPER_TIMEOUT_ERROR}, 1
    except OSError:
        return {"outcome": None, "error": HELPER_START_ERROR}, 1
    if proc.returncode != 0:
        diagnostics = proc.stderr.decode("utf-8", errors="replace").strip()
        error = "journal-append-failed.py exited with status %d" % proc.returncode
        if diagnostics:
            error += ": " + diagnostics
        return {"outcome": None, "error": error}, 1
    outcome = helper_outcome(proc.stdout)
    if outcome is None:
        return {"outcome": None, "error": HELPER_NO_OUTCOME_ERROR}, 1
    return {"outcome": outcome, "error": None}, 0


def main(argv):
    try:
        mode, project_root, feature, task = parse_arguments(argv)
    except ArgumentError as exc:
        sys.stderr.write("set-aside-task.py: invalid arguments: %s\n" % exc)
        return 2
    try:
        if mode == "--observe":
            emit(observe(project_root, feature, task))
            return 0
        if mode == "--record-failure":
            printed, status = record_failure(project_root, feature, task)
            emit(printed)
            return status
        result = set_aside(project_root, feature, task)
    except GitError as exc:
        sys.stderr.write("set-aside-task.py: %s\n" % exc)
        return 3
    emit(result)
    return 1 if result["result"] == "failed" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
