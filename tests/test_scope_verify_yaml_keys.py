"""Tests for task0007 of worker-scope-verify-script: the key-path identity of
the `design-system/tokens.yaml` `extend_only` comparison in `em-workflow/
scripts/scope-verify.py`.

A key path is the ordered list of its levels from the root; each level holds
the key's scalar type (string, integer, float, boolean or null) and its value.
Two key paths are equal only when they have the same number of levels and
every level is equal in type and value; joining levels into one string is not
used for identity.

Every case runs `snapshot` on a temporary git repository, rewrites
tokens.yaml as the worker would and runs `compare` with the file declared and
listed as an `extend_only` target. Each case also checks that `snapshot` and
`compare` leave the worktree files, the index file bytes and every ref
unchanged (AC-5). The module is self-contained: it loads nothing when it is
imported and runs the script as a child process with bytecode writing off, so
nothing under `em-workflow/scripts/` gains a `__pycache__`.

Acceptance criteria (tasks/task0007.md) map to the test classes:

  AC-1  TestNumericAndDottedKeys
  AC-2  TestMovedKeys                 (TM-3)
  AC-3  TestKeyTypeChange
  AC-4  TestNonScalarKeys
  AC-5  TestNoMutation

The reason vocabulary asserted here is the one the script's module docstring
owns.
"""

import collections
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

Result = collections.namedtuple("Result", "code out raw err")
Outcome = collections.namedtuple("Outcome", "snap result")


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


