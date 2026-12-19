"""Tests for task0018 of worker-scope-verify-script: the size of the `snapshot`
member that `em-workflow/scripts/scope-verify.py snapshot` prints, and the
judgments of `compare` over the encoding that produces it.

The orchestrator transcribes the `snapshot` member into the snapshot document,
so its serialized size has to follow the size of the extend_only sources it
records (not the number of key paths times their depth), and each index-flagged
path has to occur once (not once in the flag set and again in the absent set).
The judgments of `compare` do not change with the encoding; the cases here run
them over generated inputs.

Every case builds its own temporary git repository (fixed author and committer
identity through the environment, the user's git configuration switched off),
generates its inputs in the test (no fixture file) and runs the script as a
child process with bytecode writing off, so nothing under `em-workflow/
scripts/` gains a `__pycache__`. The module loads nothing when it is imported.

Acceptance criteria (tasks/task0018.md) map to the test classes:

  AC-1  TestTokensSnapshotSize
  AC-2  TestFlaggedPathsRecordedOnce
  AC-3  TestTokensJudgmentsOverGeneratedInput
  AC-4  TestFlaggedJudgments
  AC-5  TestPreviousShapeIsRefused, TestModuleDocstring
  AC-6  TestNoMutation

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import ast
import collections
import hashlib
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

TOKENS_PATH = "design-system/tokens.yaml"
FLAG_REASON = "index-flag-changed"

Result = collections.namedtuple("Result", "code out raw err")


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


def normalized(value):
    """Rule R1's normalization of a value: sorted keys, compact separators,
    non-ASCII unescaped."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def normalized_digest(value):
    return "sha256:" + hashlib.sha256(normalized(value).encode("utf-8")).hexdigest()


def serialized_size(value):
    return len(normalized(value).encode("utf-8"))


def generated_tokens(groups=10, categories=10, scales=5, tokens=4):
    """A tokens.yaml of groups x categories x scales x tokens string tokens,
    each nested four levels deep (the defaults make 2,000 tokens)."""
    lines = []
    number = 0
    for g in range(groups):
        lines.append(f"group{g:02d}:")
        for c in range(categories):
            lines.append(f"  category{c:02d}:")
            for s in range(scales):
                lines.append(f"    scale{s}:")
                for t in range(tokens):
                    number += 1
                    lines.append(f'      token{t}: "#{number % 0x1000000:06x}"')
    return "\n".join(lines) + "\n"


def generated_deep_tokens(depth=40, leaves=100):
    """One chain of `depth` nested maps with `leaves` integer tokens at the
    bottom."""
    lines = []
    for level in range(depth):
        lines.append("  " * level + f"level{level:02d}:")
    for leaf in range(leaves):
        lines.append("  " * depth + f"leaf{leaf:03d}: {leaf}")
    return "\n".join(lines) + "\n"


def capture_state(repo):
    """The working-tree listing with content, the index file bytes, HEAD and
    every ref."""
    tree = {}
    for dirpath, dirnames, filenames in os.walk(repo.root):
        if os.path.relpath(dirpath, repo.root) == ".":
            dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in sorted(dirnames + filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, repo.root)
            st = os.lstat(full)
            if stat.S_ISDIR(st.st_mode):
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


