"""Git behaviour tests of the set-aside operation contract.

Covers AC-1..AC-5 of feature-docs/merged-task-branch-cleanup/tasks/task0003.md
(the classes named TestAC<n>...) and, since task0004, AC-3 and AC-4 of
feature-docs/merged-task-branch-cleanup/tasks/task0004.md (the classes named
TestTask0004AC<n>...: the parent check, step 0 of the contract).

The operations under test are the ones of IMPLEMENTATION.md's "Set-aside
operation contract": the parent check (step 0, not a git operation), choose n,
create the parent directory, `git worktree move`, `git branch -m`, and the
re-creation `git worktree add -b`. Every test builds a fresh throwaway git
repository in a temporary directory (the isolated environment of
`isolated_git_env`) and runs the real git there:

- the main repository on `main`, with `.claude/worktrees/em-workflow/<feature>`
  as `$WT_ROOT`;
- the integration branch checked out at `$WT_ROOT/integration`;
- the task branch (one commit that is not merged into the integration
  branch) checked out at `$WT_ROOT/<task>`, with a modified tracked file and an
  untracked file left uncommitted in that worktree.

The helpers `GitCase.set_aside` and `GitCase.recreate` run the contract's
steps literally: argument lists without a shell, run from the root of the
throwaway main repository, stopping at the first failure: a failed parent check
(recorded in `parent_check`, with the failed step named `parent-check`) or a
non-zero exit. git's message of a failed step is kept as data and never
parsed. Every argument list the helpers issue is recorded, and none may carry
a forcing flag or be a `worktree remove`.

This module does not read em-workflow/references/implement-phase.md; the
agreement between that document and the contract is proven by the document
tests (IMPLEMENTATION.md D3).
"""

import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent

FEATURE = "demo-feature"
TASK = "task0001"
INTEGRATION_BRANCH = f"em-workflow/{FEATURE}/integration"
TASK_BRANCH = f"em-workflow/{FEATURE}/{TASK}"
RETIRED_BRANCH_PREFIX = f"em-workflow/{FEATURE}/retired"

TASK_FILE = "task.txt"
TRACKED_FILE = "README.md"
UNTRACKED_FILE = "scratch.txt"

# The GIT_* variables the isolated environment sets itself; every other
# inherited GIT_* variable is dropped.
OWN_GIT_VARIABLES = frozenset(
    {
        "GIT_CONFIG_NOSYSTEM",
        "GIT_CONFIG_GLOBAL",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
        "GIT_TERMINAL_PROMPT",
    }
)

# A short-option cluster that forces or force-deletes: contains f, M or D.
FORCING_SHORT_CLUSTER = re.compile(r"-[A-Za-z]*[fMD][A-Za-z]*")


# --------------------------------------------------------------------------
# Environment and policy
# --------------------------------------------------------------------------


