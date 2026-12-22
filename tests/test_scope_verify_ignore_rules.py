"""Tests for task0005 of worker-scope-verify-script: `em-workflow/scripts/
scope-verify.py` `compare` under changed ignore rules, and the removal kinds
`staged` and `retain`.

Every test builds its own temporary git repository (fixed author and committer
identity through the environment) and never touches the real repository or the
user's git configuration: `GIT_CONFIG_GLOBAL`, `HOME` and `XDG_CONFIG_HOME`
point at files and directories inside the temporary directory. The script is
run as a child process unless a test needs to record its git invocations
(NFR2), in which case it is loaded in-process: nothing is loaded when this
module is imported, and the load turns bytecode writing off while the module
body runs and restores the previous value afterwards.

The case-insensitive mode of git is switched on with the repository's own
`core.ignorecase` option; no test depends on the host filesystem.

Acceptance criteria (tasks/task0005.md) map to the test classes:

  AC-1  TestChangedRulesOfATrackedIgnoreFile
  AC-2  TestPathsBeneathANewlyIgnoredDirectory, TestCaseInsensitiveIgnoreFileName
  AC-3  TestRetain
  AC-4  TestStaged
  AC-5  TestCostWhenNoRuleSourceChanged, TestCostWhenARuleSourceChanged
  AC-6  TestNoMutation, TestDocstring

and two classes keep the judgment under the pinned rule set faithful to git's
own matching: TestPinnedRuleSetFollowsGit, TestRepositoryLevelSources.

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import collections
import importlib.util
import io
import json
import os
import re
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

ROOT = "feature-docs/x"

Result = collections.namedtuple("Result", "code out raw err")
Scenario = collections.namedtuple("Scenario", "repo snap written")
Call = collections.namedtuple("Call", "root args stdin kwargs")

BASE_FILES = {
    "README.md": "readme\n",
    "src/app.py": "print(1)\n",
    "feature-docs/x/SPEC.md": "spec\n",
}


def make_env(base, scratch):
    """The environment of every git and script run: no GIT_* variable of the
    host, a fixed identity, and the global configuration, HOME and the
    temporary directory all inside `base`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.invalid",
        GIT_CONFIG_GLOBAL=os.path.join(base, "gitconfig"),
        GIT_CONFIG_NOSYSTEM="1",
        HOME=os.path.join(base, "home"),
        XDG_CONFIG_HOME=os.path.join(base, "xdg"),
        TMPDIR=scratch,
    )
    return env


def load_script_module():
    """In-process load with bytecode writing off for the module body only."""
    spec = importlib.util.spec_from_file_location("scope_verify_ignore_rules", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


class Recorder:
    """Wraps the script's `run_git`, keeping every invocation."""

    def __init__(self, module, fail_on=None):
        self.real = module.run_git
        self.calls = []
        self.fail_on = fail_on
        self.error = module.InputError

    def __call__(self, root, args, stdin=None, **kwargs):
        self.calls.append(Call(root, list(args), stdin, dict(kwargs)))
        if self.fail_on is not None and self.fail_on(root, args):
            raise self.error("injected git failure")
        return self.real(root, args, stdin, **kwargs)


class Repo:
    """A temporary git repository (`root`), a sibling directory (`out`) that
    holds the JSON documents, an empty directory (`scratch`) that is the
    script's temporary directory, and a global excludes file."""

    def __init__(self, files=None, ignore=None, ignorecase=False, configured_excludes=True):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-ignore-test-")
        self.base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(self.base, "repo")
        self.out = os.path.join(self.base, "out")
        self.scratch = os.path.join(self.base, "scratch")
        self.global_ignore = os.path.join(self.base, "global-ignore")
        for path in (self.root, self.out, self.scratch):
            os.mkdir(path)
        if not configured_excludes:
            # git's default location: $XDG_CONFIG_HOME/git/ignore
            self.global_ignore = os.path.join(self.base, "xdg", "git", "ignore")
            os.makedirs(os.path.dirname(self.global_ignore))
        with open(os.path.join(self.base, "gitconfig"), "w", encoding="utf-8") as handle:
            if configured_excludes:
                handle.write(f"[core]\n\texcludesFile = {self.global_ignore}\n")
        with open(self.global_ignore, "w", encoding="utf-8") as handle:
            handle.write("")
        self.env = make_env(self.base, self.scratch)
        self.git("init", "-q", "-b", "main")
        if ignorecase:
            self.git("config", "core.ignorecase", "true")
        files = dict(BASE_FILES if files is None else files)
        if ignore is not None:
            files[".gitignore"] = ignore
        for rel, text in files.items():
            self.write(rel, text)
        self.commit_all(
            "base", [rel for rel in files if rel.rsplit("/", 1)[-1].lower() == ".gitignore"]
        )

    def close(self):
        self._tmp.cleanup()

    # ---- plumbing helpers

    def path(self, rel):
        return os.path.join(self.root, rel)

    def git(self, *args, stdin=None):
        proc = subprocess.run(
            ["git", "-C", self.root, *args],
            input=stdin,
            capture_output=True,
            env=self.env,
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def blob(self, data):
        return self.git("hash-object", "--stdin", stdin=data).strip()

    def commit_all(self, message, ignore_files=()):
        self.git("add", "-A")
        if ignore_files:
            # `add -A` skips a file its own rules ignore.
            self.git("add", "-f", "--", *ignore_files)
        self.git("commit", "-q", "-m", message)

    def write(self, rel, data=""):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(full, "wb") as handle:
            handle.write(data)

    def remove(self, rel):
        os.remove(self.path(rel))

    def init_nested(self, rel):
        """A nested git repository (with a file) at `rel`."""
        full = self.path(rel)
        os.makedirs(full, exist_ok=True)
        with open(os.path.join(full, "inner.txt"), "w", encoding="utf-8") as handle:
            handle.write("inner\n")
        for args in (["init", "-q"], ["add", "inner.txt"], ["commit", "-q", "-m", "inner"]):
            subprocess.run(
                ["git", "-C", full, *args], check=True, capture_output=True, env=self.env
            )

    def common_dir(self):
        out = self.git("rev-parse", "--git-common-dir").strip()
        return os.path.realpath(os.path.join(self.root, out))

    def write_exclude(self, text):
        path = os.path.join(self.common_dir(), "info", "exclude")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def write_global_ignore(self, text):
        with open(self.global_ignore, "w", encoding="utf-8") as handle:
            handle.write(text)

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def linked(self, branch="feature"):
        """A linked worktree of this repository on a new branch, as the
        orchestrator's integration worktree is; it shares `out`, `scratch`
        and the environment."""
        path = os.path.join(self.base, "linked")
        self.git("worktree", "add", "-q", "-b", branch, path)
        other = Repo.__new__(Repo)
        other._tmp = self._tmp
        other.base = self.base
        other.root = path
        other.out = self.out
        other.scratch = self.scratch
        other.global_ignore = self.global_ignore
        other.env = self.env
        return other

    # ---- the two subcommands

    def run(self, *args, env=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            env=self.env if env is None else env,
            cwd=self.out,
        )
        out = json.loads(proc.stdout.decode("utf-8")) if proc.stdout else None
        return Result(
            proc.returncode, out, proc.stdout, proc.stderr.decode("utf-8", "replace")
        )

    def snapshot(self, targets, roots):
        policy = self.doc("policy.json", {"targets": targets, "allowed_write_roots": roots})
        return self.run("snapshot", "--worktree", self.root, "--write-policy", policy)

    def dispatch(self, targets, roots):
        result = self.snapshot(targets, roots)
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare_args(self, snap, written):
        document = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written},
        )
        return [
            "compare", "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", document,
        ]

    def compare(self, snap, written):
        return self.run(*self.compare_args(snap, written))

    def run_recorded(self, argv, fail_on=None):
        """Run `main(argv)` in-process; returns (code, calls, stdout object)."""
        module = load_script_module()
        recorder = Recorder(module, fail_on)
        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(module, "run_git", recorder), \
                mock.patch.dict(os.environ, self.env, clear=True), \
                mock.patch.object(tempfile, "tempdir", self.scratch), \
                mock.patch.object(sys, "stdout", stdout), \
                mock.patch.object(sys, "stderr", stderr):
            code = module.main(argv)
        stdout.flush()
        raw = stdout.buffer.getvalue()
        return code, recorder.calls, (json.loads(raw) if raw else None)


