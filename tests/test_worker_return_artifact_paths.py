"""Tests of the artifact paths and the recorded digest of
em-workflow/scripts/worker-return.py.

Covers AC-1 to AC-6 of feature-docs/worker-scope-verify-script/tasks/task0010.md
(FR4, NFR1, NFR4; TS-12, TS-14, TS-15, TS-22, TS-23; TM-4), in the classes
named TestAC<n>...: the paths `compare` accepts are accepted, normalized and
deduplicated (AC-1), the paths `compare` rejects are `unsafe_path` and reach no
command (AC-2), a null or absent `written_artifacts` is the empty list (AC-3),
a recorded sha256 is the digest of the bytes the return-time recheck read
(AC-4), the module docstring says so (AC-5), and no run leaves a trace in the
worktree (AC-6).

The helpers of tests/test_worker_return.py (the sandbox, the stand-in siblings
and the restated contracts) are reused; no test of that module is repeated
here. The script runs as a child process and is never imported. TestRealPair*
runs the real scope-verify.py beside worker-return.py; it is skipped, with its
reason, only when scope-verify.py is absent from the tree under test or its
source does not carry the markers of the members that worker-return.py reads
(`rollback`, `binding_changed`).
"""

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_worker_return import (  # noqa: E402
    DIGEST_IMPL_AFTER,
    GONE,
    IMPL,
    NEW,
    REAL_PAIR_READY,
    REAL_SCOPE_VERIFY,
    REQUEST_ID,
    SCRIPT,
    SCRIPTS_DIR,
    SPEC,
    SandboxCase,
    digest_source,
    file_digest,
    observed_entry,
    tree_state,
)

OTHER = "feature-docs/example/OTHER.md"
SNAPSHOT_DIGEST_MEMBER = "snapshot_digest"

# A stand-in artifact-digest.py that logs its arguments like the other
# stand-ins and then runs the real script, so that both the arguments it was
# given and the real calculation are observable.
RECORDING_REAL_TEXT = '''\
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "calls.jsonl"), "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"script": "artifact-digest.py", "argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
completed = subprocess.run([sys.executable, "-B", %(real)r, *sys.argv[1:]])
sys.exit(completed.returncode)
'''

# A stand-in artifact-digest.py that hashes what the files hold while it reads
# them. With TRANSIENT true it first replaces each file by other bytes and puts
# the verified bytes back after it has hashed the other bytes, so that the
# digest it reports is not the digest of the content the file holds afterwards.
READING_DIGEST_TEXT = '''\
import hashlib
import json
import sys

TRANSIENT = %(transient)r
results = []
for path in sys.argv[1:]:
    with open(path, "rb") as handle:
        verified = handle.read()
    if TRANSIENT:
        with open(path, "wb") as handle:
            handle.write(b"content while the digest is read\\n")
    with open(path, "rb") as handle:
        seen = handle.read()
    if TRANSIENT:
        with open(path, "wb") as handle:
            handle.write(verified)
    results.append({"path": path, "sha256": "sha256:" + hashlib.sha256(seen).hexdigest()})
sys.stdout.write(json.dumps(results) + "\\n")
'''


