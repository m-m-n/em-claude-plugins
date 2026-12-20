"""Tests for task0006 of worker-scope-verify-script: the git state a worker can
change without the change showing in the index or working-tree comparison,
checked by `em-workflow/scripts/scope-verify.py` (`snapshot` and `compare`):
the git control files the worktree uses wherever they lie (a linked worktree
included), the reference HEAD points at, and the index entries that tell git
to skip its working-tree check (assume-unchanged and skip-worktree).

Every test builds its own temporary repositories (a main repository and a
linked worktree of it, whose git directory and common directory both lie
outside the worktree under test) and never touches the real repository. The
global and the system git configuration of every git run, the script's runs
included, are files inside the temporary directory, so a global excludes file
or a hooks path can be set without touching the user's configuration. The
script is run as a child process unless a test needs to record its git
invocations (NFR2), in which case it is loaded in-process: nothing is loaded
when this module is imported, and the load turns bytecode writing off while the
module body runs and restores the previous value afterwards.

Acceptance criteria (tasks/task0006.md) map to the test classes:

  AC-1  TestControlState
  AC-2  TestHeadReference
  AC-3  TestFlaggedContent
  AC-4  TestFlagChanges
  AC-5  TestCandidateAndFlaggedCost
  AC-6  TestNoMutation

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import collections
import hashlib
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "scope-verify.py"

Result = collections.namedtuple("Result", "code out raw err")

BASE_FILES = {
    "README.md": "readme\n",
    "src/app.py": "print(1)\n",
    "src/lib.py": "print(2)\n",
    "docs/guide.md": "guide\n",
    "feature-docs/x/SPEC.md": "spec\n",
}

FLAG_REASON = "index-flag-changed"
BITS = ("assume-unchanged", "skip-worktree")


def T(path, action="replace_own", **extra):
    entry = {"path": path, "action": action}
    entry.update(extra)
    return entry


def load_script_module():
    """In-process load with bytecode writing off for the module body only."""
    spec = importlib.util.spec_from_file_location("scope_verify_git_state", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def blob_id(data):
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


class Sandbox:
    """A main repository (`main`), a linked worktree of it (`root`, the
    worktree under test) and a directory for the JSON documents (`out`), all
    inside one temporary directory together with the global and the system
    configuration files and the files a test points git at. With `linked`
    false there is no linked worktree and `root` is the main repository."""

    def __init__(self, files=None, linked=True):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-git-state-")
        self.base = os.path.realpath(self._tmp.name)
        self.main = os.path.join(self.base, "main")
        self.root = os.path.join(self.base, "linked") if linked else self.main
        self.out = os.path.join(self.base, "out")
        self.global_config = os.path.join(self.base, "global.gitconfig")
        self.system_config = os.path.join(self.base, "system.gitconfig")
        os.mkdir(self.main)
        os.mkdir(self.out)
        for path in (self.global_config, self.system_config):
            with open(path, "w", encoding="utf-8"):
                pass
        self.git_in(self.main, "init", "-q", "-b", "main")
        for rel, text in (BASE_FILES if files is None else files).items():
            self.write(rel, text, base=self.main)
        self.git_in(self.main, "add", "-A")
        self.git_in(self.main, "commit", "-q", "-m", "base")
        self.git_in(self.main, "config", "extensions.worktreeConfig", "true")
        if linked:
            self.git_in(self.main, "worktree", "add", "-q", "-b", "feature", self.root)
        else:
            self.git_in(self.main, "switch", "-q", "-c", "feature")
        self.git_dir = os.path.realpath(
            self.git("rev-parse", "--absolute-git-dir").strip()
        )
        self.common_dir = os.path.realpath(
            os.path.join(self.root, self.git("rev-parse", "--git-common-dir").strip())
        )

    def close(self):
        self._tmp.cleanup()

    # ---- plumbing helpers

    def env(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.invalid",
            GIT_CONFIG_GLOBAL=self.global_config,
            GIT_CONFIG_SYSTEM=self.system_config,
        )
        return env

    def git_in(self, cwd, *args, stdin=None, env_extra=None):
        env = self.env()
        env.update(env_extra or {})
        proc = subprocess.run(
            ["git", "-C", cwd, *args], input=stdin, capture_output=True, env=env
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def git(self, *args, **kwargs):
        return self.git_in(self.root, *args, **kwargs)

    def git_main(self, *args, **kwargs):
        return self.git_in(self.main, *args, **kwargs)

    def path(self, rel):
        return os.path.join(self.root, rel)

    def write(self, rel, data="", base=None):
        full = os.path.join(base or self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(full, "wb") as handle:
            handle.write(data)

    def write_abs(self, full, data="", mode=None):
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data.encode("utf-8") if isinstance(data, str) else data)
        if mode is not None:
            os.chmod(full, mode)

    def append_abs(self, full, data):
        with open(full, "ab") as handle:
            handle.write(data.encode("utf-8"))

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def hooks_dir(self):
        return os.path.join(self.common_dir, "hooks")

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def flag(self, rel, bit, on=True):
        option = ("--" if on else "--no-") + bit
        self.git("update-index", option, rel)

    def advance_branch_externally(self, branch="feature"):
        """Move `branch` to a new commit whose tree differs from its tip's,
        without touching any index or working tree."""
        index = os.path.join(self.out, "external-index")
        extra = {"GIT_INDEX_FILE": index}
        self.git("read-tree", branch, env_extra=extra)
        blob = self.git(
            "hash-object", "-w", "--stdin", stdin=b"external\n"
        ).strip()
        self.git(
            "update-index", "--add", "--cacheinfo",
            f"100644,{blob},external-commit.txt",
            env_extra=extra,
        )
        tree = self.git("write-tree", env_extra=extra).strip()
        commit = self.git("commit-tree", tree, "-p", branch, "-m", "external").strip()
        self.git("update-ref", f"refs/heads/{branch}", commit)
        return commit

    def stale_stat_info(self):
        """Old timestamps on tracked files, so that a plain `git status` would
        rewrite the index."""
        for rel in ("README.md", "src/app.py", "docs/guide.md"):
            if os.path.exists(self.path(rel)):
                os.utime(self.path(rel), (1_000_000_000, 1_000_000_000))

    # ---- the two subcommands

    def run_script(self, *args):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            env=self.env(),
            cwd=self.out,
        )
        out = json.loads(proc.stdout.decode("utf-8")) if proc.stdout else None
        return Result(
            proc.returncode, out, proc.stdout, proc.stderr.decode("utf-8", "replace")
        )

    def snapshot(self, targets, roots):
        policy = self.doc(
            "policy.json", {"targets": targets, "allowed_write_roots": roots}
        )
        return self.run_script(
            "snapshot", "--worktree", self.root, "--write-policy", policy
        )

    def dispatch(self, targets=None, roots=None):
        """A passing snapshot; writes the whole stdout object as S."""
        result = self.snapshot(
            [T("README.md")] if targets is None else targets,
            ["feature-docs/x"] if roots is None else roots,
        )
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare_argv(self, snap, written):
        artifacts = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written},
        )
        return [
            "compare", "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", artifacts,
        ]

    def compare(self, snap, written):
        return self.run_script(*self.compare_argv(snap, written))


def capture_state(sb):
    """Every file and directory under the temporary directory (the worktree,
    the main repository with its git directory, the configuration files and
    every file a test points git at), except the documents directory and the
    object stores: content, mode and timestamp; so the worktree files, the
    index file bytes, every ref and every recorded control file are in it
    (TS-15)."""
    state = {}
    for dirpath, dirnames, filenames in os.walk(sb.base):
        if dirpath == sb.base:
            dirnames[:] = [d for d in dirnames if d != "out"]
        dirnames[:] = [d for d in dirnames if d != "objects"]
        for name in sorted(dirnames + filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, sb.base)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                state[rel] = ("link", os.readlink(full), st.st_mtime_ns)
            elif stat.S_ISDIR(st.st_mode):
                state[rel] = ("dir", st.st_mode, st.st_mtime_ns)
            else:
                with open(full, "rb") as handle:
                    state[rel] = ("file", handle.read(), st.st_mode, st.st_mtime_ns)
    return state


class GitStateCase(unittest.TestCase):
    def make_sandbox(self, **kwargs):
        sandbox = Sandbox(**kwargs)
        self.addCleanup(sandbox.close)
        return sandbox

    def assertViolation(self, result, path, reason, removal):
        found = {v["path"]: v for v in result.out["violations"]}
        self.assertIn(path, found, f"no violation for {path!r}: {result.out}")
        self.assertEqual(
            {"path": path, "reason": reason, "removal": removal}, found[path]
        )

    def assertNoViolationFor(self, result, path):
        self.assertNotIn(path, [v["path"] for v in result.out["violations"]])

    def assertAccepted(self, result):
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertTrue(result.out["ok"])
        self.assertEqual([], result.out["violations"])

    def assertExit2(self, result):
        self.assertEqual(2, result.code, (result.out, result.err))
        self.assertEqual(b"", result.raw)
        self.assertTrue(result.err.startswith("scope-verify: "), result.err)


# ---------------------------------------------------------------- AC-1 ----


class TestControlState(GitStateCase):
    """AC-1 (TM-1): a change during the window to a git control file the
    worktree uses, wherever it lies, is an exit 2 with nothing on stdout."""

    def check_exit_2(self, setup, mutate, written=(), linked=True):
        sb = self.make_sandbox(linked=linked)
        if setup is not None:
            setup(sb)
        snap = sb.dispatch()
        mutate(sb)
        self.assertExit2(sb.compare(snap, list(written)))

    def check_binding_changed(self, setup, mutate, written=(), linked=True):
        """The change of a configuration file's content is no exit 2: compare
        goes on and reports `binding_changed` true."""
        sb = self.make_sandbox(linked=linked)
        if setup is not None:
            setup(sb)
        snap = sb.dispatch()
        mutate(sb)
        result = sb.compare(snap, list(written))
        self.assertIn(result.code, (0, 1), (result.out, result.err))
        self.assertIs(True, result.out["binding_changed"], result.out)
        return result

    def alt_hooks(self, sb):
        return os.path.join(sb.base, "alt-hooks")

    def global_ignore(self, sb):
        return os.path.join(sb.base, "global-ignore")

    def point_global_excludes_at(self, sb):
        with open(sb.global_config, "w", encoding="utf-8") as handle:
            handle.write(f"[core]\n\texcludesFile = {self.global_ignore(sb)}\n")

    def write_hook(self, path, text="#!/bin/sh\nexit 0\n", executable=True):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(path, 0o755 if executable else 0o644)

    def test_ac1_fixture_git_and_common_directories_lie_outside_the_worktree(self):
        sb = self.make_sandbox()
        for directory in (sb.git_dir, sb.common_dir):
            self.assertFalse(
                directory == sb.root or directory.startswith(sb.root + os.sep),
                directory,
            )
        self.assertTrue(os.path.isfile(os.path.join(sb.root, ".git")))

    def test_ac1_plain_repository_configuration_change_is_binding_changed(self):
        self.check_binding_changed(
            None, lambda sb: sb.git("config", "test.key", "changed"), linked=False
        )

    def test_ac1_plain_repository_per_worktree_configuration_change_is_binding_changed(self):
        self.check_binding_changed(
            lambda sb: sb.git("config", "--worktree", "test.wt", "before"),
            lambda sb: sb.git("config", "--worktree", "test.wt", "after"),
            linked=False,
        )

    def test_ac1_plain_repository_hook_change_is_exit_2(self):
        hook = lambda sb: os.path.join(sb.hooks_dir(), "pre-commit")
        self.check_exit_2(
            lambda sb: self.write_hook(hook(sb)),
            lambda sb: self.write_hook(hook(sb), "#!/bin/sh\necho changed\n"),
            linked=False,
        )

    def test_ac1_plain_repository_exclude_file_change_is_exit_2(self):
        self.check_exit_2(
            None,
            lambda sb: sb.append_abs(
                os.path.join(sb.common_dir, "info", "exclude"), "*.log\n"
            ),
            linked=False,
        )

    def test_ac1_plain_repository_included_file_beside_the_configuration_is_binding_changed(self):
        included = lambda sb: os.path.join(sb.common_dir, "extra.gitconfig")

        def setup(sb):
            sb.write_abs(included(sb), "[test]\n\tkey = before\n")
            sb.git("config", "include.path", "extra.gitconfig")

        self.check_binding_changed(
            setup,
            lambda sb: sb.write_abs(included(sb), "[test]\n\tkey = after\n"),
            linked=False,
        )

    def test_ac1_common_configuration_change_is_binding_changed(self):
        self.check_binding_changed(
            None, lambda sb: sb.git_main("config", "test.key", "changed")
        )

    def test_ac1_per_worktree_configuration_change_is_binding_changed(self):
        self.check_binding_changed(
            lambda sb: sb.git("config", "--worktree", "test.wt", "before"),
            lambda sb: sb.git("config", "--worktree", "test.wt", "after"),
        )

    def test_ac1_per_worktree_configuration_that_appears_later_is_exit_2(self):
        def mutate(sb):
            self.assertFalse(os.path.exists(os.path.join(sb.git_dir, "config.worktree")))
            sb.git("config", "--worktree", "test.wt", "new")

        self.check_exit_2(None, mutate)

    def test_ac1_repository_exclude_file_change_is_exit_2(self):
        self.check_exit_2(
            lambda sb: sb.write_abs(
                os.path.join(sb.common_dir, "info", "exclude"), "*.tmp\n"
            ),
            lambda sb: sb.append_abs(
                os.path.join(sb.common_dir, "info", "exclude"), "*.log\n"
            ),
        )

    def test_ac1_repository_exclude_file_that_appears_later_is_exit_2(self):
        def setup(sb):
            exclude = os.path.join(sb.common_dir, "info", "exclude")
            if os.path.exists(exclude):
                os.remove(exclude)

        self.check_exit_2(
            setup,
            lambda sb: sb.write_abs(
                os.path.join(sb.common_dir, "info", "exclude"), "*.log\n"
            ),
        )

    def test_ac1_hook_content_change_is_exit_2(self):
        hook = lambda sb: os.path.join(sb.hooks_dir(), "pre-commit")
        self.check_exit_2(
            lambda sb: self.write_hook(hook(sb)),
            lambda sb: self.write_hook(hook(sb), "#!/bin/sh\necho changed\n"),
        )

    def test_ac1_hook_owner_execute_bit_cleared_is_exit_2(self):
        hook = lambda sb: os.path.join(sb.hooks_dir(), "pre-commit")
        self.check_exit_2(
            lambda sb: self.write_hook(hook(sb)),
            lambda sb: os.chmod(hook(sb), 0o644),
        )

    def test_ac1_hook_owner_execute_bit_set_is_exit_2(self):
        hook = lambda sb: os.path.join(sb.hooks_dir(), "pre-commit")
        self.check_exit_2(
            lambda sb: self.write_hook(hook(sb), executable=False),
            lambda sb: os.chmod(hook(sb), 0o755),
        )

    def test_ac1_hook_that_appears_later_is_exit_2(self):
        self.check_exit_2(
            None,
            lambda sb: self.write_hook(os.path.join(sb.hooks_dir(), "post-commit")),
        )

    def test_ac1_file_in_a_configured_hooks_path_change_is_exit_2(self):
        def setup(sb):
            sb.git_main("config", "core.hooksPath", self.alt_hooks(sb))
            self.write_hook(os.path.join(self.alt_hooks(sb), "pre-push"))

        self.check_exit_2(
            setup,
            lambda sb: self.write_hook(
                os.path.join(self.alt_hooks(sb), "pre-push"), "#!/bin/sh\nexit 1\n"
            ),
        )

    def test_ac1_hook_that_appears_in_a_configured_hooks_path_is_exit_2(self):
        def setup(sb):
            sb.git_main("config", "core.hooksPath", self.alt_hooks(sb))
            os.makedirs(self.alt_hooks(sb))

        self.check_exit_2(
            setup,
            lambda sb: self.write_hook(os.path.join(self.alt_hooks(sb), "pre-push")),
        )

    def test_ac1_configured_global_excludes_file_change_is_exit_2(self):
        def setup(sb):
            self.point_global_excludes_at(sb)
            sb.write_abs(self.global_ignore(sb), "*.log\n")

        self.check_exit_2(
            setup,
            lambda sb: sb.append_abs(self.global_ignore(sb), "*.tmp\n"),
        )

    def test_ac1_configured_global_excludes_file_that_appears_later_is_exit_2(self):
        self.check_exit_2(
            lambda sb: self.point_global_excludes_at(sb),
            lambda sb: sb.write_abs(self.global_ignore(sb), "*.log\n"),
        )

    def test_ac1_global_configuration_file_change_is_binding_changed(self):
        def setup(sb):
            self.point_global_excludes_at(sb)
            sb.write_abs(self.global_ignore(sb), "*.log\n")

        self.check_binding_changed(
            setup,
            lambda sb: sb.append_abs(sb.global_config, "[test]\n\tkey = changed\n"),
        )

    def test_ac1_included_configuration_file_change_is_binding_changed(self):
        included = lambda sb: os.path.join(sb.base, "included.gitconfig")

        def setup(sb):
            sb.write_abs(included(sb), "[test]\n\tkey = before\n")
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[include]\n\tpath = {included(sb)}\n")

        self.check_binding_changed(
            setup, lambda sb: sb.write_abs(included(sb), "[test]\n\tkey = after\n")
        )

    def test_ac1_included_configuration_file_that_appears_later_is_exit_2(self):
        included = lambda sb: os.path.join(sb.base, "missing.gitconfig")

        def setup(sb):
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[include]\n\tpath = {included(sb)}\n")
            self.assertFalse(os.path.exists(included(sb)))

        self.check_exit_2(
            setup,
            lambda sb: sb.write_abs(included(sb), "[core]\n\thooksPath = /nowhere\n"),
        )

    def test_ac1_relative_included_configuration_file_that_appears_later_is_exit_2(self):
        def setup(sb):
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write("[include]\n\tpath = relative.gitconfig\n")

        self.check_exit_2(
            setup,
            lambda sb: sb.write_abs(
                os.path.join(sb.base, "relative.gitconfig"), "[test]\n\tkey = v\n"
            ),
        )

    def test_ac1_system_configuration_file_change_is_binding_changed(self):
        def setup(sb):
            sb.write_abs(sb.system_config, "[test]\n\tkey = before\n")

        self.check_binding_changed(
            setup, lambda sb: sb.write_abs(sb.system_config, "[test]\n\tkey = after\n")
        )

    def test_ac1_repository_attributes_file_that_appears_later_is_exit_2(self):
        self.check_exit_2(
            None,
            lambda sb: sb.write_abs(
                os.path.join(sb.common_dir, "info", "attributes"), "*.md text\n"
            ),
        )

    def test_ac1_configured_attributes_file_change_is_exit_2(self):
        attributes = lambda sb: os.path.join(sb.base, "global-attributes")

        def setup(sb):
            sb.write_abs(attributes(sb), "*.md text\n")
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[core]\n\tattributesFile = {attributes(sb)}\n")

        self.check_exit_2(
            setup, lambda sb: sb.append_abs(attributes(sb), "*.py text\n")
        )

    def test_ac1_exit_2_wins_over_a_scope_violation(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md", "preserve")])
        self.write_hook(os.path.join(sb.hooks_dir(), "post-commit"))
        sb.write("README.md", "changed\n")
        self.assertExit2(sb.compare(snap, ["README.md"]))

    def test_ac1_configuration_change_does_not_hide_a_scope_violation(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md", "preserve")])
        sb.git_main("config", "test.key", "changed")
        sb.write("README.md", "changed\n")
        result = sb.compare(snap, ["README.md"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIs(True, result.out["binding_changed"])
        self.assertViolation(result, "README.md", "action-forbids-change", "tracked")

    def prepare_full_state(self, sb, hooks_path):
        sb.git("config", "--worktree", "test.wt", "value")
        sb.write_abs(os.path.join(sb.common_dir, "info", "exclude"), "*.tmp\n")
        sb.write_abs(os.path.join(sb.common_dir, "info", "attributes"), "*.md text\n")
        sb.write_abs(self.global_ignore(sb), "*.log\n")
        self.point_global_excludes_at(sb)
        self.write_hook(os.path.join(sb.hooks_dir(), "pre-commit"))
        if hooks_path:
            sb.git_main("config", "core.hooksPath", self.alt_hooks(sb))
            self.write_hook(os.path.join(self.alt_hooks(sb), "pre-push"))

    def test_ac1_unchanged_control_state_gives_exit_0(self):
        for hooks_path in (False, True):
            with self.subTest(hooks_path=hooks_path):
                sb = self.make_sandbox()
                self.prepare_full_state(sb, hooks_path)
                snap = sb.dispatch()
                sb.write("README.md", "changed\n")
                result = sb.compare(snap, ["README.md"])
                self.assertAccepted(result)
                self.assertFalse(result.out["head_moved"])
                self.assertEqual(
                    ["README.md"], [c["path"] for c in result.out["change_set"]]
                )

    def test_ac1_unchanged_control_state_gives_exit_1_for_a_violation(self):
        for hooks_path in (False, True):
            with self.subTest(hooks_path=hooks_path):
                sb = self.make_sandbox()
                self.prepare_full_state(sb, hooks_path)
                snap = sb.dispatch([T("README.md", "preserve")])
                sb.write("README.md", "changed\n")
                result = sb.compare(snap, ["README.md"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(
                    result, "README.md", "action-forbids-change", "tracked"
                )

    def test_ac1_unchanged_control_state_with_nothing_changed_gives_exit_0(self):
        sb = self.make_sandbox()
        self.prepare_full_state(sb, hooks_path=False)
        snap = sb.dispatch()
        self.assertAccepted(sb.compare(snap, []))


# ---------------------------------------------------------------- AC-2 ----


class TestHeadReference(GitStateCase):
    """AC-2: what HEAD points at is recorded next to the pinned SHA; a change
    of it during the window is an exit 2, an advance of the branch is not."""

    def test_ac2_switch_to_another_branch_at_the_same_commit_is_exit_2(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        sb.git("branch", "other")
        sb.git("switch", "-q", "other")
        self.assertEqual(snap["snapshot"]["head"], sb.head())
        self.assertExit2(sb.compare(snap, []))

    def test_ac2_detach_at_the_pinned_commit_is_exit_2(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        sb.git("switch", "-q", "--detach")
        self.assertEqual(snap["snapshot"]["head"], sb.head())
        self.assertExit2(sb.compare(snap, []))

    def test_ac2_attach_from_a_detached_head_is_exit_2(self):
        sb = self.make_sandbox()
        sb.git("switch", "-q", "--detach")
        snap = sb.dispatch()
        sb.git("switch", "-q", "-c", "attached")
        self.assertEqual(snap["snapshot"]["head"], sb.head())
        self.assertExit2(sb.compare(snap, []))

    def test_ac2_advance_of_the_branch_head_points_at_is_head_moved_not_exit_2(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        sb.advance_branch_externally("feature")
        result = sb.compare(snap, [])
        self.assertAccepted(result)
        self.assertTrue(result.out["head_moved"])

    def test_ac2_head_that_stays_where_it_was_is_not_moved(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        result = sb.compare(snap, [])
        self.assertAccepted(result)
        self.assertFalse(result.out["head_moved"])

    def test_ac2_detached_head_that_stays_detached_is_not_exit_2(self):
        sb = self.make_sandbox()
        sb.git("switch", "-q", "--detach")
        snap = sb.dispatch()
        result = sb.compare(snap, [])
        self.assertAccepted(result)
        self.assertFalse(result.out["head_moved"])

    def test_ac2_snapshot_records_the_reference_next_to_the_pinned_sha(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        body = snap["snapshot"]
        self.assertEqual("refs/heads/feature", body.get("head_ref"))
        self.assertEqual(sb.head(), body["head"])
        sb.git("switch", "-q", "--detach")
        detached = sb.dispatch()["snapshot"]
        self.assertIn("head_ref", detached)
        self.assertNotEqual("refs/heads/feature", detached["head_ref"])


# ---------------------------------------------------------------- AC-3 ----


class TestFlaggedContent(GitStateCase):
    """AC-3 (TM-1): a tracked file that carries the assume-unchanged or the
    skip-worktree bit at the snapshot is compared directly with its pinned
    entry, whatever git's own comparison reports."""

    def flagged(self, bit, targets=None):
        sb = self.make_sandbox()
        sb.flag("src/app.py", bit)
        snap = sb.dispatch(targets)
        return sb, snap

    def test_ac3_changed_content_is_modified_and_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "not-a-target", "tracked")
                entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
                self.assertEqual("modified", entry["kind"])
                self.assertEqual("file", entry["file_type"])
                self.assertEqual("100644", entry["mode"])
                self.assertEqual(blob_id(b"print('worker')\n"), entry["blob_id"])

    def test_ac3_changed_content_without_a_declaration_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, [])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac3_permitted_target_is_judged_like_any_other(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit, [T("src/app.py")])
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertAccepted(result)
                self.assertEqual(
                    [("src/app.py", "modified")],
                    [(c["path"], c["kind"]) for c in result.out["change_set"]],
                )

    def test_ac3_preserve_target_content_change_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit, [T("src/app.py", "preserve")])
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(
                    result, "src/app.py", "action-forbids-change", "tracked"
                )

    def test_ac3_mode_change_is_modified(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                os.chmod(sb.path("src/app.py"), 0o755)
                result = sb.compare(snap, [])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "not-a-target", "tracked")
                entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
                self.assertEqual(("modified", "100755"), (entry["kind"], entry["mode"]))

    def test_ac3_deleted_flagged_file_is_deleted_and_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit, [T("src/app.py")])
                os.remove(sb.path("src/app.py"))
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "deleted", "tracked")
                entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
                self.assertEqual(("deleted", "absent"), (entry["kind"], entry["file_type"]))

    def test_ac3_flagged_file_left_alone_is_not_a_change(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                result = sb.compare(snap, [])
                self.assertAccepted(result)
                self.assertEqual([], result.out["change_set"])

    def test_ac3_flagged_file_touched_only_is_not_a_change(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                sb.write("src/app.py", "print(1)\n")
                result = sb.compare(snap, [])
                self.assertAccepted(result)
                self.assertEqual([], result.out["change_set"])

    def hidden(self, bit, rel="src/app.py"):
        """A flagged tracked file removed from the working tree before the
        snapshot, as a sparse checkout leaves it: git reports nothing."""
        sb = self.make_sandbox()
        sb.flag(rel, bit)
        os.remove(sb.path(rel))
        self.assertEqual("", sb.git("status", "--porcelain"))
        return sb

    def test_ac3_flagged_file_absent_at_the_snapshot_and_still_absent_is_no_change(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.hidden(bit)
                snap = sb.dispatch()
                result = sb.compare(snap, [])
                self.assertAccepted(result)
                self.assertEqual([], result.out["change_set"])

    def test_ac3_flagged_file_absent_at_the_snapshot_then_written_is_modified(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.hidden(bit)
                snap = sb.dispatch()
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "not-a-target", "tracked")
                entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
                self.assertEqual(("modified", "file"), (entry["kind"], entry["file_type"]))

    def test_ac3_flagged_file_present_at_the_snapshot_then_removed_is_deleted(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb, snap = self.flagged(bit)
                os.remove(sb.path("src/app.py"))
                result = sb.compare(snap, [])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", "not-a-target", "tracked")
                entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
                self.assertEqual("deleted", entry["kind"])

    def test_ac3_flag_cleared_on_a_file_absent_at_the_snapshot_is_deleted_and_a_violation(self):
        sb = self.hidden("skip-worktree")
        snap = sb.dispatch()
        sb.flag("src/app.py", "skip-worktree", on=False)
        result = sb.compare(snap, [])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")
        entry = {c["path"]: c for c in result.out["change_set"]}["src/app.py"]
        self.assertEqual("deleted", entry["kind"])

    def test_ac3_snapshot_records_the_flagged_entries_absent_from_the_working_tree(self):
        sb = self.hidden("skip-worktree")
        sb.flag("src/lib.py", "assume-unchanged")
        body = sb.dispatch()["snapshot"]
        absent = sorted(p for p, record in body["index_flags"].items() if record["absent"])
        self.assertEqual(["src/app.py"], absent)
        self.assertEqual({"src/app.py", "src/lib.py"}, set(body["index_flags"]))

    def test_ac3_snapshot_records_the_flagged_entries(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("src/lib.py", "skip-worktree")
        flags = sb.dispatch()["snapshot"]["index_flags"]
        self.assertEqual({"src/app.py", "src/lib.py"}, set(flags))
        self.assertNotEqual(
            flags["src/app.py"]["flags"], flags["src/lib.py"]["flags"]
        )

    def test_ac3_snapshot_records_no_flag_when_none_is_set(self):
        sb = self.make_sandbox()
        self.assertEqual({}, sb.dispatch()["snapshot"]["index_flags"])


# ---------------------------------------------------------------- AC-4 ----


class TestFlagChanges(GitStateCase):
    """AC-4 (TM-1): setting or clearing either bit on a tracked path during
    the window is a violation for that path with removal `tracked`, whether or
    not its content changed."""

    def test_ac4_setting_a_bit_without_a_content_change_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                snap = sb.dispatch()
                sb.flag("src/app.py", bit)
                result = sb.compare(snap, [])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertFalse(result.out["ok"])
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")
                self.assertEqual([], result.out["change_set"])

    def test_ac4_setting_a_bit_with_a_permitted_content_change_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                snap = sb.dispatch([T("src/app.py")])
                sb.flag("src/app.py", bit)
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")
                self.assertEqual(
                    [("src/app.py", "modified")],
                    [(c["path"], c["kind"]) for c in result.out["change_set"]],
                )

    def test_ac4_setting_a_bit_with_a_forbidden_content_change_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                snap = sb.dispatch()
                sb.flag("src/app.py", bit)
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_setting_a_bit_on_a_declared_path_that_did_not_change(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                snap = sb.dispatch([T("src/app.py")])
                sb.flag("src/app.py", bit)
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_clearing_a_bit_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                sb.flag("src/app.py", bit)
                snap = sb.dispatch()
                sb.flag("src/app.py", bit, on=False)
                result = sb.compare(snap, [])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_clearing_a_bit_with_a_content_change_is_a_violation(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                sb.flag("src/app.py", bit)
                snap = sb.dispatch([T("src/app.py")])
                sb.flag("src/app.py", bit, on=False)
                sb.write("src/app.py", "print('worker')\n")
                result = sb.compare(snap, ["src/app.py"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_swapping_one_bit_for_the_other_is_a_violation(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        snap = sb.dispatch()
        sb.flag("src/app.py", "assume-unchanged", on=False)
        sb.flag("src/app.py", "skip-worktree")
        result = sb.compare(snap, [])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_one_violation_per_path_and_only_for_the_flagged_path(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("src/lib.py")])
        sb.flag("src/app.py", "skip-worktree")
        sb.write("src/lib.py", "print('worker')\n")
        result = sb.compare(snap, ["src/lib.py"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(["src/app.py"], [v["path"] for v in result.out["violations"]])
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac4_flag_on_a_path_staged_new_in_the_window_keeps_its_removal(self):
        # The path is absent from the pinned tree, so there is no pinned blob
        # to restore it from: the removal stays the one of its change, which
        # is `staged` because the path has an index entry.
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                snap = sb.dispatch()
                sb.write("feature-docs/x/new.md", "new\n")
                sb.git("add", "feature-docs/x/new.md")
                sb.flag("feature-docs/x/new.md", bit)
                os.remove(sb.path("feature-docs/x/new.md"))
                result = sb.compare(snap, ["feature-docs/x/new.md"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(
                    result, "feature-docs/x/new.md", FLAG_REASON, "staged"
                )
                self.assertEqual(
                    [("feature-docs/x/new.md", "created")],
                    [(c["path"], c["kind"]) for c in result.out["change_set"]],
                )

    def test_ac4_a_flag_left_as_it_was_is_no_violation(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("src/lib.py", "skip-worktree")
        snap = sb.dispatch([T("README.md")])
        sb.write("README.md", "changed\n")
        self.assertAccepted(sb.compare(snap, ["README.md"]))

    def test_ac4_module_docstring_owns_the_reason_token(self):
        doc = load_script_module().__doc__
        self.assertTrue(FLAG_REASON in doc, f"{FLAG_REASON} is not in the docstring")
        self.assertTrue("flag read" in doc, "the flag read is not in the docstring")


# ---------------------------------------------------------------- AC-5 ----


class TestCandidateAndFlaggedCost(GitStateCase):
    """AC-5 (NFR2): content hashing and blob-id lookup run only for the
    candidate paths and the flagged paths, and no whole-index blob-id or mode
    listing runs."""

    OPTIONS_THAT_READ_MORE = {
        "-s", "--stage", "--debug", "--eol", "--format", "-m", "--modified",
        "-d", "--deleted", "-o", "--others", "-r",
    }

    def run_in_process(self, module, argv, sb):
        calls = []
        real = module.run_git

        def recording(root, args, stdin=None, **kwargs):
            calls.append((list(args), stdin))
            return real(root, args, stdin, **kwargs)

        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(module, "run_git", recording), \
                mock.patch.dict(os.environ, sb.env(), clear=True), \
                mock.patch.object(sys, "stdout", stdout), \
                mock.patch.object(sys, "stderr", stderr):
            code = module.main(argv)
        stderr.flush()
        self.assertEqual(b"", stderr.buffer.getvalue(), "no error text expected")
        return code, calls, json.loads(stdout.buffer.getvalue())

    def hashed_paths(self, calls):
        paths = []
        for args, _ in calls:
            if args and args[0] == "hash-object" and "--" in args:
                paths.extend(args[args.index("--") + 1:])
        return paths

    def assert_no_whole_index_blob_or_mode_listing(self, calls):
        for args, _ in calls:
            if args[0] == "ls-files":
                if "-v" in args:
                    # the flag read: tags and paths only
                    self.assertEqual({"-v"}, {a for a in args[1:] if a.startswith("-")} - {"-z"}, args)
                    self.assertFalse(self.OPTIONS_THAT_READ_MORE & set(args), args)
                else:
                    self.assertIn("--others", args, args)
            if args[0] == "ls-tree":
                self.assertNotIn("-r", args, args)
            self.assertNotIn("--stage", args)
            self.assertNotIn("-s", args)
            self.assertNotIn("--debug", args)

    def many_files(self):
        return {f"src/file{i:02d}.txt": f"{i}\n" for i in range(40)}

    def test_ac5_without_a_flagged_entry_the_hashed_paths_are_the_candidates(self):
        sb = self.make_sandbox(files=self.many_files())
        snap = sb.dispatch([T("src/file07.txt")], ["feature-docs/x"])
        sb.write("src/file07.txt", "changed\n")
        sb.write("feature-docs/x/new.md", "n\n")
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module, sb.compare_argv(snap, ["src/file07.txt", "feature-docs/x/new.md"]), sb
        )
        self.assertEqual(0, code, out)
        self.assertEqual(
            ["feature-docs/x/new.md", "src/file07.txt"], sorted(self.hashed_paths(calls))
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_nothing_is_hashed_when_nothing_changed_and_nothing_is_flagged(self):
        sb = self.make_sandbox(files=self.many_files())
        snap = sb.dispatch([], [])
        module = load_script_module()
        code, calls, out = self.run_in_process(module, sb.compare_argv(snap, []), sb)
        self.assertEqual(0, code, out)
        self.assertEqual([], self.hashed_paths(calls))
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_with_flagged_entries_only_candidate_and_flagged_paths_are_hashed(self):
        sb = self.make_sandbox(files=self.many_files())
        sb.flag("src/file03.txt", "assume-unchanged")
        sb.flag("src/file11.txt", "skip-worktree")
        snap = sb.dispatch([T("src/file07.txt")], ["feature-docs/x"])
        sb.flag("src/file19.txt", "skip-worktree")
        sb.flag("src/file11.txt", "skip-worktree", on=False)
        sb.write("src/file07.txt", "changed\n")
        sb.write("feature-docs/x/new.md", "n\n")
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module, sb.compare_argv(snap, ["src/file07.txt", "feature-docs/x/new.md"]), sb
        )
        self.assertEqual(1, code, out)
        self.assertEqual(
            sorted([
                "feature-docs/x/new.md",
                "src/file03.txt",
                "src/file07.txt",
                "src/file11.txt",
                "src/file19.txt",
            ]),
            sorted(self.hashed_paths(calls)),
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_flagged_entries_alone_make_the_flagged_paths_the_hashed_paths(self):
        sb = self.make_sandbox(files=self.many_files())
        sb.flag("src/file03.txt", "assume-unchanged")
        sb.flag("src/file11.txt", "skip-worktree")
        snap = sb.dispatch([], [])
        module = load_script_module()
        code, calls, out = self.run_in_process(module, sb.compare_argv(snap, []), sb)
        self.assertEqual(0, code, out)
        self.assertEqual(
            ["src/file03.txt", "src/file11.txt"], sorted(self.hashed_paths(calls))
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_snapshot_hashes_nothing_and_lists_no_blob_id_or_mode(self):
        # Since task0013 the clean check observes each present flagged path
        # directly, so `snapshot` hashes exactly those paths (here the one
        # flagged file) and no other tracked path; the flag read and every
        # other listing still carry no blob id and no mode.
        sb = self.make_sandbox(files=self.many_files())
        sb.flag("src/file03.txt", "assume-unchanged")
        policy = sb.doc("p.json", {"targets": [], "allowed_write_roots": []})
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module, ["snapshot", "--worktree", sb.root, "--write-policy", policy], sb
        )
        self.assertEqual(0, code, out)
        self.assertEqual(["src/file03.txt"], self.hashed_paths(calls))
        self.assertEqual(
            1, len([a for a, _ in calls if a[0] == "ls-files" and "-v" in a])
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_one_flag_read_per_compare(self):
        sb = self.make_sandbox(files=self.many_files())
        snap = sb.dispatch([], [])
        module = load_script_module()
        code, calls, out = self.run_in_process(module, sb.compare_argv(snap, []), sb)
        self.assertEqual(0, code, out)
        self.assertEqual(
            1, len([a for a, _ in calls if a[0] == "ls-files" and "-v" in a])
        )


# ---------------------------------------------------------------- AC-6 ----


class TestNoMutation(GitStateCase):
    """AC-6 (FR5, TM-5): the worktree files, the index file bytes, every ref
    and every recorded control file are unchanged after `snapshot` and
    `compare`, in every case above."""

    def prepare(self, sb):
        sb.write_abs(os.path.join(sb.common_dir, "info", "exclude"), "*.tmp\n")
        sb.write_abs(
            os.path.join(sb.hooks_dir(), "pre-commit"), "#!/bin/sh\nexit 0\n", 0o755
        )
        sb.git("config", "--worktree", "test.wt", "value")
        sb.write_abs(os.path.join(sb.base, "global-ignore"), "*.log\n")
        with open(sb.global_config, "w", encoding="utf-8") as handle:
            handle.write(
                f"[core]\n\texcludesFile = {os.path.join(sb.base, 'global-ignore')}\n"
            )

    def assert_compare_changes_nothing(self, sb, snap, written, expected_code):
        sb.stale_stat_info()
        before = capture_state(sb)
        result = sb.compare(snap, written)
        self.assertEqual(expected_code, result.code, (result.out, result.err))
        self.assertEqual(before, capture_state(sb))
        return result

    def test_ac6_snapshot_with_flagged_entries_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("src/lib.py", "skip-worktree")
        sb.stale_stat_info()
        before = capture_state(sb)
        result = sb.snapshot([T("README.md")], ["feature-docs/x"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual(before, capture_state(sb))

    def test_ac6_snapshot_refusal_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "assume-unchanged")
        sb.write("README.md", "dirty\n")
        sb.stale_stat_info()
        before = capture_state(sb)
        result = sb.snapshot([T("README.md")], ["feature-docs/x"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(before, capture_state(sb))

    def test_ac6_compare_exit_0_with_flagged_entries_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("src/lib.py", "skip-worktree")
        snap = sb.dispatch([T("README.md")])
        sb.write("README.md", "changed\n")
        self.assert_compare_changes_nothing(sb, snap, ["README.md"], 0)

    def test_ac6_compare_with_flagged_content_change_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "skip-worktree")
        snap = sb.dispatch([T("README.md")])
        sb.write("src/app.py", "print('worker')\n")
        result = self.assert_compare_changes_nothing(sb, snap, ["src/app.py"], 1)
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac6_compare_with_a_flag_set_in_the_window_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        snap = sb.dispatch([T("README.md")])
        sb.flag("src/app.py", "assume-unchanged")
        result = self.assert_compare_changes_nothing(sb, snap, [], 1)
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac6_compare_with_a_flag_cleared_in_the_window_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "skip-worktree")
        snap = sb.dispatch([T("README.md")])
        sb.flag("src/app.py", "skip-worktree", on=False)
        result = self.assert_compare_changes_nothing(sb, snap, [], 1)
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")

    def test_ac6_compare_with_a_configuration_change_is_binding_changed_and_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "assume-unchanged")
        snap = sb.dispatch([T("README.md")])
        sb.git_main("config", "test.key", "changed")
        result = self.assert_compare_changes_nothing(sb, snap, [], 0)
        self.assertIs(True, result.out["binding_changed"])
        self.assertEqual("changed", sb.git_main("config", "--get", "test.key").strip())

    def test_ac6_compare_exit_2_on_a_hook_change_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        snap = sb.dispatch([T("README.md")])
        os.chmod(os.path.join(sb.hooks_dir(), "pre-commit"), 0o644)
        self.assert_compare_changes_nothing(sb, snap, [], 2)

    def test_ac6_compare_exit_2_on_a_head_switch_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        snap = sb.dispatch([T("README.md")])
        sb.git("switch", "-q", "--detach")
        self.assert_compare_changes_nothing(sb, snap, [], 2)

    def test_ac6_compare_after_a_branch_advance_changes_nothing(self):
        sb = self.make_sandbox()
        self.prepare(sb)
        sb.flag("src/app.py", "assume-unchanged")
        snap = sb.dispatch([T("README.md")])
        sb.advance_branch_externally("feature")
        sb.stale_stat_info()
        before = capture_state(sb)
        result = sb.compare(snap, [])
        self.assertTrue(result.out["head_moved"])
        self.assertEqual(before, capture_state(sb))

    def test_ac6_no_bytecode_is_written_by_running_the_script(self):
        before = sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*"))
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        snap = sb.dispatch()
        sb.compare(snap, [])
        self.assertEqual(before, sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*")))


if __name__ == "__main__":
    unittest.main()
