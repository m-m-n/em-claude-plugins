"""Behaviour tests of em-workflow/scripts/set-aside-task.py.

Covers AC-1..AC-7 of feature-docs/set-aside-launch-prompt-scripts/tasks/task0001.md
(the classes named TestAC<n>...): the set-aside mode (IMPLEMENTATION.md SC-1),
the observe mode (SC-2), the record mode (SC-3) and the argument shape (SC-5).

The cases of tests/test_task_set_aside_git.py (the set-aside contract, the
parent check, a partial set-aside) are ported to run the script as a child
process; that module stays as it is.

Every test builds a throwaway git repository in a temporary directory, run
with an isolated git environment (no user or system configuration, a
temporary home directory, inherited GIT_* variables dropped): the main
repository on `main`, the integration branch checked out at
`.claude/worktrees/em-workflow/<feature>/integration`, and, where a test needs
them, the task branch (one commit that is not merged into the integration
branch) checked out at `<WT_ROOT>/<task>` with a modified tracked file and an
untracked file left uncommitted. The script runs as a child process with the
current interpreter and bytecode writing off, from a working directory that
is not a repository, and is never imported. Its `PATH` carries a logging shim
in front of the real git, so every git argument list the script ran is
available to the tests; the fixture's own git commands run without the shim.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "set-aside-task.py"
HELPER = REPO_ROOT / "em-workflow" / "scripts" / "journal-append-failed.py"

FEATURE = "demo-feature"
TASK = "task0001"
INTEGRATION_BRANCH = f"em-workflow/{FEATURE}/integration"
TASK_BRANCH = f"em-workflow/{FEATURE}/{TASK}"
TASK_REF = f"refs/heads/{TASK_BRANCH}"
RETIRED_PREFIX = f"em-workflow/{FEATURE}/retired"

TASK_FILE = "task.txt"
TRACKED_FILE = "README.md"
UNTRACKED_FILE = "scratch.txt"

SET_ASIDE_KEYS = {"result", "failed_op", "git_message", "retired_name"}

# A short-option cluster that forces or force-deletes: contains f, M or D.
FORCING_SHORT_CLUSTER = re.compile(r"-[A-Za-z]*[fMD][A-Za-z]*")

# The GIT_* variables the isolated environment sets itself.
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


def parse_invocation(args):
    """Split one git argument list into (repository locations, subcommand part).

    Leading options are skipped; `-C <path>` contributes a repository
    location, `-c <key=value>` is skipped together with its value.
    """
    locations = []
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C":
            if i + 1 < len(args):
                locations.append(args[i + 1])
            i += 2
        elif args[i] == "-c":
            i += 2
        else:
            i += 1
    return locations, args[i:]


def forbidden_in(args):
    """Every way one git argument list forces or removes: a `--force...`
    option, a short-option cluster with f, M or D, `worktree remove`."""
    problems = []
    for token in args:
        if token.startswith("--force") or FORCING_SHORT_CLUSTER.fullmatch(token):
            problems.append(f"forcing option {token!r}")
    _, sub = parse_invocation(args)
    if sub[:2] == ["worktree", "remove"]:
        problems.append("worktree remove")
    return problems


SHIM = """#!/bin/sh
{ for a in "$@"; do printf '%s\\n' "$a"; done; printf -- '--END--\\n'; } >> "$GIT_SHIM_LOG"
exec "REAL_GIT" "$@"
"""

# A stand-in for journal-append-failed.py that logs its argument list and then
# runs the real helper as `__main__`.
SPY_HELPER = """#!/usr/bin/env python3
import json, os, runpy, sys
with open(os.environ["HELPER_SPY_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
sys.argv[0] = REAL_HELPER
runpy.run_path(REAL_HELPER, run_name="__main__")
"""

# A stand-in helper with a fixed result: it logs its argument list, prints
# STDOUT and STDERR and exits with STATUS.
FAKE_HELPER = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["HELPER_SPY_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
sys.stdout.buffer.write(STDOUT.encode("utf-8"))
sys.stderr.buffer.write(STDERR.encode("utf-8"))
sys.exit(STATUS)
"""

# A helper planted in the working directory: if it ever runs it leaves a
# marker file and prints a well-formed outcome.
PLANTED_HELPER = """#!/usr/bin/env python3
import sys
open(MARKER, "w").write("ran")
print('{"outcome": "appended"}')
sys.exit(0)
"""


# --------------------------------------------------------------------------
# Fixture
# --------------------------------------------------------------------------


class SetAsideCase(unittest.TestCase):
    """A throwaway main repository with the integration worktree, plus the git shim."""

    def setUp(self):
        self.assertTrue(
            SCRIPT.is_file(), "the script under test does not exist: em-workflow/scripts/set-aside-task.py"
        )
        self._tmp = tempfile.TemporaryDirectory()
        # Cleanups run last-in-first-out: the directory is removed first, then
        # the check proves it is gone.
        self.addCleanup(self.assert_removed, self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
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
        self.retired_parent = self.wt_root / "retired"
        self.journal = self.wt_root / "journal.jsonl"
        self.git("worktree", "add", "-q", "-b", INTEGRATION_BRANCH, str(self.integration_wt), "main")

        # The working directory of every script run: not a repository.
        self.outside = self.tmp / "outside"
        self.outside.mkdir()

        self.git_log = self.tmp / "git-shim.log"
        self.helper_log = self.tmp / "helper-spy.log"
        shim_dir = self.tmp / "shims"
        shim_dir.mkdir()
        shim = shim_dir / "git"
        shim.write_text(SHIM.replace("REAL_GIT", shutil.which("git")), encoding="utf-8")
        shim.chmod(0o755)
        self.shim_dir = shim_dir

        self.task_tip = None
        self.integration_tip = self.ref_sha(INTEGRATION_BRANCH)
        self.task_content = None

    def assert_removed(self, path):
        self.assertFalse(os.path.exists(path), f"temporary directory not removed: {path}")

    # -- fixture builders -------------------------------------------------

    def run_git(self, args, cwd=None, env=None):
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd or self.repo),
            env=env or self.env,
            capture_output=True,
            text=True,
        )

    def git(self, *args, cwd=None):
        proc = self.run_git(args, cwd)
        if proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")
        return proc.stdout.strip()

    def git_rc(self, *args, cwd=None):
        return self.run_git(args, cwd).returncode

    def add_task(self):
        """Both sources: the task branch with one unmerged commit at the task
        worktree, plus uncommitted changes (a modified tracked file and an
        untracked file)."""
        self.git("worktree", "add", "-q", "-b", TASK_BRANCH, str(self.task_wt), INTEGRATION_BRANCH)
        (self.task_wt / TASK_FILE).write_text("task work\n", encoding="utf-8")
        self.git("add", "-A", cwd=self.task_wt)
        self.git("commit", "-q", "-m", "task work", cwd=self.task_wt)
        (self.task_wt / TRACKED_FILE).write_text("readme\nedited in the task worktree\n", encoding="utf-8")
        (self.task_wt / UNTRACKED_FILE).write_text("untracked note\n", encoding="utf-8")
        self.task_tip = self.ref_sha(TASK_BRANCH)
        self.task_content = self.content(self.task_wt)

    def add_branch_only(self):
        """Only the branch source: the task worktree is removed, the branch stays."""
        self.add_task()
        self.git("worktree", "remove", "--force", str(self.task_wt))
        self.assertFalse(os.path.lexists(self.task_wt))

    def add_worktree_only(self):
        """Only the worktree source: a registered worktree on a detached HEAD,
        with uncommitted changes; no task branch exists."""
        self.git("worktree", "add", "-q", "--detach", str(self.task_wt), INTEGRATION_BRANCH)
        (self.task_wt / TRACKED_FILE).write_text("readme\nedited in the task worktree\n", encoding="utf-8")
        (self.task_wt / UNTRACKED_FILE).write_text("untracked note\n", encoding="utf-8")
        self.task_content = self.content(self.task_wt)
        self.assertIsNone(self.ref_sha(TASK_BRANCH))

    # -- repository state -------------------------------------------------

    def ref_sha(self, branch):
        """The commit the local branch points at, or None when it does not resolve."""
        proc = self.run_git(["rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"])
        return proc.stdout.strip() if proc.returncode == 0 else None

    def branches(self):
        """Local branch name -> commit."""
        out = self.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
        result = {}
        for line in out.splitlines():
            name, sha = line.split(" ")
            result[name[len("refs/heads/"):]] = sha
        return result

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
        proc = self.run_git(["symbolic-ref", "-q", "HEAD"], cwd=worktree)
        return proc.stdout.strip() if proc.returncode == 0 else None

    def head_sha(self, worktree):
        return self.git("rev-parse", "HEAD", cwd=worktree)

    def content(self, worktree):
        """The three files of the task state as {name: text or None}."""
        return {
            name: (worktree / name).read_text(encoding="utf-8") if (worktree / name).is_file() else None
            for name in (TRACKED_FILE, TASK_FILE, UNTRACKED_FILE)
        }

    @staticmethod
    def tree(root):
        """Every entry under `root` as {relative path: (kind, data)}; links are
        not followed, file data is the content, link data is the target."""
        root = Path(root)
        entries = {}
        for dirpath, dirnames, filenames in os.walk(root):
            for name in dirnames + filenames:
                path = Path(dirpath) / name
                rel = str(path.relative_to(root))
                if path.is_symlink():
                    entries[rel] = ("link", os.readlink(path))
                elif path.is_dir():
                    entries[rel] = ("dir", None)
                else:
                    entries[rel] = ("file", path.read_bytes())
        return entries

    def full_snapshot(self):
        """Everything a read-only or refused run must leave as it found it."""
        return {
            "refs": self.git("for-each-ref", "--format=%(refname) %(objectname)"),
            "worktrees": self.git("worktree", "list", "--porcelain"),
            "wt_root": self.tree(self.wt_root),
            "git_dir": self.tree(self.repo / ".git"),
            "outside": self.tree(self.outside),
        }

    def loss_snapshot(self):
        return {"tree": self.tree(self.wt_root), "branches": self.branches(), "worktrees": set(self.registered())}

    # -- paths and names of the contract ----------------------------------

    def retired_wt(self, n):
        return self.retired_parent / f"{TASK}-{n}"

    def retired_branch(self, n):
        return f"{RETIRED_PREFIX}/{TASK}-{n}"

    # -- running the script -----------------------------------------------

    def script_env(self, extra=None):
        env = dict(self.env)
        env["PATH"] = str(self.shim_dir) + os.pathsep + env.get("PATH", "")
        env["GIT_SHIM_LOG"] = str(self.git_log)
        env["HELPER_SPY_LOG"] = str(self.helper_log)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.update(extra or {})
        return env

    def run_raw(self, argv, cwd=None, env_extra=None, script=None):
        return subprocess.run(
            [sys.executable, "-B", str(script or SCRIPT), *argv],
            cwd=str(cwd or self.outside),
            env=self.script_env(env_extra),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )

    def args(self, *flags, root=None, feature=FEATURE, task=TASK):
        return [*flags, "--project-root", str(self.repo if root is None else root), "--feature", feature, "--task", task]

    @staticmethod
    def parse_line(text):
        """The one JSON object a run printed: one ASCII line ending in a newline."""
        assert text.endswith("\n"), f"output does not end in a newline: {text!r}"
        assert len(text.splitlines()) == 1, f"output is not one line: {text!r}"
        assert text.isascii(), f"output is not ASCII: {text!r}"
        return json.loads(text)

    def set_aside(self, cwd=None, env_extra=None):
        """Run the set-aside mode: check the SC-1 output shape, the exit status,
        the git policy and that nothing was lost; return the parsed output."""
        before = self.loss_snapshot()
        proc = self.run_raw(self.args(), cwd=cwd, env_extra=env_extra)
        out = self.parse_line(proc.stdout)
        self.assertEqual(set(out), SET_ASIDE_KEYS)
        self.assertIn(out["result"], {"set_aside", "nothing", "failed"})
        self.assertEqual(proc.returncode, 1 if out["result"] == "failed" else 0, proc.stderr)
        self.assert_nothing_lost(before, self.loss_snapshot(), out["retired_name"])
        self.assert_git_policy()
        self.last_proc = proc
        return out

    def observe(self):
        proc = self.run_raw(self.args("--observe"))
        self.last_proc = proc
        return proc

    def record(self, script=None, cwd=None):
        proc = self.run_raw(self.args("--record-failure"), script=script, cwd=cwd)
        self.last_proc = proc
        return proc

    # -- the shim log -----------------------------------------------------

    def git_calls(self):
        """Every git argument list the script ran, in order."""
        if not self.git_log.exists():
            return []
        calls, current = [], []
        for line in self.git_log.read_text(encoding="utf-8").splitlines():
            if line == "--END--":
                calls.append(current)
                current = []
            else:
                current.append(line)
        return calls

    def subcommands(self):
        """The subcommand and its first argument of every logged git call."""
        return [parse_invocation(args)[1][:2] for args in self.git_calls()]

    def helper_calls(self):
        """Every argument list the stand-in helpers logged, in order."""
        if not self.helper_log.exists():
            return []
        return [json.loads(line) for line in self.helper_log.read_text(encoding="utf-8").splitlines()]

    def assert_git_policy(self):
        """Every logged git call runs against the repository at the project
        root, is one of the three contract operations, and forces or removes
        nothing."""
        for args in self.git_calls():
            with self.subTest(args=args):
                self.assertEqual(forbidden_in(args), [])
                locations, sub = parse_invocation(args)
                self.assertEqual(locations, [str(self.repo)])
                if sub[:3] == ["rev-parse", "--verify", "--quiet"]:
                    self.assertEqual(len(sub), 4)
                    self.assertTrue(sub[3].startswith(f"refs/heads/em-workflow/{FEATURE}/"), sub)
                elif sub[:2] == ["worktree", "move"]:
                    self.assertEqual(len(sub), 4)
                elif sub[:2] == ["branch", "-m"]:
                    self.assertEqual(len(sub), 4)
                else:
                    self.fail(f"git call outside the contract operations: {args}")

    def assert_only_reads(self):
        """Every logged git call is a ref resolution, which writes nothing."""
        for args in self.git_calls():
            _, sub = parse_invocation(args)
            self.assertEqual(sub[:3], ["rev-parse", "--verify", "--quiet"], args)

    def assert_nothing_lost(self, before, after, retired_name):
        """No worktree, branch or file that existed before is missing after,
        except a source that is now present under its retired name."""
        retired_rel = f"retired/{retired_name}" if retired_name else None

        def moved(rel):
            if retired_rel and (rel == TASK or rel.startswith(TASK + os.sep)):
                return retired_rel + rel[len(TASK):]
            return None

        for rel, entry in before["tree"].items():
            if after["tree"].get(rel) == entry:
                continue
            target = moved(rel)
            self.assertIsNotNone(target, f"{rel} is missing or changed after the run")
            self.assertEqual(after["tree"].get(target), entry, f"{rel} is not present at {target}")
        for name, sha in before["branches"].items():
            if after["branches"].get(name) == sha:
                continue
            self.assertTrue(
                name == TASK_BRANCH and retired_name and after["branches"].get(f"{RETIRED_PREFIX}/{retired_name}") == sha,
                f"branch {name} is missing or moved after the run",
            )
        for path in before["worktrees"]:
            if path in after["worktrees"]:
                continue
            self.assertEqual(path, str(self.task_wt), f"worktree {path} is no longer registered")
            self.assertIsNotNone(retired_name)
            self.assertIn(str(self.retired_wt_named(retired_name)), after["worktrees"])

    def retired_wt_named(self, retired_name):
        return self.retired_parent / retired_name

    # -- assertions shared by the criteria --------------------------------

    def assert_set_aside_worktree(self, n, attached_to):
        """`<WT_ROOT>/retired/<T>-<n>` is registered, holds the old working tree
        and is attached to `attached_to`."""
        path = self.retired_wt(n)
        self.assertIn(str(path), self.registered())
        self.assertEqual(self.content(path), self.task_content)
        self.assertEqual(self.head_ref(path), f"refs/heads/{attached_to}")

    def assert_recreated(self):
        """The re-creation of the existing Step I.2.a form succeeds and starts
        at the integration tip."""
        proc = self.run_git(["worktree", "add", "-b", TASK_BRANCH, str(self.task_wt), INTEGRATION_BRANCH])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.head_sha(self.task_wt), self.integration_tip)
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.integration_tip)

    def git_message_of(self, *args):
        """git's message of one failing command, run by hand in the C locale."""
        env = dict(self.env, LC_ALL="C")
        proc = self.run_git(["-C", str(self.repo), *args], env=env)
        self.assertNotEqual(proc.returncode, 0, "the command was expected to fail")
        return proc.stderr.strip()


