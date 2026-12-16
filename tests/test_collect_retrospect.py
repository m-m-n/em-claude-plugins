"""Tests for em-workflow/scripts/collect-retrospect.py.

Covers TS-9, TM-1 and TM-3 of
feature-docs/tier-verify-retrospect-scripts/VERIFICATION.md, that is AC-1 to
AC-7 of feature-docs/tier-verify-retrospect-scripts/tasks/task0003.md (the
contract is SC-6 to SC-9 of that feature's IMPLEMENTATION.md).

Every test builds its own feature directory in a temporary directory: a
workflow.yaml, review round files (including round2 and round10, to prove the
numeric order), a tier.yaml of either version and an implementer reports file.
The script runs as a child process with the interpreter's no-bytecode flag; the
one test that proves the script's own bytecode suppression runs it without that
flag and compares the listing of em-workflow/ before and after. The child
process gets a placeholder home directory, so the doc-redaction cases never
depend on the real one.

The module imports only the standard library. The fixtures are JSON text (JSON
is a YAML subset) or hand-written YAML text; the YAML the script writes is
parsed in a child process that has PyYAML, which the script itself requires.
"""

import contextlib
import datetime
import importlib.util
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = REPO_ROOT / "em-workflow"
SCRIPT = PLUGIN_DIR / "scripts" / "collect-retrospect.py"
GUARD = PLUGIN_DIR / "hooks" / "doc-redaction-guard.py"
BOUNDED_YAML = PLUGIN_DIR / "scripts" / "bounded_yaml.py"

PLACEHOLDER_HOME = "/home/alice"
FEATURE = "demo-feature"
NOTION_URL = "https://www.notion.so/workspace/page-0123456789"
HOME_PATH = PLACEHOLDER_HOME + "/src/project/file.py"
OLD_CONTENT = b"old retrospect content that must survive a failed run\n"

TEMPLATE_TOP_LEVEL = [
    "feature",
    "collected_at",
    "session_ids",
    "signals",
    "follow_up_drafts",
    "lessons_candidates",
]
TEMPLATE_SIGNALS = [
    "review_critical_high",
    "conflict_reworks",
    "file_prediction_misses",
    "verification_failures",
    "discretionary_perspectives",
    "declined_findings",
    "tier_decision",
]
STEP_IDS = (
    "create-spec",
    "design",
    "create-plan",
    "implement",
    "review",
    "verify",
    "retrospect",
)

RFC3339_WITH_OFFSET = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}"
)
# One fixed error code, optionally a colon, a space and one name.
ERROR_LINE = re.compile(r"[a-z]+(-[a-z]+)*(: [A-Za-z0-9_.-]+)?\n")

FREE_TEXT = "free text a finding carries that must not be copied"

# The YAML the script writes is parsed in a child process (PyYAML lives there).
PARSE_YAML_SNIPPET = (
    "import json, sys, yaml\n"
    "print(json.dumps(yaml.safe_load(sys.stdin.read()), default=str))\n"
)


def parse_yaml(text):
    proc = subprocess.run(
        [sys.executable, "-B", "-c", PARSE_YAML_SNIPPET],
        input=text,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError("the YAML text could not be parsed: " + proc.stderr)
    return json.loads(proc.stdout)


def dump(doc):
    """JSON text, which is also YAML text."""
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def make_workflow(status="completed", failed_items=(), discretionary=()):
    steps = [{"id": step, "status": "completed"} for step in STEP_IDS]
    for step in steps:
        if step["id"] == "verify":
            step.update(
                {
                    "status": status,
                    "result": "fail" if failed_items else "pass",
                    "round": 1,
                    "passed_ids": [],
                    "failed_items": list(failed_items),
                }
            )
    return {
        "schema_version": 1,
        "feature": FEATURE,
        "workflow": steps,
        "review": {
            "status": "completed",
            "rounds_completed": 1,
            "plan": {
                "floor": ["comprehensive", "spec"],
                "discretionary": list(discretionary),
                "cross_validation": True,
            },
        },
    }


def make_finding(
    stable_id,
    severity="high",
    category="spec",
    file="src/module.py",
    title=None,
    resolution="fixed",
    resolution_reason=None,
):
    return {
        "stable_id": stable_id,
        "severity": severity,
        "category": category,
        "file": file,
        "line": 12,
        "title": title if title is not None else "title of " + stable_id,
        "description": FREE_TEXT + " (description of " + stable_id + ")",
        "suggestion": FREE_TEXT + " (suggestion of " + stable_id + ")",
        "sources": ["claude"],
        "resolution": resolution,
        "resolution_reason": resolution_reason,
    }


def make_round(number, findings):
    return {
        "round": number,
        "executed_at": "2026-12-16T08:00:00+09:00",
        "findings": list(findings),
    }


def trimmed(finding, keys):
    return {key: finding[key] for key in keys}


V2_TIER = {
    "schema_version": 2,
    "feature": FEATURE,
    "tier": "reduced",
    "bases": [
        {
            "basis": "description_only",
            "score": {"0": 0.0, "1": 0.1, "2": 0.8, "3": 0.1},
            "observed_at": "2026-12-16T08:00:00+09:00",
        },
        {
            "basis": "description_plus_code",
            "score": {"0": 0.0, "1": 0.05, "2": 0.9, "3": 0.05},
            "observed_at": "2026-12-16T08:01:00+09:00",
        },
    ],
    "pre_survey_estimate": {
        "files_expected": ["em-workflow/scripts/x.py"],
        "changed_lines_approx": 40,
        "work_still_required": True,
    },
    "decided_at": "2026-12-16T08:02:00+09:00",
}

V1_TIER = {
    "schema_version": 1,
    "feature": FEATURE,
    "tier": "full",
    "bases": [
        {
            "basis": "description_only",
            "probabilities": {"0": 0.0, "1": 0.1, "2": 0.2, "3": 0.7},
            "expectation_clear": 0.9,
            "confidence": 0.7,
            "observed_at": "2026-09-24T20:11:57+09:00",
        },
        {
            "basis": "description_plus_code",
            "probabilities": {"0": 0.0, "1": 0.0, "2": 0.1, "3": 0.9},
            "expectation_clear": 0.95,
            "confidence": 0.9,
            "observed_at": "2026-09-24T20:12:30+09:00",
        },
    ],
    "pre_survey_estimate": {"files_expected": [], "work_still_required": True},
    "decided_at": "2026-09-24T20:12:31+09:00",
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


class FeatureCase(unittest.TestCase):
    """A feature directory in a temporary directory, and the script run against
    it as a child process."""

    def setUp(self):
        self.new_workspace()

    def new_workspace(self, feature=FEATURE):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # The script refuses a path whose real path differs: the root is the
        # real path of the created directory.
        self.root = Path(os.path.realpath(tmp.name))
        self.feature_dir = self.root / "feature-docs" / feature
        self.reports_path = self.root / "scratch" / "implementer-reports.json"
        self.target = self.feature_dir / "retrospect.yaml"

    @staticmethod
    def _text(value):
        return value if isinstance(value, str) else dump(value)

    def write_feature(self, workflow=None, rounds=None, tier=None, reports=None):
        """Write the feature directory. A str value is written as it is, any
        other value as JSON. `rounds` maps a file name to its content."""
        self.feature_dir.mkdir(parents=True, exist_ok=True)
        (self.feature_dir / "workflow.yaml").write_text(
            self._text(make_workflow() if workflow is None else workflow),
            encoding="utf-8",
        )
        if rounds is not None:
            (self.feature_dir / "reviews").mkdir()
            for name, content in rounds.items():
                (self.feature_dir / "reviews" / name).write_text(
                    self._text(content), encoding="utf-8"
                )
        if tier is not None:
            (self.feature_dir / "phase-state").mkdir()
            (self.feature_dir / "phase-state" / "tier.yaml").write_text(
                self._text(tier), encoding="utf-8"
            )
        self.write_reports({"tasks": []} if reports is None else reports)

    def write_reports(self, reports):
        self.reports_path.parent.mkdir(parents=True, exist_ok=True)
        self.reports_path.write_text(self._text(reports), encoding="utf-8")

    def run_script(
        self,
        session_ids=(),
        args=None,
        env=None,
        script=SCRIPT,
        bytecode=False,
        feature_dir=None,
        timeout=None,
        memory_limit=None,
    ):
        """The script as a child process; `timeout` (seconds) and
        `memory_limit` (bytes of address space) bound an adversarial run."""
        if args is None:
            args = [
                "--feature-dir",
                str(self.feature_dir if feature_dir is None else feature_dir),
                "--implementer-reports",
                str(self.reports_path),
            ]
            for session_id in session_ids:
                args += ["--session-id", session_id]
        child_env = dict(os.environ, HOME=PLACEHOLDER_HOME)
        if bytecode:
            child_env.pop("PYTHONDONTWRITEBYTECODE", None)
        child_env.update(env or {})
        flags = [] if bytecode else ["-B"]

        def limit_memory():
            resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))

        return subprocess.run(
            [sys.executable, *flags, str(script), *args],
            capture_output=True,
            text=True,
            env=child_env,
            timeout=timeout,
            preexec_fn=limit_memory if memory_limit is not None else None,
        )

    def run_ok(self, **kwargs):
        """Run the script, require success, return (parsed document, raw text)."""
        proc = self.run_script(**kwargs)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        text = self.target.read_text(encoding="utf-8")
        return parse_yaml(text), text

    def snapshot(self, root=None):
        """Every directory (None) and file (its bytes) under ROOT, by relative
        path."""
        root = self.feature_dir if root is None else Path(root)
        found = {}
        for directory, dirs, files in os.walk(root):
            for name in dirs:
                found[os.path.relpath(os.path.join(directory, name), root)] = None
            for name in files:
                path = os.path.join(directory, name)
                found[os.path.relpath(path, root)] = Path(path).read_bytes()
        return found

    def assert_failed(self, proc, status, stderr):
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, stderr)
        self.assertEqual(proc.returncode, status)
        self.assertRegex(proc.stderr, ERROR_LINE.pattern)

    def check_invalid(self, status, stderr, session_ids=(), **feature):
        """The run fails with STATUS and STDERR, and leaves the feature
        directory exactly as it was, both with an existing retrospect.yaml and
        without one."""
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.new_workspace()
                self.write_feature(**feature)
                if existing:
                    self.target.write_bytes(OLD_CONTENT)
                before = self.snapshot()
                proc = self.run_script(session_ids=session_ids)
                self.assert_failed(proc, status, stderr)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual(self.target.exists(), existing)


