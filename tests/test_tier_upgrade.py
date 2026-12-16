"""Tests for `tier.py upgrade` and `tier.py upgrade-complete`
(feature-docs/tier-verify-retrospect-scripts, task0001; FR2, FR6, NFR2 to NFR4;
TS-6, TM-3).

`upgrade` reads `workflow.yaml` and returns the ordered write_set of a one-step
tier upgrade without writing anything; `upgrade-complete` writes the completion
record `phase-state/tier-upgrade.yaml` for the tier now recorded in
`workflow.yaml`.

The script runs as a child process with the interpreter's no-bytecode flag,
except in the one test that runs it without that flag and compares the listing
of `em-workflow/` before and after. The script is also loaded in-process (by
file path, bytecode writing off while the module body runs) for one purpose:
to read the written YAML through the module's own loader, so this module never
imports PyYAML (test code imports the standard library only). `workflow.yaml`
fixtures are written as literal YAML text.

Covers task0001 Acceptance Criteria
(feature-docs/tier-verify-retrospect-scripts/tasks/task0001.md):

- AC-4 (TS-6): the write_set for `minimal`, `reduced` and `full` with trigger
  `review` and with trigger `verify`; `workflow.yaml` stays byte-identical;
  the completion record for `reduced` and `full`, a failure for `minimal`.
- AC-7 (TM-3, NFR2, NFR4): the failure surface and the bytecode check, for the
  upgrade and upgrade-complete subcommands.

Covers task0008 Acceptance Criterion AC-6
(feature-docs/tier-verify-retrospect-scripts/tasks/task0008.md; TS-12, SC-4,
SC-11): `upgrade-complete` reads the current feature's own `workflow.yaml`
without following a link.

Covers yaml-load-expansion-limits task0001 (feature-docs/yaml-load-expansion-limits/
tasks/task0001.md; FR1, FR3, FR6; TS-1 to TS-3, TS-6, TS-7): both subcommands
read `workflow.yaml` through the common module (em-workflow/scripts/
bounded_yaml.py). `TestWorkflowIsReadThroughTheCommonModule` runs the
adversarial documents (a circular alias, multi-level wide aliases, fan-out-2
aliases, a merge-key chain) in a child limited to 20 seconds and 2 GiB of
address space, the merge-key refusal for both subcommands (the same file
without the key succeeds for both), and each common limit exactly at the limit
and one unit over.
"""

import ast
import datetime
import contextlib
import importlib.util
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

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_DIR = REPO_ROOT / "em-workflow"
TIER_SCRIPT = EM_WORKFLOW_DIR / "scripts" / "tier.py"
THIS_TEST_FILE = Path(__file__).resolve()

UNIQUE_VALUE = "uniq-value-8d2e41"
UNIQUE_PATH = "uniq-path-6c0b93"
ORIGIN_ID = "finding-007"
COMMIT_40 = "0123456789abcdef0123456789abcdef01234567"
COMMIT_64 = "0123456789abcdef" * 4

RFC3339_WITH_OFFSET = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)"
)

# One fixed sentence per trigger, naming the trigger (SC-3).
REASONS = {
    "review": "Tier upgrade triggered by a critical finding in the review step.",
    "verify": "Tier upgrade triggered by a failed verify step.",
}


def load_tier_module():
    spec = importlib.util.spec_from_file_location(
        "_tier_under_test_upgrade", TIER_SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


tier = load_tier_module()

USER_SITE_BASE = site.getuserbase()


def run_tier(*args, bytecode=False, cwd=None, timeout=60, memory_limit=None):
    """tier.py as a child process; `memory_limit` (bytes of address space)
    keeps a runaway child from taking the machine's memory."""
    env = dict(os.environ)
    env["PYTHONUSERBASE"] = USER_SITE_BASE
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    command = [sys.executable]
    if not bytecode:
        command.append("-B")
    command.append(str(TIER_SCRIPT))
    command.extend(str(arg) for arg in args)

    def limit_memory():
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))

    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        preexec_fn=limit_memory if memory_limit is not None else None,
    )


def strict_json_loads(text):
    def reject(token):
        raise ValueError(f"non-finite JSON token encountered: {token}")

    return json.loads(text, parse_constant=reject)


def listing(root):
    return sorted(
        os.path.relpath(os.path.join(directory, name), root)
        for directory, dirs, files in os.walk(root)
        for name in dirs + files
    )


def snapshot(root):
    state = {}
    for relative in listing(root):
        path = Path(root) / relative
        if path.is_file():
            state[relative] = (path.read_bytes(), path.stat().st_mtime_ns)
        else:
            state[relative] = None
    return state


def workflow_text(tier_line="tier: minimal", design_status="skipped", steps=None):
    """A workflow.yaml of the shape develop writes: the `tier` line (None for
    none) and the `workflow` list, with the design step's status chosen."""
    lines = ["schema_version: 1", "feature: demo-feature", "goal: |", "  A goal text."]
    if tier_line is not None:
        lines.append(tier_line)
    lines.append("workflow:")
    if steps is None:
        steps = [
            ("create-spec", "completed"),
            ("design", design_status),
            ("create-plan", "completed"),
            ("implement", "completed"),
            ("review", "completed"),
            ("verify", "failed"),
        ]
    for step_id, status in steps:
        lines.append(f"- id: {step_id}")
        lines.append(f"  status: {status}")
    lines.append("tasks: {}")
    return "\n".join(lines) + "\n"