def isolated_git_env(home):
    """The environment every git call of this module runs in: HOME inside the
    temporary directory, no system and no global git configuration, inherited
    GIT_* variables dropped, a fixed author and committer identity."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        {
            "HOME": str(home),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    return env


def forbidden_in(args):
    """Every way one git argument list (words after `git`) forces or removes:
    a `--force...` option, a short-option cluster with f, M or D, `worktree remove`."""
    problems = []
    for token in args:
        if token.startswith("--force") or FORCING_SHORT_CLUSTER.fullmatch(token):
            problems.append(f"forcing option {token!r}")
    if list(args[:2]) == ["worktree", "remove"]:
        problems.append("worktree remove")
    return problems


# --------------------------------------------------------------------------
# Fixture
# --------------------------------------------------------------------------


class Fixture:
    """One throwaway main repository under a temporary directory.

    `git` and `git_rc` are the inspection and setup calls of the tests; they
    are not part of the contract and are not recorded.
    """

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        # Real path first, so registered paths and expected paths agree on
        # systems whose temporary directory is a symbolic link.
        self.tmp = Path(os.path.realpath(self._tmp.name))
        home = self.tmp / "home"
        home.mkdir()
        self.env = isolated_git_env(home)

        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / TRACKED_FILE).write_text("readme\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

        self.wt_root = self.repo / ".claude" / "worktrees" / "em-workflow" / FEATURE
        self.integration_wt = self.wt_root / "integration"
        self.task_wt = self.wt_root / TASK
        self.git("worktree", "add", "-q", "-b", INTEGRATION_BRANCH, str(self.integration_wt), "main")

    def close(self):
        self._tmp.cleanup()

    def git(self, *args, cwd=None):
        proc = self.run(args, cwd)
        if proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")
        return proc.stdout.strip()

    def git_rc(self, *args, cwd=None):
        return self.run(args, cwd).returncode

    def run(self, args, cwd=None):
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd or self.repo),
            env=self.env,
            capture_output=True,
            text=True,
        )

    def add_task(self):
        """The task branch with one unmerged commit at the task worktree, plus
        uncommitted changes: a modified tracked file and an untracked file."""
        self.git("worktree", "add", "-q", "-b", TASK_BRANCH, str(self.task_wt), INTEGRATION_BRANCH)
        (self.task_wt / TASK_FILE).write_text("task work\n", encoding="utf-8")
        self.git("add", "-A", cwd=self.task_wt)
        self.git("commit", "-q", "-m", "task work", cwd=self.task_wt)
        (self.task_wt / TRACKED_FILE).write_text("readme\nedited in the task worktree\n", encoding="utf-8")
        (self.task_wt / UNTRACKED_FILE).write_text("untracked note\n", encoding="utf-8")

    # -- repository state -------------------------------------------------

    def ref_sha(self, branch):
        """The commit the local branch points at, or None when it does not resolve."""
        proc = self.run(["rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"])
        return proc.stdout.strip() if proc.returncode == 0 else None

    def registered(self):
        """Registered worktree path -> its attribute lines (`locked`, `branch ...`, ...)."""
        out = self.git("worktree", "list", "--porcelain")
        entries = {}
        for block in out.split("\n\n"):
            lines = block.splitlines()
            if lines and lines[0].startswith("worktree "):
                entries[lines[0][len("worktree "):]] = lines[1:]
        return entries

    def head_ref(self, worktree):
        """The branch ref a worktree's HEAD is attached to, or None when detached."""
        proc = self.run(["symbolic-ref", "-q", "HEAD"], cwd=worktree)
        return proc.stdout.strip() if proc.returncode == 0 else None

    def head_sha(self, worktree):
        return self.git("rev-parse", "HEAD", cwd=worktree)

    def content(self, worktree):
        """The three files of the task state as {name: text or None}."""
        return {
            name: (worktree / name).read_text(encoding="utf-8") if (worktree / name).is_file() else None
            for name in (TRACKED_FILE, TASK_FILE, UNTRACKED_FILE)
        }


@dataclass
class SetAsideResult:
    """What `GitCase.set_aside` hands back to the caller."""

    n: int = None  # the chosen n; None when the parent check stopped the set-aside before it
    # outcome of contract step 0: "passed", or the reason the check failed
    # ("symbolic link", "not a directory"); "not run" before the helper ran it
    parent_check: str = "not run"
    ran: list = field(default_factory=list)  # steps 2-4 started, the failed one last
    failed: str = None  # the step that failed ("parent-check" or one of ran), or None
    returncode: int = 0  # exit code of the failed operation (1 for a failed parent check)
    message: str = ""  # git's message of the failed operation (the reason, for the parent check)
    issued: list = field(default_factory=list)  # every argument list this call issued


