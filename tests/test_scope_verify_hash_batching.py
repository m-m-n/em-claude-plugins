"""Tests for task0009 of worker-scope-verify-script: the batched blob-id
computation of `em-workflow/scripts/scope-verify.py compare` (review round 1
rework; FR2, NFR2).

`compare` splits the observation of its candidate paths into an inspection
pass and a hashing pass: regular files go to `git hash-object` in chunks of at
most `HASH_CHUNK_SIZE` paths, one git process per chunk, and a symlink's blob
id is computed in the script from git's blob format, with the hash function of
the repository's object format. Every change-set entry stays what hashing each
path with its own git process gives.

The git processes are observed by recording `subprocess.run` while the script
runs in-process (the script starts every git command through it). Each test
builds its own temporary git repository through `test_scope_verify.Repo` and
never touches the real repository; nothing is loaded when this module is
imported.

Acceptance criteria (tasks/task0009.md) map to the test classes:

  AC-1  TestHashProcessCount
  AC-2  TestBatchedEntriesEqualOneByOne
  AC-3  TestSymlinkBlobIds
  AC-4  TestOnlyCandidatePathsAreHashed
  AC-5  TestRunsLeaveTheRepositoryUnchanged
"""

import contextlib
import io
import json
import math
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_scope_verify as base  # noqa: E402

# The longest path Linux accepts; a chunk of this many such paths must stay well
# below the argument limit.
LONGEST_PATH = 4096


def git_subcommand(argv):
    """The git subcommand and its arguments of one recorded argv: the leading
    `git` and the `-C dir` / `-c key=value` pairs are skipped."""
    rest = list(argv[1:])
    while len(rest) >= 2 and rest[0] in ("-C", "-c"):
        del rest[:2]
    return rest


def run_compare_in_process(repo, snap, written, chunk_size=None, fixes=None):
    """Run `compare` in-process and return (exit code, recorded git
    invocations, parsed stdout). Every invocation is the git subcommand with its
    arguments, recorded at the `subprocess.run` level, so it counts the git
    processes the script starts. `chunk_size` sets the module-level chunk
    setting for the run (`create=True`: a script without the setting runs
    unbatched, and the process-count assertions fail instead of the patch)."""
    artifacts = {
        "snapshot_digest": snap["snapshot_digest"],
        "written_artifacts": written,
    }
    if fixes is not None:
        artifacts["other_feature_doc_fixes"] = fixes
    document = repo.doc("written.json", artifacts)
    module = base.load_script_module()
    real_run = subprocess.run
    calls = []

    def recording(cmd, *args, **kwargs):
        if cmd and cmd[0] == "git":
            calls.append(git_subcommand(cmd))
        return real_run(cmd, *args, **kwargs)

    stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(subprocess, "run", recording))
        stack.enter_context(mock.patch.dict(os.environ, base.git_env(), clear=True))
        stack.enter_context(mock.patch.object(sys, "stdout", stdout))
        stack.enter_context(mock.patch.object(sys, "stderr", stderr))
        if chunk_size is not None:
            stack.enter_context(
                mock.patch.object(module, "HASH_CHUNK_SIZE", chunk_size, create=True)
            )
        code = module.main(
            [
                "compare",
                "--snapshot", os.path.join(repo.out, "snapshot.json"),
                "--written-artifacts", document,
            ]
        )
    stderr.flush()
    stdout.flush()
    if code not in (0, 1):
        raise AssertionError(
            f"compare exited {code}: {stderr.buffer.getvalue()!r}"
        )
    return code, calls, json.loads(stdout.buffer.getvalue())


def content_hash_calls(calls):
    """The recorded `git hash-object` invocations (the content-hashing git
    processes)."""
    return [args for args in calls if args and args[0] == "hash-object"]


def hashed_paths(calls):
    """Every path a `git hash-object` invocation received after the end-of-
    options separator."""
    paths = []
    for args in content_hash_calls(calls):
        if "--" in args:
            paths.extend(args[args.index("--") + 1:])
    return paths