class Repo:
    """A temporary git repository (`root`) with one base commit, plus a sibling
    directory (`out`) for the JSON documents."""

    def __init__(self, files):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-size-")
        base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(base, "repo")
        self.out = os.path.join(base, "out")
        os.mkdir(self.root)
        os.mkdir(self.out)
        self.git("init", "-q", "-b", "main")
        for rel, text in files.items():
            self.write(rel, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def close(self):
        self._tmp.cleanup()

    def git(self, *args):
        proc = subprocess.run(
            ["git", "-C", self.root, *args], capture_output=True, env=git_env()
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {args} failed: {proc.stderr!r}")
        return proc.stdout.decode("utf-8")

    def path(self, rel):
        return os.path.join(self.root, rel)

    def write(self, rel, text):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(text.encode("utf-8"))

    def flag(self, rel, bit, on=True):
        self.git("update-index", ("--" if on else "--no-") + bit, rel)

    def hide(self, rel):
        """Flag `rel` skip-worktree and remove it from the working tree, as a
        sparse checkout leaves a tracked path."""
        self.flag(rel, "skip-worktree")
        os.remove(self.path(rel))

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def snapshot(self, targets=None, roots=None):
        policy = self.doc(
            "policy.json",
            {
                "targets": [] if targets is None else targets,
                "allowed_write_roots": [] if roots is None else roots,
            },
        )
        return run_script(
            "snapshot", "--worktree", self.root, "--write-policy", policy,
            cwd=self.out,
        )

    def dispatch(self, targets=None, roots=None):
        """A passing snapshot, written as the snapshot document S; returns the
        stdout object."""
        result = self.snapshot(targets, roots)
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        self.write_snapshot_document(result.out)
        return result.out

    def write_snapshot_document(self, document):
        with open(os.path.join(self.out, "snapshot.json"), "w", encoding="utf-8") as handle:
            json.dump(document, handle)

    def compare(self, snap, written=()):
        document = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": list(written)},
        )
        return run_script(
            "compare",
            "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", document,
            cwd=self.out,
        )


EXTEND_ONLY_TOKENS = [{"path": TOKENS_PATH, "action": "extend_only"}]


class RepoCase(unittest.TestCase):
    def make_repo(self, files):
        repo = Repo(files)
        self.addCleanup(repo.close)
        return repo

    def assertAccepted(self, result):
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertTrue(result.out["ok"], result.out)
        self.assertEqual([], result.out["violations"])

    def assertViolation(self, result, path, reason, removal):
        self.assertEqual(1, result.code, (result.out, result.err))
        found = {v["path"]: v for v in result.out["violations"]}
        self.assertIn(path, found, f"no violation for {path!r}: {result.out}")
        self.assertEqual(
            {"path": path, "reason": reason, "removal": removal}, found[path]
        )


# ---------------------------------------------------------------- AC-1 ----


class TestTokensSnapshotSize(RepoCase):
    """AC-1 (NFR2, TS-31): the serialized `snapshot` member follows the size of
    the tokens.yaml it records."""

    def test_ac1_snapshot_of_2000_tokens_four_levels_deep_is_at_most_twice_the_file(self):
        text = generated_tokens()
        self.assertEqual(2000, text.count("token"))
        repo = self.make_repo({"README.md": "readme\n", TOKENS_PATH: text})
        snap = repo.dispatch(EXTEND_ONLY_TOKENS)
        size = serialized_size(snap["snapshot"])
        limit = 2 * len(text.encode("utf-8"))
        self.assertLessEqual(
            size, limit, f"snapshot member {size} bytes, tokens.yaml {limit // 2} bytes"
        )

    def test_ac1_baseline_does_not_repeat_a_key_once_per_level_of_depth(self):
        text = generated_deep_tokens()
        repo = self.make_repo({"README.md": "readme\n", TOKENS_PATH: text})
        snap = repo.dispatch(EXTEND_ONLY_TOKENS)
        baseline = snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]
        self.assertEqual("present", baseline["state"])
        size = serialized_size(baseline)
        limit = 2 * len(text.encode("utf-8"))
        self.assertLessEqual(
            size, limit, f"baseline {size} bytes, tokens.yaml {limit // 2} bytes"
        )


# ---------------------------------------------------------------- AC-2 ----

SPARSE_FILES = {
    "README.md": "readme\n",
    "src/app.py": "print(1)\n",
    "sparse/a/one.txt": "one\n",
    "sparse/a/two.txt": "two\n",
    "sparse/b/three.txt": "three\n",
}
HIDDEN = ("sparse/a/one.txt", "sparse/a/two.txt", "sparse/b/three.txt")


