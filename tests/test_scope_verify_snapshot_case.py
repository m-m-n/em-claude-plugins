"""Tests for task0008 of worker-scope-verify-script: `scope-verify.py snapshot`
refuses, before the dispatch, every target and allowed root that collides only
by case with an existing name or with another policy entry at any of its
segments -- the rule `compare` applies after the dispatch.

Every test builds its own temporary git repository (fixed author and committer
identity through the environment, the user's git configuration switched off)
and never touches the real repository. The script is run as a child process.

Acceptance criteria (tasks/task0008.md) map to the test classes:

  AC-1  TestCaseAgainstExistingNames
  AC-2  TestCaseBetweenPolicyEntries
  AC-3  TestEntriesThatStillPass, TestSnapshotAndCompareAgree
  AC-4  every snapshot run of this module goes through `CaseTestCase.run_snapshot`,
        which compares the worktree files, the index file bytes and every ref
        before and after the run (TS-15)

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "scope-verify.py"

BASE_FILES = {
    "README.md": "readme\n",
    "src/app.py": "print(1)\n",
    "docs/readme.md": "lower\n",
    "feature-docs/x/SPEC.md": "spec\n",
    "feature-docs/x/notes/a.md": "a\n",
    "gen/src.md": "src\n",
    # Both stay tracked, but their files are removed from the working tree
    # (skip-worktree), so the names exist in the pinned tree only.
    "tree-only/Notes.md": "notes\n",
    "pinned-dir/Deep/file.md": "deep\n",
}
# A tracked `.gitignore` makes `scratch/` ignored: whatever is created there
# after the commit exists in the working tree only, and the clean check does
# not count it.
IGNORE = "scratch/\n"
SKIP_WORKTREE = ("tree-only/Notes.md", "pinned-dir/Deep/file.md")


class Result:
    def __init__(self, code, raw, err):
        self.code = code
        self.raw = raw
        self.err = err
        self.out = json.loads(raw.decode("utf-8")) if raw else None


def git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.invalid",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
    )
    return env


def T(path, action="create"):
    return {"path": path, "action": action}


class Repo:
    """A temporary git repository (`root`) plus a sibling directory (`out`)
    that holds the JSON documents, outside the worktree."""

    def __init__(self, files=None):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-case-")
        base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(base, "repo")
        self.out = os.path.join(base, "out")
        os.mkdir(self.root)
        os.mkdir(self.out)
        self.git("init", "-q", "-b", "main")
        files = dict(BASE_FILES if files is None else files)
        files[".gitignore"] = IGNORE
        for rel, text in files.items():
            self.write(rel, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def close(self):
        self._tmp.cleanup()

    def path(self, rel):
        return os.path.join(self.root, rel)

    def git(self, *args):
        proc = subprocess.run(
            ["git", "-C", self.root, *args], capture_output=True, env=git_env()
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def write(self, rel, data=""):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data.encode("utf-8"))

    def hide_from_worktree(self, rel):
        """Remove a tracked file and its now-empty directories from the
        working tree while the index and the commit keep it: git no longer
        reports the removal (skip-worktree), so the worktree stays clean."""
        self.git("update-index", "--skip-worktree", rel)
        os.remove(self.path(rel))
        parent = os.path.dirname(self.path(rel))
        while parent != self.root and not os.listdir(parent):
            os.rmdir(parent)
            parent = os.path.dirname(parent)

    def assert_clean(self):
        env = git_env()
        env["GIT_OPTIONAL_LOCKS"] = "0"
        proc = subprocess.run(
            ["git", "-C", self.root, "status", "--porcelain", "--untracked-files=all"],
            capture_output=True,
            env=env,
        )
        assert proc.returncode == 0 and proc.stdout == b"", proc.stdout

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def run(self, *args):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            env=git_env(),
            cwd=self.out,
        )
        return Result(proc.returncode, proc.stdout, proc.stderr.decode("utf-8", "replace"))

    def snapshot(self, targets, roots):
        policy = self.doc("policy.json", {"targets": targets, "allowed_write_roots": roots})
        return self.run("snapshot", "--worktree", self.root, "--write-policy", policy)

    def dispatch(self, targets, roots):
        result = self.snapshot(targets, roots)
        assert result.code == 0, (result.raw, result.err)
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare(self, snap, written):
        document = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written},
        )
        return self.run(
            "compare",
            "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", document,
        )


def capture_state(repo):
    """The working-tree listing with content, the index file bytes and every
    ref (TS-15)."""
    tree = {}
    for dirpath, dirnames, filenames in os.walk(repo.root):
        if os.path.relpath(dirpath, repo.root) == ".":
            dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in sorted(dirnames + filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, repo.root)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                tree[rel] = ("link", os.readlink(full), st.st_mtime_ns)
            elif stat.S_ISDIR(st.st_mode):
                tree[rel] = ("dir", st.st_mode)
            else:
                with open(full, "rb") as handle:
                    tree[rel] = ("file", handle.read(), st.st_mode, st.st_mtime_ns)
    with open(os.path.join(repo.root, ".git", "index"), "rb") as handle:
        index = handle.read()
    with open(os.path.join(repo.root, ".git", "HEAD"), "rb") as handle:
        head_file = handle.read()
    refs = repo.git("for-each-ref", "--format=%(refname) %(objectname)")
    return {"tree": tree, "index": index, "head_file": head_file, "refs": refs}


class CaseTestCase(unittest.TestCase):
    def make_repo(self):
        repo = Repo()
        self.addCleanup(repo.close)
        for rel in SKIP_WORKTREE:
            repo.hide_from_worktree(rel)
        # A name that exists in the working tree only (ignored, so the clean
        # check does not count it).
        repo.write("scratch/Cache.dat", "cached\n")
        # Make every stat entry stale: a plain `git status` would rewrite the
        # index, so an unchanged index proves the script never did.
        for dirpath, dirnames, filenames in os.walk(repo.root):
            dirnames[:] = [d for d in dirnames if d != ".git"]
            for name in filenames:
                os.utime(os.path.join(dirpath, name), (1_000_000_000, 1_000_000_000))
        repo.assert_clean()
        return repo

    def run_snapshot(self, repo, targets, roots):
        """One snapshot run; asserts the worktree files, the index file bytes
        and every ref are unchanged by it (AC-4)."""
        before = capture_state(repo)
        result = repo.snapshot(targets, roots)
        self.assertEqual(before, capture_state(repo), "the snapshot run changed the repository")
        return result

    def assertRefused(self, result, expected):
        self.assertEqual(1, result.code, (result.raw, result.err))
        pairs = [(r["path"], r["reason"]) for r in result.out["refusals"]]
        self.assertEqual(len(pairs), len(set(pairs)), "an entry is named twice")
        self.assertEqual(set(expected), set(pairs))

    def assertAccepted(self, result):
        self.assertEqual(0, result.code, (result.raw, result.err))
        self.assertEqual({"snapshot", "snapshot_digest"}, set(result.out))


# ---------------------------------------------------------------- AC-1 ----


class TestCaseAgainstExistingNames(CaseTestCase):
    def test_ac1_target_differing_only_by_case_from_an_existing_file(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("docs/Readme.md")], [])
        self.assertRefused(result, {("docs/Readme.md", "case-collision")})

    def test_ac1_root_differing_only_by_case_from_an_existing_directory(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [], ["Docs"])
        self.assertRefused(result, {("Docs", "case-collision")})

    def test_ac1_existing_file_present_only_in_the_pinned_tree(self):
        repo = self.make_repo()
        self.assertFalse(os.path.exists(repo.path("tree-only")))
        result = self.run_snapshot(repo, [T("tree-only/notes.md")], [])
        self.assertRefused(result, {("tree-only/notes.md", "case-collision")})

    def test_ac1_existing_directory_present_only_in_the_pinned_tree(self):
        repo = self.make_repo()
        self.assertFalse(os.path.exists(repo.path("pinned-dir")))
        result = self.run_snapshot(repo, [], ["Pinned-Dir"])
        self.assertRefused(result, {("Pinned-Dir", "case-collision")})

    def test_ac1_existing_file_present_only_in_the_working_tree(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("scratch/cache.dat")], [])
        self.assertRefused(result, {("scratch/cache.dat", "case-collision")})

    def test_ac1_existing_directory_present_only_in_the_working_tree(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [], ["Scratch/sub"])
        self.assertRefused(result, {("Scratch/sub", "case-collision")})

    def test_ac1_collision_at_the_first_segment_of_a_target(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("Docs/new.md")], [])
        self.assertRefused(result, {("Docs/new.md", "case-collision")})

    def test_ac1_collision_at_a_middle_segment_of_a_target(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("feature-docs/X/new.md")], [])
        self.assertRefused(result, {("feature-docs/X/new.md", "case-collision")})

    def test_ac1_collision_at_a_deep_segment_of_a_root(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [], ["feature-docs/x/Notes/new"])
        self.assertRefused(result, {("feature-docs/x/Notes/new", "case-collision")})

    def test_ac1_collision_below_a_directory_present_only_in_the_pinned_tree(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("pinned-dir/deep/new.md")], [])
        self.assertRefused(result, {("pinned-dir/deep/new.md", "case-collision")})

    def test_ac1_a_collision_is_reported_together_with_the_other_refusals(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo, [T("docs/Readme.md"), T("/abs/a")], ["src"]
        )
        self.assertRefused(
            result,
            {("docs/Readme.md", "case-collision"), ("/abs/a", "absolute-path")},
        )

    def test_ac1_a_symlink_fault_is_named_before_a_case_collision(self):
        repo = self.make_repo()
        os.symlink("x", repo.path("feature-docs/link"))
        repo.git("add", "feature-docs/link")
        repo.git("commit", "-q", "-m", "link")
        result = self.run_snapshot(repo, [T("feature-docs/link")], ["feature-docs/LINK"])
        self.assertRefused(
            result,
            {("feature-docs/link", "symlink"), ("feature-docs/LINK", "case-collision")},
        )


# ---------------------------------------------------------------- AC-2 ----


class TestCaseBetweenPolicyEntries(CaseTestCase):
    def test_ac2_target_and_root_differing_by_case_at_a_parent_segment(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo, [T("feature-docs/Example/SPEC.md")], ["feature-docs/example"]
        )
        self.assertRefused(
            result,
            {
                ("feature-docs/Example/SPEC.md", "case-collision"),
                ("feature-docs/example", "case-collision"),
            },
        )

    def test_ac2_two_targets_differing_by_case_at_a_parent_segment(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("a/B/x.md"), T("a/b/y.md")], [])
        self.assertRefused(
            result, {("a/B/x.md", "case-collision"), ("a/b/y.md", "case-collision")}
        )

    def test_ac2_two_roots_of_different_depth_differing_by_case_at_a_prefix(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [], ["a/B", "a/b/c"])
        self.assertRefused(
            result, {("a/B", "case-collision"), ("a/b/c", "case-collision")}
        )

    def test_ac2_collision_at_the_first_segment_of_two_targets(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("Alpha/x.md"), T("alpha/y.md")], [])
        self.assertRefused(
            result, {("Alpha/x.md", "case-collision"), ("alpha/y.md", "case-collision")}
        )

    def test_ac2_only_the_colliding_entries_are_refused(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo, [T("a/B/x.md"), T("a/b/y.md"), T("a/c/z.md")], ["a/d"]
        )
        self.assertRefused(
            result, {("a/B/x.md", "case-collision"), ("a/b/y.md", "case-collision")}
        )

    def test_ac2_a_deeper_segment_below_equal_prefixes(self):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T("a/b/C/x.md"), T("a/b/c/y.md")], [])
        self.assertRefused(
            result, {("a/b/C/x.md", "case-collision"), ("a/b/c/y.md", "case-collision")}
        )


# ---------------------------------------------------------------- AC-3 ----


class TestEntriesThatStillPass(CaseTestCase):
    def test_ac3_entries_matching_existing_names_exactly_at_every_segment(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo,
            [
                T("feature-docs/x/SPEC.md", "replace_own"),
                T("docs/readme.md", "replace_own"),
                T("scratch/Cache.dat", "create"),
                T("tree-only/Notes.md", "create"),
            ],
            ["feature-docs/x/notes", "src", "pinned-dir/Deep"],
        )
        self.assertAccepted(result)

    def test_ac3_names_differing_by_more_than_case_pass(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo,
            [T("docs/readme-2.md"), T("docs/Readme.txt"), T("Docs2/x.md")],
            ["Src2", "feature-docs/x/notes2"],
        )
        self.assertAccepted(result)

    def test_ac3_new_entries_under_directories_that_do_not_exist_yet_pass(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo,
            [T("brand-new/Deep/File.md"), T("brand-new/Deep/Other.md")],
            ["brand-new/More", "brand-new/Deep"],
        )
        self.assertAccepted(result)

    def test_ac3_a_name_is_compared_only_with_its_own_directory(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo,
            [T("src/Docs/new.md"), T("feature-docs/x/Readme.md")],
            ["gen/Scratch"],
        )
        self.assertAccepted(result)

    def test_ac3_entries_sharing_every_prefix_as_given_pass(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo,
            [T("a/b/x.md"), T("a/b/y.md")],
            ["a/b", "a/b/z"],
        )
        self.assertAccepted(result)

    def test_ac3_differently_spelled_entries_of_one_path_pass(self):
        repo = self.make_repo()
        result = self.run_snapshot(
            repo, [T("./docs//readme.md", "replace_own")], ["docs", "./feature-docs//x"]
        )
        self.assertAccepted(result)

    def test_ac3_the_dot_root_and_an_empty_policy_pass(self):
        repo = self.make_repo()
        self.assertAccepted(self.run_snapshot(repo, [], ["."]))
        self.assertAccepted(self.run_snapshot(repo, [], []))


class TestSnapshotAndCompareAgree(CaseTestCase):
    """One judgment: a path `snapshot` refuses before the dispatch is the path
    `compare` reports as a case collision after it, and the reverse."""

    PATHS = [
        ("docs/Readme.md", True),
        ("Docs/new.md", True),
        ("feature-docs/X/new.md", True),
        ("feature-docs/x/Notes/new.md", True),
        ("scratch/cache.dat", True),
        ("tree-only/notes.md", True),
        ("pinned-dir/deep/new.md", True),
        ("src/Docs/new.md", False),
        ("docs/readme-2.md", False),
        ("brand-new/File.md", False),
    ]

    def snapshot_refuses(self, path):
        repo = self.make_repo()
        result = self.run_snapshot(repo, [T(path)], [])
        if result.code == 0:
            return False
        self.assertRefused(result, {(path, "case-collision")})
        return True

    def compare_reports(self, path):
        repo = self.make_repo()
        snap = repo.dispatch([], ["."])
        repo.write(path, "new\n")
        result = repo.compare(snap, [path])
        violations = {v["path"]: v["reason"] for v in result.out["violations"]}
        return violations.get(path) == "case-collision"

    def test_ac3_both_subcommands_judge_the_same_paths(self):
        for path, collides in self.PATHS:
            with self.subTest(path=path):
                self.assertEqual(collides, self.snapshot_refuses(path))
                self.assertEqual(collides, self.compare_reports(path))

    def test_ac3_compare_still_reports_the_collision_it_always_did(self):
        repo = self.make_repo()
        snap = repo.dispatch([], ["docs"])
        repo.write("docs/Readme.md", "upper\n")
        result = repo.compare(snap, ["docs/Readme.md"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            [{"path": "docs/Readme.md", "reason": "case-collision", "removal": "untracked"}],
            result.out["violations"],
        )


if __name__ == "__main__":
    unittest.main()