class GitCase(unittest.TestCase):
    """A fresh throwaway repository per test, with the task state in place."""

    def setUp(self):
        self.fx = Fixture()
        # Cleanups run last-in-first-out: the directory is removed first, then
        # this check proves it is gone.
        self.addCleanup(self.assertFalse_removed, self.fx.tmp)
        self.addCleanup(self.fx.close)
        self.issued = []
        self.fx.add_task()
        self.task_tip = self.fx.ref_sha(TASK_BRANCH)
        self.integration_tip = self.fx.ref_sha(INTEGRATION_BRANCH)
        self.task_content = self.fx.content(self.fx.task_wt)

    def assertFalse_removed(self, path):
        self.assertFalse(path.exists(), f"temporary directory not removed: {path}")

    # -- paths and names of the contract ----------------------------------

    def retired_wt(self, n):
        return self.fx.wt_root / "retired" / f"{TASK}-{n}"

    def retired_branch(self, n):
        return f"{RETIRED_BRANCH_PREFIX}/{TASK}-{n}"

    # -- the contract's operations ----------------------------------------

    def contract_git(self, *args):
        """Run one contract operation: an argument list, no shell, from the
        root of the throwaway main repository. It is recorded before it runs
        and refused when it forces or removes."""
        self.issued.append(list(args))
        self.assertEqual(forbidden_in(args), [], f"refusing to run git {' '.join(args)}")
        return self.fx.run(args)

    def branch_resolves(self, branch):
        proc = self.contract_git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}")
        return proc.returncode == 0

    def parent_check(self):
        """Contract step 0, not a git operation: the reason the check fails, or
        None when it passes. An entry at `$WT_ROOT/retired` must be a directory
        and must not be a symbolic link: a link to a directory, a dangling link
        and a non-directory all fail; an absent entry passes."""
        entry = self.fx.wt_root / "retired"
        if not os.path.lexists(entry):
            return None
        if os.path.islink(entry):
            return "symbolic link"
        if not os.path.isdir(entry):
            return "not a directory"
        return None

    def set_aside(self, run_parent_check=True):
        """Contract steps 0-4 for TASK, stopping at the first failure: a failed
        parent check, or a non-zero exit. `run_parent_check=False` leaves step 0
        out; it exists only for the proof that step 0 is what keeps the worktree
        from moving through a link."""
        start = len(self.issued)
        worktree_present = os.path.lexists(self.fx.task_wt)
        branch_present = self.branch_resolves(TASK_BRANCH)
        self.assertTrue(worktree_present or branch_present, "nothing to set aside: the contract runs no step")

        result = SetAsideResult()
        # Step 0: the parent check. A failure ends the set-aside here: n is not
        # chosen, nothing is created, moved or renamed, and no git command is issued.
        if run_parent_check:
            reason = self.parent_check()
            result.parent_check = reason or "passed"
            if reason:
                result.failed, result.returncode, result.message = "parent-check", 1, reason
                result.issued = self.issued[start:]
                return result

        # Step 1: the first n free as a branch name and as a path (a dangling
        # symbolic link at the path counts as present).
        n = 1
        while self.branch_resolves(self.retired_branch(n)) or os.path.lexists(self.retired_wt(n)):
            n += 1
        result.n = n
        # Step 2: the parent directory; not a git operation.
        result.ran.append("parent-directory")
        self.retired_wt(n).parent.mkdir(parents=True, exist_ok=True)

        steps = []
        if worktree_present:
            steps.append(("worktree-move", ("worktree", "move", str(self.fx.task_wt), str(self.retired_wt(n)))))
        if branch_present:
            steps.append(("branch-rename", ("branch", "-m", TASK_BRANCH, self.retired_branch(n))))
        for name, args in steps:
            result.ran.append(name)
            proc = self.contract_git(*args)
            if proc.returncode != 0:
                result.failed, result.returncode, result.message = name, proc.returncode, proc.stderr
                break
        result.issued = self.issued[start:]
        return result

    def recreate(self, result):
        """Contract step 5: the existing Step I.2.a form, only after a set-aside without failure."""
        self.assertIsNone(result.failed, "step 5 runs only when steps 2-4 ran without a failure")
        return self.contract_git(
            "worktree", "add", "-b", TASK_BRANCH, str(self.fx.task_wt), INTEGRATION_BRANCH
        )

    # -- assertions shared by the criteria --------------------------------

    def assert_recreated(self, proc):
        """The re-creation succeeded and the new worktree starts at the integration tip."""
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.fx.head_sha(self.fx.task_wt), self.integration_tip)
        self.assertEqual(self.fx.ref_sha(TASK_BRANCH), self.integration_tip)

    def assert_set_aside_worktree(self, n, attached_to):
        """`$WT_ROOT/retired/<T>-<n>` is registered, holds the old working tree and is attached to `attached_to`."""
        path = self.retired_wt(n)
        self.assertIn(str(path), self.fx.registered())
        self.assertEqual(self.fx.content(path), self.task_content)
        self.assertEqual(self.fx.head_ref(path), f"refs/heads/{attached_to}")


# --------------------------------------------------------------------------
# AC-1
# --------------------------------------------------------------------------


class TestAC1SetAsideFreesPathAndName(GitCase):
    """AC-1 (FR1, FR2, TS-2): a failure-free set-aside frees both names and keeps the work."""

    def setUp(self):
        super().setUp()
        self.result = self.set_aside()

    def test_set_aside_ran_without_failure_with_n_1(self):
        self.assertIsNone(self.result.failed)
        self.assertEqual(self.result.n, 1)

    def test_set_aside_names_are_the_contract_names_spelled_out(self):
        literal_worktree = self.fx.repo / ".claude/worktrees/em-workflow/demo-feature/retired/task0001-1"
        self.assertEqual(self.retired_wt(1), literal_worktree)
        self.assertIn(str(literal_worktree), self.fx.registered())
        self.assertEqual(self.fx.ref_sha("em-workflow/demo-feature/retired/task0001-1"), self.task_tip)

    def test_nothing_exists_at_the_task_worktree_path(self):
        self.assertFalse(os.path.lexists(self.fx.task_wt))
        self.assertNotIn(str(self.fx.task_wt), self.fx.registered())

    def test_task_branch_name_does_not_resolve(self):
        self.assertIsNone(self.fx.ref_sha(TASK_BRANCH))

    def test_set_aside_branch_points_at_the_unmerged_task_tip(self):
        self.assertNotEqual(self.task_tip, self.integration_tip)
        # the task commit is not part of the integration branch
        self.assertEqual(self.fx.git_rc("merge-base", "--is-ancestor", self.task_tip, INTEGRATION_BRANCH), 1)
        self.assertEqual(self.fx.ref_sha(self.retired_branch(1)), self.task_tip)

    def test_set_aside_worktree_is_registered_attached_and_keeps_uncommitted_changes(self):
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assertEqual(self.task_content[TRACKED_FILE], "readme\nedited in the task worktree\n")
        self.assertEqual(self.task_content[UNTRACKED_FILE], "untracked note\n")

    def test_recreation_succeeds_and_starts_at_the_integration_tip(self):
        self.assert_recreated(self.recreate(self.result))