# --------------------------------------------------------------------------
# AC-1
# --------------------------------------------------------------------------


class TestAC1SetAsideMode(SetAsideCase):
    """AC-1 (FR1; TS-1, TS-2, TS-3): the set-aside of one or both sources, the choice
    of `{n}`, and `nothing` when neither source exists."""

    def test_both_sources_are_set_aside_as_t_1_with_exactly_the_four_keys(self):
        self.add_task()
        out = self.set_aside()
        self.assertEqual(
            out,
            {"result": "set_aside", "failed_op": None, "git_message": None, "retired_name": f"{TASK}-1"},
        )
        self.assertEqual(self.last_proc.returncode, 0)

    def test_the_worktree_is_at_the_retired_path_with_its_uncommitted_changes(self):
        self.add_task()
        self.set_aside()
        self.assertFalse(os.path.lexists(self.task_wt))
        self.assertNotIn(str(self.task_wt), self.registered())
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assertEqual(self.task_content[TRACKED_FILE], "readme\nedited in the task worktree\n")
        self.assertEqual(self.task_content[UNTRACKED_FILE], "untracked note\n")

    def test_the_branch_is_renamed_and_keeps_the_unmerged_tip(self):
        self.add_task()
        self.set_aside()
        self.assertNotEqual(self.task_tip, self.integration_tip)
        self.assertEqual(self.git_rc("merge-base", "--is-ancestor", self.task_tip, INTEGRATION_BRANCH), 1)
        self.assertIsNone(self.ref_sha(TASK_BRANCH))
        self.assertEqual(self.ref_sha(self.retired_branch(1)), self.task_tip)

    def test_the_names_are_the_contract_names_spelled_out(self):
        self.add_task()
        self.set_aside()
        literal_worktree = self.repo / ".claude/worktrees/em-workflow/demo-feature/retired/task0001-1"
        self.assertIn(str(literal_worktree), self.registered())
        self.assertEqual(self.ref_sha("em-workflow/demo-feature/retired/task0001-1"), self.task_tip)

    def test_the_git_calls_are_the_contract_operations_in_order(self):
        self.add_task()
        self.set_aside()
        calls = [parse_invocation(args)[1] for args in self.git_calls()]
        self.assertEqual(
            calls,
            [
                ["rev-parse", "--verify", "--quiet", TASK_REF],
                ["rev-parse", "--verify", "--quiet", f"refs/heads/{self.retired_branch(1)}"],
                ["worktree", "move", str(self.task_wt), str(self.retired_wt(1))],
                ["branch", "-m", TASK_BRANCH, self.retired_branch(1)],
            ],
        )

    def test_recreation_after_the_set_aside_succeeds_and_starts_at_the_integration_tip(self):
        self.add_task()
        self.set_aside()
        self.assert_recreated()

    def test_an_existing_real_retired_directory_is_used_as_it_is(self):
        self.add_task()
        self.retired_parent.mkdir(parents=True)
        (self.retired_parent / "keep.txt").write_text("occupant\n", encoding="utf-8")
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual((self.retired_parent / "keep.txt").read_text(encoding="utf-8"), "occupant\n")
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))

    # -- only one source ----------------------------------------------------

    def test_branch_only_moves_only_the_branch(self):
        self.add_branch_only()
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual(out["retired_name"], f"{TASK}-1")
        self.assertIsNone(self.ref_sha(TASK_BRANCH))
        self.assertEqual(self.ref_sha(self.retired_branch(1)), self.task_tip)
        self.assertFalse(os.path.lexists(self.retired_wt(1)))
        self.assertNotIn(["worktree", "move"], self.subcommands())

    def test_worktree_only_moves_only_the_worktree(self):
        self.add_worktree_only()
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual(out["retired_name"], f"{TASK}-1")
        self.assertFalse(os.path.lexists(self.task_wt))
        self.assertIn(str(self.retired_wt(1)), self.registered())
        self.assertEqual(self.content(self.retired_wt(1)), self.task_content)
        self.assertEqual(self.branches().keys() & {self.retired_branch(1), TASK_BRANCH}, set())
        self.assertNotIn(["branch", "-m"], self.subcommands())

    def test_branch_only_skips_a_number_used_by_a_retired_ref(self):
        self.add_branch_only()
        occupant = self.ref_sha("main")
        self.git("branch", self.retired_branch(1), "main")
        out = self.set_aside()
        self.assertEqual(out["retired_name"], f"{TASK}-2")
        self.assertEqual(self.ref_sha(self.retired_branch(1)), occupant)
        self.assertEqual(self.ref_sha(self.retired_branch(2)), self.task_tip)

    def test_worktree_only_skips_a_number_used_by_an_entry_under_retired(self):
        self.add_worktree_only()
        self.retired_wt(1).mkdir(parents=True)
        (self.retired_wt(1) / "keep.txt").write_text("occupant\n", encoding="utf-8")
        out = self.set_aside()
        self.assertEqual(out["retired_name"], f"{TASK}-2")
        self.assertEqual((self.retired_wt(1) / "keep.txt").read_text(encoding="utf-8"), "occupant\n")
        self.assertIn(str(self.retired_wt(2)), self.registered())

    # -- {n} is the smallest number free as a branch name and as a path ------

    def assert_set_aside_with(self, n):
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual(out["retired_name"], f"{TASK}-{n}")
        self.assertEqual(self.ref_sha(self.retired_branch(n)), self.task_tip)
        self.assert_set_aside_worktree(n, attached_to=self.retired_branch(n))
        self.assert_recreated()

    def test_existing_set_aside_branch_name_makes_n_2(self):
        self.add_task()
        occupant = self.ref_sha("main")
        self.git("branch", self.retired_branch(1), "main")
        self.assert_set_aside_with(2)
        self.assertEqual(self.ref_sha(self.retired_branch(1)), occupant)
        self.assertFalse(os.path.lexists(self.retired_wt(1)))

    def test_existing_directory_at_the_set_aside_path_makes_n_2(self):
        self.add_task()
        occupied = self.retired_wt(1)
        occupied.mkdir(parents=True)
        (occupied / "keep.txt").write_text("occupant\n", encoding="utf-8")
        self.assert_set_aside_with(2)
        self.assertEqual(sorted(p.name for p in occupied.iterdir()), ["keep.txt"])
        self.assertEqual((occupied / "keep.txt").read_text(encoding="utf-8"), "occupant\n")
        self.assertNotIn(str(occupied), self.registered())
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))

    def test_existing_file_at_the_set_aside_path_makes_n_2(self):
        self.add_task()
        occupied = self.retired_wt(1)
        occupied.parent.mkdir(parents=True)
        occupied.write_text("occupant\n", encoding="utf-8")
        self.assert_set_aside_with(2)
        self.assertEqual(occupied.read_text(encoding="utf-8"), "occupant\n")
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))

    def test_dangling_symbolic_link_at_the_set_aside_path_makes_n_2(self):
        self.add_task()
        occupied = self.retired_wt(1)
        occupied.parent.mkdir(parents=True)
        occupied.symlink_to(self.tmp / "no-such-target")
        self.assertFalse(occupied.exists())
        self.assert_set_aside_with(2)
        self.assertTrue(occupied.is_symlink())
        self.assertEqual(os.readlink(occupied), str(self.tmp / "no-such-target"))
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))

    def test_branch_name_taken_for_n_1_and_path_taken_for_n_2_makes_n_3(self):
        self.add_task()
        self.git("branch", self.retired_branch(1), "main")
        self.retired_wt(2).mkdir(parents=True)
        self.assert_set_aside_with(3)
        self.assertIsNone(self.ref_sha(self.retired_branch(2)))

    # -- a partial set-aside of an earlier, interrupted run -------------------

    def test_branch_already_set_aside_only_the_worktree_moves_to_the_smallest_free_n(self):
        self.add_task()
        self.git("branch", "-m", TASK_BRANCH, self.retired_branch(1))
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual(out["retired_name"], f"{TASK}-2")
        self.assertNotIn(["branch", "-m"], self.subcommands())
        self.assertFalse(os.path.lexists(self.task_wt))
        self.assertIn(str(self.retired_wt(2)), self.registered())
        self.assertEqual(self.content(self.retired_wt(2)), self.task_content)
        # the branch an earlier run set aside keeps its name and tip
        self.assertEqual(self.ref_sha(self.retired_branch(1)), self.task_tip)
        self.assertIsNone(self.ref_sha(self.retired_branch(2)))
        self.assertEqual(self.head_ref(self.retired_wt(2)), f"refs/heads/{self.retired_branch(1)}")
        self.assert_recreated()

    def test_worktree_already_set_aside_only_the_branch_is_renamed(self):
        self.add_task()
        self.retired_parent.mkdir(parents=True)
        self.git("worktree", "move", str(self.task_wt), str(self.retired_wt(1)))
        out = self.set_aside()
        self.assertEqual(out["result"], "set_aside")
        self.assertEqual(out["retired_name"], f"{TASK}-2")
        self.assertNotIn(["worktree", "move"], self.subcommands())
        self.assertIsNone(self.ref_sha(TASK_BRANCH))
        self.assertEqual(self.ref_sha(self.retired_branch(2)), self.task_tip)
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))
        # the worktree an earlier run set aside keeps its path and content
        self.assertIn(str(self.retired_wt(1)), self.registered())
        self.assertFalse(os.path.lexists(self.retired_wt(2)))
        self.assertEqual(self.content(self.retired_wt(1)), self.task_content)
        self.assert_recreated()

    # -- neither source --------------------------------------------------------

    def test_neither_source_prints_nothing_with_every_other_key_null(self):
        out = self.set_aside()
        self.assertEqual(out, {"result": "nothing", "failed_op": None, "git_message": None, "retired_name": None})
        self.assertEqual(self.last_proc.returncode, 0)

    def test_neither_source_runs_no_git_write_and_creates_nothing(self):
        before = self.full_snapshot()
        self.set_aside()
        self.assert_only_reads()
        self.assertEqual(self.full_snapshot(), before)
        self.assertFalse(os.path.lexists(self.retired_parent))

    def test_neither_source_is_reported_before_the_parent_check(self):
        self.retired_parent.symlink_to(self.tmp / "no-such-target")
        out = self.set_aside()
        self.assertEqual(out["result"], "nothing")
        self.assert_only_reads()

    # -- the definition of the worktree source ---------------------------------

    def test_a_dangling_symbolic_link_at_the_task_path_is_a_present_worktree_source(self):
        self.task_wt.symlink_to(self.tmp / "no-such-target")
        out = self.set_aside()
        self.assertNotEqual(out["result"], "nothing")
        self.assertEqual(out["failed_op"], "worktree_move")
        self.assertTrue(self.task_wt.is_symlink())
        self.assertEqual(os.readlink(self.task_wt), str(self.tmp / "no-such-target"))

    # -- the repository is the one at the project root --------------------------

    def make_decoy(self):
        decoy = self.tmp / "decoy"
        decoy.mkdir()
        self.git("init", "-q", "-b", "main", cwd=decoy)
        return decoy

    def test_running_from_inside_another_repository_does_not_change_the_outcome(self):
        self.add_task()
        decoy = self.make_decoy()
        decoy_before = self.tree(decoy)
        out = self.set_aside(cwd=decoy)
        self.assertEqual(out["result"], "set_aside")
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assertEqual(self.tree(decoy), decoy_before)

    def test_repository_redirecting_environment_does_not_change_the_outcome(self):
        self.add_task()
        decoy = self.make_decoy()
        decoy_before = self.tree(decoy)
        redirect = {"GIT_DIR": str(decoy / ".git"), "GIT_WORK_TREE": str(decoy), "GIT_INDEX_FILE": str(decoy / "idx")}
        out = self.set_aside(env_extra=redirect)
        self.assertEqual(out["result"], "set_aside")
        self.assert_set_aside_worktree(1, attached_to=self.retired_branch(1))
        self.assertEqual(self.tree(decoy), decoy_before)