class TestAc1Header(FeatureCase):
    """AC-1: feature, collected_at, session_ids, lessons_candidates and the
    order of the top-level members."""

    def test_feature_is_the_last_segment_of_the_directory(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertEqual(doc["feature"], FEATURE)

    def test_feature_ignores_a_trailing_slash_on_the_directory(self):
        self.write_feature()
        doc, _ = self.run_ok(feature_dir=str(self.feature_dir) + "/")
        self.assertEqual(doc["feature"], FEATURE)

    def test_collected_at_is_rfc3339_with_an_offset(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertRegex(doc["collected_at"], "^" + RFC3339_WITH_OFFSET.pattern + "$")
        parsed = datetime.datetime.fromisoformat(doc["collected_at"])
        self.assertIsNotNone(parsed.utcoffset())

    def test_collected_at_is_the_time_of_the_run(self):
        self.write_feature()
        before = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
        doc, _ = self.run_ok()
        after = datetime.datetime.now(datetime.timezone.utc)
        collected = datetime.datetime.fromisoformat(doc["collected_at"])
        self.assertLessEqual(before, collected)
        self.assertLessEqual(collected, after)

    def test_collected_at_carries_the_offset_of_the_system_timezone(self):
        self.write_feature()
        for zone, offset in (("JST-9", "+09:00"), ("EST5", "-05:00"), ("UTC0", "+00:00")):
            with self.subTest(zone=zone):
                doc, _ = self.run_ok(env={"TZ": zone})
                self.assertTrue(doc["collected_at"].endswith(offset), doc["collected_at"])

    def test_session_ids_are_the_given_values_in_order(self):
        self.write_feature()
        doc, _ = self.run_ok(session_ids=["b-2", "A_1", "0.c", "b-2"])
        self.assertEqual(doc["session_ids"], ["b-2", "A_1", "0.c", "b-2"])

    def test_session_ids_are_an_empty_list_when_none_is_given(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertEqual(doc["session_ids"], [])

    def test_lessons_candidates_is_an_empty_list(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertEqual(doc["lessons_candidates"], [])

    def test_top_level_members_follow_the_template_order(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertEqual(list(doc), TEMPLATE_TOP_LEVEL)

    def test_signals_members_follow_the_template_order(self):
        self.write_feature()
        doc, _ = self.run_ok()
        self.assertEqual(list(doc["signals"]), TEMPLATE_SIGNALS)

    def test_the_arguments_may_be_given_as_name_equals_value(self):
        self.write_feature()
        proc = self.run_script(
            args=[
                "--feature-dir=" + str(self.feature_dir),
                "--session-id=s1",
                "--implementer-reports=" + str(self.reports_path),
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(parse_yaml(self.target.read_text())["session_ids"], ["s1"])


class TestAc2ReviewFindings(FeatureCase):
    """AC-2: critical / high findings and declined findings of every round."""

    def rounds(self):
        # Created so that a name sort would put round10 before round2.
        return {
            "round10.yaml": make_round(
                10, [make_finding("g-high-r10", "high", resolution="deferred")]
            ),
            "round1.yaml": make_round(
                1,
                [
                    make_finding("a-crit-r1", "critical", "security", "a.py", "A"),
                    make_finding("b-high-r1", "high", "spec", "b.py", "B", "declined",
                                 "not reproduced"),
                    make_finding("c-medium-r1", "medium"),
                    make_finding("d-low-r1", "low"),
                    make_finding("e-HIGH-r1", "HIGH"),
                ],
            ),
            "round2.yaml": make_round(
                2,
                [
                    make_finding("a-crit-r1", "critical", "security", "a.py", "A again"),
                    make_finding("f-crit-r2", "critical", "comprehensive", "f.py", "F",
                                 "declined", "false positive"),
                    make_finding("h-medium-r2", "medium", "architecture", "h.py", "H",
                                 "declined", "style only"),
                ],
            ),
        }

    def test_critical_and_high_findings_are_taken_in_round_then_file_order(self):
        self.write_feature(rounds=self.rounds())
        doc, _ = self.run_ok()
        self.assertEqual(
            [f["stable_id"] for f in doc["signals"]["review_critical_high"]],
            ["a-crit-r1", "b-high-r1", "a-crit-r1", "f-crit-r2", "g-high-r10"],
        )

    def test_each_critical_or_high_finding_has_only_the_five_members(self):
        rounds = self.rounds()
        self.write_feature(rounds=rounds)
        doc, _ = self.run_ok()
        first = rounds["round1.yaml"]["findings"][0]
        self.assertEqual(
            doc["signals"]["review_critical_high"][0],
            trimmed(first, ["stable_id", "category", "file", "title", "resolution"]),
        )
        for entry in doc["signals"]["review_critical_high"]:
            self.assertEqual(
                list(entry), ["stable_id", "category", "file", "title", "resolution"]
            )

    def test_the_same_finding_in_two_rounds_is_listed_twice(self):
        self.write_feature(rounds=self.rounds())
        doc, _ = self.run_ok()
        titles = [
            f["title"]
            for f in doc["signals"]["review_critical_high"]
            if f["stable_id"] == "a-crit-r1"
        ]
        self.assertEqual(titles, ["A", "A again"])

    def test_declined_findings_are_those_with_resolution_declined_of_any_severity(self):
        self.write_feature(rounds=self.rounds())
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["signals"]["declined_findings"],
            [
                {"stable_id": "b-high-r1", "category": "spec",
                 "resolution_reason": "not reproduced"},
                {"stable_id": "f-crit-r2", "category": "comprehensive",
                 "resolution_reason": "false positive"},
                {"stable_id": "h-medium-r2", "category": "architecture",
                 "resolution_reason": "style only"},
            ],
        )

    def test_declined_findings_have_only_the_three_members(self):
        self.write_feature(rounds=self.rounds())
        doc, _ = self.run_ok()
        for entry in doc["signals"]["declined_findings"]:
            self.assertEqual(list(entry), ["stable_id", "category", "resolution_reason"])

    def test_free_text_of_a_finding_is_not_copied(self):
        self.write_feature(rounds=self.rounds())
        _, text = self.run_ok()
        self.assertNotIn(FREE_TEXT, text)

    def test_only_files_named_round_and_a_positive_decimal_integer_are_read(self):
        rounds = self.rounds()
        ignored = make_round(0, [make_finding("ignored", "critical")])
        rounds.update(
            {
                "round0.yaml": ignored,
                "round-1.yaml": ignored,
                "round+1.yaml": ignored,
                "round1.5.yaml": ignored,
                "roundx.yaml": ignored,
                "round3.yaml.bak": ignored,
                "round3.yml": ignored,
                "Round3.yaml": ignored,
                "round٣.yaml": ignored,
                "notes.yaml": "{{{ this is not YAML",
            }
        )
        self.write_feature(rounds=rounds)
        doc, text = self.run_ok()
        self.assertNotIn("ignored", text)
        self.assertEqual(len(doc["signals"]["review_critical_high"]), 5)

    def test_both_lists_are_empty_without_a_reviews_directory(self):
        self.write_feature(rounds=None)
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["review_critical_high"], [])
        self.assertEqual(doc["signals"]["declined_findings"], [])

    def test_both_lists_are_empty_when_reviews_holds_no_round_file(self):
        self.write_feature(rounds={"notes.yaml": "not a round file"})
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["review_critical_high"], [])
        self.assertEqual(doc["signals"]["declined_findings"], [])

    def test_a_round_without_findings_to_report_adds_nothing(self):
        self.write_feature(rounds={"round1.yaml": make_round(1, [])})
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["review_critical_high"], [])

    def test_long_strings_are_not_wrapped(self):
        title = " ".join(["word"] * 80)
        self.write_feature(
            rounds={"round1.yaml": make_round(1, [make_finding("a-long", title=title)])}
        )
        doc, text = self.run_ok()
        self.assertIn("title: " + title + "\n", text)
        self.assertEqual(doc["signals"]["review_critical_high"][0]["title"], title)


class TestAc3WorkflowAndReports(FeatureCase):
    """AC-3: verification_failures, discretionary_perspectives, conflict_reworks
    and file_prediction_misses."""

    FAILED = [
        {"id": "AC-1", "category": "spec", "note": "the first note", "evidence": "extra"},
        {"id": "TS-4", "category": "unknown"},
    ]
    DISCRETIONARY = [
        {"perspective": "performance", "reason": "the diff touches a hot loop"},
        {"perspective": "license", "reason": "a dependency manifest changed"},
    ]

    def test_verification_failures_equal_the_failed_items(self):
        self.write_feature(workflow=make_workflow("failed", self.FAILED))
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["verification_failures"], self.FAILED)

    def test_verification_failures_are_empty_without_failed_items(self):
        self.write_feature(workflow=make_workflow("completed", []))
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["verification_failures"], [])

    def test_a_verify_entry_without_failed_items_gives_an_empty_list(self):
        workflow = make_workflow()
        for step in workflow["workflow"]:
            step.pop("failed_items", None)
        self.write_feature(workflow=workflow)
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["verification_failures"], [])
        self.assertEqual(doc["follow_up_drafts"], [])

    def test_discretionary_perspectives_equal_the_review_plan_entries(self):
        self.write_feature(workflow=make_workflow(discretionary=self.DISCRETIONARY))
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["discretionary_perspectives"], self.DISCRETIONARY)

    def test_discretionary_perspectives_are_empty_when_the_plan_has_none(self):
        for label, remove in (
            ("no review block", lambda d: d.pop("review")),
            ("no plan", lambda d: d["review"].pop("plan")),
            ("no discretionary", lambda d: d["review"]["plan"].pop("discretionary")),
            ("empty list", lambda d: None),
        ):
            with self.subTest(label):
                self.new_workspace()
                workflow = make_workflow()
                remove(workflow)
                self.write_feature(workflow=workflow)
                doc, _ = self.run_ok()
                self.assertEqual(doc["signals"]["discretionary_perspectives"], [])

    def reports(self):
        return {
            "tasks": [
                {"task": "task0001", "conflict_retries": 0, "deviations": []},
                {"task": "task0002", "conflict_retries": 2, "deviations": []},
                {"task": "task0003", "conflict_retries": 1,
                 "deviations": ["tests/helper.py: needed by the new test", "b.md"]},
                {"task": "task0004", "conflict_retries": 0, "deviations": ["x.py"]},
                {"task": "task0005", "conflict_retries": 0, "deviations": [],
                 "unrelated": "ignored"},
            ]
        }

    def test_conflict_reworks_hold_only_reports_with_retries_above_zero(self):
        self.write_feature(reports=self.reports())
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["signals"]["conflict_reworks"],
            [{"task": "task0002", "retries": 2}, {"task": "task0003", "retries": 1}],
        )

    def test_file_prediction_misses_hold_only_reports_with_deviations(self):
        self.write_feature(reports=self.reports())
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["signals"]["file_prediction_misses"],
            [
                {"task": "task0003",
                 "files": ["tests/helper.py: needed by the new test", "b.md"]},
                {"task": "task0004", "files": ["x.py"]},
            ],
        )

    def test_both_lists_are_empty_for_a_reports_file_without_tasks(self):
        self.write_feature(reports={"tasks": []})
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["conflict_reworks"], [])
        self.assertEqual(doc["signals"]["file_prediction_misses"], [])


