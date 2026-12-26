"""Tests of em-workflow/scripts/verify-record.py (tier-verify-retrospect-scripts
task0002; FR3, FR6, NFR2 to NFR6, TS-7, TS-8, TM-1 to TM-3).

The script records one verify result into the `verify` step of a
`workflow.yaml` and, in batch mode on a failure, into `batch.verify_rework`,
in one validated write, and prints `{"cap_reached": bool}`.

Every test runs the script as a child process (the interpreter's no-bytecode
flag is on, except in the one test that proves the script's own bytecode
suppression) against a small `workflow.yaml` fixture in a temporary directory.
This module imports the standard library only: the YAML the script writes is
parsed in a child process that imports PyYAML, and the one in-process load (the
category vocabulary constant, and the cap constants of next-action.py) turns
bytecode writing off while the module body runs and puts the previous value
back on every exit.

Covers the Acceptance Criteria of
feature-docs/tier-verify-retrospect-scripts/tasks/task0002.md:

- AC-1 (TS-7): the verify entry's members (TestVerifyEntryUpdate).
- AC-2 (TS-7): the batch counters and `cap_reached` (TestBatchCounters).
- AC-3 (TS-7): the paths that leave the counters alone (TestCountersUntouched).
- AC-4 (NFR5): the cap constants and the category vocabulary come from their
  single sources (TestCapConstantsAndVocabulary).
- AC-5 (TS-8, TM-2): every rejection case (TestRejections).
- AC-6 (TM-2): byte identity outside the edited ranges and the round trip of
  YAML-significant text (TestPreservation).
- AC-7 (TM-1, TM-3, NFR2, NFR4): forbidden content, the failure surface, no
  bytecode (TestForbiddenContent, TestFailureSurface, TestNoBytecode).

Covers the Acceptance Criteria of
feature-docs/tier-verify-retrospect-scripts/tasks/task0009.md for the
read-only form `--cap-status --workflow FILE` (TS-13, NFR4, NFR5):

- AC-1: the printed `cap_reached` on counters below and at each cap, the file
  byte-identical (TestCapStatusValues).
- AC-2: the value equals the record call's, and the decision comes from
  next-action.py's `verify_cap_reached` (TestCapStatusAgreesWithRecord,
  TestCapStatusSharedDecision).
- AC-3: usage errors, fixed-code failures, no bytecode (TestCapStatusUsage,
  TestCapStatusFailures, TestCapStatusNoBytecode).
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import resource
import shutil
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
PLUGIN_DIR = REPO_ROOT / "em-workflow"
SCRIPT = PLUGIN_DIR / "scripts" / "verify-record.py"
NEXT_ACTION = PLUGIN_DIR / "scripts" / "next-action.py"
GUARD = PLUGIN_DIR / "hooks" / "doc-redaction-guard.py"
BOUNDED_YAML = PLUGIN_DIR / "scripts" / "bounded_yaml.py"
SCHEMA_DOC = PLUGIN_DIR / "references" / "workflow-schema.md"

# A placeholder home directory for every child process: the doc-redaction
# check reads HOME, and no real home path appears in this file.
PLACEHOLDER_HOME = "/home/example-user"
USER_BASE = site.getuserbase()

CATEGORY_HEADING = "## `failed_items[].category`"

# One line of one fixed code, optionally ": " and one argument or field name.
ERROR_LINE = re.compile(r"[a-z]+(?:-[a-z]+)*(?:: [A-Za-z_.\-]+)?\n")

PARSE_SNIPPET = (
    "import json, sys, yaml\n"
    "texts = json.loads(sys.stdin.read())\n"
    "print(json.dumps([yaml.safe_load(t) for t in texts], default=str))\n"
)


def load_module(name, path):
    """PATH as a module of its own, with bytecode writing off while the body
    runs and the previous value put back on every exit."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def listing(root):
    """Every directory and file under ROOT (recursive), relative to ROOT."""
    return sorted(
        os.path.relpath(os.path.join(directory, name), root)
        for directory, dirs, files in os.walk(root)
        for name in dirs + files
    )


def pycache_dirs(root):
    return sorted(
        os.path.join(directory, name)
        for directory, dirs, _files in os.walk(root)
        for name in dirs
        if name == "__pycache__"
    )


def find_cap_literals(source):
    """Assignments of an integer literal to a name that holds `cap`."""
    import ast

    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        names = [t.id for t in targets if isinstance(t, ast.Name)]
        is_integer = any(
            isinstance(part, ast.Constant)
            and isinstance(part.value, int)
            and not isinstance(part.value, bool)
            for part in ast.walk(value)
        )
        found.extend(n for n in names if "cap" in n.lower() and is_integer)
    return found


# --- fixtures ------------------------------------------------------------------

COMMIT = "0123456789abcdef0123456789abcdef01234567"
COMMIT_LINE = "  verified_commit: %s\n" % COMMIT

HEAD = (
    "# fixture workflow.yaml\n"
    "schema_version: 1\n"
    "feature: demo\n"
    "created: '2026-12-16'   # quoted date\n"
    "tier: full\n"
    "\n"
    "project:\n"
    "  components:\n"
    "    main:\n"
    "      test_command: python3 -m unittest discover -s tests   # keep me\n"
    "\n"
    "workflow:\n"
    "# the step list\n"
    "- id: create-spec\n"
    "  status: completed\n"
    "  completed_at_commit: 0123456789abcdef0123456789abcdef01234567\n"
    "\n"
    "- id: implement\n"
    "  status: completed\n"
)
VERIFY_BLOCK = (
    "- id: verify\n"
    "  status: failed   # status stays\n"
    "  result: null\n"
    "  round: 0\n"
    "  passed_ids: []\n"
    "  failed_items: []\n"
    "  # comment after the members\n"
)
TAIL = (
    "- id: retrospect\n"
    "  status: pending\n"
    "\n"
    "tasks:\n"
    "  task0001:\n"
    "    status: merged   # task comment\n"
    "    notes: null\n"
    "\n"
    "review:\n"
    "  status: completed\n"
)
BATCH_BLOCK = (
    "\n"
    "batch:\n"
    "  review_rework_count: 0\n"
    "  # comment inside batch\n"
    "  verify_rework:\n"
    "    rounds: 0\n"
    "    failed_id_counts: {}\n"
    "  infra_resume:\n"
    "    rounds: 0\n"
    "    cap: 2\n"
)

SC1 = {"id": "SC-1", "category": "spec", "note": "boom"}


def workflow_text(verify=VERIFY_BLOCK, batch=BATCH_BLOCK, head=HEAD, tail=TAIL):
    return head + verify + tail + batch


def verify_block(round_value=None, passed="[]", failed="[]", status="failed"):
    lines = ["- id: verify\n", "  status: %s\n" % status, "  result: null\n"]
    if round_value is not None:
        lines.append("  round: %s\n" % round_value)
    lines.append("  passed_ids: %s\n" % passed)
    lines.append("  failed_items: %s\n" % failed)
    return "".join(lines)


def batch_block(rounds=0, counts=None):
    lines = ["\n", "batch:\n", "  verify_rework:\n", "    rounds: %s\n" % rounds]
    if counts:
        lines.append("    failed_id_counts:\n")
        lines.extend("      %s: %s\n" % (key, value) for key, value in counts.items())
    else:
        lines.append("    failed_id_counts: {}\n")
    return "".join(lines)


def verify_entry(doc):
    entries = [e for e in doc["workflow"] if e.get("id") == "verify"]
    if len(entries) != 1:
        raise AssertionError("the fixture holds %d verify entries" % len(entries))
    return entries[0]


def clone(value):
    return json.loads(json.dumps(value))


@contextlib.contextmanager
def tempdir_through_a_link(case):
    """Point the standard library's temporary directory setting at a symbolic
    link that targets a real directory, and put the previous setting back on
    every exit. The link and its target live in a real temporary directory
    that CASE removes last. Yields the real path of the link's target."""
    base = os.path.realpath(tempfile.mkdtemp(prefix="linked-tmp-"))
    case.addCleanup(shutil.rmtree, base, True)
    target = os.path.join(base, "target")
    link = os.path.join(base, "link")
    os.mkdir(target)
    os.symlink(target, link)
    previous = tempfile.tempdir
    tempfile.tempdir = link
    try:
        yield target
    finally:
        tempfile.tempdir = previous


