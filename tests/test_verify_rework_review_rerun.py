"""Regression tests of verify-rework-review-rerun (task0001): a verify-sourced
rework that registers a task returns `implement`, `review` and `verify` to
`pending`.

- AC-1: the Mixed round and Verify-sourced rework paragraphs and Section 12 of
  `references/rework-task-synthesis.md` (TestSynthesisDocument).
- AC-2: the four places of `skills/develop/SKILL.md` (TestDevelopSkill).
- AC-3: `agents/rework-planner.md` (TestReworkPlannerDefinition).
- AC-4: the validator rule `verify-rework-review-pending`
  (TestValidatorRule, TestValidatorRuleCli).
- AC-5: the order of the steps next-action selects after the patch
  (TestStepOrderAfterRework).

Every document check is also run on the text the document held before the
change, and must fail on it. Standard-library imports only.
"""

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
SYNTHESIS_PATH = PLUGIN_ROOT / "references" / "rework-task-synthesis.md"
DEVELOP_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PLANNER_PATH = PLUGIN_ROOT / "agents" / "rework-planner.md"
VALIDATOR_PATH = PLUGIN_ROOT / "scripts" / "validate-worker-output.py"
NEXT_ACTION_PATH = PLUGIN_ROOT / "scripts" / "next-action.py"

CODE = "verify-rework-review-pending"


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_worker_output", VALIDATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


VWO = _load_validator()


def _between(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin + len(start))]


def _flat(text):
    """Whitespace runs as one space (for English prose)."""
    return re.sub(r"\s+", " ", text)


def _squeezed(text):
    """All whitespace removed (for wrapped Japanese prose)."""
    return re.sub(r"\s+", "", text)


# ---------------------------------------------------------------------------
# AC-1: rework-task-synthesis.md
# ---------------------------------------------------------------------------

def _mixed_round_states_three_steps(paragraph):
    return (
        "A verify-sourced round with at least one task returns `implement`, "
        "`review` and `verify` to `pending`" in _flat(paragraph)
    )


def _verify_sourced_states_three_steps(paragraph):
    text = _flat(paragraph)
    return (
        "returns `implement`, `review` and `verify` to `pending` through the "
        "`step_patches`" in text
        and "`review:` summary block" in text
    )


def _section_12_states_rule(section):
    text = _flat(section)
    return all(
        fragment in text
        for fragment in (
            "`%s`" % CODE,
            "returns `review` to `pending`",
            "`rework_source`",
            "`provenance.source`",
        )
    )


OLD_MIXED_ROUND = """**Mixed round**: a round that holds both code corrections and docs-only
corrections. Docs-only items are corrected directly by the rework-planner;
code items become tasks under the grouping rules of Section 4. A round with at
least one task returns `implement` and the origin step to `pending`, as before.
The origin-step-only result above is limited to docs-only rounds, which
register no task.
"""

OLD_VERIFY_SOURCED = """**Verify-sourced rework** skips step 1 entirely and starts at step 2:
`review.needs_rework` is a review-specific field, so verify-sourced rework
never sets it (Section 11, Invariant 11).
"""

OLD_SECTION_12 = """## 12. Validation

- An `append_rework` patch whose `tasks_patch.entries` is absent or empty
  never returns `implement` to `pending`: its `step_patches` hold exactly
  one entry, for the origin step only, with `set.status` equal to
  `pending`, and none targets `implement` (Section 9, Docs-only correction
  route). The origin step is the `type` of `rework_source`.
"""


class TestSynthesisDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SYNTHESIS_PATH.read_text(encoding="utf-8")

    def test_mixed_round_returns_the_three_steps(self):
        paragraph = _between(self.text, "**Mixed round**", "**Declaration**")
        self.assertTrue(_mixed_round_states_three_steps(paragraph), paragraph)

    def test_verify_sourced_paragraph_returns_the_three_steps(self):
        paragraph = _between(
            self.text, "**Verify-sourced rework**", "**Dispatch input"
        )
        self.assertTrue(_verify_sourced_states_three_steps(paragraph), paragraph)

    def test_section_12_states_the_rule_and_the_code(self):
        section = _between(self.text, "## 12. Validation", "## 13.")
        self.assertTrue(_section_12_states_rule(section))

    def test_the_checks_fail_on_the_old_text(self):
        self.assertFalse(_mixed_round_states_three_steps(OLD_MIXED_ROUND))
        self.assertFalse(_verify_sourced_states_three_steps(OLD_VERIFY_SOURCED))
        self.assertFalse(_section_12_states_rule(OLD_SECTION_12))


# ---------------------------------------------------------------------------
# AC-2: skills/develop/SKILL.md
# ---------------------------------------------------------------------------

def _develop_interactive(text):
    return _between(text, "6. fail → verify を `failed` にし", "（batch:")


def _develop_batch(text):
    return _between(text, "（batch: 確認せず自動 rework", "いずれの分岐も")


def _develop_boundary_row(text):
    return _between(text, "| verify 失敗時の rework |", "\n")


def _develop_after_upgrade(text):
    return _between(text, "**再生成後の復帰先**", "| step | 実行方法 |")


ROUTE_FRAGMENT = "implement / review / verify を `pending` に戻す"
ROW_FRAGMENT = "`implement`、`review`、`verify` を `pending` に戻し"
UPGRADE_FRAGMENT = "implement・review・verify を `pending` に戻す"

DEVELOP_PLACES = (
    ("interactive", _develop_interactive, ROUTE_FRAGMENT,
     "検証・適用した patch の `step_patches` の中で implement / verify を "
     "`pending` に戻す"),
    ("batch", _develop_batch, ROUTE_FRAGMENT,
     "patch を検証・適用して implement / verify を `pending` に戻す"),
    ("boundary-row", _develop_boundary_row, ROW_FRAGMENT,
     "| verify 失敗時の rework | rework パッチを適用し、`implement` と "
     "`verify` を `pending` に戻し、コミット済み |"),
    ("after-upgrade", _develop_after_upgrade, UPGRADE_FRAGMENT,
     "パッチ（`references/workflow-patch.md` が定義する）で implement と "
     "verify を `pending` に戻す"),
)


def _states(passage, fragment):
    return _squeezed(fragment) in _squeezed(passage)


class TestDevelopSkill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DEVELOP_PATH.read_text(encoding="utf-8")

    def test_each_place_names_the_three_steps(self):
        for name, passage, fragment, _old in DEVELOP_PLACES:
            with self.subTest(place=name):
                self.assertTrue(_states(passage(self.text), fragment))

    def test_each_check_fails_on_the_old_text(self):
        for name, _passage, fragment, old in DEVELOP_PLACES:
            with self.subTest(place=name):
                self.assertFalse(_states(old, fragment))


# ---------------------------------------------------------------------------
# AC-3: agents/rework-planner.md
# ---------------------------------------------------------------------------

PLANNER_STEPS_SENTENCE = (
    "For a verify-sourced round with at least one task, `step_patches` returns "
    "`implement`, `review` and `verify` to `pending`."
)
PLANNER_VALUES_SENTENCE = (
    "For rework that starts from verify, the current values are `completed` for "
    "`implement`, `completed` for `review` and `failed` for `verify`."
)

OLD_PLANNER = """## Workflow patch, never a direct write

`step_patches` returning `implement` — and `review` /
`verify` when applicable — to `pending`.

For rework that starts from review, the current values are `completed` for
`implement` and `in_progress` for `review`.
"""


class TestReworkPlannerDefinition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = PLANNER_PATH.read_text(encoding="utf-8")
        cls.section = _flat(
            _between(text, "## Workflow patch, never a direct write", "## Output")
        )

    def test_states_the_three_steps_of_a_verify_sourced_round(self):
        self.assertIn(PLANNER_STEPS_SENTENCE, self.section)

    def test_states_the_current_values_of_a_verify_sourced_round(self):
        self.assertIn(PLANNER_VALUES_SENTENCE, self.section)

    def test_the_checks_fail_on_the_old_text(self):
        old = _flat(OLD_PLANNER)
        self.assertNotIn(PLANNER_STEPS_SENTENCE, old)
        self.assertNotIn(PLANNER_VALUES_SENTENCE, old)