# --------------------------------------------------------------------------
# AC-2
# --------------------------------------------------------------------------


class TestAC2ParentCheck(SetAsideCase):
    """AC-2 (FR1; TS-4; TM-5): a link or a non-directory at `<WT_ROOT>/retired`
    stops the set-aside before `{n}` is chosen; nothing is created, moved or renamed."""

    def link_to_directory(self):
        outside = self.tmp / "link-target"
        outside.mkdir()
        self.retired_parent.symlink_to(outside)
        return outside

    def dangling_link(self):
        target = self.tmp / "no-such-target"
        self.retired_parent.symlink_to(target)
        return target

    def regular_file(self):
        self.retired_parent.write_text("occupant\n", encoding="utf-8")

    def assert_stopped_at_the_parent_check(self, out, before):
        self.assertEqual(out["result"], "failed")
        self.assertEqual(out["failed_op"], "parent_check")
        self.assertIsInstance(out["git_message"], str)
        self.assertNotEqual(out["git_message"].strip(), "")
        self.assertIsNone(out["retired_name"])
        self.assertEqual(self.last_proc.returncode, 1)
        # `{n}` is not chosen and no later step runs: the probe of the branch
        # source is the only git call
        self.assertEqual([parse_invocation(a)[1] for a in self.git_calls()], [["rev-parse", "--verify", "--quiet", TASK_REF]])
        # both sources are where they were
        self.assertEqual(self.content(self.task_wt), self.task_content)
        self.assertIn(str(self.task_wt), self.registered())
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(self.head_ref(self.task_wt), f"refs/heads/{TASK_BRANCH}")
        # no retired ref, and nothing else changed anywhere
        self.assertEqual(self.git("for-each-ref", "refs/heads/em-workflow/%s/retired" % FEATURE), "")
        self.assertEqual(self.full_snapshot(), before)

    def test_link_to_a_directory_is_refused_and_the_target_gains_nothing(self):
        self.add_task()
        target = self.link_to_directory()
        (target / "existing.txt").write_text("outside occupant\n", encoding="utf-8")
        listing = sorted(p.name for p in target.iterdir())
        before = self.full_snapshot()
        out = self.set_aside()
        self.assert_stopped_at_the_parent_check(out, before)
        self.assertEqual(sorted(p.name for p in target.iterdir()), listing)
        self.assertEqual(os.readlink(self.retired_parent), str(target))

    def test_link_to_an_empty_directory_gains_no_entry(self):
        self.add_task()
        target = self.link_to_directory()
        before = self.full_snapshot()
        out = self.set_aside()
        self.assert_stopped_at_the_parent_check(out, before)
        self.assertEqual(list(target.iterdir()), [])

    def test_dangling_symbolic_link_is_refused_and_stays_dangling(self):
        self.add_task()
        target = self.dangling_link()
        before = self.full_snapshot()
        out = self.set_aside()
        self.assert_stopped_at_the_parent_check(out, before)
        self.assertTrue(self.retired_parent.is_symlink())
        self.assertFalse(os.path.lexists(target))

    def test_regular_file_is_refused_and_nothing_appears_beside_it(self):
        self.add_task()
        self.regular_file()
        before = self.full_snapshot()
        names = sorted(p.name for p in self.wt_root.iterdir())
        out = self.set_aside()
        self.assert_stopped_at_the_parent_check(out, before)
        self.assertEqual(self.retired_parent.read_text(encoding="utf-8"), "occupant\n")
        self.assertEqual(sorted(p.name for p in self.wt_root.iterdir()), names)

    def test_link_with_only_the_branch_source_is_refused(self):
        self.add_branch_only()
        target = self.link_to_directory()
        before = self.full_snapshot()
        out = self.set_aside()
        self.assertEqual((out["result"], out["failed_op"], out["retired_name"]), ("failed", "parent_check", None))
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(list(target.iterdir()), [])
        self.assertEqual(self.full_snapshot(), before)

    def test_link_with_only_the_worktree_source_is_refused(self):
        self.add_worktree_only()
        target = self.link_to_directory()
        before = self.full_snapshot()
        out = self.set_aside()
        self.assertEqual((out["result"], out["failed_op"], out["retired_name"]), ("failed", "parent_check", None))
        self.assertEqual(self.content(self.task_wt), self.task_content)
        self.assertEqual(list(target.iterdir()), [])
        self.assertEqual(self.full_snapshot(), before)

    def test_the_reason_does_not_echo_the_link_target(self):
        self.add_task()
        target = self.tmp / "Zq9-secret-target"
        target.mkdir()
        self.retired_parent.symlink_to(target)
        out = self.set_aside()
        self.assertNotIn("Zq9", out["git_message"])

    def test_the_same_link_without_the_check_would_move_the_worktree_through_it(self):
        # Non-vacuity of the cases above: the link fixture is a real exposure.
        # The existing git command, run as the contract's steps 1-4 would run
        # it without step 0, moves the task worktree to a path under the link
        # target, outside the worktree root.
        self.add_task()
        target = self.link_to_directory()
        proc = self.run_git(["worktree", "move", str(self.task_wt), str(self.retired_wt(1))])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual([p.name for p in target.iterdir()], [f"{TASK}-1"])


