"""Tests of the `binding_changed` verdict of em-workflow/scripts/worker-return.py.

Covers AC-1 to AC-4, AC-6 and AC-7 of
feature-docs/git-binding-change-stop/tasks/task0002.md (FR2, NFR2, NFR3, NFR4;
TM-2, TS-5, TS-6), in the classes named TestAC<n>...:

- AC-1: a compare output with `binding_changed` true and nothing else to
  report gives exit 0 and the verdict `binding_changed` (TS-5);
- AC-2: the verdict wins over `head_moved` and over violations, and the
  violations and the rollback list are returned in compare's order (TS-5);
- AC-3: no sibling after `scope-verify.py` runs, and nothing is left in the
  worktree (TS-5, NFR3);
- AC-4: a `binding_changed` that is missing or is not a JSON boolean makes the
  script exit 2 with nothing on stdout (TS-6);
- AC-6: the module docstring states the verdict, its precedence and the exit 2;
- AC-7: the real-pair classes run only when the real scope-verify.py source
  carries the markers of `rollback` and `binding_changed`.

AC-5 (every outcome with `binding_changed` false is unchanged) is carried by
the existing worker-return tests, whose stand-in compare outputs carry the
member as false.

The script runs as a child process and is never imported. `compare` is always
a stand-in, so nothing here depends on the real scope-verify.py reporting
`binding_changed`. The sandbox, the stand-in siblings and the helpers are those
of tests/test_worker_return.py and tests/test_worker_return_rollback.py.
"""

import ast
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_worker_return as base  # noqa: E402
import test_worker_return_artifact_paths as artifact_paths  # noqa: E402
from test_worker_return import (  # noqa: E402
    DIGEST_IMPL_AFTER,
    IMPL,
    NEW,
    SCRIPT,
    SPEC,
    SandboxCase,
    digest_source,
    observed_entry,
    tree_state,
)
from test_worker_return_rollback import ROLLBACK, VIOLATIONS, compare_output  # noqa: E402

BINDING_CHANGED = "binding_changed"

# Deliberately not in the order a sorted list would have, so that a result
# which re-sorted or regrouped the items would differ from what compare said.
VIOLATIONS_IN_ORDER = [
    {"path": SPEC, "reason": "undeclared", "removal": "tracked"},
    {"path": "feature-docs/example/A-FIRST.md", "reason": "undeclared", "removal": "untracked"},
]
ROLLBACK_IN_ORDER = [
    {"path": "feature-docs/example/Z-LAST.md", "removal": "untracked"},
    {"path": "feature-docs/example/B-MIDDLE.md", "removal": "tracked"},
    {"path": "feature-docs/example/A-FIRST.md", "removal": "staged"},
]

# The members the result holds when the run stopped at step 2 for this verdict.
NULL_MEMBERS = (
    "self_write_set",
    "validator_failure",
    "artifact_validation_failure",
    "phase_state_write",
)


def docstring():
    return ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))) or ""


def member_entry(name):
    """The entry of one output member in the Output block of the docstring: its
    line and the continuation lines indented deeper than the member name."""
    lines = docstring().splitlines()
    for position, line in enumerate(lines):
        if re.match(rf"^  {name}\s{{2,}}\S", line):
            entry = [line]
            for following in lines[position + 1 :]:
                if following.startswith(" " * 10) and following.strip():
                    entry.append(following)
                else:
                    break
            return " ".join(" ".join(entry).split())
    raise AssertionError(f"the Output block of the module docstring has no `{name}` member entry")


# ---------------------------------------------------------------------------
# AC-1: the verdict and its members
# ---------------------------------------------------------------------------


