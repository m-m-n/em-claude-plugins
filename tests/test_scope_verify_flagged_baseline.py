"""Tests for task0013 of worker-scope-verify-script: `scope-verify.py snapshot`
refuses to pin a worktree in which a tracked file that carries the
assume-unchanged or the skip-worktree bit already differs from its pinned
entry. Git's own status comparison skips such a path, so the clean check
observes it directly; without that, an edit made before the dispatch would be
reported as the worker's change and restored away by the `tracked` removal.

Every test builds its own temporary git repository (fixed author and committer
identity through the environment, the global and the system git configuration
being empty files inside the temporary directory) and never touches the real
repository or the user's git configuration. The script is run as a child
process unless a test needs to record its git invocations (NFR2), in which
case it is loaded in-process: nothing is loaded when this module is imported,
and the load turns bytecode writing off while the module body runs and
restores the previous value afterwards.

Acceptance criteria (tasks/task0013.md) map to the test classes:

  AC-1  TestChangedContentIsRefused
  AC-2  TestModeAndFileTypeAreRefused
  AC-3  TestAbsentFlaggedPathIsNotRefused
  AC-4  TestEqualFlaggedPathIsNotRefused
  AC-5  TestRefusalCost
  AC-6  TestNothingChangesOnRefusal

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import collections
import importlib.util
import io
import json
import os
import shutil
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

REASON = "flagged-uncommitted-change"
BITS = ("assume-unchanged", "skip-worktree")

BASE_FILES = {
    "README.md": "readme\n",
    "src/app.py": "print(1)\n",
    "src/lib.py": "print(2)\n",
    "docs/guide.md": "guide\n",
    "feature-docs/x/SPEC.md": "spec\n",
    "bin/run.sh": "#!/bin/sh\nexit 0\n",
}
EXECUTABLE = ("bin/run.sh",)
SYMLINKS = {"src/app-link": "app.py"}


def load_script_module():
    """In-process load with bytecode writing off for the module body only."""
    spec = importlib.util.spec_from_file_location("scope_verify_flagged", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


class Sandbox:
    """One temporary repository (`root`, the worktree under test) and a
    directory for the JSON documents (`out`), inside one temporary directory
    together with the global and the system configuration files."""

    def __init__(self, files=None):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-flagged-")
        self.base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(self.base, "repo")
        self.out = os.path.join(self.base, "out")
        self.global_config = os.path.join(self.base, "global.gitconfig")
        self.system_config = os.path.join(self.base, "system.gitconfig")
        os.mkdir(self.root)
        os.mkdir(self.out)
        for path in (self.global_config, self.system_config):
            with open(path, "w", encoding="utf-8"):
                pass
        self.git("init", "-q", "-b", "main")
        for rel, text in (BASE_FILES if files is None else files).items():
            self.write(rel, text)
        for rel in EXECUTABLE:
            if os.path.exists(self.path(rel)):
                os.chmod(self.path(rel), 0o755)
        for rel, target in SYMLINKS.items():
            os.symlink(target, self.path(rel))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("switch", "-q", "-c", "feature")

    def close(self):
        self._tmp.cleanup()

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

    def git(self, *args, env_extra=None):
        env = self.env()
        env.update(env_extra or {})
        proc = subprocess.run(
            ["git", "-C", self.root, *args], capture_output=True, env=env
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def path(self, rel):
        return os.path.join(self.root, rel)

    def write(self, rel, data=""):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data.encode("utf-8") if isinstance(data, str) else data)

    def flag(self, rel, bit, on=True):
        self.git("update-index", ("--" if on else "--no-") + bit, rel)

    def status(self):
        """`git status` as the clean check sees it, with no index refresh."""
        return self.git(
            "status", "--porcelain", "--untracked-files=all",
            env_extra={"GIT_OPTIONAL_LOCKS": "0"},
        )

    def flags(self):
        return self.git("ls-files", "-v")

    def stale_stat_info(self):
        """Old timestamps on tracked files, so that a plain `git status` would
        rewrite the index."""
        for rel in ("README.md", "docs/guide.md"):
            os.utime(self.path(rel), (1_000_000_000, 1_000_000_000))

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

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

    def snapshot(self, targets=None, roots=None):
        policy = self.doc(
            "policy.json",
            {
                "targets": [] if targets is None else targets,
                "allowed_write_roots": ["feature-docs/x"] if roots is None else roots,
            },
        )
        return self.run_script(
            "snapshot", "--worktree", self.root, "--write-policy", policy
        )

    def dispatch(self):
        """A passing snapshot; writes the whole stdout object as S."""
        result = self.snapshot()
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare(self, snap, written):
        artifacts = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written},
        )
        return self.run_script(
            "compare", "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", artifacts,
        )


def capture_state(sb):
    """Every file and directory under the temporary directory (the worktree,
    the git directory with its index file, every ref, the configuration
    files), except the documents directory and the object store: content,
    mode and timestamp (TS-15)."""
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


class FlaggedCase(unittest.TestCase):
    def make_sandbox(self, **kwargs):
        sandbox = Sandbox(**kwargs)
        self.addCleanup(sandbox.close)
        return sandbox

    def hide_edit(self, sb, bit, rel, edit):
        """Set the bit on the clean tracked file, then change the file: git's
        own status reports nothing, so the change is hidden from it."""
        sb.flag(rel, bit)
        edit()
        self.assertEqual("", sb.status(), "the flag must hide the edit from git status")

    def assertRefused(self, result, *paths):
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(["refusals"], list(result.out))
        self.assertEqual(
            [{"path": p, "reason": REASON} for p in sorted(paths)],
            result.out["refusals"],
        )

    def assertPinned(self, result):
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual({"snapshot", "snapshot_digest"}, set(result.out))

    def absent_paths(self, result):
        """The flagged paths the snapshot records as having nothing at the
        path."""
        records = result.out["snapshot"]["index_flags"]
        return sorted(path for path, record in records.items() if record["absent"])


# ---------------------------------------------------------------- AC-1 ----


class TestChangedContentIsRefused(FlaggedCase):
    """AC-1 (TS-26): a flagged tracked file whose working-tree content was
    changed before `snapshot` is refused, whichever bit it carries."""

    def test_ac1_changed_content_is_refused_for_each_bit(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                self.hide_edit(
                    sb, bit, "src/app.py", lambda: sb.write("src/app.py", "print('mine')\n")
                )
                self.assertRefused(sb.snapshot(), "src/app.py")

    def test_ac1_a_path_carrying_both_bits_is_refused(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        self.hide_edit(
            sb, "skip-worktree", "src/app.py",
            lambda: sb.write("src/app.py", "print('mine')\n"),
        )
        self.assertRefused(sb.snapshot(), "src/app.py")

    def test_ac1_every_changed_flagged_path_is_listed_ascending(self):
        sb = self.make_sandbox()
        sb.flag("src/lib.py", "skip-worktree")
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("README.md", "skip-worktree")  # left alone: not refused
        sb.write("src/lib.py", "print('mine')\n")
        sb.write("src/app.py", "print('mine')\n")
        self.assertEqual("", sb.status())
        self.assertRefused(sb.snapshot(), "src/app.py", "src/lib.py")

    def test_ac1_an_unflagged_change_is_not_a_flagged_refusal(self):
        sb = self.make_sandbox()
        sb.flag("README.md", "assume-unchanged")
        sb.write("src/app.py", "print('mine')\n")
        result = sb.snapshot()
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(
            [{"path": "src/app.py", "reason": "uncommitted-change"}],
            result.out["refusals"],
        )

    def test_ac1_refusals_of_every_kind_come_together(self):
        sb = self.make_sandbox()
        self.hide_edit(
            sb, "skip-worktree", "src/app.py",
            lambda: sb.write("src/app.py", "print('mine')\n"),
        )
        sb.write("notes.txt", "untracked\n")
        result = sb.snapshot()
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(
            [
                {"path": "notes.txt", "reason": "untracked-file"},
                {"path": "src/app.py", "reason": REASON},
            ],
            result.out["refusals"],
        )

    def test_ac1_a_flagged_path_absent_from_the_pinned_tree_is_compared_as_such(self):
        # Anything present at a path the pinned tree does not hold is a
        # difference.
        sb = self.make_sandbox()
        sb.write("extra.txt", "extra\n")
        sb.git("add", "extra.txt")
        sb.flag("extra.txt", "skip-worktree")
        result = sb.snapshot()
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIn(
            {"path": "extra.txt", "reason": REASON}, result.out["refusals"]
        )


# ---------------------------------------------------------------- AC-2 ----


class TestModeAndFileTypeAreRefused(FlaggedCase):
    """AC-2 (TS-26): a present flagged file whose only difference is the
    owner-execute bit, or whose file type changed between a regular file and a
    symlink, is refused the same way."""

    def test_ac2_owner_execute_bit_set_is_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                self.hide_edit(
                    sb, bit, "src/app.py", lambda: os.chmod(sb.path("src/app.py"), 0o755)
                )
                self.assertRefused(sb.snapshot(), "src/app.py")

    def test_ac2_owner_execute_bit_cleared_is_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                self.hide_edit(
                    sb, bit, "bin/run.sh", lambda: os.chmod(sb.path("bin/run.sh"), 0o644)
                )
                self.assertRefused(sb.snapshot(), "bin/run.sh")

    def test_ac2_regular_file_replaced_by_a_symlink_is_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()

                def edit():
                    os.remove(sb.path("src/lib.py"))
                    os.symlink("app.py", sb.path("src/lib.py"))

                self.hide_edit(sb, bit, "src/lib.py", edit)
                self.assertRefused(sb.snapshot(), "src/lib.py")

    def test_ac2_symlink_replaced_by_a_regular_file_of_the_same_bytes_is_refused(self):
        # The file holds the link text, so its blob id equals the symlink's:
        # only the file type and the mode differ.
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()

                def edit():
                    os.remove(sb.path("src/app-link"))
                    sb.write("src/app-link", "app.py")

                self.hide_edit(sb, bit, "src/app-link", edit)
                self.assertRefused(sb.snapshot(), "src/app-link")

    def test_ac2_symlink_that_points_elsewhere_is_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()

                def edit():
                    os.remove(sb.path("src/app-link"))
                    os.symlink("lib.py", sb.path("src/app-link"))

                self.hide_edit(sb, bit, "src/app-link", edit)
                self.assertRefused(sb.snapshot(), "src/app-link")

    def test_ac2_a_symlink_is_never_followed(self):
        # The flagged regular file becomes a link to a file with the very same
        # content: followed, nothing would differ.
        sb = self.make_sandbox()

        def edit():
            os.remove(sb.path("src/lib.py"))
            sb.write("src/lib-copy.py", "print(2)\n")
            os.symlink("lib-copy.py", sb.path("src/lib.py"))

        sb.flag("src/lib.py", "skip-worktree")
        edit()
        result = sb.snapshot()
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIn({"path": "src/lib.py", "reason": REASON}, result.out["refusals"])


# ---------------------------------------------------------------- AC-3 ----


class TestAbsentFlaggedPathIsNotRefused(FlaggedCase):
    """AC-3 (TS-26, TS-19): a flagged path with nothing at it in the working
    tree (a sparse checkout) is not refused, and `compare` over an untouched
    dispatch reports no change for it."""

    def test_ac3_skip_worktree_path_with_nothing_at_it_is_not_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                sb.flag("src/app.py", bit)
                os.remove(sb.path("src/app.py"))
                self.assertEqual("", sb.status())
                result = sb.snapshot()
                self.assertPinned(result)
                self.assertEqual(["src/app.py"], self.absent_paths(result))

    def test_ac3_compare_over_an_untouched_dispatch_reports_no_change(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                sb.flag("src/app.py", bit)
                os.remove(sb.path("src/app.py"))
                snap = sb.dispatch()
                result = sb.compare(snap, [])
                self.assertEqual(0, result.code, (result.out, result.err))
                self.assertTrue(result.out["ok"])
                self.assertEqual([], result.out["violations"])
                self.assertEqual([], result.out["change_set"])

    def test_ac3_a_whole_directory_removed_from_the_working_tree_is_not_refused(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "skip-worktree")
        sb.flag("src/lib.py", "skip-worktree")
        sb.flag("src/app-link", "skip-worktree")
        shutil.rmtree(sb.path("src"))
        self.assertEqual("", sb.status())
        result = sb.snapshot()
        self.assertPinned(result)
        self.assertEqual(
            ["src/app-link", "src/app.py", "src/lib.py"],
            self.absent_paths(result),
        )

    def test_ac3_an_absent_path_does_not_hide_a_changed_one(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "skip-worktree")
        os.remove(sb.path("src/app.py"))
        self.hide_edit(
            sb, "assume-unchanged", "src/lib.py",
            lambda: sb.write("src/lib.py", "print('mine')\n"),
        )
        self.assertRefused(sb.snapshot(), "src/lib.py")


# ---------------------------------------------------------------- AC-4 ----


class TestEqualFlaggedPathIsNotRefused(FlaggedCase):
    """AC-4 (TS-1, TS-19): a flagged path whose working-tree state equals its
    pinned entry is not refused."""

    def test_ac4_flagged_files_left_alone_are_not_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                for rel in ("src/app.py", "bin/run.sh", "src/app-link"):
                    sb.flag(rel, bit)
                result = sb.snapshot()
                self.assertPinned(result)
                self.assertEqual(
                    {"bin/run.sh", "src/app-link", "src/app.py"},
                    set(result.out["snapshot"]["index_flags"]),
                )
                self.assertEqual([], self.absent_paths(result))

    def test_ac4_a_file_rewritten_with_the_same_bytes_is_not_refused(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                sb.flag("src/app.py", bit)
                sb.write("src/app.py", BASE_FILES["src/app.py"])
                os.utime(sb.path("src/app.py"), (1_000_000_000, 1_000_000_000))
                self.assertPinned(sb.snapshot())

    def test_ac4_a_change_made_and_undone_is_not_refused(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "skip-worktree")
        sb.write("src/app.py", "print('mine')\n")
        sb.write("src/app.py", BASE_FILES["src/app.py"])
        self.assertPinned(sb.snapshot())

    def test_ac4_compare_after_a_passing_snapshot_reports_no_change(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        sb.flag("bin/run.sh", "skip-worktree")
        snap = sb.dispatch()
        result = sb.compare(snap, [])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual([], result.out["change_set"])

    def test_ac4_snapshot_without_a_flag_is_pinned_as_before(self):
        sb = self.make_sandbox()
        result = sb.snapshot()
        self.assertPinned(result)
        self.assertEqual({}, result.out["snapshot"]["index_flags"])


# ---------------------------------------------------------------- AC-5 ----


class TestRefusalCost(FlaggedCase):
    """AC-5 (NFR2, TS-26): the recorded git invocations of `snapshot` hash
    exactly the present flagged paths and run no whole-index blob-id or mode
    listing."""

    OPTIONS_THAT_READ_MORE = {
        "-s", "--stage", "--debug", "--eol", "--format", "-m", "--modified",
        "-d", "--deleted", "-o", "--others", "-r",
    }

    def many_files(self):
        files = dict(BASE_FILES)
        files.update({f"src/file{i:02d}.txt": f"{i}\n" for i in range(30)})
        return files

    def run_snapshot(self, sb):
        module = load_script_module()
        policy = sb.doc("p.json", {"targets": [], "allowed_write_roots": []})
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
            code = module.main(
                ["snapshot", "--worktree", sb.root, "--write-policy", policy]
            )
        stderr.flush()
        self.assertEqual(b"", stderr.buffer.getvalue(), "no error text expected")
        return code, calls, json.loads(stdout.buffer.getvalue())

    def hashed_paths(self, calls):
        paths = []
        for args, _ in calls:
            if args and args[0] == "hash-object" and "--" in args:
                paths.extend(args[args.index("--") + 1:])
        return sorted(paths)

    def assert_no_whole_index_blob_or_mode_listing(self, calls):
        for args, _ in calls:
            if args[0] == "ls-files":
                if "-v" in args:
                    # the flag read: tags and paths only
                    self.assertEqual(
                        {"-v"}, {a for a in args[1:] if a.startswith("-")} - {"-z"}, args
                    )
                    self.assertFalse(self.OPTIONS_THAT_READ_MORE & set(args), args)
                else:
                    self.assertIn("--others", args, args)
            if args[0] == "ls-tree":
                self.assertNotIn("-r", args, args)
            self.assertNotIn("--stage", args)
            self.assertNotIn("-s", args)
            self.assertNotIn("--debug", args)

    def flagged_sandbox(self):
        sb = self.make_sandbox(files=self.many_files())
        sb.flag("src/file03.txt", "assume-unchanged")
        sb.flag("src/file11.txt", "skip-worktree")
        sb.flag("src/file19.txt", "skip-worktree")
        sb.flag("src/file25.txt", "assume-unchanged")
        os.remove(sb.path("src/file25.txt"))  # flagged, nothing at it
        return sb

    def test_ac5_the_hashed_paths_are_exactly_the_present_flagged_paths(self):
        sb = self.flagged_sandbox()
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(0, code, out)
        self.assertEqual(
            ["src/file03.txt", "src/file11.txt", "src/file19.txt"],
            self.hashed_paths(calls),
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_a_refusing_snapshot_hashes_the_same_paths(self):
        sb = self.flagged_sandbox()
        sb.write("src/file11.txt", "mine\n")
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(1, code, out)
        self.assertEqual(
            [{"path": "src/file11.txt", "reason": REASON}], out["refusals"]
        )
        self.assertEqual(
            ["src/file03.txt", "src/file11.txt", "src/file19.txt"],
            self.hashed_paths(calls),
        )
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_nothing_is_hashed_when_no_path_is_flagged(self):
        sb = self.make_sandbox(files=self.many_files())
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(0, code, out)
        self.assertEqual([], [a for a, _ in calls if a[0] == "hash-object"])
        self.assert_no_whole_index_blob_or_mode_listing(calls)

    def test_ac5_nothing_is_hashed_when_every_flagged_path_is_absent(self):
        sb = self.make_sandbox(files=self.many_files())
        sb.flag("src/file03.txt", "skip-worktree")
        os.remove(sb.path("src/file03.txt"))
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(0, code, out)
        self.assertEqual([], [a for a, _ in calls if a[0] == "hash-object"])

    def test_ac5_the_flag_is_read_once(self):
        sb = self.flagged_sandbox()
        sb.write("src/file11.txt", "mine\n")
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(1, code, out)
        self.assertEqual(
            1, len([a for a, _ in calls if a[0] == "ls-files" and "-v" in a])
        )

    def test_ac5_the_pinned_entries_are_read_for_the_present_flagged_paths_only(self):
        sb = self.flagged_sandbox()
        code, calls, out = self.run_snapshot(sb)
        self.assertEqual(0, code, out)
        named = set()
        for args, _ in calls:
            if args[0] == "ls-tree" and "--" in args and "--name-only" not in args:
                named.update(args[args.index("--") + 1:])
        self.assertEqual({"src/file03.txt", "src/file11.txt", "src/file19.txt"}, named)


# ---------------------------------------------------------------- AC-6 ----


class TestNothingChangesOnRefusal(FlaggedCase):
    """AC-6 (FR5, TS-15, TS-26): after every refusal above the worktree files,
    the index file bytes, every ref and every index flag are unchanged; the
    module docstring defines the reason token."""

    def assert_refusal_changes_nothing(self, sb, *paths):
        sb.stale_stat_info()
        flags_before = sb.flags()
        refs_before = sb.git("for-each-ref") + sb.git("rev-parse", "HEAD")
        before = capture_state(sb)
        result = sb.snapshot()
        self.assertRefused(result, *paths)
        self.assertEqual(before, capture_state(sb))
        self.assertEqual(flags_before, sb.flags())
        self.assertEqual(refs_before, sb.git("for-each-ref") + sb.git("rev-parse", "HEAD"))

    def test_ac6_content_refusal_changes_nothing(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                self.hide_edit(
                    sb, bit, "src/app.py",
                    lambda: sb.write("src/app.py", "print('mine')\n"),
                )
                self.assert_refusal_changes_nothing(sb, "src/app.py")

    def test_ac6_mode_refusal_changes_nothing(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()
                self.hide_edit(
                    sb, bit, "src/app.py", lambda: os.chmod(sb.path("src/app.py"), 0o755)
                )
                self.assert_refusal_changes_nothing(sb, "src/app.py")

    def test_ac6_file_type_refusal_changes_nothing(self):
        for bit in BITS:
            with self.subTest(bit=bit):
                sb = self.make_sandbox()

                def edit():
                    os.remove(sb.path("src/lib.py"))
                    os.symlink("app.py", sb.path("src/lib.py"))

                self.hide_edit(sb, bit, "src/lib.py", edit)
                self.assert_refusal_changes_nothing(sb, "src/lib.py")

    def test_ac6_a_refusal_next_to_a_passing_flagged_path_changes_nothing(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        os.remove(sb.path("src/app.py"))
        self.hide_edit(
            sb, "skip-worktree", "src/lib.py",
            lambda: sb.write("src/lib.py", "print('mine')\n"),
        )
        self.assert_refusal_changes_nothing(sb, "src/lib.py")

    def test_ac6_the_module_docstring_defines_the_reason_token(self):
        doc = load_script_module().__doc__
        self.assertIn(f"`{REASON}`", doc, f"{REASON} is not defined in the docstring")


if __name__ == "__main__":
    unittest.main()