# ---------------------------------------------------------------------------
# AC-4: the validator rule
# ---------------------------------------------------------------------------

DIGEST = "sha256:" + "a" * 64
_ABSENT = object()

KINDS = ("workflow-patch", "worker-result")


def _step(step_id, current, status="pending"):
    return {"expected": {"status": current}, "set": {"status": status}, "step_id": step_id}


IMPLEMENT = _step("implement", "completed")
REVIEW = _step("review", "completed")
VERIFY = _step("verify", "failed")
WITHOUT_REVIEW = (IMPLEMENT, VERIFY)
WITH_REVIEW = (IMPLEMENT, REVIEW, VERIFY)


def _entry(source):
    entry = {
        "complexity": "medium",
        "domains": ["auth"],
        "files": ["src/auth.go"],
        "initial_status": "pending",
        "plan": "tasks/task0002.md",
        "requirements": ["FR1"],
        "skills": ["backend-impl"],
        "title": "Fix the failed item",
    }
    if source is not _ABSENT:
        entry["provenance"] = {"source": source, "source_ids": ["abc123"]}
    return entry


def _patch(source, step_patches):
    return {
        "base_input_digest": DIGEST,
        "base_workflow_blob": "8f17c04",
        "operation": "append_rework",
        "patch_id": "rework-p0001",
        "preserve": ["workflow.implement.base_commit"],
        "requirements_patch": None,
        "schema_version": 1,
        "step_patches": copy.deepcopy(list(step_patches)),
        "tasks_patch": {
            "entries": {"task0002": _entry(source)},
            "expected_next_task_id": "task0002",
            "mode": "append",
        },
    }


def _result(patch):
    return {
        "blocking_reason": None,
        "input_revision": {"input_digest": DIGEST, "workflow_blob": "8f17c04"},
        "mode_echo": None,
        "payload": {
            "rework_index": {
                "task0002": {
                    "covered_by_existing": ["TS-3"],
                    "new_scenarios": [],
                    "rationale": "covered by an existing scenario",
                }
            },
            "shared_contract_rationale": "No new shared contract.",
        },
        "question_packet": None,
        "report": "done",
        "request_id": "run-0001",
        "schema_version": 1,
        "status": "completed",
        "warnings": [],
        "worker": "rework-planner",
        "workflow_patch": patch,
        "written_artifacts": [],
    }


def _envelope(source_type=_ABSENT):
    envelope = {
        "allowed_write_roots": [],
        "input_revision": {"input_digest": DIGEST, "workflow_blob": "8f17c04"},
        "mode": "interactive",
        "phase": "create-plan",
        "request_id": "env-run-0001",
        "resolved_input_paths": {},
        "schema_version": 1,
        "verification_index": {"TS-3": ["FR1"]},
        "write_policy": {"targets": []},
    }
    if source_type is not _ABSENT:
        envelope["rework_source"] = {"type": source_type}
    return envelope


def _workflow():
    return {
        "feature": "example",
        "project": {"license": "MIT"},
        "requirements": {"FR1": {"status": "ok", "tasks": [], "tests": [], "title": "x"}},
        "schema_version": 1,
        "tasks": {
            "task0001": {
                "branch": "em-workflow/example/task0001",
                "complexity": "low",
                "domains": [],
                "files": ["x.go"],
                "notes": None,
                "plan": "tasks/task0001.md",
                "requirements": ["FR1"],
                "skills": [],
                "status": "merged",
                "title": "existing",
            }
        },
        "workflow": [
            {"completed_at_commit": "aaa", "id": "create-spec", "status": "completed"},
            {"id": "design", "skipped_reason": "no UI", "status": "skipped"},
            {"id": "create-plan", "status": "completed"},
            {"base_commit": "deadbeef", "id": "implement", "status": "completed"},
            {"id": "review", "status": "completed"},
            {"id": "verify", "status": "failed"},
            {"id": "retrospect", "status": "pending"},
        ],
    }