def T(path, action="replace_own", **extra):
    entry = {"path": path, "action": action}
    entry.update(extra)
    return entry


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def capture_state(repo):
    """The working-tree listing with content, the index file bytes, the HEAD
    file, every ref and the repository's exclude file (FR5)."""
    tree = {}
    for dirpath, dirnames, filenames in os.walk(repo.root):
        if dirpath == repo.root:
            dirnames[:] = [d for d in dirnames if d != ".git"]
            filenames = [f for f in filenames if f != ".git"]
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

    def git_file(name):
        path = repo.git("rev-parse", "--git-path", name).strip()
        full = os.path.join(repo.root, path)
        if not os.path.exists(full):
            return None
        with open(full, "rb") as handle:
            return handle.read()

    return {
        "tree": tree,
        "index": git_file("index"),
        "head_file": git_file("HEAD"),
        "exclude": git_file("info/exclude"),
        "refs": repo.git("for-each-ref", "--format=%(refname) %(objectname)"),
        "global": read_bytes(repo.global_ignore),
    }


class Case(unittest.TestCase):
    def make_repo(self, **kwargs):
        repo = Repo(**kwargs)
        self.addCleanup(repo.close)
        return repo

    def entries(self, result):
        return {e["path"]: e for e in result.out["change_set"]}

    def assertViolation(self, result, path, reason, removal):
        found = {v["path"]: v for v in result.out["violations"]}
        self.assertIn(path, found, f"no violation for {path!r}: {result.out}")
        self.assertEqual(
            {"path": path, "reason": reason, "removal": removal}, found[path]
        )

    def assertRemoval(self, result, path, removal):
        found = {v["path"]: v for v in result.out["violations"]}
        self.assertIn(path, found, f"no violation for {path!r}: {result.out}")
        self.assertEqual(removal, found[path]["removal"], found[path])

    def assertNoViolationFor(self, result, path):
        self.assertNotIn(path, [v["path"] for v in result.out["violations"]])

    def assertCreated(self, result, *paths):
        entries = self.entries(result)
        for path in paths:
            self.assertIn(path, entries, f"{path!r} missing from {sorted(entries)}")
            self.assertEqual("created", entries[path]["kind"], path)

    def assertNotInChangeSet(self, result, *paths):
        entries = self.entries(result)
        for path in paths:
            self.assertNotIn(path, entries, f"{path!r} is in the change set")


# ------------------------------------------------------------ scenarios ----


