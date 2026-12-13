"""Tests for task0009 (workflow-transition-script, rework round 1): the
integration-refresh script, `em-workflow/scripts/integration-refresh.py`
(IMPLEMENTATION.md C8).

Covers task0009 Acceptance Criteria
(feature-docs/workflow-transition-script/tasks/task0009.md), TS-39, TM-4 and
TM-5:

- AC-1 (TS-39, TM-5): in a throwaway repository with an integration worktree,
  the script prints `tip` equal to the branch's tip and `stop_reason` null, and
  the worktree's tracked files equal that commit afterwards; while a test
  process holds an exclusive lock on `em-workflow-merge.lock`, the script has
  neither printed nor reset, and it completes after the lock is released
  (TestCaptureAndRefresh).
- AC-2 (TS-39): with a tag named `em-workflow/{feature}/integration` pointing
  at an older commit, the captured `tip` is the branch tip and the worktree is
  reset to the branch tip, not the tag (TestFullRef).
- AC-3 (TS-39, TM-4): a worktree whose `HEAD` is detached or on another
  branch, a path that is not its own top level, and a worktree of another
  repository each give `stop_reason` `git_failed` with the worktree's
  uncommitted change still present (TestRefusals); an abbreviated or unknown
  option, a missing argument and an off-shape feature each exit 2 with empty
  stdout and run no git command (TestArgumentErrors).
- AC-7 (FR11): the script imports the standard library only and writes no
  bytecode under `em-workflow/` (TestScriptAndModuleHygiene).

The script is driven as a child process. Every git call of a run goes through
a logging wrapper on `PATH`, which is how "runs no git command" is observed.
The lock case holds the lock in this process, starts the script as a child,
waits a bounded time with a blocking `communicate(timeout=...)`, and then
releases the lock: no busy loop and no CPU load.

This module imports the standard library only.
"""

import ast
import fcntl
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
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
SCRIPT = PLUGIN_ROOT / "scripts" / "integration-refresh.py"
REAL_GIT = shutil.which("git")

FEATURE = "demo-feature"
BRANCH = "em-workflow/%s/integration" % FEATURE
FULL_REF = "refs/heads/" + BRANCH
LOCK_NAME = "em-workflow-merge.lock"
LOCAL_EDIT = "local edit\n"
HOLD_SECONDS = 1.0
WAIT_SECONDS = 60

GIT_WRAPPER = """#!/bin/sh
printf '%s\\n' "$*" >> "$GIT_LOG"
exec "$REAL_GIT" "$@"
"""

GIT_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_PREFIX",
    "GIT_NAMESPACE",
    "GIT_CEILING_DIRECTORIES",
    "GIT_CONFIG",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
)


