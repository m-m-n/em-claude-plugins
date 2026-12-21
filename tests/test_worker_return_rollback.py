"""Tests of the `rollback` member of em-workflow/scripts/worker-return.py.

Covers AC-1 to AC-5 of feature-docs/worker-scope-verify-script/tasks/task0016.md
(FR4, FR5, FR6, NFR4; TS-12 to TS-15 and TS-29). `scope-verify.py compare`
reports a `rollback` list next to `violations` and `change_set`. The script
returns that list unchanged on every exit 0 (AC-1, AC-2) and refuses a compare
output whose `rollback` is missing or malformed with exit 2 (AC-3). AC-4 is
carried by the existing tests of tests/test_worker_return.py and
tests/test_worker_return_artifact_paths.py, which run unchanged except for the
member set of the output object. AC-5 is the absence of any trace in the
worktree and the module docstring.

The script runs as a child process and is never imported. `compare` is always
a stand-in that reports the `rollback` list the test chooses, so nothing here
depends on the real scope-verify.py producing one. The sandbox, the stand-in
siblings and the helpers are those of tests/test_worker_return.py.
"""

import ast
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_worker_return import (  # noqa: E402
    GONE,
    IMPL,
    NEW,
    SCRIPT,
    SPEC,
    SandboxCase,
    observed_entry,
    tree_state,
)

DIR = "feature-docs/example/"

# The list the stand-in compare reports: one item per `removal` value, sorted
# by path as compare sorts it.
ROLLBACK = [
    {"path": DIR + "A-TRACKED.md", "removal": "tracked"},
    {"path": DIR + "B-UNTRACKED.md", "removal": "untracked"},
    {"path": DIR + "C-STAGED.md", "removal": "staged"},
    {"path": DIR + "D-RETAIN.md", "removal": "retain"},
    {"path": DIR + "E-UNSTAGE.md", "removal": "unstage"},
    {"path": DIR + "F-NONE.md", "removal": "none"},
]
VIOLATIONS = [{"path": SPEC, "reason": "undeclared", "removal": "tracked"}]


def compare_output(rollback="absent", violations=(), head_moved=False, binding_changed=False):
    """The stdout of a stand-in compare. `rollback="absent"` leaves the member
    out; any other value is written as given. `binding_changed` is false by
    default; `binding_changed="absent"` leaves the member out and any other
    value is written as given."""
    violations = list(violations)
    output = {
        "ok": not violations,
        "head_moved": head_moved,
        "violations": violations,
        "change_set": [],
    }
    if binding_changed != "absent":
        output["binding_changed"] = binding_changed
    if rollback != "absent":
        output["rollback"] = rollback
    return json.dumps(output) + "\n"


def errors(*codes):
    return json.dumps(
        {
            "kind": "worker-result",
            "worker": "implementation-planner",
            "errors": [{"code": code, "message": f"{code} message"} for code in codes],
        }
    ) + "\n"


# ---------------------------------------------------------------------------
# AC-1: the list is returned unchanged for ok, stale and scope_violation
# ---------------------------------------------------------------------------