def spec_change_stage(trigger, origin_id=ORIGIN_ID, commit=COMMIT_40):
    return {
        "file": "phase-state/rework.yaml",
        "entries": [
            {
                "key": "spec_change",
                "value": {
                    "reason": REASONS[trigger],
                    "origin_kind": trigger,
                    "origin_id": origin_id,
                    "recorded_at_commit": commit,
                    "consumed": False,
                    "replan_authorized": True,
                },
            }
        ],
    }


def status(step_id, value):
    return {"key": f"workflow.{step_id}.status", "value": value}


MINIMAL_WORKFLOW_STAGE = {
    "file": "workflow.yaml",
    "entries": [
        {"key": "tier", "value": "reduced"},
        status("create-spec", "needs_update"),
        status("create-plan", "needs_update"),
    ],
}
REDUCED_WORKFLOW_STAGE_WITH_DESIGN = {
    "file": "workflow.yaml",
    "entries": [
        {"key": "tier", "value": "full"},
        status("create-spec", "needs_update"),
        status("design", "pending"),
        status("create-plan", "needs_update"),
    ],
}
REDUCED_WORKFLOW_STAGE_WITHOUT_DESIGN = {
    "file": "workflow.yaml",
    "entries": [
        {"key": "tier", "value": "full"},
        status("create-spec", "needs_update"),
        status("create-plan", "needs_update"),
    ],
}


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


class UpgradeTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # The script refuses a path whose real path differs: the root is the
        # real path of the created directory.
        self.root = Path(os.path.realpath(temporary.name))
        self.feature_dir = self.root / "feature-docs" / "demo-feature"
        self.feature_dir.mkdir(parents=True)
        self.workflow_path = self.feature_dir / "workflow.yaml"

    def put_workflow(self, text):
        self.workflow_path.write_text(text, encoding="utf-8")
        return str(self.workflow_path)

    def upgrade_args(
        self,
        trigger="review",
        origin_id=ORIGIN_ID,
        commit=COMMIT_40,
        workflow=None,
    ):
        return [
            "upgrade",
            "--workflow",
            workflow or str(self.workflow_path),
            "--trigger",
            trigger,
            "--origin-id",
            origin_id,
            "--recorded-at-commit",
            commit,
        ]

    def upgrade(self, **kwargs):
        completed = run_tier(*self.upgrade_args(**kwargs))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        self.assertTrue(completed.stdout.endswith("\n"))
        self.assertEqual(len(completed.stdout.splitlines()), 1)
        return strict_json_loads(completed.stdout)

    def complete(self, directory=None):
        return run_tier("upgrade-complete", "--feature-dir", str(directory or self.feature_dir))

    def assert_failure(self, completed, code, status=1, name=None, absent=()):
        self.assertEqual(completed.returncode, status, completed.stderr)
        self.assertEqual(completed.stdout, "")
        self.assertTrue(completed.stderr.endswith("\n"), repr(completed.stderr))
        self.assertEqual(completed.stderr.count("\n"), 1, completed.stderr)
        expected = code if name is None else f"{code}: {name}"
        self.assertEqual(completed.stderr.rstrip("\n"), expected)
        for value in absent:
            self.assertNotIn(value, completed.stderr)


# ---------------------------------------------------------------------------
# AC-4 (TS-6): upgrade.
# ---------------------------------------------------------------------------