class Project:
    """One throwaway project: a repository whose branch
    `em-workflow/{feature}/integration` is checked out in the integration
    worktree (unless `worktree` is false), and the logging git wrapper. Not a
    TestCase."""

    def __init__(self, test, worktree=True):
        self.tmp = Path(tempfile.mkdtemp(prefix="integration-refresh-"))
        test.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.root = self.tmp / "project"
        self.wt = (
            self.root / ".claude" / "worktrees" / "em-workflow" / FEATURE / "integration"
        )
        self.bin = self.tmp / "bin"
        self.git_log = self.tmp / "git.log"
        home = self.tmp / "home"
        home.mkdir()
        self.bin.mkdir()
        wrapper = self.bin / "git"
        wrapper.write_text(GIT_WRAPPER)
        wrapper.chmod(0o755)
        self.env = dict(os.environ)
        for name in GIT_VARIABLES:
            self.env.pop(name, None)
        self.env.pop("PYTHONDONTWRITEBYTECODE", None)
        self.env.update(
            {
                "HOME": str(home),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.invalid",
                "GIT_TERMINAL_PROMPT": "0",
                "REAL_GIT": REAL_GIT,
                "GIT_LOG": str(self.git_log),
                "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            }
        )
        self.root.mkdir()
        self.git(self.root, "init", "-q", "-b", "main")
        (self.root / "a.txt").write_text("base\n")
        (self.root / "keep.txt").write_text("kept\n")
        self.git(self.root, "add", "a.txt", "keep.txt")
        self.git(self.root, "commit", "-q", "-m", "initial")
        self.base = self.tip_of("HEAD")
        self.git(self.root, "branch", BRANCH)
        if worktree:
            self.wt.parent.mkdir(parents=True)
            self.git(self.root, "worktree", "add", "-q", str(self.wt), BRANCH)
            head = self.git(self.wt, "symbolic-ref", "HEAD")
            if head != FULL_REF:
                raise RuntimeError("the fixture worktree is on %s" % head)

    # -- git and files -----------------------------------------------------

    def git(self, cwd, *args, check=True):
        proc = subprocess.run(
            [REAL_GIT, "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            env=self.env,
        )
        if check and proc.returncode != 0:
            raise RuntimeError("git %s failed: %s" % (" ".join(args), proc.stderr))
        return proc.stdout.rstrip("\n")

    def tip_of(self, ref):
        return self.git(self.root, "rev-parse", "--verify", ref)

    def tip(self):
        return self.tip_of(FULL_REF)

    def advance_branch(self, files):
        """Advance the branch ref with a commit holding FILES (rel -> text)
        while the integration worktree stays on the old tree: what a
        concurrent merge-task.sh does with update-ref. Returns the new tip."""
        scratch = self.tmp / "advance"
        self.git(self.root, "worktree", "add", "-q", "--detach", str(scratch), FULL_REF)
        for rel, text in files.items():
            (scratch / rel).write_text(text)
            self.git(scratch, "add", rel)
        self.git(scratch, "commit", "-q", "-m", "concurrent")
        new = self.git(scratch, "rev-parse", "HEAD")
        self.git(self.root, "worktree", "remove", "--force", str(scratch))
        self.git(self.root, "update-ref", FULL_REF, new, self.tip())
        return new

    def dirty(self, directory=None, rel="a.txt"):
        path = Path(directory or self.wt) / rel
        path.write_text(LOCAL_EDIT)
        return path

    def tracked_files_equal(self, commit):
        """True when the worktree's tracked files and index equal COMMIT."""
        status = self.git(self.wt, "status", "--porcelain", "--untracked-files=no")
        diff = subprocess.run(
            [REAL_GIT, "-C", str(self.wt), "diff", "--quiet", commit],
            env=self.env,
        )
        return status == "" and diff.returncode == 0

    def git_calls(self):
        if not self.git_log.exists():
            return []
        return self.git_log.read_text().splitlines()

    # -- running the script ------------------------------------------------

    def args(self):
        return ["--feature", FEATURE, "--project-root", str(self.root)]

    def command(self, *args):
        return [sys.executable, str(SCRIPT), *args]

    def run(self, *args, cwd=None):
        return subprocess.run(
            self.command(*args),
            capture_output=True,
            text=True,
            env=self.env,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            timeout=WAIT_SECONDS,
        )


def parse_document(test, stdout):
    """The one JSON document of STDOUT: a single line with exactly the keys
    `tip` and `stop_reason`."""
    test.assertTrue(stdout.endswith("\n"), repr(stdout))
    test.assertEqual(stdout.count("\n"), 1, repr(stdout))
    document = json.loads(stdout)
    test.assertEqual(sorted(document), ["stop_reason", "tip"])
    return document


# ---------------------------------------------------------------------------
# AC-1: capture and refresh under the lock.
# ---------------------------------------------------------------------------


class TestCaptureAndRefresh(unittest.TestCase):
    """AC-1 (TS-39, TM-5)."""

    def test_ac1_prints_the_branch_tip_and_makes_the_tracked_files_equal_that_commit(self):
        project = Project(self)
        new = project.advance_branch({"a.txt": "advanced\n", "added.txt": "added\n"})
        project.dirty()
        self.assertFalse(project.tracked_files_equal(new))
        result = project.run(*project.args())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            parse_document(self, result.stdout), {"tip": new, "stop_reason": None}
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(project.tip(), new)
        self.assertTrue(project.tracked_files_equal(new))
        self.assertEqual((project.wt / "a.txt").read_text(), "advanced\n")
        self.assertEqual((project.wt / "added.txt").read_text(), "added\n")

    def test_ac1_a_current_worktree_prints_the_unchanged_tip(self):
        project = Project(self)
        project.dirty()
        result = project.run(*project.args())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            parse_document(self, result.stdout),
            {"tip": project.base, "stop_reason": None},
        )
        self.assertTrue(project.tracked_files_equal(project.base))

    def test_ac1_a_relative_project_root_behaves_like_the_absolute_form(self):
        project = Project(self)
        new = project.advance_branch({"a.txt": "advanced\n"})
        project.dirty()
        result = project.run(
            "--feature", FEATURE, "--project-root", "project", cwd=project.tmp
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            parse_document(self, result.stdout), {"tip": new, "stop_reason": None}
        )
        self.assertTrue(project.tracked_files_equal(new))

    def test_ac1_waits_for_the_lock_and_neither_prints_nor_resets_while_it_is_held(self):
        project = Project(self)
        new = project.advance_branch({"a.txt": "advanced\n"})
        edited = project.dirty()
        holder = open(project.root / ".git" / LOCK_NAME, "a")
        self.addCleanup(holder.close)
        fcntl.flock(holder.fileno(), fcntl.LOCK_EX)
        child = subprocess.Popen(
            project.command(*project.args()),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=project.env,
        )
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                child.communicate(timeout=HOLD_SECONDS)
            self.assertIsNone(child.poll())
            self.assertEqual(edited.read_text(), LOCAL_EDIT)
            self.assertFalse(project.tracked_files_equal(new))
        finally:
            fcntl.flock(holder.fileno(), fcntl.LOCK_UN)
            stdout, stderr = child.communicate(timeout=WAIT_SECONDS)
        self.assertEqual(child.returncode, 0, stderr)
        self.assertEqual(
            parse_document(self, stdout), {"tip": new, "stop_reason": None}
        )
        self.assertTrue(project.tracked_files_equal(new))
        self.assertEqual((project.wt / "a.txt").read_text(), "advanced\n")


# ---------------------------------------------------------------------------
# AC-2: the full ref.
# ---------------------------------------------------------------------------


class TestFullRef(unittest.TestCase):
    """AC-2 (TS-39)."""

    def test_ac2_a_tag_named_like_the_branch_does_not_select_the_target(self):
        project = Project(self)
        old = project.tip()
        new = project.advance_branch({"a.txt": "advanced\n"})
        project.git(project.root, "tag", BRANCH, old)
        # Non-vacuity: the short name now resolves to the tag, so a script that
        # captured or reset by the short name would reach the older commit.
        self.assertEqual(
            project.git(project.root, "rev-parse", "--verify", "-q", BRANCH), old
        )
        project.dirty()
        result = project.run(*project.args())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            parse_document(self, result.stdout), {"tip": new, "stop_reason": None}
        )
        self.assertNotEqual(new, old)
        self.assertEqual(project.tip(), new)
        self.assertEqual(project.tip_of("refs/tags/" + BRANCH), old)
        self.assertTrue(project.tracked_files_equal(new))
        self.assertEqual((project.wt / "a.txt").read_text(), "advanced\n")