# --------------------------------------------------------------------------
# AC-2
# --------------------------------------------------------------------------


class TestAC2ChooseNFreeInBothNamespaces(GitCase):
    """AC-2 (FR1, TS-3, TM-2): n is the smallest value free as a branch name and as a path."""

    def assert_set_aside_with(self, n):
        result = self.set_aside()
        self.assertIsNone(result.failed)
        self.assertEqual(result.n, n)
        self.assertEqual(self.fx.ref_sha(self.retired_branch(n)), self.task_tip)
        self.assert_set_aside_worktree(n, attached_to=self.retired_branch(n))
        self.assert_recreated(self.recreate(result))

    def test_existing_set_aside_branch_name_makes_n_2(self):
        occupant = self.fx.ref_sha("main")
        self.fx.git("branch", self.retired_branch(1), "main")
        self.assert_set_aside_with(2)
        self.assertEqual(self.fx.ref_sha(self.retired_branch(1)), occupant)
        self.assertFalse(os.path.lexists(self.retired_wt(1)))

    def test_existing_directory_at_the_set_aside_path_makes_n_2(self):
        occupied = self.retired_wt(1)
        occupied.mkdir(parents=True)
        (occupied / "keep.txt").write_text("occupant\n", encoding="utf-8")
        self.assert_set_aside_with(2)
        self.assertEqual(sorted(p.name for p in occupied.iterdir()), ["keep.txt"])
        self.assertEqual((occupied / "keep.txt").read_text(encoding="utf-8"), "occupant\n")
        self.assertNotIn(str(occupied), self.fx.registered())
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_existing_file_at_the_set_aside_path_makes_n_2(self):
        occupied = self.retired_wt(1)
        occupied.parent.mkdir(parents=True)
        occupied.write_text("occupant\n", encoding="utf-8")
        self.assert_set_aside_with(2)
        self.assertEqual(occupied.read_text(encoding="utf-8"), "occupant\n")
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_dangling_symbolic_link_at_the_set_aside_path_makes_n_2(self):
        occupied = self.retired_wt(1)
        occupied.parent.mkdir(parents=True)
        occupied.symlink_to(self.fx.tmp / "no-such-target")
        self.assertFalse(occupied.exists())
        self.assert_set_aside_with(2)
        self.assertTrue(occupied.is_symlink())
        self.assertEqual(os.readlink(occupied), str(self.fx.tmp / "no-such-target"))
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_branch_name_taken_for_n_1_and_path_taken_for_n_2_makes_n_3(self):
        self.fx.git("branch", self.retired_branch(1), "main")
        self.retired_wt(2).mkdir(parents=True)
        self.assert_set_aside_with(3)
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(2)))


# --------------------------------------------------------------------------
# AC-3
# --------------------------------------------------------------------------


class TestAC3PartialSetAsideIsCompleted(GitCase):
    """AC-3 (FR4, TS-4): a set-aside of only one source completes the other."""

    def reach_branch_already_set_aside(self):
        """Only the branch rename of the contract, with n = 1."""
        proc = self.contract_git("branch", "-m", TASK_BRANCH, self.retired_branch(1))
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def reach_worktree_already_set_aside(self):
        """Only the worktree move of the contract, with n = 1."""
        self.retired_wt(1).parent.mkdir(parents=True, exist_ok=True)
        proc = self.contract_git("worktree", "move", str(self.fx.task_wt), str(self.retired_wt(1)))
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_from_branch_already_set_aside_only_the_worktree_moves_to_the_smallest_free_n(self):
        self.reach_branch_already_set_aside()
        result = self.set_aside()
        self.assertIsNone(result.failed)
        self.assertEqual(result.n, 2)
        self.assertEqual(result.ran, ["parent-directory", "worktree-move"])
        self.assertEqual([a for a in result.issued if a[:1] == ["branch"]], [])
        self.assertFalse(os.path.lexists(self.fx.task_wt))
        self.assertIn(str(self.retired_wt(2)), self.fx.registered())
        self.assertEqual(self.fx.content(self.retired_wt(2)), self.task_content)

    def test_from_branch_already_set_aside_the_set_aside_branch_keeps_its_name_and_tip(self):
        self.reach_branch_already_set_aside()
        self.set_aside()
        self.assertEqual(self.fx.ref_sha(self.retired_branch(1)), self.task_tip)
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(2)))
        self.assertEqual(self.fx.head_ref(self.retired_wt(2)), f"refs/heads/{self.retired_branch(1)}")

    def test_from_branch_already_set_aside_recreation_succeeds(self):
        self.reach_branch_already_set_aside()
        self.assert_recreated(self.recreate(self.set_aside()))

    def test_from_worktree_already_set_aside_only_the_branch_is_renamed(self):
        self.reach_worktree_already_set_aside()
        result = self.set_aside()
        self.assertIsNone(result.failed)
        self.assertEqual(result.n, 2)
        self.assertEqual(result.ran, ["parent-directory", "branch-rename"])
        self.assertEqual([a for a in result.issued if a[:1] == ["worktree"]], [])
        self.assertIsNone(self.fx.ref_sha(TASK_BRANCH))
        self.assertEqual(self.fx.ref_sha(self.retired_branch(2)), self.task_tip)
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_from_worktree_already_set_aside_the_set_aside_worktree_keeps_its_path_and_content(self):
        self.reach_worktree_already_set_aside()
        self.set_aside()
        self.assertIn(str(self.retired_wt(1)), self.fx.registered())
        self.assertFalse(os.path.lexists(self.retired_wt(2)))
        self.assertEqual(self.fx.content(self.retired_wt(1)), self.task_content)

    def test_from_worktree_already_set_aside_recreation_succeeds(self):
        self.reach_worktree_already_set_aside()
        self.assert_recreated(self.recreate(self.set_aside()))