class TestAC1RollbackOnEveryVerdict(SandboxCase):
    def test_ac1_ok_returns_the_list_unchanged(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK, change_set=[observed_entry(sb.repo, IMPL)])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac1_ok_with_nothing_to_undo_returns_an_empty_list(self):
        sb = self.sandbox()
        sb.compare(rollback=[])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["rollback"], [])

    def test_ac1_the_list_is_returned_verbatim_in_its_order_with_every_member(self):
        sb = self.sandbox()
        verbatim = [
            {"path": DIR + "Z.md", "removal": "untracked", "extra": {"kept": [1, 2]}},
            {"path": DIR + "A.md", "removal": "tracked"},
        ]
        sb.compare(rollback=verbatim)
        self.assertEqual(sb.run_ok()["rollback"], verbatim)

    def test_ac1_stale_after_head_movement_returns_the_list(self):
        sb = self.sandbox()
        sb.compare(head_moved=True, rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["head_moved"])
        self.assertEqual(value["rollback"], ROLLBACK)
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac1_stale_after_head_movement_returns_the_violations_and_the_list(self):
        sb = self.sandbox()
        sb.compare(violations=VIOLATIONS, head_moved=True, rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["violations"], VIOLATIONS)
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac1_stale_after_an_input_digest_mismatch_returns_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.document["input_digest"] = "sha256:" + "9" * 64
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["input_digest_mismatch"])
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac1_every_other_reason_that_stops_the_run_returns_the_list(self):
        def self_write_failed(sb):
            sb.self_write(exit_code=2, stderr="refused")

        def validator_stale(sb):
            sb.stub("validate-worker-output.py", exit=1, stdout=errors("stale-input-digest"))
            sb.document["validator_args"] = {"kind": "worker-result"}

        def recheck_mismatch(sb):
            sb.write(IMPL, "plan v1\n")
            sb.compare(
                rollback=ROLLBACK,
                change_set=[observed_entry(sb.repo, IMPL)],
                after=[{"op": "write", "path": str(sb.repo / IMPL), "text": "plan v2\n"}],
            )
            sb.self_write([IMPL])

        def recheck_cannot_run(sb):
            sb.compare(rollback=ROLLBACK, change_set=[observed_entry(sb.repo, SPEC)])
            sb.self_write([IMPL])

        for reason, arrange in (
            ("self_write_digest_failed", self_write_failed),
            ("validator_stale_input_digest", validator_stale),
            ("recheck_mismatch", recheck_mismatch),
            ("recheck_cannot_run", recheck_cannot_run),
        ):
            with self.subTest(reason):
                sb = self.sandbox()
                sb.compare(rollback=ROLLBACK)
                arrange(sb)
                value = sb.run_ok()
                self.assertEqual(value["verdict"], "stale")
                self.assertEqual(value["stale_reasons"], [reason])
                self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac1_scope_violation_returns_the_violations_and_the_list(self):
        sb = self.sandbox()
        sb.compare(violations=VIOLATIONS, rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "scope_violation")
        self.assertEqual(value["violations"], VIOLATIONS)
        self.assertEqual(value["rollback"], ROLLBACK)
        self.assertIsNone(value["self_write_set"])
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac1_scope_violation_with_an_empty_list_returns_an_empty_list(self):
        sb = self.sandbox()
        sb.compare(violations=VIOLATIONS, rollback=[])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "scope_violation")
        self.assertEqual(value["rollback"], [])

    def test_ac1_the_member_follows_violations_in_the_output_object(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        value = sb.run_ok()
        keys = list(value)
        self.assertEqual(keys[keys.index("violations") + 1], "rollback")
        self.assertEqual(keys[keys.index("rollback") + 1], "self_write_set")


# ---------------------------------------------------------------------------
# AC-2: the list next to a validator failure and a layer 5 failure
# ---------------------------------------------------------------------------


class TestAC2RollbackNextToFailureFields(SandboxCase):
    def test_ac2_a_validator_failure_carries_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.stub("validate-worker-output.py", exit=1, stdout=errors("syntax"))
        sb.document["validator_args"] = {"kind": "worker-result"}
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["validator_failure"],
            {"exit_code": 1, "errors": [{"code": "syntax", "message": "syntax message"}]},
        )
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac2_a_validator_exit_2_carries_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.stub("validate-worker-output.py", exit=2, stderr="execution error")
        sb.document["validator_args"] = {"kind": "worker-result"}
        value = sb.run_ok()
        self.assertEqual(value["validator_failure"], {"exit_code": 2, "errors": []})
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac2_a_layer_5_calculation_failure_carries_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.real("artifact-digest.py")
        sb.post_return([IMPL, GONE])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": GONE, "reason": "missing"}]},
        )
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac2_a_layer_5_exit_2_carries_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.stub("artifact-digest.py", exit=2, stderr="execution error")
        sb.post_return([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["artifact_validation_failure"], {"exit_code": 2, "items": []})
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac2_both_failures_together_carry_the_list(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        sb.stub("validate-worker-output.py", exit=1, stdout=errors("syntax"))
        sb.document["validator_args"] = {"kind": "worker-result"}
        sb.real("artifact-digest.py")
        sb.post_return([GONE])
        value = sb.run_ok()
        self.assertIsNotNone(value["validator_failure"])
        self.assertIsNotNone(value["artifact_validation_failure"])
        self.assertEqual(value["rollback"], ROLLBACK)

    def test_ac2_an_accepted_return_with_records_carries_the_list_too(self):
        sb = self.sandbox()
        sb.compare(rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNotNone(value["phase_state_write"])
        self.assertEqual(value["rollback"], ROLLBACK)


# ---------------------------------------------------------------------------
# AC-3: a compare output without a well-formed rollback list exits 2
# ---------------------------------------------------------------------------

GOOD_ITEM = {"path": DIR + "A.md", "removal": "tracked"}

MALFORMED = (
    ("the member is missing", "absent"),
    ("the member is null", None),
    ("the member is an object", {"path": "a.md", "removal": "tracked"}),
    ("the member is a string", "tracked"),
    ("the member is a number", 3),
    ("an item is a string", ["a.md"]),
    ("an item is null", [None]),
    ("an item is a list", [["a.md", "tracked"]]),
    ("an item has no path", [{"removal": "tracked"}]),
    ("an item has a null path", [{"path": None, "removal": "tracked"}]),
    ("an item has a number as its path", [{"path": 5, "removal": "tracked"}]),
    ("an item has no removal", [{"path": "a.md"}]),
    ("an item has a null removal", [{"path": "a.md", "removal": None}]),
    ("an item has a number as its removal", [{"path": "a.md", "removal": 1}]),
    ("a good item is followed by a bad one", [GOOD_ITEM, {"path": "b.md"}]),
    ("a bad item is followed by a good one", [{"removal": "none"}, GOOD_ITEM]),
)


class TestAC3MalformedRollback(SandboxCase):
    def assert_refused(self, sb):
        completed = sb.run()
        sb.assert_exit_2(completed)
        self.assertIn("rollback", completed.stderr)
        self.assertEqual(sb.call_names(), ["scope-verify.py"])
        sb.assert_private_directory_gone()

    def stand_in(self, sb, stdout, exit_code=0):
        sb.stub("scope-verify.py", stdout=stdout, exit=exit_code)

    def test_ac3_each_malformed_rollback_makes_the_script_exit_2(self):
        for label, rollback in MALFORMED:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(sb, compare_output(rollback))
                self.assert_refused(sb)

    def test_ac3_the_check_also_applies_to_a_compare_that_reports_violations(self):
        for label, rollback in MALFORMED:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(sb, compare_output(rollback, violations=VIOLATIONS), exit_code=1)
                self.assert_refused(sb)

    def test_ac3_the_check_also_applies_to_a_compare_that_reports_head_movement(self):
        for label, rollback in MALFORMED:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(sb, compare_output(rollback, head_moved=True))
                self.assert_refused(sb)

    def test_ac3_a_well_formed_list_is_not_refused(self):
        sb = self.sandbox()
        self.stand_in(sb, compare_output([GOOD_ITEM]))
        value = sb.run_ok()
        self.assertEqual(value["rollback"], [GOOD_ITEM])

    def test_ac3_an_empty_list_is_well_formed(self):
        sb = self.sandbox()
        self.stand_in(sb, compare_output([]))
        value = sb.run_ok()
        self.assertEqual(value["rollback"], [])


# ---------------------------------------------------------------------------
# AC-5: no trace in the worktree, and the module docstring
# ---------------------------------------------------------------------------


class TestAC5NoTraceAndDocstring(SandboxCase):
    def run_untouched(self, sb, expected_exit=0):
        before = tree_state(sb.repo)
        index_before = (sb.repo / ".git" / "index").read_bytes()
        completed = sb.run()
        self.assertEqual(completed.returncode, expected_exit, completed.stdout + completed.stderr)
        self.assertEqual(tree_state(sb.repo), before)
        self.assertEqual((sb.repo / ".git" / "index").read_bytes(), index_before)
        sb.assert_private_directory_gone()
        return completed

    def test_ac5_a_run_that_returns_the_list_leaves_no_trace(self):
        def stale(sb):
            sb.compare(head_moved=True, rollback=ROLLBACK)

        def violation(sb):
            sb.compare(violations=VIOLATIONS, rollback=ROLLBACK)

        def validator(sb):
            sb.compare(rollback=ROLLBACK)
            sb.stub("validate-worker-output.py", exit=1, stdout=errors("syntax"))
            sb.document["validator_args"] = {"kind": "worker-result"}

        def layer_5(sb):
            sb.compare(rollback=ROLLBACK)
            sb.real("artifact-digest.py")
            sb.post_return([GONE])

        def accepted(sb):
            sb.compare(rollback=ROLLBACK, change_set=[observed_entry(sb.repo, IMPL)])

        for label, arrange in (
            ("stale", stale),
            ("scope_violation", violation),
            ("validator failure", validator),
            ("layer 5 failure", layer_5),
            ("ok", accepted),
        ):
            with self.subTest(label):
                sb = self.sandbox()
                sb.write(NEW, "created by the worker\n")
                arrange(sb)
                completed = self.run_untouched(sb)
                self.assertEqual(json.loads(completed.stdout).get("rollback"), ROLLBACK)

    def test_ac5_a_refused_compare_output_leaves_no_trace(self):
        sb = self.sandbox()
        sb.write(NEW, "created by the worker\n")
        sb.stub("scope-verify.py", stdout=compare_output("absent"), exit=0)
        completed = self.run_untouched(sb, expected_exit=2)
        self.assertEqual(completed.stdout, "")

    def docstring(self):
        return ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))) or ""

    def member_definition(self):
        """The entry of `rollback` in the Output block: its line and the
        continuation lines that are indented deeper than the member name."""
        lines = self.docstring().splitlines()
        for position, line in enumerate(lines):
            if re.match(r"^  rollback\s{2,}\S", line):
                entry = [line]
                for following in lines[position + 1 :]:
                    if following.startswith(" " * 10) and following.strip():
                        entry.append(following)
                    else:
                        break
                return " ".join(" ".join(entry).split())
        self.fail("the Output block of the module docstring has no `rollback` member entry")

    def test_ac5_the_docstring_defines_rollback_as_an_output_member(self):
        definition = self.member_definition()
        for phrase in (
            "`compare`",
            "unchanged",
            "`{path, removal}`",
            "every",
            "exit 0",
            "verdict",
        ):
            with self.subTest(phrase):
                self.assertIn(phrase, definition)

    def test_ac5_the_docstring_places_the_member_between_violations_and_self_write_set(self):
        order = re.findall(r"^  (verdict|stale_reasons|violations|rollback|self_write_set)\s{2,}\S",
                           self.docstring(), flags=re.MULTILINE)
        self.assertEqual(order[:5], ["verdict", "stale_reasons", "violations", "rollback", "self_write_set"])

    def test_ac5_the_docstring_states_that_step_2_reads_rollback(self):
        match = re.search(r"^  2  (.*?)^  3  ", self.docstring(), flags=re.DOTALL | re.MULTILINE)
        self.assertIsNotNone(match, "the Steps block of the module docstring has no step 2")
        step = " ".join(match.group(1).split())
        self.assertIn("scope-verify.py compare", step)
        self.assertIn("rollback", step)

    def test_ac5_the_docstring_names_the_malformed_rollback_in_the_exit_2_case(self):
        match = re.search(r"^Exit codes:\n(.*?)^Isolation:", self.docstring(), flags=re.DOTALL | re.MULTILINE)
        self.assertIsNotNone(match, "the module docstring has no Exit codes block before Isolation")
        self.assertIn("rollback", " ".join(match.group(1).split()))

    def test_ac5_the_usage_text_lists_the_member(self):
        sb = self.sandbox()
        completed = sb.run(arguments=[])
        sb.assert_exit_2(completed)
        self.assertIn("rollback", completed.stderr)


if __name__ == "__main__":
    unittest.main()
