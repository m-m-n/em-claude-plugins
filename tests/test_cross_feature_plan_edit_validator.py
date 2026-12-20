"""Unit tests for the scope predicate of another feature's task plan and for
the zero-task admission in em-workflow/scripts/validate-worker-output.py
(cross-feature-plan-edit, task0003; FR1, FR5, NFR1, NFR2, NFR5, TM-1, TM-2).

What is pinned here:

- AC-1 (FR1, NFR1, TM-1): `other_feature_doc_in_scope` admits exactly the four
  segments `feature-docs/{x}/tasks/{name}.md` under the `tasks` directory,
  keeps `phase-state/` and `design/mockups/` excluded, and never raises.
- AC-3 (FR5, TM-2): a `completed` `replace_planning` result of the
  implementation-planner with no entry and no carried task passes only with a
  declared other-feature fix; otherwise it gets exactly one
  `tasks_patch.entries` error. A result with entries or carried tasks, another
  operation, another worker and a stage-1 request result are not judged by
  this check, and malformed values raise nothing.
- AC-7 (NFR2, NFR5): the byte-pin refresh comment names this task and the
  module imports the standard library only.

cross-feature-plan-edit task0005 (FR5, NFR2, NFR5; TM-2) adds to the same
class: the zero-task admission reads `tasks_patch.entries` and
`tasks_patch.carried_task_ids` as the patch validation and the in-memory apply
do. A `replace_planning` result whose entries are any value read as no entry
and whose carried IDs carry no task registered in the supplied workflow is
admitted only with a declared fix (`test_task0005_ac1_*` to
`test_task0005_ac4_*`); the validator exits 1 for each of those inputs and
never raises (`TestZeroTaskAdmissionExitCodes`, AC-5); the byte-pin refresh
comment names task0005 (`test_task0005_ac7_*`).

Convention C7 of the feature's IMPLEMENTATION.md: a test that expects a stage-2
fix of another feature's task plan to validate builds a git repository in which
the plan's content at dispatch is committed, passes it as the target
repository and the commit's full id as the base commit, and keeps the plan's
Files path set unchanged. A test about one check filters by that check's code.

Standard-library imports only. Every fixture lives in a temporary directory
that the test framework's cleanup removes.
"""

import ast
import contextlib
import copy
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "validate-worker-output.py"
GATE_VOCAB_TEST_PATH = REPO_ROOT / "tests" / "test_gate_option_vocabulary.py"
THIS_FILE = Path(__file__).resolve()


def _load_module():
    """The validator loaded by path with bytecode writing off only for this
    load (no `__pycache__` appears beside the script); the caller's value is
    put back on every exit."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("validate_worker_output", SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = saved


VWO = _load_module()

WORKER = "implementation-planner"
OWN = "self"
PLAN = "feature-docs/other/tasks/task0001.md"
ENTRIES_CODE = "tasks_patch.entries"
DIGEST = "sha256:" + "0" * 64
BLOB = "8f17c04"
BASE_COMMIT_OF_FEATURE = "d" * 40

PLAN_AT_DISPATCH = """# Task Plan: task0001

## Files

### Files to Modify
- `src/a.py` - the code

## Acceptance Criteria (MANDATORY)