def sha256_of(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def digest_stdout(sb, paths):
    """The output of a stand-in artifact-digest.py that reports the real digest
    of each file."""
    return json.dumps([{"path": p, "sha256": file_digest(sb.repo / p)} for p in paths]) + "\n"


def install(sb, name, text):
    path = sb.scripts / name
    if path.is_symlink() or path.exists():
        path.unlink()
    path.write_text(text, encoding="utf-8")


def recording_real(sb):
    install(sb, "artifact-digest.py", RECORDING_REAL_TEXT % {"real": str(SCRIPTS_DIR / "artifact-digest.py")})


def reading_digest(sb, transient):
    install(sb, "artifact-digest.py", READING_DIGEST_TEXT % {"transient": transient})


def artifact_records(value):
    return [record for record in value["phase_state_write"] if record["kind"] == "artifact"]


class ReturnCase(SandboxCase):
    def returned(self, written, paths=(IMPL, NEW, OTHER), real_digest=True):
        """A worktree as it stands after a worker returned: IMPL modified, NEW
        and OTHER created. The stand-in compare reports no violation and the
        three paths as the change set; the stand-in self-write-digest names
        all three; the artifact-digest is the real script behind a recorder."""
        sb = self.sandbox()
        sb.write(IMPL, "plan v1\n")
        sb.write(NEW, "new document\n")
        sb.write(OTHER, "other document\n")
        entries = {
            IMPL: observed_entry(sb.repo, IMPL, "modified"),
            NEW: observed_entry(sb.repo, NEW, "created"),
            OTHER: observed_entry(sb.repo, OTHER, "created"),
        }
        sb.compare(change_set=[entries[path] for path in sorted(paths)])
        sb.self_write(sorted(paths))
        sb.post_return(written)
        if real_digest:
            recording_real(sb)
        return sb

    def assert_not_passed(self, sb, declared):
        """No command received `declared` as an argument, and none received a
        character the quoting rule keeps out of a command."""
        for call in sb.calls():
            self.assertNotIn(declared, call["argv"])
            for argument in call["argv"]:
                for character in ("'", "\n", "\r"):
                    self.assertNotIn(character, argument)


# ---------------------------------------------------------------------------
# AC-1: the paths compare accepts are accepted, normalized and deduplicated
# ---------------------------------------------------------------------------


class TestAC1NormalizedPaths(ReturnCase):
    def spellings(self, sb):
        """Spellings of NEW that the normalization rule makes one path."""
        alias = sb.root / "alias"
        alias.symlink_to(sb.repo)
        return {
            "absolute path inside the worktree": str(sb.repo / NEW),
            "absolute path through a link to the worktree": str(alias / NEW),
            "leading ./": "./" + NEW,
            "empty segment": "feature-docs//example/NEW.md",
            "dot segment": "feature-docs/./example/NEW.md",
            "trailing slash": NEW + "/",
            "all of them": "./feature-docs//./example/NEW.md",
        }

    def test_ac1_each_spelling_is_accepted_and_recorded_as_the_normalized_path(self):
        sb = self.returned([])
        for label, spelling in self.spellings(sb).items():
            with self.subTest(label):
                sb.post_return([spelling])
                value = sb.run_ok()
                self.assertEqual(value["verdict"], "ok")
                self.assertIsNone(value["artifact_validation_failure"])
                records = artifact_records(value)
                self.assertEqual([r["entry"]["path"] for r in records], [NEW])
                self.assertEqual(records[0]["entry"]["sha256"], file_digest(sb.repo / NEW))
                self.assertEqual(records[0]["entry"]["produced_by"], REQUEST_ID)

    def test_ac1_the_calculation_receives_the_normalized_path_and_no_other(self):
        sb = self.returned([])
        for label, spelling in self.spellings(sb).items():
            with self.subTest(label):
                sb.post_return([spelling])
                (sb.scripts / "calls.jsonl").unlink(missing_ok=True)
                sb.run_ok()
                (call,) = sb.calls_of("artifact-digest.py")
                self.assertEqual(call["argv"], [NEW])

    def test_ac1_the_listed_paths_give_one_record_per_distinct_normalized_path_in_first_occurrence_order(self):
        sb = self.returned([])
        sb.post_return(
            [
                str(sb.repo / NEW),
                "./" + IMPL,
                "feature-docs//example/OTHER.md",
                NEW,
                {"path": "./" + IMPL, "sha256": "ignored"},
            ]
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["stale_reasons"], [])
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual(
            value["phase_state_write"],
            [
                {
                    "kind": "artifact",
                    "entry": {"path": path, "sha256": file_digest(sb.repo / path), "produced_by": REQUEST_ID},
                }
                for path in (NEW, IMPL, OTHER)
            ]
            + [
                {
                    "kind": "worker_run",
                    "entry": {**sb.document["worker_run"], "self_write_set": [IMPL, NEW, OTHER]},
                }
            ],
        )
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [NEW, IMPL, OTHER])

    def test_ac1_the_same_path_twice_is_one_record_and_one_argument(self):
        sb = self.returned([NEW, NEW])
        value = sb.run_ok()
        self.assertEqual([r["entry"]["path"] for r in artifact_records(value)], [NEW])
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [NEW])

    def test_ac1_an_absolute_path_is_made_relative_by_its_real_path(self):
        sb = self.returned([])
        alias = sb.root / "alias"
        alias.symlink_to(sb.repo)
        sb.document["worktree"] = str(alias)
        sb.post_return([str(sb.repo / NEW), "./" + IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual([r["entry"]["path"] for r in artifact_records(value)], [NEW, IMPL])


@unittest.skipUnless(
    REAL_PAIR_READY,
    "em-workflow/scripts/scope-verify.py is absent from this tree or does not report `rollback` "
    "or `binding_changed` yet; the real pair runs in the integrated tree",
)
class TestRealPairPaths(SandboxCase):
    def pair(self):
        """A repository, the real snapshot and the input document for the real
        worker-return.py in its own directory."""
        sb = self.sandbox()
        policy = {
            "targets": [{"path": IMPL, "action": "replace_own"}],
            "allowed_write_roots": ["feature-docs/example"],
        }
        sb.write_json(sb.docs / "write-policy.json", policy)
        completed = subprocess.run(
            [
                sys.executable,
                str(REAL_SCOPE_VERIFY),
                "snapshot",
                "--worktree",
                str(sb.repo),
                "--write-policy",
                str(sb.docs / "write-policy.json"),
            ],
            cwd=sb.root,
            env=sb.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        (sb.docs / "snapshot.json").write_text(completed.stdout, encoding="utf-8")
        sb.snapshot_digest = json.loads(completed.stdout)["snapshot_digest"]
        sb.document["write_policy"] = {"targets": policy["targets"]}
        sb.document["allowed_write_roots"] = policy["allowed_write_roots"]
        sb.document["current_digest_source"] = digest_source(DIGEST_IMPL_AFTER, with_new=True)
        return sb

    def post_return(self, sb, written):
        sb.write_json(
            sb.docs / "post-return.json",
            {SNAPSHOT_DIGEST_MEMBER: sb.snapshot_digest, "written_artifacts": written},
        )

    def test_real_pair_both_scripts_accept_the_same_spellings(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        sb.write(NEW, "new document\n")
        self.post_return(
            sb, [str(sb.repo / NEW), "./" + IMPL, "feature-docs//example/NEW.md", {"path": IMPL}]
        )
        value = sb.result(sb.run(script=SCRIPT))
        self.assertEqual(value["verdict"], "ok", value)
        self.assertEqual(value["violations"], [])
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual(
            [(r["entry"]["path"], r["entry"]["sha256"]) for r in artifact_records(value)],
            [(NEW, file_digest(sb.repo / NEW)), (IMPL, file_digest(sb.repo / IMPL))],
        )

    def test_real_pair_a_dot_dot_path_is_already_a_violation_of_compare(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        dotted = "feature-docs/../feature-docs/example/IMPLEMENTATION.md"
        self.post_return(sb, [IMPL, dotted])
        value = sb.result(sb.run(script=SCRIPT))
        self.assertEqual(value["verdict"], "scope_violation", value)
        self.assertIn(dotted, [violation["path"] for violation in value["violations"]])
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertIsNone(value["phase_state_write"])


# ---------------------------------------------------------------------------
# AC-2: the paths compare rejects are unsafe_path and reach no command
# ---------------------------------------------------------------------------


class TestAC2UnsafePaths(ReturnCase):
    def unusable(self, sb):
        """(label, declared path, path of the item) for every path the
        normalization rule or the quoting rule keeps out of a command. The
        stand-in compare reports no violation, so only worker-return.py
        judges them."""
        outside = sb.root / "outside"
        outside.mkdir()
        (sb.repo / "escape").symlink_to(outside)
        return [
            ("dot-dot segment", "feature-docs/../NEW.md", "feature-docs/../NEW.md"),
            ("dot-dot only", "..", ".."),
            ("dot-dot after a dot segment", "feature-docs/./../NEW.md", "feature-docs/./../NEW.md"),
            ("absolute path outside the worktree", str(sb.root / "outside.md"), str(sb.root / "outside.md")),
            (
                "absolute path leaving the worktree through a link",
                str(sb.repo / "escape" / "x.md"),
                str(sb.repo / "escape" / "x.md"),
            ),
            ("the worktree root itself", str(sb.repo), str(sb.repo)),
            ("NUL", "feature-docs/example/a\u0000b.md", "feature-docs/example/a\u0000b.md"),
            ("single quote", "feature-docs/example/it's.md", "feature-docs/example/it's.md"),
            ("line feed", "feature-docs/example/a\nb.md", "feature-docs/example/a\nb.md"),
            ("carriage return", "feature-docs/example/a\rb.md", "feature-docs/example/a\rb.md"),
            ("empty string", "", ""),
            ("dot", ".", "."),
            ("dot and slash", "./", "./"),
            ("slashes only", "//", "//"),
        ]

    def test_ac2_each_unusable_path_is_an_unsafe_path_item_and_phase_state_write_is_null(self):
        sb = self.returned([])
        for label, declared, item_path in self.unusable(sb):
            with self.subTest(label):
                (sb.scripts / "calls.jsonl").unlink(missing_ok=True)
                sb.post_return([IMPL, declared])
                value = sb.run_ok()
                self.assertEqual(value["verdict"], "ok")
                self.assertEqual(
                    value["artifact_validation_failure"],
                    {"exit_code": 0, "items": [{"path": item_path, "reason": "unsafe_path"}]},
                )
                self.assertIsNone(value["phase_state_write"])

    def test_ac2_no_unusable_path_is_passed_to_any_command(self):
        sb = self.returned([])
        for label, declared, _ in self.unusable(sb):
            with self.subTest(label):
                (sb.scripts / "calls.jsonl").unlink(missing_ok=True)
                sb.post_return([IMPL, declared])
                sb.run_ok()
                (call,) = sb.calls_of("artifact-digest.py")
                self.assertEqual(call["argv"], [IMPL])
                self.assert_not_passed(sb, declared)

    def test_ac2_when_every_path_is_unusable_no_calculation_runs(self):
        sb = self.returned([])
        declared = [path for _, path, _ in self.unusable(sb)]
        sb.post_return(declared)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": None, "items": [{"path": path, "reason": "unsafe_path"} for path in declared]},
        )
        self.assertIsNone(value["phase_state_write"])
        self.assertNotIn("artifact-digest.py", sb.call_names())

    def test_ac2_a_quote_in_an_absolute_path_is_judged_on_the_normalized_path(self):
        sb = self.returned([])
        quoted = "feature-docs/example/it's.md"
        sb.write(quoted, "quoted\n")
        for declared in (str(sb.repo / quoted), "./" + quoted, "feature-docs//example/it's.md"):
            with self.subTest(declared):
                sb.post_return([IMPL, declared])
                value = sb.run_ok()
                self.assertEqual(
                    value["artifact_validation_failure"],
                    {"exit_code": 0, "items": [{"path": quoted, "reason": "unsafe_path"}]},
                )
                self.assertIsNone(value["phase_state_write"])

    def test_ac2_a_quote_in_the_worktree_location_does_not_make_a_relative_path_unsafe(self):
        sb = self.returned([])
        quoted_root = sb.root / "it's a worktree"
        quoted_root.symlink_to(sb.repo)
        sb.document["worktree"] = str(quoted_root)
        sb.post_return([str(quoted_root / NEW)])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual([r["entry"]["path"] for r in artifact_records(value)], [NEW])

    def test_ac2_an_unusable_path_in_object_form_is_judged_the_same(self):
        sb = self.returned([])
        sb.post_return([{"path": "feature-docs/../NEW.md", "sha256": "x"}, IMPL])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 0, "items": [{"path": "feature-docs/../NEW.md", "reason": "unsafe_path"}]},
        )
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [IMPL])

    def test_ac2_the_same_unusable_path_twice_is_one_item_and_items_follow_first_occurrence(self):
        sb = self.returned([])
        sb.post_return(["../a.md", GONE, "../a.md", "x'y.md", NEW, "x'y.md"])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {
                "exit_code": 1,
                "items": [
                    {"path": "../a.md", "reason": "unsafe_path"},
                    {"path": GONE, "reason": "missing"},
                    {"path": "x'y.md", "reason": "unsafe_path"},
                ],
            },
        )
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [GONE, NEW])
        self.assertIsNone(value["phase_state_write"])