class TestAc4TierDecision(FeatureCase):
    """AC-4: signals.tier_decision from phase-state/tier.yaml."""

    def test_a_v2_record_maps_tier_bases_and_estimate(self):
        self.write_feature(tier=V2_TIER)
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["signals"]["tier_decision"],
            {
                "tier": "reduced",
                "rationale": None,
                "bases": V2_TIER["bases"],
                "pre_survey_estimate": V2_TIER["pre_survey_estimate"],
            },
        )

    def test_a_v1_record_keeps_the_probabilities_member_of_its_bases(self):
        self.write_feature(tier=V1_TIER)
        doc, _ = self.run_ok()
        decision = doc["signals"]["tier_decision"]
        self.assertEqual(decision["tier"], "full")
        self.assertIsNone(decision["rationale"])
        self.assertEqual(decision["bases"], V1_TIER["bases"])
        self.assertIn("probabilities", decision["bases"][0])
        self.assertEqual(decision["pre_survey_estimate"], V1_TIER["pre_survey_estimate"])

    def test_the_members_of_tier_decision_follow_the_template_order(self):
        for tier in (V1_TIER, V2_TIER):
            with self.subTest(version=tier["schema_version"]):
                self.new_workspace()
                self.write_feature(tier=tier)
                doc, _ = self.run_ok()
                self.assertEqual(
                    list(doc["signals"]["tier_decision"]),
                    ["tier", "rationale", "bases", "pre_survey_estimate"],
                )

    def test_a_record_without_an_estimate_gives_null(self):
        for tier in (V1_TIER, V2_TIER):
            with self.subTest(version=tier["schema_version"]):
                self.new_workspace()
                record = dict(tier)
                del record["pre_survey_estimate"]
                self.write_feature(tier=record)
                doc, _ = self.run_ok()
                self.assertIsNone(doc["signals"]["tier_decision"]["pre_survey_estimate"])

    def test_an_estimate_that_is_a_plain_string_is_copied_as_it_stands(self):
        record = dict(V1_TIER, pre_survey_estimate="a one-line estimate")
        self.write_feature(tier=record)
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["signals"]["tier_decision"]["pre_survey_estimate"], "a one-line estimate"
        )

    def test_a_record_with_no_bases_keeps_the_empty_list(self):
        self.write_feature(tier=dict(V2_TIER, bases=[]))
        doc, _ = self.run_ok()
        self.assertEqual(doc["signals"]["tier_decision"]["bases"], [])

    def test_without_a_tier_record_tier_decision_is_null(self):
        self.write_feature(tier=None)
        doc, _ = self.run_ok()
        self.assertIn("tier_decision", doc["signals"])
        self.assertIsNone(doc["signals"]["tier_decision"])

    def test_yaml_aliases_in_the_record_are_written_as_plain_copies(self):
        self.write_feature(
            tier=(
                "schema_version: 2\n"
                "tier: full\n"
                "bases:\n"
                "  - basis: description_only\n"
                "    score: &shared {a: 1, b: 2}\n"
                "    observed_at: x\n"
                "  - basis: description_plus_code\n"
                "    score: *shared\n"
                "    observed_at: y\n"
            )
        )
        doc, text = self.run_ok()
        self.assertNotRegex(text, r"[&*]id\d+|&shared|\*shared")
        self.assertEqual(doc["signals"]["tier_decision"]["bases"][1]["score"], {"a": 1, "b": 2})


