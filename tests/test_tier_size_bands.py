"""Tests for feature-docs/tier-size-bands: the four size bands, the
description-only decision when the pre-survey is unusable, and the `direct`
tier's record and raise. Document checks read the raw text."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "em-workflow"
SCRIPT = PLUGIN / "scripts" / "tier.py"
RULES = PLUGIN / "references" / "tier-rules.yaml"
DEVELOP = PLUGIN / "skills" / "develop" / "SKILL.md"
CREATE_SPEC = PLUGIN / "references" / "phases" / "create-spec-phase.md"
CREATE_PLAN = PLUGIN / "references" / "phases" / "create-plan-phase.md"

SURVEY = {
    name: "observed"
    for name in (
        "files_expected", "changed_lines_approx", "new_functions_needed",
        "new_files_needed", "new_dependencies_needed", "covering_tests_exist",
        "spillover_modules", "test_change_kind", "added_test_cases_approx",
        "body_change_kind", "change_containment", "caller_and_dependency_count",
        "changes_external_contract", "changes_behavior",
    )
}
SURVEY["work_still_required"] = True

BANDS = (
    ((0.0, 0.0, 0.5, 0.5), "full"),
    ((0.1, 0.1, 0.2, 0.6), "full"),
    ((0.0, 0.0, 0.51, 0.49), "reduced"),
    ((0.0, 0.0, 1.0, 0.0), "reduced"),
    ((0.0, 0.84, 0.16, 0.0), "reduced"),
    ((0.0, 0.85, 0.15, 0.0), "minimal"),
    ((0.79, 0.21, 0.0, 0.0), "minimal"),
    ((0.8, 0.0, 0.2, 0.0), "direct"),
    ((1.0, 0.0, 0.0, 0.0), "direct"),
)


def run(*args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *map(str, args)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)


def score(values):
    return json.dumps({"answers": {"q": {
        "probabilities": dict(zip("0123", values))}}})


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def put(self, name, text):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def decide(self, description, final=None, rules=RULES, description_status=0):
        args = ["decide", "--description-status", description_status,
                "--description-output", self.put("d", score(description)),
                "--rules", rules]
        if final is None:
            args += ["--pre-survey-status", 1]
        else:
            args += ["--pre-survey-status", 0,
                     "--pre-survey-output", self.put("s", json.dumps(SURVEY)),
                     "--final-status", 0,
                     "--final-output", self.put("f", score(final))]
        done = run(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)


class TestBands(Base):
    def test_final_reading_decides_the_band(self):
        for values, tier in BANDS:
            with self.subTest(values=values):
                # The opposite first reading must not matter.
                first = (0, 0, 0, 1) if tier != "full" else (1, 0, 0, 0)
                result = self.decide(first, values)
                self.assertEqual(result["tier"], tier)
                self.assertEqual(result["decided_by"], "threshold_rows:" + tier)

    def test_first_reading_decides_when_the_pre_survey_is_unusable(self):
        for values, tier in BANDS:
            with self.subTest(values=values):
                result = self.decide(values)
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], tier)
                self.assertEqual(result["decided_by"], "threshold_rows:" + tier)
                self.assertFalse(result["codex_available"])

    def test_unusable_judgement_stays_full(self):
        result = self.decide((1, 0, 0, 0), description_status=1)
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")

    def test_an_unknown_row_member_gives_full(self):
        text = RULES.read_text(encoding="utf-8")
        for member in ("bucket3_floor", "bucket0_floor", "bucket0_1_sum_floor"):
            with self.subTest(member=member):
                changed, count = re.subn(
                    r"(?m)^    %s:" % member, "    renamed_floor:", text)
                self.assertEqual(count, 1)
                result = self.decide(
                    (0, 0, 1, 0), rules=self.put("rules.yaml", changed))
                self.assertEqual(result["tier"], "full")
                self.assertEqual(
                    result["decided_by"], "fallback_matrix:malformed_input")
                self.assertIn("renamed_floor", result["reason"])


class TestDirectRecord(Base):
    def feature(self):
        path = self.tmp / "feature-docs" / "demo"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def record(self, values):
        decision = self.put("decision.json", json.dumps(self.decide(values)))
        done = run("record", "--feature-dir", self.feature(), "--decision", decision)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)["record"]

    def test_direct_is_recorded_without_a_fallback_reason_and_read_back(self):
        record = self.record((1, 0, 0, 0))
        self.assertEqual(record["tier"], "direct")
        self.assertNotIn("fallback_reason", record)
        again = run("record", "--feature-dir", self.feature())
        self.assertEqual(json.loads(again.stdout)["record"], record)

    def test_leave_direct_raises_only_the_tier(self):
        record = self.record((1, 0, 0, 0))
        done = run("leave-direct", "--feature-dir", self.feature())
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["record"],
                         {**record, "tier": "minimal"})
        again = run("record", "--feature-dir", self.feature())
        self.assertEqual(json.loads(again.stdout)["tier"], "minimal")

    def test_leave_direct_refuses_any_other_tier_and_an_absent_record(self):
        done = run("leave-direct", "--feature-dir", self.feature())
        self.assertEqual((done.returncode, done.stderr), (1, "tier-not-direct\n"))
        self.record((0, 0, 1, 0))
        path = self.feature() / "phase-state" / "tier.yaml"
        before = path.read_bytes()
        done = run("leave-direct", "--feature-dir", self.feature())
        self.assertEqual((done.returncode, done.stderr), (1, "tier-not-direct\n"))
        self.assertEqual(path.read_bytes(), before)

    def test_upgrade_refuses_a_direct_workflow(self):
        workflow = self.put("workflow.yaml", "tier: direct\nworkflow: []\n")
        done = run("upgrade", "--workflow", workflow, "--trigger", "review",
                   "--origin-id", "x", "--recorded-at-commit", "a" * 40)
        self.assertEqual((done.returncode, done.stderr), (1, "tier-invalid\n"))


def section(path, heading):
    text = path.read_text(encoding="utf-8")
    level = heading.split(" ")[0]
    start = text.index(heading + "\n")
    match = re.compile(r"(?m)^#{1,%d} " % len(level)).search(
        text, start + len(heading))
    return re.sub(r"\s+", " ", text[start:match.start() if match else None])


class TestDocuments(unittest.TestCase):
    def test_develop_describes_the_direct_flow(self):
        body = section(DEVELOP, "## direct フロー")
        for needed in ("model: sonnet", "behavior_changed", "matches_request",
                       "tier.py", "leave-direct", "workflow.yaml", "Step C",
                       "gitignore-guard", "TASK.md", "起点コミット", "再開",
                       "`reductions`",
                       "`feature-docs/{feature}/` 以外"):
            self.assertIn(needed, body)

    def test_direct_change_step_lists_the_wording_replacement_order(self):
        body = re.sub(r"\s", "", section(DEVELOP, "## direct フロー"))
        step = body[body.index("1.**変更**"):body.index("2.**レビュー**")]
        positions = [step.find(needed) for needed in (
            "文言の置き換えでは、次の順に行う",
            "(1)対象の文言を洗い出し、from/toのリストを作る",
            "(2)同じリストで、本体、テスト、文書を置換する",
            "(3)置換後に、古い文言が残っていないことを検索で確かめる",
        )]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_direct_review_step_counts_wording_replacement_as_no_behavior_change(self):
        body = re.sub(r"\s", "", section(DEVELOP, "## direct フロー"))
        step = body[body.index("2.**レビュー**"):body.index("3.**判定**")]
        item = step[step.index("`behavior_changed`:"):step.index("`matches_request`:")]
        self.assertIn(
            "コメントと文書の文言の変更、および利用者に見える文と"
            "それに合わせたテストの期待文の置き換えはfalse", item)

    def test_merge_reads_the_task_document_when_there_is_no_spec(self):
        text = (PLUGIN / "skills" / "merge" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`SPEC.md` も `TASK.md` も読めない", text)
        self.assertIn("git show MERGE_HEAD:feature-docs/<name>/TASK.md", text)

    def test_create_spec_is_no_once_boundary_at_the_reduced_tier(self):
        body = section(DEVELOP, "## `--once` のフェーズ境界")
        self.assertRegex(body, r"`reduced` tier の create-spec の完了は境界ではない")

    def test_reduced_runs_the_worker_roles_in_one_context(self):
        body = section(CREATE_SPEC, "### Single-context execution at the `reduced` tier")
        for needed in ("requirements-analyst", "spec-writer",
                       "implementation-planner", "validate-worker-output.py"):
            self.assertIn(needed, body)
        self.assertIn("Single-context execution at the `reduced` tier",
                      section(CREATE_PLAN, "## 1. Purpose and ownership"))

    def test_reduced_keeps_the_implementation_plan_for_several_tasks(self):
        row = next(line for line in DEVELOP.read_text(encoding="utf-8").splitlines()
                   if line.startswith("| `reduced` |"))
        self.assertIn("IMPLEMENTATION.md はタスクが 1 つのときだけ", row)


if __name__ == "__main__":
    unittest.main()