# ---------------------------------------------------------------------------
# AC-3: a null or absent written_artifacts is the empty list
# ---------------------------------------------------------------------------


class TestAC3NullOrAbsentWrittenArtifacts(ReturnCase):
    def worker_run_only(self, sb, value):
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual(
            value["phase_state_write"],
            [{"kind": "worker_run", "entry": {**sb.document["worker_run"], "self_write_set": [IMPL, NEW, OTHER]}}],
        )
        self.assertNotIn("artifact-digest.py", sb.call_names())

    def test_ac3_a_null_member_is_the_empty_list(self):
        sb = self.returned([])
        sb.write_json(sb.docs / "post-return.json", {"snapshot_digest": "x", "written_artifacts": None})
        self.worker_run_only(sb, sb.run_ok())

    def test_ac3_an_absent_member_is_the_empty_list(self):
        sb = self.returned([])
        sb.write_json(sb.docs / "post-return.json", {"snapshot_digest": "x"})
        self.worker_run_only(sb, sb.run_ok())

    def test_ac3_a_needs_user_input_return_with_no_member_records_only_the_worker_run(self):
        sb = self.returned([])
        sb.document["worker_run"]["status"] = "needs_user_input"
        sb.write_json(sb.docs / "post-return.json", {"snapshot_digest": "x"})
        value = sb.run_ok()
        self.worker_run_only(sb, value)
        self.assertEqual(value["phase_state_write"][0]["entry"]["status"], "needs_user_input")

    def test_ac3_a_member_that_is_not_a_list_still_exits_2(self):
        sb = self.returned([])
        for label, member in (("string", "feature-docs/example/NEW.md"), ("object", {}), ("number", 3)):
            with self.subTest(label):
                sb.write_json(sb.docs / "post-return.json", {"snapshot_digest": "x", "written_artifacts": member})
                sb.assert_exit_2(sb.run())