class TestAc5FollowUpDrafts(FeatureCase):
    """AC-5: follow_up_drafts from the verify entry's status and failed_items."""

    ITEMS = [
        {"id": "AC-3", "category": "spec", "note": "n1"},
        {"id": "TS-9", "category": "security"},
        {"id": "AC-1", "category": "unknown", "note": "n3"},
    ]

    def test_a_failed_verify_entry_gives_one_draft_per_item_in_order(self):
        self.write_feature(workflow=make_workflow("failed", self.ITEMS))
        doc, _ = self.run_ok()
        self.assertEqual(
            doc["follow_up_drafts"],
            [
                {"origin_kind": "verify", "origin_id": "AC-3", "title": None, "body": None},
                {"origin_kind": "verify", "origin_id": "TS-9", "title": None, "body": None},
                {"origin_kind": "verify", "origin_id": "AC-1", "title": None, "body": None},
            ],
        )

    def test_the_members_of_a_draft_follow_the_template_order(self):
        self.write_feature(workflow=make_workflow("failed", self.ITEMS))
        doc, _ = self.run_ok()
        for draft in doc["follow_up_drafts"]:
            self.assertEqual(list(draft), ["origin_kind", "origin_id", "title", "body"])

    def test_stdout_reports_the_number_of_drafts(self):
        self.write_feature(workflow=make_workflow("failed", self.ITEMS))
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, '{"written": true, "follow_up_drafts": 3}\n')

    def test_a_completed_verify_entry_gives_an_empty_list(self):
        self.write_feature(workflow=make_workflow("completed", []))
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, '{"written": true, "follow_up_drafts": 0}\n')
        self.assertEqual(parse_yaml(self.target.read_text())["follow_up_drafts"], [])

    def test_any_status_other_than_failed_gives_an_empty_list(self):
        for status in ("completed", "pending", "in_progress", "skipped", "needs_update"):
            with self.subTest(status=status):
                self.new_workspace()
                self.write_feature(workflow=make_workflow(status, self.ITEMS))
                doc, _ = self.run_ok()
                self.assertEqual(doc["follow_up_drafts"], [])
                self.assertEqual(doc["signals"]["verification_failures"], self.ITEMS)

    def test_a_failed_verify_entry_without_items_gives_an_empty_list(self):
        self.write_feature(workflow=make_workflow("failed", []))
        doc, _ = self.run_ok()
        self.assertEqual(doc["follow_up_drafts"], [])


class TestWriteBehavior(FeatureCase):
    """SC-6 / NFR3: the file is replaced whole, through a temporary file in its
    own directory."""

    def test_an_existing_retrospect_is_replaced(self):
        self.write_feature()
        self.target.write_bytes(OLD_CONTENT)
        doc, text = self.run_ok()
        self.assertNotIn("old retrospect content", text)
        self.assertEqual(doc["feature"], FEATURE)

    def test_no_temporary_file_is_left_behind(self):
        self.write_feature(rounds={"round1.yaml": make_round(1, [])}, tier=V2_TIER)
        before = set(self.snapshot())
        self.run_ok()
        self.assertEqual(set(self.snapshot()) - before, {"retrospect.yaml"})

    def test_the_other_files_of_the_feature_are_untouched(self):
        self.write_feature(
            workflow=make_workflow("failed", [{"id": "AC-1", "category": "spec"}]),
            rounds={"round1.yaml": make_round(1, [make_finding("a-high")])},
            tier=V2_TIER,
        )
        before = self.snapshot()
        self.run_ok()
        after = self.snapshot()
        after.pop("retrospect.yaml")
        self.assertEqual(after, before)

    def test_a_new_file_gets_the_mode_the_umask_gives_a_regular_file(self):
        self.write_feature()
        self.run_ok()
        mode = self.target.stat().st_mode & 0o777
        self.assertEqual(mode & 0o600, 0o600)
        self.assertEqual(mode & 0o111, 0)

    def test_the_mode_of_an_existing_file_is_kept(self):
        self.write_feature()
        self.target.write_bytes(OLD_CONTENT)
        os.chmod(self.target, 0o640)
        self.run_ok()
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o640)

    def test_a_target_that_cannot_be_replaced_is_a_write_failure(self):
        self.write_feature()
        self.target.mkdir()
        (self.target / "keep").write_text("kept")
        before = self.snapshot()
        proc = self.run_script()
        self.assert_failed(proc, 1, "write-failed\n")
        self.assertEqual(self.snapshot(), before)


class TestAc6ForbiddenContent(FeatureCase):
    """AC-6 (TM-1): a Notion URL or a path under the home directory refuses the
    run, names the member that holds it and writes nothing."""

    def refused(self, field, **feature):
        self.check_invalid(1, "forbidden-content: " + field + "\n", **feature)

    def deviation_report(self, text):
        return {"tasks": [{"task": "task0001", "conflict_retries": 0, "deviations": [text]}]}

    def test_a_notion_url_in_a_deviation_is_refused(self):
        self.refused(
            "signals.file_prediction_misses",
            reports=self.deviation_report("see " + NOTION_URL),
        )

    def test_a_home_directory_path_in_a_deviation_is_refused(self):
        self.refused(
            "signals.file_prediction_misses",
            reports=self.deviation_report("edited " + HOME_PATH),
        )

    def test_a_failed_item_note_is_refused_as_a_verification_failure(self):
        workflow = make_workflow(
            "completed", [{"id": "AC-1", "category": "spec", "note": NOTION_URL}]
        )
        self.refused("signals.verification_failures", workflow=workflow)

    def test_a_discretionary_reason_is_refused(self):
        workflow = make_workflow(
            discretionary=[{"perspective": "performance", "reason": HOME_PATH}]
        )
        self.refused("signals.discretionary_perspectives", workflow=workflow)

    def test_a_finding_title_is_refused_as_a_review_finding(self):
        rounds = {"round1.yaml": make_round(1, [make_finding("a-high", title=NOTION_URL)])}
        self.refused("signals.review_critical_high", rounds=rounds)

    def test_a_declined_reason_is_refused_as_a_declined_finding(self):
        finding = make_finding(
            "a-low", "low", resolution="declined", resolution_reason="see " + HOME_PATH
        )
        self.refused(
            "signals.declined_findings", rounds={"round1.yaml": make_round(1, [finding])}
        )

    def test_the_tier_record_is_refused_as_the_tier_decision(self):
        record = dict(V2_TIER, pre_survey_estimate={"evidence": "at " + HOME_PATH})
        self.refused("signals.tier_decision", tier=record)

    def test_the_first_member_in_template_order_is_named_when_two_hold_content(self):
        workflow = make_workflow(
            "completed", [{"id": "AC-1", "category": "spec", "note": NOTION_URL}]
        )
        self.refused(
            "signals.file_prediction_misses",
            workflow=workflow,
            reports=self.deviation_report(HOME_PATH),
        )

    def test_a_home_path_is_judged_against_the_home_directory_of_the_run(self):
        self.write_feature(reports=self.deviation_report("edited " + HOME_PATH))
        proc = self.run_script(env={"HOME": "/home/bob"})
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_a_stand_in_guard_beside_the_script_decides_what_is_refused(self):
        # SC-8: the text goes to the guard's own detection, located from the
        # script's own file.
        tree = self.copy_plugin_tree()
        (tree / "hooks" / "doc-redaction-guard.py").write_text(
            "def findings(content):\n"
            "    return ['stand-in'] if 'STAND-IN-TRIGGER' in content else []\n",
            encoding="utf-8",
        )
        self.write_feature(reports=self.deviation_report("STAND-IN-TRIGGER"))
        before = self.snapshot()
        proc = self.run_script(script=tree / "scripts" / "collect-retrospect.py")
        self.assert_failed(proc, 1, "forbidden-content: signals.file_prediction_misses\n")
        self.assertEqual(self.snapshot(), before)
        # The same guard lets text it does not flag through, so the real
        # detection is not what stopped the run above.
        self.write_reports(self.deviation_report(NOTION_URL))
        proc = self.run_script(script=tree / "scripts" / "collect-retrospect.py")
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_a_missing_guard_is_a_failure_and_writes_nothing(self):
        tree = self.copy_plugin_tree()
        (tree / "hooks" / "doc-redaction-guard.py").unlink()
        self.write_feature()
        before = self.snapshot()
        proc = self.run_script(script=tree / "scripts" / "collect-retrospect.py")
        self.assert_failed(proc, 1, "redaction-guard-unavailable\n")
        self.assertEqual(self.snapshot(), before)

    def copy_plugin_tree(self):
        """A copy of the script and the guard in the layout of the plugin."""
        tree = self.root / "plugin"
        (tree / "scripts").mkdir(parents=True)
        (tree / "hooks").mkdir()
        shutil.copy(SCRIPT, tree / "scripts" / "collect-retrospect.py")
        # The common YAML module the script loads from its own directory.
        shutil.copy(BOUNDED_YAML, tree / "scripts" / "bounded_yaml.py")
        shutil.copy(GUARD, tree / "hooks" / "doc-redaction-guard.py")
        return tree


