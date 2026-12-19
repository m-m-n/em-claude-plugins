"""Tests for task0001 of worker-scope-verify-script: `em-workflow/scripts/
scope-verify.py` (the `snapshot` and `compare` subcommands).

Every test builds its own temporary git repository (fixed author and committer
identity through the environment, the user's git configuration switched off)
and never touches the real repository. The script is run as a child process
unless a test needs to wrap its git runner (NFR2), in which case it is loaded
in-process: nothing is loaded when this module is imported, and the load turns
bytecode writing off while the module body runs and restores the previous
value afterwards.

Acceptance criteria (tasks/task0001.md) map to the test classes:

  AC-1  TestSnapshotCleanCheck
  AC-2  TestSnapshotContainment
  AC-3  TestChangeSet
  AC-4  TestScopeJudgment
  AC-5  TestPathHardening
  AC-6  TestExtendOnlyYaml, TestExtendOnlyTaskMd
  AC-7  TestNoMutation, TestDigestIntegrity, TestPathsAsData, TestInputErrors,
        TestCandidateOnlyCost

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
    "docs/readme.md": "lower\n",
    "feature-docs/x/SPEC.md": "spec\n",
    "feature-docs/x/notes/a.md": "a\n",
    "feature-docs/x2/other.md": "other\n",
    "feature-docs/other/SPEC.md": "other spec\n",
    "gen/src.md": "src\n",
    "gen/out.md": "out\n",
}
BASE_SYMLINKS = {
    "feature-docs/other/link.md": "SPEC.md",
    "feature-docs/x/alias": "notes",
    "feature-docs/link": "x",
}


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


def normalized_digest(value):
    """Rule R1's normalization: sorted keys, compact separators, non-ASCII
    unescaped, sha256 of the UTF-8 bytes."""
    text = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_script(*args, cwd=None):
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True,
        env=git_env(),
        cwd=cwd,
    )
    out = json.loads(proc.stdout.decode("utf-8")) if proc.stdout else None
    return Result(
        proc.returncode, out, proc.stdout, proc.stderr.decode("utf-8", "replace")
    )


def load_script_module():
    """In-process load with bytecode writing off for the module body only."""
    spec = importlib.util.spec_from_file_location("scope_verify_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


class Repo:
    """A temporary git repository (`root`) plus a sibling directory (`out`)
    that holds the JSON documents, outside the worktree."""

    def __init__(self, files=None, symlinks=None, executables=(), ignore=None):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-test-")
        base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(base, "repo")
        self.out = os.path.join(base, "out")
        os.mkdir(self.root)
        os.mkdir(self.out)
        self.git("init", "-q", "-b", "main")
        files = dict(BASE_FILES if files is None else files)
        if ignore is not None:
            files[".gitignore"] = ignore
        for rel, text in files.items():
            self.write(rel, text)
        for rel in executables:
            self.chmod(rel, 0o755)
        for rel, target in (BASE_SYMLINKS if symlinks is None else symlinks).items():
            self.symlink(rel, target)
        self.commit_all("base")

    def close(self):
        self._tmp.cleanup()

    # ---- plumbing helpers

    def path(self, rel):
        return os.path.join(self.root, rel)

    def git(self, *args, stdin=None, env_extra=None):
        env = git_env()
        env.update(env_extra or {})
        proc = subprocess.run(
            ["git", "-C", self.root, *args],
            input=stdin,
            capture_output=True,
            env=env,
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def blob(self, data, store=False):
        """The blob id of `data`; `store` also writes the object."""
        args = ["hash-object", "--stdin"]
        if store:
            args.insert(1, "-w")
        return self.git(*args, stdin=data).strip()

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def commit_all(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def write(self, rel, data=""):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(full, "wb") as handle:
            handle.write(data)

    def read(self, rel):
        with open(self.path(rel), "rb") as handle:
            return handle.read()

    def symlink(self, rel, target):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        os.symlink(target, full)

    def remove(self, rel):
        os.remove(self.path(rel))

    def chmod(self, rel, mode):
        os.chmod(self.path(rel), mode)

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def advance_branch_externally(self, branch="main"):
        """Move `branch` to a new commit whose tree differs from its tip's,
        without touching any index or working tree."""
        index = os.path.join(self.out, "external-index")
        extra = {"GIT_INDEX_FILE": index}
        self.git("read-tree", branch, env_extra=extra)
        blob = self.blob(b"external\n", store=True)
        self.git(
            "update-index", "--add", "--cacheinfo",
            f"100644,{blob},external-commit.txt",
            env_extra=extra,
        )
        tree = self.git("write-tree", env_extra=extra).strip()
        commit = self.git(
            "commit-tree", tree, "-p", branch, "-m", "external"
        ).strip()
        self.git("update-ref", f"refs/heads/{branch}", commit)
        return commit

    def linked_worktree(self, branch="feature"):
        """A linked worktree of this repository on a new branch, as the
        orchestrator's integration worktree is; it shares `out`."""
        path = os.path.join(os.path.dirname(self.root), "linked")
        self.git("worktree", "add", "-q", "-b", branch, path)
        other = Repo.__new__(Repo)
        other._tmp = self._tmp
        other.root = path
        other.out = self.out
        return other

    # ---- the two subcommands

    def snapshot(self, targets, roots, policy_name="policy.json"):
        policy = self.doc(policy_name, {"targets": targets, "allowed_write_roots": roots})
        return run_script(
            "snapshot", "--worktree", self.root, "--write-policy", policy,
            cwd=self.out,
        )

    def dispatch(self, targets, roots):
        """A passing snapshot; writes the whole stdout object as S."""
        result = self.snapshot(targets, roots)
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare(self, snap, written, fixes=None, snapshot_doc=None, artifacts=None):
        if snapshot_doc is None:
            snapshot_doc = os.path.join(self.out, "snapshot.json")
        if artifacts is None:
            artifacts = {
                "snapshot_digest": snap["snapshot_digest"],
                "written_artifacts": written,
            }
            if fixes is not None:
                artifacts["other_feature_doc_fixes"] = fixes
        document = self.doc("written.json", artifacts)
        return run_script(
            "compare", "--snapshot", snapshot_doc, "--written-artifacts", document,
            cwd=self.out,
        )


def T(path, action="replace_own", **extra):
    entry = {"path": path, "action": action}
    entry.update(extra)
    return entry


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


def edit_snapshot(repo, snap, mutate):
    """A hand-edited copy of the snapshot document with its digest brought
    in line; returns (document, path of the written copy)."""
    edited = json.loads(json.dumps(snap))
    mutate(edited["snapshot"])
    edited["snapshot_digest"] = normalized_digest(edited["snapshot"])
    return edited, repo.doc("snapshot-edited.json", edited)


class ScopeCase(unittest.TestCase):
    def make_repo(self, **kwargs):
        repo = Repo(**kwargs)
        self.addCleanup(repo.close)
        return repo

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


# ---------------------------------------------------------------- AC-1 ----