- [ ] AC-1: the old criterion.
"""

PLAN_AMENDED = PLAN_AT_DISPATCH.replace("the old criterion.", "the amended criterion.")


# ---------------------------------------------------------------------------
# AC-1: the scope predicate
# ---------------------------------------------------------------------------

class TestTasksPathScope(unittest.TestCase):
    """AC-1 (FR1, NFR1, TM-1)."""

    def in_scope(self, path, own=OWN):
        return VWO.other_feature_doc_in_scope(path, own)

    def test_ac1_a_task_plan_of_another_feature_is_in_scope_in_every_spelling(self):
        for path in (
            "feature-docs/other/tasks/task0001.md",
            "./feature-docs/other/tasks/task0001.md",
            "feature-docs\\other\\tasks\\task0001.md",
            "feature-docs//other//tasks//task0001.md",
            "feature-docs/other/./tasks/task0001.md",
            "feature-docs/other/tasks/TASK.md",
        ):
            with self.subTest(path=path):
                self.assertTrue(self.in_scope(path))

    def test_ac1_without_an_own_feature_a_task_plan_is_in_scope(self):
        for own in (None, "", 5, ["self"]):
            with self.subTest(own=own):
                self.assertTrue(self.in_scope("feature-docs/other/tasks/t.md", own))
                self.assertTrue(self.in_scope("feature-docs/self/tasks/t.md", own))

    def test_ac1_a_task_plan_of_the_own_feature_is_out_of_scope(self):
        for path in (
            "feature-docs/self/tasks/task0001.md",
            "./feature-docs/self/tasks/task0001.md",
            "feature-docs\\self\\tasks\\task0001.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(self.in_scope(path, "self"))

    def test_ac1_only_the_four_segment_shape_under_tasks_is_admitted(self):
        for path in (
            "feature-docs/other/tasks/sub/a.md",
            "feature-docs/other/tasks/sub/deeper/a.md",
            "feature-docs/other/tasks/task0001.txt",
            "feature-docs/other/tasks/task0001.MD",
            "feature-docs/other/tasks/task0001.md.txt",
            "feature-docs/other/tasks/task0001",
            "feature-docs/other/tasks",
            "feature-docs/other/tasks/",
            "feature-docs/other/tasks/../task0001.md",
            "feature-docs/other/tasks/task0001\x00.md",
            "/feature-docs/other/tasks/task0001.md",
            "tasks/task0001.md",
            "other/tasks/task0001.md",
            "src/feature-docs/other/tasks/task0001.md",
            "Feature-Docs/other/tasks/task0001.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(self.in_scope(path))

    def test_ac1_phase_state_and_mockups_stay_excluded(self):
        for path in (
            "feature-docs/other/phase-state/x.md",
            "feature-docs/other/phase-state/create-plan.md",
            "feature-docs/other/phase-state/sub/x.md",
            "feature-docs\\other\\phase-state\\x.md",
            "feature-docs/other/design/mockups/a.md",
            "feature-docs/other/design/mockups/sub/a.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(self.in_scope(path))

    def test_ac1_a_name_that_only_starts_like_an_excluded_directory_stays_in_scope(self):
        for path in (
            "feature-docs/other/tasks-notes/A.md",
            "feature-docs/other/tasks.md",
            "feature-docs/other/phase-state.md",
            "feature-docs/other/design/mockups-evil/a.md",
            "feature-docs/other/design/mockups.md",
        ):
            with self.subTest(path=path):
                self.assertTrue(self.in_scope(path))

    def test_ac1_a_fourth_segment_under_the_other_directories_is_unchanged(self):
        self.assertTrue(self.in_scope("feature-docs/other/sub/NOTE.md"))
        self.assertTrue(self.in_scope("feature-docs/other/design/DESIGN.md"))
        self.assertFalse(self.in_scope("feature-docs/other/workflow.yaml"))
        self.assertFalse(self.in_scope("feature-docs/LESSONS.md"))

    def test_ac1_a_value_that_is_not_a_string_is_out_of_scope_and_never_raises(self):
        for value in (None, 5, 1.5, True, [], [PLAN], {}, b"feature-docs/other/tasks/task0001.md"):
            with self.subTest(value=value):
                self.assertFalse(self.in_scope(value))

    def test_ac1_the_validator_admits_a_tasks_path_in_each_stage(self):
        request = _request_result(PLAN)
        errors = VWO.validate_worker_result(request, WORKER, envelope=_envelope())
        self.assertEqual([e for e in errors if e["code"].startswith("other-feature-doc")], [], errors)

        target = {"path": PLAN, "action": "amend_other_feature", "expect_digest": DIGEST}
        errors = VWO.validate_worker_result(
            _blocked_result(), WORKER, envelope=_envelope(targets=[target])
        )
        self.assertEqual([e for e in errors if e["code"].startswith("other-feature-doc")], [], errors)

    def test_ac1_the_validator_rejects_the_own_feature_tasks_path_with_the_scope_code(self):
        own_plan = "feature-docs/self/tasks/task0001.md"
        errors = VWO.validate_worker_result(_request_result(own_plan), WORKER, envelope=_envelope())
        scope = [e for e in errors if e["code"] == "other-feature-doc-scope"]
        self.assertEqual(len(scope), 1, errors)
        self.assertIn(own_plan, scope[0]["message"])


# ---------------------------------------------------------------------------
# Builders for the validator calls
# ---------------------------------------------------------------------------

def _envelope(targets=(), phase="create-plan", feature=OWN):
    return {
        "schema_version": 1,
        "request_id": "req-1",
        "phase": phase,
        "feature": feature,
        "input_revision": {"input_digest": "sha256:x"},
        "write_policy": {"targets": [copy.deepcopy(t) for t in targets]},
        "allowed_write_roots": ["feature-docs/%s" % feature],
    }


def _result(payload, patch, written=(), worker=WORKER, status="completed"):
    return {
        "schema_version": 1,
        "worker": worker,
        "request_id": "req-1",
        "status": status,
        "input_revision": {"input_digest": "sha256:x"},
        "mode_echo": None,
        "payload": payload,
        "workflow_patch": patch,
        "written_artifacts": list(written),
        "question_packet": None,
        "blocking_reason": None,
    }


def _request_result(path):
    payload = {"other_feature_doc_requests": [{"path": path, "reason": "the plan needs it"}]}
    return _result(payload, None)


def _blocked_result():
    result = _result({}, None, status="blocked")
    result["blocking_reason"] = "nothing to do"
    return result


def _patch(operation="replace_planning", entries=None, carried=None, mode=None):
    mode = mode or ("replace_all" if operation == "replace_planning" else "append")
    tasks_patch = {"mode": mode}
    if entries is not None:
        tasks_patch["entries"] = entries
    if carried is not None:
        tasks_patch["carried_task_ids"] = carried
    if mode == "append":
        tasks_patch["expected_next_task_id"] = "task0002"
    return {
        "schema_version": 1,
        "patch_id": "create-plan-p0001",
        "base_input_digest": DIGEST,
        "base_workflow_blob": BLOB,
        "operation": operation,
        "preserve": ["workflow.implement.base_commit"] if operation == "append_rework" else [],
        "requirements_patch": None,
        "step_patches": [],
        "tasks_patch": tasks_patch,
    }


def _entry():
    return {
        "complexity": "low",
        "domains": [],
        "files": ["src/a.py"],
        "initial_status": "pending",
        "plan": "tasks/task0001.md",
        "requirements": ["FR1"],
        "skills": [],
        "title": "A task",
    }


def _fix(path=PLAN):
    return {"path": path, "change": "reworded the criterion", "reason": "the plan relied on it"}


def _only(errors, code):
    return [e for e in errors if e["code"] == code]


class Fixture:
    """A git repository holding another feature's task plan as committed at
    dispatch (C7), the commit's full id, and the amended plan in the work tree."""

    def __init__(self, directory):
        self.path = str(directory)
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(directory),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
        self.git("init", "-q")
        plan = Path(self.path, PLAN)
        plan.parent.mkdir(parents=True)
        plan.write_text(PLAN_AT_DISPATCH, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "plan at dispatch")
        self.base_commit = self.git("rev-parse", "HEAD").strip()
        plan.write_text(PLAN_AMENDED, encoding="utf-8")

    def git(self, *args):
        completed = subprocess.run(
            ["git", *args], cwd=self.path, env=self.env, capture_output=True, text=True, timeout=120
        )
        if completed.returncode != 0:
            raise AssertionError("git %s failed: %s" % (" ".join(args), completed.stderr))
        return completed.stdout