class TestUpgradeWriteSet(UpgradeTestCase):
    def test_ts6_minimal_upgrades_to_reduced_for_each_trigger(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for trigger in ("review", "verify"):
            with self.subTest(trigger=trigger):
                result = self.upgrade(trigger=trigger)
                self.assertEqual(list(result), ["from_tier", "to_tier", "write_set"])
                self.assertEqual(result["from_tier"], "minimal")
                self.assertEqual(result["to_tier"], "reduced")
                self.assertEqual(
                    result["write_set"],
                    [spec_change_stage(trigger), MINIMAL_WORKFLOW_STAGE],
                )

    def test_ts6_reduced_with_a_skipped_design_upgrades_to_full_for_each_trigger(self):
        self.put_workflow(workflow_text("tier: reduced", design_status="skipped"))
        for trigger in ("review", "verify"):
            with self.subTest(trigger=trigger):
                result = self.upgrade(trigger=trigger)
                self.assertEqual(result["from_tier"], "reduced")
                self.assertEqual(result["to_tier"], "full")
                self.assertEqual(
                    result["write_set"],
                    [spec_change_stage(trigger), REDUCED_WORKFLOW_STAGE_WITH_DESIGN],
                )

    def test_ts6_the_design_entry_appears_only_when_design_is_skipped(self):
        for design_status in ("completed", "pending", "in_progress", "needs_update"):
            with self.subTest(design=design_status):
                self.put_workflow(workflow_text("tier: reduced", design_status))
                result = self.upgrade(trigger="verify")
                self.assertEqual(
                    result["write_set"],
                    [spec_change_stage("verify"), REDUCED_WORKFLOW_STAGE_WITHOUT_DESIGN],
                )
        with self.subTest(design="skipped"):
            self.put_workflow(workflow_text("tier: reduced", "skipped"))
            keys = [
                entry["key"]
                for entry in self.upgrade()["write_set"][1]["entries"]
            ]
            self.assertIn("workflow.design.status", keys)

    def test_ts6_a_skipped_design_is_left_alone_when_upgrading_from_minimal(self):
        self.put_workflow(workflow_text("tier: minimal", design_status="skipped"))
        keys = [entry["key"] for entry in self.upgrade()["write_set"][1]["entries"]]
        self.assertNotIn("workflow.design.status", keys)

    def test_ts6_full_gives_an_empty_write_set(self):
        self.put_workflow(workflow_text("tier: full"))
        for trigger in ("review", "verify"):
            with self.subTest(trigger=trigger):
                self.assertEqual(
                    self.upgrade(trigger=trigger),
                    {"from_tier": "full", "to_tier": None, "write_set": []},
                )

    def test_ts6_an_absent_tier_gives_an_empty_write_set(self):
        self.put_workflow(workflow_text(None))
        for trigger in ("review", "verify"):
            with self.subTest(trigger=trigger):
                self.assertEqual(
                    self.upgrade(trigger=trigger),
                    {"from_tier": None, "to_tier": None, "write_set": []},
                )

    def test_a_full_tier_needs_no_workflow_entries(self):
        self.put_workflow("tier: full\n")
        self.assertEqual(self.upgrade()["write_set"], [])

    def test_the_authorization_record_comes_first_and_holds_the_whole_record(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for trigger in ("review", "verify"):
            with self.subTest(trigger=trigger):
                stages = self.upgrade(trigger=trigger, origin_id="a.b_c-9", commit=COMMIT_64)[
                    "write_set"
                ]
                self.assertEqual([stage["file"] for stage in stages], [
                    "phase-state/rework.yaml",
                    "workflow.yaml",
                ])
                self.assertEqual(list(stages[0]), ["file", "entries"])
                (entry,) = stages[0]["entries"]
                self.assertEqual(list(entry), ["key", "value"])
                self.assertEqual(entry["key"], "spec_change")
                self.assertEqual(
                    list(entry["value"]),
                    [
                        "reason",
                        "origin_kind",
                        "origin_id",
                        "recorded_at_commit",
                        "consumed",
                        "replan_authorized",
                    ],
                )
                self.assertEqual(entry["value"], spec_change_stage(
                    trigger, "a.b_c-9", COMMIT_64
                )["entries"][0]["value"])
                self.assertIs(entry["value"]["consumed"], False)
                self.assertIs(entry["value"]["replan_authorized"], True)

    def test_the_reason_is_one_fixed_sentence_naming_the_trigger(self):
        self.put_workflow(workflow_text("tier: minimal"))
        reasons = {}
        for trigger in ("review", "verify"):
            first = self.upgrade(trigger=trigger, origin_id="id-1")
            second = self.upgrade(trigger=trigger, origin_id="id-2", commit=COMMIT_64)
            reason = first["write_set"][0]["entries"][0]["value"]["reason"]
            self.assertEqual(
                reason, second["write_set"][0]["entries"][0]["value"]["reason"]
            )
            self.assertEqual(reason, REASONS[trigger])
            self.assertIn(trigger, reason)
            reasons[trigger] = reason
        self.assertNotEqual(reasons["review"], reasons["verify"])
        self.assertNotIn(UNIQUE_VALUE, json.dumps(reasons))

    def test_a_commit_of_either_accepted_length_is_taken_as_it_is(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for commit in (COMMIT_40, COMMIT_64):
            with self.subTest(length=len(commit)):
                stages = self.upgrade(commit=commit)["write_set"]
                self.assertEqual(
                    stages[0]["entries"][0]["value"]["recorded_at_commit"], commit
                )

    def test_a_workflow_with_other_entries_and_keys_is_read_by_the_ones_it_needs(self):
        text = (
            "tier: reduced\n"
            "unrelated: [1, 2, 3]\n"
            "workflow:\n"
            "- not-a-mapping\n"
            "- id: create-spec\n"
            "  status: completed\n"
            "  artifacts: [SPEC.md]\n"
            "- id: design\n"
            "  status: skipped\n"
            "  skipped_reason: no UI\n"
            "- id: create-plan\n"
            "  status: completed\n"
        )
        self.put_workflow(text)
        self.assertEqual(
            self.upgrade()["write_set"][1], REDUCED_WORKFLOW_STAGE_WITH_DESIGN
        )

    def test_upgrade_leaves_workflow_yaml_byte_identical_and_writes_nothing(self):
        for tier_line in ("tier: minimal", "tier: reduced", "tier: full", None):
            with self.subTest(tier=tier_line):
                self.put_workflow(workflow_text(tier_line))
                before = snapshot(self.root)
                for trigger in ("review", "verify"):
                    self.upgrade(trigger=trigger)
                self.assertEqual(snapshot(self.root), before)

    def test_upgrade_runs_in_a_working_directory_it_never_writes_to(self):
        self.put_workflow(workflow_text("tier: minimal"))
        workdir = self.root / "workdir"
        workdir.mkdir()
        completed = run_tier(*self.upgrade_args(), cwd=workdir)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(listing(workdir), [])


class TestUpgradeFailures(UpgradeTestCase):
    def test_a_tier_outside_the_three_is_an_error(self):
        for label, line in (
            ("unknown word", "tier: maximal"),
            ("empty", "tier: ''"),
            ("number", "tier: 3"),
            ("null", "tier:"),
            ("list", "tier: [full]"),
            ("mapping", "tier: {a: b}"),
            ("another case", "tier: Full"),
        ):
            with self.subTest(tier=label):
                before = self.put_workflow(workflow_text(line))
                completed = run_tier(*self.upgrade_args())
                self.assert_failure(completed, "tier-invalid")
                self.assertEqual(self.workflow_path.read_text(encoding="utf-8"), workflow_text(line))
                self.assertEqual(before, str(self.workflow_path))

    def test_a_missing_workflow_entry_is_an_error_naming_the_step(self):
        cases = (
            ("tier: minimal", [("create-plan", "completed"), ("design", "skipped")], "create-spec"),
            ("tier: minimal", [("create-spec", "completed"), ("design", "skipped")], "create-plan"),
            ("tier: reduced", [("create-spec", "completed"), ("create-plan", "completed")], "design"),
            ("tier: reduced", [("design", "skipped"), ("create-plan", "completed")], "create-spec"),
            ("tier: reduced", [("create-spec", "completed"), ("design", "skipped")], "create-plan"),
        )
        for tier_line, steps, missing in cases:
            with self.subTest(tier=tier_line, missing=missing):
                self.put_workflow(workflow_text(tier_line, steps=steps))
                completed = run_tier(*self.upgrade_args())
                self.assert_failure(completed, "workflow-invalid", name=missing)

    def test_a_workflow_without_a_list_of_steps_is_an_error(self):
        for label, text in (
            ("no workflow key", "tier: minimal\n"),
            ("workflow is a mapping", "tier: minimal\nworkflow: {create-spec: completed}\n"),
            ("workflow is empty", "tier: minimal\nworkflow: []\n"),
        ):
            with self.subTest(form=label):
                self.put_workflow(text)
                completed = run_tier(*self.upgrade_args())
                self.assertEqual(completed.returncode, 1, completed.stderr)
                self.assertEqual(completed.stdout, "")
                self.assertTrue(completed.stderr.startswith("workflow-invalid"))
                self.assertEqual(completed.stderr.count("\n"), 1)

    def test_an_unreadable_workflow_file_is_an_error_without_its_path(self):
        missing = str(self.root / UNIQUE_PATH / "workflow.yaml")
        completed = run_tier(*self.upgrade_args(workflow=missing))
        self.assert_failure(
            completed, "workflow-unreadable", absent=(UNIQUE_PATH, str(self.root))
        )
        marker = self.root / "marker-created-if-executed"
        for label, text in (
            ("unparseable", "tier: [unbalanced\n"),
            ("a bare string", "just text\n"),
            ("a list", "- tier: minimal\n"),
            ("empty", ""),
            ("an object tag", f"!!python/object/apply:os.system ['touch {marker}']\n"),
        ):
            with self.subTest(content=label):
                self.put_workflow(text)
                completed = run_tier(*self.upgrade_args())
                self.assert_failure(
                    completed, "workflow-unreadable", absent=(str(self.root),)
                )
        self.assertFalse(marker.exists())

    def test_a_directory_in_place_of_the_workflow_file_is_unreadable(self):
        directory = self.root / "a-directory"
        directory.mkdir()
        completed = run_tier(*self.upgrade_args(workflow=str(directory)))
        self.assert_failure(completed, "workflow-unreadable")

    def test_argument_errors_exit_2_with_one_fixed_line_and_no_input_value(self):
        self.put_workflow(workflow_text("tier: minimal"))
        good = self.upgrade_args()
        cases = {
            "missing workflow": [a for a in good if a not in ("--workflow", good[2])],
            "missing trigger": ["upgrade", "--workflow", good[2], "--origin-id", ORIGIN_ID,
                                "--recorded-at-commit", COMMIT_40],
            "missing origin id": ["upgrade", "--workflow", good[2], "--trigger", "review",
                                  "--recorded-at-commit", COMMIT_40],
            "missing commit": ["upgrade", "--workflow", good[2], "--trigger", "review",
                               "--origin-id", ORIGIN_ID],
            "unknown option": good + ["--" + UNIQUE_VALUE, "x"],
            "positional": good + [UNIQUE_VALUE],
            "repeated option": good + ["--trigger", "verify"],
            "no value": ["upgrade", "--workflow"],
        }
        for label, args in cases.items():
            with self.subTest(case=label):
                completed = run_tier(*args)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertEqual(completed.stdout, "")
                self.assertEqual(completed.stderr.count("\n"), 1)
                self.assertTrue(completed.stderr.startswith("argument-error"))
                self.assertNotIn(UNIQUE_VALUE, completed.stderr)
                self.assertNotIn(str(self.root), completed.stderr)

    def test_a_trigger_outside_review_and_verify_is_an_argument_error(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for trigger in (UNIQUE_VALUE, "", "Review", "review ", "rework", "REVIEW"):
            with self.subTest(trigger=trigger):
                completed = run_tier(*self.upgrade_args(trigger=trigger))
                self.assert_failure(
                    completed,
                    "argument-error",
                    status=2,
                    name="--trigger",
                    absent=(UNIQUE_VALUE,),
                )

    def test_an_origin_id_outside_the_token_format_is_an_argument_error(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for label, origin_id in (
            ("empty", ""),
            ("leading dash", "-" + UNIQUE_VALUE),
            ("leading dot", "." + UNIQUE_VALUE),
            ("leading underscore", "_" + UNIQUE_VALUE),
            ("space", "a b" + UNIQUE_VALUE),
            ("slash", "a/b" + UNIQUE_VALUE),
            ("line break", "a\n" + UNIQUE_VALUE),
            ("trailing line break", "a" + UNIQUE_VALUE + "\n"),
            ("non-ascii letter", "café" + UNIQUE_VALUE),
            ("colon", "a:b" + UNIQUE_VALUE),
            ("65 characters", "a" * 65),
        ):
            with self.subTest(origin_id=label):
                completed = run_tier(*self.upgrade_args(origin_id=origin_id))
                self.assert_failure(
                    completed,
                    "argument-error",
                    status=2,
                    name="--origin-id",
                    absent=(UNIQUE_VALUE,),
                )

    def test_an_origin_id_inside_the_token_format_is_accepted(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for origin_id in ("a", "0", "F-1", "x.y_z-1", "a" * 64, "9" + "-" * 63):
            with self.subTest(origin_id=origin_id):
                result = self.upgrade(origin_id=origin_id)
                value = result["write_set"][0]["entries"][0]["value"]
                self.assertEqual(value["origin_id"], origin_id)

    def test_a_commit_that_is_not_40_or_64_lowercase_hex_is_an_argument_error(self):
        self.put_workflow(workflow_text("tier: minimal"))
        for label, commit in (
            ("empty", ""),
            ("39 characters", COMMIT_40[:-1]),
            ("41 characters", COMMIT_40 + "a"),
            ("63 characters", COMMIT_64[:-1]),
            ("65 characters", COMMIT_64 + "a"),
            ("uppercase", COMMIT_40.upper().replace("0", "A")),
            ("non-hex", "g" * 40),
            ("a ref name", "HEAD"),
            ("trailing line break", COMMIT_40 + "\n"),
            ("with spaces", " " + COMMIT_40[1:]),
        ):
            with self.subTest(commit=label):
                completed = run_tier(*self.upgrade_args(commit=commit))
                self.assert_failure(
                    completed, "argument-error", status=2, name="--recorded-at-commit"
                )

    def test_failures_never_echo_the_origin_id_commit_or_path(self):
        self.put_workflow(workflow_text("tier: maximal"))
        origin_id = "id-" + UNIQUE_VALUE
        completed = run_tier(*self.upgrade_args(origin_id=origin_id))
        self.assert_failure(
            completed,
            "tier-invalid",
            absent=(origin_id, UNIQUE_VALUE, COMMIT_40, str(self.root)),
        )


# ---------------------------------------------------------------------------
# AC-4 (TS-6): upgrade-complete.
# ---------------------------------------------------------------------------


class TestUpgradeComplete(UpgradeTestCase):
    @property
    def record_path(self):
        return self.feature_dir / "phase-state" / "tier-upgrade.yaml"

    def test_ts6_a_reduced_tier_gives_a_completion_record_from_minimal(self):
        self.put_workflow(workflow_text("tier: reduced"))
        self.assert_record(from_tier="minimal", to_tier="reduced")

    def test_ts6_a_full_tier_gives_a_completion_record_from_reduced(self):
        self.put_workflow(workflow_text("tier: full"))
        self.assert_record(from_tier="reduced", to_tier="full")

    def assert_record(self, from_tier, to_tier):
        completed = self.complete()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        self.assertEqual(len(completed.stdout.splitlines()), 1)
        output = strict_json_loads(completed.stdout)
        written = tier._load_rules(self.record_path)
        self.assertEqual(
            list(written),
            [
                "schema_version",
                "feature",
                "from_tier",
                "to_tier",
                "regenerated_at",
                "consumed",
            ],
        )
        self.assertEqual(written["schema_version"], 1)
        self.assertEqual(written["feature"], "demo-feature")
        self.assertEqual(written["from_tier"], from_tier)
        self.assertEqual(written["to_tier"], to_tier)
        self.assertIs(written["consumed"], False)
        self.assertRegex(written["regenerated_at"], RFC3339_WITH_OFFSET)
        regenerated = datetime.datetime.fromisoformat(written["regenerated_at"])
        self.assertIsNotNone(regenerated.utcoffset())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.assertLess(abs((now - regenerated).total_seconds()), 120)
        self.assertEqual(list(output), ["written", "record"])
        self.assertIs(output["written"], True)
        self.assertEqual(output["record"], written)
        self.assertEqual(
            listing(self.feature_dir),
            ["phase-state", "phase-state/tier-upgrade.yaml", "workflow.yaml"],
        )

    def test_the_completion_record_replaces_an_existing_one(self):
        self.put_workflow(workflow_text("tier: full"))
        self.record_path.parent.mkdir(parents=True)
        self.record_path.write_text(
            "schema_version: 1\nfeature: demo-feature\nfrom_tier: minimal\n"
            "to_tier: reduced\nregenerated_at: '2026-01-01T00:00:00+09:00'\n"
            "consumed: true\n",
            encoding="utf-8",
        )
        self.assert_record(from_tier="reduced", to_tier="full")

    def test_a_minimal_tier_fails_without_writing(self):
        self.put_workflow(workflow_text("tier: minimal"))
        before = snapshot(self.root)
        completed = self.complete()
        self.assert_failure(completed, "tier-not-upgraded")
        self.assertEqual(snapshot(self.root), before)

    def test_a_tier_that_is_absent_or_unknown_fails_without_writing(self):
        for label, tier_line in (
            ("absent", None),
            ("unknown", "tier: maximal"),
            ("null", "tier:"),
            ("number", "tier: 2"),
        ):
            with self.subTest(tier=label):
                self.put_workflow(workflow_text(tier_line))
                before = snapshot(self.root)
                completed = self.complete()
                self.assert_failure(completed, "tier-not-upgraded")
                self.assertEqual(snapshot(self.root), before)

    def test_a_failure_keeps_an_existing_completion_record(self):
        self.put_workflow(workflow_text("tier: minimal"))
        self.record_path.parent.mkdir(parents=True)
        self.record_path.write_text("schema_version: 1\nconsumed: true\n", encoding="utf-8")
        before = snapshot(self.root)
        completed = self.complete()
        self.assert_failure(completed, "tier-not-upgraded")
        self.assertEqual(snapshot(self.root), before)

    def test_an_unreadable_workflow_fails_without_writing(self):
        before = snapshot(self.root)
        completed = self.complete()
        self.assert_failure(completed, "workflow-unreadable", absent=(str(self.root),))
        self.assertEqual(snapshot(self.root), before)
        self.put_workflow("tier: [unbalanced\n")
        before = snapshot(self.root)
        self.assert_failure(self.complete(), "workflow-unreadable")
        self.assertEqual(snapshot(self.root), before)

    def test_a_write_that_cannot_happen_fails_and_leaves_no_temporary_file(self):
        self.put_workflow(workflow_text("tier: full"))
        blocker = self.feature_dir / "phase-state"
        blocker.write_text("a file where the directory should be", encoding="utf-8")
        completed = self.complete()
        self.assert_failure(completed, "write-failed", absent=(str(self.root),))
        self.assertEqual(listing(self.feature_dir), ["phase-state", "workflow.yaml"])
        self.assertEqual(
            blocker.read_text(encoding="utf-8"), "a file where the directory should be"
        )

    def test_argument_errors_exit_2(self):
        for label, args in (
            ("missing feature dir", ["upgrade-complete"]),
            ("empty feature dir", ["upgrade-complete", "--feature-dir", ""]),
            ("root as feature dir", ["upgrade-complete", "--feature-dir", "/"]),
            (
                "unknown option",
                ["upgrade-complete", "--feature-dir", str(self.feature_dir), "--" + UNIQUE_VALUE, "1"],
            ),
            ("positional", ["upgrade-complete", UNIQUE_VALUE]),
            (
                "repeated option",
                ["upgrade-complete", "--feature-dir", "a", "--feature-dir", "b"],
            ),
        ):
            with self.subTest(case=label):
                completed = run_tier(*args)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertEqual(completed.stdout, "")
                self.assertEqual(completed.stderr.count("\n"), 1)
                self.assertTrue(completed.stderr.startswith("argument-error"))
                self.assertNotIn(UNIQUE_VALUE, completed.stderr)

    def test_the_feature_name_is_the_last_segment_of_the_directory(self):
        other = self.root / "feature-docs" / "another-feature"
        other.mkdir(parents=True)
        (other / "workflow.yaml").write_text(workflow_text("tier: full"), encoding="utf-8")
        for argument in (str(other), str(other) + "/"):
            with self.subTest(argument=argument):
                completed = run_tier("upgrade-complete", "--feature-dir", argument)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                written = tier._load_rules(other / "phase-state" / "tier-upgrade.yaml")
                self.assertEqual(written["feature"], "another-feature")


# ---------------------------------------------------------------------------
# task0008 AC-6 (TS-12, SC-4, SC-11): upgrade-complete reads the feature's own
# workflow.yaml without following a link and without blocking on a pipe.
# ---------------------------------------------------------------------------

OTHER_FEATURE = "other-feature"
PIPE_SECONDS = 10


class TestUpgradeCompleteReadsItsOwnWorkflowFile(UpgradeTestCase):
    def setUp(self):
        super().setUp()
        self.other_dir = self.root / "feature-docs" / OTHER_FEATURE
        self.other_dir.mkdir(parents=True)
        self.other_workflow = self.other_dir / "workflow.yaml"
        self.other_workflow.write_text(workflow_text("tier: full"), encoding="utf-8")
        self.record_path = self.feature_dir / "phase-state" / "tier-upgrade.yaml"

    def assert_unreadable_and_nothing_written(self, timeout=60):
        before = snapshot(self.root)
        completed = run_tier(
            "upgrade-complete", "--feature-dir", str(self.feature_dir), timeout=timeout
        )
        self.assert_failure(
            completed, "workflow-unreadable", absent=(str(self.root), OTHER_FEATURE)
        )
        self.assertEqual(snapshot(self.root), before)

    def test_ac6_a_workflow_file_linked_to_another_features_is_unreadable(self):
        os.symlink(self.other_workflow, self.workflow_path)
        self.assert_unreadable_and_nothing_written()
        self.assertFalse(self.record_path.exists())
        self.assertEqual(listing(self.feature_dir), ["workflow.yaml"])

    def test_ac6_a_workflow_file_linked_inside_the_feature_is_unreadable(self):
        (self.feature_dir / "workflow-real.yaml").write_text(
            workflow_text("tier: full"), encoding="utf-8"
        )
        os.symlink("workflow-real.yaml", self.workflow_path)
        self.assert_unreadable_and_nothing_written()

    def test_ac6_a_dangling_workflow_link_is_unreadable(self):
        os.symlink(self.root / "no-such-file", self.workflow_path)
        self.assert_unreadable_and_nothing_written()

    def test_ac6_a_linked_workflow_file_keeps_an_existing_completion_record(self):
        os.symlink(self.other_workflow, self.workflow_path)
        self.record_path.parent.mkdir()
        self.record_path.write_text("schema_version: 1\nconsumed: true\n", encoding="utf-8")
        self.assert_unreadable_and_nothing_written()
        self.assertEqual(
            self.record_path.read_text(encoding="utf-8"),
            "schema_version: 1\nconsumed: true\n",
        )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is unavailable")
    def test_ac6_a_named_pipe_workflow_file_is_unreadable_and_does_not_block(self):
        os.mkfifo(self.workflow_path)
        self.assert_unreadable_and_nothing_written(timeout=PIPE_SECONDS)

    def test_a_directory_in_place_of_the_workflow_file_is_unreadable(self):
        self.workflow_path.mkdir()
        self.assert_unreadable_and_nothing_written()

    def test_a_regular_workflow_file_is_still_read(self):
        self.put_workflow(workflow_text("tier: reduced"))
        completed = run_tier("upgrade-complete", "--feature-dir", str(self.feature_dir))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(strict_json_loads(completed.stdout)["record"]["from_tier"], "minimal")


# ---------------------------------------------------------------------------
# yaml-load-expansion-limits task0001 (FR1, FR11; TS-1, TS-2, TS-3, TS-5; TM-6):
# upgrade and upgrade-complete read workflow.yaml through the common module,
# so they accept and refuse the same documents.
# ---------------------------------------------------------------------------

BOUNDED_SECONDS = 20
BOUNDED_MEMORY = 2 * 1024 * 1024 * 1024
# A run that accepts a document at a limit takes longer.
AT_LIMIT_SECONDS = 120
BOUNDED_YAML_PATH = EM_WORKFLOW_DIR / "scripts" / "bounded_yaml.py"
_COMMON_MODULE = []


def common_module():
    """The common module, loaded by file path with bytecode writing off. Its
    limits and its composition (to count the nodes of a fixture) are read from
    it at test time."""
    if not _COMMON_MODULE:
        spec = importlib.util.spec_from_file_location(
            "_bounded_yaml_under_test_upgrade", BOUNDED_YAML_PATH
        )
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        _COMMON_MODULE.append(module)
    return _COMMON_MODULE[0]


def expanded_node_count(text):
    """The nodes of the document TEXT with every alias occurrence expanded."""
    count = 0
    pending = [common_module().compose_limited(text)]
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


class TestWorkflowIsReadThroughTheCommonModule(UpgradeTestCase):
    def workflow_with(self, extra="", size=None):
        text = workflow_text("tier: reduced") + extra
        if size is not None:
            text += comment_padding(size - len(text.encode("utf-8")))
        return text

    def both(self, text, timeout=BOUNDED_SECONDS):
        """(upgrade, upgrade-complete) run on TEXT inside the child limits."""
        self.put_workflow(text)
        return self.run_both(timeout)

    def run_both(self, timeout=BOUNDED_SECONDS):
        """(upgrade, upgrade-complete) run on the workflow.yaml in place."""
        upgrade = run_tier(
            *self.upgrade_args(), timeout=timeout, memory_limit=BOUNDED_MEMORY
        )
        complete = run_tier(
            "upgrade-complete",
            "--feature-dir",
            str(self.feature_dir),
            timeout=timeout,
            memory_limit=BOUNDED_MEMORY,
        )
        return upgrade, complete

    def assert_both_unreadable(self, text):
        self.put_workflow(text)
        before = snapshot(self.root)
        upgrade, complete = self.run_both()
        for completed in (upgrade, complete):
            self.assert_failure(
                completed, "workflow-unreadable", absent=(str(self.root),)
            )
        self.assertEqual(snapshot(self.root), before)

    def assert_both_succeed(self, text):
        upgrade, complete = self.both(text, timeout=AT_LIMIT_SECONDS)
        self.assertEqual(upgrade.returncode, 0, upgrade.stderr)
        self.assertEqual(complete.returncode, 0, complete.stderr)
        self.assertEqual(strict_json_loads(upgrade.stdout)["to_tier"], "full")
        self.assertEqual(
            strict_json_loads(complete.stdout)["record"]["to_tier"], "reduced"
        )
        (self.feature_dir / "phase-state" / "tier-upgrade.yaml").unlink()

    def test_ac3_adversarial_documents_are_unreadable_for_both_inside_the_child_limits(self):
        for label, members in ADVERSARIAL_MEMBERS.items():
            with self.subTest(document=label):
                self.assert_both_unreadable(self.workflow_with(members))

    def test_ac3_a_merge_key_is_unreadable_for_both_and_the_same_file_without_it_succeeds(self):
        for label, members in MERGE_KEY_MEMBERS.items():
            with self.subTest(document=label):
                self.assert_both_succeed(self.workflow_with())
                self.assert_both_unreadable(self.workflow_with(members))

    def test_ac2_a_quoted_merge_key_is_an_ordinary_key_for_both(self):
        self.assert_both_succeed(self.workflow_with("extra: {'<<': 1, \"<<\": 2}\n"))

    def test_ac3_both_agree_on_a_set_of_documents(self):
        documents = {
            "plain": self.workflow_with(),
            "shared values": self.workflow_with(
                "first: &first [1, 2, 3]\nsecond: [*first, *first]\n"
            ),
            "a merge key": self.workflow_with(MERGE_KEY_MEMBERS["one plain key"]),
            "a recursive alias": self.workflow_with("loop: &a [*a]\n"),
            "a second document": self.workflow_with() + "---\nanother: 1\n",
        }
        outcomes = {}
        for label, text in documents.items():
            upgrade, complete = self.both(text)
            outcomes[label] = (upgrade.returncode == 0, complete.returncode == 0)
            if complete.returncode == 0:
                (self.feature_dir / "phase-state" / "tier-upgrade.yaml").unlink()
        for label, (upgraded, completed) in outcomes.items():
            with self.subTest(document=label):
                self.assertEqual(upgraded, completed)
        self.assertEqual(
            outcomes,
            {
                "plain": (True, True),
                "shared values": (True, True),
                "a merge key": (False, False),
                "a recursive alias": (False, False),
                "a second document": (False, False),
            },
        )

    # --- AC-6: exactly at each limit, and one over --------------------------

    def test_ac6_a_workflow_exactly_at_the_byte_limit_is_accepted_and_one_more_byte_is_not(self):
        limit_bytes = common_module().MAX_BYTES
        at_limit = self.workflow_with(size=limit_bytes)
        self.assertEqual(len(at_limit.encode("utf-8")), limit_bytes)
        self.assert_both_succeed(at_limit)
        self.assert_both_unreadable(self.workflow_with(size=limit_bytes + 1))

    def test_ac6_a_workflow_exactly_at_the_depth_limit_is_accepted_and_one_more_level_is_not(self):
        # The root mapping is the first level; each list of `extra` adds one.
        lists = common_module().MAX_DEPTH - 1
        self.assert_both_succeed(
            self.workflow_with("extra: " + "[" * lists + "]" * lists + "\n")
        )
        self.assert_both_unreadable(
            self.workflow_with("extra: " + "[" * (lists + 1) + "]" * (lists + 1) + "\n")
        )

    def test_ac6_a_workflow_exactly_at_the_node_limit_is_accepted_and_one_more_node_is_not(self):
        limit_nodes = common_module().MAX_NODES
        base = expanded_node_count(self.workflow_with("extra: []\n"))
        items = limit_nodes - base

        def document(count):
            return self.workflow_with("extra: [" + ", ".join(["0"] * count) + "]\n")

        self.assertEqual(expanded_node_count(document(items)), limit_nodes)
        self.assert_both_succeed(document(items))
        self.assert_both_unreadable(document(items + 1))

    def test_ac6_shared_values_that_expand_past_the_node_limit_are_unreadable_for_both(self):
        items = common_module().MAX_NODES // 2
        text = self.workflow_with(
            "first: &first [" + ", ".join(["0"] * items) + "]\n"
            "second: [*first, *first]\n"
        )
        self.assert_both_unreadable(text)


class TestNoBytecodeUnderEmWorkflow(UpgradeTestCase):
    def test_nfr2_running_upgrade_and_upgrade_complete_without_the_flag_creates_no_pycache(self):
        self.put_workflow(workflow_text("tier: reduced"))
        before = listing(EM_WORKFLOW_DIR)
        completed = run_tier(*self.upgrade_args(), bytecode=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        completed = run_tier(
            "upgrade-complete", "--feature-dir", str(self.feature_dir), bytecode=True
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(listing(EM_WORKFLOW_DIR), before)


class TestThisModuleImportsOnlyTheStandardLibrary(unittest.TestCase):
    def test_only_standard_library_imports(self):
        tree = ast.parse(THIS_TEST_FILE.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])
        self.assertIn("unittest", modules)


# ---------------------------------------------------------------------------
# AC-1, AC-2 (TS-15): the fixtures stand under the real path of the temporary
# directory.
# ---------------------------------------------------------------------------


class TestWorkspaceRootIsItsRealPath(UpgradeTestCase):
    """upgrade-complete refuses a feature directory whose real path differs, so
    the fixtures are built under the real path of the temporary directory, also
    when the temporary directory is reached through a symbolic link."""

    def test_ts15_the_workspace_root_equals_its_real_path_under_a_linked_tmp(self):
        with tempdir_through_a_link(self) as target:
            self.setUp()
        self.assertEqual(str(self.root), os.path.realpath(self.root))
        self.assertTrue(str(self.root).startswith(target + os.sep), str(self.root))
        for path in (self.feature_dir, self.workflow_path):
            self.assertEqual(str(path), os.path.realpath(path))

    def test_ts15_an_upgrade_complete_write_succeeds_on_fixtures_built_under_a_linked_tmp(self):
        with tempdir_through_a_link(self):
            self.setUp()
            self.put_workflow(workflow_text("tier: reduced"))
            completed = self.complete()
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((self.feature_dir / "phase-state" / "tier-upgrade.yaml").is_file())


if __name__ == "__main__":
    unittest.main()