# --------------------------------------------------------------------------
# AC-3
# --------------------------------------------------------------------------


class TestAC3FailureStopsTheSetAside(SetAsideCase):
    """AC-3 (FR1; TS-5, TS-6): the first failing operation ends the set-aside; no
    operation is re-run and no other git command runs in its place."""

    LOCK_REASON = "held by a running session"

    def lock_task_worktree(self):
        self.git("worktree", "lock", "--reason", self.LOCK_REASON, str(self.task_wt))

    def occupy_the_namespace_prefix_with_a_branch(self):
        """A branch named exactly `retired`: the rename cannot create
        `retired/<T>-<n>`, while the choice of `{n}` still passes."""
        self.git("branch", RETIRED_PREFIX, "main")
        return self.ref_sha(RETIRED_PREFIX)

    # -- the worktree move fails ------------------------------------------

    def test_locked_worktree_move_fails_with_gits_message_and_no_retired_name(self):
        self.add_task()
        self.lock_task_worktree()
        out = self.set_aside()
        self.assertEqual(out["result"], "failed")
        self.assertEqual(out["failed_op"], "worktree_move")
        self.assertIsNone(out["retired_name"])
        self.assertEqual(self.last_proc.returncode, 1)
        expected = self.git_message_of("worktree", "move", str(self.task_wt), str(self.retired_wt(1)))
        self.assertNotEqual(expected, "")
        self.assertEqual(out["git_message"], expected)
        self.assertIn(self.LOCK_REASON, out["git_message"])

    def test_locked_worktree_the_branch_is_not_renamed(self):
        self.add_task()
        self.lock_task_worktree()
        self.set_aside()
        self.assertNotIn(["branch", "-m"], self.subcommands())
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))

    def test_locked_worktree_stays_as_it_was(self):
        self.add_task()
        self.lock_task_worktree()
        self.set_aside()
        self.assertEqual(self.content(self.task_wt), self.task_content)
        self.assertIn("locked", " ".join(self.registered()[str(self.task_wt)]))
        self.assertEqual(self.head_ref(self.task_wt), f"refs/heads/{TASK_BRANCH}")
        self.assertFalse(os.path.lexists(self.retired_wt(1)))

    def test_locked_worktree_the_move_is_run_once_and_nothing_runs_after_it(self):
        self.add_task()
        self.lock_task_worktree()
        self.set_aside()
        failed_move = ["worktree", "move", str(self.task_wt), str(self.retired_wt(1))]
        calls = [parse_invocation(args)[1] for args in self.git_calls()]
        self.assertEqual(calls.count(failed_move), 1)
        self.assertEqual(calls[-1], failed_move)

    # -- the branch rename fails after the move ---------------------------

    def test_conflicting_branch_name_fails_the_rename_after_the_move(self):
        self.add_task()
        self.occupy_the_namespace_prefix_with_a_branch()
        out = self.set_aside()
        self.assertEqual(out["result"], "failed")
        self.assertEqual(out["failed_op"], "branch_rename")
        self.assertEqual(out["retired_name"], f"{TASK}-1")
        self.assertEqual(self.last_proc.returncode, 1)
        expected = self.git_message_of("branch", "-m", TASK_BRANCH, self.retired_branch(1))
        self.assertNotEqual(expected, "")
        self.assertEqual(out["git_message"], expected)

    def test_conflicting_branch_name_leaves_the_worktree_set_aside_and_the_branch_in_place(self):
        self.add_task()
        occupant = self.occupy_the_namespace_prefix_with_a_branch()
        self.set_aside()
        self.assertFalse(os.path.lexists(self.task_wt))
        self.assertIn(str(self.retired_wt(1)), self.registered())
        self.assertEqual(self.content(self.retired_wt(1)), self.task_content)
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)
        self.assertEqual(self.head_ref(self.retired_wt(1)), f"refs/heads/{TASK_BRANCH}")
        self.assertEqual(self.ref_sha(RETIRED_PREFIX), occupant)
        self.assertIsNone(self.ref_sha(self.retired_branch(1)))

    def test_conflicting_branch_name_the_rename_is_run_once_and_nothing_runs_after_it(self):
        self.add_task()
        self.occupy_the_namespace_prefix_with_a_branch()
        self.set_aside()
        failed_rename = ["branch", "-m", TASK_BRANCH, self.retired_branch(1)]
        calls = [parse_invocation(args)[1] for args in self.git_calls()]
        self.assertEqual(calls.count(failed_rename), 1)
        self.assertEqual(calls[-1], failed_rename)
        self.assertEqual(calls.count(["worktree", "move", str(self.task_wt), str(self.retired_wt(1))]), 1)

    def test_branch_only_rename_failure_has_no_retired_name_because_nothing_moved(self):
        self.add_branch_only()
        self.occupy_the_namespace_prefix_with_a_branch()
        out = self.set_aside()
        self.assertEqual((out["result"], out["failed_op"]), ("failed", "branch_rename"))
        self.assertIsNone(out["retired_name"])
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)

    # -- the retired directory cannot be created ---------------------------

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "a superuser can create the directory")
    def test_a_retired_directory_that_cannot_be_created_fails_with_mkdir(self):
        self.add_task()
        os.chmod(self.wt_root, 0o555)
        self.addCleanup(os.chmod, self.wt_root, 0o755)
        out = self.set_aside()
        self.assertEqual((out["result"], out["failed_op"], out["retired_name"]), ("failed", "mkdir", None))
        self.assertIsInstance(out["git_message"], str)
        self.assertNotEqual(out["git_message"].strip(), "")
        self.assertEqual(self.last_proc.returncode, 1)
        self.assertNotIn(["worktree", "move"], self.subcommands())
        self.assertNotIn(["branch", "-m"], self.subcommands())
        self.assertEqual(self.content(self.task_wt), self.task_content)
        self.assertEqual(self.ref_sha(TASK_BRANCH), self.task_tip)