class RecordCase(unittest.TestCase):
    """A temporary directory with workflow.yaml and items.json, and the
    helpers that run the script against them."""

    def setUp(self):
        # The script refuses a path whose real path differs: the root is the
        # real path of the created directory.
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="verify-record-test-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.workflow = self.tmp / "workflow.yaml"
        self.items = self.tmp / "items.json"

    def child_env(self, bytecode=False):
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "PYTHONHOME")
        }
        env["HOME"] = PLACEHOLDER_HOME
        env["PYTHONUSERBASE"] = USER_BASE
        return env

    def run_script(self, args, script=SCRIPT, bytecode=False, timeout=None,
                   memory_limit=None):
        """The script as a child process; `timeout` (seconds) and
        `memory_limit` (bytes of address space) bound an adversarial run."""
        command = [sys.executable]
        if not bytecode:
            command.append("-B")
        command.append(str(script))
        command.extend(args)

        def limit_memory():
            resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))

        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=self.child_env(bytecode),
            cwd=self.tmp,
            timeout=timeout,
            preexec_fn=limit_memory if memory_limit is not None else None,
        )

    def arguments(self, result, mode):
        return [
            "--workflow", str(self.workflow),
            "--result", result,
            "--items", str(self.items),
            "--mode", mode,
            "--verified-commit", COMMIT,
        ]

    def put(self, text):
        data = text if isinstance(text, bytes) else text.encode("utf-8")
        self.workflow.write_bytes(data)

    def stored(self):
        return self.workflow.read_bytes()

    def stored_text(self):
        return self.stored().decode("utf-8")

    def write_items(self, passed, failed):
        self.items.write_text(
            json.dumps({"passed_ids": list(passed), "failed_items": list(failed)}),
            encoding="utf-8",
        )

    def record(self, result, passed=(), failed=(), mode="interactive",
               script=SCRIPT, bytecode=False):
        self.write_items(passed, failed)
        return self.run_script(self.arguments(result, mode), script, bytecode)

    def record_ok(self, result, passed=(), failed=(), mode="interactive",
                  script=SCRIPT, bytecode=False):
        """Run the script, require success, and return `cap_reached`."""
        proc = self.record(result, passed, failed, mode, script, bytecode)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        payload = json.loads(proc.stdout)
        self.assertEqual(list(payload), ["cap_reached"])
        self.assertIsInstance(payload["cap_reached"], bool)
        return payload["cap_reached"]

    def parse(self, *texts):
        """The YAML texts parsed by PyYAML in a child process."""
        proc = subprocess.run(
            [sys.executable, "-B", "-c", PARSE_SNIPPET],
            input=json.dumps(list(texts)),
            capture_output=True,
            text=True,
            cwd=self.tmp,
        )
        if proc.returncode != 0:
            raise AssertionError("the YAML text could not be parsed: " + proc.stderr)
        return json.loads(proc.stdout)

    def stored_doc(self):
        return self.parse(self.stored_text())[0]

    def counters(self):
        batch = self.stored_doc().get("batch") or {}
        return batch.get("verify_rework")

    def assert_failure(self, proc, exit_code, leaked=()):
        """The failure surface of SC-7: nothing on stdout and one line on
        stderr that holds a fixed code and at most one name, no input value
        and no path."""
        self.assertEqual(proc.returncode, exit_code, proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertIsNotNone(ERROR_LINE.fullmatch(proc.stderr), repr(proc.stderr))
        for value in (str(self.tmp), *leaked):
            self.assertNotIn(value, proc.stderr)

    def reject(self, result="fail", passed=(), failed=None, mode="batch",
               workflow=None, items_text=None, exit_code=1, leaked=()):
        """Run the script on input it must refuse: it fails on the surface of
        SC-7 and workflow.yaml keeps its bytes."""
        self.put(workflow_text() if workflow is None else workflow)
        before = self.stored()
        if items_text is None:
            if failed is None:
                failed = [SC1] if result == "fail" else []
            self.write_items(passed, failed)
        else:
            data = items_text if isinstance(items_text, bytes) else items_text.encode("utf-8")
            self.items.write_bytes(data)
        proc = self.run_script(self.arguments(result, mode))
        self.assert_failure(proc, exit_code, leaked)
        self.assertEqual(self.stored(), before)
        return proc


# --- AC-1 ----------------------------------------------------------------------


class TestVerifyEntryUpdate(RecordCase):
    """AC-1 (TS-7): one run records the result, the round and both lists."""

    def test_each_result_and_mode_updates_exactly_the_verify_members(self):
        for result, mode in (
            ("pass", "interactive"),
            ("pass", "batch"),
            ("fail", "interactive"),
            ("fail", "batch"),
        ):
            with self.subTest(result=result, mode=mode):
                before_text = workflow_text()
                self.put(before_text)
                passed = ["TS-1", "TS-2"]
                failed = [SC1] if result == "fail" else []
                self.record_ok(result, passed, failed, mode)
                before, after = self.parse(before_text, self.stored_text())
                expected = clone(before)
                verify_entry(expected).update(
                    result=result, round=1, passed_ids=passed, failed_items=failed,
                    verified_commit=COMMIT,
                )
                if mode == "batch" and result == "fail":
                    expected["batch"]["verify_rework"] = {
                        "rounds": 1,
                        "failed_id_counts": {"SC-1": 1},
                    }
                self.assertEqual(after, expected)
                self.assertEqual(verify_entry(after)["status"], "failed")

    def test_round_is_the_previous_value_plus_one(self):
        self.put(workflow_text(verify=verify_block(round_value=4)))
        self.record_ok("pass", ["TS-1"])
        self.assertEqual(verify_entry(self.stored_doc())["round"], 5)
        self.record_ok("pass", ["TS-1"])
        self.assertEqual(verify_entry(self.stored_doc())["round"], 6)

    def test_missing_round_and_passed_ids_give_round_one_and_write_the_list(self):
        self.put(workflow_text(verify="- id: verify\n  status: pending\n", batch=""))
        self.record_ok("pass", ["TS-1"])
        entry = verify_entry(self.stored_doc())
        self.assertEqual(entry["round"], 1)
        self.assertEqual(entry["passed_ids"], ["TS-1"])
        self.assertEqual(entry["status"], "pending")

    def test_absent_members_are_appended_inside_the_entry_in_schema_order(self):
        self.put(workflow_text(verify="- id: verify\n  status: pending\n", batch=""))
        self.record_ok("pass", ["A1"])
        expected = workflow_text(
            verify=(
                "- id: verify\n"
                "  status: pending\n"
                "  result: pass\n"
                "  round: 1\n"
                "  passed_ids:\n"
                "  - A1\n"
                "  failed_items: []\n"
                + COMMIT_LINE
            ),
            batch="",
        )
        self.assertEqual(self.stored_text(), expected)

    def test_both_lists_are_replaced_never_merged(self):
        self.put(workflow_text(verify=verify_block(
            round_value=2,
            passed="[OLD-1, OLD-2]",
            failed="\n  - id: OLD-F\n    category: spec\n    note: older\n",
        ), batch=""))
        self.record_ok("fail", ["NEW-1"], [{"id": "NEW-F", "category": "security"}])
        entry = verify_entry(self.stored_doc())
        self.assertEqual(entry["passed_ids"], ["NEW-1"])
        self.assertEqual(entry["failed_items"], [{"id": "NEW-F", "category": "security"}])

    def test_a_failed_item_without_a_note_is_written_without_a_note_member(self):
        self.put(workflow_text(batch=""))
        self.record_ok("fail", [], [{"id": "SC-9", "category": "unknown"}])
        self.assertEqual(
            verify_entry(self.stored_doc())["failed_items"],
            [{"id": "SC-9", "category": "unknown"}],
        )

    def test_a_pass_with_no_passed_ids_writes_the_empty_list(self):
        self.put(workflow_text(verify=verify_block(passed="[OLD]"), batch=""))
        self.record_ok("pass", [], [])
        entry = verify_entry(self.stored_doc())
        self.assertEqual(entry["passed_ids"], [])
        self.assertEqual(entry["result"], "pass")


# --- AC-2 ----------------------------------------------------------------------


class TestVerifiedCommit(RecordCase):
    """step-c-verified-tip-check AC-6 (TS-9): the record form writes the commit
    that verify ran on."""

    def test_pass_and_fail_write_the_commit_and_replace_an_earlier_one(self):
        earlier = "  verified_commit: %s\n" % ("f" * 40)
        for result, failed in (("pass", []), ("fail", [SC1])):
            for label, block in (
                ("absent", VERIFY_BLOCK),
                ("present", VERIFY_BLOCK.replace(
                    "  round: 0\n", earlier + "  round: 0\n")),
            ):
                with self.subTest(result=result, member=label):
                    self.put(workflow_text(verify=block))
                    self.record_ok(result, failed=failed)
                    entry = verify_entry(self.stored_doc())
                    self.assertEqual(entry["verified_commit"], COMMIT)
                    self.assertEqual(entry["result"], result)
                    self.assertNotIn("f" * 40, self.stored_text())

    def test_every_other_line_stays_byte_identical(self):
        block = VERIFY_BLOCK.replace(
            "  round: 0\n", "  verified_commit: null   # old\n  round: 0\n")
        self.put(workflow_text(verify=block))
        self.record_ok("pass")
        expected = workflow_text(verify=block.replace(
            "  result: null\n", "  result: pass\n").replace(
            "  verified_commit: null   # old\n",
            "  verified_commit: '%s'\n" % COMMIT).replace(
            "  round: 0\n", "  round: 1\n"))
        self.assertEqual(
            self.stored_text().replace("'", ""), expected.replace("'", ""))

    def test_a_sixty_four_character_id_and_an_all_digit_id_stay_strings(self):
        for value in ("a1" * 32, "1" * 40):
            with self.subTest(value=value):
                self.put(workflow_text())
                self.write_items([], [])
                args = self.arguments("pass", "batch")
                args[args.index("--verified-commit") + 1] = value
                proc = self.run_script(args)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(
                    verify_entry(self.stored_doc())["verified_commit"], value)

    def test_a_malformed_value_is_refused_and_nothing_is_written(self):
        for value in (
            "", "HEAD", "0123abc", "A" * 40, "a" * 39, "a" * 41, "a" * 63,
            "g" * 40, "-" + "a" * 39, "a" * 40 + "\n",
        ):
            with self.subTest(value=value):
                self.put(workflow_text())
                before = self.stored()
                self.write_items([], [SC1])
                args = self.arguments("fail", "batch")
                args[args.index("--verified-commit") + 1] = value
                proc = self.run_script(args)
                self.assert_failure(proc, 2)
                self.assertEqual(proc.stderr, "usage: --verified-commit\n")
                self.assertEqual(self.stored(), before)


class TestBatchCounters(RecordCase):
    """AC-2 (TS-7): the batch counters and the cap decision."""

    def fail(self, ids):
        return self.record_ok(
            "fail", [], [{"id": i, "category": "spec"} for i in ids], mode="batch"
        )

    def test_first_failure_creates_batch_and_the_mapping_when_batch_is_absent(self):
        self.put(workflow_text(batch=""))
        self.assertFalse(self.fail(["A"]))
        self.assertEqual(
            self.stored_doc()["batch"],
            {"verify_rework": {"rounds": 1, "failed_id_counts": {"A": 1}}},
        )

    def test_first_failure_creates_the_mapping_inside_an_existing_batch(self):
        batch = "\nbatch:\n  review_rework_count: 3\n  infra_resume:\n    rounds: 1\n    cap: 2\n"
        self.put(workflow_text(batch=batch))
        self.assertFalse(self.fail(["A"]))
        self.assertEqual(
            self.stored_doc()["batch"],
            {
                "review_rework_count": 3,
                "infra_resume": {"rounds": 1, "cap": 2},
                "verify_rework": {"rounds": 1, "failed_id_counts": {"A": 1}},
            },
        )

    def test_first_failure_updates_the_existing_zero_mapping(self):
        self.put(workflow_text())
        self.assertFalse(self.fail(["A"]))
        self.assertEqual(
            self.counters(), {"rounds": 1, "failed_id_counts": {"A": 1}}
        )

    def test_an_empty_batch_in_either_form_gets_the_mapping(self):
        for label, batch in (("null", "\nbatch:\n"), ("flow", "\nbatch: {}\n")):
            with self.subTest(form=label):
                self.put(workflow_text(batch=batch))
                self.assertFalse(self.fail(["A"]))
                self.assertEqual(
                    self.stored_doc()["batch"],
                    {"verify_rework": {"rounds": 1, "failed_id_counts": {"A": 1}}},
                )

    def test_a_second_failure_of_the_same_id_reaches_the_lineage_cap(self):
        self.put(workflow_text())
        self.assertFalse(self.fail(["A"]))
        self.assertTrue(self.fail(["A"]))
        self.assertEqual(
            self.counters(), {"rounds": 2, "failed_id_counts": {"A": 2}}
        )

    def test_new_ids_every_round_reach_the_hard_cap_at_round_three(self):
        self.put(workflow_text())
        self.assertFalse(self.fail(["A"]))
        self.assertFalse(self.fail(["B"]))
        self.assertTrue(self.fail(["C"]))
        self.assertEqual(
            self.counters(),
            {"rounds": 3, "failed_id_counts": {"A": 1, "B": 1, "C": 1}},
        )

    def test_a_new_id_is_no_cap_while_no_count_and_no_rounds_reached_theirs(self):
        self.put(workflow_text())
        self.assertFalse(self.fail(["A"]))
        self.assertFalse(self.fail(["B"]))
        self.assertEqual(
            self.counters(),
            {"rounds": 2, "failed_id_counts": {"A": 1, "B": 1}},
        )

    def test_every_failed_id_counts_once_and_rounds_counts_once(self):
        self.put(workflow_text(batch=batch_block(rounds=0, counts={"OLD": 1})))
        self.assertFalse(self.fail(["A", "B"]))
        self.assertEqual(
            self.counters(),
            {"rounds": 1, "failed_id_counts": {"OLD": 1, "A": 1, "B": 1}},
        )

    def test_members_of_the_mapping_beyond_the_two_counters_are_kept(self):
        batch = (
            "\nbatch:\n  verify_rework:\n    rounds: 0\n    failed_id_counts: {}\n"
            "    kept: yes please\n"
        )
        self.put(workflow_text(batch=batch))
        self.fail(["A"])
        self.assertEqual(
            self.counters(),
            {"rounds": 1, "failed_id_counts": {"A": 1}, "kept": "yes please"},
        )


# --- AC-3 ----------------------------------------------------------------------


class TestCountersUntouched(RecordCase):
    """AC-3 (TS-7): interactive mode, and a pass in batch mode."""

    # Counters already past both caps: a run that does not count must still
    # answer false and leave them as they are.
    PAST_CAPS = batch_block(rounds=9, counts={"A": 5})

    def batch_part(self):
        text = self.stored_text()
        return text[text.index("\nbatch:"):] if "\nbatch:" in text else None

    def test_interactive_pass_and_fail_leave_the_counters_alone(self):
        for result in ("pass", "fail"):
            with self.subTest(result=result):
                self.put(workflow_text(batch=self.PAST_CAPS))
                failed = [{"id": "A", "category": "spec"}] if result == "fail" else []
                self.assertFalse(self.record_ok(result, [], failed, mode="interactive"))
                self.assertEqual(self.batch_part(), self.PAST_CAPS)

    def test_batch_pass_leaves_the_counters_alone(self):
        self.put(workflow_text(batch=self.PAST_CAPS))
        self.assertFalse(self.record_ok("pass", ["TS-1"], [], mode="batch"))
        self.assertEqual(self.batch_part(), self.PAST_CAPS)

    def test_an_absent_batch_stays_absent(self):
        for result, mode in (("pass", "interactive"), ("fail", "interactive"), ("pass", "batch")):
            with self.subTest(result=result, mode=mode):
                self.put(workflow_text(batch=""))
                failed = [{"id": "A", "category": "spec"}] if result == "fail" else []
                self.assertFalse(self.record_ok(result, [], failed, mode=mode))
                self.assertNotIn("batch", self.stored_doc())


# --- AC-4 ----------------------------------------------------------------------


class TestCapConstantsAndVocabulary(RecordCase):
    """AC-4 (NFR5): one definition of each cap, and of the category set."""

    def caps(self):
        module = load_module("next_action_for_verify_record_tests", NEXT_ACTION)
        return module.LINEAGE_CAP, module.HARD_CAP

    def run_fail_once(self, batch, ids=("A",), script=SCRIPT):
        self.put(workflow_text(batch=batch))
        return self.record_ok(
            "fail", [], [{"id": i, "category": "spec"} for i in ids],
            mode="batch", script=script,
        )

    def test_lineage_cap_is_judged_one_below_and_at_the_value_of_next_action(self):
        lineage, _hard = self.caps()
        self.assertGreaterEqual(lineage, 2)
        below = self.run_fail_once(batch_block(rounds=0, counts={"A": lineage - 2}))
        self.assertEqual(self.counters()["failed_id_counts"]["A"], lineage - 1)
        self.assertFalse(below)
        at = self.run_fail_once(batch_block(rounds=0, counts={"A": lineage - 1}))
        self.assertEqual(self.counters()["failed_id_counts"]["A"], lineage)
        self.assertTrue(at)

    def test_hard_cap_is_judged_one_below_and_at_the_value_of_next_action(self):
        _lineage, hard = self.caps()
        self.assertGreaterEqual(hard, 2)
        below = self.run_fail_once(batch_block(rounds=hard - 2))
        self.assertEqual(self.counters()["rounds"], hard - 1)
        self.assertFalse(below)
        at = self.run_fail_once(batch_block(rounds=hard - 1))
        self.assertEqual(self.counters()["rounds"], hard)
        self.assertTrue(at)

    def copy_plugin_tree(self, lineage, hard):
        """A copy of the three files the script reads, with next-action.py's
        cap constants changed."""
        root = self.tmp / "plugin-copy" / "em-workflow"
        (root / "scripts").mkdir(parents=True)
        (root / "hooks").mkdir()
        source = NEXT_ACTION.read_text(encoding="utf-8")
        for name, value in (("LINEAGE_CAP", lineage), ("HARD_CAP", hard)):
            source, count = re.subn(
                r"^%s = \d+$" % name, "%s = %d" % (name, value), source, flags=re.M
            )
            self.assertEqual(count, 1, name)
        (root / "scripts" / NEXT_ACTION.name).write_text(source, encoding="utf-8")
        shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
        shutil.copy(BOUNDED_YAML, root / "scripts" / BOUNDED_YAML.name)
        shutil.copy(GUARD, root / "hooks" / GUARD.name)
        return root

    def test_the_script_follows_the_cap_constants_of_the_next_action_beside_it(self):
        root = self.copy_plugin_tree(lineage=4, hard=6)
        copy = root / "scripts" / SCRIPT.name
        self.put(workflow_text(batch=""))
        # The same id four times: the lineage cap is the fourth, not the second.
        results = [
            self.record_ok("fail", [], [{"id": "A", "category": "spec"}],
                           mode="batch", script=copy)
            for _ in range(4)
        ]
        self.assertEqual(results, [False, False, False, True])
        # New ids each round: the hard cap is the sixth round, not the third.
        self.put(workflow_text(batch=""))
        results = [
            self.record_ok("fail", [], [{"id": "N-%d" % n, "category": "spec"}],
                           mode="batch", script=copy)
            for n in range(6)
        ]
        self.assertEqual(results, [False] * 5 + [True])

    def test_the_source_assigns_no_integer_literal_to_a_cap_name(self):
        self.assertEqual(
            find_cap_literals(SCRIPT.read_text(encoding="utf-8")), []
        )

    def test_the_cap_literal_scan_detects_a_forged_literal(self):
        self.assertEqual(find_cap_literals("LINEAGE_CAP = 2\n"), ["LINEAGE_CAP"])
        self.assertEqual(find_cap_literals("hard_cap: int = 3\n"), ["hard_cap"])
        self.assertEqual(find_cap_literals("hard_cap = module.HARD_CAP\n"), [])
        self.assertEqual(find_cap_literals("limit = 2\n"), [])

    def test_the_category_set_equals_the_vocabulary_of_the_schema_section(self):
        lines = SCHEMA_DOC.read_text(encoding="utf-8").splitlines()
        start = lines.index(CATEGORY_HEADING)
        values = []
        for line in lines[start + 1:]:
            if line.startswith("## "):
                break
            match = re.match(r"- `([a-z]+)`", line)
            if match:
                values.append(match.group(1))
            elif values and line.strip():
                break
        self.assertEqual(len(values), 7, values)
        module = load_module("verify_record_for_vocabulary_test", SCRIPT)
        self.assertEqual(sorted(module.CATEGORIES), sorted(values))
        self.assertEqual(len(set(module.CATEGORIES)), len(module.CATEGORIES))


# --- AC-5 ----------------------------------------------------------------------


class TestRejections(RecordCase):
    """AC-5 (TS-8, TM-2): each rejection on its own; a non-zero exit and
    workflow.yaml byte-identical."""

    def test_a_category_outside_the_seven_values(self):
        for category in ("", "Spec", "SPEC", "other", "spec ", "deferred", None, 5):
            with self.subTest(category=category):
                self.reject(failed=[{"id": "SC-1", "category": category}])

    def test_a_missing_category(self):
        self.reject(failed=[{"id": "SC-1"}])

    def test_an_id_outside_the_token_format_in_either_list(self):
        for bad in ("", "-lead", ".lead", "_lead", "has space", "slash/inside",
                    "x" * 65, "日本語", "tab\tid", "trail\n", 5, None, ["a"]):
            leaked = [bad] if isinstance(bad, str) and len(bad) > 1 else []
            with self.subTest(id=bad, where="passed_ids"):
                self.reject(result="pass", passed=[bad], failed=[], leaked=leaked)
            with self.subTest(id=bad, where="failed_items"):
                self.reject(failed=[{"id": bad, "category": "spec"}], leaked=leaked)

    def test_a_longest_id_and_the_first_character_classes_are_accepted(self):
        self.put(workflow_text())
        ids = ["x" * 64, "0lead", "A", "a.b_c-d"]
        self.record_ok("pass", ids, [], mode="batch")
        self.assertEqual(verify_entry(self.stored_doc())["passed_ids"], ids)

    def test_a_duplicate_id_within_a_list(self):
        self.reject(result="pass", passed=["A", "A"], failed=[])
        self.reject(failed=[
            {"id": "A", "category": "spec"},
            {"id": "A", "category": "security"},
        ])

    def test_an_id_in_both_lists(self):
        self.reject(passed=["SC-1"], failed=[SC1])

    def test_a_pass_with_failed_items(self):
        self.reject(result="pass", failed=[SC1])

    def test_a_fail_without_failed_items(self):
        self.reject(result="fail", passed=["TS-1"], failed=[])

    def test_a_note_with_a_line_break(self):
        for note in ("a\nb", "a\rb", "a\r\nb", "a b", "a\u0085b", "\n"):
            with self.subTest(note=note):
                self.reject(failed=[{"id": "SC-1", "category": "spec", "note": note}])

    def test_a_note_that_is_not_a_string(self):
        for note in (5, None, ["x"], {"a": 1}, True):
            with self.subTest(note=note):
                self.reject(failed=[{"id": "SC-1", "category": "spec", "note": note}])

    def test_an_unknown_member_in_the_items_object(self):
        self.reject(items_text=json.dumps(
            {"passed_ids": [], "failed_items": [SC1], "extra": 1}
        ))

    def test_an_unknown_member_in_a_failed_item(self):
        self.reject(failed=[dict(SC1, severity="high")])

    def test_a_missing_member_in_the_items_object(self):
        self.reject(items_text=json.dumps({"passed_ids": []}))
        self.reject(items_text=json.dumps({"failed_items": [SC1]}))

    def test_items_that_are_not_the_expected_json_shapes(self):
        for label, text in (
            ("not-json", "{not json"),
            ("empty", ""),
            ("list", "[]"),
            ("passed-not-list", json.dumps({"passed_ids": "A", "failed_items": [SC1]})),
            ("failed-not-list", json.dumps({"passed_ids": [], "failed_items": "A"})),
            ("entry-not-object", json.dumps({"passed_ids": [], "failed_items": ["A"]})),
            ("duplicate-key", '{"passed_ids": [], "passed_ids": [], "failed_items": []}'),
        ):
            with self.subTest(items=label):
                self.reject(items_text=text)

    def test_a_workflow_that_does_not_parse(self):
        for label, text in (
            ("broken", "workflow: [\n"),
            ("two-documents", "a: 1\n---\nb: 2\n"),
            ("object-tag", "workflow: !!python/object/apply:os.getcwd []\n"),
            ("not-a-mapping", "- a\n- b\n"),
            ("empty", ""),
            ("invalid-utf8", b"workflow: [\x80\x81]\n"),
        ):
            with self.subTest(workflow=label):
                self.reject(workflow=text)

    def test_a_workflow_without_a_single_verify_entry(self):
        two = workflow_text(verify=VERIFY_BLOCK + VERIFY_BLOCK)
        none = workflow_text(verify="")
        no_list = "schema_version: 1\nfeature: demo\n"
        for label, text in (("two", two), ("none", none), ("no-workflow-list", no_list)):
            with self.subTest(workflow=label):
                self.reject(workflow=text)

    def test_a_missing_workflow_file(self):
        self.write_items([], [SC1])
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assert_failure(proc, 1)

    def test_ill_typed_counters_in_either_mode(self):
        cases = (
            ("round-string", workflow_text(verify=verify_block(round_value="'2'"))),
            ("round-bool", workflow_text(verify=verify_block(round_value="true"))),
            ("round-negative", workflow_text(verify=verify_block(round_value="-1"))),
            ("round-float", workflow_text(verify=verify_block(round_value="1.5"))),
            ("batch-scalar", workflow_text(batch="\nbatch: 3\n")),
            ("batch-list", workflow_text(batch="\nbatch: [1]\n")),
            ("verify-rework-list", workflow_text(batch="\nbatch:\n  verify_rework: [1]\n")),
            ("verify-rework-scalar", workflow_text(batch="\nbatch:\n  verify_rework: x\n")),
            ("rounds-string", workflow_text(batch=batch_block(rounds="three"))),
            ("rounds-bool", workflow_text(batch=batch_block(rounds="true"))),
            ("rounds-negative", workflow_text(batch=batch_block(rounds="-1"))),
            ("counts-list", workflow_text(
                batch="\nbatch:\n  verify_rework:\n    rounds: 0\n    failed_id_counts: [A]\n")),
            ("counts-string-value", workflow_text(batch=batch_block(counts={"A": "x"}))),
            ("counts-bool-value", workflow_text(batch=batch_block(counts={"A": "true"}))),
            ("counts-negative-value", workflow_text(batch=batch_block(counts={"A": "-1"}))),
            ("counts-int-key", workflow_text(batch=batch_block(counts={"7": 1}))),
        )
        for label, text in cases:
            for mode in ("interactive", "batch"):
                with self.subTest(case=label, mode=mode):
                    self.reject(workflow=text, mode=mode)

    def test_a_valid_workflow_and_valid_items_still_succeed(self):
        # A valid workflow and valid items still succeed: the rejections above
        # come from the one defect each case holds.
        self.put(workflow_text())
        self.assertFalse(self.record_ok("fail", ["TS-1"], [SC1], mode="batch"))


# --- AC-6 ----------------------------------------------------------------------


class TestPreservation(RecordCase):
    """AC-6 (TM-2): only the edited ranges change, and every emitted value
    reads back as the same string."""

    def test_every_line_outside_the_edited_ranges_is_byte_identical(self):
        self.put(workflow_text())
        self.record_ok("fail", ["TS-1"], [SC1], mode="batch")
        verify_after = (
            "- id: verify\n"
            "  status: failed   # status stays\n"
            "  result: fail\n"
            "  round: 1\n"
            "  passed_ids:\n"
            "  - TS-1\n"
            "  failed_items:\n"
            "  - id: SC-1\n"
            "    category: spec\n"
            "    note: boom\n"
            + COMMIT_LINE +
            "  # comment after the members\n"
        )
        batch_after = (
            "\n"
            "batch:\n"
            "  review_rework_count: 0\n"
            "  # comment inside batch\n"
            "  verify_rework:\n"
            "    rounds: 1\n"
            "    failed_id_counts:\n"
            "      SC-1: 1\n"
            "  infra_resume:\n"
            "    rounds: 0\n"
            "    cap: 2\n"
        )
        self.assertEqual(self.stored_text(), workflow_text(verify_after, batch_after))

    def test_a_batch_block_that_is_absent_is_added_at_the_end_of_the_file(self):
        self.put(workflow_text(batch=""))
        self.record_ok("fail", [], [SC1], mode="batch")
        verify_after = (
            "- id: verify\n"
            "  status: failed   # status stays\n"
            "  result: fail\n"
            "  round: 1\n"
            "  passed_ids: []\n"
            "  failed_items:\n"
            "  - id: SC-1\n"
            "    category: spec\n"
            "    note: boom\n"
            + COMMIT_LINE +
            "  # comment after the members\n"
        )
        batch_after = (
            "batch:\n"
            "  verify_rework:\n"
            "    rounds: 1\n"
            "    failed_id_counts:\n"
            "      SC-1: 1\n"
        )
        self.assertEqual(self.stored_text(), workflow_text(verify_after, batch_after))

    def test_a_file_without_a_final_newline_keeps_its_lines(self):
        text = workflow_text(batch="").rstrip("\n")
        self.put(text)
        self.record_ok("fail", [], [SC1], mode="batch")
        stored = self.stored_text()
        self.assertTrue(stored.startswith(HEAD))
        self.assertIn("# task comment\n", stored)
        doc = self.stored_doc()
        self.assertEqual(doc["batch"]["verify_rework"]["rounds"], 1)
        self.assertEqual(doc["review"], {"status": "completed"})

    def test_a_verify_entry_that_ends_the_file_without_a_final_newline(self):
        text = HEAD + "- id: verify\n  status: failed"
        self.put(text)
        self.record_ok("pass", ["TS-1"])
        self.assertTrue(self.stored_text().startswith(HEAD + "- id: verify\n  status: failed\n"))
        entry = verify_entry(self.stored_doc())
        self.assertEqual((entry["result"], entry["round"]), ("pass", 1))

    def test_an_indented_sequence_style_keeps_its_indentation(self):
        text = (
            "workflow:\n"
            "  - id: create-spec\n"
            "    status: completed\n"
            "  - id: verify\n"
            "    status: failed\n"
            "    result: null\n"
            "    round: 2\n"
            "    passed_ids:\n"
            "      - OLD\n"
            "    failed_items:\n"
            "      - id: X\n"
            "        category: spec\n"
            "  - id: retrospect\n"
            "    status: pending\n"
            "batch:\n"
            "    review_rework_count: 0\n"
        )
        self.put(text)
        self.record_ok("fail", [], [{"id": "SC-1", "category": "spec"}], mode="batch")
        self.assertEqual(
            self.stored_text(),
            "workflow:\n"
            "  - id: create-spec\n"
            "    status: completed\n"
            "  - id: verify\n"
            "    status: failed\n"
            "    result: fail\n"
            "    round: 3\n"
            "    passed_ids: []\n"
            "    failed_items:\n"
            "    - id: SC-1\n"
            "      category: spec\n"
            "    verified_commit: %s\n" % COMMIT
            +
            "  - id: retrospect\n"
            "    status: pending\n"
            "batch:\n"
            "    review_rework_count: 0\n"
            "    verify_rework:\n"
            "      rounds: 1\n"
            "      failed_id_counts:\n"
            "        SC-1: 1\n",
        )

    def test_a_block_scalar_note_in_the_old_failed_items_is_replaced_whole(self):
        old = (
            "\n"
            "  - id: OLD\n"
            "    category: spec\n"
            "    note: |\n"
            "      first line\n"
            "\n"
            "      third line\n"
            "\n"
            "  # comment after\n"
        )
        verify = (
            "- id: verify\n"
            "  status: failed\n"
            "  result: fail\n"
            "  round: 1\n"
            "  passed_ids: [OLD-1, OLD-2]\n"
            "  failed_items:" + old
        )
        self.put(workflow_text(verify=verify, batch=""))
        self.record_ok("fail", ["P-1"], [{"id": "SC-1", "category": "spec"}])
        expected = (
            "- id: verify\n"
            "  status: failed\n"
            "  result: fail\n"
            "  round: 2\n"
            "  passed_ids:\n"
            "  - P-1\n"
            "  failed_items:\n"
            "  - id: SC-1\n"
            "    category: spec\n"
            + COMMIT_LINE +
            "\n"
            "  # comment after\n"
        )
        self.assertEqual(self.stored_text(), workflow_text(verify=expected, batch=""))

    def test_multi_line_flow_values_are_replaced_whole(self):
        verify = (
            "- id: verify\n"
            "  status: failed\n"
            "  result: fail\n"
            "  round: 1\n"
            "  passed_ids: [\n"
            "    OLD-1,\n"
            "    OLD-2]\n"
            "  failed_items: [\n"
            "    {id: A, category: spec},\n"
            "    {id: B, category: spec}]\n"
            "  tail: kept\n"
        )
        self.put(workflow_text(verify=verify, batch=""))
        self.record_ok("pass", ["P-1"], [])
        expected = (
            "- id: verify\n"
            "  status: failed\n"
            "  result: pass\n"
            "  round: 2\n"
            "  passed_ids:\n"
            "  - P-1\n"
            "  failed_items: []\n"
            "  tail: kept\n"
            + COMMIT_LINE
        )
        self.assertEqual(self.stored_text(), workflow_text(verify=expected, batch=""))

    def test_yaml_significant_notes_read_back_as_the_same_strings(self):
        notes = [
            "a: b", "- leading dash", "'single' quoted", '"double" quoted',
            "# hash first", "text # hash inside", "status: failed", "key: value",
            "{flow}", "[1, 2]", "!tag", "&anchor", "*alias", "%directive", "@at",
            "`tick`", "| pipe", "> fold", "? question", "  leading spaces",
            "trailing spaces  ", "true", "null", "123", "", "日本語のメモ: 詳細",
            "tab\there", "ends with colon:", "--- doc", "... end", "a" * 300,
            "- id: forged note",
            " ".join(["word"] * 80),
        ]
        failed = [
            {"id": "N-%d" % n, "category": "spec", "note": note}
            for n, note in enumerate(notes)
        ]
        before_text = workflow_text()
        self.put(before_text)
        self.record_ok("fail", ["TS-1"], failed, mode="batch")
        before, after = self.parse(before_text, self.stored_text())
        self.assertEqual(verify_entry(after)["failed_items"], failed)
        long_note = " ".join(["word"] * 80)
        self.assertIn("    note: " + long_note + "\n", self.stored_text())
        expected = clone(before)
        verify_entry(expected).update(
            result="fail", round=1, passed_ids=["TS-1"], failed_items=failed,
            verified_commit=COMMIT,
        )
        expected["batch"]["verify_rework"] = {
            "rounds": 1,
            "failed_id_counts": {item["id"]: 1 for item in failed},
        }
        self.assertEqual(after, expected)

    def test_ids_that_look_like_other_scalars_read_back_as_strings(self):
        passed = ["123", "true", "1.5", "null", "Yes", "no"]
        failed_ids = ["0o7", "1e3", "0x1F", "2026-12-16", "off"]
        before_text = workflow_text()
        self.put(before_text)
        failed = [{"id": i, "category": "spec"} for i in failed_ids]
        self.record_ok("fail", passed, failed, mode="batch")
        doc = self.stored_doc()
        self.assertEqual(verify_entry(doc)["passed_ids"], passed)
        self.assertEqual(verify_entry(doc)["failed_items"], failed)
        self.assertEqual(
            doc["batch"]["verify_rework"]["failed_id_counts"],
            {i: 1 for i in failed_ids},
        )

    def test_an_edit_that_would_change_another_key_writes_nothing(self):
        # `*res` points at the anchor on the line the edit replaces: the edited
        # text would no longer read back as the intended document.
        verify = (
            "- id: verify\n"
            "  status: failed\n"
            "  result: &res null\n"
            "  round: 0\n"
            "  passed_ids: []\n"
            "  failed_items: []\n"
            "  mirror: *res\n"
        )
        self.put(workflow_text(verify=verify))
        before = self.stored()
        self.write_items([], [SC1])
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assert_failure(proc, 1)
        self.assertEqual(self.stored(), before)

    def test_a_verify_entry_in_flow_style_writes_nothing(self):
        verify = (
            "- {id: verify, status: failed, result: null, round: 0, "
            "passed_ids: [], failed_items: []}\n"
        )
        self.put(workflow_text(verify=verify))
        before = self.stored()
        self.write_items([], [SC1])
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assert_failure(proc, 1)
        self.assertEqual(self.stored(), before)

    def test_the_directory_holds_no_temporary_file_after_a_run(self):
        self.put(workflow_text())
        self.record_ok("fail", ["TS-1"], [SC1], mode="batch")
        self.assertEqual(sorted(os.listdir(self.tmp)), ["items.json", "workflow.yaml"])

    def test_the_file_mode_is_kept(self):
        self.put(workflow_text())
        os.chmod(self.workflow, 0o640)
        self.record_ok("fail", ["TS-1"], [SC1], mode="batch")
        self.assertEqual(os.stat(self.workflow).st_mode & 0o777, 0o640)


# --- AC-7 ----------------------------------------------------------------------


class TestForbiddenContent(RecordCase):
    """AC-7 (TM-1): the doc-redaction check on the text about to be written."""

    def refuse(self, note):
        self.put(workflow_text())
        before = self.stored()
        self.write_items([], [{"id": "SC-1", "category": "spec", "note": note}])
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, "forbidden-content: failed_items\n")
        self.assertEqual(self.stored(), before)

    def test_a_notion_url_in_a_note_is_refused(self):
        for url in (
            "https://www.notion.so/workspace/Page-0123456789abcdef",
            "http://notion.site/Page",
            "https://acme.notion.com/x",
        ):
            with self.subTest(url=url):
                self.refuse("see " + url)

    def test_a_path_under_the_home_directory_in_a_note_is_refused(self):
        self.refuse("log at " + PLACEHOLDER_HOME + "/work/out.txt")
        self.refuse(PLACEHOLDER_HOME)

    def test_a_note_with_neither_is_written(self):
        self.put(workflow_text())
        self.record_ok(
            "fail", [],
            [{"id": "SC-1", "category": "spec", "note": "see /opt/data/out.txt and docs/x.md"}],
            mode="batch",
        )
        self.assertEqual(
            verify_entry(self.stored_doc())["failed_items"][0]["note"],
            "see /opt/data/out.txt and docs/x.md",
        )

    def test_a_refused_write_leaves_the_counters_alone_too(self):
        self.put(workflow_text())
        before = self.stored()
        self.write_items([], [{"id": "SC-1", "category": "spec",
                               "note": "https://www.notion.so/x"}])
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assertEqual(proc.stderr, "forbidden-content: failed_items\n")
        self.assertEqual(self.stored(), before)
        self.assertEqual(self.counters(), {"rounds": 0, "failed_id_counts": {}})