# ---------------------------------------------------------------------------
# AC-3: zero-task admission
# ---------------------------------------------------------------------------

DRY_RUN_DIGEST_SOURCE = {
    "answers_digest": "sha256:" + "2" * 64,
    "digest_inputs": {"feature-docs/self/SPEC.md": "sha256:" + "1" * 64},
    "mode": "interactive",
    "value_inputs": {"task_description": None},
    "worker": WORKER,
    "workflow_blob": BLOB,
    "write_policy_digest": "sha256:" + "3" * 64,
}


def _initial_planning_workflow():
    return {
        "feature": OWN,
        "project": {"license": "MIT"},
        "requirements": {},
        "schema_version": 1,
        "tasks": {},
        "workflow": [
            {"completed_at_commit": "a" * 40, "id": "create-spec", "status": "completed"},
            {"id": "create-plan", "status": "pending"},
            {"base_commit": BASE_COMMIT_OF_FEATURE, "id": "implement", "status": "pending"},
            {"id": "review", "status": "pending"},
            {"id": "verify", "status": "pending"},
        ],
    }


ABSENT = object()  # a key the built patch does not carry


def _registered_task():
    return {
        "branch": None,
        "complexity": "low",
        "domains": [],
        "files": ["src/a.py"],
        "notes": None,
        "plan": "tasks/task0001.md",
        "requirements": ["FR1"],
        "skills": [],
        "status": "pending",
        "title": "A task",
    }


def _workflow_with_tasks(tasks):
    """The Initial-planning workflow with its `tasks` replaced (ABSENT: no
    `tasks` key at all)."""
    workflow = _initial_planning_workflow()
    if tasks is ABSENT:
        del workflow["tasks"]
    else:
        workflow["tasks"] = tasks
    return workflow