def reference_entry(repo, path):
    """The (blob_id, mode, file_type) of one path as hashing it with its own
    git process gives: `hash-object --no-filters -- path` for a regular file,
    `hash-object --no-filters --stdin` over the link text for a symlink."""
    full = repo.path(path)
    if os.path.islink(full):
        text = os.readlink(os.fsencode(full))
        blob = repo.git("hash-object", "--no-filters", "--stdin", stdin=text).strip()
        return blob, "120000", "symlink"
    if os.path.isfile(full):
        blob = repo.git("hash-object", "--no-filters", "--", path).strip()
        mode = "100755" if os.stat(full).st_mode & 0o100 else "100644"
        return blob, mode, "file"
    return None, None, "absent"


class BatchCase(base.ScopeCase):
    def make_files(self, count, prefix="src/f"):
        return {f"{prefix}{i:02d}.txt": f"original {i}\n" for i in range(count)}

    def change_all(self, repo, names):
        for number, name in enumerate(names):
            repo.write(name, f"changed {number}\n")

    def assertEntriesEqualReference(self, repo, change_set, kinds):
        """Every change-set entry equals the entry the one-process-per-path
        reference gives, for exactly the expected paths and kinds."""
        self.assertEqual(sorted(kinds), [entry["path"] for entry in change_set])
        for entry in change_set:
            blob, mode, file_type = reference_entry(repo, entry["path"])
            self.assertEqual(
                {
                    "path": entry["path"],
                    "kind": kinds[entry["path"]],
                    "blob_id": blob,
                    "mode": mode,
                    "file_type": file_type,
                },
                entry,
            )


# ---------------------------------------------------------------- AC-1 ----


class TestHashProcessCount(BatchCase):
    def run_changed(self, count, chunk_size=None):
        files = self.make_files(count)
        repo = self.make_repo(files=files, symlinks={})
        names = sorted(files)
        snap = repo.dispatch([base.T(name) for name in names], [])
        self.change_all(repo, names)
        code, calls, out = run_compare_in_process(
            repo, snap, names, chunk_size=chunk_size
        )
        self.assertEqual(0, code, out)
        self.assertEqual(names, [entry["path"] for entry in out["change_set"]])
        return names, calls

    def test_ac1_processes_follow_the_chunk_count_not_the_path_count(self):
        names, calls = self.run_changed(7, chunk_size=3)
        hashing = content_hash_calls(calls)
        self.assertEqual(math.ceil(7 / 3), len(hashing), hashing)

    def test_ac1_every_chunk_holds_at_most_the_chunk_size(self):
        names, calls = self.run_changed(7, chunk_size=3)
        for args in content_hash_calls(calls):
            self.assertLessEqual(len(args[args.index("--") + 1:]), 3, args)
        self.assertEqual(names, sorted(hashed_paths(calls)))

    def test_ac1_chunks_that_divide_evenly_start_no_extra_process(self):
        names, calls = self.run_changed(6, chunk_size=3)
        self.assertEqual(2, len(content_hash_calls(calls)))

    def test_ac1_paths_within_one_chunk_share_one_process(self):
        names, calls = self.run_changed(5)
        self.assertEqual(1, len(content_hash_calls(calls)), content_hash_calls(calls))

    def test_ac1_default_chunk_size_keeps_the_command_line_well_below_the_limit(self):
        try:
            limit = os.sysconf("SC_ARG_MAX")
        except (AttributeError, ValueError, OSError):
            self.skipTest("this platform reports no argument limit")
        size = base.load_script_module().HASH_CHUNK_SIZE
        self.assertIsInstance(size, int)
        self.assertGreaterEqual(size, 1)
        self.assertLessEqual(size * LONGEST_PATH * 4, limit)


# ---------------------------------------------------------------- AC-2 ----