class TestAc6InvalidInput(FeatureCase):
    """AC-6: every invalid input leaves retrospect.yaml byte-identical, or
    absent when it did not exist."""

    def reports_with(self, **member):
        entry = {"task": "task0001", "conflict_retries": 0, "deviations": []}
        entry.update(member)
        return {"tasks": [entry]}

    def test_a_reports_file_of_the_wrong_shape(self):
        cases = {
            "not JSON": "{not json",
            "empty file": "",
            "a list": [],
            "a number": 3,
            "no tasks member": {"other": []},
            "tasks is not a list": {"tasks": {}},
            "tasks is null": {"tasks": None},
            "element is not an object": {"tasks": ["task0001"]},
            "no task member": {"tasks": [{"conflict_retries": 0, "deviations": []}]},
            "task is not a string": self.reports_with(task=1),
            "task is empty": self.reports_with(task=""),
            "task outside the token format": self.reports_with(task="task 1"),
            "task with a path": self.reports_with(task="../task0001"),
            "no conflict_retries": {"tasks": [{"task": "task0001", "deviations": []}]},
            "no deviations": {"tasks": [{"task": "task0001", "conflict_retries": 0}]},
            "deviations is not a list": self.reports_with(deviations="x"),
            "deviations is null": self.reports_with(deviations=None),
            "a deviation is not a string": self.reports_with(deviations=["x", 1]),
        }
        for label, reports in cases.items():
            with self.subTest(label):
                self.check_invalid(1, "invalid-reports\n", reports=reports)

    def test_a_conflict_retries_that_is_not_a_non_negative_integer(self):
        for label, value in (
            ("negative", -1),
            ("float", 1.5),
            ("whole float", 2.0),
            ("string", "1"),
            ("bool", True),
            ("null", None),
            ("list", [1]),
        ):
            with self.subTest(label):
                self.check_invalid(
                    1, "invalid-reports\n", reports=self.reports_with(conflict_retries=value)
                )

    def test_a_missing_reports_file(self):
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.new_workspace()
                self.write_feature()
                self.reports_path.unlink()
                if existing:
                    self.target.write_bytes(OLD_CONTENT)
                before = self.snapshot()
                self.assert_failed(self.run_script(), 1, "invalid-reports\n")
                self.assertEqual(self.snapshot(), before)

    def test_a_session_id_outside_the_token_format(self):
        for label, value in (
            ("empty", ""),
            ("space", "a b"),
            ("leading hyphen", "-a"),
            ("leading dot", ".a"),
            ("slash", "a/b"),
            ("newline", "a\nb"),
            ("65 characters", "a" * 65),
            ("non-ASCII", "日本語"),
            ("a Notion URL", NOTION_URL),
        ):
            with self.subTest(label):
                self.check_invalid(
                    2, "invalid-arguments: --session-id\n", session_ids=["ok-1", value]
                )

    def test_a_session_id_at_the_limits_of_the_token_format_is_accepted(self):
        self.write_feature()
        doc, _ = self.run_ok(session_ids=["a" * 64, "0", "A.b_c-d"])
        self.assertEqual(doc["session_ids"], ["a" * 64, "0", "A.b_c-d"])

    def test_a_workflow_file_that_cannot_be_used(self):
        steps = make_workflow()["workflow"]
        no_verify = dict(make_workflow(), workflow=[s for s in steps if s["id"] != "verify"])
        two_verify = dict(make_workflow(), workflow=steps + [{"id": "verify"}])
        bad_status = make_workflow()
        bad_failed = make_workflow()
        bad_discretionary = make_workflow()
        bad_element = make_workflow(discretionary=[{"perspective": "performance"}])
        bad_review = make_workflow()
        bad_plan = make_workflow()
        for step in bad_status["workflow"]:
            if step["id"] == "verify":
                step["status"] = ["failed"]
        for step in bad_failed["workflow"]:
            if step["id"] == "verify":
                step["failed_items"] = {"id": "AC-1"}
        bad_discretionary["review"]["plan"]["discretionary"] = "performance"
        bad_review["review"] = ["plan"]
        bad_plan["review"]["plan"] = "none"
        failed_without_id = make_workflow("failed", [{"category": "spec"}])
        failed_id_not_text = make_workflow("failed", [{"id": 7, "category": "spec"}])
        failed_item_not_object = make_workflow("failed", ["AC-1"])
        cases = {
            "not YAML": "{{{ not yaml",
            "not a mapping": ["workflow"],
            "no workflow list": {"feature": FEATURE},
            "workflow is not a list": {"workflow": {"id": "verify"}},
            "no verify entry": no_verify,
            "two verify entries": two_verify,
            "status of the wrong type": bad_status,
            "failed_items is not a list": bad_failed,
            "discretionary is not a list": bad_discretionary,
            "discretionary element lacks a reason": bad_element,
            "review is not a mapping": bad_review,
            "plan is not a mapping": bad_plan,
            "failed item without an id": failed_without_id,
            "failed item id that is not text": failed_id_not_text,
            "failed item that is not a mapping": failed_item_not_object,
        }
        for label, workflow in cases.items():
            with self.subTest(label):
                self.check_invalid(1, "invalid-workflow\n", workflow=workflow)

    def test_a_missing_workflow_file(self):
        self.write_feature()
        (self.feature_dir / "workflow.yaml").unlink()
        self.assert_failed(self.run_script(), 1, "invalid-workflow\n")
        self.assertFalse(self.target.exists())

    def test_a_missing_feature_directory(self):
        self.write_reports({"tasks": []})
        self.assert_failed(self.run_script(), 1, "invalid-workflow\n")
        self.assertFalse(self.feature_dir.exists())

    def test_a_review_round_file_that_cannot_be_used(self):
        good = make_finding("a-high")
        cases = {
            "not YAML": "{{{ not yaml",
            "not a mapping": ["findings"],
            "no findings": {"round": 1},
            "findings is not a list": {"round": 1, "findings": {}},
            "a finding is not a mapping": {"round": 1, "findings": [good, "x"]},
            "severity of the wrong type": {
                "round": 1, "findings": [dict(good, severity=["high"])]},
            "resolution of the wrong type": {
                "round": 1, "findings": [dict(good, resolution=3)]},
            "stable_id of the wrong type": {
                "round": 1, "findings": [dict(good, stable_id=["x"])]},
            "title of the wrong type": {
                "round": 1, "findings": [dict(good, title={"a": 1})]},
        }
        for label, record in cases.items():
            with self.subTest(label):
                self.check_invalid(
                    1, "invalid-review-round\n",
                    rounds={"round1.yaml": make_round(1, []), "round2.yaml": record},
                )

    def test_a_round_file_that_is_a_directory(self):
        self.write_feature(rounds={})
        (self.feature_dir / "reviews" / "round1.yaml").mkdir()
        self.assert_failed(self.run_script(), 1, "invalid-review-round\n")
        self.assertFalse(self.target.exists())

    def test_a_reviews_entry_that_is_not_a_directory(self):
        self.write_feature()
        (self.feature_dir / "reviews").write_text("a file")
        self.assert_failed(self.run_script(), 1, "invalid-review-round\n")
        self.assertFalse(self.target.exists())

    def test_a_tier_record_that_cannot_be_used(self):
        cases = {
            "not YAML": "{{{ not yaml",
            "not a mapping": ["tier"],
            "empty file": "",
            "no schema_version": {k: v for k, v in V2_TIER.items() if k != "schema_version"},
            "another schema_version": dict(V2_TIER, schema_version=3),
            "schema_version is a string": dict(V2_TIER, schema_version="2"),
            "schema_version is a bool": dict(V2_TIER, schema_version=True),
            "no tier": {k: v for k, v in V2_TIER.items() if k != "tier"},
            "tier of the wrong type": dict(V2_TIER, tier=["full"]),
            "no bases": {k: v for k, v in V2_TIER.items() if k != "bases"},
            "bases is not a list": dict(V2_TIER, bases={"basis": "description_only"}),
        }
        for label, record in cases.items():
            with self.subTest(label):
                self.check_invalid(1, "invalid-tier-record\n", tier=record)

    def test_a_tier_record_that_is_a_directory(self):
        self.write_feature(tier=V2_TIER)
        path = self.feature_dir / "phase-state" / "tier.yaml"
        path.unlink()
        path.mkdir()
        self.assert_failed(self.run_script(), 1, "invalid-tier-record\n")
        self.assertFalse(self.target.exists())

    def test_a_record_that_expands_far_beyond_its_size_is_refused(self):
        lines = ["schema_version: 2", "tier: full", "l0: &l0 [x, x, x, x, x, x, x, x, x]"]
        for level in range(1, 9):
            ref = "*l%d" % (level - 1)
            lines.append("l%d: &l%d [%s]" % (level, level, ", ".join([ref] * 9)))
        lines.append("bases: *l8")
        self.check_invalid(1, "invalid-tier-record\n", tier="\n".join(lines) + "\n")

    def test_a_record_that_contains_itself_is_refused(self):
        self.check_invalid(
            1, "invalid-tier-record\n",
            tier="schema_version: 2\ntier: full\nbases: &loop [*loop]\n",
        )

    def test_a_value_yaml_loads_as_something_other_than_data_is_refused(self):
        self.check_invalid(
            1, "invalid-tier-record\n",
            tier="schema_version: 2\ntier: full\nbases: []\npre_survey_estimate: !!set {a, b}\n",
        )