class TestFailureSurface(RecordCase):
    """AC-7 (NFR2, NFR3, NFR4): argument errors exit 2, other failures exit 1,
    stdout stays empty, and the one stderr line holds no input value."""

    def usage(self, args):
        self.put(workflow_text())
        before = self.stored()
        self.write_items([], [SC1])
        proc = self.run_script(args)
        self.assert_failure(proc, 2)
        self.assertTrue(proc.stderr.startswith("usage"), proc.stderr)
        self.assertEqual(self.stored(), before)

    def full(self):
        return self.arguments("fail", "batch")

    def test_no_arguments(self):
        self.usage([])

    def test_a_missing_required_option(self):
        for name in ("--workflow", "--result", "--items", "--mode",
                     "--verified-commit"):
            with self.subTest(option=name):
                args = self.full()
                index = args.index(name)
                self.usage(args[:index] + args[index + 2:])

    def test_a_value_outside_its_vocabulary(self):
        for name, value in (("--result", "maybe"), ("--mode", "both"), ("--result", "PASS")):
            with self.subTest(option=name, value=value):
                args = self.full()
                args[args.index(name) + 1] = value
                self.usage(args)
                proc = self.run_script(args)
                self.assertNotIn(value, proc.stderr)

    def test_an_unknown_option_and_a_stray_argument(self):
        self.usage(self.full() + ["--bogus", "x"])
        self.usage(self.full() + ["stray"])

    def test_a_repeated_option(self):
        self.usage(self.full() + ["--mode", "interactive"])

    def test_an_option_without_a_value(self):
        self.usage(self.full()[:-1])

    def test_a_repeated_verified_commit_is_refused(self):
        self.usage(self.full() + ["--verified-commit", COMMIT])

    def test_an_abbreviated_option_is_not_accepted(self):
        args = self.full()
        args[args.index("--workflow")] = "--workf"
        self.usage(args)

    def test_other_failures_exit_one_and_name_no_input_value(self):
        proc = self.reject(failed=[{"id": "SC-1", "category": "no-such-category-value"}],
                           leaked=["no-such-category-value", "SC-1"])
        self.assertEqual(proc.returncode, 1)
        proc = self.reject(workflow="workflow: [\n")
        self.assertEqual(proc.returncode, 1)

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() != 0,
                         "a directory without write permission stops no root process")
    def test_a_failed_write_leaves_the_file_and_the_directory_unchanged(self):
        self.put(workflow_text())
        before = self.stored()
        self.write_items([], [SC1])
        names = sorted(os.listdir(self.tmp))
        os.chmod(self.tmp, 0o555)
        self.addCleanup(os.chmod, self.tmp, 0o755)
        proc = self.run_script(self.arguments("fail", "batch"))
        self.assert_failure(proc, 1)
        self.assertEqual(sorted(os.listdir(self.tmp)), names)
        self.assertEqual(self.stored(), before)