# --------------------------------------------------------------------------
# AC-4
# --------------------------------------------------------------------------


class TestAC4FailureStopsWithoutForcing(GitCase):
    """AC-4 (FR5, TS-5, TM-3): a failing step ends the set-aside; nothing is forced or retried."""

    LOCK_REASON = "held by a running session"

    def lock_task_worktree(self):
        self.fx.git("worktree", "lock", "--reason", self.LOCK_REASON, str(self.fx.task_wt))

    def occupy_the_namespace_prefix_with_a_branch(self):
        """A branch named exactly `retired`: the rename cannot create `retired/<T>-<n>`."""
        self.fx.git("branch", RETIRED_BRANCH_PREFIX, "main")
        return self.fx.ref_sha(RETIRED_BRANCH_PREFIX)

    # -- locked worktree --------------------------------------------------

    def test_locked_worktree_move_exits_non_zero_and_reports_git_message(self):
        self.lock_task_worktree()
        result = self.set_aside()
        self.assertEqual(result.failed, "worktree-move")
        self.assertNotEqual(result.returncode, 0)
        self.assertIsInstance(result.message, str)
        self.assertNotEqual(result.message.strip(), "")
        self.assertEqual(result.ran, ["parent-directory", "worktree-move"])

    def test_locked_worktree_branch_rename_is_not_run(self):
        self.lock_task_worktree()
        result = self.set_aside()
        self.assertNotIn("branch-rename", result.ran)
        self.assertEqual([a for a in result.issued if a[:1] == ["branch"]], [])

    def test_locked_worktree_and_branch_stay_as_they_were(self):
        self.lock_task_worktree()
        self.set_aside()
        self.assertEqual(self.fx.content(self.fx.task_wt), self.task_content)
        self.assertIn("locked", " ".join(self.fx.registered()[str(self.fx.task_wt)]))
        self.assertEqual(self.fx.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(self.fx.head_ref(self.fx.task_wt), f"refs/heads/{TASK_BRANCH}")
        self.assertFalse(os.path.lexists(self.retired_wt(1)))
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_locked_worktree_no_git_command_is_issued_after_the_failure(self):
        self.lock_task_worktree()
        result = self.set_aside()
        failed_move = ["worktree", "move", str(self.fx.task_wt), str(self.retired_wt(1))]
        self.assertEqual(result.issued[-1], failed_move)
        self.assertEqual(self.issued[-1], failed_move)

    # -- conflicting branch name ------------------------------------------

    def test_conflicting_branch_name_makes_the_rename_exit_non_zero_after_the_move(self):
        self.occupy_the_namespace_prefix_with_a_branch()
        result = self.set_aside()
        self.assertEqual(result.failed, "branch-rename")
        self.assertNotEqual(result.returncode, 0)
        self.assertIsInstance(result.message, str)
        self.assertNotEqual(result.message.strip(), "")
        self.assertEqual(result.ran, ["parent-directory", "worktree-move", "branch-rename"])

    def test_conflicting_branch_name_leaves_the_worktree_set_aside_and_the_branch_in_place(self):
        occupant = self.occupy_the_namespace_prefix_with_a_branch()
        self.set_aside()
        self.assertFalse(os.path.lexists(self.fx.task_wt))
        self.assertIn(str(self.retired_wt(1)), self.fx.registered())
        self.assertEqual(self.fx.content(self.retired_wt(1)), self.task_content)
        self.assertEqual(self.fx.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(self.fx.head_ref(self.retired_wt(1)), f"refs/heads/{TASK_BRANCH}")
        self.assertEqual(self.fx.ref_sha(RETIRED_BRANCH_PREFIX), occupant)
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))

    def test_conflicting_branch_name_no_git_command_is_issued_after_the_failure(self):
        self.occupy_the_namespace_prefix_with_a_branch()
        result = self.set_aside()
        failed_rename = ["branch", "-m", TASK_BRANCH, self.retired_branch(1)]
        self.assertEqual(result.issued[-1], failed_rename)
        self.assertEqual(self.issued[-1], failed_rename)