# ---------------------------------------------------------------------------
# yaml-load-expansion-limits task0001 (FR1, FR13; TS-1, TS-2, TS-3, TS-7;
# TM-1 to TM-4, TM-7): the three YAML files are read through the common module.
# ---------------------------------------------------------------------------

BOUNDED_SECONDS = 20
BOUNDED_MEMORY = 2 * 1024 * 1024 * 1024
# A run that accepts a document at a limit takes longer.
AT_LIMIT_SECONDS = 120

WORKFLOW_YAML = (
    "schema_version: 1\n"
    f"feature: {FEATURE}\n"
    "workflow:\n"
    "- id: create-spec\n"
    "  status: completed\n"
    "- id: verify\n"
    "  status: completed\n"
    "  result: pass\n"
    "  round: 1\n"
    "  passed_ids: []\n"
    "  failed_items: []\n"
)
ROUND_YAML = "round: 1\nfindings: []\n"
TIER_YAML = f"schema_version: 2\nfeature: {FEATURE}\ntier: full\nbases: []\n"
BASE_TEXT = {"workflow": WORKFLOW_YAML, "round": ROUND_YAML, "tier": TIER_YAML}
# The failure code of each of the three YAML files.
CODES = {
    "workflow": "invalid-workflow",
    "round": "invalid-review-round",
    "tier": "invalid-tier-record",
}


def load_by_path(name, path):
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


_MODULES = {}


def module_named(key):
    """The common module ("common") or the script ("script"), loaded once
    in-process; their limits are read from them at test time."""
    if key not in _MODULES:
        path = BOUNDED_YAML if key == "common" else SCRIPT
        _MODULES[key] = load_by_path(f"_collect_retrospect_test_{key}", path)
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