class TestAC1BindingChangedResult(SandboxCase):
    def test_ac1_binding_changed_alone_gives_the_verdict_and_exit_0(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True, rollback=ROLLBACK)
        completed = sb.run()
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        value = sb.result(completed)
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], [])
        self.assertEqual(value["rollback"], ROLLBACK)
        for member in NULL_MEMBERS:
            with self.subTest(member):
                self.assertIsNone(value[member])
        sb.assert_private_directory_gone()

    def test_ac1_an_empty_rollback_list_is_returned_as_an_empty_list(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True, rollback=[])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["rollback"], [])

    def test_ac1_the_rollback_list_is_returned_verbatim_with_every_member(self):
        sb = self.sandbox()
        verbatim = [
            {"path": "feature-docs/example/Z.md", "removal": "untracked", "extra": {"kept": [1, 2]}},
            {"path": "feature-docs/example/A.md", "removal": "tracked"},
        ]
        sb.compare(binding_changed=True, rollback=verbatim)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["rollback"], verbatim)

    def test_ac1_the_change_set_does_not_lead_to_a_self_write_set(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True, change_set=[observed_entry(sb.repo, IMPL)])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertIsNone(value["self_write_set"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac1_a_false_member_keeps_the_existing_verdict(self):
        sb = self.sandbox()
        sb.compare(binding_changed=False)
        self.assertEqual(sb.run_ok()["verdict"], "ok")


# ---------------------------------------------------------------------------
# AC-2: the verdict is decided before head_moved and the violations
# ---------------------------------------------------------------------------


class TestAC2PrecedenceOverStopsOfStepTwo(SandboxCase):
    def test_ac2_head_movement_does_not_make_the_verdict_stale(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True, head_moved=True, rollback=ROLLBACK_IN_ORDER)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], [])
        self.assertEqual(value["rollback"], ROLLBACK_IN_ORDER)

    def test_ac2_violations_do_not_make_the_verdict_scope_violation(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True, violations=VIOLATIONS_IN_ORDER, rollback=ROLLBACK_IN_ORDER)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], VIOLATIONS_IN_ORDER)
        self.assertEqual(value["rollback"], ROLLBACK_IN_ORDER)

    def test_ac2_head_movement_and_violations_together_keep_the_verdict(self):
        sb = self.sandbox()
        sb.compare(
            binding_changed=True,
            head_moved=True,
            violations=VIOLATIONS_IN_ORDER,
            rollback=ROLLBACK_IN_ORDER,
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], VIOLATIONS_IN_ORDER)
        self.assertEqual(value["rollback"], ROLLBACK_IN_ORDER)
        for member in NULL_MEMBERS:
            with self.subTest(member):
                self.assertIsNone(value[member])

    def test_ac2_without_the_member_being_true_head_movement_is_still_stale(self):
        sb = self.sandbox()
        sb.compare(binding_changed=False, head_moved=True, rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["head_moved"])

    def test_ac2_without_the_member_being_true_violations_are_still_a_scope_violation(self):
        sb = self.sandbox()
        sb.compare(binding_changed=False, violations=VIOLATIONS, rollback=ROLLBACK)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "scope_violation")
        self.assertEqual(value["violations"], VIOLATIONS)


# ---------------------------------------------------------------------------
# AC-3: no step after step 2 runs
# ---------------------------------------------------------------------------