class TestNoBytecode(RecordCase):
    """AC-7 (NFR6): the script loads next-action.py and the doc-redaction guard
    without writing a `__pycache__` under em-workflow/."""

    def test_a_run_that_loads_both_files_writes_no_bytecode(self):
        self.put(workflow_text())
        before = listing(PLUGIN_DIR)
        self.assertFalse(self.record_ok("fail", ["TS-1"], [SC1, dict(SC1, id="SC-2")],
                                        mode="batch", bytecode=True))
        self.assertEqual(listing(PLUGIN_DIR), before)

    def test_a_run_in_a_fresh_copy_leaves_no_pycache(self):
        root = self.tmp / "fresh" / "em-workflow"
        (root / "scripts").mkdir(parents=True)
        (root / "hooks").mkdir()
        shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
        shutil.copy(BOUNDED_YAML, root / "scripts" / BOUNDED_YAML.name)
        shutil.copy(NEXT_ACTION, root / "scripts" / NEXT_ACTION.name)
        shutil.copy(GUARD, root / "hooks" / GUARD.name)
        before = listing(root)
        self.put(workflow_text())
        self.assertFalse(self.record_ok(
            "fail", ["TS-1"], [SC1], mode="batch",
            script=root / "scripts" / SCRIPT.name, bytecode=True,
        ))
        self.assertEqual(listing(root), before)
        self.assertEqual(pycache_dirs(root), [])