def _patch_of(entries=ABSENT, carried=ABSENT, dry_run=False):
    """A `replace_planning` patch whose `tasks_patch` carries the given
    `entries` and `carried_task_ids` values as they are (ABSENT: no key)."""
    patch = _patch()
    if entries is not ABSENT:
        patch["tasks_patch"]["entries"] = copy.deepcopy(entries)
    if carried is not ABSENT:
        patch["tasks_patch"]["carried_task_ids"] = copy.deepcopy(carried)
    if dry_run:
        patch["base_input_digest"] = VWO.normalize_json_sha256(DRY_RUN_DIGEST_SOURCE)
    return patch


def _patch_with_tasks_patch(value, dry_run=False):
    """A `replace_planning` patch whose `tasks_patch` is `value` as it is
    (ABSENT: the key is left out)."""
    patch = _patch()
    if value is ABSENT:
        del patch["tasks_patch"]
    else:
        patch["tasks_patch"] = copy.deepcopy(value)
    if dry_run:
        patch["base_input_digest"] = VWO.normalize_json_sha256(DRY_RUN_DIGEST_SOURCE)
    return patch


# The values the patch validation and the in-memory apply read as no entry.
ENTRIES_READ_AS_NO_ENTRY = (
    ("empty list", []),
    ("empty string", ""),
    ("zero", 0),
    ("false", False),
    ("null", None),
    ("empty mapping", {}),
    ("absent", ABSENT),
)
# Non-empty entries values that are not mappings.
ENTRIES_NOT_A_MAPPING = (
    ("non-empty list", [1]),
    ("non-empty string", "x"),
    ("non-zero number", 5),
    ("true", True),
)
# Carried values read as no carried task whose spelling is not a list.
CARRIED_FALSE_VALUES = (
    ("empty string", ""),
    ("zero", 0),
    ("false", False),
    ("empty mapping", {}),
)
# Values of `tasks_patch` that are absent or not a mapping.
TASKS_PATCH_NOT_A_MAPPING = (
    ("absent", ABSENT),
    ("null", None),
    ("empty string", ""),
    ("zero", 0),
    ("false", False),
    ("empty list", []),
    ("empty mapping", {}),
    ("non-empty string", "x"),
    ("non-empty list", [1]),
    ("non-zero number", 5),
    ("true", True),
)
NO_FIX_PAYLOADS = (
    ("fix list absent", {"task_index": {}}),
    ("fix list empty", {"task_index": {}, "other_feature_doc_fixes": []}),
    ("fix list not a list", {"task_index": {}, "other_feature_doc_fixes": "x"}),
)


def _no_entry_cases():
    """(label, entries, carried, workflow): no entry and no carried ID, on a
    workflow.yaml of the Initial-planning path with no registered task."""
    return [
        ("entries %s" % label, entries, ABSENT, _workflow_with_tasks({}))
        for label, entries in ENTRIES_READ_AS_NO_ENTRY
    ]


def _no_carried_task_cases():
    """(label, entries, carried, workflow): empty entries and carried IDs that
    carry no task of the supplied workflow."""
    cases = []
    for tasks_label, tasks in (
        ("tasks absent", ABSENT),
        ("tasks empty", {}),
        ("tasks of other ids", {"task0007": _registered_task()}),
    ):
        cases.append(
            ("carried ids unregistered, %s" % tasks_label, {}, ["task0001", "task0002"], _workflow_with_tasks(tasks))
        )
    for label, carried in CARRIED_FALSE_VALUES:
        cases.append(("carried %s" % label, {}, carried, _workflow_with_tasks({})))
    return cases