def reordered_rules(case):
    """The worker reorders the rules of the tracked ignore file so that the
    negated file becomes ignored, and creates it."""
    repo = case.make_repo(ignore="*.log\n!keep.log\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "!keep.log\n*.log\n")
    repo.write("keep.log", "k\n")
    return Scenario(repo, snap, [".gitignore"])


def removed_negation(case):
    repo = case.make_repo(ignore="*.log\n!keep.log\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "*.log\n")
    repo.write("keep.log", "k\n")
    return Scenario(repo, snap, [".gitignore"])


def newly_ignored_directory(case):
    """`hide/` is not ignored at the snapshot (the later negation wins); the
    worker swaps the two rules and fills the directory, an ignore file, a plain
    file and a nested repository included."""
    repo = case.make_repo(ignore="hide/\n!hide/\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "!hide/\nhide/\n")
    repo.write("hide/.gitignore", "!payload.txt\n")
    repo.write("hide/payload.txt", "p\n")
    repo.write("hide/deep/x.txt", "x\n")
    repo.init_nested("hide/nested")
    repo.init_nested("hide/deep/inner-repo")
    return Scenario(repo, snap, [".gitignore"])


def exposed_file(case):
    """`cache.tmp` was ignored before the dispatch; the worker deletes the rule
    that ignored it."""
    repo = case.make_repo(ignore="*.tmp\n")
    repo.write("cache.tmp", "c\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "# nothing is ignored any more\n")
    return Scenario(repo, snap, [".gitignore"])


def staged_and_unstaged(case):
    repo = case.make_repo()
    snap = repo.dispatch([], [ROOT])
    repo.write("staged.txt", "s\n")
    repo.git("add", "staged.txt")
    repo.write("plain.txt", "p\n")
    repo.write("src/app.py", "print(2)\n")
    return Scenario(repo, snap, ["staged.txt", "plain.txt", "src/app.py"])


def kept_by_the_global_excludes(case, configured=True):
    """`*.cache` is ignored by the global excludes file before and after the
    dispatch (a change to that file is an exit 2). The worker changes the
    tracked ignore file, so the pinned rule set is judged, and creates a file
    that the global excludes file ignores and one that nothing ignores."""
    repo = case.make_repo(ignore="*.log\n", configured_excludes=configured)
    repo.write_global_ignore("*.cache\n")
    repo.write("a.cache", "a\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "*.log\n*.bak\n")
    repo.write("b.cache", "b\n")
    repo.write("c.txt", "c\n")
    return Scenario(repo, snap, [".gitignore", "c.txt"])


def kept_by_the_exclude_file(case):
    """The same with the repository's exclude file, which lies in the common
    directory of a linked worktree."""
    main = case.make_repo(ignore="*.log\n")
    main.write_exclude("*.cache\n")
    repo = main.linked()
    repo.write("a.cache", "a\n")
    snap = repo.dispatch([T(".gitignore")], [ROOT])
    repo.write(".gitignore", "*.log\n*.bak\n")
    repo.write("b.cache", "b\n")
    repo.write("c.txt", "c\n")
    return Scenario(repo, snap, [".gitignore", "c.txt"])


# ---------------------------------------------------------------- AC-1 ----


class TestChangedRulesOfATrackedIgnoreFile(Case):
    def test_ac1_reordered_rules_leave_the_created_file_in_the_change_set(self):
        sc = reordered_rules(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(result, "keep.log")
        self.assertViolation(result, "keep.log", "outside-allowed-roots", "untracked")

    def test_ac1_a_deleted_negation_leaves_the_created_file_in_the_change_set(self):
        sc = removed_negation(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(result, "keep.log")
        self.assertViolation(result, "keep.log", "outside-allowed-roots", "untracked")

    def test_ac1_an_undeclared_file_inside_a_root_is_a_violation(self):
        repo = self.make_repo(ignore="*.log\n!feature-docs/x/keep.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "!feature-docs/x/keep.log\n*.log\n")
        repo.write("feature-docs/x/keep.log", "k\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, "feature-docs/x/keep.log")
        self.assertViolation(
            result, "feature-docs/x/keep.log", "undeclared-change", "untracked"
        )

    def test_ac1_a_declared_file_inside_a_root_is_accepted_and_listed(self):
        repo = self.make_repo(ignore="*.log\n!feature-docs/x/keep.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "!feature-docs/x/keep.log\n*.log\n")
        repo.write("feature-docs/x/keep.log", "k\n")
        result = repo.compare(snap, [".gitignore", "feature-docs/x/keep.log"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertCreated(result, "feature-docs/x/keep.log")

    def test_ac1_reordered_rules_of_a_nested_ignore_file(self):
        repo = self.make_repo(
            files={**BASE_FILES, "sub/.gitignore": "*.log\n!keep.log\n"}
        )
        snap = repo.dispatch([T("sub/.gitignore")], [ROOT])
        repo.write("sub/.gitignore", "!keep.log\n*.log\n")
        repo.write("sub/keep.log", "k\n")
        result = repo.compare(snap, ["sub/.gitignore"])
        self.assertCreated(result, "sub/keep.log")
        self.assertViolation(result, "sub/keep.log", "outside-allowed-roots", "untracked")

    def test_ac1_a_deleted_nested_ignore_file_does_not_hide_a_created_file(self):
        # The deepest ignore file wins under the pinned rules: sub/.gitignore
        # re-includes sub.log, so a created sub/sub.log was not ignored before.
        repo = self.make_repo(
            ignore="*.log\n",
            files={**BASE_FILES, "sub/.gitignore": "!sub.log\n", "sub/keep.txt": "k\n"},
        )
        snap = repo.dispatch([T("sub/.gitignore")], [ROOT])
        repo.remove("sub/.gitignore")
        repo.write("sub/sub.log", "s\n")
        result = repo.compare(snap, ["sub/.gitignore"])
        self.assertCreated(result, "sub/sub.log")
        self.assertViolation(result, "sub/sub.log", "outside-allowed-roots", "untracked")

    def test_ac1_a_changed_ignore_file_that_carries_an_index_flag_is_a_rule_source(self):
        # Git's own comparison skips the working tree of a flagged entry, but
        # git still reads the working-tree ignore file.
        for bit in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(bit=bit):
                repo = self.make_repo(ignore="*.log\n!keep.log\n")
                repo.git("update-index", bit, ".gitignore")
                snap = repo.dispatch([T(".gitignore")], [ROOT])
                repo.write(".gitignore", "!keep.log\n*.log\n")
                repo.write("keep.log", "k\n")
                result = repo.compare(snap, [".gitignore"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertCreated(result, "keep.log")
                self.assertViolation(
                    result, "keep.log", "outside-allowed-roots", "untracked"
                )


# ---------------------------------------------------------------- AC-2 ----


class TestPathsBeneathANewlyIgnoredDirectory(Case):
    def test_ac2_an_ignore_file_and_files_beneath_a_newly_ignored_directory(self):
        sc = newly_ignored_directory(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(
            result, "hide/.gitignore", "hide/payload.txt", "hide/deep/x.txt"
        )
        for path in ("hide/.gitignore", "hide/payload.txt", "hide/deep/x.txt"):
            self.assertViolation(result, path, "outside-allowed-roots", "untracked")

    def test_ac2_a_nested_repository_is_one_path_without_a_trailing_separator(self):
        sc = newly_ignored_directory(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertCreated(result, "hide/nested", "hide/deep/inner-repo")
        for path in self.entries(result):
            self.assertFalse(path.endswith("/"), path)
        self.assertRemoval(result, "hide/nested", "untracked")
        self.assertRemoval(result, "hide/deep/inner-repo", "untracked")

    def test_ac2_a_newly_ignored_nested_repository_is_not_dropped(self):
        repo = self.make_repo(ignore="nested/\n!nested/\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "!nested/\nnested/\n")
        repo.init_nested("nested")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, "nested")
        self.assertRemoval(result, "nested", "untracked")

    def test_ac2_a_new_rule_line_for_a_directory_with_an_ignore_file_inside(self):
        repo = self.make_repo()
        snap = repo.dispatch([T(".gitignore", "create")], [ROOT])
        repo.write(".gitignore", "hide/\n")
        repo.write("hide/.gitignore", "*\n")
        repo.write("hide/payload.txt", "p\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, ".gitignore", "hide/.gitignore", "hide/payload.txt")

    def test_ac2_paths_the_pinned_rules_ignored_stay_outside(self):
        repo = self.make_repo(ignore="hide/\n!hide/\n*.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "!hide/\nhide/\n*.log\n")
        repo.write("hide/a.log", "a\n")
        repo.write("hide/b.txt", "b\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, "hide/b.txt")
        self.assertNotInChangeSet(result, "hide/a.log")

    def test_ac2_an_untracked_ignore_file_outside_the_scope_is_found(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("sub/.gitignore", "*\n")
        repo.write("sub/payload.txt", "p\n")
        result = repo.compare(snap, [])
        self.assertCreated(result, "sub/.gitignore", "sub/payload.txt")
        self.assertRemoval(result, "sub/payload.txt", "untracked")


class TestCaseInsensitiveIgnoreFileName(Case):
    """An ignore file whose name differs from `.gitignore` only by case, in a
    repository whose case-insensitive mode is on. The mode is the repository's
    own `core.ignorecase`; whether the host filesystem is case-insensitive does
    not matter."""

    def test_ac2_untracked_ignore_files_with_a_case_variant_name_hide_nothing(self):
        repo = self.make_repo(ignorecase=True)
        snap = repo.dispatch([], [ROOT])
        repo.write(".GitIgnore", "hidden\n.GitIgnore\n")
        repo.write("hidden", "h\n")
        repo.write("sub/.GITIGNORE", "*\n")
        repo.write("sub/payload.txt", "p\n")
        result = repo.compare(snap, [])
        self.assertCreated(
            result, ".GitIgnore", "hidden", "sub/.GITIGNORE", "sub/payload.txt"
        )
        self.assertRemoval(result, "hidden", "untracked")

    def pinned_judgments(self, calls, repo):
        return [
            c for c in calls if c.root != repo.root and c.args[0] == "check-ignore"
        ]

    def changed_variant_run(self, ignorecase):
        repo = self.make_repo(
            files={**BASE_FILES, ".GitIgnore": "*.bak\n"}, ignorecase=ignorecase
        )
        snap = repo.dispatch([T(".GitIgnore")], [ROOT])
        repo.write(".GitIgnore", "*.bak\n*.tmp\n")
        repo.write("feature-docs/x/new.md", "n\n")
        code, calls, out = repo.run_recorded(repo.compare_args(snap, [".GitIgnore"]))
        self.assertIn(code, (0, 1), out)
        return repo, calls

    def test_ac2_a_changed_case_variant_is_a_rule_source_when_the_mode_is_on(self):
        repo, calls = self.changed_variant_run(ignorecase=True)
        self.assertTrue(self.pinned_judgments(calls, repo))

    def test_ac2_a_changed_case_variant_is_no_rule_source_when_the_mode_is_off(self):
        repo, calls = self.changed_variant_run(ignorecase=False)
        self.assertEqual([], self.pinned_judgments(calls, repo))


# ---------------------------------------------------------------- AC-3 ----


class TestRetain(Case):
    def test_ac3_an_exposed_ignored_file_is_a_violation_with_retain(self):
        sc = exposed_file(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(result, "cache.tmp")
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "retain")

    def test_ac3_a_created_file_the_pinned_rules_did_not_ignore_keeps_untracked(self):
        sc = exposed_file(self)
        sc.repo.write("fresh.txt", "f\n")
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertViolation(result, "fresh.txt", "outside-allowed-roots", "untracked")
        self.assertRemoval(result, "cache.tmp", "retain")

    def test_ac3_a_file_the_worker_created_and_the_pinned_rules_ignored_is_retained(self):
        sc = exposed_file(self)
        sc.repo.write("worker-made.tmp", "w\n")
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertRemoval(result, "worker-made.tmp", "retain")

    def test_ac3_every_file_of_an_exposed_directory_is_retained(self):
        repo = self.make_repo(ignore="cache/\n")
        repo.write("cache/a.bin", "a\n")
        repo.write("cache/sub/b.bin", "b\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, "cache/a.bin", "cache/sub/b.bin")
        self.assertRemoval(result, "cache/a.bin", "retain")
        self.assertRemoval(result, "cache/sub/b.bin", "retain")

    def test_ac3_an_exposed_file_that_is_also_staged_is_unstage(self):
        # A path that may predate the dispatch and has an index entry: only the
        # index entry is undone (task0015), the file is never moved.
        sc = exposed_file(self)
        sc.repo.git("add", "cache.tmp")
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertRemoval(result, "cache.tmp", "unstage")

    def test_ac3_a_staged_file_ignored_before_the_dispatch_is_unstaged_without_a_rule_change(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("cache.tmp", "c\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache.tmp")
        result = repo.compare(snap, [])
        self.assertCreated(result, "cache.tmp")
        self.assertRemoval(result, "cache.tmp", "unstage")

    def test_ac3_a_nested_ignore_file_deleted_exposes_its_files(self):
        repo = self.make_repo(files={**BASE_FILES, "sub/.gitignore": "*.dat\n"})
        repo.write("sub/old.dat", "o\n")
        snap = repo.dispatch([T("sub/.gitignore")], [ROOT])
        repo.remove("sub/.gitignore")
        result = repo.compare(snap, ["sub/.gitignore"])
        self.assertViolation(result, "sub/.gitignore", "deleted", "tracked")
        self.assertRemoval(result, "sub/old.dat", "retain")

    def test_ac3_an_exposed_file_that_is_a_permitted_create_target_is_accepted(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("feature-docs/x/keep.tmp", "k\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        result = repo.compare(snap, [".gitignore", "feature-docs/x/keep.tmp"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertCreated(result, "feature-docs/x/keep.tmp")


# ---------------------------------------------------------------- AC-4 ----


class TestStaged(Case):
    def test_ac4_a_new_file_added_to_the_index_is_staged(self):
        sc = staged_and_unstaged(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "staged.txt", "outside-allowed-roots", "staged")

    def test_ac4_the_same_file_not_added_to_the_index_is_untracked(self):
        sc = staged_and_unstaged(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertViolation(result, "plain.txt", "outside-allowed-roots", "untracked")

    def test_ac4_a_changed_path_of_the_pinned_tree_keeps_tracked(self):
        sc = staged_and_unstaged(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_a_staged_modification_of_a_pinned_path_keeps_tracked(self):
        sc = staged_and_unstaged(self)
        sc.repo.git("add", "src/app.py")
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_a_declared_but_unchanged_path_keeps_none(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        result = repo.compare(snap, ["README.md"])
        self.assertViolation(result, "README.md", "declared-unchanged", "none")

    def test_ac4_an_index_entry_without_a_working_tree_file_is_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("gone.txt", "g\n")
        repo.git("add", "gone.txt")
        repo.remove("gone.txt")
        result = repo.compare(snap, ["gone.txt"])
        entry = self.entries(result)["gone.txt"]
        self.assertEqual(("created", "absent"), (entry["kind"], entry["file_type"]))
        self.assertRemoval(result, "gone.txt", "staged")

    def test_ac4_a_staged_file_inside_a_root_that_is_undeclared_is_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("feature-docs/x/new.md", "n\n")
        repo.git("add", "feature-docs/x/new.md")
        result = repo.compare(snap, [])
        self.assertViolation(
            result, "feature-docs/x/new.md", "undeclared-change", "staged"
        )

    def test_ac4_a_staged_file_stays_staged_when_an_ignore_file_changed(self):
        repo = self.make_repo(ignore="*.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "*.log\n*.bak\n")
        repo.write("staged.txt", "s\n")
        repo.git("add", "staged.txt")
        result = repo.compare(snap, [".gitignore"])
        self.assertViolation(result, "staged.txt", "outside-allowed-roots", "staged")

    def test_ac4_a_staged_nested_repository_is_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.init_nested("nested")
        repo.git("add", "nested")
        result = repo.compare(snap, [])
        self.assertCreated(result, "nested")
        self.assertRemoval(result, "nested", "staged")

    def test_ac4_an_index_flag_set_on_a_staged_new_file_keeps_staged(self):
        # The flag violation of a path absent from the pinned tree keeps the
        # removal of its change: the path has an index entry.
        for bit in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(bit=bit):
                repo = self.make_repo()
                snap = repo.dispatch([], [ROOT])
                repo.write("feature-docs/x/new.md", "n\n")
                repo.git("add", "feature-docs/x/new.md")
                repo.git("update-index", bit, "feature-docs/x/new.md")
                result = repo.compare(snap, ["feature-docs/x/new.md"])
                self.assertEqual(1, result.code, (result.out, result.err))
                self.assertViolation(
                    result, "feature-docs/x/new.md", "index-flag-changed", "staged"
                )


# ---------------------------------------------------------------- AC-5 ----


def many_files():
    files = dict(BASE_FILES)
    files.update({f"src/file{i:02d}.txt": f"{i}\n" for i in range(30)})
    return files


class CostCase(Case):
    def hashed(self, calls):
        paths = []
        for call in calls:
            if call.args[0] == "hash-object" and "--" in call.args:
                paths.extend(call.args[call.args.index("--") + 1:])
        return sorted(paths)

    def pinned_calls(self, calls, repo):
        return [c for c in calls if c.root != repo.root]

    def assertNoWholeTreeAccess(self, calls):
        for call in calls:
            name = call.args[0]
            if name == "ls-files":
                # the untracked listings, and the index-flag read that carries
                # no blob id and no mode (`ls-files -v`)
                self.assertTrue(
                    "--others" in call.args or call.args == ["ls-files", "-v", "-z"],
                    call.args,
                )
            if name == "ls-tree":
                for flag in ("-r", "-t", "--full-tree"):
                    self.assertNotIn(flag, call.args, call.args)
                after = call.args[call.args.index("--") + 1:] if "--" in call.args else []
                for spec in after:
                    # an ignore file by name, or the one-level listing of a
                    # directory (the case-collision check reads those too)
                    self.assertTrue(
                        spec.endswith("/") or spec.rsplit("/", 1)[-1] == ".gitignore",
                        call.args,
                    )
            if name == "cat-file":
                self.assertEqual(["cat-file", "--batch"], call.args)
                for line in call.stdin.split(b"\n"):
                    if line:
                        self.assertRegex(line.decode("ascii"), r"^[0-9a-f]{40,64}$")
            self.assertNotIn("--stage", call.args)
            self.assertNotIn("-s", call.args)
            if name in ("diff-index", "ls-tree", "diff-files", "diff"):
                self.assertNotIn("HEAD", call.args)


class TestCostWhenNoRuleSourceChanged(CostCase):
    def test_ac5_no_judgment_runs_under_the_pinned_rule_set(self):
        repo = self.make_repo(files=many_files(), ignore="*.log\n")
        snap = repo.dispatch([], [ROOT])
        repo.write("feature-docs/x/new.md", "n\n")
        repo.write("trace.log", "t\n")
        code, calls, out = repo.run_recorded(repo.compare_args(snap, ["feature-docs/x/new.md"]))
        self.assertEqual(0, code, out)
        self.assertEqual([], self.pinned_calls(calls, repo))
        self.assertEqual(
            [], [c for c in calls if c.args[0] in ("check-ignore", "init", "cat-file")]
        )
        self.assertEqual(["feature-docs/x/new.md"], self.hashed(calls))
        self.assertEqual(
            ["feature-docs/x/new.md"], [e["path"] for e in out["change_set"]]
        )
        self.assertNoWholeTreeAccess(calls)
        self.assertEqual([], os.listdir(repo.scratch))

    def test_ac5_a_touched_ignore_file_is_no_rule_source_change(self):
        repo = self.make_repo(files=many_files(), ignore="*.log\n")
        snap = repo.dispatch([], [ROOT])
        os.utime(repo.path(".gitignore"), (1_000_000, 1_000_000))
        repo.write("feature-docs/x/new.md", "n\n")
        code, calls, out = repo.run_recorded(repo.compare_args(snap, ["feature-docs/x/new.md"]))
        self.assertEqual(0, code, out)
        self.assertEqual([], self.pinned_calls(calls, repo))
        self.assertEqual(
            [], [c for c in calls if c.args[0] in ("check-ignore", "init", "cat-file")]
        )
        self.assertNoWholeTreeAccess(calls)


class TestCostWhenARuleSourceChanged(CostCase):
    def worker_acts(self, repo):
        repo.write("feature-docs/x/new.md", "n\n")

    def scenario(self, kind):
        """(repo, snap) after a worker that changed one kind of rule source
        and created one untracked file."""
        repo = self.make_repo(files=many_files(), ignore="*.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        if kind == "tracked-ignore-file-modified":
            repo.write(".gitignore", "*.log\n*.bak\n")
        elif kind == "tracked-ignore-file-deleted":
            repo.remove(".gitignore")
        elif kind == "new-ignore-file":
            repo.write("sub/.gitignore", "*.bak\n")
        elif kind == "new-self-ignoring-ignore-file":
            repo.write("sub/.gitignore", "*\n")
        else:
            raise AssertionError(kind)
        self.worker_acts(repo)
        return repo, snap

    KINDS = (
        "tracked-ignore-file-modified",
        "tracked-ignore-file-deleted",
        "new-ignore-file",
        "new-self-ignoring-ignore-file",
    )

    def test_ac5_each_rule_source_change_runs_the_pinned_judgment(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                repo, snap = self.scenario(kind)
                code, calls, out = repo.run_recorded(repo.compare_args(snap, []))
                self.assertIn(code, (0, 1), out)
                judgments = [
                    c for c in calls
                    if c.root != repo.root and c.args[0] == "check-ignore"
                ]
                self.assertTrue(judgments, f"no judgment under the pinned rules: {kind}")
                self.assertEqual([], os.listdir(repo.scratch))

    def test_ac5_only_candidate_paths_are_hashed_and_no_tracked_path_is_listed(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                repo, snap = self.scenario(kind)
                code, calls, out = repo.run_recorded(repo.compare_args(snap, []))
                self.assertIn(code, (0, 1), out)
                present = [
                    e["path"] for e in out["change_set"] if e["file_type"] != "absent"
                ]
                self.assertEqual(sorted(present), self.hashed(calls))
                self.assertIn("feature-docs/x/new.md", present)
                self.assertNoWholeTreeAccess(calls)

    def test_ac5_an_expanded_newly_ignored_directory_hashes_only_its_files(self):
        sc = newly_ignored_directory(self)
        code, calls, out = sc.repo.run_recorded(sc.repo.compare_args(sc.snap, sc.written))
        self.assertEqual(1, code, out)
        present = [e["path"] for e in out["change_set"] if e["file_type"] != "absent"]
        self.assertEqual(sorted(present), self.hashed(calls))
        self.assertNoWholeTreeAccess(calls)


# ---------------------------------------------------------------- AC-6 ----


class TestNoMutation(Case):
    COMPARE_SCENARIOS = {
        "reordered-rules": reordered_rules,
        "removed-negation": removed_negation,
        "newly-ignored-directory": newly_ignored_directory,
        "exposed-file": exposed_file,
        "staged": staged_and_unstaged,
        "global-excludes": kept_by_the_global_excludes,
        "exclude-file": kept_by_the_exclude_file,
    }

    def test_ac6_compare_changes_nothing_and_leaves_no_temporary_directory(self):
        for name, build in self.COMPARE_SCENARIOS.items():
            with self.subTest(scenario=name):
                sc = build(self)
                before = capture_state(sc.repo)
                result = sc.repo.compare(sc.snap, sc.written)
                self.assertIn(result.code, (0, 1), (result.out, result.err))
                self.assertEqual(before, capture_state(sc.repo))
                self.assertEqual([], os.listdir(sc.repo.scratch))

    def test_ac6_snapshot_changes_nothing_and_leaves_no_temporary_directory(self):
        for linked in (False, True):
            with self.subTest(linked=linked):
                repo = self.make_repo(ignore="*.tmp\nsub/\n.gitignore\n", ignorecase=True)
                if linked:
                    repo = repo.linked()
                repo.write("cache.tmp", "c\n")
                repo.write("sub/ignored.txt", "i\n")
                repo.write("sub2/.gitignore", "*.dat\n")
                repo.write_global_ignore("*.cache\n")
                repo.write("a.cache", "a\n")
                before = capture_state(repo)
                result = repo.snapshot([T(".gitignore")], [ROOT])
                self.assertEqual(0, result.code, (result.out, result.err))
                self.assertEqual(before, capture_state(repo))
                self.assertEqual([], os.listdir(repo.scratch))

    def test_ac6_a_temporary_directory_inside_the_worktree_is_refused_untouched(self):
        sc = reordered_rules(self)
        inside = os.path.join(sc.repo.root, "tmp-inside")
        os.mkdir(inside)
        before = capture_state(sc.repo)
        env = dict(sc.repo.env, TMPDIR=inside)
        result = sc.repo.run(*sc.repo.compare_args(sc.snap, sc.written), env=env)
        self.assertEqual(2, result.code)
        self.assertEqual(b"", result.raw)
        self.assertEqual(before, capture_state(sc.repo))
        self.assertEqual([], os.listdir(inside))

    def test_ac6_a_failure_while_judging_leaves_no_temporary_directory(self):
        sc = reordered_rules(self)
        code, calls, out = sc.repo.run_recorded(
            sc.repo.compare_args(sc.snap, sc.written),
            fail_on=lambda root, args: args[0] == "check-ignore" and root != sc.repo.root,
        )
        self.assertEqual(2, code)
        self.assertIsNone(out)
        self.assertTrue([c for c in calls if c.args[0] == "check-ignore"])
        self.assertEqual([], os.listdir(sc.repo.scratch))

    def test_ac6_the_run_does_not_write_bytecode(self):
        before = sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*"))
        sc = reordered_rules(self)
        sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(before, sorted(SCRIPTS_DIR.glob("__pycache__/scope-verify*")))


class TestDocstring(Case):
    def setUp(self):
        self.doc = load_script_module().__doc__

    def test_ac6_the_removal_values_staged_and_retain_are_defined(self):
        for token in ("tracked", "untracked", "staged", "retain", "none"):
            self.assertRegex(self.doc, rf"(?m)^\s+{token}\s{{2,}}\S", token)

    def test_ac6_retain_and_staged_say_what_the_orchestrator_does(self):
        text = " ".join(self.doc.split())
        self.assertIn("index entry", text)
        self.assertRegex(text, r"retain\s+the path is absent from the pinned tree")
        self.assertRegex(text, r"staged\s+the path is absent from the pinned tree")

    def test_ac6_every_reason_token_the_script_emits_is_defined(self):
        source = SCRIPT.read_text(encoding="utf-8")
        emitted = set(re.findall(r'return "([a-z]+(?:-[a-z]+)+)"', source))
        known = {
            "symlink-in-path", "case-collision", "not-a-target", "deleted",
            "action-forbids-change", "source-unchanged",
            "not-in-other-feature-doc-fixes", "file-type-changed",
            "extend-only-uncomparable", "extend-only-key-removed",
            "extend-only-value-changed", "extend-only-prefix-changed",
            "extend-only-heading-appended", "target-not-creatable",
            "outside-allowed-roots", "undeclared-change", "declared-unchanged",
            "invalid-declared-path", "non-regular-entry", "untracked-file",
            "unmerged-path", "staged-change", "uncommitted-change",
            "invalid-path", "absolute-path", "parent-segment", "symlink",
            "outside-project-root",
        }
        for token in sorted(emitted - known):
            self.assertIn(f"`{token}`", self.doc, f"new token {token} is not defined")


# ------------------------------------------------- fidelity to git itself ----


class TestPinnedRuleSetFollowsGit(Case):
    def test_ac3_pinned_nested_ignore_files_keep_their_files_outside(self):
        repo = self.make_repo(files={**BASE_FILES, "sub/.gitignore": "*.dat\n"})
        repo.write("sub/old.dat", "o\n")
        snap = repo.dispatch([T(".gitignore", "create")], [ROOT])
        repo.write(".gitignore", "other/\n")
        repo.write("sub/new.dat", "n\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertNotInChangeSet(result, "sub/old.dat", "sub/new.dat")

    def test_ac1_pinned_negations_are_kept(self):
        repo = self.make_repo(ignore="*.log\n!keep.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "*.log\n!keep.log\nother/\n")
        repo.write("keep.log", "k\n")
        repo.write("x.log", "x\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, "keep.log")
        self.assertNotInChangeSet(result, "x.log")
        self.assertRemoval(result, "keep.log", "untracked")

    def test_ac3_an_untracked_ignore_file_effective_at_the_snapshot_stays_effective(self):
        # The tracked root rule `.gitignore` ignores every untracked ignore file;
        # sub/.gitignore hides nothing at the snapshot, so the clean check
        # passes. Its rules belong to the pinned rule set.
        repo = self.make_repo(ignore=".gitignore\n")
        repo.write("sub/.gitignore", "*.dat\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", ".gitignore\nother/\n")
        repo.write("sub/new.dat", "n\n")
        repo.write("sub/plain.txt", "p\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertNotInChangeSet(result, "sub/new.dat", "sub/.gitignore")
        self.assertCreated(result, "sub/plain.txt")

    def test_ac3_a_changed_untracked_ignore_file_is_judged_against_its_snapshot_content(self):
        repo = self.make_repo(ignore=".gitignore\n")
        repo.write("sub/.gitignore", "*.dat\n")
        snap = repo.dispatch([], [ROOT])
        repo.write("sub/.gitignore", "*.txt\n")
        repo.write("sub/new.dat", "n\n")
        repo.write("sub/new.txt", "n\n")
        result = repo.compare(snap, [])
        # new.dat was ignored under the snapshot content and is not now; new.txt
        # is ignored now and was not before.
        self.assertCreated(result, "sub/new.txt", "sub/new.dat")
        self.assertRemoval(result, "sub/new.dat", "retain")
        self.assertRemoval(result, "sub/new.txt", "untracked")

    NAMES = [":(glob)a.dat", ":!b.dat", ":/c.dat", "-d.dat", "e f.dat", "g\nh.dat"]

    def test_ac1_special_file_names_are_judged_as_plain_paths(self):
        repo = self.make_repo(ignore="other/\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "other/\n*.dat\n")
        for name in self.NAMES:
            repo.write(name, "x\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(result, *self.NAMES)

    def test_ac3_special_file_names_are_retained_when_exposed(self):
        repo = self.make_repo(ignore="*.dat\n")
        for name in self.NAMES:
            repo.write(name, "x\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        result = repo.compare(snap, [".gitignore"])
        self.assertCreated(result, *self.NAMES)
        for name in self.NAMES:
            self.assertRemoval(result, name, "retain")

    def test_ac3_an_ignored_directory_stays_outside_under_both_rule_sets(self):
        repo = self.make_repo(ignore="build/\n")
        repo.write("build/out.bin", "b\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "build/\nother/\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertNotInChangeSet(result, "build/out.bin")


class TestRepositoryLevelSources(Case):
    """The repository's exclude file and the global excludes file are part of
    both rule sets. A change to either during the window is an exit 2 (the
    control state of the git binding), so they are read as they are."""

    def assertKeptOutside(self, sc):
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertCreated(result, "c.txt")
        self.assertNotInChangeSet(result, "a.cache", "b.cache")
        self.assertRemoval(result, "c.txt", "untracked")

    def test_ac3_a_path_the_global_excludes_file_ignores_stays_outside(self):
        self.assertKeptOutside(kept_by_the_global_excludes(self))

    def test_ac3_a_path_the_default_global_excludes_location_ignores_stays_outside(self):
        self.assertKeptOutside(kept_by_the_global_excludes(self, configured=False))

    def test_ac3_a_path_the_exclude_file_ignores_stays_outside(self):
        self.assertKeptOutside(kept_by_the_exclude_file(self))

    def test_ac3_a_removed_rule_does_not_expose_a_path_the_global_excludes_file_ignores(self):
        repo = self.make_repo(ignore="*.cache\n")
        repo.write_global_ignore("*.cache\n")
        repo.write("a.cache", "a\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "# nothing\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertNotInChangeSet(result, "a.cache")

    def test_ac3_a_changed_global_excludes_file_is_an_exit_2_before_any_judgment(self):
        repo = self.make_repo(ignore="*.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "*.log\n*.bak\n")
        repo.write_global_ignore("secret.dat\n")
        repo.write("secret.dat", "s\n")
        result = repo.compare(snap, [".gitignore"])
        self.assertEqual(2, result.code)
        self.assertEqual(b"", result.raw)
        self.assertEqual([], os.listdir(repo.scratch))


if __name__ == "__main__":
    unittest.main()