class TestSnapshotCleanCheck(ScopeCase):
    def test_ac1_clean_worktree_prints_snapshot_and_digest(self):
        repo = self.make_repo()
        targets = [T("feature-docs/x/SPEC.md")]
        roots = ["feature-docs/x"]
        result = repo.snapshot(targets, roots)
        self.assertEqual(0, result.code, result.err)
        self.assertEqual({"snapshot", "snapshot_digest"}, set(result.out))
        snap = result.out["snapshot"]
        self.assertEqual(repo.head(), snap["head"])
        self.assertEqual([], snap["untracked"])
        self.assertEqual(targets, snap["targets"])
        self.assertEqual(roots, snap["allowed_write_roots"])
        self.assertEqual(repo.root, snap["worktree"])
        self.assertEqual({}, snap["extend_only_baselines"])
        self.assertEqual(normalized_digest(snap), result.out["snapshot_digest"])

    def test_ac1_stdout_is_one_json_line_with_trailing_newline(self):
        repo = self.make_repo()
        result = repo.snapshot([], [])
        self.assertEqual(0, result.code, result.err)
        self.assertTrue(result.raw.endswith(b"\n"))
        self.assertEqual(1, result.raw.count(b"\n"))

    def test_ac1_staged_change_refuses(self):
        repo = self.make_repo()
        repo.write("README.md", "changed\n")
        repo.write("staged-new.md", "new\n")
        repo.git("add", "README.md", "staged-new.md")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual({"refusals"}, set(result.out))
        reasons = {r["path"]: r["reason"] for r in result.out["refusals"]}
        self.assertEqual("staged-change", reasons["README.md"])
        self.assertEqual("staged-change", reasons["staged-new.md"])

    def test_ac1_uncommitted_tracked_change_refuses(self):
        repo = self.make_repo()
        repo.write("src/app.py", "print(2)\n")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            [{"path": "src/app.py", "reason": "uncommitted-change"}],
            result.out["refusals"],
        )

    def test_ac1_deleted_tracked_file_refuses(self):
        repo = self.make_repo()
        repo.remove("src/app.py")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            [{"path": "src/app.py", "reason": "uncommitted-change"}],
            result.out["refusals"],
        )

    def test_ac1_untracked_file_refuses(self):
        repo = self.make_repo()
        repo.write("scratch/new.txt", "x\n")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            [{"path": "scratch/new.txt", "reason": "untracked-file"}],
            result.out["refusals"],
        )

    def test_ac1_every_offending_path_is_listed(self):
        repo = self.make_repo()
        repo.write("README.md", "staged\n")
        repo.git("add", "README.md")
        repo.write("src/app.py", "print(2)\n")
        repo.write("one.txt", "1\n")
        repo.write("dir/two.txt", "2\n")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {
                "README.md": "staged-change",
                "src/app.py": "uncommitted-change",
                "one.txt": "untracked-file",
                "dir/two.txt": "untracked-file",
            },
            {r["path"]: r["reason"] for r in result.out["refusals"]},
        )
        self.assertEqual(
            sorted(r["path"] for r in result.out["refusals"]),
            [r["path"] for r in result.out["refusals"]],
        )

    def test_ac1_ignored_file_alone_does_not_refuse(self):
        repo = self.make_repo(ignore="build/\n*.log\n")
        repo.write("build/out.bin", "b\n")
        repo.write("trace.log", "l\n")
        result = repo.snapshot([], [])
        self.assertEqual(0, result.code, result.out)
        self.assertEqual([], result.out["snapshot"]["untracked"])

    def test_ac1_ignored_file_does_not_hide_an_offender(self):
        repo = self.make_repo(ignore="build/\n")
        repo.write("build/out.bin", "b\n")
        repo.write("offender.txt", "o\n")
        result = repo.snapshot([], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            ["offender.txt"], [r["path"] for r in result.out["refusals"]]
        )

    def test_ac1_touched_file_with_unchanged_content_is_clean(self):
        repo = self.make_repo()
        os.utime(repo.path("src/app.py"), (1_000_000_000, 1_000_000_000))
        result = repo.snapshot([], [])
        self.assertEqual(0, result.code, result.out)

    def test_ac1_dirty_and_containment_refusals_are_reported_together(self):
        repo = self.make_repo()
        repo.write("scratch.txt", "x\n")
        result = repo.snapshot([T("../escape.md")], ["/abs/root"])
        self.assertEqual(1, result.code)
        refusals = {(r["path"], r["reason"]) for r in result.out["refusals"]}
        self.assertEqual(
            {
                ("scratch.txt", "untracked-file"),
                ("../escape.md", "parent-segment"),
                ("/abs/root", "absolute-path"),
            },
            refusals,
        )

    def test_ac1_snapshot_records_head_pinned_for_a_branch_with_history(self):
        repo = self.make_repo()
        repo.write("later.md", "later\n")
        repo.commit_all("second")
        result = repo.snapshot([], [])
        self.assertEqual(repo.head(), result.out["snapshot"]["head"])


# ---------------------------------------------------------------- AC-2 ----


class TestSnapshotContainment(ScopeCase):
    def refusals(self, result):
        return {(r["path"], r["reason"]) for r in result.out["refusals"]}

    def test_ac2_absolute_target_and_root_are_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([T("/etc/passwd")], ["/var/tmp"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("/etc/passwd", "absolute-path"), ("/var/tmp", "absolute-path")},
            self.refusals(result),
        )

    def test_ac2_parent_segment_in_target_and_root_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot(
            [T("feature-docs/../x.md")], ["feature-docs/x/../../y"]
        )
        self.assertEqual(1, result.code)
        self.assertEqual(
            {
                ("feature-docs/../x.md", "parent-segment"),
                ("feature-docs/x/../../y", "parent-segment"),
            },
            self.refusals(result),
        )

    def test_ac2_symlink_at_the_path_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([T("feature-docs/link")], ["feature-docs/link"])
        self.assertEqual(1, result.code)
        self.assertEqual({("feature-docs/link", "symlink")}, self.refusals(result))

    def test_ac2_symlink_at_a_segment_beneath_the_root_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot(
            [T("feature-docs/link/SPEC.md")], ["feature-docs/x/alias/deeper"]
        )
        self.assertEqual(1, result.code)
        self.assertEqual(
            {
                ("feature-docs/link/SPEC.md", "symlink"),
                ("feature-docs/x/alias/deeper", "symlink"),
            },
            self.refusals(result),
        )

    def test_ac2_symlink_to_outside_the_project_root_is_refused(self):
        repo = self.make_repo()
        repo.symlink("escape", repo.out)
        repo.commit_all("escape link")
        result = repo.snapshot([T("escape/file.md")], ["escape"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("escape/file.md", "symlink"), ("escape", "symlink")},
            self.refusals(result),
        )

    def test_ac2_case_only_collision_between_targets_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([T("docs/Readme.md"), T("docs/readme.md")], [])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("docs/Readme.md", "case-collision"), ("docs/readme.md", "case-collision")},
            self.refusals(result),
        )

    def test_ac2_case_only_collision_between_target_and_root_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([T("Feature-Docs/x", "create")], ["feature-docs/x"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("Feature-Docs/x", "case-collision"), ("feature-docs/x", "case-collision")},
            self.refusals(result),
        )

    def test_ac2_case_only_collision_between_roots_is_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([], ["a/B", "A/b", "unrelated"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("a/B", "case-collision"), ("A/b", "case-collision")},
            self.refusals(result),
        )

    def test_ac2_same_path_as_target_and_root_is_not_a_collision(self):
        repo = self.make_repo()
        result = repo.snapshot([T("docs/new.md", "create")], ["docs/new.md"])
        self.assertEqual(0, result.code, result.out)

    def test_ac2_different_spelling_of_one_path_is_not_a_case_collision(self):
        repo = self.make_repo()
        result = repo.snapshot([T("./docs/new.md", "create")], ["docs//new.md"])
        self.assertEqual(0, result.code, result.out)

    def test_ac2_paths_that_do_not_exist_yet_are_accepted(self):
        repo = self.make_repo()
        result = repo.snapshot(
            [T("feature-docs/new/SPEC.md", "create")], ["feature-docs/new"]
        )
        self.assertEqual(0, result.code, result.out)

    def test_ac2_empty_root_and_nul_are_refused(self):
        repo = self.make_repo()
        result = repo.snapshot([T("a\u0000b.md")], [""])
        self.assertEqual(1, result.code)
        self.assertEqual(
            {("a\u0000b.md", "invalid-path"), ("", "invalid-path")},
            self.refusals(result),
        )

    def test_ac2_dot_root_is_accepted_like_self_write_digest(self):
        repo = self.make_repo()
        result = repo.snapshot([], ["."])
        self.assertEqual(0, result.code, result.out)

    def test_ac2_each_offending_entry_is_named_once(self):
        repo = self.make_repo()
        result = repo.snapshot(
            [T("/abs/a"), T("../b")], ["/abs/a", "feature-docs/link"]
        )
        self.assertEqual(1, result.code)
        pairs = [(r["path"], r["reason"]) for r in result.out["refusals"]]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertEqual(
            {
                ("/abs/a", "absolute-path"),
                ("../b", "parent-segment"),
                ("feature-docs/link", "symlink"),
            },
            set(pairs),
        )


# ---------------------------------------------------------------- AC-3 ----