# --------------------------------------------------------------------------
# AC-5
# --------------------------------------------------------------------------


class TestAC5IsolationAndPolicy(unittest.TestCase):
    """AC-5 (NFR1, NFR2): standard library only, throwaway repositories, isolated git, no forcing."""

    def test_every_import_is_a_standard_library_module(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(imported - set(sys.stdlib_module_names), set())

    def test_the_repository_lives_under_a_temporary_directory_that_close_removes(self):
        fx = Fixture()
        self.addCleanup(fx.close)
        temp_root = Path(os.path.realpath(tempfile.gettempdir()))
        self.assertTrue(fx.repo.is_relative_to(fx.tmp))
        self.assertTrue(fx.tmp.is_relative_to(temp_root))
        self.assertFalse(fx.repo.is_relative_to(REPO_ROOT))
        self.assertTrue((fx.repo / ".git").exists())
        fx.close()
        self.assertFalse(fx.tmp.exists())

    def test_isolated_environment_drops_inherited_git_variables_and_pins_home(self):
        inherited = {"GIT_DIR": "/nonexistent/.git", "GIT_WORK_TREE": "/nonexistent", "GIT_CONFIG_COUNT": "1"}
        with mock.patch.dict(os.environ, inherited):
            env = isolated_git_env(Path("/isolated-home"))
        self.assertEqual({k for k in env if k.startswith("GIT_")}, set(OWN_GIT_VARIABLES))
        self.assertEqual(env["HOME"], "/isolated-home")
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)

    def test_git_in_the_fixture_reads_only_the_repository_configuration(self):
        fx = Fixture()
        self.addCleanup(fx.close)
        scopes = {line.split("\t")[0] for line in fx.git("config", "--list", "--show-scope").splitlines()}
        self.assertEqual(scopes, {"local"})
        self.assertEqual(fx.env["HOME"], str(fx.tmp / "home"))

    def test_forbidden_scan_flags_forcing_flags_and_worktree_remove(self):
        forcing = [
            ["worktree", "move", "-f", "a", "b"],
            ["worktree", "move", "--force", "a", "b"],
            ["worktree", "move", "-f", "-f", "a", "b"],
            ["worktree", "add", "--force", "-b", "x", "a", "y"],
            ["branch", "-M", "a", "b"],
            ["branch", "-D", "a"],
            ["branch", "-d", "--force", "a"],
            ["branch", "-fm", "a", "b"],
            ["worktree", "remove", "a"],
            ["worktree", "remove", "--force", "a"],
        ]
        for args in forcing:
            with self.subTest(args=args):
                self.assertTrue(forbidden_in(args))

    def test_forbidden_scan_accepts_the_contract_operations(self):
        wt = "/r/.claude/worktrees/em-workflow/f"
        contract = [
            ["rev-parse", "--verify", "--quiet", "refs/heads/em-workflow/f/retired/t-1"],
            ["worktree", "move", f"{wt}/t", f"{wt}/retired/t-1"],
            ["branch", "-m", "em-workflow/f/t", "em-workflow/f/retired/t-1"],
            ["worktree", "add", "-b", "em-workflow/f/t", f"{wt}/t", "em-workflow/f/integration"],
        ]
        for args in contract:
            with self.subTest(args=args):
                self.assertEqual(forbidden_in(args), [])


class TestAC5RecordedArgumentLists(GitCase):
    """AC-5: no argument list the helpers issue forces or removes."""

    def test_a_whole_set_aside_and_recreation_issues_no_forcing_argument_list(self):
        self.recreate(self.set_aside())
        operations = [a[:2] for a in self.issued]
        # non-vacuity: the three operations of the contract are in the record
        self.assertIn(["worktree", "move"], operations)
        self.assertIn(["branch", "-m"], operations)
        self.assertIn(["worktree", "add"], operations)
        for args in self.issued:
            with self.subTest(args=args):
                self.assertEqual(forbidden_in(args), [])

    def test_a_failed_set_aside_issues_no_forcing_argument_list(self):
        self.fx.git("worktree", "lock", "--reason", "held", str(self.fx.task_wt))
        self.set_aside()
        self.assertIn(["worktree", "move"], [a[:2] for a in self.issued])
        for args in self.issued:
            with self.subTest(args=args):
                self.assertEqual(forbidden_in(args), [])

    def test_the_runner_refuses_a_forcing_argument_list_without_running_it(self):
        with self.assertRaises(AssertionError):
            self.contract_git("worktree", "move", "-f", str(self.fx.task_wt), str(self.retired_wt(1)))
        self.assertTrue(self.fx.task_wt.exists())