def _bound(patch):
    """`patch` with its digest fields bound to an in-memory digest source, plus
    the workflow and that source (the dry-run context)."""
    digest_source = {
        "answers_digest": "sha256:" + "2" * 64,
        "digest_inputs": {"feature-docs/example/SPEC.md": "sha256:" + "1" * 64},
        "mode": "interactive",
        "value_inputs": {"task_description": None},
        "worker": "rework-planner",
        "workflow_blob": "8f17c04",
        "write_policy_digest": "sha256:" + "3" * 64,
    }
    bound = copy.deepcopy(patch)
    bound["base_input_digest"] = VWO.normalize_json_sha256(digest_source)
    bound["base_workflow_blob"] = digest_source["workflow_blob"]
    return bound, _workflow(), digest_source


def _errors(patch, kind, dry_run=False, envelope=_ABSENT):
    kwargs = {}
    if dry_run:
        patch, workflow, digest_source = _bound(patch)
        kwargs = {"workflow": workflow, "digest_source": digest_source, "dry_run": True}
    if kind == "workflow-patch":
        if envelope is not _ABSENT:
            kwargs["envelope"] = envelope
        return VWO.validate_workflow_patch(patch, **kwargs)
    if envelope is _ABSENT:
        envelope = _envelope()
    return VWO.validate_worker_result(
        _result(patch), "rework-planner", envelope=envelope, **kwargs
    )


def _rule_errors(errors):
    return [error for error in errors if error["code"] == CODE]


class TestValidatorRule(unittest.TestCase):
    def _each_route(self):
        for kind in KINDS:
            for dry_run in (False, True):
                yield kind, dry_run

    def _assert_reported_once(self, patch, envelope=_ABSENT):
        for kind, dry_run in self._each_route():
            with self.subTest(kind=kind, dry_run=dry_run):
                found = _rule_errors(_errors(patch, kind, dry_run, envelope))
                self.assertEqual(len(found), 1, found)
                self.assertIn("`review`", found[0]["message"])

    def _assert_not_reported(self, patch, envelope=_ABSENT):
        for kind, dry_run in self._each_route():
            with self.subTest(kind=kind, dry_run=dry_run):
                self.assertEqual(_rule_errors(_errors(patch, kind, dry_run, envelope)), [])

    def test_recognized_through_the_provenance_alone(self):
        self._assert_reported_once(_patch("verify", WITHOUT_REVIEW))

    def test_recognized_through_the_envelope_alone(self):
        self._assert_reported_once(
            _patch("review", WITHOUT_REVIEW), envelope=_envelope("verify")
        )

    def test_review_step_patch_with_another_status_is_reported(self):
        step_patches = (IMPLEMENT, _step("review", "completed", "in_progress"), VERIFY)
        self._assert_reported_once(_patch("verify", step_patches))

    def test_patch_that_returns_review_is_not_reported(self):
        self._assert_not_reported(_patch("verify", WITH_REVIEW), _envelope("verify"))

    def test_review_sourced_patch_is_not_reported(self):
        self._assert_not_reported(_patch("review", (IMPLEMENT,)), _envelope("review"))

    def test_complete_verify_sourced_patch_has_no_error_at_all(self):
        errors = _errors(_patch("verify", WITH_REVIEW), "workflow-patch", True)
        self.assertEqual(errors, [])

    def test_round_without_a_task_is_left_to_the_docs_only_checks(self):
        patch = _patch("verify", (VERIFY,))
        patch["tasks_patch"]["entries"] = {}
        self.assertEqual(
            _rule_errors(_errors(patch, "workflow-patch", envelope=_envelope("verify"))),
            [],
        )

    def test_malformed_values_neither_recognize_nor_raise(self):
        malformed_envelopes = (
            None,
            [],
            {"rework_source": None},
            {"rework_source": ["verify"]},
            {"rework_source": {"type": ["verify"]}},
        )
        for envelope in malformed_envelopes:
            with self.subTest(envelope=envelope):
                patch = _patch("review", WITHOUT_REVIEW)
                self.assertEqual(
                    _rule_errors(VWO.validate_workflow_patch(patch, envelope=envelope)), []
                )
        malformed_entries = (None, "verify", _entry(_ABSENT), _entry(["verify"]),
                             {"provenance": "verify"})
        for entry in malformed_entries:
            with self.subTest(entry=entry):
                patch = _patch("review", WITHOUT_REVIEW)
                patch["tasks_patch"]["entries"] = {"task0002": entry}
                self.assertEqual(_rule_errors(VWO.validate_workflow_patch(patch)), [])

    def test_malformed_step_patches_are_reported_without_raising(self):
        for step_patches in (None, "review", [None], [{"step_id": "review", "set": []}]):
            with self.subTest(step_patches=step_patches):
                patch = _patch("verify", ())
                patch["step_patches"] = step_patches
                self.assertEqual(len(_rule_errors(VWO.validate_workflow_patch(patch))), 1)