# --- TS-15 --------------------------------------------------------------------


class TestWorkspaceRootIsItsRealPath(RecordCase):
    """AC-1, AC-2 (TS-15): the script refuses a path whose real path differs,
    so the fixtures are built under the real path of the temporary directory,
    also when the temporary directory is reached through a symbolic link."""

    def test_ts15_the_workspace_root_equals_its_real_path_under_a_linked_tmp(self):
        with tempdir_through_a_link(self) as target:
            self.setUp()
        self.assertEqual(str(self.tmp), os.path.realpath(self.tmp))
        self.assertTrue(str(self.tmp).startswith(target + os.sep), str(self.tmp))
        for path in (self.workflow, self.items):
            self.assertEqual(str(path), os.path.realpath(path))

    def test_ts15_a_record_succeeds_on_fixtures_built_under_a_linked_tmp(self):
        with tempdir_through_a_link(self):
            self.setUp()
            self.put(workflow_text())
            self.assertFalse(self.record_ok("pass", ["TS-1"]))
            entry = verify_entry(self.stored_doc())
        self.assertEqual(entry["round"], 1)
        self.assertEqual(entry["passed_ids"], ["TS-1"])


# --- task0009: the read-only form ----------------------------------------------


def next_action_caps():
    """(lineage cap, hard cap) as next-action.py defines them."""
    module = load_module("next_action_for_cap_status_tests", NEXT_ACTION)
    return module.LINEAGE_CAP, module.HARD_CAP


class CapStatusCase(RecordCase):
    """Helpers that run `--cap-status` against a fixture workflow.yaml."""

    def status_args(self):
        return ["--cap-status", "--workflow", str(self.workflow)]

    def status_run(self, args=None, script=SCRIPT, bytecode=False):
        return self.run_script(
            self.status_args() if args is None else args, script, bytecode)

    def status(self, batch=None, script=SCRIPT, bytecode=False, text=None):
        """Run the read-only form on the fixture and require success: exit 0,
        no stderr, exactly the one stdout object, and workflow.yaml and its
        directory unchanged. Returns `cap_reached`."""
        self.put(workflow_text() if text is None and batch is None
                 else (workflow_text(batch=batch) if text is None else text))
        before = self.stored()
        names = listing(self.tmp)
        proc = self.status_run(script=script, bytecode=bytecode)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        payload = json.loads(proc.stdout)
        self.assertEqual(list(payload), ["cap_reached"])
        self.assertIsInstance(payload["cap_reached"], bool)
        self.assertEqual(proc.stdout, json.dumps(payload) + "\n")
        self.assertEqual(self.stored(), before)
        self.assertEqual(listing(self.tmp), names)
        return payload["cap_reached"]

    def plugin_copy(self, next_action_source=None, name="plugin-copy"):
        """A copy of the files the read-only form reads: verify-record.py, the
        common module bounded_yaml.py and next-action.py (replaced by
        NEXT_ACTION_SOURCE when given). The
        doc-redaction guard is left out: a read-only run has no use for it."""
        root = self.tmp / name / "em-workflow"
        (root / "scripts").mkdir(parents=True)
        shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
        shutil.copy(BOUNDED_YAML, root / "scripts" / BOUNDED_YAML.name)
        source = (NEXT_ACTION.read_text(encoding="utf-8")
                  if next_action_source is None else next_action_source)
        (root / "scripts" / NEXT_ACTION.name).write_text(source, encoding="utf-8")
        return root / "scripts" / SCRIPT.name

    def usage_refusal(self, args):
        self.put(workflow_text())
        before = self.stored()
        names = listing(self.tmp)
        proc = self.run_script(args)
        self.assert_failure(proc, 2)
        self.assertTrue(proc.stderr.startswith("usage"), proc.stderr)
        self.assertEqual(self.stored(), before)
        self.assertEqual(listing(self.tmp), names)
        return proc


class TestCapStatusValues(CapStatusCase):
    """AC-1 (TS-13): the value on counters below and at each cap."""

    def test_a_document_without_verify_rework_is_not_at_a_cap(self):
        self.assertFalse(self.status(batch=""))
        self.assertFalse(self.status(batch="\nbatch:\n  review_rework_count: 0\n"))
        self.assertFalse(self.status(batch="\nbatch:\n"))
        self.assertFalse(self.status(batch="\nbatch: {}\n"))

    def test_zero_counters_are_not_at_a_cap(self):
        self.assertFalse(self.status(batch=batch_block(rounds=0)))
        self.assertFalse(self.status())

    def test_counters_below_both_caps_are_false(self):
        lineage, hard = next_action_caps()
        self.assertGreaterEqual(lineage, 2)
        self.assertGreaterEqual(hard, 2)
        batch = batch_block(
            rounds=hard - 1, counts={"A": lineage - 1, "B": lineage - 1})
        self.assertFalse(self.status(batch=batch))

    def test_a_count_at_the_lineage_cap_is_true(self):
        lineage, _hard = next_action_caps()
        self.assertTrue(self.status(batch=batch_block(rounds=0, counts={"A": lineage})))
        self.assertTrue(self.status(
            batch=batch_block(rounds=0, counts={"A": 1, "B": lineage, "C": 0})))

    def test_a_count_above_the_lineage_cap_is_true(self):
        lineage, _hard = next_action_caps()
        self.assertTrue(self.status(
            batch=batch_block(rounds=0, counts={"A": lineage + 3})))

    def test_rounds_at_the_hard_cap_is_true(self):
        _lineage, hard = next_action_caps()
        self.assertTrue(self.status(batch=batch_block(rounds=hard)))
        self.assertTrue(self.status(batch=batch_block(rounds=hard + 4)))

    def test_rounds_one_below_the_hard_cap_is_false(self):
        _lineage, hard = next_action_caps()
        self.assertFalse(self.status(batch=batch_block(rounds=hard - 1)))

    def test_a_counts_member_without_rounds_is_judged_too(self):
        lineage, _hard = next_action_caps()
        batch = "\nbatch:\n  verify_rework:\n    failed_id_counts:\n      A: %d\n" % lineage
        self.assertTrue(self.status(batch=batch))
        batch = "\nbatch:\n  verify_rework:\n    failed_id_counts:\n      A: 1\n"
        self.assertFalse(self.status(batch=batch))

    def test_the_verify_entry_is_not_read(self):
        # The read-only form judges the counters only: a document without a
        # single verify entry is still answered.
        lineage, _hard = next_action_caps()
        text = workflow_text(
            verify="", batch=batch_block(rounds=0, counts={"A": lineage}))
        self.assertTrue(self.status(text=text))


class TestCapStatusAgreesWithRecord(CapStatusCase):
    """AC-2 (TS-13, NFR5): after a batch `fail` record the read-only form
    returns the value the record call printed."""

    def fail_and_compare(self, ids):
        printed = self.record_ok(
            "fail", [], [{"id": i, "category": "spec"} for i in ids], mode="batch")
        self.assertEqual(self.status(text=self.stored_text()), printed)
        return printed

    def test_a_first_failure(self):
        self.put(workflow_text(batch=""))
        self.assertFalse(self.fail_and_compare(["A"]))

    def test_a_repeated_id(self):
        self.put(workflow_text(batch=""))
        self.assertFalse(self.fail_and_compare(["A"]))
        self.assertTrue(self.fail_and_compare(["A"]))

    def test_a_third_round_of_new_ids(self):
        self.put(workflow_text(batch=""))
        self.assertFalse(self.fail_and_compare(["A"]))
        self.assertFalse(self.fail_and_compare(["B"]))
        self.assertTrue(self.fail_and_compare(["C"]))

    def test_several_ids_in_one_round(self):
        self.put(workflow_text())
        self.assertFalse(self.fail_and_compare(["A", "B"]))
        self.assertTrue(self.fail_and_compare(["B", "C"]))