class TestFlaggedPathsRecordedOnce(RepoCase):
    """AC-2 (TS-31): in a repository with skip-worktree paths absent from the
    working tree, each flagged path occurs once in the `snapshot` member."""

    def sparse_repo(self):
        repo = self.make_repo(SPARSE_FILES)
        for rel in HIDDEN:
            repo.hide(rel)
        self.assertEqual("", repo.git("status", "--porcelain"))
        return repo

    def test_ac2_each_skip_worktree_path_absent_from_the_working_tree_occurs_once(self):
        repo = self.sparse_repo()
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])
        text = normalized(snap["snapshot"])
        for rel in HIDDEN:
            with self.subTest(path=rel):
                self.assertEqual(1, text.count(json.dumps(rel)), text)

    def test_ac2_a_flagged_path_that_is_present_occurs_once_too(self):
        repo = self.sparse_repo()
        repo.flag("src/app.py", "assume-unchanged")
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])
        text = normalized(snap["snapshot"])
        for rel in (*HIDDEN, "src/app.py"):
            with self.subTest(path=rel):
                self.assertEqual(1, text.count(json.dumps(rel)), text)


# ---------------------------------------------------------------- AC-3 ----


class TestTokensJudgmentsOverGeneratedInput(RepoCase):
    """AC-3 (NFR1, TS-9, TS-20, TS-31): the `compare` result for tokens.yaml is
    what it was before the encoding changed."""

    SMALL = generated_tokens(groups=3, categories=3, scales=3, tokens=4)

    def judge(self, original, new):
        repo = self.make_repo({"README.md": "readme\n", TOKENS_PATH: original})
        snap = repo.dispatch(EXTEND_ONLY_TOKENS)
        repo.write(TOKENS_PATH, new)
        return repo.compare(snap, [TOKENS_PATH])

    def assertTokensViolation(self, original, new, reason):
        self.assertViolation(self.judge(original, new), TOKENS_PATH, reason, "tracked")

    def test_ac3_added_keys_at_every_depth_are_accepted(self):
        additions = {
            "top-level group": self.SMALL + "group99:\n  category00:\n    scale0:\n      token0: x\n",
            "token in a scale": self.SMALL.replace(
                "      token3: ", "      token9: new\n      token3: ", 1
            ),
            "scale in a category": self.SMALL.replace(
                "  category01:\n", "  category01:\n    scale9:\n      token0: new\n", 1
            ),
        }
        for label, new in additions.items():
            with self.subTest(label):
                self.assertAccepted(self.judge(self.SMALL, new))

    def test_ac3_reordered_keys_are_accepted(self):
        groups = self.SMALL.split("group")[1:]
        reordered = "".join("group" + part for part in reversed(groups))
        self.assertNotEqual(self.SMALL, reordered)
        self.assertAccepted(self.judge(self.SMALL, reordered))

    def test_ac3_a_removed_token_is_a_violation(self):
        first = next(line for line in self.SMALL.splitlines(True) if "token2" in line)
        self.assertTokensViolation(
            self.SMALL, self.SMALL.replace(first, "", 1), "extend-only-key-removed"
        )

    def test_ac3_a_removed_scale_is_a_violation(self):
        lines = self.SMALL.splitlines(True)
        start = next(i for i, line in enumerate(lines) if line.startswith("    scale1:"))
        end = start + 1 + 4
        new = "".join(lines[:start] + lines[end:])
        self.assertTokensViolation(self.SMALL, new, "extend-only-key-removed")

    def test_ac3_a_changed_value_is_a_violation(self):
        line = next(line for line in self.SMALL.splitlines(True) if "token1" in line)
        self.assertTokensViolation(
            self.SMALL,
            self.SMALL.replace(line, "      token1: \"#000000\"\n", 1),
            "extend-only-value-changed",
        )

    def test_ac3_a_map_replaced_by_a_scalar_is_a_violation(self):
        lines = self.SMALL.splitlines(True)
        start = next(i for i, line in enumerate(lines) if line.startswith("    scale1:"))
        new = "".join(lines[:start] + ["    scale1: flat\n"] + lines[start + 5:])
        self.assertTokensViolation(self.SMALL, new, "extend-only-value-changed")

    def test_ac3_a_scalar_replaced_by_a_map_is_a_violation(self):
        line = next(line for line in self.SMALL.splitlines(True) if "token1" in line)
        self.assertTokensViolation(
            self.SMALL,
            self.SMALL.replace(line, "      token1:\n        inner: 1\n", 1),
            "extend-only-value-changed",
        )

    def test_ac3_the_full_2000_token_file_is_judged_the_same_way(self):
        text = generated_tokens()
        self.assertAccepted(self.judge(text, text + "extra: 1\n"))
        line = next(line for line in text.splitlines(True) if "token0" in line)
        self.assertTokensViolation(text, text.replace(line, "", 1), "extend-only-key-removed")

    # Keys whose text looks like another key's encoding stay separate keys.
    LOOKALIKES = (
        "1: int\n"
        "\"1\": str\n"
        "\"i:1\": prefixed-int\n"
        "\"s:1\": prefixed-str\n"
        "\"a.b\": dotted\n"
        "a:\n  b: nested\n"
        "\"\": empty\n"
        "true: bool\n"
        "\"true\": str-bool\n"
        "null: nothing\n"
        "\"null\": str-null\n"
        "1.5: float\n"
        "\"1.5\": str-float\n"
    )

    def test_ac3_keys_that_look_alike_are_separate_keys(self):
        self.assertAccepted(self.judge(self.LOOKALIKES, self.LOOKALIKES + "extra: 1\n"))
        for line in self.LOOKALIKES.splitlines(True):
            if line.startswith(" "):
                continue
            with self.subTest(removed=line.strip()):
                new = self.LOOKALIKES.replace(line, "", 1)
                if line.startswith("a:"):
                    new = self.LOOKALIKES.replace(line + "  b: nested\n", "", 1)
                self.assertTokensViolation(
                    self.LOOKALIKES, new, "extend-only-key-removed"
                )

    def test_ac3_the_first_failing_key_in_sorted_order_decides_the_reason(self):
        original = "1: x\na: y\nb: z\n"
        # integer keys sort before string keys; `1` is removed, `a` changed
        self.assertTokensViolation(
            original, "a: changed\nb: z\n", "extend-only-key-removed"
        )
        # `1` is changed, `a` is removed
        self.assertTokensViolation(
            original, "1: changed\nb: z\n", "extend-only-value-changed"
        )
        # a path sorts before its extensions: the parent is judged first
        nested = "a:\n  b: 1\n  c: 2\n"
        self.assertTokensViolation(nested, "a: scalar\n", "extend-only-value-changed")
        self.assertTokensViolation(
            nested, "a:\n  b: 9\n", "extend-only-value-changed"
        )

    def test_ac3_uncomparable_contents_are_judged_as_before(self):
        # (original, new): an uncomparable baseline makes any change a violation
        uncomparable_baselines = {
            "not a map": ("- a\n- b\n", "- a\n- b\n- c\n"),
            "alias": ("base: &b {x: 1}\nother: *b\n", "base: {x: 1}\nadded: 1\n"),
            "merge key": (
                "base: {x: 1}\nextra:\n  <<: {y: 1}\n",
                "base: {x: 1}\nadded: 1\n",
            ),
            "mapping as a key": ("? {a: 1}\n: v\n", "added: 1\n"),
        }
        for label, (original, new) in uncomparable_baselines.items():
            with self.subTest(label):
                self.assertTokensViolation(original, new, "extend-only-uncomparable")
        # uncomparable new content over a comparable baseline
        for label, new in {
            "not a map": "- a\n",
            "alias": "a: 1\nbase: &b {x: 1}\nother: *b\n",
            "merge key": "a: 1\nextra:\n  <<: {y: 1}\n",
        }.items():
            with self.subTest(f"new content: {label}"):
                self.assertTokensViolation("a: 1\n", new, "extend-only-uncomparable")