# ---------------------------------------------------------------------------
# AC-4: the recorded sha256 is the digest of the bytes the recheck read
# ---------------------------------------------------------------------------


class TestAC4SameReadDigest(ReturnCase):
    def test_ac4_a_digest_of_other_bytes_makes_the_verdict_stale(self):
        sb = self.returned([IMPL, NEW])
        sb.stub(
            "artifact-digest.py",
            stdout=json.dumps(
                [
                    {"path": IMPL, "sha256": sha256_of(b"plan v0 as it was read\n")},
                    {"path": NEW, "sha256": file_digest(sb.repo / NEW)},
                ]
            )
            + "\n",
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(value["self_write_set"], [IMPL, NEW, OTHER])

    def test_ac4_content_that_differs_while_the_calculation_reads_it_is_stale(self):
        sb = self.returned([IMPL, NEW])
        reading_digest(sb, transient=True)
        before = (sb.repo / IMPL).read_bytes()
        value = sb.run_ok()
        self.assertEqual((sb.repo / IMPL).read_bytes(), before, "the stand-in must restore the verified bytes")
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_the_same_stand_in_without_a_change_is_accepted(self):
        sb = self.returned([IMPL, NEW])
        reading_digest(sb, transient=False)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["stale_reasons"], [])

    def test_ac4_an_artifact_that_is_not_a_self_write_path_is_checked_too(self):
        sb = self.returned([IMPL], paths=(IMPL,))
        sb.stub(
            "artifact-digest.py",
            stdout=json.dumps([{"path": IMPL, "sha256": sha256_of(b"other bytes\n")}]) + "\n",
        )
        sb.self_write([])
        value = sb.run_ok()
        self.assertEqual(value["self_write_set"], [])
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_an_artifact_removed_after_the_calculation_is_stale(self):
        sb = self.returned([IMPL], paths=(IMPL,))
        sb.stub(
            "artifact-digest.py",
            stdout=digest_stdout(sb, [IMPL]),
            after=[{"op": "remove", "path": str(sb.repo / IMPL)}],
        )
        sb.self_write([])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_an_artifact_replaced_by_a_link_after_the_calculation_is_stale(self):
        sb = self.returned([IMPL], paths=(IMPL,))
        sb.stub(
            "artifact-digest.py",
            stdout=digest_stdout(sb, [IMPL]),
            after=[{"op": "symlink", "path": str(sb.repo / IMPL), "target": "SPEC.md"}],
        )
        sb.self_write([])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertIsNone(value["phase_state_write"])

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whatever its permission bits")
    def test_ac4_an_artifact_that_cannot_be_read_by_the_recheck_is_stale_and_cannot_run(self):
        sb = self.returned([IMPL], paths=(IMPL,))
        sb.stub(
            "artifact-digest.py",
            stdout=digest_stdout(sb, [IMPL]),
            after=[{"op": "chmod", "path": str(sb.repo / IMPL), "mode": 0}],
        )
        sb.self_write([])
        self.addCleanup((sb.repo / IMPL).chmod, 0o644)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_cannot_run"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_without_a_change_every_recorded_sha256_is_the_digest_of_the_bytes_at_the_recheck(self):
        sb = self.returned([NEW, IMPL, OTHER])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        records = artifact_records(value)
        self.assertEqual([r["entry"]["path"] for r in records], [NEW, IMPL, OTHER])
        for record in records:
            path = sb.repo / record["entry"]["path"]
            self.assertEqual(record["entry"]["sha256"], sha256_of(path.read_bytes()))

    def test_ac4_a_mismatch_leaves_the_failures_found_before_it(self):
        sb = self.returned([IMPL, GONE])
        sb.stub(
            "artifact-digest.py",
            exit=1,
            stdout=json.dumps(
                [
                    {"path": IMPL, "sha256": sha256_of(b"other bytes\n")},
                    {"path": GONE, "sha256": None, "error": "missing"},
                ]
            )
            + "\n",
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": GONE, "reason": "missing"}]},
        )
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_the_recheck_of_a_self_write_path_is_unchanged(self):
        sb = self.returned([IMPL])
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL), observed_entry(sb.repo, NEW), observed_entry(sb.repo, OTHER)],
            after=[{"op": "write", "path": str(sb.repo / NEW), "text": "changed in the window\n"}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])