class TestCapStatusSharedDecision(CapStatusCase):
    """AC-2 (NFR5): the decision is next-action.py's `verify_cap_reached`;
    verify-record.py holds no cap value or comparison for this form."""

    FORCE_OPPOSITE = (
        "\n\n_original_verify_cap_reached = verify_cap_reached\n\n\n"
        "def verify_cap_reached(document):\n"
        "    return not _original_verify_cap_reached(document)\n"
    )

    def test_the_output_follows_a_function_forced_to_the_opposite_answer(self):
        lineage, hard = next_action_caps()
        copy = self.plugin_copy(
            NEXT_ACTION.read_text(encoding="utf-8") + self.FORCE_OPPOSITE)
        below = batch_block(rounds=0, counts={"A": lineage - 1})
        at_lineage = batch_block(rounds=0, counts={"A": lineage})
        at_hard = batch_block(rounds=hard)
        for label, batch, real in (
                ("below", below, False),
                ("lineage", at_lineage, True),
                ("hard", at_hard, True)):
            with self.subTest(case=label):
                self.assertEqual(self.status(batch=batch), real)
                self.assertEqual(self.status(batch=batch, script=copy), not real)

    def test_the_output_follows_a_function_forced_to_each_constant_answer(self):
        for answer in (True, False):
            with self.subTest(answer=answer):
                copy = self.plugin_copy(
                    NEXT_ACTION.read_text(encoding="utf-8")
                    + "\n\ndef verify_cap_reached(document):\n    return %r\n" % answer,
                    name="constant-%s" % answer)
                self.assertEqual(self.status(batch=batch_block(rounds=0), script=copy), answer)

    def test_the_output_follows_the_cap_constants_of_the_next_action_beside_it(self):
        source = NEXT_ACTION.read_text(encoding="utf-8")
        for name, value in (("LINEAGE_CAP", 4), ("HARD_CAP", 6)):
            source, count = re.subn(
                r"^%s = \d+$" % name, "%s = %d" % (name, value), source, flags=re.M)
            self.assertEqual(count, 1, name)
        copy = self.plugin_copy(source)
        # Two of the same id: the live lineage cap, not the copy's fourth.
        self.assertTrue(self.status(batch=batch_block(counts={"A": 2})))
        self.assertFalse(self.status(batch=batch_block(counts={"A": 2}), script=copy))
        self.assertTrue(self.status(batch=batch_block(counts={"A": 4}), script=copy))
        # Three rounds: the live hard cap, not the copy's sixth.
        self.assertTrue(self.status(batch=batch_block(rounds=3)))
        self.assertFalse(self.status(batch=batch_block(rounds=3), script=copy))
        self.assertTrue(self.status(batch=batch_block(rounds=6), script=copy))

    def test_the_source_calls_the_decision_function_of_next_action(self):
        # The record form keeps its own comparison of the counters it just
        # updated; the read-only form calls the function of next-action.py.
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("verify_cap_reached", source)


class TestCapStatusUsage(CapStatusCase):
    """AC-3 (TS-13, NFR4): argument errors exit 2 with `usage` and at most an
    option name; the record form's required options are unchanged."""

    def test_the_form_without_other_options_is_accepted(self):
        self.assertFalse(self.status())

    def test_the_option_order_does_not_matter(self):
        self.put(workflow_text())
        proc = self.run_script(["--workflow", str(self.workflow), "--cap-status"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), {"cap_reached": False})

    def test_each_record_option_given_with_the_flag_is_refused(self):
        self.write_items([], [SC1])
        extras = (
            ("--result", ["--result", "fail"]),
            ("--items", ["--items", str(self.items)]),
            ("--mode", ["--mode", "batch"]),
            ("--verified-commit", ["--verified-commit", COMMIT]),
        )
        for name, extra in extras:
            with self.subTest(option=name):
                proc = self.usage_refusal(self.status_args() + extra)
                self.assertEqual(proc.stderr, "usage: %s\n" % name)

    def test_all_record_options_with_the_flag_are_refused(self):
        self.write_items([], [SC1])
        self.usage_refusal(self.status_args() + self.arguments("fail", "batch")[2:])
        self.usage_refusal(["--cap-status"] + self.arguments("fail", "batch"))

    def test_the_flag_given_twice_is_refused(self):
        proc = self.usage_refusal(self.status_args() + ["--cap-status"])
        self.assertEqual(proc.stderr, "usage: --cap-status\n")
        self.usage_refusal(["--cap-status", "--cap-status", "--workflow", str(self.workflow)])

    def test_a_value_after_the_flag_is_refused(self):
        self.usage_refusal(["--cap-status", "x", "--workflow", str(self.workflow)])
        self.usage_refusal(["--workflow", str(self.workflow), "--cap-status", "x"])
        self.usage_refusal(["--workflow", str(self.workflow), "--cap-status", "true"])

    def test_the_flag_without_workflow_is_refused(self):
        proc = self.usage_refusal(["--cap-status"])
        self.assertEqual(proc.stderr, "usage: --workflow\n")

    def test_a_repeated_workflow_option_is_refused(self):
        self.usage_refusal(self.status_args() + ["--workflow", str(self.workflow)])

    def test_an_unknown_option_and_a_stray_argument_are_refused(self):
        self.usage_refusal(self.status_args() + ["--bogus", "x"])
        self.usage_refusal(self.status_args() + ["stray"])

    def test_an_abbreviated_flag_is_not_accepted(self):
        self.usage_refusal(["--cap", "--workflow", str(self.workflow)])
        self.usage_refusal(["--cap-stat", "--workflow", str(self.workflow)])

    def test_a_workflow_option_without_a_value_is_refused(self):
        self.usage_refusal(["--cap-status", "--workflow"])

    def test_the_record_form_still_requires_its_five_options(self):
        for name in ("--workflow", "--result", "--items", "--mode",
                     "--verified-commit"):
            with self.subTest(option=name):
                args = self.arguments("fail", "batch")
                index = args.index(name)
                self.usage_refusal(args[:index] + args[index + 2:])

    def test_no_stderr_value_names_the_input(self):
        proc = self.usage_refusal(["--cap-status", "--mode", "secret-value-9"])
        self.assertNotIn("secret-value-9", proc.stderr)


class TestCapStatusFailures(CapStatusCase):
    """AC-3 (TS-13, NFR4): every other failure exits 1 with one fixed code,
    nothing on stdout, nothing written."""

    def refuse(self, text, args=None, script=SCRIPT, expect=None):
        self.put(text)
        before = self.stored()
        names = listing(self.tmp)
        proc = self.status_run(args, script)
        self.assert_failure(proc, 1)
        self.assertEqual(self.stored(), before)
        self.assertEqual(listing(self.tmp), names)
        if expect is not None:
            self.assertTrue(proc.stderr.startswith(expect), proc.stderr)
        return proc

    def test_ill_typed_counters_exit_one(self):
        cases = (
            ("batch-scalar", workflow_text(batch="\nbatch: 3\n"), "workflow-invalid: batch"),
            ("batch-list", workflow_text(batch="\nbatch: [1]\n"), "workflow-invalid: batch"),
            ("verify-rework-list",
             workflow_text(batch="\nbatch:\n  verify_rework: [1]\n"),
             "workflow-invalid: verify_rework"),
            ("verify-rework-scalar",
             workflow_text(batch="\nbatch:\n  verify_rework: x\n"),
             "workflow-invalid: verify_rework"),
            ("rounds-string", workflow_text(batch=batch_block(rounds="three")),
             "workflow-invalid: rounds"),
            ("rounds-bool", workflow_text(batch=batch_block(rounds="true")),
             "workflow-invalid: rounds"),
            ("rounds-negative", workflow_text(batch=batch_block(rounds="-1")),
             "workflow-invalid: rounds"),
            ("rounds-float", workflow_text(batch=batch_block(rounds="1.5")),
             "workflow-invalid: rounds"),
            ("counts-list", workflow_text(
                batch="\nbatch:\n  verify_rework:\n    rounds: 0\n    failed_id_counts: [A]\n"),
             "workflow-invalid: failed_id_counts"),
            ("counts-scalar", workflow_text(
                batch="\nbatch:\n  verify_rework:\n    rounds: 0\n    failed_id_counts: 7\n"),
             "workflow-invalid: failed_id_counts"),
            ("counts-string-value", workflow_text(batch=batch_block(counts={"A": "x"})),
             "workflow-invalid: failed_id_counts"),
            ("counts-bool-value", workflow_text(batch=batch_block(counts={"A": "true"})),
             "workflow-invalid: failed_id_counts"),
            ("counts-negative-value", workflow_text(batch=batch_block(counts={"A": "-1"})),
             "workflow-invalid: failed_id_counts"),
            ("counts-int-key", workflow_text(batch=batch_block(counts={"7": 1})),
             "workflow-invalid: failed_id_counts"),
        )
        for label, text, code in cases:
            with self.subTest(case=label):
                self.refuse(text, expect=code + "\n")

    def test_a_workflow_that_does_not_parse_exits_one(self):
        for label, text in (
            ("broken", "workflow: [\n"),
            ("two-documents", "a: 1\n---\nb: 2\n"),
            ("object-tag", "workflow: !!python/object/apply:os.getcwd []\n"),
            ("not-a-mapping", "- a\n- b\n"),
            ("scalar", "just text\n"),
            ("empty", ""),
            ("invalid-utf8", b"workflow: [\x80\x81]\n"),
        ):
            with self.subTest(workflow=label):
                self.refuse(text, expect="workflow-invalid: --workflow\n")

    def test_a_missing_workflow_file_exits_one(self):
        proc = self.status_run()
        self.assert_failure(proc, 1)
        self.assertEqual(proc.stderr, "workflow-invalid: --workflow\n")
        self.assertFalse(self.workflow.exists())

    def test_a_symbolic_link_workflow_file_is_refused(self):
        target = self.tmp / "real-workflow.yaml"
        target.write_text(workflow_text(), encoding="utf-8")
        os.symlink(target, self.workflow)
        before = target.read_bytes()
        proc = self.status_run()
        self.assert_failure(proc, 1)
        self.assertEqual(proc.stderr, "workflow-invalid: --workflow\n")
        self.assertEqual(target.read_bytes(), before)
        self.assertTrue(os.path.islink(self.workflow))

    def test_a_workflow_file_in_a_symbolic_link_directory_is_refused(self):
        real = self.tmp / "real-dir"
        real.mkdir()
        (real / "workflow.yaml").write_text(workflow_text(), encoding="utf-8")
        link = self.tmp / "link-dir"
        os.symlink(real, link)
        before = (real / "workflow.yaml").read_bytes()
        proc = self.status_run(["--cap-status", "--workflow", str(link / "workflow.yaml")])
        self.assert_failure(proc, 1)
        self.assertEqual(proc.stderr, "workflow-invalid: --workflow\n")
        self.assertEqual((real / "workflow.yaml").read_bytes(), before)

    def test_next_action_that_cannot_be_loaded_gives_its_own_code(self):
        for label, source in (
            ("syntax-error", "def verify_cap_reached(document:\n"),
            ("raises-on-load", "raise RuntimeError('boom')\n"),
            ("exits-on-load", "import sys\nsys.exit(3)\n"),
            ("no-function", "LINEAGE_CAP = 2\nHARD_CAP = 3\n"),
            ("not-callable", "verify_cap_reached = 5\n"),
        ):
            with self.subTest(next_action=label):
                copy = self.plugin_copy(source, name="broken-" + label)
                proc = self.refuse(
                    workflow_text(), script=copy, expect="cap-constants-unavailable\n")
                self.assertEqual(proc.stderr, "cap-constants-unavailable\n")

    def test_a_missing_next_action_gives_its_own_code(self):
        copy = self.plugin_copy()
        os.unlink(copy.parent / NEXT_ACTION.name)
        self.refuse(workflow_text(), script=copy, expect="cap-constants-unavailable\n")

    def test_an_answer_that_is_not_a_boolean_gives_its_own_code(self):
        copy = self.plugin_copy(
            NEXT_ACTION.read_text(encoding="utf-8")
            + "\n\ndef verify_cap_reached(document):\n    return 'yes'\n")
        self.refuse(workflow_text(), script=copy, expect="cap-constants-unavailable\n")

    def test_a_function_that_fails_maps_to_workflow_invalid(self):
        for label, body in (
            ("raises", "raise Undecidable('next-action: /secret/path leaked')"),
            ("exits", "raise SystemExit('/secret/path leaked')"),
        ):
            with self.subTest(failure=label):
                copy = self.plugin_copy(
                    NEXT_ACTION.read_text(encoding="utf-8")
                    + "\n\ndef verify_cap_reached(document):\n    %s\n" % body,
                    name="failing-" + label)
                proc = self.refuse(
                    workflow_text(), script=copy, expect="workflow-invalid")
                self.assertNotIn("secret", proc.stderr)
                self.assertNotIn("Undecidable", proc.stderr)

    def test_a_failed_run_leaves_the_directory_without_a_temporary_file(self):
        self.refuse(workflow_text(batch="\nbatch: 3\n"))
        self.assertEqual(sorted(os.listdir(self.tmp)), ["workflow.yaml"])