# ---------------------------------------------------------------- AC-4 ----


class TestFlaggedJudgments(RepoCase):
    """AC-4 (TS-19): the index-flag judgments of `compare` are what they were
    before the encoding changed, sparse-checkout absence included."""

    def hidden_snapshot(self):
        repo = self.make_repo(SPARSE_FILES)
        for rel in HIDDEN:
            repo.hide(rel)
        return repo, repo.dispatch([{"path": "README.md", "action": "replace_own"}])

    def test_ac4_flagged_paths_still_absent_are_no_change(self):
        repo, snap = self.hidden_snapshot()
        result = repo.compare(snap)
        self.assertAccepted(result)
        self.assertEqual([], result.out["change_set"])

    def test_ac4_a_flagged_absent_path_written_by_the_worker_is_a_violation(self):
        repo, snap = self.hidden_snapshot()
        repo.write("sparse/a/two.txt", "worker\n")
        result = repo.compare(snap, ["sparse/a/two.txt"])
        self.assertViolation(result, "sparse/a/two.txt", "not-a-target", "tracked")
        entry = {c["path"]: c for c in result.out["change_set"]}["sparse/a/two.txt"]
        self.assertEqual(("modified", "file"), (entry["kind"], entry["file_type"]))
        # the other two flagged paths are still absent: nothing is said of them
        self.assertEqual(["sparse/a/two.txt"], [v["path"] for v in result.out["violations"]])

    def test_ac4_clearing_the_flag_of_an_absent_path_is_deleted_and_a_flag_violation(self):
        repo, snap = self.hidden_snapshot()
        repo.flag("sparse/b/three.txt", "skip-worktree", on=False)
        result = repo.compare(snap)
        self.assertViolation(result, "sparse/b/three.txt", FLAG_REASON, "tracked")
        entry = {c["path"]: c for c in result.out["change_set"]}["sparse/b/three.txt"]
        self.assertEqual("deleted", entry["kind"])

    def test_ac4_a_flagged_present_path_changed_by_the_worker_is_a_violation(self):
        repo = self.make_repo(SPARSE_FILES)
        repo.flag("src/app.py", "assume-unchanged")
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])
        repo.write("src/app.py", "print('worker')\n")
        result = repo.compare(snap, ["src/app.py"])
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_setting_a_flag_during_the_window_is_a_flag_violation(self):
        repo = self.make_repo(SPARSE_FILES)
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])
        repo.flag("src/app.py", "skip-worktree")
        result = repo.compare(snap)
        self.assertViolation(result, "src/app.py", FLAG_REASON, "tracked")