# ---------------------------------------------------------------------------
# AC-3: refusals.
# ---------------------------------------------------------------------------


class TestRefusals(unittest.TestCase):
    """AC-3 (TS-39, TM-4): a refusal prints `git_failed`, exits 0 and leaves
    the uncommitted change in place."""

    def assert_refused(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            parse_document(self, result.stdout),
            {"tip": None, "stop_reason": "git_failed"},
        )
        self.assertNotIn("fatal", result.stderr)

    def test_ac3_a_detached_head_is_refused_and_nothing_is_reset(self):
        project = Project(self)
        project.advance_branch({"a.txt": "advanced\n"})
        project.git(project.wt, "checkout", "-q", "--detach")
        detached = project.git(project.wt, "rev-parse", "HEAD")
        edited = project.dirty()
        self.assert_refused(project.run(*project.args()))
        self.assertEqual(edited.read_text(), LOCAL_EDIT)
        self.assertEqual(project.git(project.wt, "rev-parse", "HEAD"), detached)

    def test_ac3_a_head_on_another_branch_is_refused_and_nothing_is_reset(self):
        project = Project(self)
        project.advance_branch({"a.txt": "advanced\n"})
        project.git(project.wt, "switch", "-q", "-c", "side")
        side = project.tip_of("refs/heads/side")
        edited = project.dirty()
        self.assert_refused(project.run(*project.args()))
        self.assertEqual(edited.read_text(), LOCAL_EDIT)
        self.assertEqual(
            project.git(project.wt, "symbolic-ref", "HEAD"), "refs/heads/side"
        )
        self.assertEqual(project.tip_of("refs/heads/side"), side)

    def test_ac3_a_path_that_is_not_its_own_top_level_is_refused_and_nothing_is_reset(self):
        project = Project(self, worktree=False)
        # The project's own working tree is on the integration branch, so only
        # the top-level check separates the plain directory below it from a
        # worktree whose reset would reach the project's working tree.
        project.git(project.root, "checkout", "-q", BRANCH)
        project.wt.mkdir(parents=True)
        (project.wt / "plain.txt").write_text("plain\n")
        edited = project.dirty(project.root)
        self.assert_refused(project.run(*project.args()))
        self.assertEqual(edited.read_text(), LOCAL_EDIT)
        self.assertEqual((project.wt / "plain.txt").read_text(), "plain\n")

    def test_ac3_a_worktree_of_another_repository_is_refused_and_nothing_is_reset(self):
        project = Project(self, worktree=False)
        project.wt.parent.mkdir(parents=True)
        project.git(project.tmp, "init", "-q", "-b", BRANCH, str(project.wt))
        (project.wt / "a.txt").write_text("other\n")
        project.git(project.wt, "add", "a.txt")
        project.git(project.wt, "commit", "-q", "-m", "other repository")
        other_tip = project.git(project.wt, "rev-parse", "HEAD")
        edited = project.dirty()
        self.assert_refused(project.run(*project.args()))
        self.assertEqual(edited.read_text(), LOCAL_EDIT)
        self.assertEqual(project.git(project.wt, "rev-parse", "HEAD"), other_tip)

    def test_ac3_a_missing_worktree_is_refused(self):
        project = Project(self, worktree=False)
        self.assert_refused(project.run(*project.args()))