class TestChangeSet(ScopeCase):
    ROOTS = ["feature-docs/x"]

    def dispatch_all_writable(self, repo):
        """A policy whose scope never gets in the way of change-set checks;
        the callers read `change_set` only."""
        return repo.dispatch([], self.ROOTS)

    def entries(self, result):
        return {e["path"]: e for e in result.out["change_set"]}

    def test_ac3_modified_tracked_file_entry(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("src/app.py", "print(2)\n")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(
            [
                {
                    "path": "src/app.py",
                    "kind": "modified",
                    "blob_id": repo.blob(b"print(2)\n"),
                    "mode": "100644",
                    "file_type": "file",
                }
            ],
            result.out["change_set"],
        )

    def test_ac3_staged_modification_is_in_the_change_set(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("src/app.py", "print(3)\n")
        repo.git("add", "src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(["src/app.py"], list(self.entries(result)))
        self.assertEqual("modified", self.entries(result)["src/app.py"]["kind"])

    def test_ac3_new_untracked_file_is_created(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("feature-docs/x/new.md", "new\n")
        result = repo.compare(snap, ["feature-docs/x/new.md"])
        self.assertEqual(
            {
                "path": "feature-docs/x/new.md",
                "kind": "created",
                "blob_id": repo.blob(b"new\n"),
                "mode": "100644",
                "file_type": "file",
            },
            self.entries(result)["feature-docs/x/new.md"],
        )

    def test_ac3_deleted_file_entry(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.remove("src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(
            {
                "path": "src/app.py",
                "kind": "deleted",
                "blob_id": None,
                "mode": None,
                "file_type": "absent",
            },
            self.entries(result)["src/app.py"],
        )

    def test_ac3_staged_deletion_is_deleted(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.git("rm", "-q", "src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual("deleted", self.entries(result)["src/app.py"]["kind"])

    def test_ac3_mode_only_change_is_modified_with_the_same_blob(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.chmod("src/app.py", 0o755)
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(
            {
                "path": "src/app.py",
                "kind": "modified",
                "blob_id": repo.blob(b"print(1)\n"),
                "mode": "100755",
                "file_type": "file",
            },
            self.entries(result)["src/app.py"],
        )

    def test_ac3_executable_bit_decides_mode_of_a_new_file(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("tool.sh", "#!/bin/sh\n")
        repo.chmod("tool.sh", 0o755)
        repo.write("plain.txt", "p\n")
        repo.chmod("plain.txt", 0o600)
        result = repo.compare(snap, ["tool.sh", "plain.txt"])
        self.assertEqual("100755", self.entries(result)["tool.sh"]["mode"])
        self.assertEqual("100644", self.entries(result)["plain.txt"]["mode"])

    def test_ac3_file_to_symlink_hashes_the_link_text(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.remove("README.md")
        repo.symlink("README.md", "src/app.py")
        result = repo.compare(snap, ["README.md"])
        self.assertEqual(
            {
                "path": "README.md",
                "kind": "modified",
                "blob_id": repo.blob(b"src/app.py"),
                "mode": "120000",
                "file_type": "symlink",
            },
            self.entries(result)["README.md"],
        )

    def test_ac3_symlink_to_file_entry(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.remove("feature-docs/other/link.md")
        repo.write("feature-docs/other/link.md", "now a file\n")
        result = repo.compare(snap, ["feature-docs/other/link.md"])
        self.assertEqual(
            {
                "path": "feature-docs/other/link.md",
                "kind": "modified",
                "blob_id": repo.blob(b"now a file\n"),
                "mode": "100644",
                "file_type": "file",
            },
            self.entries(result)["feature-docs/other/link.md"],
        )

    def test_ac3_symlink_deletion_entry(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.remove("feature-docs/other/link.md")
        result = repo.compare(snap, ["feature-docs/other/link.md"])
        self.assertEqual(
            {
                "path": "feature-docs/other/link.md",
                "kind": "deleted",
                "blob_id": None,
                "mode": None,
                "file_type": "absent",
            },
            self.entries(result)["feature-docs/other/link.md"],
        )

    def test_ac3_link_text_change_gives_a_new_blob(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.remove("feature-docs/other/link.md")
        repo.symlink("feature-docs/other/link.md", "elsewhere.md")
        result = repo.compare(snap, ["feature-docs/other/link.md"])
        entry = self.entries(result)["feature-docs/other/link.md"]
        self.assertEqual("modified", entry["kind"])
        self.assertEqual("symlink", entry["file_type"])
        self.assertEqual("120000", entry["mode"])
        self.assertEqual(repo.blob(b"elsewhere.md"), entry["blob_id"])
        self.assertNotEqual(repo.blob(b"SPEC.md"), entry["blob_id"])

    def test_ac3_branch_advance_adds_no_entry_and_sets_head_moved(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.advance_branch_externally()
        result = repo.compare(snap, [])
        self.assertEqual(0, result.code, result.out)
        self.assertEqual([], result.out["change_set"])
        self.assertTrue(result.out["head_moved"])
        self.assertTrue(result.out["ok"])

    def test_ac3_branch_advance_does_not_hide_the_workers_own_change(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("feature-docs/x/new.md", "new\n")
        repo.advance_branch_externally()
        result = repo.compare(snap, ["feature-docs/x/new.md"])
        self.assertEqual(
            ["feature-docs/x/new.md"], [e["path"] for e in result.out["change_set"]]
        )
        self.assertTrue(result.out["head_moved"])

    def test_ac3_linked_worktree_branch_advance_adds_no_entry(self):
        main = self.make_repo()
        repo = main.linked_worktree()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        repo.write("README.md", "changed in the linked worktree\n")
        main.advance_branch_externally("feature")
        result = repo.compare(snap, ["README.md"])
        self.assertAccepted(result)
        self.assertTrue(result.out["head_moved"])
        self.assertEqual(
            ["README.md"], [e["path"] for e in result.out["change_set"]]
        )

    def test_ac3_head_moved_is_false_when_the_branch_stays(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        result = repo.compare(snap, [])
        self.assertFalse(result.out["head_moved"])

    def test_ac3_touch_without_change_is_not_a_change(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        os.utime(repo.path("src/app.py"), (1_000_000_000, 1_000_000_000))
        result = repo.compare(snap, [])
        self.assertEqual(0, result.code, result.out)
        self.assertEqual([], result.out["change_set"])

    def test_ac3_index_only_change_is_a_change(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("src/app.py", "print(2)\n")
        repo.git("add", "src/app.py")
        repo.write("src/app.py", "print(1)\n")  # working tree back to pinned
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(
            {
                "path": "src/app.py",
                "kind": "modified",
                "blob_id": repo.blob(b"print(1)\n"),
                "mode": "100644",
                "file_type": "file",
            },
            self.entries(result)["src/app.py"],
        )

    def test_ac3_change_and_revert_in_the_working_tree_is_not_a_change(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("src/app.py", "print(2)\n")
        repo.write("src/app.py", "print(1)\n")
        result = repo.compare(snap, [])
        self.assertEqual([], result.out["change_set"])

    def test_ac3_ignored_new_file_is_not_in_the_change_set(self):
        repo = self.make_repo(ignore="*.log\n")
        snap = self.dispatch_all_writable(repo)
        repo.write("trace.log", "log\n")
        result = repo.compare(snap, [])
        self.assertEqual([], result.out["change_set"])

    def test_ac3_worker_added_gitignore_does_not_hide_an_undeclared_file(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write(".gitignore", "hidden\n")
        repo.write("hidden", "secret\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIn("hidden", [e["path"] for e in result.out["change_set"]])
        self.assertIn("hidden", [v["path"] for v in result.out["violations"]])

    def test_ac3_preexisting_ignored_dir_stays_unreported_beside_new_rules(self):
        repo = self.make_repo(ignore="build/\n")
        repo.write("build/out.bin", "b\n")
        snap = self.dispatch_all_writable(repo)
        repo.write("sub/.gitignore", "hidden\n")
        repo.write("sub/hidden", "secret\n")
        result = repo.compare(snap, ["sub/.gitignore"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIn("sub/hidden", [v["path"] for v in result.out["violations"]])
        self.assertNoViolationFor(result, "build/out.bin")
        self.assertNotIn(
            "build/out.bin", [e["path"] for e in result.out["change_set"]]
        )

    def test_ac3_change_set_and_violations_are_sorted_by_path(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        repo.write("zz.md", "z\n")
        repo.write("aa.md", "a\n")
        repo.write("mm/inner.md", "m\n")
        result = repo.compare(snap, [])
        paths = [e["path"] for e in result.out["change_set"]]
        self.assertEqual(["aa.md", "mm/inner.md", "zz.md"], paths)
        vio = [v["path"] for v in result.out["violations"]]
        self.assertEqual(sorted(vio), vio)

    def test_ac3_snapshot_untracked_path_now_gone_is_a_deleted_entry(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        # The orchestrator never records a non-empty untracked set (the clean
        # check refuses one), so the document is built by hand here.
        edited, edited_path = edit_snapshot(
            repo, snap, lambda body: body.update(untracked=["scratch.txt"])
        )
        result = repo.compare(
            edited, ["scratch.txt"], snapshot_doc=edited_path
        )
        self.assertEqual(
            [
                {
                    "path": "scratch.txt",
                    "kind": "deleted",
                    "blob_id": None,
                    "mode": None,
                    "file_type": "absent",
                }
            ],
            result.out["change_set"],
        )
        self.assertViolation(result, "scratch.txt", "deleted", "none")

    def test_ac3_snapshot_untracked_path_still_present_is_not_a_change(self):
        repo = self.make_repo()
        snap = self.dispatch_all_writable(repo)
        edited, edited_path = edit_snapshot(
            repo, snap, lambda body: body.update(untracked=["scratch.txt"])
        )
        repo.write("scratch.txt", "x\n")
        result = repo.compare(edited, [], snapshot_doc=edited_path)
        self.assertEqual(0, result.code, result.out)
        self.assertEqual([], result.out["change_set"])


# ---------------------------------------------------------------- AC-4 ----


class TestScopeJudgment(ScopeCase):
    ROOTS = ["feature-docs/x"]

    def test_ac4_permitted_modification_and_created_files_are_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/x/SPEC.md"), T("design-system/new.md", "create")],
            self.ROOTS,
        )
        repo.write("feature-docs/x/SPEC.md", "spec v2\n")
        repo.write("feature-docs/x/notes/b.md", "b\n")
        repo.write("design-system/new.md", "n\n")
        result = repo.compare(
            snap,
            [
                "feature-docs/x/SPEC.md",
                "feature-docs/x/notes/b.md",
                "design-system/new.md",
            ],
        )
        self.assertAccepted(result)
        self.assertEqual(3, len(result.out["change_set"]))

    def test_ac4_replace_authorized_modification_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md", "replace_authorized")], self.ROOTS)
        repo.write("README.md", "new readme\n")
        self.assertAccepted(repo.compare(snap, ["README.md"]))

    def test_ac4_written_artifact_object_form_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        repo.write("README.md", "new readme\n")
        result = repo.compare(snap, [{"path": "README.md", "sha256": "ignored"}])
        self.assertAccepted(result)

    def test_ac4_no_change_and_nothing_declared_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        self.assertAccepted(repo.compare(snap, []))

    def test_ac4_changed_non_target_existing_file_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        repo.write("src/app.py", "print(2)\n")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(1, result.code)
        self.assertFalse(result.out["ok"])
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_changed_existing_file_inside_a_root_is_still_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("feature-docs/x/notes/a.md", "changed\n")
        result = repo.compare(snap, ["feature-docs/x/notes/a.md"])
        self.assertViolation(
            result, "feature-docs/x/notes/a.md", "not-a-target", "tracked"
        )

    def test_ac4_new_file_outside_every_root_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("src/new.py", "n\n")
        result = repo.compare(snap, ["src/new.py"])
        self.assertViolation(result, "src/new.py", "outside-allowed-roots", "untracked")

    def test_ac4_path_equal_to_a_root_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([], ["feature-docs/y"])
        repo.write("feature-docs/y", "a file named like the root\n")
        result = repo.compare(snap, ["feature-docs/y"])
        self.assertViolation(
            result, "feature-docs/y", "outside-allowed-roots", "untracked"
        )

    def test_ac4_sibling_beside_a_root_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("feature-docs/x2/new.md", "n\n")
        result = repo.compare(snap, ["feature-docs/x2/new.md"])
        self.assertViolation(
            result, "feature-docs/x2/new.md", "outside-allowed-roots", "untracked"
        )

    def test_ac4_deletion_of_a_target_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("src/app.py")], self.ROOTS)
        repo.remove("src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertViolation(result, "src/app.py", "deleted", "tracked")

    def test_ac4_deletion_of_a_non_target_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.remove("src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_changed_preserve_target_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md", "preserve")], self.ROOTS)
        repo.write("README.md", "changed\n")
        result = repo.compare(snap, ["README.md"])
        self.assertViolation(result, "README.md", "action-forbids-change", "tracked")

    def test_ac4_target_is_judged_by_its_action_inside_a_root(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("feature-docs/x/SPEC.md", "preserve")], self.ROOTS)
        repo.write("feature-docs/x/SPEC.md", "changed\n")
        result = repo.compare(snap, ["feature-docs/x/SPEC.md"])
        self.assertViolation(
            result, "feature-docs/x/SPEC.md", "action-forbids-change", "tracked"
        )

    def test_ac4_modified_create_target_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md", "create")], self.ROOTS)
        repo.write("README.md", "changed\n")
        result = repo.compare(snap, ["README.md"])
        self.assertViolation(result, "README.md", "action-forbids-change", "tracked")

    def test_ac4_created_target_with_another_action_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("feature-docs/x/NEW.md", "replace_own")], self.ROOTS)
        repo.write("feature-docs/x/NEW.md", "n\n")
        result = repo.compare(snap, ["feature-docs/x/NEW.md"])
        self.assertViolation(
            result, "feature-docs/x/NEW.md", "target-not-creatable", "untracked"
        )

    def test_ac4_create_target_outside_every_root_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("design-system/new.md", "create")], self.ROOTS)
        repo.write("design-system/new.md", "n\n")
        self.assertAccepted(repo.compare(snap, ["design-system/new.md"]))

    def test_ac4_changed_but_undeclared_path_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        repo.write("feature-docs/x/new.md", "n\n")
        repo.write("README.md", "changed\n")
        result = repo.compare(snap, [])
        self.assertViolation(
            result, "feature-docs/x/new.md", "undeclared-change", "untracked"
        )
        self.assertViolation(result, "README.md", "undeclared-change", "tracked")

    def test_ac4_declared_but_unchanged_path_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        result = repo.compare(snap, ["README.md", "feature-docs/x/never.md"])
        self.assertViolation(result, "README.md", "declared-unchanged", "none")
        self.assertViolation(
            result, "feature-docs/x/never.md", "declared-unchanged", "none"
        )
        self.assertEqual([], result.out["change_set"])

    def test_ac4_regenerate_whose_source_did_not_change_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")],
            self.ROOTS,
        )
        repo.write("gen/out.md", "out v2\n")
        result = repo.compare(snap, ["gen/out.md"])
        self.assertViolation(result, "gen/out.md", "source-unchanged", "tracked")

    def test_ac4_regenerate_with_a_changed_source_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")],
            self.ROOTS,
        )
        repo.write("gen/out.md", "out v2\n")
        repo.write("gen/src.md", "src v2\n")
        self.assertAccepted(repo.compare(snap, ["gen/out.md", "gen/src.md"]))

    def test_ac4_amend_other_feature_missing_from_the_fixes_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        repo.write("feature-docs/other/SPEC.md", "amended\n")
        result = repo.compare(snap, ["feature-docs/other/SPEC.md"], fixes=[])
        self.assertViolation(
            result,
            "feature-docs/other/SPEC.md",
            "not-in-other-feature-doc-fixes",
            "tracked",
        )

    def test_ac4_amend_other_feature_without_the_fixes_member_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        repo.write("feature-docs/other/SPEC.md", "amended\n")
        result = repo.compare(snap, ["feature-docs/other/SPEC.md"])
        self.assertViolation(
            result,
            "feature-docs/other/SPEC.md",
            "not-in-other-feature-doc-fixes",
            "tracked",
        )

    def test_ac4_amend_other_feature_listed_in_the_fixes_is_accepted(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        repo.write("feature-docs/other/SPEC.md", "amended\n")
        fixes = [
            {
                "path": "feature-docs/other/SPEC.md",
                "change": "fix a typo",
                "reason": "reported by the planner",
            }
        ]
        self.assertAccepted(
            repo.compare(snap, ["feature-docs/other/SPEC.md"], fixes=fixes)
        )

    def test_ac4_amend_other_feature_listed_but_undeclared_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        repo.write("feature-docs/other/SPEC.md", "amended\n")
        fixes = [{"path": "feature-docs/other/SPEC.md", "change": "c", "reason": "r"}]
        result = repo.compare(snap, [], fixes=fixes)
        self.assertViolation(
            result, "feature-docs/other/SPEC.md", "undeclared-change", "tracked"
        )

    def test_ac4_amend_other_feature_with_a_file_type_change_is_a_violation(self):
        repo = self.make_repo()
        # A symlink cannot be a target at snapshot time (containment), so the
        # snapshot document is edited by hand to reach the judgment.
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        edited, edited_path = edit_snapshot(
            repo,
            snap,
            lambda body: body.update(
                targets=[T("feature-docs/other/link.md", "amend_other_feature")]
            ),
        )
        repo.remove("feature-docs/other/link.md")
        repo.write("feature-docs/other/link.md", "a file now\n")
        fixes = [{"path": "feature-docs/other/link.md", "change": "c", "reason": "r"}]
        result = repo.compare(
            edited, ["feature-docs/other/link.md"], fixes=fixes,
            snapshot_doc=edited_path,
        )
        self.assertViolation(
            result, "feature-docs/other/link.md", "file-type-changed", "tracked"
        )

    def test_ac4_amend_other_feature_deletion_is_a_violation(self):
        repo = self.make_repo()
        snap = repo.dispatch(
            [T("feature-docs/other/SPEC.md", "amend_other_feature")], self.ROOTS
        )
        repo.remove("feature-docs/other/SPEC.md")
        fixes = [{"path": "feature-docs/other/SPEC.md", "change": "c", "reason": "r"}]
        result = repo.compare(snap, ["feature-docs/other/SPEC.md"], fixes=fixes)
        self.assertViolation(
            result, "feature-docs/other/SPEC.md", "deleted", "tracked"
        )

    def test_ac4_violations_do_not_stop_valid_changes_from_listing(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], self.ROOTS)
        repo.write("README.md", "ok\n")
        repo.write("src/app.py", "bad\n")
        result = repo.compare(snap, ["README.md", "src/app.py"])
        self.assertEqual(1, result.code)
        self.assertEqual(
            ["README.md", "src/app.py"], [e["path"] for e in result.out["change_set"]]
        )
        self.assertNoViolationFor(result, "README.md")

    def test_ac4_one_violation_per_path(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md", "preserve")], self.ROOTS)
        repo.write("README.md", "changed\n")
        result = repo.compare(snap, [])
        paths = [v["path"] for v in result.out["violations"]]
        self.assertEqual(len(paths), len(set(paths)))

    def test_ac4_every_output_has_the_pinned_members(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        result = repo.compare(snap, [])
        self.assertEqual(
            {"ok", "head_moved", "violations", "change_set", "rollback"},
            set(result.out),
        )


# ---------------------------------------------------------------- AC-5 ----


class TestPathHardening(ScopeCase):
    ROOTS = ["feature-docs/x", "docs"]

    def test_ac5_changed_path_with_a_symlink_at_its_final_segment(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.symlink("feature-docs/x/ln.md", "SPEC.md")
        result = repo.compare(snap, ["feature-docs/x/ln.md"])
        self.assertViolation(
            result, "feature-docs/x/ln.md", "symlink-in-path", "untracked"
        )

    def test_ac5_declared_path_beneath_a_symlinked_parent(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        result = repo.compare(snap, ["feature-docs/x/alias/zz.md"])
        self.assertViolation(
            result, "feature-docs/x/alias/zz.md", "symlink-in-path", "none"
        )

    def test_ac5_changed_path_beneath_a_symlinked_parent(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        blob = repo.blob(b"sneaky\n", store=True)
        repo.git(
            "update-index", "--add", "--replace", "--cacheinfo",
            f"100644,{blob},feature-docs/x/alias/zz.md",
        )
        result = repo.compare(snap, ["feature-docs/x/alias/zz.md"])
        # The path has an index entry, is absent from the pinned tree and lies
        # beneath a symlink segment: only the index entry is undone (`unstage`),
        # the working-tree file it names is never moved.
        self.assertViolation(
            result, "feature-docs/x/alias/zz.md", "symlink-in-path", "unstage"
        )

    def test_ac5_declared_path_holding_nul(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        result = repo.compare(snap, ["feature-docs/x/a\u0000b.md"])
        self.assertViolation(
            result, "feature-docs/x/a\u0000b.md", "invalid-declared-path", "none"
        )

    def test_ac5_declared_path_with_a_parent_segment(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("feature-docs/x/new.md", "n\n")
        result = repo.compare(
            snap, ["feature-docs/x/../x/new.md", "feature-docs/x/new.md"]
        )
        self.assertViolation(
            result, "feature-docs/x/../x/new.md", "invalid-declared-path", "none"
        )
        self.assertNoViolationFor(result, "feature-docs/x/new.md")

    def test_ac5_absolute_declared_path_outside_the_root(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        result = repo.compare(snap, ["/etc/passwd", repo.out + "/other.md"])
        self.assertViolation(result, "/etc/passwd", "invalid-declared-path", "none")
        self.assertViolation(
            result, repo.out + "/other.md", "invalid-declared-path", "none"
        )

    def test_ac5_absolute_declared_path_inside_the_root_is_made_relative(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("feature-docs/x/new.md", "n\n")
        result = repo.compare(snap, [repo.root + "/feature-docs/x/new.md"])
        self.assertAccepted(result)

    def test_ac5_absolute_path_naming_the_root_itself_is_invalid(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        result = repo.compare(snap, [repo.root])
        self.assertViolation(result, repo.root, "invalid-declared-path", "none")

    def test_ac5_dot_segments_are_normalized_in_declared_paths(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("feature-docs/x/new.md", "n\n")
        self.assertAccepted(repo.compare(snap, ["./feature-docs//x/./new.md"]))

    def test_ac5_new_file_differing_only_by_case_from_a_sibling(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("docs/Readme.md", "upper\n")
        result = repo.compare(snap, ["docs/Readme.md"])
        self.assertViolation(result, "docs/Readme.md", "case-collision", "untracked")

    def test_ac5_new_directory_differing_only_by_case_from_a_sibling(self):
        repo = self.make_repo()
        snap = repo.dispatch([], self.ROOTS)
        repo.write("Docs/new.md", "n\n")
        result = repo.compare(snap, ["Docs/new.md"])
        self.assertViolation(result, "Docs/new.md", "case-collision", "untracked")

    def test_ac5_case_collision_with_a_sibling_only_in_the_pinned_tree(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("docs/readme.md")], self.ROOTS)
        repo.remove("docs/readme.md")
        repo.write("docs/Readme.md", "upper\n")
        result = repo.compare(snap, ["docs/Readme.md", "docs/readme.md"])
        self.assertViolation(result, "docs/Readme.md", "case-collision", "untracked")

    def test_ac5_modifying_an_existing_name_is_not_a_case_collision(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("docs/readme.md")], self.ROOTS)
        repo.write("docs/readme.md", "changed\n")
        self.assertAccepted(repo.compare(snap, ["docs/readme.md"]))

    def test_ac5_symlink_wins_over_scope_reason_for_the_same_path(self):
        repo = self.make_repo()
        snap = repo.dispatch([], ["feature-docs/x"])
        repo.symlink("src/ln.py", "app.py")
        result = repo.compare(snap, ["src/ln.py"])
        self.assertViolation(result, "src/ln.py", "symlink-in-path", "untracked")


# ---------------------------------------------------------------- AC-6 ----

TOKENS_PATH = "design-system/tokens.yaml"
TOKENS_TEXT = (
    "colors:\n"
    "  primary: \"#fff\"\n"
    "  secondary: \"#000\"\n"
    "spacing:\n"
    "  sm: 4\n"
    "version: 1\n"
    "flag: true\n"
)


class TestExtendOnlyYaml(ScopeCase):
    def setup_tokens(self, text=TOKENS_TEXT):
        files = dict(BASE_FILES)
        files[TOKENS_PATH] = text
        repo = self.make_repo(files=files)
        snap = repo.dispatch([T(TOKENS_PATH, "extend_only")], [])
        return repo, snap

    def judge(self, new_text, original=TOKENS_TEXT):
        repo, snap = self.setup_tokens(original)
        repo.write(TOKENS_PATH, new_text)
        return repo.compare(snap, [TOKENS_PATH])

    def assertTokensAccepted(self, new_text, original=TOKENS_TEXT):
        result = self.judge(new_text, original)
        self.assertAccepted(result)

    def assertTokensViolation(self, new_text, reason, original=TOKENS_TEXT):
        result = self.judge(new_text, original)
        self.assertEqual(1, result.code, result.out)
        self.assertViolation(result, TOKENS_PATH, reason, "tracked")

    def test_ac6_baseline_records_key_paths_and_values(self):
        _, snap = self.setup_tokens()
        baseline = snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]
        self.assertEqual("yaml_key_paths", baseline["rule"])
        self.assertEqual("present", baseline["state"])
        # A key path is the list of its levels; each level keeps the key's
        # type and value (task0007).
        def levels(*names):
            return tuple(("string", name) for name in names)

        self.assertEqual(
            {
                levels("colors"), levels("colors", "primary"),
                levels("colors", "secondary"), levels("spacing"),
                levels("spacing", "sm"), levels("version"), levels("flag"),
            },
            {
                tuple((level["type"], level["value"]) for level in entry["path"])
                for entry in baseline["entries"]
            },
        )

    def test_ac6_added_top_level_key_is_accepted(self):
        self.assertTokensAccepted(TOKENS_TEXT + "radius: 2\n")

    def test_ac6_added_key_beneath_a_map_is_accepted(self):
        self.assertTokensAccepted(
            TOKENS_TEXT.replace("  sm: 4\n", "  sm: 4\n  md: 8\n")
        )

    def test_ac6_reformatting_without_changing_values_is_accepted(self):
        self.assertTokensAccepted(
            "# a comment\n"
            "version: 1\n"
            "flag: true\n"
            "spacing: {sm: 4}\n"
            "colors:\n"
            "  secondary: '#000'\n"
            "  primary: '#fff'\n"
        )

    def test_ac6_removed_key_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT.replace("  secondary: \"#000\"\n", ""),
            "extend-only-key-removed",
        )

    def test_ac6_removed_nested_map_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT.replace("spacing:\n  sm: 4\n", ""),
            "extend-only-key-removed",
        )

    def test_ac6_changed_value_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT.replace("#fff", "#eee"), "extend-only-value-changed"
        )

    def test_ac6_value_type_change_is_a_violation(self):
        for label, new in (
            ("int to string", TOKENS_TEXT.replace("version: 1", "version: \"1\"")),
            ("int to float", TOKENS_TEXT.replace("version: 1", "version: 1.0")),
            ("bool to int", TOKENS_TEXT.replace("flag: true", "flag: 1")),
        ):
            with self.subTest(label):
                self.assertTokensViolation(new, "extend-only-value-changed")

    def test_ac6_map_replaced_by_a_scalar_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT.replace("spacing:\n  sm: 4\n", "spacing: 4\n"),
            "extend-only-value-changed",
        )

    def test_ac6_scalar_replaced_by_a_map_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT.replace("version: 1\n", "version:\n  major: 1\n"),
            "extend-only-value-changed",
        )

    def test_ac6_new_content_that_is_not_a_map_is_a_violation(self):
        for label, new in (
            ("list", "- a\n- b\n"),
            ("scalar", "just text\n"),
            ("empty", ""),
            ("invalid yaml", "colors: [unclosed\n"),
        ):
            with self.subTest(label):
                self.assertTokensViolation(new, "extend-only-uncomparable")

    def test_ac6_new_content_with_an_alias_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT + "base: &b {x: 1}\nother: *b\n", "extend-only-uncomparable"
        )

    def test_ac6_new_content_with_a_merge_key_is_a_violation(self):
        self.assertTokensViolation(
            TOKENS_TEXT + "extra:\n  <<: {x: 1}\n", "extend-only-uncomparable"
        )

    def test_ac6_uncomparable_baseline_makes_any_change_a_violation(self):
        original = "base: &b {x: 1}\nother: *b\n"
        repo, snap = self.setup_tokens(original)
        baseline = snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]
        self.assertEqual("uncomparable", baseline["state"])
        repo.write(TOKENS_PATH, original + "added: 1\n")
        result = repo.compare(snap, [TOKENS_PATH])
        self.assertViolation(result, TOKENS_PATH, "extend-only-uncomparable", "tracked")

    def test_ac6_unchanged_uncomparable_target_is_not_a_change(self):
        original = "- a\n- b\n"
        repo, snap = self.setup_tokens(original)
        result = repo.compare(snap, [])
        self.assertAccepted(result)

    def test_ac6_extend_only_target_absent_at_snapshot_records_absent(self):
        repo = self.make_repo()
        snap = repo.dispatch([T(TOKENS_PATH, "extend_only")], [])
        baseline = snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]
        self.assertEqual("absent", baseline["state"])
        repo.write(TOKENS_PATH, "a: 1\n")
        result = repo.compare(snap, [TOKENS_PATH])
        self.assertViolation(
            result, TOKENS_PATH, "target-not-creatable", "untracked"
        )

    def test_ac6_value_equal_to_a_map_in_a_list_is_compared_whole(self):
        original = "items:\n  - {a: 1}\n  - {b: 2}\n"
        self.assertTokensViolation(
            "items:\n  - {a: 1}\n  - {b: 3}\n",
            "extend-only-value-changed",
            original=original,
        )
        self.assertTokensAccepted(
            "items:\n  - {a: 1}\n  - {b: 2}\nmore: 1\n", original=original
        )

    def test_ac6_dotted_key_beside_a_nested_path_is_a_separate_key_path(self):
        # task0007: key paths keep every level, so the dotted key "a.b" never
        # collides with the nested path a -> b.
        original = "a:\n  b: 1\n\"a.b\": 2\n"
        repo, snap = self.setup_tokens(original)
        baseline = snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]
        self.assertEqual("present", baseline["state"])
        self.assertEqual(
            {
                (("string", "a"),),
                (("string", "a"), ("string", "b")),
                (("string", "a.b"),),
            },
            {
                tuple((level["type"], level["value"]) for level in entry["path"])
                for entry in baseline["entries"]
            },
        )


TASK_PATH = "feature-docs/feat/TASK.md"
TASK_TEXT = "# Task\n\nBody.\n\n## Expected Result\n\nDone.\n"


class TestExtendOnlyTaskMd(ScopeCase):
    def setup_task(self, text=TASK_TEXT):
        files = dict(BASE_FILES)
        files[TASK_PATH] = text
        repo = self.make_repo(files=files)
        snap = repo.dispatch([T(TASK_PATH, "extend_only")], [])
        return repo, snap

    def judge(self, new_text, original=TASK_TEXT):
        repo, snap = self.setup_task(original)
        repo.write(TASK_PATH, new_text)
        return repo.compare(snap, [TASK_PATH])

    def assertAppendAccepted(self, appended, original=TASK_TEXT):
        self.assertAccepted(self.judge(original + appended, original))

    def assertAppendViolation(self, new_text, reason, original=TASK_TEXT):
        result = self.judge(new_text, original)
        self.assertEqual(1, result.code, result.out)
        self.assertViolation(result, TASK_PATH, reason, "tracked")

    def test_ac6_baseline_is_the_full_text(self):
        _, snap = self.setup_task()
        self.assertEqual(
            {"rule": "markdown_prefix", "state": "present", "text": TASK_TEXT},
            snap["snapshot"]["extend_only_baselines"][TASK_PATH],
        )

    def test_ac6_append_without_a_heading_is_accepted(self):
        self.assertAppendAccepted("\nSecurity note: validate input.\n")

    def test_ac6_append_of_a_hash_without_a_space_is_accepted(self):
        self.assertAppendAccepted("\n#hashtag line\n")

    def test_ac6_append_of_an_indented_code_line_is_accepted(self):
        self.assertAppendAccepted("\n    # four spaces make code, not a heading\n")

    def test_ac6_append_of_seven_hashes_is_accepted(self):
        self.assertAppendAccepted("\n####### too many\n")

    def test_ac6_append_after_a_heading_that_ends_the_file_is_accepted(self):
        original = "# Task\n\n## Expected Result"
        self.assertAppendAccepted("\nbody\n", original=original)

    def test_ac6_unchanged_content_with_a_mode_change_is_accepted(self):
        repo, snap = self.setup_task()
        repo.chmod(TASK_PATH, 0o755)
        self.assertAccepted(repo.compare(snap, [TASK_PATH]))

    def test_ac6_changed_prefix_is_a_violation(self):
        self.assertAppendViolation(
            TASK_TEXT.replace("Body.", "Edited.") + "\nextra\n",
            "extend-only-prefix-changed",
        )

    def test_ac6_truncation_is_a_violation(self):
        self.assertAppendViolation(
            TASK_TEXT[:-6], "extend-only-prefix-changed"
        )

    def test_ac6_appended_heading_lines_are_violations(self):
        for label, appended in (
            ("h2", "\n## New section\n"),
            ("h1", "\n# New\n"),
            ("h6", "\n###### Deep\n"),
            ("three leading spaces", "\n   ## indented\n"),
            ("hash alone", "\n#\n"),
            ("hash then tab", "\n#\tTabbed\n"),
            ("crlf", "\r\n## Crlf heading\r\n"),
            ("bare cr", "\r## Cr heading\r"),
        ):
            with self.subTest(label):
                self.assertAppendViolation(
                    TASK_TEXT + appended,
                    "extend-only-heading-appended",
                )

    def test_ac6_append_completing_a_heading_on_the_last_line_is_a_violation(self):
        original = "# Task\n\n##"
        self.assertAppendViolation(
            original + " Heading\n",
            "extend-only-heading-appended",
            original=original,
        )

    def test_ac6_heading_inside_a_longer_append_is_a_violation(self):
        self.assertAppendViolation(
            TASK_TEXT + "\nfine\n\n## Hidden\n\nalso fine\n",
            "extend-only-heading-appended",
        )

    def test_ac6_uncomparable_baseline_makes_any_change_a_violation(self):
        original = b"\xff\xfe not utf-8"
        repo, snap = self.setup_task(original)
        repo.write(TASK_PATH, original + b"\nappended\n")
        baseline = snap["snapshot"]["extend_only_baselines"][TASK_PATH]
        self.assertEqual("uncomparable", baseline["state"])
        result = repo.compare(snap, [TASK_PATH])
        self.assertViolation(result, TASK_PATH, "extend-only-uncomparable", "tracked")

    def test_ac6_extend_only_target_elsewhere_is_an_input_error(self):
        repo = self.make_repo()
        for path in ("src/app.py", "feature-docs/feat/SPEC.md", "feature-docs/TASK.md",
                     "feature-docs/a/b/TASK.md", "design-system/other.yaml"):
            with self.subTest(path):
                result = repo.snapshot([T(path, "extend_only")], [])
                self.assertEqual(2, result.code)
                self.assertEqual(b"", result.raw)
                self.assertIn(path, result.err)


# ---------------------------------------------------------------- AC-7 ----


class TestNoMutation(ScopeCase):
    """TS-15: the worktree files, the index file bytes and every ref are
    unchanged after every run, in every outcome."""

    def stale_stat_info(self, repo):
        for rel in ("README.md", "src/app.py", "docs/readme.md"):
            os.utime(repo.path(rel), (1_000_000_000, 1_000_000_000))

    def test_fixture_plain_status_would_rewrite_the_index(self):
        repo = self.make_repo()
        self.stale_stat_info(repo)
        before = capture_state(repo)["index"]
        proc = subprocess.run(
            ["git", "-C", repo.root, "status", "--porcelain"],
            capture_output=True, env=git_env(),
        )
        self.assertEqual(0, proc.returncode)
        self.assertNotEqual(before, capture_state(repo)["index"])

    def test_ac7_snapshot_ok_changes_nothing(self):
        repo = self.make_repo()
        self.stale_stat_info(repo)
        before = capture_state(repo)
        result = repo.snapshot([T("README.md")], ["feature-docs/x"])
        self.assertEqual(0, result.code)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_snapshot_refusal_changes_nothing(self):
        repo = self.make_repo()
        repo.write("README.md", "dirty\n")
        repo.write("untracked.txt", "u\n")
        repo.git("add", "untracked.txt")
        self.stale_stat_info(repo)
        before = capture_state(repo)
        result = repo.snapshot([T("/abs")], [])
        self.assertEqual(1, result.code)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_snapshot_input_error_changes_nothing(self):
        repo = self.make_repo()
        before = capture_state(repo)
        policy = repo.doc("bad.json", {"targets": "nope", "allowed_write_roots": []})
        result = run_script(
            "snapshot", "--worktree", repo.root, "--write-policy", policy,
            cwd=repo.out,
        )
        self.assertEqual(2, result.code)
        self.assertTrue(result.err.startswith("scope-verify: "), result.err)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_compare_with_violations_changes_nothing(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md", "preserve")], ["feature-docs/x"])
        self.stale_stat_info(repo)
        repo.write("README.md", "changed\n")
        repo.write("src/new.py", "n\n")
        repo.symlink("feature-docs/x/ln.md", "SPEC.md")
        repo.remove("src/app.py")
        repo.chmod("docs/readme.md", 0o755)
        before = capture_state(repo)
        result = repo.compare(snap, ["README.md"])
        self.assertEqual(1, result.code)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_compare_ok_changes_nothing(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], ["feature-docs/x"])
        repo.write("README.md", "changed\n")
        self.stale_stat_info(repo)
        before = capture_state(repo)
        result = repo.compare(snap, ["README.md"])
        self.assertEqual(0, result.code)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_compare_after_branch_advance_changes_nothing(self):
        repo = self.make_repo()
        snap = repo.dispatch([], ["feature-docs/x"])
        repo.advance_branch_externally()
        self.stale_stat_info(repo)
        before = capture_state(repo)
        result = repo.compare(snap, [])
        self.assertTrue(result.out["head_moved"])
        self.assertEqual(before, capture_state(repo))

    def test_ac7_compare_exit_2_changes_nothing(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        self.stale_stat_info(repo)
        before = capture_state(repo)
        result = repo.compare(
            snap, [], artifacts={"snapshot_digest": "sha256:" + "0" * 64,
                                 "written_artifacts": []},
        )
        self.assertEqual(2, result.code)
        self.assertEqual(before, capture_state(repo))

    def test_ac7_no_bytecode_is_written_by_running_the_script(self):
        before = sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*"))
        repo = self.make_repo()
        repo.dispatch([], [])
        self.assertEqual(before, sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*")))


class TestDigestIntegrity(ScopeCase):
    def test_ac7_digest_mismatch_is_exit_2_with_nothing_on_stdout(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], [])
        tampered = json.loads(json.dumps(snap))
        tampered["snapshot"]["allowed_write_roots"] = ["."]
        path = repo.doc("snapshot-tampered.json", tampered)
        result = repo.compare(snap, [], snapshot_doc=path)
        self.assertEqual(2, result.code)
        self.assertEqual(b"", result.raw)
        self.assertIn("digest", result.err)

    def test_ac7_missing_digest_is_exit_2_with_nothing_on_stdout(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        result = repo.compare(snap, [], artifacts={"written_artifacts": []})
        self.assertEqual(2, result.code)
        self.assertEqual(b"", result.raw)
        self.assertIn("snapshot_digest", result.err)

    def test_ac7_malformed_digest_is_exit_2(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        for bad in ("", "sha256:abc", 7, None, snap["snapshot_digest"].upper()):
            with self.subTest(bad):
                result = repo.compare(
                    snap, [], artifacts={"snapshot_digest": bad, "written_artifacts": []}
                )
                self.assertEqual(2, result.code)
                self.assertEqual(b"", result.raw)

    def test_ac7_rewriting_the_snapshot_document_does_not_matter(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], ["feature-docs/x"])
        reordered = {
            "snapshot_digest": snap["snapshot_digest"],
            "snapshot": dict(reversed(list(snap["snapshot"].items()))),
        }
        path = os.path.join(repo.out, "snapshot-pretty.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(reordered, handle, indent=4)
        repo.write("README.md", "changed\n")
        result = repo.compare(snap, ["README.md"], snapshot_doc=path)
        self.assertAccepted(result)

    def test_ac7_digest_covers_non_ascii_unescaped(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("README.md")], ["feature-docs/ドキュメント"])
        self.assertEqual(
            normalized_digest(snap["snapshot"]), snap["snapshot_digest"]
        )
        self.assertIn("ドキュメント".encode("utf-8"), repo.snapshot([], ["feature-docs/ドキュメント"]).raw)


class TestPathsAsData(ScopeCase):
    NAMES = [
        "-rf.md",
        "-",
        "a b.md",
        "q\"uote.md",
        "it's.md",
        "new\nline.md",
        ":(top)magic.md",
        "*.md",
        "[a].md",
        "日本語.md",
    ]

    def test_ac7_special_file_names_are_paths(self):
        repo = self.make_repo()
        snap = repo.dispatch([], ["-root"])
        written = []
        for name in self.NAMES:
            rel = "-root/" + name
            repo.write(rel, "x\n")
            written.append(rel)
        result = repo.compare(snap, written)
        self.assertAccepted(result)
        self.assertEqual(
            sorted(written), [e["path"] for e in result.out["change_set"]]
        )
        for entry in result.out["change_set"]:
            self.assertEqual(repo.blob(b"x\n"), entry["blob_id"])

    def test_ac7_special_names_of_tracked_files_are_paths(self):
        names = ["-dash.md", "sp ace.md", "q\"x.md", ":(glob)*.md", "tab\there.md"]
        repo = self.make_repo(files={name: "orig\n" for name in names}, symlinks={})
        snap = repo.dispatch([T(name) for name in names], [])
        for name in names:
            repo.write(name, "changed\n")
        result = repo.compare(snap, names)
        self.assertAccepted(result)
        self.assertEqual(sorted(names), [e["path"] for e in result.out["change_set"]])

    def test_ac7_special_names_as_snapshot_targets_and_roots(self):
        repo = self.make_repo()
        result = repo.snapshot([T("-weird target.md", "create")], ["-root", "a b"])
        self.assertEqual(0, result.code, result.err)

    def test_ac7_special_names_in_refusals_are_reported_verbatim(self):
        repo = self.make_repo()
        repo.write("-untracked file.md", "x\n")
        result = repo.snapshot([], [])
        self.assertEqual(
            [{"path": "-untracked file.md", "reason": "untracked-file"}],
            result.out["refusals"],
        )


class TestInputErrors(ScopeCase):
    def assertExit2(self, result, mention=None):
        self.assertEqual(2, result.code, (result.raw, result.err))
        self.assertEqual(b"", result.raw)
        self.assertTrue(
            result.err.startswith("scope-verify: "),
            f"stderr carries a reason prefixed with the program name: {result.err!r}",
        )
        if mention is not None:
            self.assertIn(mention, result.err)

    def policy_run(self, repo, policy, worktree=None):
        path = os.path.join(repo.out, "policy-raw.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(policy if isinstance(policy, str) else json.dumps(policy))
        return run_script(
            "snapshot", "--worktree", worktree or repo.root, "--write-policy", path,
            cwd=repo.out,
        )

    def test_ac7_usage_errors_exit_2_with_a_reason(self):
        repo = self.make_repo()
        policy = repo.doc("p.json", {"targets": [], "allowed_write_roots": []})
        cases = [
            [],
            ["bogus"],
            ["snapshot"],
            ["snapshot", "--worktree", repo.root],
            ["snapshot", "--write-policy", policy],
            ["snapshot", "--worktree", repo.root, "--write-policy", policy, "--extra", "x"],
            ["snapshot", "--worktree", repo.root, "--write-policy", policy, "stray"],
            ["compare"],
            ["compare", "--snapshot", policy],
            ["compare", "--written-artifacts", policy],
            ["--help"],
            ["-h"],
        ]
        for argv in cases:
            with self.subTest(argv=argv[:2]):
                self.assertExit2(run_script(*argv, cwd=repo.out))

    def test_ac7_policy_document_errors(self):
        repo = self.make_repo()
        cases = {
            "not json": "{nope",
            "not an object": [],
            "targets missing": {"allowed_write_roots": []},
            "roots missing": {"targets": []},
            "targets not a list": {"targets": {}, "allowed_write_roots": []},
            "roots not a list": {"targets": [], "allowed_write_roots": "x"},
            "root not a string": {"targets": [], "allowed_write_roots": [1]},
            "entry not an object": {"targets": ["a"], "allowed_write_roots": []},
            "entry without path": {
                "targets": [{"action": "create"}], "allowed_write_roots": []},
            "entry with empty path": {
                "targets": [{"path": "", "action": "create"}],
                "allowed_write_roots": []},
            "entry path not a string": {
                "targets": [{"path": 3, "action": "create"}],
                "allowed_write_roots": []},
            "unknown action": {
                "targets": [{"path": "a", "action": "overwrite"}],
                "allowed_write_roots": []},
            "action missing": {"targets": [{"path": "a"}], "allowed_write_roots": []},
            "regenerate without source": {
                "targets": [{"path": "a", "action": "regenerate"}],
                "allowed_write_roots": []},
            "path repeated": {
                "targets": [T("a/b", "create"), T("a/b", "preserve")],
                "allowed_write_roots": []},
            "path repeated after normalization": {
                "targets": [T("a/b", "create"), T("./a//b", "preserve")],
                "allowed_write_roots": []},
        }
        for label, policy in cases.items():
            with self.subTest(label):
                self.assertExit2(self.policy_run(repo, policy))

    def test_ac7_policy_file_that_cannot_be_read(self):
        repo = self.make_repo()
        result = run_script(
            "snapshot", "--worktree", repo.root,
            "--write-policy", os.path.join(repo.out, "missing.json"),
            cwd=repo.out,
        )
        self.assertExit2(result)

    def test_ac7_worktree_errors(self):
        repo = self.make_repo()
        policy = {"targets": [], "allowed_write_roots": []}
        self.assertExit2(
            self.policy_run(repo, policy, worktree=os.path.join(repo.out, "none"))
        )
        self.assertExit2(self.policy_run(repo, policy, worktree=repo.out))
        self.assertExit2(
            self.policy_run(repo, policy, worktree=repo.path("feature-docs"))
        )

    def test_ac7_compare_document_errors(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        digest = snap["snapshot_digest"]
        cases = {
            "artifacts not an object": [],
            "written_artifacts not a list": {
                "snapshot_digest": digest, "written_artifacts": "a"},
            "element is a number": {
                "snapshot_digest": digest, "written_artifacts": [1]},
            "object element without a path": {
                "snapshot_digest": digest, "written_artifacts": [{"sha256": "x"}]},
            "object element with a non-string path": {
                "snapshot_digest": digest, "written_artifacts": [{"path": 2}]},
            "fixes not a list": {
                "snapshot_digest": digest, "written_artifacts": [],
                "other_feature_doc_fixes": "x"},
            "fix without a path": {
                "snapshot_digest": digest, "written_artifacts": [],
                "other_feature_doc_fixes": [{"change": "c"}]},
        }
        for label, artifacts in cases.items():
            with self.subTest(label):
                self.assertExit2(repo.compare(snap, [], artifacts=artifacts))

    def test_ac7_absent_or_null_written_artifacts_is_an_empty_list(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        digest = snap["snapshot_digest"]
        cases = {
            "member absent": {"snapshot_digest": digest},
            "member null": {"snapshot_digest": digest, "written_artifacts": None},
        }
        for label, artifacts in cases.items():
            with self.subTest(label):
                result = repo.compare(snap, [], artifacts=artifacts)
                self.assertAccepted(result)

    def test_ac7_compare_snapshot_document_errors(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        digest = snap["snapshot_digest"]
        good = {"snapshot_digest": digest, "written_artifacts": []}
        for label, content in (
            ("not json", "{nope"),
            ("not an object", "[]"),
            ("no snapshot member", json.dumps({"snapshot_digest": digest})),
            ("snapshot not an object", json.dumps({"snapshot": 1})),
        ):
            with self.subTest(label):
                path = os.path.join(repo.out, "bad-snapshot.json")
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(content)
                self.assertExit2(repo.compare(snap, [], snapshot_doc=path, artifacts=good))
        self.assertExit2(
            repo.compare(
                snap, [], snapshot_doc=os.path.join(repo.out, "missing.json"),
                artifacts=good,
            )
        )

    def test_ac7_a_snapshot_whose_member_shape_is_wrong_is_exit_2(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        broken = json.loads(json.dumps(snap))
        del broken["snapshot"]["head"]
        broken["snapshot_digest"] = normalized_digest(broken["snapshot"])
        path = repo.doc("broken.json", broken)
        result = repo.compare(broken, [], snapshot_doc=path)
        self.assertExit2(result)

    def test_ac7_unknown_pinned_commit_is_exit_2(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        broken = json.loads(json.dumps(snap))
        broken["snapshot"]["head"] = "1" * 40
        broken["snapshot_digest"] = normalized_digest(broken["snapshot"])
        path = repo.doc("broken.json", broken)
        self.assertExit2(repo.compare(broken, [], snapshot_doc=path))


class TestCandidateOnlyCost(ScopeCase):
    """NFR2: content hashing and blob-id lookup run only for the candidate
    paths, and no whole-index listing runs."""

    def run_in_process(self, module, argv, repo):
        calls = []
        real = module.run_git

        def recording(root, args, stdin=None):
            calls.append((list(args), stdin))
            return real(root, args, stdin)

        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(module, "run_git", recording), \
                mock.patch.dict(os.environ, git_env(), clear=True), \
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

    def test_nfr2_only_candidate_paths_are_hashed(self):
        files = {f"src/file{i:02d}.txt": f"{i}\n" for i in range(40)}
        repo = self.make_repo(files=files, symlinks={})
        snap = repo.dispatch([T("src/file07.txt")], ["feature-docs/x"])
        repo.write("src/file07.txt", "changed\n")
        repo.write("feature-docs/x/new.md", "n\n")
        artifacts = repo.doc(
            "written.json",
            {
                "snapshot_digest": snap["snapshot_digest"],
                "written_artifacts": ["src/file07.txt", "feature-docs/x/new.md"],
            },
        )
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module,
            ["compare", "--snapshot", os.path.join(repo.out, "snapshot.json"),
             "--written-artifacts", artifacts],
            repo,
        )
        self.assertEqual(0, code, out)
        self.assertEqual(
            ["feature-docs/x/new.md", "src/file07.txt"], sorted(self.hashed_paths(calls))
        )
        for args, _ in calls:
            # The flag read (`ls-files -v`, task0006) carries no blob id and
            # no mode; every other `ls-files` is limited to the untracked set.
            if args[0] == "ls-files" and "-v" not in args:
                self.assertIn("--others", args, args)
            if args[0] == "ls-tree":
                self.assertNotIn("-r", args, args)
            if args[0] in ("diff-index", "ls-tree", "diff-files", "diff"):
                self.assertNotIn("HEAD", args, args)
            self.assertNotIn("--stage", args)
            self.assertNotIn("-s", args)

    def test_nfr2_nothing_is_hashed_when_nothing_changed(self):
        files = {f"src/file{i:02d}.txt": f"{i}\n" for i in range(20)}
        repo = self.make_repo(files=files, symlinks={})
        snap = repo.dispatch([], [])
        artifacts = repo.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": []},
        )
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module,
            ["compare", "--snapshot", os.path.join(repo.out, "snapshot.json"),
             "--written-artifacts", artifacts],
            repo,
        )
        self.assertEqual(0, code)
        self.assertEqual([], self.hashed_paths(calls))
        self.assertEqual([], [a for a, _ in calls if a[0] == "hash-object"])

    def test_nfr2_the_pinned_sha_not_the_live_head_is_diffed(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [])
        pinned = snap["snapshot"]["head"]
        repo.advance_branch_externally()
        artifacts = repo.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": []},
        )
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module,
            ["compare", "--snapshot", os.path.join(repo.out, "snapshot.json"),
             "--written-artifacts", artifacts],
            repo,
        )
        self.assertEqual(0, code)
        diffs = [a for a, _ in calls if a[0] == "diff-index"]
        self.assertTrue(diffs)
        for args in diffs:
            self.assertIn(pinned, args)

    def test_nfr2_snapshot_lists_no_whole_index(self):
        files = {f"src/file{i:02d}.txt": f"{i}\n" for i in range(20)}
        repo = self.make_repo(files=files, symlinks={})
        policy = repo.doc("p.json", {"targets": [], "allowed_write_roots": []})
        module = load_script_module()
        code, calls, out = self.run_in_process(
            module,
            ["snapshot", "--worktree", repo.root, "--write-policy", policy],
            repo,
        )
        self.assertEqual(0, code)
        for args, _ in calls:
            self.assertNotEqual("hash-object", args[0])
            # The flag read (`ls-files -v`, task0006) carries no blob id and
            # no mode; every other `ls-files` is limited to the untracked set.
            if args[0] == "ls-files" and "-v" not in args:
                self.assertIn("--others", args, args)
            self.assertNotIn("--stage", args)
            self.assertNotIn("-s", args)

    def test_loading_the_script_in_process_writes_no_bytecode(self):
        before = sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*"))
        flag = sys.dont_write_bytecode
        load_script_module()
        self.assertEqual(flag, sys.dont_write_bytecode)
        self.assertEqual(before, sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*")))


if __name__ == "__main__":
    unittest.main()