class TestAC3NoLaterStep(SandboxCase):
    def arrange_every_later_step(self, sb):
        """A validator run, a declared artifact, and every later step set up to
        say something else if it ran."""
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.post_return([IMPL])
        sb.document["current_digest_source"] = digest_source(DIGEST_IMPL_AFTER)
        sb.document["input_digest"] = "sha256:" + "9" * 64
        sb.self_write(exit_code=2, stderr="refused")
        sb.stub(
            "validate-worker-output.py",
            exit=1,
            stdout=json.dumps({"errors": [{"code": "stale-input-digest", "message": "stale"}]}) + "\n",
        )
        sb.stub("artifact-digest.py", exit=2, stderr="refused")

    def test_ac3_only_scope_verify_runs_for_each_combination(self):
        combinations = {
            "alone": {},
            "head_moved": {"head_moved": True},
            "violations": {"violations": VIOLATIONS_IN_ORDER},
            "both": {"head_moved": True, "violations": VIOLATIONS_IN_ORDER},
        }
        for label, extra in combinations.items():
            with self.subTest(label):
                sb = self.sandbox()
                sb.compare(binding_changed=True, rollback=ROLLBACK, **extra)
                self.arrange_every_later_step(sb)
                value = sb.run_ok()
                self.assertEqual(value["verdict"], BINDING_CHANGED)
                self.assertEqual(sb.call_names(), ["scope-verify.py"])
                for member in NULL_MEMBERS:
                    self.assertIsNone(value[member], member)

    def test_ac3_a_listed_artifact_and_a_validator_do_not_start_a_sibling(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True)
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.post_return([IMPL, NEW])
        sb.run_ok()
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac3_compare_receives_the_snapshot_and_the_post_return_document(self):
        sb = self.sandbox()
        sb.compare(binding_changed=True)
        sb.run_ok()
        (call,) = sb.calls_of("scope-verify.py")
        self.assertEqual(
            call["argv"],
            [
                "compare",
                "--snapshot",
                str(sb.docs / "snapshot.json"),
                "--written-artifacts",
                str(sb.docs / "post-return.json"),
            ],
        )

    def test_ac3_the_run_leaves_no_trace_in_the_worktree(self):
        sb = self.sandbox()
        sb.write(NEW, "created by the worker\n")
        sb.compare(
            binding_changed=True,
            violations=VIOLATIONS_IN_ORDER,
            rollback=ROLLBACK_IN_ORDER,
            change_set=[observed_entry(sb.repo, NEW, "created")],
        )
        before = tree_state(sb.repo)
        index_before = (sb.repo / ".git" / "index").read_bytes()
        value = sb.run_ok()
        self.assertEqual(value["verdict"], BINDING_CHANGED)
        self.assertEqual(tree_state(sb.repo), before)
        self.assertEqual((sb.repo / ".git" / "index").read_bytes(), index_before)
        self.assertEqual(list(sb.scripts.rglob("__pycache__")), [])
        sb.assert_private_directory_gone()


# ---------------------------------------------------------------------------
# AC-4: a missing or non-boolean member is a step failure
# ---------------------------------------------------------------------------

NOT_A_BOOLEAN = (
    ("the member is missing", "absent"),
    ("the member is null", None),
    ("the member is the string true", "true"),
    ("the member is the string false", "false"),
    ("the member is the number 1", 1),
    ("the member is the number 0", 0),
    ("the member is a list", []),
    ("the member is a list holding true", [True]),
    ("the member is an object", {}),
)