class TestArgumentErrors(unittest.TestCase):
    """AC-3 (TS-39, TM-4): an argument violation exits 2 with empty stdout and
    runs no git command. The wrapper log proves the second half, and the
    positive control proves the wrapper sees the script's git calls."""

    def assert_argument_error(self, project, args):
        result = project.run(*args, cwd=project.tmp)
        self.assertEqual(result.returncode, 2, (args, result.stderr))
        self.assertEqual(result.stdout, "", args)
        # Non-vacuity: python itself exits 2 for a script it cannot open.
        self.assertIn("invalid arguments", result.stderr)
        self.assertEqual(project.git_calls(), [], args)

    def test_ac3_a_valid_run_is_seen_by_the_git_wrapper(self):
        project = Project(self)
        result = project.run(*project.args())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreaterEqual(len(project.git_calls()), 1)

    def test_ac3_an_abbreviated_option_exits_2(self):
        project = Project(self)
        root = str(project.root)
        for args in (
            ["--feat", FEATURE, "--project-root", root],
            ["--feature", FEATURE, "--project", root],
            ["--feature", FEATURE, "--proj", root],
        ):
            with self.subTest(args=args):
                self.assert_argument_error(project, args)

    def test_ac3_an_unknown_option_or_extra_argument_exits_2(self):
        project = Project(self)
        base = project.args()
        for args in (
            base + ["--bogus"],
            base + ["--bogus", "1"],
            base + ["extra"],
            base + ["--help"],
            ["-h"],
            ["--help"],
        ):
            with self.subTest(args=args):
                self.assert_argument_error(project, args)

    def test_ac3_a_missing_argument_exits_2(self):
        project = Project(self)
        root = str(project.root)
        for args in (
            [],
            ["--feature", FEATURE],
            ["--project-root", root],
            ["--feature", "--project-root", root],
            ["--feature", FEATURE, "--project-root"],
            ["--feature", FEATURE, "--project-root", ""],
        ):
            with self.subTest(args=args):
                self.assert_argument_error(project, args)

    def test_ac3_an_off_shape_feature_exits_2(self):
        project = Project(self)
        root = str(project.root)
        for feature in (
            "",
            "Upper",
            "under_score",
            "-lead",
            "a/b",
            "../x",
            "a b",
            "a.b",
            "a\n",
            "a;b",
            "$(x)",
        ):
            with self.subTest(feature=feature):
                self.assert_argument_error(
                    project, ["--feature", feature, "--project-root", root]
                )


# ---------------------------------------------------------------------------
# AC-7: hygiene.
# ---------------------------------------------------------------------------


def _imported_top_level_names(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.add((node.module or "").split(".")[0])
    return names


def _bytecode_files():
    return sorted(
        str(path) for path in PLUGIN_ROOT.rglob("__pycache__/*") if path.is_file()
    )


class TestScriptAndModuleHygiene(unittest.TestCase):
    """AC-7 (FR11)."""

    def test_ac7_the_script_imports_the_standard_library_only(self):
        self.assertTrue(SCRIPT.is_file(), SCRIPT)
        imported = _imported_top_level_names(SCRIPT)
        self.assertTrue(imported)
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])

    def test_ac7_this_module_imports_the_standard_library_only(self):
        imported = _imported_top_level_names(__file__)
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])

    def test_ac7_running_the_script_writes_no_bytecode_under_the_plugin(self):
        project = Project(self)
        before = _bytecode_files()
        result = project.run(*project.args())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(_bytecode_files(), before)
        self.assertEqual(
            [path for path in _bytecode_files() if re.search(r"integration.refresh", path)],
            [],
        )


if __name__ == "__main__":
    unittest.main()