class TestCapStatusNoBytecode(CapStatusCase):
    """AC-3, AC-6 (NFR2): the read-only form loads next-action.py without
    writing a `__pycache__` under em-workflow/."""

    def test_a_run_in_the_repository_writes_no_bytecode(self):
        before = listing(PLUGIN_DIR)
        self.assertTrue(self.status(batch=batch_block(rounds=3), bytecode=True))
        self.assertEqual(listing(PLUGIN_DIR), before)

    def test_a_run_in_a_fresh_copy_leaves_no_pycache(self):
        copy = self.plugin_copy(name="fresh")
        root = copy.parent.parent
        before = listing(root)
        self.assertTrue(self.status(
            batch=batch_block(rounds=3), script=copy, bytecode=True))
        self.assertEqual(listing(root), before)
        self.assertEqual(pycache_dirs(root), [])


# --- yaml-load-expansion-limits task0001 ----------------------------------------
#
# FR1, FR9, FR10, FR12; TS-1 to TS-3, TS-6, TS-7; TM-1 to TM-5, TM-7, TM-9: the
# workflow read of the update and of `--cap-status`, the composition that plans
# the line edits and the read-back of the edited text all go through the common
# module (em-workflow/scripts/bounded_yaml.py).

BOUNDED_SECONDS = 20
BOUNDED_MEMORY = 2 * 1024 * 1024 * 1024
# A run that accepts a document at a limit takes longer.
AT_LIMIT_SECONDS = 120
WORKFLOW_INVALID = "workflow-invalid: --workflow\n"

# A verify entry that already holds the five members the update writes, with
# the same shape the update writes them in: an update keeps the node totals.
SHAPED_VERIFY = (
    "- id: verify\n"
    "  status: failed\n"
    "  result: fail\n"
    "  round: 1\n"
    "  passed_ids:\n"
    "  - TS-1\n"
    "  failed_items:\n"
    "  - id: SC-1\n"
    "    category: spec\n"
    "    note: boom\n"
    + COMMIT_LINE
)
SC9 = {"id": "SC-9", "category": "spec", "note": "boom"}

_MODULES = {}


def module_named(key):
    """The common module ("common") or the script ("script") loaded once
    in-process; their limits and functions are read from them at test time."""
    if key not in _MODULES:
        path = BOUNDED_YAML if key == "common" else SCRIPT
        _MODULES[key] = load_module(f"_verify_record_test_{key}", path)
    return _MODULES[key]


def expanded_node_count(text):
    """The nodes of the document TEXT with every alias occurrence expanded."""
    count = 0
    pending = [module_named("common").compose_limited(text)]
    while pending:
        node = pending.pop()
        count += 1
        if isinstance(node.value, str):
            continue
        for item in node.value:
            if isinstance(item, tuple):
                pending.extend(item)
            else:
                pending.append(item)
    return count


def comment_padding(size):
    """Exactly SIZE bytes (SIZE at least 2) of one comment line."""
    return "#" + "x" * (size - 2) + "\n"


def circular_alias(elements=5000):
    return "loop: &a [" + ", ".join(["*a"] * elements) + "]\n"


def wide_alias(levels=4, width=5000):
    lines = ["l0: &l0 [" + ", ".join(["x"] * width) + "]"]
    for level in range(1, levels):
        lines.append(
            f"l{level}: &l{level} [" + ", ".join([f"*l{level - 1}"] * width) + "]"
        )
    return "\n".join(lines) + "\n"


def fan_out_two(levels=30):
    lines = ["l0: &l0 [x, x]"]
    for level in range(1, levels):
        lines.append(f"l{level}: &l{level} [*l{level - 1}, *l{level - 1}]")
    return "\n".join(lines) + "\n"


def merge_chain(levels=30):
    lines = ["m0: &m0 {k: 1}"]
    for level in range(1, levels):
        lines.append(f"m{level}: &m{level}\n  <<: [*m{level - 1}, *m{level - 1}]")
    return "\n".join(lines) + "\n"


ADVERSARIAL_MEMBERS = {
    "a circular alias of thousands of elements": circular_alias(),
    "multi-level wide aliases": wide_alias(),
    "fan-out-2 aliases over many levels": fan_out_two(),
    "a merge-key chain": merge_chain(),
}

MERGE_KEY_MEMBERS = {
    "one plain key": "first: &m {x: 1}\nsecond:\n  <<: *m\n",
    "an explicit tag": "extra: {!!merge '<<': {x: 1}}\n",
    "a list of aliases": "first: &m {x: 1}\nsecond:\n  <<: [*m, *m]\n",
    "a chain": merge_chain(8),
}


class CommonModuleCase(RecordCase):
    def document(self, extra="", size=None, verify=SHAPED_VERIFY):
        text = workflow_text(verify=verify) + extra
        if size is not None:
            text += comment_padding(size - len(text.encode("utf-8")))
        return text

    def update(self, timeout=BOUNDED_SECONDS, passed=("TS-9",), failed=(SC9,)):
        self.write_items(passed, list(failed))
        return self.run_script(
            self.arguments("fail", "interactive"),
            timeout=timeout,
            memory_limit=BOUNDED_MEMORY,
        )

    def cap_status(self, timeout=BOUNDED_SECONDS):
        return self.run_script(
            ["--cap-status", "--workflow", str(self.workflow)],
            timeout=timeout,
            memory_limit=BOUNDED_MEMORY,
        )

    def assert_refused_by_both(self, text):
        """The update and `--cap-status` both fail with the workflow read
        code inside the child limits, and workflow.yaml keeps its bytes and its
        directory its listing."""
        self.put(text)
        self.write_items(("TS-9",), [SC9])
        before = self.stored()
        names = listing(self.tmp)
        for label, run in (("update", self.update), ("--cap-status", self.cap_status)):
            with self.subTest(form=label):
                proc = run()
                self.assert_failure(proc, 1)
                self.assertEqual(proc.stderr, WORKFLOW_INVALID)
                self.assertEqual(self.stored(), before)
                self.assertEqual(listing(self.tmp), names)

    def assert_accepted_by_both(self, text):
        self.put(text)
        proc = self.cap_status(timeout=AT_LIMIT_SECONDS)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), {"cap_reached": False})
        proc = self.update(timeout=AT_LIMIT_SECONDS)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), {"cap_reached": False})
        self.assertIn("TS-9", self.stored_text())


class TestWorkflowIsReadThroughTheCommonModule(CommonModuleCase):
    """AC-3, AC-5, AC-6: the workflow read of the update and of
    `--cap-status`."""

    def test_ac3_adversarial_documents_are_refused_inside_the_child_limits(self):
        for label, members in ADVERSARIAL_MEMBERS.items():
            with self.subTest(document=label):
                self.assert_refused_by_both(self.document(members))

    def test_ac3_a_merge_key_is_refused(self):
        for label, members in MERGE_KEY_MEMBERS.items():
            with self.subTest(document=label):
                self.assert_refused_by_both(self.document(members))

    def test_ac2_a_quoted_merge_key_is_an_ordinary_string_key(self):
        self.assert_accepted_by_both(self.document("extra: {'<<': 1, \"<<\": 2}\n"))
        self.assertIn("'<<': 1", self.stored_text())

    def test_ac3_a_second_document_is_refused(self):
        self.assert_refused_by_both(self.document() + "---\nanother: 1\n")

    def test_ac5_fan_out_two_aliases_over_many_levels_are_refused_with_the_file_untouched(self):
        # 2 ** 30 expanded leaves: far beyond the node limit.
        self.assert_refused_by_both(self.document(fan_out_two(30)))

    def test_ac5_shared_structure_within_the_limits_is_updated_within_the_time_limit(self):
        levels = 14
        extra = fan_out_two(levels)
        self.assertLess(
            expanded_node_count(self.document(extra)), module_named("common").MAX_NODES
        )
        self.put(self.document(extra))
        proc = self.update()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), {"cap_reached": False})
        stored = self.stored_text()
        self.assertTrue(stored.endswith(extra))
        self.assertEqual(verify_entry(self.stored_doc())["passed_ids"], ["TS-9"])
        proc = self.cap_status()
        self.assertEqual(proc.returncode, 0, proc.stderr)

    # --- AC-6: exactly at each limit, and one over --------------------------

    def test_ac6_a_file_exactly_at_the_byte_limit_is_accepted_and_one_more_byte_is_not(self):
        limit_bytes = module_named("common").MAX_BYTES
        at_limit = self.document(size=limit_bytes)
        self.assertEqual(len(at_limit.encode("utf-8")), limit_bytes)
        self.assert_accepted_by_both(at_limit)
        self.assertEqual(len(self.stored()), limit_bytes)
        self.assert_refused_by_both(self.document(size=limit_bytes + 1))

    def test_ac6_a_file_exactly_at_the_depth_limit_is_accepted_and_one_more_level_is_not(self):
        # The root mapping is the first level; each list of `extra` adds one.
        lists = module_named("common").MAX_DEPTH - 1
        self.assert_accepted_by_both(
            self.document("extra: " + "[" * lists + "]" * lists + "\n")
        )
        self.assert_refused_by_both(
            self.document("extra: " + "[" * (lists + 1) + "]" * (lists + 1) + "\n")
        )

    def test_ac6_a_file_exactly_at_the_node_limit_is_accepted_and_one_more_node_is_not(self):
        limit_nodes = module_named("common").MAX_NODES
        base = expanded_node_count(self.document("extra: []\n"))
        items = limit_nodes - base

        def document(count):
            return self.document("extra: [" + ", ".join(["0"] * count) + "]\n")

        self.assertEqual(expanded_node_count(document(items)), limit_nodes)
        self.assert_accepted_by_both(document(items))
        self.assert_refused_by_both(document(items + 1))

    # --- FR10: the read-back of the edited text ------------------------------

    def test_ac5_an_edit_whose_read_back_exceeds_a_limit_is_edit_failed(self):
        limit_nodes = module_named("common").MAX_NODES
        verify = "- id: verify\n  status: failed\n  result: null\n  round: 0\n  passed_ids: []\n  failed_items: []\n"
        base = expanded_node_count(self.document("extra: []\n", verify=verify))
        items = limit_nodes - base
        text = self.document("extra: [" + ", ".join(["0"] * items) + "]\n", verify=verify)
        self.assertEqual(expanded_node_count(text), limit_nodes)
        self.put(text)
        proc = self.cap_status(timeout=AT_LIMIT_SECONDS)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.write_items(("TS-1",), [SC1])
        before = self.stored()
        names = listing(self.tmp)
        proc = self.update(timeout=AT_LIMIT_SECONDS, passed=("TS-1",), failed=(SC1,))
        self.assert_failure(proc, 1)
        self.assertEqual(proc.stderr, "edit-failed\n")
        self.assertEqual(self.stored(), before)
        self.assertEqual(listing(self.tmp), names)

    def test_ac5_the_read_back_of_an_edited_text_holding_a_merge_key_is_edit_failed(self):
        script = module_named("script")
        merged = "a: &m {x: 1}\nb:\n  <<: *m\n"
        # What a loader that expands merge keys would read from the text.
        expected = {"a": {"x": 1}, "b": {"x": 1}}
        with self.assertRaises(script.Failure) as caught:
            script.check_edited_text(merged, expected)
        self.assertEqual(caught.exception.line(), "edit-failed")

    def test_ac5_the_read_back_of_text_over_a_limit_is_edit_failed(self):
        script = module_named("script")
        levels = module_named("common").MAX_DEPTH + 1
        over = "[" * levels + "]" * levels
        # The very value a loader without the limit reads from that text.
        expected = []
        for _ in range(levels - 1):
            expected = [expected]
        with self.assertRaises(script.Failure) as caught:
            script.check_edited_text(over, expected)
        self.assertEqual(caught.exception.line(), "edit-failed")

    def test_ac5_the_read_back_of_a_text_that_equals_the_expectation_passes(self):
        script = module_named("script")
        self.assertIsNone(script.check_edited_text("a: [1, 2]\n", {"a": [1, 2]}))
        with self.assertRaises(script.Failure) as caught:
            script.check_edited_text("a: [1, 3]\n", {"a": [1, 2]})
        self.assertEqual(caught.exception.line(), "edit-failed")

    def test_ac5_the_composition_that_plans_the_edits_refuses_what_the_module_refuses(self):
        script = module_named("script")
        levels = module_named("common").MAX_DEPTH + 1
        text = workflow_text(verify=SHAPED_VERIFY)
        lines = text.splitlines(keepends=True)
        # The same document plans its edits ...
        script.plan_edits(text, lines, [("result", "fail")], None)
        # ... until it holds a nesting the module refuses.
        deep = text + "extra: " + "[" * levels + "]" * levels + "\n"
        with self.assertRaises(script.Failure) as caught:
            script.plan_edits(deep, deep.splitlines(keepends=True), [("result", "fail")], None)
        self.assertEqual(caught.exception.line(), "edit-failed")