# ---------------------------------------------------------------------------
# AC-5: the module docstring
# ---------------------------------------------------------------------------


def docstring_paragraphs():
    text = ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))) or ""
    return [" ".join(paragraph.split()) for paragraph in re.split(r"\n\s*\n", text)]


class TestAC5Docstring(unittest.TestCase):
    def definition(self):
        for paragraph in docstring_paragraphs():
            if paragraph.startswith("artifact_validation_failure reasons"):
                return paragraph
        self.fail("no paragraph of the docstring begins with 'artifact_validation_failure reasons'")

    def test_ac5_unsafe_path_is_defined_by_exactly_the_conditions_of_the_plan(self):
        paragraph = self.definition()
        self.assertIn("`unsafe_path`", paragraph)
        self.assertIn("exactly when", paragraph)
        for condition in (
            "empty after normalization",
            "NUL",
            "`..` segment",
            "absolute outside the worktree root",
            "single quote",
            "line feed",
            "carriage return",
        ):
            with self.subTest(condition):
                self.assertIn(condition, paragraph)

    def test_ac5_the_definition_names_no_condition_that_normalization_removed(self):
        paragraph = self.definition()
        for dropped in ("duplicate", "empty segment", "`.` segment", "non-canonical", "canonical"):
            with self.subTest(dropped):
                self.assertNotIn(dropped, paragraph)

    def test_ac5_the_docstring_states_the_normalization_and_the_first_occurrence_rule(self):
        text = " ".join(docstring_paragraphs())
        for phrase in ("normaliz", "first occurrence", "`written_artifacts`", "real path"):
            with self.subTest(phrase):
                self.assertIn(phrase, text)

    def test_ac5_the_docstring_describes_the_same_read_check(self):
        matching = [p for p in docstring_paragraphs() if "same bytes" in p]
        self.assertTrue(matching, "no paragraph of the docstring describes the same-read check")
        paragraph = matching[0]
        for token in (
            "once",
            "symlink",
            "blob id",
            "sha256",
            "references/artifact-digest.md",
            "recheck_mismatch",
            "phase_state_write",
        ):
            with self.subTest(token):
                self.assertIn(token, paragraph)

    def test_ac5_the_stale_vocabulary_names_the_artifact_case(self):
        (vocabulary,) = [p for p in docstring_paragraphs() if p.startswith("stale_reasons vocabulary")]
        match = re.search(r"recheck_mismatch (.*?) recheck_cannot_run", vocabulary)
        self.assertIsNotNone(match)
        self.assertIn("`written_artifacts`", match.group(1))
        self.assertIn("sha256", match.group(1))

    def test_ac5_the_old_statement_that_no_raw_byte_digest_is_compared_is_gone(self):
        text = " ".join(docstring_paragraphs()).lower()
        self.assertNotIn("no raw-byte digest", text)