# --------------------------------------------------------------------------
# task0004: the parent check (contract step 0)
# --------------------------------------------------------------------------


class ParentCheckCase(GitCase):
    """Fixtures and assertions shared by the parent-check cases of task0004."""

    # The precondition's probe of the branch source runs before step 0; it is
    # the only git command a set-aside stopped at step 0 may have issued.
    PRECONDITION_PROBE = ["rev-parse", "--verify", "--quiet", f"refs/heads/{TASK_BRANCH}"]

    @property
    def retired_parent(self):
        return self.fx.wt_root / "retired"

    def link_to_directory(self):
        """`$WT_ROOT/retired` as a symbolic link to a directory outside
        `$WT_ROOT` (inside the temporary directory); returns that directory."""
        outside = self.fx.tmp / "outside"
        outside.mkdir()
        self.retired_parent.symlink_to(outside)
        return outside

    def regular_file(self):
        self.retired_parent.write_text("occupant\n", encoding="utf-8")

    def dangling_link(self):
        """`$WT_ROOT/retired` as a symbolic link to a target that does not
        exist; returns that target path."""
        target = self.fx.tmp / "no-such-target"
        self.retired_parent.symlink_to(target)
        return target

    def snapshot(self):
        """Everything step 0 must leave as it found it, as plain data."""
        entry = self.retired_parent
        return {
            "branches": self.fx.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads"),
            "registered": self.fx.registered(),
            "task_worktree": self.fx.content(self.fx.task_wt),
            "task_head": self.fx.head_ref(self.fx.task_wt),
            "wt_root": sorted(p.name for p in self.fx.wt_root.iterdir()),
            "entry_exists": os.path.lexists(entry),
            "entry_link_target": os.readlink(entry) if entry.is_symlink() else None,
            "entry_text": entry.read_text(encoding="utf-8") if entry.is_file() and not entry.is_symlink() else None,
        }

    def assert_stopped_at_the_parent_check(self, result, reason, before):
        self.assertEqual(result.failed, "parent-check")
        self.assertEqual(result.parent_check, reason)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.message, reason)
        # no later step: n not chosen, no parent directory, no move, no rename
        self.assertIsNone(result.n)
        self.assertEqual(result.ran, [])
        # no git command after the check: the precondition's probe is the only one issued
        self.assertEqual(result.issued, [self.PRECONDITION_PROBE])
        self.assertEqual(self.issued, [self.PRECONDITION_PROBE])
        # the task worktree stays at its path with its uncommitted changes and untracked file
        self.assertEqual(self.fx.content(self.fx.task_wt), self.task_content)
        self.assertEqual(self.task_content[TRACKED_FILE], "readme\nedited in the task worktree\n")
        self.assertEqual(self.task_content[UNTRACKED_FILE], "untracked note\n")
        self.assertIn(str(self.fx.task_wt), self.fx.registered())
        # the task branch keeps its name and tip
        self.assertEqual(self.fx.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(self.fx.head_ref(self.fx.task_wt), f"refs/heads/{TASK_BRANCH}")
        self.assertIsNone(self.fx.ref_sha(self.retired_branch(1)))
        # nothing else changed
        self.assertEqual(self.snapshot(), before)


class TestTask0004AC3ParentCheckStopsTheSetAside(ParentCheckCase):
    """task0004 AC-3 (FR5, NFR2, TS-11, TM-3): a link or a non-directory at
    `$WT_ROOT/retired` stops the set-aside at step 0."""

    def test_link_to_a_directory_outside_wt_root_stops_at_step_0(self):
        outside = self.link_to_directory()
        (outside / "existing.txt").write_text("outside occupant\n", encoding="utf-8")
        listing = sorted(p.name for p in outside.iterdir())
        before = self.snapshot()
        result = self.set_aside()
        self.assert_stopped_at_the_parent_check(result, "symbolic link", before)
        self.assertEqual(sorted(p.name for p in outside.iterdir()), listing)
        self.assertEqual((outside / "existing.txt").read_text(encoding="utf-8"), "outside occupant\n")
        self.assertEqual(os.readlink(self.retired_parent), str(outside))

    def test_link_to_an_empty_directory_outside_wt_root_gains_no_entry(self):
        outside = self.link_to_directory()
        before = self.snapshot()
        result = self.set_aside()
        self.assert_stopped_at_the_parent_check(result, "symbolic link", before)
        self.assertEqual(list(outside.iterdir()), [])

    def test_regular_file_at_the_parent_path_stops_at_step_0(self):
        self.regular_file()
        before = self.snapshot()
        result = self.set_aside()
        self.assert_stopped_at_the_parent_check(result, "not a directory", before)
        self.assertTrue(self.retired_parent.is_file())
        self.assertEqual(self.retired_parent.read_text(encoding="utf-8"), "occupant\n")

    def test_dangling_symbolic_link_at_the_parent_path_stops_at_step_0(self):
        target = self.dangling_link()
        self.assertFalse(self.retired_parent.exists())
        before = self.snapshot()
        result = self.set_aside()
        self.assert_stopped_at_the_parent_check(result, "symbolic link", before)
        self.assertTrue(self.retired_parent.is_symlink())
        self.assertFalse(os.path.lexists(target))

    def test_recreation_is_not_run_after_a_failed_parent_check(self):
        self.link_to_directory()
        result = self.set_aside()
        with self.assertRaises(AssertionError):
            self.recreate(result)
        self.assertEqual(self.issued, [self.PRECONDITION_PROBE])

    def test_the_same_link_without_step_0_would_move_the_worktree_through_it(self):
        # Non-vacuity of the cases above: the link fixture is a real exposure.
        # Contract steps 1-4 without step 0 move the task worktree to a path
        # under the link target, outside `$WT_ROOT`.
        outside = self.link_to_directory()
        result = self.set_aside(run_parent_check=False)
        self.assertIsNone(result.failed)
        self.assertEqual(result.parent_check, "not run")
        self.assertEqual([p.name for p in outside.iterdir()], [f"{TASK}-1"])
        self.assertFalse(os.path.lexists(self.fx.task_wt))
        self.assertEqual(self.fx.content(outside / f"{TASK}-1"), self.task_content)


class TestTask0004AC4ParentCheckPasses(ParentCheckCase):
    """task0004 AC-4 (FR1, NFR2, TS-2..TS-5): with `$WT_ROOT/retired` absent or
    a real directory, step 0 passes and the set-aside runs as before."""

    def test_absent_entry_passes_and_the_parent_directory_step_creates_it(self):
        self.assertFalse(os.path.lexists(self.retired_parent))
        result = self.set_aside()
        self.assertEqual(result.parent_check, "passed")
        self.assertIsNone(result.failed)
        self.assertEqual(result.n, 1)
        self.assertTrue(self.retired_parent.is_dir())
        self.assertFalse(self.retired_parent.is_symlink())
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assert_recreated(self.recreate(result))

    def test_existing_real_directory_passes_and_is_used_as_it_is(self):
        self.retired_parent.mkdir(parents=True)
        (self.retired_parent / "keep.txt").write_text("occupant\n", encoding="utf-8")
        result = self.set_aside()
        self.assertEqual(result.parent_check, "passed")
        self.assertIsNone(result.failed)
        self.assertEqual(result.n, 1)
        self.assertEqual((self.retired_parent / "keep.txt").read_text(encoding="utf-8"), "occupant\n")
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assert_recreated(self.recreate(result))

    def test_real_directory_left_by_an_earlier_partial_set_aside_passes(self):
        # the worktree move of an interrupted set-aside created the real directory
        self.retired_wt(1).parent.mkdir(parents=True)
        proc = self.contract_git("worktree", "move", str(self.fx.task_wt), str(self.retired_wt(1)))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = self.set_aside()
        self.assertEqual(result.parent_check, "passed")
        self.assertIsNone(result.failed)
        self.assertEqual(result.ran, ["parent-directory", "branch-rename"])

    def test_every_failure_free_set_aside_records_the_check_as_passed(self):
        self.assertEqual(self.set_aside().parent_check, "passed")

    def test_a_failure_at_step_3_follows_a_passed_check(self):
        self.fx.git("worktree", "lock", "--reason", "held", str(self.fx.task_wt))
        result = self.set_aside()
        self.assertEqual(result.parent_check, "passed")
        self.assertEqual(result.failed, "worktree-move")

    def test_the_check_is_not_a_git_operation_and_issues_none_of_its_own(self):
        result = self.set_aside()
        self.assertEqual(result.parent_check, "passed")
        # the git commands of a failure-free set-aside are the contract's:
        # the precondition probe, the choice of n, the move and the rename
        self.assertEqual(
            [a[:2] for a in result.issued],
            [["rev-parse", "--verify"], ["rev-parse", "--verify"], ["worktree", "move"], ["branch", "-m"]],
        )


if __name__ == "__main__":
    unittest.main()