class TestZeroTaskAdmission(unittest.TestCase):
    """AC-3 (FR5, TM-2): C3 of the feature's IMPLEMENTATION.md."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.fixture = Fixture(holder.name)
        self.target = {"path": PLAN, "action": "amend_other_feature", "expect_digest": DIGEST}

    # -- helpers ---------------------------------------------------------

    def zero_patch(self, dry_run=False, **over):
        patch = _patch(entries={}, **over)
        if dry_run:
            patch["base_input_digest"] = VWO.normalize_json_sha256(DRY_RUN_DIGEST_SOURCE)
        return patch

    def validate(self, payload, patch, fixes_granted=True, dry_run=False, worker=WORKER, written=None, workflow=None):
        """`workflow` is the workflow.yaml given through `--workflow`; a dry run
        takes the Initial-planning workflow when none is given."""
        targets = [self.target] if fixes_granted else []
        if written is None:
            written = [PLAN] if fixes_granted else []
        kwargs = {}
        if workflow is not None:
            kwargs["workflow"] = copy.deepcopy(workflow)
        if dry_run:
            kwargs.setdefault("workflow", _initial_planning_workflow())
            kwargs.update(
                digest_source=copy.deepcopy(DRY_RUN_DIGEST_SOURCE),
                dry_run=True,
            )
        return VWO.validate_worker_result(
            _result(payload, patch, written=written, worker=worker),
            worker,
            envelope=_envelope(targets=targets),
            target_repo=self.fixture.path,
            base_commit=self.fixture.base_commit,
            **kwargs,
        )

    # -- a declared fix admits the zero-task result ------------------------

    def test_ac3_a_zero_task_result_with_a_declared_fix_validates(self):
        payload = {"task_index": {}, "other_feature_doc_fixes": [_fix()]}
        errors = self.validate(payload, self.zero_patch())
        self.assertEqual(errors, [])

    def test_ac3_a_zero_task_result_with_a_declared_fix_validates_under_dry_run_apply(self):
        payload = {"task_index": {}, "other_feature_doc_fixes": [_fix()]}
        errors = self.validate(payload, self.zero_patch(dry_run=True), dry_run=True)
        self.assertEqual(errors, [])

    def test_ac3_a_null_or_empty_carried_list_and_a_null_entries_value_count_as_none(self):
        payload = {"task_index": {}}
        for label, patch in (
            ("entries null", _patch(entries=None)),
            ("entries absent", _patch()),
            ("carried null", dict(_patch(entries={}), tasks_patch={"mode": "replace_all", "entries": {}, "carried_task_ids": None})),
            ("carried empty", _patch(entries={}, carried=[])),
        ):
            with self.subTest(label):
                errors = self.validate(payload, patch)
                self.assertEqual(len(_only(errors, ENTRIES_CODE)), 1, errors)

    # -- no declared fix rejects it with exactly one tasks_patch.entries error

    def test_ac3_an_absent_empty_or_non_list_fix_list_is_one_tasks_patch_entries_error(self):
        for label, payload in (
            ("absent", {"task_index": {}}),
            ("empty list", {"task_index": {}, "other_feature_doc_fixes": []}),
            ("null", {"task_index": {}, "other_feature_doc_fixes": None}),
            ("string", {"task_index": {}, "other_feature_doc_fixes": "x"}),
            ("mapping", {"task_index": {}, "other_feature_doc_fixes": {"path": PLAN}}),
            ("number", {"task_index": {}, "other_feature_doc_fixes": 5}),
        ):
            for dry_run in (False, True):
                with self.subTest(label=label, dry_run=dry_run):
                    errors = self.validate(
                        payload, self.zero_patch(dry_run=dry_run), fixes_granted=False, dry_run=dry_run
                    )
                    found = _only(errors, ENTRIES_CODE)
                    self.assertEqual(len(found), 1, errors)
                    self.assertIn("other-feature fix", found[0]["message"])

    def test_ac3_the_error_does_not_quote_the_payload(self):
        marker = "QUOTED-MARKER-ab12"
        payload = {"task_index": {}, "other_feature_doc_fixes": marker}
        errors = self.validate(payload, self.zero_patch(), fixes_granted=False)
        found = _only(errors, ENTRIES_CODE)
        self.assertEqual(len(found), 1, errors)
        self.assertNotIn(marker, found[0]["message"])

    # -- results the check leaves alone -------------------------------------

    def test_ac3_a_result_with_entries_is_not_judged_by_the_check(self):
        payload = {"task_index": {"task0001": {"title": "A task"}}}
        patch = _patch(entries={"task0001": _entry()})
        errors = self.validate(payload, patch, fixes_granted=False)
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_a_result_with_carried_tasks_is_not_judged_by_the_check(self):
        payload = {"task_index": {}}
        patch = _patch(entries={}, carried=["task0001"])
        errors = self.validate(payload, patch, fixes_granted=False)
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_another_operation_is_not_judged_by_the_check(self):
        payload = {"task_index": {}}
        errors = self.validate(payload, _patch(operation="append_rework", entries={}), fixes_granted=False)
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_another_worker_is_not_judged_by_the_check(self):
        payload = {"rework_index": {}, "shared_contract_rationale": "x"}
        errors = self.validate(payload, self.zero_patch(), fixes_granted=False, worker="rework-planner")
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_another_status_is_not_judged_by_the_check(self):
        errors = VWO.validate_worker_result(_blocked_result(), WORKER, envelope=_envelope())
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_a_stage_one_request_result_is_not_judged_by_the_check(self):
        errors = VWO.validate_worker_result(_request_result(PLAN), WORKER, envelope=_envelope())
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_the_fixes_themselves_are_judged_by_the_existing_fix_check(self):
        # The check admits the zero-task result; whether the fix is a good one
        # is the fix check's: a fix of a path that is not granted is its error.
        payload = {"task_index": {}, "other_feature_doc_fixes": [_fix()]}
        errors = self.validate(payload, self.zero_patch(), fixes_granted=False)
        self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)
        self.assertTrue(_only(errors, "other-feature-doc-fix"), errors)

    # -- malformed values raise nothing --------------------------------------

    def test_ac3_a_patch_or_carried_value_of_the_wrong_shape_is_left_to_the_structural_checks(self):
        # The values below are ones the structural checks already tolerate
        # without raising; the check leaves them alone and raises nothing.
        for label, patch in (
            ("patch absent", None),
            ("patch list", [1]),
            ("patch string", "x"),
            ("patch number", 5),
            ("carried string", _patch(entries={}, carried="x")),
            ("carried mapping", _patch(entries={}, carried={"task0001": 1})),
            ("carried number", _patch(entries={}, carried=5)),
        ):
            for payload_label, payload in (
                ("mapping", {"task_index": {}}),
                ("list", []),
                ("string", "x"),
                ("null", None),
            ):
                with self.subTest(patch=label, payload=payload_label):
                    errors = self.validate(payload, patch, fixes_granted=False)
                    self.assertIsInstance(errors, list)
                    self.assertTrue(errors)
                    self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_ac3_a_wrongly_shaped_entries_or_carried_value_keeps_its_own_existing_error(self):
        for label, patch, code in (
            ("entries list", _patch(entries=[1]), ENTRIES_CODE),
            ("carried string", _patch(entries={}, carried="x"), "tasks_patch.carried_task_ids"),
        ):
            with self.subTest(label):
                errors = self.validate({"task_index": {}}, patch, fixes_granted=False)
                self.assertEqual(len(_only(errors, code)), 1, errors)

    def test_ac3_a_payload_that_is_not_a_mapping_raises_nothing_on_the_zero_task_path(self):
        for label, payload in (("list", []), ("string", "x"), ("number", 5), ("null", None)):
            with self.subTest(payload=label):
                errors = self.validate(payload, self.zero_patch(), fixes_granted=False)
                self.assertTrue(_only(errors, "payload"), errors)
                self.assertLessEqual(len(_only(errors, ENTRIES_CODE)), 1, errors)

    # -- task0005 AC-1: every reading of "no entry" -------------------------------

    def test_task0005_ac1_any_value_read_as_no_entry_with_no_carried_task_and_no_fix_is_one_error(self):
        for label, entries, carried, workflow in _no_entry_cases():
            for payload_label, payload in NO_FIX_PAYLOADS:
                for dry_run in (False, True):
                    with self.subTest(case=label, payload=payload_label, dry_run=dry_run):
                        errors = self.validate(
                            payload,
                            _patch_of(entries, carried, dry_run=dry_run),
                            fixes_granted=False,
                            dry_run=dry_run,
                            workflow=workflow,
                        )
                        found = _only(errors, ENTRIES_CODE)
                        self.assertEqual(len(found), 1, errors)
                        self.assertIn("other-feature fix", found[0]["message"])

    # -- task0005 AC-2: carried IDs that carry no registered task -------------------

    def test_task0005_ac2_carried_ids_that_carry_no_task_of_the_workflow_are_one_error(self):
        for label, entries, carried, workflow in _no_carried_task_cases():
            for payload_label, payload in NO_FIX_PAYLOADS:
                for dry_run in (False, True):
                    with self.subTest(case=label, payload=payload_label, dry_run=dry_run):
                        errors = self.validate(
                            payload,
                            _patch_of(entries, carried, dry_run=dry_run),
                            fixes_granted=False,
                            dry_run=dry_run,
                            workflow=workflow,
                        )
                        found = _only(errors, ENTRIES_CODE)
                        self.assertEqual(len(found), 1, errors)
                        self.assertIn("other-feature fix", found[0]["message"])

    def test_task0005_ac2_a_carried_list_of_non_strings_carries_no_task_and_raises_nothing(self):
        workflow = _workflow_with_tasks({"task0001": _registered_task()})
        carried = [5, None, ["task0001"], {"task0001": 1}, True]
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run):
                errors = self.validate(
                    {"task_index": {}},
                    _patch_of({}, carried, dry_run=dry_run),
                    fixes_granted=False,
                    dry_run=dry_run,
                    workflow=workflow,
                )
                self.assertEqual(len(_only(errors, ENTRIES_CODE)), 1, errors)

    # -- task0005 AC-3: a declared fix, a carried registered task, no workflow ------

    def test_task0005_ac3_a_declared_fix_admits_every_case_that_leaves_the_task_set_empty(self):
        payload = {"task_index": {}, "other_feature_doc_fixes": [_fix()]}
        for label, entries, carried, workflow in _no_entry_cases() + _no_carried_task_cases():
            for dry_run in (False, True):
                with self.subTest(case=label, dry_run=dry_run):
                    errors = self.validate(
                        payload,
                        _patch_of(entries, carried, dry_run=dry_run),
                        dry_run=dry_run,
                        workflow=workflow,
                    )
                    self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_task0005_ac3_a_carried_id_registered_in_the_supplied_workflow_carries_a_task(self):
        workflow = _workflow_with_tasks({"task0001": _registered_task()})
        for label, carried in (
            ("registered id", ["task0001"]),
            ("registered id after an unregistered one", ["task0009", "task0001"]),
        ):
            for dry_run in (False, True):
                with self.subTest(case=label, dry_run=dry_run):
                    errors = self.validate(
                        {"task_index": {}},
                        _patch_of({}, carried, dry_run=dry_run),
                        fixes_granted=False,
                        dry_run=dry_run,
                        workflow=workflow,
                    )
                    self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    def test_task0005_ac3_without_a_workflow_a_non_empty_carried_list_carries_a_task(self):
        for label, carried in (("one id", ["task0001"]), ("ids no workflow could register", ["task0009", "task0010"])):
            with self.subTest(case=label):
                errors = self.validate({"task_index": {}}, _patch_of({}, carried), fixes_granted=False)
                self.assertEqual(_only(errors, ENTRIES_CODE), [], errors)

    # -- task0005 AC-4: values outside the readings never admit a result -------------

    def test_task0005_ac4_a_non_empty_entries_value_that_is_not_a_mapping_is_rejected(self):
        for label, entries in ENTRIES_NOT_A_MAPPING:
            for dry_run in (False, True):
                with self.subTest(entries=label, dry_run=dry_run):
                    errors = self.validate(
                        {"task_index": {}},
                        _patch_of(entries, dry_run=dry_run),
                        fixes_granted=False,
                        dry_run=dry_run,
                        workflow=_initial_planning_workflow(),
                    )
                    self.assertEqual(len(_only(errors, ENTRIES_CODE)), 1, errors)

    def test_task0005_ac4_a_tasks_patch_that_is_absent_or_not_a_mapping_is_rejected(self):
        for label, value in TASKS_PATCH_NOT_A_MAPPING:
            for dry_run in (False, True):
                with self.subTest(tasks_patch=label, dry_run=dry_run):
                    errors = self.validate(
                        {"task_index": {}},
                        _patch_with_tasks_patch(value, dry_run=dry_run),
                        fixes_granted=False,
                        dry_run=dry_run,
                        workflow=_initial_planning_workflow(),
                    )
                    self.assertTrue(errors)
                    self.assertTrue(
                        {e["code"] for e in errors} & {"tasks_patch", "tasks_patch.mode", ENTRIES_CODE},
                        errors,
                    )

    def test_task0005_ac4_a_tasks_patch_that_is_not_a_mapping_raises_nothing_without_a_workflow(self):
        for label, value in TASKS_PATCH_NOT_A_MAPPING:
            with self.subTest(tasks_patch=label):
                errors = self.validate({"task_index": {}}, _patch_with_tasks_patch(value), fixes_granted=False)
                self.assertTrue(errors)


# ---------------------------------------------------------------------------
# task0005 AC-5: the exit code through the command line entry point
# ---------------------------------------------------------------------------

class TestZeroTaskAdmissionExitCodes(unittest.TestCase):
    """AC-5 (NFR2): every input of AC-1, AC-2 and AC-4 ends in exit 1 with the
    errors on stdout; nothing is a traceback and nothing is exit 2."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.work = Path(holder.name)
        (self.work / "repo").mkdir()
        self.fixture = Fixture(self.work / "repo")
        self.feature_dir = Path(self.fixture.path, "feature-docs", OWN)
        self.feature_dir.mkdir(parents=True)

    def dump(self, name, value):
        path = self.work / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return str(path)

    def run_main(self, patch, workflow, dry_run):
        argv = [
            "--kind", "worker-result",
            "--worker", WORKER,
            "--input", self.dump("result.json", _result({"task_index": {}}, patch)),
            "--input-envelope", self.dump("envelope.json", _envelope()),
            "--workflow", self.dump("workflow.json", workflow),
            "--target-repo", self.fixture.path,
            "--base-commit", self.fixture.base_commit,
            "--feature-dir", str(self.feature_dir),
        ]
        if dry_run:
            argv += ["--dry-run-apply", "--digest-source", self.dump("digest.json", DRY_RUN_DIGEST_SOURCE)]
        out, err_stream = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err_stream):
            code = VWO.main(argv)
        return code, out.getvalue(), err_stream.getvalue()

    def assert_exit_one(self, patch, workflow, dry_run):
        code, out, err_text = self.run_main(patch, workflow, dry_run)
        self.assertEqual(code, 1, err_text)
        self.assertNotIn("Traceback", err_text)
        self.assertNotIn("execution error", err_text)
        self.assertTrue(json.loads(out)["errors"])

    def test_task0005_ac5_the_inputs_of_ac1_and_ac2_exit_1(self):
        for label, entries, carried, workflow in _no_entry_cases() + _no_carried_task_cases():
            for dry_run in (False, True):
                with self.subTest(case=label, dry_run=dry_run):
                    self.assert_exit_one(_patch_of(entries, carried, dry_run=dry_run), workflow, dry_run)

    def test_task0005_ac5_the_inputs_of_ac4_exit_1(self):
        for label, entries in ENTRIES_NOT_A_MAPPING:
            for dry_run in (False, True):
                with self.subTest(entries=label, dry_run=dry_run):
                    self.assert_exit_one(_patch_of(entries, dry_run=dry_run), _initial_planning_workflow(), dry_run)
        for label, value in TASKS_PATCH_NOT_A_MAPPING:
            for dry_run in (False, True):
                with self.subTest(tasks_patch=label, dry_run=dry_run):
                    self.assert_exit_one(
                        _patch_with_tasks_patch(value, dry_run=dry_run), _initial_planning_workflow(), dry_run
                    )