class TestBatchedEntriesEqualOneByOne(BatchCase):
    def mixed_repo(self):
        """Regular files, an executable file and symlinks, each changed in
        its own way; returns (repo, snap, written, expected kinds)."""
        files = {
            "src/a.txt": "a\n",
            "src/b.txt": "b\n",
            "src/c.txt": "c\n",
            "src/d.txt": "d\n",
            "src/run.sh": "#!/bin/sh\n",
            "src/gone.txt": "gone\n",
            "src/to-link.txt": "becomes a link\n",
        }
        repo = self.make_repo(
            files=files,
            symlinks={"src/ln1": "a.txt", "src/ln2": "b.txt", "src/to-file": "c.txt"},
            executables=["src/run.sh"],
        )
        # A symlink cannot be a target (the containment check refuses it), so
        # the changed links are judged as violations; the change set lists
        # them all the same.
        targets = [
            base.T(path)
            for path in (
                "src/a.txt", "src/run.sh", "src/gone.txt", "src/to-link.txt",
                "src/b.txt",
            )
        ]
        snap = repo.dispatch(targets, ["src/new"])
        repo.write("src/a.txt", "a changed\n")                      # content
        repo.chmod("src/run.sh", 0o644)                             # mode only
        repo.chmod("src/b.txt", 0o755)                              # mode only
        repo.remove("src/gone.txt")                                 # deleted
        repo.remove("src/to-link.txt")                              # file -> symlink
        repo.symlink("src/to-link.txt", "d.txt")
        repo.remove("src/ln1")                                      # new link target
        repo.symlink("src/ln1", "d.txt")
        repo.remove("src/ln2")                                      # symlink -> file
        repo.write("src/ln2", "now a file\n")
        repo.remove("src/to-file")                                  # symlink -> file
        repo.write("src/to-file", "plain\n")
        repo.write("src/new/created.txt", "created\n")              # created
        repo.write("src/new/tool.sh", "#!/bin/sh\n")                # created, executable
        repo.chmod("src/new/tool.sh", 0o755)
        repo.symlink("src/new/link", "../a.txt")                    # created symlink
        kinds = {
            "src/a.txt": "modified",
            "src/run.sh": "modified",
            "src/b.txt": "modified",
            "src/gone.txt": "deleted",
            "src/to-link.txt": "modified",
            "src/ln1": "modified",
            "src/ln2": "modified",
            "src/to-file": "modified",
            "src/new/created.txt": "created",
            "src/new/tool.sh": "created",
            "src/new/link": "created",
        }
        return repo, snap, sorted(kinds), kinds

    def test_ac2_entries_equal_one_by_one_hashing_across_chunk_boundaries(self):
        repo, snap, written, kinds = self.mixed_repo()
        code, calls, out = run_compare_in_process(repo, snap, written, chunk_size=2)
        self.assertEntriesEqualReference(repo, out["change_set"], kinds)
        self.assertGreater(len(content_hash_calls(calls)), 1)
        self.assertLessEqual(
            len(content_hash_calls(calls)), math.ceil(len(hashed_paths(calls)) / 2)
        )

    def test_ac2_entries_equal_one_by_one_hashing_with_the_default_chunk(self):
        repo, snap, written, kinds = self.mixed_repo()
        result = repo.compare(snap, written)
        self.assertIn(result.code, (0, 1), (result.out, result.err))
        self.assertEntriesEqualReference(repo, result.out["change_set"], kinds)

    def test_ac2_executable_regular_file_keeps_its_mode_and_blob_id(self):
        repo, snap, written, kinds = self.mixed_repo()
        code, calls, out = run_compare_in_process(repo, snap, written, chunk_size=2)
        entries = {entry["path"]: entry for entry in out["change_set"]}
        blob, _, _ = reference_entry(repo, "src/new/tool.sh")
        self.assertEqual(
            {"path": "src/new/tool.sh", "kind": "created", "blob_id": blob,
             "mode": "100755", "file_type": "file"},
            entries["src/new/tool.sh"],
        )

    def test_ac2_entries_are_ascending_by_path_whatever_the_chunking(self):
        repo, snap, written, kinds = self.mixed_repo()
        code, calls, out = run_compare_in_process(repo, snap, written, chunk_size=1)
        paths = [entry["path"] for entry in out["change_set"]]
        self.assertEqual(sorted(kinds), paths)
        self.assertEqual(len(hashed_paths(calls)), len(content_hash_calls(calls)))


