#!/usr/bin/env python3
"""em-workflow integration-refresh script (integration-refresh.py): capture the
tip of the integration branch from its full ref and refresh the integration
worktree to it, both while holding the merge lock.

Usage (long options only, prefix abbreviation disabled):

  integration-refresh.py --feature F --project-root P

The integration worktree is P/.claude/worktrees/em-workflow/F/integration and the
branch is the literal em-workflow/F/integration. P is made absolute before any
git command runs, so a relative P behaves like its absolute form.

Steps:
  1. validate the arguments (--feature must match ^[a-z0-9][a-z0-9-]*$);
  2. derive the worktree and the branch;
  3. confirm with git that the worktree is its own working-tree top level, that
     it belongs to the repository of P (the same common git directory) and that
     its HEAD is the symbolic ref refs/heads/em-workflow/F/integration;
  4. take an exclusive lock on em-workflow-merge.lock in the common git
     directory (the lock merge-task.sh and commit-docs.sh take), waiting while
     another process holds it;
  5. under the lock, capture the tip from the full ref
     refs/heads/em-workflow/F/integration and reset the worktree hard to that
     full ref, then release the lock;
  6. print the result document.

The full ref is the only target ever used. A tag or another ref that shares the
short branch name cannot select the target, and a reset never moves the branch
ref backward.

Exit codes:
  0  stdout holds exactly one JSON document with the two keys tip (the captured
     SHA, or null) and stop_reason (null on success, else git_failed). A failed
     confirmation, lock, capture or reset is git_failed with a null tip, and
     the worktree is reset only when every step before the reset succeeded.
  2  an argument error. stdout is empty and no git command ran.
  1  an internal failure that prevents producing a document. stdout is empty.

No text read from git or from a file is ever printed: stderr carries fixed text
only. Only the Python standard library is imported.
"""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys

PROG = "integration-refresh"
LOCK_NAME = "em-workflow-merge.lock"
FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


class Stop(Exception):
    """The capture or the refresh cannot be carried out: git_failed."""


# --- arguments ----------------------------------------------------------------


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("%s: invalid arguments\n" % PROG)
        sys.exit(2)


def feature_argument(value):
    if FEATURE_RE.fullmatch(value) is None:
        raise argparse.ArgumentTypeError("invalid value")
    return value


def nonempty_argument(value):
    if value == "":
        raise argparse.ArgumentTypeError("empty value")
    return value


def build_parser():
    parser = ArgumentParser(prog=PROG, add_help=False, allow_abbrev=False)
    parser.add_argument("--feature", required=True, type=feature_argument)
    parser.add_argument("--project-root", required=True, type=nonempty_argument)
    return parser


# --- git ------------------------------------------------------------------------


def run_git(argv):
    """The completed process of a git command run without a shell, its output
    captured, or None when it cannot be started."""
    try:
        return subprocess.run(
            ["git"] + argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except (OSError, ValueError):
        return None


def git_output(argv):
    """The standard output of a git command that succeeded, without its final
    line break; Stop when it fails."""
    proc = run_git(argv)
    if proc is None or proc.returncode != 0:
        raise Stop()
    return proc.stdout.decode("utf-8", errors="replace").rstrip("\n")


def same_path(left, right):
    return os.path.realpath(left) == os.path.realpath(right)


def confirm_worktree(project_root, worktree, branch):
    """Stop unless WORKTREE is its own top level, shares the common git
    directory of PROJECT_ROOT and has HEAD on the symbolic ref of BRANCH.
    Returns the absolute common git directory."""
    if not same_path(git_output(["-C", worktree, "rev-parse", "--show-toplevel"]), worktree):
        raise Stop()
    common = git_output(["-C", worktree, "rev-parse", "--path-format=absolute", "--git-common-dir"])
    own = git_output(["-C", project_root, "rev-parse", "--path-format=absolute", "--git-common-dir"])
    if common == "" or not same_path(common, own):
        raise Stop()
    head = git_output(["-C", worktree, "symbolic-ref", "--quiet", "HEAD"])
    if head != "refs/heads/" + branch:
        raise Stop()
    return common


def capture_and_reset(worktree, branch, common_dir):
    """Under the exclusive lock of the merge lock file: capture the tip from the
    full ref and reset the worktree hard to that full ref. Returns the tip."""
    full_ref = "refs/heads/" + branch
    try:
        handle = open(os.path.join(common_dir, LOCK_NAME), "a")
    except OSError:
        raise Stop()
    try:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except OSError:
            raise Stop()
        tip = git_output(["-C", worktree, "rev-parse", "--verify", "--quiet", full_ref + "^{commit}"])
        if SHA_RE.fullmatch(tip) is None:
            raise Stop()
        proc = run_git(["-C", worktree, "reset", "--hard", full_ref, "--"])
        if proc is None or proc.returncode != 0:
            raise Stop()
        return tip
    finally:
        handle.close()


# --- run ------------------------------------------------------------------------


def result(tip, stop_reason):
    return {"tip": tip, "stop_reason": stop_reason}


def refresh(args):
    project_root = os.path.abspath(args.project_root)
    worktree = os.path.join(
        project_root, ".claude", "worktrees", "em-workflow", args.feature, "integration"
    )
    branch = "em-workflow/%s/integration" % args.feature
    try:
        common_dir = confirm_worktree(project_root, worktree, branch)
        return result(capture_and_reset(worktree, branch, common_dir), None)
    except Stop:
        sys.stderr.write("%s: stopped: git_failed\n" % PROG)
        return result(None, "git_failed")


def main(argv=None):
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        document = refresh(args)
        sys.stdout.write(json.dumps(document) + "\n")
        return 0
    except Exception:  # noqa: BLE001 - never echo what a failure carries
        sys.stderr.write("%s: internal error\n" % PROG)
        return 1


if __name__ == "__main__":
    sys.exit(main())