# --------------------------------------------------------------------------
# AC-4
# --------------------------------------------------------------------------


class TestAC4NoForcingNoDeletionNoJournal(SetAsideCase):
    """AC-4 (NFR1; TM-7, TM-11): no forced git argument list, nothing deleted, and
    the set-aside mode never opens the journal. The scan of the git argument
    lists and the check that nothing was lost also run inside every set-aside
    scenario of AC-1 to AC-3 (the `set_aside` helper)."""

    JOURNAL_TEXT = (
        '{"event": "launched", "task": "task0001", "at": "2026-01-01T00:00:00+09:00"}\n'
        '{"event": "failed", "task": "task0002", "at": "2026-01-01T00:01:00+09:00", "reason": "orphaned"}\n'
    )

    def assert_journal_untouched(self, scenario):
        self.journal.write_bytes(self.JOURNAL_TEXT.encode("utf-8"))
        stat_before = self.journal.stat()
        scenario()
        self.assertEqual(self.journal.read_bytes(), self.JOURNAL_TEXT.encode("utf-8"))
        self.assertEqual(self.journal.stat().st_mtime_ns, stat_before.st_mtime_ns)

    # -- the scan itself ---------------------------------------------------

    def test_forbidden_scan_flags_forcing_flags_and_worktree_remove(self):
        forcing = [
            ["-C", "/r", "worktree", "move", "-f", "a", "b"],
            ["-C", "/r", "worktree", "move", "--force", "a", "b"],
            ["-C", "/r", "worktree", "move", "-f", "-f", "a", "b"],
            ["-C", "/r", "worktree", "add", "--force", "-b", "x", "a", "y"],
            ["-C", "/r", "branch", "-M", "a", "b"],
            ["-C", "/r", "branch", "-D", "a"],
            ["-C", "/r", "branch", "-d", "--force", "a"],
            ["-C", "/r", "branch", "-fm", "a", "b"],
            ["-C", "/r", "worktree", "remove", "a"],
            ["-C", "/r", "worktree", "remove", "--force", "a"],
        ]
        for args in forcing:
            with self.subTest(args=args):
                self.assertTrue(forbidden_in(args))

    def test_forbidden_scan_accepts_the_contract_operations(self):
        wt = "/r/.claude/worktrees/em-workflow/f"
        contract = [
            ["-C", "/r", "rev-parse", "--verify", "--quiet", "refs/heads/em-workflow/f/retired/t-1"],
            ["-C", "/r", "worktree", "move", f"{wt}/t", f"{wt}/retired/t-1"],
            ["-C", "/r", "branch", "-m", "em-workflow/f/t", "em-workflow/f/retired/t-1"],
        ]
        for args in contract:
            with self.subTest(args=args):
                self.assertEqual(forbidden_in(args), [])

    def test_the_shim_records_the_git_calls_of_a_whole_set_aside(self):
        # Non-vacuity of the policy checks: the three operations are in the record.
        self.add_task()
        self.set_aside()
        operations = self.subcommands()
        self.assertIn(["rev-parse", "--verify"], operations)
        self.assertIn(["worktree", "move"], operations)
        self.assertIn(["branch", "-m"], operations)

    def test_a_failed_set_aside_is_scanned_too(self):
        self.add_task()
        self.git("worktree", "lock", "--reason", "held", str(self.task_wt))
        self.set_aside()
        self.assertIn(["worktree", "move"], self.subcommands())
        for args in self.git_calls():
            self.assertEqual(forbidden_in(args), [])

    # -- the script text ---------------------------------------------------

    def test_the_script_names_no_forcing_token_and_calls_no_deletion(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        deleting = {"rmtree", "remove", "removedirs", "unlink", "rmdir"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                with self.subTest(constant=node.value[:40]):
                    self.assertNotIn(node.value, {"-f", "-D", "-M", "remove", "prune", "-d"})
                    self.assertFalse(node.value.startswith("--force"))
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                with self.subTest(call=name):
                    self.assertNotIn(name, deleting)

    # -- nothing is lost, the journal is not opened --------------------------

    def test_the_journal_is_byte_identical_after_a_set_aside(self):
        self.add_task()
        self.assert_journal_untouched(self.set_aside)

    def test_the_journal_is_byte_identical_after_nothing_to_set_aside(self):
        self.assert_journal_untouched(self.set_aside)

    def test_the_journal_is_byte_identical_after_a_failed_move(self):
        self.add_task()
        self.git("worktree", "lock", "--reason", "held", str(self.task_wt))
        self.assert_journal_untouched(self.set_aside)

    def test_the_journal_is_byte_identical_after_a_failed_parent_check(self):
        self.add_task()
        self.retired_parent.symlink_to(self.tmp / "no-such-target")
        self.assert_journal_untouched(self.set_aside)

    def test_no_journal_is_created_when_there_is_none(self):
        self.add_task()
        self.set_aside()
        self.assertFalse(os.path.lexists(self.journal))

    def test_a_set_aside_never_starts_the_journal_helper(self):
        # the helper is not even resolved: a copy of the script without it works
        self.add_task()
        lonely = self.tmp / "lonely"
        lonely.mkdir()
        shutil.copy(SCRIPT, lonely / "set-aside-task.py")
        proc = self.run_raw(self.args(), script=lonely / "set-aside-task.py")
        out = self.parse_line(proc.stdout)
        self.assertEqual(out["result"], "set_aside", proc.stderr)
        self.assertEqual(self.helper_calls(), [])


# --------------------------------------------------------------------------
# AC-5
# --------------------------------------------------------------------------


class TestAC5ObserveMode(SetAsideCase):
    """AC-5 (FR2; TS-7): `{"both_present": true}` only when both sources exist; only reads."""

    def assert_observed(self, expected):
        before = self.full_snapshot()
        proc = self.observe()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, json.dumps({"both_present": expected}) + "\n")
        self.assertEqual(self.full_snapshot(), before)
        self.assert_only_reads()
        self.assert_git_policy()

    def test_both_sources_report_true(self):
        self.add_task()
        self.assert_observed(True)

    def test_branch_only_reports_false(self):
        self.add_branch_only()
        self.assert_observed(False)

    def test_worktree_only_reports_false(self):
        self.add_worktree_only()
        self.assert_observed(False)

    def test_neither_source_reports_false(self):
        self.assert_observed(False)

    def test_the_output_is_exactly_the_documented_literal(self):
        self.add_task()
        self.assertEqual(self.observe().stdout, '{"both_present": true}\n')

    def test_a_dangling_symbolic_link_at_the_task_path_is_a_present_worktree_source(self):
        self.git("branch", TASK_BRANCH, INTEGRATION_BRANCH)
        self.task_wt.symlink_to(self.tmp / "no-such-target")
        self.assert_observed(True)

    def test_a_regular_file_at_the_task_path_is_a_present_worktree_source(self):
        self.git("branch", TASK_BRANCH, INTEGRATION_BRANCH)
        self.task_wt.write_text("occupant\n", encoding="utf-8")
        self.assert_observed(True)

    def test_a_retired_task_name_is_not_a_source(self):
        # a task already set aside has neither source under its own name
        self.add_task()
        self.set_aside()
        self.git_log.unlink()
        self.assert_observed(False)

    def test_the_mode_runs_from_any_directory_and_ignores_a_redirecting_environment(self):
        self.add_task()
        decoy = self.tmp / "decoy"
        decoy.mkdir()
        self.git("init", "-q", "-b", "main", cwd=decoy)
        proc = self.run_raw(
            self.args("--observe"),
            cwd=decoy,
            env_extra={"GIT_DIR": str(decoy / ".git"), "GIT_WORK_TREE": str(decoy)},
        )
        self.assertEqual(proc.stdout, '{"both_present": true}\n')


# --------------------------------------------------------------------------
# AC-6
# --------------------------------------------------------------------------


class TestAC6RecordMode(SetAsideCase):
    """AC-6 (FR3; TS-8; TM-9, TM-11): the record mode runs the sibling helper
    exactly once with the SC-3 arguments and reports its outcome, or the error as data."""

    OTHER = "task0002"

    def journal_text(self, *events):
        """Journal lines for (event, task) pairs, in the helper's own line format."""
        lines = []
        for event, task in events:
            entry = {"event": event, "task": task, "at": "2026-01-01T00:00:00+09:00"}
            if event == "failed":
                entry["reason"] = "orphaned"
            lines.append(json.dumps(entry))
        return "".join(line + "\n" for line in lines)

    JOURNALS = {
        "an empty journal": (),
        "no event of the task": (("launched", "task0002"), ("merged", "task0002")),
        "last event failed": (("launched", TASK), ("failed", TASK)),
        "last event launched": (("failed", TASK), ("launched", TASK)),
        "last event merged": (("launched", TASK), ("merged", TASK)),
    }

    def helper_outcome_on_a_copy(self, text):
        """The outcome the helper itself prints for this journal text, run on a copy."""
        copy = self.tmp / "expected-journal.jsonl"
        copy.write_text(text, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(HELPER), "--journal", str(copy), "--task", TASK, "--reason", "set-aside-failed"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)["outcome"], copy.read_text(encoding="utf-8")

    def make_script_dir(self, name, helper_source=None):
        directory = self.tmp / name
        directory.mkdir()
        shutil.copy(SCRIPT, directory / "set-aside-task.py")
        if helper_source is not None:
            (directory / "journal-append-failed.py").write_text(helper_source, encoding="utf-8")
        return directory / "set-aside-task.py"

    def fake_helper(self, stdout="", stderr="", status=0):
        return (
            FAKE_HELPER.replace("STDOUT", repr(stdout)).replace("STDERR", repr(stderr)).replace("STATUS", repr(status))
        )

    def assert_error_shape(self, proc):
        out = self.parse_line(proc.stdout)
        self.assertEqual(set(out), {"outcome", "error"})
        self.assertIsNone(out["outcome"])
        self.assertIsInstance(out["error"], str)
        self.assertNotEqual(out["error"].strip(), "")
        self.assertEqual(proc.returncode, 1)
        return out

    # -- the helper's own outcome -------------------------------------------

    def test_the_outcome_is_the_one_the_helper_prints_for_that_journal(self):
        for label, events in self.JOURNALS.items():
            with self.subTest(journal=label):
                text = self.journal_text(*events)
                expected, _ = self.helper_outcome_on_a_copy(text)
                self.journal.write_text(text, encoding="utf-8")
                proc = self.record()
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(self.parse_line(proc.stdout), {"outcome": expected, "error": None})

    def test_both_kinds_of_outcome_are_covered_by_the_journals(self):
        # Non-vacuity: the helper's outcome differs between the journals, so a
        # script that always printed one outcome fails the test above.
        outcomes = {
            self.helper_outcome_on_a_copy(self.journal_text(*events))[0] for events in self.JOURNALS.values()
        }
        self.assertGreater(len(outcomes), 1)

    def test_the_journal_changes_exactly_as_the_helper_changes_its_copy(self):
        for label, events in self.JOURNALS.items():
            with self.subTest(journal=label):
                text = self.journal_text(*events)
                expected, copy_after = self.helper_outcome_on_a_copy(text)
                self.journal.write_text(text, encoding="utf-8")
                self.record()
                after = self.journal.read_text(encoding="utf-8")
                self.assertEqual(len(after.splitlines()), len(copy_after.splitlines()))
                self.assertTrue(after.startswith(text))
                if expected == "appended":
                    appended = json.loads(after.splitlines()[-1])
                    self.assertEqual(
                        (appended["event"], appended["task"], appended["reason"]), ("failed", TASK, "set-aside-failed")
                    )
                else:
                    self.assertEqual(after, text)

    def test_the_helper_runs_exactly_once_with_the_record_arguments_and_no_launch_identity(self):
        spy = self.make_script_dir("spied", SPY_HELPER.replace("REAL_HELPER", repr(str(HELPER))))
        for label, events in self.JOURNALS.items():
            with self.subTest(journal=label):
                self.helper_log.unlink(missing_ok=True)
                self.journal.write_text(self.journal_text(*events), encoding="utf-8")
                proc = self.record(script=spy)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(
                    self.helper_calls(),
                    [["--journal", str(self.journal), "--task", TASK, "--reason", "set-aside-failed"]],
                )
                self.assertNotIn("--launch-at", self.helper_calls()[0])

    def test_no_git_command_runs(self):
        self.journal.write_text(self.journal_text(("failed", TASK)), encoding="utf-8")
        self.record()
        self.assertEqual(self.git_calls(), [])

    def test_a_planted_helper_in_the_working_directory_is_not_used(self):
        planted = self.tmp / "planted"
        planted.mkdir()
        marker = planted / "marker"
        (planted / "journal-append-failed.py").write_text(
            PLANTED_HELPER.replace("MARKER", repr(str(marker))), encoding="utf-8"
        )
        text = self.journal_text(("launched", TASK))
        expected, _ = self.helper_outcome_on_a_copy(text)
        self.journal.write_text(text, encoding="utf-8")
        proc = self.record(cwd=planted)
        self.assertEqual(self.parse_line(proc.stdout), {"outcome": expected, "error": None})
        self.assertFalse(marker.exists())

    # -- the helper cannot be resolved or fails ------------------------------

    def test_an_absent_journal_reports_the_helpers_diagnostics_as_data(self):
        self.assertFalse(self.journal.exists())
        direct = subprocess.run(
            [sys.executable, "-B", str(HELPER), "--journal", str(self.journal), "--task", TASK, "--reason", "set-aside-failed"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(direct.returncode, 0)
        proc = self.record()
        out = self.assert_error_shape(proc)
        self.assertIn(str(direct.returncode), out["error"])
        self.assertIn(direct.stderr.strip(), out["error"])
        self.assertFalse(self.journal.exists())

    def test_a_missing_helper_with_another_one_in_the_working_directory_prints_the_error_shape(self):
        planted = self.tmp / "planted"
        planted.mkdir()
        marker = planted / "marker"
        (planted / "journal-append-failed.py").write_text(
            PLANTED_HELPER.replace("MARKER", repr(str(marker))), encoding="utf-8"
        )
        self.journal.write_text(self.journal_text(("launched", TASK)), encoding="utf-8")
        before = self.journal.read_bytes()
        lonely = self.make_script_dir("lonely")
        proc = self.record(script=lonely, cwd=planted)
        self.assert_error_shape(proc)
        self.assertFalse(marker.exists())
        self.assertEqual(self.journal.read_bytes(), before)
        self.assertEqual(self.git_calls(), [])

    def test_a_missing_helper_is_not_found_through_the_path_or_the_project_root(self):
        planted = self.tmp / "planted-on-path"
        planted.mkdir()
        marker = planted / "marker"
        (planted / "journal-append-failed.py").write_text(
            PLANTED_HELPER.replace("MARKER", repr(str(marker))), encoding="utf-8"
        )
        (self.repo / "journal-append-failed.py").write_text(
            PLANTED_HELPER.replace("MARKER", repr(str(marker))), encoding="utf-8"
        )
        lonely = self.make_script_dir("lonely-two")
        proc = self.run_raw(
            self.args("--record-failure"),
            script=lonely,
            env_extra={"PATH": str(planted) + os.pathsep + os.environ.get("PATH", "")},
        )
        self.assert_error_shape(proc)
        self.assertFalse(marker.exists())

    def test_a_helper_exiting_non_zero_reports_its_status_and_diagnostics(self):
        script = self.make_script_dir("failing", self.fake_helper(stderr="boom diag\nsecond line\n", status=3))
        proc = self.record(script=script)
        out = self.assert_error_shape(proc)
        self.assertIn("3", out["error"])
        self.assertIn("boom diag", out["error"])
        self.assertIn("second line", out["error"])
        self.assertEqual(len(self.helper_calls()), 1)

    def test_a_helper_printing_no_outcome_reports_the_error_shape(self):
        outputs = ["", "not json\n", "{}\n", '{"outcome": null}\n', '{"outcome": "weird"}\n', "[1]\n", '"appended"\n']
        for index, stdout in enumerate(outputs):
            with self.subTest(stdout=stdout):
                self.helper_log.unlink(missing_ok=True)
                script = self.make_script_dir(f"silent{index}", self.fake_helper(stdout=stdout, status=0))
                proc = self.record(script=script)
                self.assert_error_shape(proc)
                self.assertEqual(len(self.helper_calls()), 1)

    def test_a_helper_outcome_of_each_allowed_kind_is_passed_through(self):
        for outcome in ("appended", "noop_terminal", "launch_changed"):
            with self.subTest(outcome=outcome):
                script = self.make_script_dir(
                    f"fake-{outcome}", self.fake_helper(stdout=json.dumps({"outcome": outcome, "task": TASK}) + "\n")
                )
                proc = self.record(script=script)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(self.parse_line(proc.stdout), {"outcome": outcome, "error": None})

    def test_helper_diagnostics_are_ascii_escaped_json_string_data(self):
        script = self.make_script_dir("escaped", self.fake_helper(stderr="d\u00e9j\u00e0 vu \u2028 end\n", status=4))
        proc = self.record(script=script)
        out = self.assert_error_shape(proc)
        self.assertTrue(proc.stdout.isascii())
        self.assertIn("d\u00e9j\u00e0 vu \u2028 end", out["error"])


# --------------------------------------------------------------------------
# AC-7
# --------------------------------------------------------------------------


class TestAC7ArgumentShapeAndTestPolicy(SetAsideCase):
    """AC-7 (NFR3, NFR5; TM-6): an argument off the shape is an argument error (exit
    2, empty stdout, a fixed diagnostic, nothing changed); the tests use the
    standard library and throwaway repositories with an isolated git."""

    MODES = {"set-aside": [], "observe": ["--observe"], "record": ["--record-failure"]}

    def off_shape_cases(self):
        """(label, argument list builder input) as (label, flags-independent arguments, echo probe)."""
        root = str(self.repo)
        good = ["--project-root", root, "--feature", FEATURE, "--task", TASK]

        def with_value(option, value):
            args = list(good)
            args[args.index(option) + 1] = value
            return args

        cases = []
        for value in ["", "Demo", "-demo", "demo/feature", "demo/../Zq9", "../Zq9", "demo feature Zq9",
                      "demo\n", "d\u00e9mo-Zq9", "demo_feature", "demo.feature", "Zq9", "demo\u2028x"]:
            cases.append((f"feature {value!r}", with_value("--feature", value), "Zq9" if "Zq9" in value else None))
        for value in ["", "task", "Task0001", "task0001x", "task0001\n", "task-1", "../task0001", "task1/Zq9",
                      "task\uff10\uff10\uff10\uff11", "0001", "Zq9task1", " task0001"]:
            cases.append((f"task {value!r}", with_value("--task", value), "Zq9" if "Zq9" in value else None))
        for value in ["relative/Zq9", ".", "", "./Zq9", "~/Zq9", "Zq9"]:
            cases.append((f"project root {value!r}", with_value("--project-root", value), "Zq9" if "Zq9" in value else None))
        for option in ("--project-root", "--feature", "--task"):
            rest = list(good)
            index = rest.index(option)
            del rest[index:index + 2]
            cases.append((f"missing {option}", rest, None))
        cases.append(("repeated --task", good + ["--task", "task0002"], None))
        cases.append(("repeated --feature", good + ["--feature", FEATURE], None))
        cases.append(("unknown option", good + ["--force"], None))
        cases.append(("positional argument", good + ["extra-Zq9"], "Zq9"))
        cases.append(("abbreviated option", ["--project", root, "--feature", FEATURE, "--task", TASK], None))
        cases.append(("short option", ["-p", root, "--feature", FEATURE, "--task", TASK], None))
        cases.append(("option without value", good[:-1], None))
        cases.append(("value starting with a hyphen", ["--project-root", root, "--feature", "-x", "--task", TASK], None))
        cases.append(("no arguments", [], None))
        return cases

    def test_every_off_shape_argument_exits_2_with_empty_stdout_and_changes_nothing(self):
        self.add_task()
        before = self.full_snapshot()
        count = 0
        for mode, flags in self.MODES.items():
            for label, args, probe in self.off_shape_cases():
                with self.subTest(mode=mode, case=label):
                    proc = self.run_raw([*flags, *args])
                    count += 1
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertEqual(proc.stdout, "")
                    self.assertNotEqual(proc.stderr.strip(), "")
                    if probe:
                        self.assertNotIn(probe, proc.stderr)
        self.assertGreater(count, 60)
        self.assertEqual(self.git_calls(), [])
        self.assertEqual(self.helper_calls(), [])
        self.assertEqual(self.full_snapshot(), before)

    def test_observe_together_with_record_failure_exits_2_in_either_order(self):
        self.add_task()
        before = self.full_snapshot()
        for flags in (["--observe", "--record-failure"], ["--record-failure", "--observe"]):
            with self.subTest(flags=flags):
                proc = self.run_raw(self.args(*flags))
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertNotEqual(proc.stderr.strip(), "")
        self.assertEqual(self.git_calls(), [])
        self.assertEqual(self.full_snapshot(), before)

    def test_a_flag_given_twice_or_with_a_value_exits_2(self):
        for flags in (["--observe", "--observe"], ["--record-failure", "--record-failure"], ["--observe=1"]):
            with self.subTest(flags=flags):
                proc = self.run_raw(self.args(*flags))
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_the_same_arguments_with_a_valid_shape_are_accepted_in_each_mode(self):
        # Control for the cases above: each rejected command line differs from
        # an accepted one in a single element.
        self.add_task()
        self.journal.write_text("", encoding="utf-8")
        for mode, flags in self.MODES.items():
            with self.subTest(mode=mode):
                proc = self.run_raw(self.args(*flags))
                self.assertIn(proc.returncode, (0, 1), proc.stderr)
                self.assertNotEqual(proc.stdout, "")

    def test_the_equals_form_of_a_value_option_is_accepted(self):
        self.add_task()
        proc = self.run_raw(
            ["--observe", f"--project-root={self.repo}", f"--feature={FEATURE}", f"--task={TASK}"]
        )
        self.assertEqual(proc.stdout, '{"both_present": true}\n')

    def test_no_bytecode_is_written_beside_the_script(self):
        self.add_task()
        self.set_aside()
        self.observe()
        self.journal.write_text("", encoding="utf-8")
        self.record()
        cache = SCRIPT.parent / "__pycache__"
        stale = sorted(p.name for p in cache.glob("set-aside-task*")) if cache.is_dir() else []
        self.assertEqual(stale, [])

    # -- the tests themselves ---------------------------------------------

    def test_every_import_of_this_module_is_a_standard_library_module(self):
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

    def test_the_repository_lives_under_a_temporary_directory_outside_this_checkout(self):
        temp_root = Path(os.path.realpath(tempfile.gettempdir()))
        self.assertTrue(self.repo.is_relative_to(self.tmp))
        self.assertTrue(self.tmp.is_relative_to(temp_root))
        self.assertFalse(self.repo.is_relative_to(REPO_ROOT))
        self.assertTrue((self.repo / ".git").exists())

    def test_the_isolated_environment_drops_inherited_git_variables_and_pins_home(self):
        inherited = {"GIT_DIR": "/nonexistent/.git", "GIT_WORK_TREE": "/nonexistent", "GIT_CONFIG_COUNT": "1"}
        saved = {k: os.environ.get(k) for k in inherited}
        os.environ.update(inherited)
        try:
            env = isolated_git_env(Path("/isolated-home"))
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.assertEqual({k for k in env if k.startswith("GIT_")}, set(OWN_GIT_VARIABLES))
        self.assertEqual(env["HOME"], "/isolated-home")
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)

    def test_git_in_the_fixture_reads_only_the_repository_configuration(self):
        scopes = {line.split("\t")[0] for line in self.git("config", "--list", "--show-scope").splitlines()}
        self.assertEqual(scopes, {"local"})
        self.assertEqual(self.env["HOME"], str(self.tmp / "home"))


if __name__ == "__main__":
    unittest.main()