# ---------------------------------------------------------------- AC-3 ----


def sha256_supported():
    """True when the installed git can create a SHA-256 repository."""
    import tempfile

    with tempfile.TemporaryDirectory(prefix="scope-verify-sha256-probe-") as tmp:
        proc = subprocess.run(
            ["git", "init", "-q", "--object-format=sha256", tmp],
            capture_output=True,
            env=base.git_env(),
        )
    return proc.returncode == 0


class Sha256Repo(base.Repo):
    """The shared test repository, created with the SHA-256 object format."""

    def git(self, *args, **kwargs):
        if args[:1] == ("init",):
            args = (*args, "--object-format=sha256")
        return super().git(*args, **kwargs)


class SymlinkCase(BatchCase):
    LINK_FILES = {"src/a.txt": "a\n", "src/b.txt": "b\n"}
    LINKS = {"src/ln-a": "a.txt", "src/ln-b": "b.txt"}

    def changed_links(self, repo):
        """Dispatch, then change only symlinks: one retargeted, one new with a
        text holding a non-ASCII name and a newline; returns (snap, written)."""
        paths = ["src/ln-a", "src/new/ln-c", "src/new/ln-d"]
        snap = repo.dispatch([], ["src/new"])
        repo.remove("src/ln-a")
        repo.symlink("src/ln-a", "b.txt")
        repo.symlink("src/new/ln-c", "../\u30bf\u30fc\u30b2\u30c3\u30c8")
        repo.symlink("src/new/ln-d", "line one\nline two")
        return snap, paths

    def assertLinkBlobsWithoutAHashProcess(self, repo, hex_length):
        snap, paths = self.changed_links(repo)
        code, calls, out = run_compare_in_process(repo, snap, paths)
        self.assertEqual(
            [], content_hash_calls(calls),
            "a symlink-only change set needs no content-hashing process",
        )
        formats = [
            args for args in calls
            if any(arg.startswith("--show-object-format") for arg in args)
        ]
        self.assertLessEqual(len(formats), 1, formats)
        entries = {entry["path"]: entry for entry in out["change_set"]}
        self.assertEqual(sorted(paths), sorted(entries))
        for path in paths:
            text = os.readlink(os.fsencode(repo.path(path)))
            expected = repo.git("hash-object", "--stdin", stdin=text).strip()
            self.assertEqual(hex_length, len(expected))
            self.assertEqual(
                {"path": path, "kind": entries[path]["kind"], "blob_id": expected,
                 "mode": "120000", "file_type": "symlink"},
                entries[path],
            )


class TestSymlinkBlobIds(SymlinkCase):
    def test_ac3_sha1_symlink_blob_ids_need_no_hashing_process(self):
        repo = self.make_repo(symlinks=self.LINKS, files=self.LINK_FILES)
        self.assertLinkBlobsWithoutAHashProcess(repo, 40)

    def test_ac3_symlinks_do_not_ride_in_a_regular_file_chunk(self):
        repo = self.make_repo(symlinks=self.LINKS, files=self.LINK_FILES)
        snap = repo.dispatch([base.T("src/a.txt")], [])
        repo.write("src/a.txt", "a changed\n")
        repo.remove("src/ln-a")
        repo.symlink("src/ln-a", "b.txt")
        code, calls, out = run_compare_in_process(
            repo, snap, ["src/a.txt", "src/ln-a"], chunk_size=4
        )
        self.assertEqual(["src/a.txt", "src/ln-a"], [e["path"] for e in out["change_set"]])
        self.assertEqual(["src/a.txt"], hashed_paths(calls))
        for args in content_hash_calls(calls):
            self.assertNotIn("--stdin", args)

    def test_ac3_sha256_symlink_blob_ids_need_no_hashing_process(self):
        if not sha256_supported():
            self.skipTest(
                "the installed git cannot create a SHA-256 repository "
                "(git init --object-format=sha256 fails)"
            )
        repo = Sha256Repo(files=self.LINK_FILES, symlinks=self.LINKS)
        self.addCleanup(repo.close)
        self.assertLinkBlobsWithoutAHashProcess(repo, 64)