# --- yaml-load-expansion-limits task0002 ----------------------------------------
#
# FR8, FR10, FR12, NFR3 to NFR5: the edit planning finds the last content line
# of a composed node once per plan however many alias references reach it, and
# the emission of one member is counted in bytes while it is written.

# A block scalar kept with its trailing blank lines, and the alias references
# to it: a last-line search repeated for every reference checks their product
# in lines.
ALIAS_REFERENCES = 20_000
KEPT_BLANK_LINES = 200_000
REPEATED_SEARCH_LINE_CHECKS = 4 * 10**9

# What a `--result pass` update of `TS-9` appends after the last member of a
# verify entry that holds none of the four members.
PASS_MEMBERS = (
    "  result: pass\n"
    "  round: 1\n"
    "  passed_ids:\n"
    "  - TS-9\n"
    "  failed_items: []\n"
    + COMMIT_LINE
)

# The mappings above the multi-line string of the in-process emissions (the
# emitter indents each continuation line by two columns per mapping), and the
# factor by which the emitted text of AC-3 exceeds the byte limit.
EMIT_NESTING = 60
AMPLIFICATION = 50


def shared_scalar_member(name):
    """A member of a verify entry (members at column 2) whose value is a block
    sequence: its first item anchors a literal block scalar kept with
    KEPT_BLANK_LINES trailing blank lines, ALIAS_REFERENCES items are alias
    references to it, and the last item is a plain scalar. The search of an
    aliased node returns the line where that node is written, so only a last
    item that is not an alias makes the end of the member the last content
    line of the entry."""
    return (
        f"  {name}:\n"
        "  - &kept |+\n"
        "    kept text\n"
        + "\n" * KEPT_BLANK_LINES
        + "  - *kept\n" * ALIAS_REFERENCES
        + "  - last\n"
    )


def multiline_string(lines, tail=""):
    """LINES lines of one character, TAIL added to the last line."""
    return "\n".join(["x"] * lines) + tail


def nested_under(depth, leaf):
    """LEAF as the value of DEPTH one-key mappings, one inside the other."""
    value = leaf
    for _ in range(depth):
        value = {"n": value}
    return value


def batch_with_references(references, depth, lines):
    """The `batch` value of the in-process emission: besides verify_rework a
    member `extra` that holds DEPTH nested mappings and, inside, REFERENCES
    references to one multi-line string."""
    text = multiline_string(lines)
    return {
        "verify_rework": {"rounds": 0, "failed_id_counts": {}},
        "extra": nested_under(depth, [text] * references),
    }


def flow_batch(references, depth, lines):
    """The `batch` member of a workflow.yaml in flow style that holds the same
    value: the first reference anchors the string, the others are aliases."""
    string = '"' + "\\n".join(["x"] * lines) + '"'
    items = ["&line " + string] + ["*line"] * (references - 1)
    value = "[" + ", ".join(items) + "]"
    for _ in range(depth):
        value = "{n: " + value + "}"
    return (
        "\nbatch: {verify_rework: {rounds: 0, failed_id_counts: {}}, extra: "
        + value + "}\n"
    )


class PieceRecorder:
    """The stream the emitter writes to: every piece is recorded and passed on
    to the stream the script handed over."""

    def __init__(self, inner):
        self.inner = inner
        self.pieces = []

    def write(self, piece):
        self.pieces.append(piece)
        return self.inner.write(piece)

    def flush(self):
        flush = getattr(self.inner, "flush", None)
        if flush is not None:
            flush()

    def sizes(self):
        return [len(piece.encode("utf-8", "surrogatepass")) for piece in self.pieces]


@contextlib.contextmanager
def observed_emission(script):
    """The emitter entry the script reaches (`yaml.safe_dump`) hands the piece
    recorders of every call it makes to the caller; the entry is put back on
    every exit. A call that gives the emitter no stream still returns its
    text, so a script that builds the whole text first is observed too."""
    recorders = []
    real = script.yaml.safe_dump

    def safe_dump(data, stream=None, **options):
        inner = io.StringIO() if stream is None else stream
        recorder = PieceRecorder(inner)
        recorders.append(recorder)
        real(data, recorder, **options)
        return inner.getvalue() if stream is None else None

    script.yaml.safe_dump = safe_dump
    try:
        yield recorders
    finally:
        script.yaml.safe_dump = real


def emitted_size(script, value):
    return len(script.emit("k", value).encode("utf-8"))


def sized_member(script, size):
    """A value that `script.emit("k", value)` writes as exactly SIZE bytes: a
    multi-line string EMIT_NESTING mappings deep, its line count taken from
    the growth the emitter shows per line and its last line padded."""
    two = emitted_size(script, nested_under(EMIT_NESTING, multiline_string(2)))
    three = emitted_size(script, nested_under(EMIT_NESTING, multiline_string(3)))
    four = emitted_size(script, nested_under(EMIT_NESTING, multiline_string(4)))
    per_line = three - two
    if four - three != per_line:
        raise AssertionError("the emitter's growth per line is not constant")
    lines = 2 + (size - two) // per_line
    pad = size - (two + (lines - 2) * per_line)
    return nested_under(EMIT_NESTING, multiline_string(lines, "y" * pad))


class TestSharedBlockScalarsAreSearchedOncePerPlan(CommonModuleCase):
    """AC-1, AC-2 (FR10, FR12, NFR4): the last content line of a shared block
    scalar is found once per edit plan."""

    def check_fixture(self, text):
        common = module_named("common")
        self.assertLessEqual(len(text.encode("utf-8")), common.MAX_BYTES)
        self.assertLessEqual(expanded_node_count(text), common.MAX_NODES)
        self.assertGreaterEqual(
            ALIAS_REFERENCES * KEPT_BLANK_LINES, REPEATED_SEARCH_LINE_CHECKS)

    def pass_update(self, text):
        self.check_fixture(text)
        self.put(text)
        self.write_items(("TS-9",), [])
        return self.run_script(
            self.arguments("pass", "interactive"),
            timeout=BOUNDED_SECONDS,
            memory_limit=BOUNDED_MEMORY,
        )

    def assert_updated_to(self, proc, expected):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(json.loads(proc.stdout), {"cap_reached": False})
        # Compared as a truth value: a mismatch of these texts is too long to
        # print as a diff.
        self.assertTrue(
            self.stored_text() == expected,
            "workflow.yaml differs from the text with exactly the intended changes",
        )

    def test_ac1_members_are_appended_after_a_sequence_of_references_to_one_kept_scalar(self):
        verify = "- id: verify\n  status: failed\n" + shared_scalar_member("extra")
        original = workflow_text(verify=verify)
        proc = self.pass_update(original)
        self.assert_updated_to(
            proc, workflow_text(verify=verify + PASS_MEMBERS))
        # The appended text holds the given values.
        entry = self.parse("- id: verify\n  status: failed\n" + PASS_MEMBERS)[0][0]
        self.assertEqual(entry["result"], "pass")
        self.assertEqual(entry["round"], 1)
        self.assertEqual(entry["passed_ids"], ["TS-9"])
        self.assertEqual(entry["failed_items"], [])

    def test_ac2_a_replaced_member_that_holds_the_references_is_replaced_whole(self):
        verify = (
            "- id: verify\n  status: failed\n  result: null\n  round: 0\n"
            "  passed_ids: []\n" + shared_scalar_member("failed_items")
        )
        proc = self.pass_update(workflow_text(verify=verify))
        self.assert_updated_to(
            proc,
            workflow_text(verify="- id: verify\n  status: failed\n" + PASS_MEMBERS),
        )


class TestEmissionIsCountedInBytesWhileItIsWritten(CommonModuleCase):
    """AC-3, AC-4 (FR8, NFR3): the emitter writes into a sink that refuses past
    the common byte limit, so indentation the per-reference count cannot see is
    counted too."""

    def test_ac3_a_batch_that_grows_through_continuation_indentation_is_edit_failed(self):
        script = module_named("script")
        common = module_named("common")
        limit = common.MAX_BYTES
        # The root, the batch, the nested mappings and the sequence reach the
        # depth limit: the deepest string gets the widest indentation.
        depth = common.MAX_DEPTH - 3
        lines = 1000
        string_bytes = 2 * lines - 1
        references = limit * 99 // 100 // string_bytes
        # What the emitter writes per reference, from the emitter itself.
        one = len(script.emit("batch", batch_with_references(1, depth, lines)))
        two = len(script.emit("batch", batch_with_references(2, depth, lines)))
        emitted = one + (references - 1) * (two - one)
        self.assertGreaterEqual(emitted, AMPLIFICATION * limit)
        # Counted once per reference, the strings stay within the limit.
        script.check_expanded_size(
            {"batch": batch_with_references(references, depth, lines)}, limit)

        text = workflow_text(
            verify=SHAPED_VERIFY, batch=flow_batch(references, depth, lines))
        self.assertLessEqual(len(text.encode("utf-8")), limit)
        self.assertLessEqual(expanded_node_count(text), common.MAX_NODES)
        self.put(text)
        self.write_items(("TS-9",), [SC9])
        before = self.stored()
        names = listing(self.tmp)
        # The child limits of the other adversarial runs, and half of the
        # address space: the emitted text does not fit into the half, so a
        # script that builds it first ends in internal-error there.
        for label, memory in (
            ("child limit", BOUNDED_MEMORY),
            ("half of the child limit", BOUNDED_MEMORY // 2),
        ):
            with self.subTest(address_space=label):
                proc = self.run_script(
                    self.arguments("fail", "batch"),
                    timeout=BOUNDED_SECONDS,
                    memory_limit=memory,
                )
                self.assert_failure(proc, 1)
                self.assertEqual(proc.stderr, "edit-failed\n")
                self.assertEqual(self.stored(), before)
                self.assertEqual(listing(self.tmp), names)

    def test_ac4_text_over_the_limit_is_refused_within_one_piece_past_the_limit(self):
        script = module_named("script")
        limit = module_named("common").MAX_BYTES
        value = sized_member(script, limit * 3 // 2)
        # The count of the strings of the value does not see the growth.
        script.check_expanded_size({"k": value}, limit)
        with observed_emission(script) as recorders:
            with self.assertRaises(script.Failure) as caught:
                script.emit("k", value)
        self.assertEqual(caught.exception.line(), "edit-failed")
        sizes = recorders[-1].sizes()
        self.assertGreater(sum(sizes), limit)
        # Only the last piece crossed the limit, and nothing came after it.
        self.assertLessEqual(sum(sizes[:-1]), limit)
        self.assertLessEqual(sum(sizes), limit + sizes[-1])

    def test_ac4_text_of_exactly_the_limit_is_returned_unchanged(self):
        script = module_named("script")
        limit = module_named("common").MAX_BYTES
        value = sized_member(script, limit)
        with observed_emission(script) as recorders:
            text = script.emit("k", value)
        self.assertEqual(len(text.encode("utf-8")), limit)
        recorder = recorders[-1]
        self.assertEqual(sum(recorder.sizes()), limit)
        self.assertTrue(
            text == "".join(recorder.pieces),
            "the returned text is not what the emitter wrote",
        )

    def test_ac4_text_one_byte_over_the_limit_is_refused(self):
        script = module_named("script")
        limit = module_named("common").MAX_BYTES
        value = sized_member(script, limit + 1)
        with observed_emission(script) as recorders:
            with self.assertRaises(script.Failure) as caught:
                script.emit("k", value)
        self.assertEqual(caught.exception.line(), "edit-failed")
        sizes = recorders[-1].sizes()
        self.assertLessEqual(sum(sizes[:-1]), limit)
        self.assertLessEqual(sum(sizes), limit + sizes[-1])


if __name__ == "__main__":
    unittest.main()