# ---------------------------------------------------------------------------
# AC-6: no trace in the worktree
# ---------------------------------------------------------------------------


class TestAC6NoTrace(ReturnCase):
    def run_untouched(self, sb):
        os.utime(sb.repo / SPEC, (1_000_000_000, 1_000_000_000))
        before = tree_state(sb.repo)
        index_before = (sb.repo / ".git" / "index").read_bytes()
        value = sb.run_ok()
        self.assertEqual(tree_state(sb.repo), before)
        self.assertEqual((sb.repo / ".git" / "index").read_bytes(), index_before)
        sb.assert_private_directory_gone()
        return value

    def test_ac6_normalized_paths_leave_no_trace(self):
        sb = self.returned([])
        sb.post_return([str(sb.repo / NEW), "./" + IMPL, "feature-docs//example/OTHER.md", NEW])
        value = self.run_untouched(sb)
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual([r["entry"]["path"] for r in artifact_records(value)], [NEW, IMPL, OTHER])

    def test_ac6_unsafe_paths_leave_no_trace(self):
        sb = self.returned([])
        sb.post_return([IMPL, "../a.md", "it's.md", str(sb.root / "outside.md")])
        value = self.run_untouched(sb)
        self.assertEqual(
            [item["reason"] for item in value["artifact_validation_failure"]["items"]],
            ["unsafe_path"] * 3,
        )

    def test_ac6_a_digest_mismatch_leaves_no_trace(self):
        sb = self.returned([IMPL])
        sb.stub(
            "artifact-digest.py",
            stdout=json.dumps([{"path": IMPL, "sha256": sha256_of(b"other bytes\n")}]) + "\n",
        )
        value = self.run_untouched(sb)
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])

    def test_ac6_a_null_written_artifacts_leaves_no_trace(self):
        sb = self.returned([])
        sb.write_json(sb.docs / "post-return.json", {"snapshot_digest": "x", "written_artifacts": None})
        value = self.run_untouched(sb)
        self.assertEqual(value["verdict"], "ok")

    def test_ac6_the_git_commands_of_the_check_take_no_path(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        git_commands = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.List) and node.elts and isinstance(node.elts[0], ast.Constant) and node.elts[0].value == "git"
        ]
        self.assertTrue(git_commands)
        for command in git_commands:
            literal = [element.value for element in command.elts if isinstance(element, ast.Constant)]
            self.assertEqual(literal, ["git", "--no-optional-locks", "hash-object", "--no-filters", "--stdin"])
            self.assertEqual(len(command.elts), len(literal), "a git command takes only fixed arguments")


if __name__ == "__main__":
    unittest.main()