# ---------------------------------------------------------------- AC-5 ----


SMALL_TOKENS = 'colors:\n  primary: "#ffffff"\nversion: 1\n'


def previous_shape_baseline():
    """The baseline of SMALL_TOKENS as the script recorded it before task0018:
    one entry per key path, each path the list of its levels."""
    colors = {"type": "string", "value": "colors"}
    return {
        "rule": "yaml_key_paths",
        "state": "present",
        "entries": [
            {"path": [colors], "map": True},
            {
                "path": [colors, {"type": "string", "value": "primary"}],
                "value": "#ffffff",
            },
            {"path": [{"type": "string", "value": "version"}], "value": 1},
        ],
    }


class TestPreviousShapeIsRefused(RepoCase):
    """AC-5 (TS-31): `compare` reads only the shape the script writes now; a
    snapshot document in the previous shape is an input error."""

    def assertExit2(self, result):
        self.assertEqual(2, result.code, (result.out, result.err))
        self.assertEqual(b"", result.raw)

    def rewritten(self, repo, snap, change):
        """The snapshot document with `change` applied to its `snapshot`
        member and the digest recomputed, so that only the shape differs."""
        body = json.loads(json.dumps(snap["snapshot"]))
        change(body)
        document = {"snapshot": body, "snapshot_digest": normalized_digest(body)}
        repo.write_snapshot_document(document)
        return document

    def tokens_repo(self):
        repo = self.make_repo({"README.md": "readme\n", TOKENS_PATH: SMALL_TOKENS})
        return repo, repo.dispatch(EXTEND_ONLY_TOKENS)

    def test_ac5_the_unchanged_document_is_read(self):
        repo, snap = self.tokens_repo()
        self.rewritten(repo, snap, lambda body: None)
        self.assertAccepted(repo.compare(snap))

    def test_ac5_a_baseline_with_per_path_entries_is_an_input_error(self):
        repo, snap = self.tokens_repo()

        def change(body):
            body["extend_only_baselines"][TOKENS_PATH] = previous_shape_baseline()

        document = self.rewritten(repo, snap, change)
        self.assertExit2(repo.compare(document))

    def test_ac5_flagged_paths_in_the_flag_set_and_the_absent_set_are_an_input_error(self):
        repo = self.make_repo(SPARSE_FILES)
        repo.hide("sparse/a/one.txt")
        repo.flag("src/app.py", "assume-unchanged")
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])

        def change(body):
            body["index_flags"] = {
                "sparse/a/one.txt": ["skip-worktree"],
                "src/app.py": ["assume-unchanged"],
            }
            body["flagged_absent"] = ["sparse/a/one.txt"]

        document = self.rewritten(repo, snap, change)
        self.assertExit2(repo.compare(document))

    def test_ac5_the_absent_set_member_of_the_previous_shape_is_an_input_error(self):
        repo = self.make_repo(SPARSE_FILES)
        snap = repo.dispatch([{"path": "README.md", "action": "replace_own"}])

        def change(body):
            body["index_flags"] = {}
            body["flagged_absent"] = []

        document = self.rewritten(repo, snap, change)
        self.assertExit2(repo.compare(document))