class TestAC4MalformedMember(SandboxCase):
    def assert_refused(self, sb):
        completed = sb.run()
        sb.assert_exit_2(completed)
        self.assertIn(BINDING_CHANGED, completed.stderr)
        self.assertEqual(sb.call_names(), ["scope-verify.py"])
        sb.assert_private_directory_gone()

    def stand_in(self, sb, stdout, exit_code=0):
        sb.stub("scope-verify.py", stdout=stdout, exit=exit_code)

    def test_ac4_each_value_that_is_not_a_boolean_makes_the_script_exit_2(self):
        for label, value in NOT_A_BOOLEAN:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(sb, compare_output([], binding_changed=value))
                self.assert_refused(sb)

    def test_ac4_the_check_also_applies_when_compare_reports_head_movement(self):
        for label, value in NOT_A_BOOLEAN:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(sb, compare_output([], head_moved=True, binding_changed=value))
                self.assert_refused(sb)

    def test_ac4_the_check_also_applies_when_compare_reports_violations(self):
        for label, value in NOT_A_BOOLEAN:
            with self.subTest(label):
                sb = self.sandbox()
                self.stand_in(
                    sb,
                    compare_output([], violations=VIOLATIONS, binding_changed=value),
                    exit_code=1,
                )
                self.assert_refused(sb)

    def test_ac4_a_member_that_is_not_a_boolean_is_refused_before_any_later_step(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.post_return([IMPL])
        self.stand_in(sb, compare_output(ROLLBACK, binding_changed=1))
        self.assert_refused(sb)

    def test_ac4_both_booleans_are_accepted(self):
        for value, verdict in ((False, "ok"), (True, BINDING_CHANGED)):
            with self.subTest(value):
                sb = self.sandbox()
                self.stand_in(sb, compare_output(ROLLBACK, binding_changed=value))
                result = sb.run_ok()
                self.assertEqual(result["verdict"], verdict)
                self.assertEqual(result["rollback"], ROLLBACK)


# ---------------------------------------------------------------------------
# AC-6: the module docstring
# ---------------------------------------------------------------------------


class TestAC6Docstring(SandboxCase):
    def test_ac6_the_verdict_vocabulary_names_the_verdict_and_its_meaning(self):
        entry = member_entry("verdict")
        self.assertIn(BINDING_CHANGED, entry)
        self.assertIn("scope_violation", entry)

    def test_ac6_step_2_stops_on_the_member_before_head_moved_and_the_violations(self):
        match = re.search(r"^  2  (.*?)^  3  ", docstring(), flags=re.DOTALL | re.MULTILINE)
        self.assertIsNotNone(match, "the Steps block of the module docstring has no step 2")
        step = " ".join(match.group(1).split())
        self.assertIn(BINDING_CHANGED, step)
        self.assertLess(step.index(BINDING_CHANGED), step.index("HEAD moved"))
        self.assertLess(step.index(BINDING_CHANGED), step.index("violations"))
        self.assertIn("before", step)

    def test_ac6_the_output_member_entries_cover_the_verdict(self):
        for name in ("rollback", "self_write_set", "phase_state_write"):
            with self.subTest(name):
                self.assertIn(BINDING_CHANGED, member_entry(name))

    def test_ac6_the_exit_code_paragraph_counts_four_verdicts_and_names_the_member(self):
        match = re.search(r"^Exit codes:\n(.*?)^Isolation:", docstring(), flags=re.DOTALL | re.MULTILINE)
        self.assertIsNotNone(match, "the module docstring has no Exit codes block before Isolation")
        block = " ".join(match.group(1).split())
        self.assertIn(BINDING_CHANGED, block)
        self.assertIn("any of the four", block)
        self.assertNotIn("any of the three", block)

    def test_ac6_the_docstring_still_lists_the_members_in_their_order(self):
        order = re.findall(
            r"^  (verdict|stale_reasons|violations|rollback|self_write_set|validator_failure"
            r"|artifact_validation_failure|phase_state_write)\s{2,}\S",
            docstring(),
            flags=re.MULTILINE,
        )
        self.assertEqual(
            order,
            [
                "verdict",
                "stale_reasons",
                "violations",
                "rollback",
                "self_write_set",
                "validator_failure",
                "artifact_validation_failure",
                "phase_state_write",
            ],
        )

    def test_ac6_the_usage_text_keeps_its_members_and_their_order(self):
        sb = self.sandbox()
        completed = sb.run(arguments=[])
        sb.assert_exit_2(completed)
        usage = " ".join(completed.stderr.split())
        positions = [
            usage.index(member)
            for member in (
                "verdict",
                "stale_reasons",
                "violations",
                "rollback",
                "self_write_set",
                "validator_failure",
                "artifact_validation_failure",
                "phase_state_write",
            )
        ]
        self.assertEqual(positions, sorted(positions))


# ---------------------------------------------------------------------------
# AC-7: the real-pair classes run only against a scope-verify.py that reports
# the members worker-return.py reads
# ---------------------------------------------------------------------------


class TestAC7RealPairGuards(unittest.TestCase):
    REAL_PAIR_CLASSES = (
        ("tests/test_worker_return.py TestRealPair", base.TestRealPair),
        ("tests/test_worker_return_artifact_paths.py TestRealPairPaths", artifact_paths.TestRealPairPaths),
    )

    def real_source_carries(self, *markers):
        path = base.REAL_SCOPE_VERIFY
        return path.is_file() and all(marker in path.read_bytes() for marker in markers)

    def test_ac7_the_classes_are_skipped_exactly_when_a_marker_is_missing(self):
        expected_run = self.real_source_carries(b'"rollback"', b'"binding_changed"')
        for label, cls in self.REAL_PAIR_CLASSES:
            with self.subTest(label):
                skipped = bool(getattr(cls, "__unittest_skip__", False))
                self.assertEqual(skipped, not expected_run)

    def test_ac7_a_skipped_class_gives_a_reason_that_names_both_markers(self):
        for label, cls in self.REAL_PAIR_CLASSES:
            with self.subTest(label):
                if not getattr(cls, "__unittest_skip__", False):
                    self.skipTest("the real scope-verify.py carries both markers: the class runs")
                reason = getattr(cls, "__unittest_skip_why__", "")
                self.assertIn("rollback", reason)
                self.assertIn(BINDING_CHANGED, reason)


if __name__ == "__main__":
    unittest.main()