class TestValidatorRuleCli(unittest.TestCase):
    def _run(self, kind, step_patches):
        patch = _patch("verify", step_patches)
        with tempfile.TemporaryDirectory() as tmp:
            document = patch if kind == "workflow-patch" else _result(patch)
            input_path = Path(tmp) / "input.json"
            input_path.write_text(json.dumps(document), encoding="utf-8")
            args = ["--kind", kind, "--worker", "rework-planner", "--input", str(input_path)]
            if kind == "worker-result":
                envelope_path = Path(tmp) / "envelope.json"
                envelope_path.write_text(json.dumps(_envelope()), encoding="utf-8")
                args += ["--input-envelope", str(envelope_path)]
            return subprocess.run(
                [sys.executable, "-B", str(VALIDATOR_PATH)] + args,
                capture_output=True,
                text=True,
            )

    def test_cli_reports_the_code_on_both_kinds(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                completed = self._run(kind, WITHOUT_REVIEW)
                self.assertEqual(completed.returncode, 1, completed.stderr)
                codes = [e["code"] for e in json.loads(completed.stdout)["errors"]]
                self.assertEqual(codes.count(CODE), 1, codes)


# ---------------------------------------------------------------------------
# AC-5: the order of the steps after the patch
# ---------------------------------------------------------------------------

class TestStepOrderAfterRework(unittest.TestCase):
    def _patched_statuses(self):
        statuses = {step["id"]: step["status"] for step in _workflow()["workflow"]}
        for step_patch in _patch("verify", WITH_REVIEW)["step_patches"]:
            statuses[step_patch["step_id"]] = step_patch["set"]["status"]
        return statuses

    def _next_action(self, statuses, *args):
        lines = ["schema_version: 1", "feature: example", "workflow:"]
        for step_id, status in statuses.items():
            lines.append("- id: %s" % step_id)
            lines.append("  status: %s" % status)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "workflow.yaml"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-B", str(NEXT_ACTION_PATH), "--workflow", str(path),
                 "--phase-state-dir", str(Path(tmp) / "phase-state")]
                + list(args),
                capture_output=True,
                text=True,
                cwd=tmp,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_selects_implement_then_review_then_verify(self):
        statuses = self._patched_statuses()
        for step_id in ("implement", "review", "verify"):
            answer = self._next_action(statuses)
            self.assertEqual((answer["action"], answer["step"]), ("run_step", step_id))
            statuses[step_id] = "completed"
        self.assertEqual(self._next_action(statuses)["step"], "retrospect")

    def test_verify_rework_commit_still_ends_the_once_turn(self):
        answer = self._next_action(
            self._patched_statuses(), "--once", "--last-commit", "verify-rework", "verify"
        )
        self.assertEqual(
            (answer["action"], answer["step"], answer["stop_point"]),
            ("stop", "verify", None),
        )


if __name__ == "__main__":
    unittest.main()