class TestModuleDocstring(unittest.TestCase):
    """AC-5 (TS-31): the module docstring describes the new encoding and the
    size property."""

    @classmethod
    def docstring(cls):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        return " ".join((ast.get_docstring(tree) or "").split())

    def test_ac5_docstring_states_the_size_property(self):
        doc = self.docstring()
        self.assertIn("grows with the size of the extend_only sources", doc)
        self.assertIn("not with the number of key paths times their depth", doc)

    def test_ac5_docstring_describes_the_tokens_baseline_as_a_tree(self):
        doc = self.docstring()
        self.assertIn("`tree`", doc)
        self.assertNotIn("`entries`", doc)

    def test_ac5_docstring_describes_one_record_per_flagged_path(self):
        doc = self.docstring()
        self.assertIn("each flagged path once", doc)
        self.assertNotIn("`flagged_absent`", doc)

    def test_ac5_docstring_says_an_earlier_shape_is_an_input_error(self):
        self.assertIn("earlier shape is an input error", self.docstring())


# ---------------------------------------------------------------- AC-6 ----


class TestNoMutation(RepoCase):
    """AC-6 (FR5, TS-15): `snapshot` and `compare` leave the worktree files,
    the index file bytes and every ref unchanged over the generated inputs."""

    def check(self, repo, targets, change, written):
        before = capture_state(repo)
        snap = repo.dispatch(targets)
        self.assertEqual(before, capture_state(repo), "snapshot changed state")
        change(repo)
        mid = capture_state(repo)
        repo.compare(snap, written)
        self.assertEqual(mid, capture_state(repo), "compare changed state")

    def test_ac6_tokens_snapshot_and_compare_change_nothing(self):
        text = generated_tokens(groups=3, categories=3, scales=3, tokens=4)
        repo = self.make_repo({"README.md": "readme\n", TOKENS_PATH: text})
        self.check(
            repo,
            EXTEND_ONLY_TOKENS,
            lambda r: r.write(TOKENS_PATH, text + "extra: 1\n"),
            [TOKENS_PATH],
        )

    def test_ac6_flagged_snapshot_and_compare_change_nothing(self):
        repo = self.make_repo(SPARSE_FILES)
        for rel in HIDDEN:
            repo.hide(rel)
        repo.flag("src/app.py", "assume-unchanged")
        self.check(
            repo,
            [{"path": "README.md", "action": "replace_own"}],
            lambda r: r.write("sparse/a/one.txt", "worker\n"),
            ["sparse/a/one.txt"],
        )


if __name__ == "__main__":
    unittest.main()