class TestYamlIsReadThroughTheCommonModule(FeatureCase):
    def feature_with(self, kind, extra="", size=None):
        """The feature directory with the three YAML files in their base
        form; the file of KIND gets EXTRA (top-level members) and, with SIZE,
        a trailing comment so that it is exactly SIZE bytes."""
        texts = dict(BASE_TEXT)
        texts[kind] = texts[kind] + extra
        if size is not None:
            texts[kind] += comment_padding(size - len(texts[kind].encode("utf-8")))
        self.write_feature(
            workflow=texts["workflow"],
            rounds={"round1.yaml": texts["round"]},
            tier=texts["tier"],
        )

    def run_bounded(self, timeout=BOUNDED_SECONDS):
        return self.run_script(timeout=timeout, memory_limit=BOUNDED_MEMORY)

    def assert_refused(self, kind, extra="", size=None):
        """The run fails with the file's code inside the child limits, prints
        nothing else and leaves the feature directory exactly as it was."""
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.new_workspace()
                self.feature_with(kind, extra, size)
                if existing:
                    self.target.write_bytes(OLD_CONTENT)
                before = self.snapshot()
                proc = self.run_bounded()
                self.assert_failed(proc, 1, CODES[kind] + "\n")
                self.assertNotIn(str(self.root), proc.stderr)
                self.assertEqual(self.snapshot(), before)

    def assert_accepted(self, kind, extra="", size=None):
        self.new_workspace()
        self.feature_with(kind, extra, size)
        proc = self.run_bounded(timeout=AT_LIMIT_SECONDS)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(json.loads(proc.stdout), {"written": True, "follow_up_drafts": 0})

    def test_ac3_adversarial_documents_are_refused_with_the_files_code(self):
        for kind in CODES:
            for label, members in ADVERSARIAL_MEMBERS.items():
                with self.subTest(file=kind, document=label):
                    self.assert_refused(kind, members)

    def test_ac3_a_merge_key_is_refused_with_the_files_code(self):
        for kind in CODES:
            for label, members in MERGE_KEY_MEMBERS.items():
                with self.subTest(file=kind, document=label):
                    self.assert_refused(kind, members)

    def test_ac2_a_quoted_merge_key_is_an_ordinary_string_key(self):
        for kind in CODES:
            with self.subTest(file=kind):
                self.assert_accepted(kind, "extra: {'<<': 1, \"<<\": 2}\n")

    def test_ac3_a_second_document_in_any_file_is_refused(self):
        for kind in CODES:
            with self.subTest(file=kind):
                self.assert_refused(kind, "---\nanother: 1\n")

    # --- AC-6: exactly at each limit, and one over --------------------------

    def test_ac6_a_file_exactly_at_the_byte_limit_is_accepted_and_one_more_byte_is_not(self):
        limit_bytes = module_named("common").MAX_BYTES
        for kind in CODES:
            with self.subTest(file=kind):
                self.assert_accepted(kind, size=limit_bytes)
                self.assert_refused(kind, size=limit_bytes + 1)

    def test_ac6_a_file_exactly_at_the_depth_limit_is_accepted_and_one_more_level_is_not(self):
        # The root mapping is the first level; each list of `extra` adds one.
        lists = module_named("common").MAX_DEPTH - 1
        for kind in CODES:
            with self.subTest(file=kind):
                self.assert_accepted(kind, "extra: " + "[" * lists + "]" * lists + "\n")
                self.assert_refused(
                    kind, "extra: " + "[" * (lists + 1) + "]" * (lists + 1) + "\n"
                )

    def test_ac6_a_file_exactly_at_the_node_limit_is_accepted_and_one_more_node_is_not(self):
        limit_nodes = module_named("common").MAX_NODES
        for kind in CODES:
            with self.subTest(file=kind):
                base = expanded_node_count(BASE_TEXT[kind] + "extra: []\n")
                items = limit_nodes - base

                def members(count):
                    return "extra: [" + ", ".join(["0"] * count) + "]\n"

                self.assertEqual(
                    expanded_node_count(BASE_TEXT[kind] + members(items)), limit_nodes
                )
                self.assert_accepted(kind, members(items))
                self.assert_refused(kind, members(items + 1))

    # --- FR13: the script's own limits still apply -----------------------------

    def long_value(self):
        """A string of an eighth of MAX_COPY_BYTES: nine references to it are
        over the limit, four are not."""
        return "a" * (module_named("script").MAX_COPY_BYTES // 8)

    def workflow_with_references(self, references):
        items = "".join(f"  - {{id: i{n}, note: *long}}\n" for n in range(references))
        return (
            f"schema_version: 1\nfeature: {FEATURE}\n"
            f"long: &long '{self.long_value()}'\n"
            "workflow:\n- id: verify\n  status: completed\n  failed_items:\n" + items
        )

    def test_the_copy_byte_limit_still_refuses_a_value_that_expands_past_it(self):
        self.write_feature(workflow=self.workflow_with_references(9))
        before = self.snapshot()
        proc = self.run_bounded(timeout=AT_LIMIT_SECONDS)
        self.assert_failed(proc, 1, "invalid-workflow\n")
        self.assertEqual(self.snapshot(), before)

    def test_the_copy_byte_limit_still_accepts_a_value_within_it(self):
        self.write_feature(workflow=self.workflow_with_references(4))
        proc = self.run_bounded(timeout=AT_LIMIT_SECONDS)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = parse_yaml(self.target.read_text(encoding="utf-8"))
        self.assertEqual(len(doc["signals"]["verification_failures"]), 4)
        self.assertEqual(
            doc["signals"]["verification_failures"][3]["note"], self.long_value()
        )

    def test_the_expanded_size_check_still_refuses_a_document_that_is_too_large_in_all(self):
        # Each copied value is within MAX_COPY_BYTES; together they are not.
        references = 5
        tier = (
            f"schema_version: 2\nfeature: {FEATURE}\ntier: full\n"
            f"long: &long '{self.long_value()}'\n"
            "bases:\n"
            + "".join(f"- {{basis: b{n}, score: *long}}\n" for n in range(references))
        )
        self.write_feature(
            workflow=self.workflow_with_references(references), tier=tier
        )
        before = self.snapshot()
        proc = self.run_bounded(timeout=AT_LIMIT_SECONDS)
        self.assert_failed(proc, 1, "invalid-review-round\n")
        self.assertEqual(self.snapshot(), before)


class TestAc7ErrorSurface(FeatureCase):
    """AC-7 (TM-3, NFR2, NFR4): a fixed code and at most one name on stderr,
    nothing on stdout, exit status 2 for an argument error and 1 otherwise."""

    UNIQUE = "uniq-value-9f3a1c"

    def test_argument_errors_exit_2_with_a_code_and_at_most_one_name(self):
        self.write_feature()
        base = ["--feature-dir", str(self.feature_dir),
                "--implementer-reports", str(self.reports_path)]
        cases = (
            ("no arguments", [], "invalid-arguments: --feature-dir\n"),
            ("no feature dir", base[2:], "invalid-arguments: --feature-dir\n"),
            ("no reports", base[:2], "invalid-arguments: --implementer-reports\n"),
            ("unknown option", base + ["--" + self.UNIQUE, "x"], "invalid-arguments\n"),
            ("positional", base + [self.UNIQUE], "invalid-arguments\n"),
            ("repeated feature dir", base + base[:2], "invalid-arguments: --feature-dir\n"),
            ("repeated reports", base + base[2:], "invalid-arguments: --implementer-reports\n"),
            ("value missing", base[:3], "invalid-arguments: --implementer-reports\n"),
            ("session id value missing", base + ["--session-id"],
             "invalid-arguments: --session-id\n"),
            ("empty feature dir", ["--feature-dir", ""] + base[2:],
             "invalid-arguments: --feature-dir\n"),
            ("empty reports", base[:2] + ["--implementer-reports", ""],
             "invalid-arguments: --implementer-reports\n"),
            ("an abbreviated option", ["--feature", str(self.feature_dir)] + base[2:],
             "invalid-arguments\n"),
        )
        for label, args, stderr in cases:
            with self.subTest(label):
                proc = self.run_script(args=args)
                self.assert_failed(proc, 2, stderr)
                self.assertFalse(self.target.exists())

    def test_a_feature_directory_with_no_last_segment_is_an_argument_error(self):
        self.write_feature()
        proc = self.run_script(feature_dir="/")
        self.assert_failed(proc, 2, "invalid-arguments: --feature-dir\n")

    def test_other_failures_exit_1(self):
        self.write_feature(workflow="{{{ not yaml")
        self.assertEqual(self.run_script().returncode, 1)

    def test_no_failure_prints_an_input_value_or_a_path(self):
        marker_dir = "uniq-dir-77c2e0"
        failing = {
            "reports": ("invalid-reports", {"reports": {"tasks": [{"task": self.UNIQUE + " x"}]}}),
            "workflow": ("invalid-workflow", {"workflow": "{{{ " + self.UNIQUE}),
            "round": ("invalid-review-round", {
                "rounds": {"round1.yaml": "{{{ " + self.UNIQUE}}),
            "tier": ("invalid-tier-record", {"tier": "{{{ " + self.UNIQUE}),
            "forbidden": ("forbidden-content: signals.file_prediction_misses", {
                "reports": {"tasks": [{"task": "task0001", "conflict_retries": 0,
                                       "deviations": [self.UNIQUE + " " + HOME_PATH]}]}}),
        }
        for label, (code, feature) in failing.items():
            with self.subTest(label):
                self.new_workspace(feature=marker_dir)
                self.write_feature(**feature)
                proc = self.run_script()
                self.assert_failed(proc, 1, code + "\n")
                for leaked in (self.UNIQUE, marker_dir, str(self.root),
                               str(self.reports_path), HOME_PATH, PLACEHOLDER_HOME):
                    self.assertNotIn(leaked, proc.stdout + proc.stderr)

    def test_an_argument_error_prints_neither_a_value_nor_a_path(self):
        self.write_feature()
        proc = self.run_script(
            args=["--feature-dir", str(self.feature_dir), "--implementer-reports",
                  str(self.reports_path), "--session-id", "bad " + self.UNIQUE]
        )
        self.assert_failed(proc, 2, "invalid-arguments: --session-id\n")
        self.assertNotIn(self.UNIQUE, proc.stderr)
        self.assertNotIn(str(self.root), proc.stderr)

    def test_a_success_prints_one_json_line_and_nothing_on_stderr(self):
        self.write_feature()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(proc.stdout.count("\n"), 1)
        self.assertEqual(json.loads(proc.stdout), {"written": True, "follow_up_drafts": 0})

    def test_a_run_without_the_no_bytecode_flag_creates_nothing_under_em_workflow(self):
        self.write_feature(tier=V2_TIER)
        before = self.snapshot(PLUGIN_DIR)
        proc = self.run_script(bytecode=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.snapshot(PLUGIN_DIR), before)

    def test_a_run_on_a_copy_of_the_plugin_tree_creates_no_pycache(self):
        tree = self.root / "plugin"
        (tree / "scripts").mkdir(parents=True)
        (tree / "hooks").mkdir()
        shutil.copy(SCRIPT, tree / "scripts" / "collect-retrospect.py")
        shutil.copy(BOUNDED_YAML, tree / "scripts" / "bounded_yaml.py")
        shutil.copy(GUARD, tree / "hooks" / "doc-redaction-guard.py")
        before = self.snapshot(tree)
        self.write_feature()
        proc = self.run_script(script=tree / "scripts" / "collect-retrospect.py", bytecode=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.snapshot(tree), before)
        self.assertEqual(
            [p for p in self.snapshot(tree) if "__pycache__" in p or p.endswith(".pyc")], []
        )

    def test_the_script_names_no_forbidden_helper_or_process(self):
        # The script runs no git command, opens no network connection and
        # starts no process (NFR3), and imports only the standard library and
        # PyYAML.
        source = SCRIPT.read_text(encoding="utf-8")
        for word in ("subprocess", "socket", "urllib", "http.client", "os.system", "Popen"):
            with self.subTest(word=word):
                self.assertNotIn(word, source)


# --- TS-15 --------------------------------------------------------------------


class TestWorkspaceRootIsItsRealPath(FeatureCase):
    """AC-1, AC-2 (TS-15): the script refuses a feature directory whose real
    path differs, so the fixtures are built under the real path of the
    temporary directory, also when the temporary directory is reached through a
    symbolic link."""

    def test_ts15_the_workspace_root_equals_its_real_path_under_a_linked_tmp(self):
        with tempdir_through_a_link(self) as target:
            self.new_workspace()
        self.assertEqual(str(self.root), os.path.realpath(self.root))
        self.assertTrue(str(self.root).startswith(target + os.sep), str(self.root))
        for path in (self.feature_dir, self.reports_path, self.target):
            self.assertEqual(str(path), os.path.realpath(path))

    def test_ts15_a_run_succeeds_on_fixtures_built_under_a_linked_tmp(self):
        with tempdir_through_a_link(self):
            self.new_workspace()
            self.write_feature()
            proc = self.run_script()
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(self.target.is_file())


# ---------------------------------------------------------------------------
# yaml-load-expansion-limits task0003 (FR8, FR13, NFR3, NFR4, NFR5): the text
# the script emits is bounded, not only the strings it copies. AC-1 to AC-3 run
# the script as a child process inside the child limits; AC-4 calls the dump
# in-process; AC-5 is the case a bound that is too eager would break.
# ---------------------------------------------------------------------------

# A 4,000-digit integer is below the interpreter's default limit on integer
# string conversion, so the load itself accepts it.
INTEGER_DIGITS = 4000
BIG_INTEGER_TEXT = "7" * INTEGER_DIGITS
BIG_INTEGER = int(BIG_INTEGER_TEXT)
# The pieces of a multi-line string at a nested level: a line "a" and its break.
LINE_PAIR = "a\n"
# The dumped text of a record must be at least this many times MAX_COPY_BYTES.
DUMP_MULTIPLE = 50
# Strings of one shared value in the multi-line fixture, in line pairs.
PAIRS_PER_STRING = 16384


def tier_with_shared_integer(references):
    """A tier record whose bases is a block sequence of REFERENCES aliases to
    one integer."""
    return (
        f"schema_version: 2\nfeature: {FEATURE}\ntier: full\n"
        f"big: &n {BIG_INTEGER_TEXT}\n"
        "bases:\n" + "- *n\n" * references
    )


def workflow_with_shared_integer(references, value=None):
    """A workflow whose verify entry's failed_items is a block sequence of
    REFERENCES aliases to one integer (the 4,000-digit one unless VALUE, the
    text of another, is given)."""
    return (
        f"schema_version: 1\nfeature: {FEATURE}\n"
        f"big: &n {BIG_INTEGER_TEXT if value is None else value}\n"
        "workflow:\n- id: verify\n  status: completed\n  failed_items:\n"
        + "  - *n\n" * references
    )


def tier_with_multi_line_string(levels, references):
    """A tier record whose pre_survey_estimate nests LEVELS mappings, the
    innermost holding REFERENCES aliases to one multi-line string of
    PAIRS_PER_STRING lines (a double-quoted scalar with `\\n` escapes)."""
    leaf = "{" + ", ".join(f"k{n}: *s" for n in range(references)) + "}"
    nested = "{a: " * (levels - 1) + leaf + "}" * (levels - 1)
    return (
        f"schema_version: 2\nfeature: {FEATURE}\ntier: full\n"
        f's: &s "{"a\\n" * PAIRS_PER_STRING}"\n'
        "bases: []\n"
        f"pre_survey_estimate: {nested}\n"
    )


class TestEmittedSizeIsBounded(FeatureCase):
    """AC-1, AC-2, AC-3, AC-5: whatever the per-reference count does not see,
    the emitted text is bounded all the same."""

    def assert_within_the_common_limits(self, text):
        common = module_named("common")
        self.assertLessEqual(len(text.encode("utf-8")), common.MAX_BYTES)
        # compose_limited refuses a document over the depth or node limit.
        self.assertLessEqual(expanded_node_count(text), common.MAX_NODES)

    def assert_refused_within_the_child_limits(self, code, **feature):
        """The run fails with CODE inside the child limits, prints nothing else
        and leaves the feature directory exactly as it was, both with an
        existing retrospect.yaml and without one."""
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.new_workspace()
                self.write_feature(**feature)
                if existing:
                    self.target.write_bytes(OLD_CONTENT)
                before = self.snapshot()
                try:
                    proc = self.run_script(
                        timeout=BOUNDED_SECONDS, memory_limit=BOUNDED_MEMORY
                    )
                except subprocess.TimeoutExpired:
                    self.fail(f"the run did not end within {BOUNDED_SECONDS} seconds")
                self.assert_failed(proc, 1, code + "\n")
                self.assertNotIn(str(self.root), proc.stderr)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual(self.target.exists(), existing)

    def references_over_the_copy_limit(self):
        limit = module_named("script").MAX_COPY_BYTES
        references = limit // INTEGER_DIGITS + 10
        # Counted once per reference the digits are over the limit; the
        # strings of the document are a few dozen bytes.
        self.assertGreater(references * INTEGER_DIGITS, limit)
        return references

    def test_ac1_a_shared_integer_in_the_tier_bases_is_charged_at_every_reference(self):
        tier = tier_with_shared_integer(self.references_over_the_copy_limit())
        self.assert_within_the_common_limits(tier)
        self.assert_refused_within_the_child_limits("invalid-tier-record", tier=tier)

    def test_ac2_a_shared_integer_in_the_failed_items_is_charged_at_every_reference(self):
        workflow = workflow_with_shared_integer(self.references_over_the_copy_limit())
        self.assert_within_the_common_limits(workflow)
        self.assert_refused_within_the_child_limits("invalid-workflow", workflow=workflow)

    def test_an_integer_too_long_to_be_written_as_text_is_refused_with_the_files_code(self):
        # Hexadecimal digits are not limited at the load, but the dump cannot
        # write more decimal digits than the interpreter converts.
        value = "0x" + "f" * (2 * INTEGER_DIGITS)
        self.write_feature(workflow=workflow_with_shared_integer(1, value))
        before = self.snapshot()
        proc = self.run_script(
            env={"PYTHONINTMAXSTRDIGITS": "4300"},
            timeout=BOUNDED_SECONDS,
            memory_limit=BOUNDED_MEMORY,
        )
        self.assert_failed(proc, 1, "invalid-workflow\n")
        self.assertEqual(self.snapshot(), before)

    def dumped_bytes_per_line_pair(self, levels):
        """The bytes the script's dump writes for one more line pair of a
        multi-line string, in the place of the fixture: the innermost of LEVELS
        mappings under signals.tier_decision.pre_survey_estimate. Measured on
        two small values, so that nothing near the limit is dumped here."""
        script = module_named("script")

        def dumped(pairs):
            value = {"k0": LINE_PAIR * pairs}
            for _ in range(levels - 1):
                value = {"a": value}
            return len(
                script.dump_yaml(
                    {"signals": {"tier_decision": {"pre_survey_estimate": value}}}
                )
            )

        small, large = 10, 110
        return (dumped(large) - dumped(small)) / (large - small)

    def test_ac3_indentation_of_a_nested_multi_line_string_cannot_grow_the_emitted_text(self):
        script = module_named("script")
        common = module_named("common")
        levels = min(common.MAX_DEPTH - 1, script.MAX_COPY_DEPTH)
        per_pair = self.dumped_bytes_per_line_pair(levels)
        # Enough references that the dumped text is DUMP_MULTIPLE times the
        # limit (plus one for the rounding), while the strings counted once per
        # reference stay within it.
        needed = DUMP_MULTIPLE * script.MAX_COPY_BYTES / per_pair
        references = int(needed / PAIRS_PER_STRING) + 2
        counted = references * PAIRS_PER_STRING * len(LINE_PAIR)
        self.assertLess(counted + 64 * 1024, script.MAX_COPY_BYTES)
        self.assertGreaterEqual(
            references * PAIRS_PER_STRING * per_pair,
            DUMP_MULTIPLE * script.MAX_COPY_BYTES,
        )
        tier = tier_with_multi_line_string(levels, references)
        self.assert_within_the_common_limits(tier)
        self.assert_refused_within_the_child_limits("invalid-review-round", tier=tier)

    def test_ac5_a_few_references_to_one_integer_are_written_in_full_at_each(self):
        references = 3
        self.write_feature(workflow=workflow_with_shared_integer(references))
        doc, text = self.run_ok(timeout=BOUNDED_SECONDS, memory_limit=BOUNDED_MEMORY)
        self.assertEqual(
            doc["signals"]["verification_failures"], [BIG_INTEGER] * references
        )
        self.assertEqual(text.count(BIG_INTEGER_TEXT), references)


class RecordingTee:
    """A stream that passes every piece on and notes how many UTF-8 bytes it
    was handed in all, and in the last piece."""

    def __init__(self, stream):
        self.stream = stream
        self.handed = 0
        self.last = 0

    def write(self, piece):
        self.last = len(piece.encode("utf-8", "surrogatepass"))
        self.handed += self.last
        self.stream.write(piece)


class RecordingYaml:
    """Stands in for the `yaml` of the script: every attribute is the real
    one's, but the stream of a dump is handed through a RecordingTee. The test
    module itself never imports PyYAML."""

    def __init__(self, real):
        self._real = real
        self.tees = []

    def __getattr__(self, name):
        return getattr(self._real, name)

    def dump(self, value, stream=None, **kwargs):
        if stream is None:
            raise AssertionError("the dumper was not given a sink to write into")
        tee = RecordingTee(stream)
        self.tees.append(tee)
        return self._real.dump(value, tee, **kwargs)


class TestDumpIsBounded(unittest.TestCase):
    """AC-4: the dump writes into a sink that refuses past MAX_COPY_BYTES, so
    the dumper never builds more than that."""

    def setUp(self):
        self.script = load_by_path("_collect_retrospect_dump_test", SCRIPT)
        self.limit = self.script.MAX_COPY_BYTES
        self.recording = None

    def assert_refused_at_the_crossing_piece(self, value):
        if self.recording is None:
            self.recording = RecordingYaml(self.script.yaml)
            self.script.yaml = self.recording
        with self.assertRaises(self.script.Failure) as caught:
            self.script.dump_yaml(value)
        self.assertEqual(caught.exception.code, "invalid-review-round")
        self.assertIsNone(caught.exception.name)
        tee = self.recording.tees[-1]
        # What the sink was handed is the limit and at most the one piece
        # whose addition crossed it.
        self.assertGreater(tee.handed, self.limit)
        self.assertLessEqual(tee.handed - tee.last, self.limit)

    def test_ac4_a_dump_past_the_limit_stops_at_the_piece_that_crosses_it(self):
        piece = 1_000_000
        self.assertGreater(12 * piece, self.limit)
        self.assert_refused_at_the_crossing_piece(["x" * piece] * 12)

    def test_ac4_the_sink_counts_utf8_bytes_not_characters(self):
        # More characters than the limit would be too many; these are fewer.
        characters = self.limit // 3 + 1
        self.assertLess(characters, self.limit)
        self.assert_refused_at_the_crossing_piece({"k": "\u3042" * characters})

    def test_ac4_a_dump_of_exactly_the_limit_is_returned_and_one_byte_more_is_not(self):
        fixed = len("k: ") + len("\n")
        text = self.script.dump_yaml({"k": "x" * (self.limit - fixed)})
        self.assertEqual(len(text.encode("utf-8")), self.limit)
        self.assertEqual(text, "k: " + "x" * (self.limit - fixed) + "\n")
        self.assert_refused_at_the_crossing_piece({"k": "x" * (self.limit - fixed + 1)})

    def test_ac4_a_dump_within_the_limit_is_the_same_text_as_before(self):
        value = {
            "a": [1, "two", {"b": None}],
            "c": "multi\nline",
            "d": 1.5,
            "e": True,
            "f": "\u3042 is written as it is",
        }
        self.assertEqual(
            self.script.dump_yaml(value),
            "a:\n- 1\n- two\n- b: null\nc: 'multi\n\n  line'\nd: 1.5\ne: true\n"
            "f: \u3042 is written as it is\n",
        )


if __name__ == "__main__":
    unittest.main()