class Repo:
    """A temporary git repository (`root`) holding a README and the tokens
    file, plus a sibling directory (`out`) for the JSON documents."""

    def __init__(self, tokens_text):
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-keys-")
        base = os.path.realpath(self._tmp.name)
        self.root = os.path.join(base, "repo")
        self.out = os.path.join(base, "out")
        os.mkdir(self.root)
        os.mkdir(self.out)
        self.git("init", "-q", "-b", "main")
        self.write("README.md", "readme\n")
        self.write(TOKENS_PATH, tokens_text)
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

    def write(self, rel, data):
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data.encode("utf-8"))

    def doc(self, name, value):
        full = os.path.join(self.out, name)
        with open(full, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return full

    def snapshot(self):
        policy = self.doc(
            "policy.json",
            {
                "targets": [{"path": TOKENS_PATH, "action": "extend_only"}],
                "allowed_write_roots": [],
            },
        )
        result = run_script(
            "snapshot", "--worktree", self.root, "--write-policy", policy,
            cwd=self.out,
        )
        if result.code != 0:
            raise AssertionError(f"snapshot failed: {result.raw!r} {result.err!r}")
        with open(os.path.join(self.out, "snapshot.json"), "wb") as handle:
            handle.write(result.raw)
        return result.out

    def compare(self, snap, written):
        document = self.doc(
            "written.json",
            {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written},
        )
        return run_script(
            "compare",
            "--snapshot", os.path.join(self.out, "snapshot.json"),
            "--written-artifacts", document,
            cwd=self.out,
        )


def capture_state(repo):
    """The working-tree listing with content, the index file bytes, HEAD and
    every ref (TS-15)."""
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


def level(type_, value):
    return {"type": type_, "value": value}


class KeyCase(unittest.TestCase):
    def run_case(self, original, new):
        """`snapshot` of a repository holding `original`, then the worker's
        rewrite to `new`, then `compare`. Every case checks that neither
        subcommand changed the worktree, the index file or a ref (AC-5)."""
        repo = Repo(original)
        try:
            before = capture_state(repo)
            snap = repo.snapshot()
            self.assertEqual(before, capture_state(repo), "snapshot changed state")
            repo.write(TOKENS_PATH, new)
            written = capture_state(repo)
            result = repo.compare(snap, [TOKENS_PATH])
            self.assertEqual(written, capture_state(repo), "compare changed state")
        finally:
            repo.close()
        return Outcome(snap, result)

    def baseline(self, outcome):
        return outcome.snap["snapshot"]["extend_only_baselines"][TOKENS_PATH]

    def assertAccepted(self, original, new):
        outcome = self.run_case(original, new)
        result = outcome.result
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertTrue(result.out["ok"], result.out)
        self.assertEqual([], result.out["violations"])

    def assertViolation(self, original, new, reason):
        outcome = self.run_case(original, new)
        result = outcome.result
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(
            [{"path": TOKENS_PATH, "reason": reason, "removal": "tracked"}],
            result.out["violations"],
        )


# ---------------------------------------------------------------- AC-1 ----

SCALE_TEXT = (
    "colors:\n"
    "  50: \"#f5f5f5\"\n"
    "  100: \"#eeeeee\"\n"
    "  500: \"#999999\"\n"
    "spacing:\n"
    "  \"0.5\": 2\n"
    "  \"1.5\": 6\n"
    "\"\": 3\n"
    "version: 1\n"
)


class TestNumericAndDottedKeys(KeyCase):
    def test_ac1_baseline_is_comparable_and_keeps_every_level(self):
        outcome = self.run_case(SCALE_TEXT, SCALE_TEXT)
        baseline = self.baseline(outcome)
        self.assertEqual("present", baseline["state"])
        entries = {
            json.dumps(entry["path"], sort_keys=True): entry
            for entry in baseline["entries"]
        }
        self.assertEqual(len(baseline["entries"]), len(entries))
        scale_key = json.dumps(
            [level("string", "colors"), level("integer", 50)], sort_keys=True
        )
        self.assertEqual("#f5f5f5", entries[scale_key]["value"])
        dotted_key = json.dumps(
            [level("string", "spacing"), level("string", "0.5")], sort_keys=True
        )
        self.assertEqual(2, entries[dotted_key]["value"])
        empty_key = json.dumps([level("string", "")], sort_keys=True)
        self.assertEqual(3, entries[empty_key]["value"])
        map_key = json.dumps([level("string", "colors")], sort_keys=True)
        self.assertIs(True, entries[map_key]["map"])
        self.assertEqual(9, len(baseline["entries"]))

    def test_ac1_adding_new_keys_is_accepted(self):
        additions = {
            "top-level key": SCALE_TEXT + "radius: 2\n",
            "next scale step": SCALE_TEXT.replace(
                "  500: \"#999999\"\n", "  500: \"#999999\"\n  900: \"#111111\"\n"
            ),
            "scale step below the first": SCALE_TEXT.replace(
                "  50: \"#f5f5f5\"\n", "  25: \"#fafafa\"\n  50: \"#f5f5f5\"\n"
            ),
            "dotted key beneath a map": SCALE_TEXT.replace(
                "  \"1.5\": 6\n", "  \"1.5\": 6\n  \"2.5\": 10\n"
            ),
            "dotted top-level key": SCALE_TEXT + "\"3.5\": 12\n",
            "key made of a dot": SCALE_TEXT + "\".\": 1\n",
            "unquoted integer top-level key": SCALE_TEXT + "7: seven\n",
        }
        for label, new in additions.items():
            with self.subTest(label):
                self.assertAccepted(SCALE_TEXT, new)

    def test_ac1_reformatting_without_changing_a_level_is_accepted(self):
        self.assertAccepted(
            SCALE_TEXT,
            "# comment\n"
            "version: 1\n"
            "\"\": 3\n"
            "spacing: {'1.5': 6, '0.5': 2}\n"
            "colors:\n"
            "  0x1f4: \"#999999\"\n"
            "  100: '#eeeeee'\n"
            "  0x32: '#f5f5f5'\n",
        )

    def test_ac1_removing_an_existing_key_is_a_violation(self):
        removals = {
            "integer key 50": "  50: \"#f5f5f5\"\n",
            "integer key 100": "  100: \"#eeeeee\"\n",
            "integer key 500": "  500: \"#999999\"\n",
            "dotted key 0.5": "  \"0.5\": 2\n",
            "dotted key 1.5": "  \"1.5\": 6\n",
            "empty-string key": "\"\": 3\n",
            "version": "version: 1\n",
        }
        for label, line in removals.items():
            with self.subTest(label):
                self.assertViolation(
                    SCALE_TEXT, SCALE_TEXT.replace(line, ""), "extend-only-key-removed"
                )

    def test_ac1_removing_a_whole_map_of_such_keys_is_a_violation(self):
        self.assertViolation(
            SCALE_TEXT,
            SCALE_TEXT.replace(
                "colors:\n  50: \"#f5f5f5\"\n  100: \"#eeeeee\"\n  500: \"#999999\"\n",
                "",
            ),
            "extend-only-key-removed",
        )

    def test_ac1_changing_a_value_is_a_violation(self):
        changes = {
            "integer key": ("\"#eeeeee\"", "\"#ffffff\""),
            "dotted key": ("\"0.5\": 2", "\"0.5\": 3"),
            "empty-string key": ("\"\": 3", "\"\": 4"),
            "empty-string key type": ("\"\": 3", "\"\": \"3\""),
        }
        for label, (old, new) in changes.items():
            with self.subTest(label):
                self.assertViolation(
                    SCALE_TEXT, SCALE_TEXT.replace(old, new), "extend-only-value-changed"
                )

    def test_ac1_scale_replaced_by_a_scalar_is_a_violation(self):
        self.assertViolation(
            SCALE_TEXT,
            SCALE_TEXT.replace(
                "colors:\n  50: \"#f5f5f5\"\n  100: \"#eeeeee\"\n  500: \"#999999\"\n",
                "colors: none\n",
            ),
            "extend-only-value-changed",
        )


# ---------------------------------------------------------------- AC-2 ----


class TestMovedKeys(KeyCase):
    """TM-3: a key moved to another position is removed from its old one,
    even when the joined form of the new path equals the old one."""

    BASE = (
        "colors:\n"
        "  primary: \"#112233\"\n"
        "spacing:\n"
        "  sm: 4\n"
        "version: 1\n"
    )

    def test_ac2_map_moved_beneath_an_empty_string_key_is_a_violation(self):
        self.assertViolation(
            self.BASE,
            "\"\":\n"
            "  colors:\n"
            "    primary: \"#112233\"\n"
            "spacing:\n"
            "  sm: 4\n"
            "version: 1\n",
            "extend-only-key-removed",
        )

    def test_ac2_scalar_moved_beneath_an_empty_string_key_is_a_violation(self):
        self.assertViolation(
            self.BASE,
            "\"\":\n"
            "  version: 1\n"
            "colors:\n"
            "  primary: \"#112233\"\n"
            "spacing:\n"
            "  sm: 4\n",
            "extend-only-key-removed",
        )

    def test_ac2_moved_beneath_a_key_holding_a_dot_is_a_violation(self):
        original = (
            "\"a.b.c\": 1\n"
            "\"a.b\":\n"
            "  d: 2\n"
            "version: 1\n"
        )
        self.assertViolation(
            original,
            "\"a.b\":\n"
            "  d: 2\n"
            "  c: 1\n"
            "version: 1\n",
            "extend-only-key-removed",
        )

    def test_ac2_dotted_key_replaced_by_its_nested_form_is_a_violation(self):
        original = "\"x.y\": 1\nx:\n  z: 2\n"
        self.assertViolation(
            original, "x:\n  z: 2\n  y: 1\n", "extend-only-key-removed"
        )

    def test_ac2_nested_form_replaced_by_a_dotted_key_is_a_violation(self):
        original = "colors:\n  primary: \"#112233\"\n"
        self.assertViolation(
            original,
            "colors:\n  injected: \"#000000\"\n\"colors.primary\": \"#112233\"\n",
            "extend-only-key-removed",
        )

    def test_ac2_keeping_the_old_position_and_adding_the_new_one_is_accepted(self):
        self.assertAccepted(
            self.BASE,
            self.BASE
            + "\"\":\n"
            "  colors:\n"
            "    primary: \"#112233\"\n"
            "\"colors.primary\": \"#112233\"\n",
        )


# ---------------------------------------------------------------- AC-3 ----


class TestKeyTypeChange(KeyCase):
    def test_ac3_integer_key_replaced_by_the_string_key_is_a_violation(self):
        self.assertViolation(
            "levels:\n  1: one\n  2: two\n",
            "levels:\n  \"1\": one\n  2: two\n",
            "extend-only-key-removed",
        )

    def test_ac3_string_key_replaced_by_the_integer_key_is_a_violation(self):
        self.assertViolation(
            "levels:\n  \"1\": one\n  2: two\n",
            "levels:\n  1: one\n  2: two\n",
            "extend-only-key-removed",
        )

    def test_ac3_top_level_integer_key_replaced_by_the_string_key(self):
        self.assertViolation(
            "1: one\nversion: 1\n", "\"1\": one\nversion: 1\n", "extend-only-key-removed"
        )

    def test_ac3_every_scalar_type_is_a_level_of_its_own(self):
        swaps = {
            "integer to float": ("1: one\n", "1.0: one\n"),
            "float to string": ("1.5: one\n", "\"1.5\": one\n"),
            "string to float": ("\"1.5\": one\n", "1.5: one\n"),
            "boolean to string": ("true: one\n", "\"true\": one\n"),
            "string to boolean": ("\"true\": one\n", "true: one\n"),
            "boolean to integer": ("true: one\n", "1: one\n"),
            "null to string": ("~: one\n", "\"null\": one\n"),
            "null to empty string": ("~: one\n", "\"\": one\n"),
        }
        for label, (old, new) in swaps.items():
            with self.subTest(label):
                self.assertViolation(
                    old + "version: 1\n", new + "version: 1\n", "extend-only-key-removed"
                )

    def test_ac3_keys_equal_in_python_but_not_in_type_are_kept_apart(self):
        original = "1: a\ntrue: b\n1.0: c\n"
        self.assertViolation(original, "1: a\n1.0: c\n", "extend-only-key-removed")
        self.assertViolation(original, "1: a\ntrue: b\n", "extend-only-key-removed")
        self.assertAccepted(original, original + "\"1\": d\n~: e\n")

    def test_ac3_same_value_in_another_type_notation_is_the_same_level(self):
        self.assertAccepted("1: one\n2.5: two\n", "0x1: one\n2.50: two\n")


# ---------------------------------------------------------------- AC-4 ----


class TestNonScalarKeys(KeyCase):
    BASE = "colors:\n  primary: \"#112233\"\nversion: 1\n"

    def test_ac4_mapping_used_as_a_key_makes_new_content_uncomparable(self):
        self.assertViolation(
            self.BASE, self.BASE + "? {a: 1}\n: x\n", "extend-only-uncomparable"
        )

    def test_ac4_sequence_used_as_a_key_makes_new_content_uncomparable(self):
        self.assertViolation(
            self.BASE, self.BASE + "? [a, b]\n: x\n", "extend-only-uncomparable"
        )

    def test_ac4_non_scalar_key_in_a_nested_map_makes_it_uncomparable(self):
        self.assertViolation(
            self.BASE,
            self.BASE.replace(
                "  primary: \"#112233\"\n",
                "  primary: \"#112233\"\n  ? [a, b]\n  : x\n",
            ),
            "extend-only-uncomparable",
        )

    def test_ac4_baseline_with_a_non_scalar_key_is_uncomparable(self):
        for label, original in (
            ("mapping key", self.BASE + "? {a: 1}\n: x\n"),
            ("sequence key", self.BASE + "? [a, b]\n: x\n"),
        ):
            with self.subTest(label):
                outcome = self.run_case(original, original + "added: 1\n")
                self.assertEqual("uncomparable", self.baseline(outcome)["state"])
                result = outcome.result
                self.assertEqual(1, result.code, result.out)
                self.assertEqual(
                    [
                        {
                            "path": TOKENS_PATH,
                            "reason": "extend-only-uncomparable",
                            "removal": "tracked",
                        }
                    ],
                    result.out["violations"],
                )

    def test_ac4_ts9_uncomparable_contents_give_the_same_results(self):
        for label, new in (
            ("list", "- a\n- b\n"),
            ("scalar", "just text\n"),
            ("empty", ""),
            ("invalid yaml", "colors: [unclosed\n"),
            ("alias", self.BASE + "base: &b {x: 1}\nother: *b\n"),
            ("merge key", self.BASE + "extra:\n  <<: {x: 1}\n"),
        ):
            with self.subTest(label):
                self.assertViolation(self.BASE, new, "extend-only-uncomparable")

    def test_ac4_ts9_uncomparable_baseline_makes_any_change_a_violation(self):
        original = "base: &b {x: 1}\nother: *b\n"
        outcome = self.run_case(original, original + "added: 1\n")
        self.assertEqual("uncomparable", self.baseline(outcome)["state"])
        self.assertEqual(1, outcome.result.code)
        self.assertEqual(
            "extend-only-uncomparable", outcome.result.out["violations"][0]["reason"]
        )


# ---------------------------------------------------------------- AC-5 ----


class TestNoMutation(KeyCase):
    def test_ac5_snapshot_and_compare_leave_state_unchanged_in_every_kind_of_case(self):
        cases = {
            "accepted addition (AC-1)": (SCALE_TEXT, SCALE_TEXT + "radius: 2\n"),
            "removed numeric key (AC-1)": (
                SCALE_TEXT, SCALE_TEXT.replace("  50: \"#f5f5f5\"\n", "")
            ),
            "moved beneath the empty-string key (AC-2)": (
                "colors:\n  primary: 1\n", "\"\":\n  colors:\n    primary: 1\n"
            ),
            "integer key replaced by string key (AC-3)": (
                "1: one\n", "\"1\": one\n"
            ),
            "mapping used as a key (AC-4)": (
                "version: 1\n", "version: 1\n? {a: 1}\n: x\n"
            ),
            "uncomparable baseline (AC-4)": (
                "? [a]\n: x\n", "? [a]\n: x\nadded: 1\n"
            ),
        }
        for label, (original, new) in cases.items():
            with self.subTest(label):
                # run_case compares the worktree files, the index file bytes,
                # HEAD and every ref before and after each subcommand.
                outcome = self.run_case(original, new)
                self.assertIn(outcome.result.code, (0, 1))


if __name__ == "__main__":
    unittest.main()