# ---------------------------------------------------------------- AC-4 ----


class TestOnlyCandidatePathsAreHashed(BatchCase):
    ODD_NAMES = [
        "src/-dash.txt",
        "src/--stdin",
        "src/--no-filters",
        "src/with space.txt",
        'src/quote"d.txt',
        "src/it's.txt",
        "-leading.txt",
    ]

    def test_ac4_untouched_files_are_never_hashed(self):
        files = {**self.make_files(30), "src/changed.txt": "x\n"}
        repo = self.make_repo(files=files, symlinks={})
        snap = repo.dispatch([base.T("src/changed.txt")], [])
        repo.write("src/changed.txt", "y\n")
        code, calls, out = run_compare_in_process(
            repo, snap, ["src/changed.txt"], chunk_size=2
        )
        self.assertEqual(0, code, out["violations"])
        self.assertEqual(["src/changed.txt"], hashed_paths(calls))

    def test_ac4_odd_names_are_hashed_as_paths_in_every_chunk_position(self):
        files = {**self.make_files(10), **{name: "old\n" for name in self.ODD_NAMES}}
        repo = self.make_repo(files=files, symlinks={})
        snap = repo.dispatch([base.T(name) for name in self.ODD_NAMES], [])
        for number, name in enumerate(self.ODD_NAMES):
            repo.write(name, f"new {number}\n")
        code, calls, out = run_compare_in_process(
            repo, snap, list(self.ODD_NAMES), chunk_size=2
        )
        self.assertEqual(0, code, out["violations"])
        self.assertEqual(sorted(self.ODD_NAMES), sorted(hashed_paths(calls)))
        self.assertEqual(
            math.ceil(len(self.ODD_NAMES) / 2), len(content_hash_calls(calls))
        )
        for args in content_hash_calls(calls):
            self.assertIn("--", args)
            self.assertNotIn("--stdin", args[:args.index("--")])
        self.assertEntriesEqualReference(
            repo, out["change_set"], {name: "modified" for name in self.ODD_NAMES}
        )


# ---------------------------------------------------------------- AC-5 ----


class TestRunsLeaveTheRepositoryUnchanged(BatchCase):
    def test_ac5_batched_compare_changes_no_file_index_or_ref(self):
        files = {**self.make_files(6), "src/run.sh": "#!/bin/sh\n"}
        repo = self.make_repo(
            files=files, symlinks={"src/ln": "f00.txt"}, executables=["src/run.sh"]
        )
        names = sorted(files)
        snap = repo.dispatch([base.T(n) for n in names], ["src/new"])
        self.change_all(repo, names)
        repo.remove("src/ln")
        repo.symlink("src/ln", "f01.txt")
        repo.write("src/new/created.txt", "created\n")
        written = names + ["src/ln", "src/new/created.txt"]
        before = base.capture_state(repo)
        code, calls, out = run_compare_in_process(repo, snap, written, chunk_size=2)
        self.assertGreater(len(content_hash_calls(calls)), 1)
        self.assertEqual(before, base.capture_state(repo))

    def test_ac5_default_compare_changes_no_file_index_or_ref(self):
        files = {**self.make_files(4)}
        repo = self.make_repo(files=files, symlinks={"src/ln": "f00.txt"})
        names = sorted(files)
        snap = repo.dispatch([base.T(n) for n in names], [])
        self.change_all(repo, names)
        repo.remove("src/ln")
        repo.symlink("src/ln", "f01.txt")
        before = base.capture_state(repo)
        result = repo.compare(snap, names + ["src/ln"])
        self.assertIn(result.code, (0, 1), (result.out, result.err))
        self.assertEqual(before, base.capture_state(repo))


if __name__ == "__main__":
    unittest.main()