# ---------------------------------------------------------------------------
# AC-7: the byte-pin refresh comment and the imports
# ---------------------------------------------------------------------------

class TestBytePinAndHygiene(unittest.TestCase):
    """AC-7 (NFR2, NFR5)."""

    MARKER = "cross-feature-plan-edit/task0003"
    TASK0005_MARKER = "cross-feature-plan-edit/task0005"

    def pin_comment(self, marker=None):
        marker = marker or self.MARKER
        text = GATE_VOCAB_TEST_PATH.read_text(encoding="utf-8")
        self.assertIn(marker, text)
        start = text.rindex(marker)
        end = text.index("VALIDATE_WORKER_OUTPUT_SHA256 = (", start)
        return re.sub(r"\s+", " ", re.sub(r"^\s*#", " ", text[start:end], flags=re.MULTILINE))

    def test_ac7_the_pin_is_preceded_by_a_refresh_comment_naming_this_task(self):
        comment = self.pin_comment()
        self.assertIn("other_feature_doc_in_scope", comment)
        self.assertIn("tasks_patch.entries", comment)

    def test_task0005_ac7_the_pin_is_preceded_by_a_refresh_comment_naming_task0005(self):
        comment = self.pin_comment(self.TASK0005_MARKER)
        self.assertIn("_zero_task_admission_errors", comment)
        self.assertIn("carried_task_ids", comment)

    def test_task0005_ac7_every_refresh_comment_of_this_feature_is_kept(self):
        text = GATE_VOCAB_TEST_PATH.read_text(encoding="utf-8")
        for earlier in (
            "Refreshed again by cross-feature-plan-edit/task0001",
            "Refreshed again by cross-feature-plan-edit/task0003",
        ):
            with self.subTest(earlier=earlier):
                self.assertIn(earlier, text)

    def test_ac7_every_earlier_refresh_comment_is_kept(self):
        text = GATE_VOCAB_TEST_PATH.read_text(encoding="utf-8")
        for earlier in (
            "Refreshed again by plan-feature-docs-route/task0005",
            "Refreshed again by plan-feature-docs-route/task0004",
            "Refreshed again by plan-feature-docs-route/task0006",
            "Refreshed again by workflow-transition-script/task0001",
        ):
            with self.subTest(earlier=earlier):
                self.assertIn(earlier, text)

    def test_ac7_the_pin_assignment_still_exists(self):
        text = GATE_VOCAB_TEST_PATH.read_text(encoding="utf-8")
        self.assertRegex(text, r"VALIDATE_WORKER_OUTPUT_SHA256 = \(\s*\"[0-9a-f]{64}\"\s*\)")

    def test_ac7_the_module_imports_the_standard_library_only(self):
        tree = ast.parse(THIS_FILE.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add(node.module.split(".")[0])
        self.assertEqual(sorted(name for name in imported if name not in sys.stdlib_module_names), [])


if __name__ == "__main__":
    unittest.main()
