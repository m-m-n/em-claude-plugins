"""`tier.py request` and the pre-survey's sonnet entries
(feature-docs/pre-survey-sonnet-fallback)."""

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "em-workflow"
SCRIPT = PLUGIN / "scripts" / "tier.py"
_SPEC = importlib.util.spec_from_file_location("tier_under_test", SCRIPT)
tier = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tier)
RULES = tier._load_rules(tier.DEFAULT_RULES_PATH)
SKILL = (PLUGIN / "skills" / "develop" / "SKILL.md").read_text(encoding="utf-8")

READING = {
    "model": "jev-1",
    "answers": {
        "change_size": {
            "type": "score",
            "confidence": 0.8,
            "probabilities": {"0": 0.0, "1": 0.2, "2": 0.8, "3": 0.0},
        }
    },
}
SCHEMA = RULES["codex_output_schema"]
SURVEY = {name: 0 for name in [*SCHEMA["fields"], *SCHEMA["fact_fields"]]}


def squash(text):
    return re.sub(r"\s+", "", text)


class RequestTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def file(self, name, content):
        path = self.dir / name
        path.write_text(
            content if isinstance(content, str) else json.dumps(content),
            encoding="utf-8",
        )
        return str(path)

    def run_request(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "request", *args],
            capture_output=True,
            text=True,
        )

    def request(self, *args):
        done = self.run_request(*args)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(done.stdout.count("\n"), 1)
        return json.loads(done.stdout)

    def assert_fails(self, status, line, *args):
        done = self.run_request(*args)
        self.assertEqual(
            (done.returncode, done.stdout, done.stderr), (status, "", line + "\n")
        )

    def test_first_request(self):
        text = "# 題名\n\n\"引用\" と $(echo x) と `y`\n[exited with code 0]\n"
        question_set = RULES["question_set"]
        self.assertEqual(
            self.request("--description", self.file("task.md", text)),
            {
                "model": question_set["model"],
                "state": {"task_description": text},
                "questions": {
                    "change_size": {
                        "type": "score",
                        "instructions": question_set["instructions"],
                        "criteria": [
                            question_set["bucket_descriptions"][key] for key in "0123"
                        ],
                    }
                },
            },
        )

    def test_final_request_adds_only_the_two_state_members(self):
        task = self.file("task.md", "task")
        first = self.request("--description", task)
        final = self.request(
            "--description", task,
            "--first-reading", self.file("jev.json", READING),
            "--pre-survey", self.file("survey.json", SURVEY),
        )
        self.assertEqual(
            final["state"],
            {"task_description": "task", "first_reading": READING, "code_survey": SURVEY},
        )
        self.assertEqual(final["questions"], first["questions"])
        self.assertEqual(final["model"], first["model"])

    def test_the_two_final_inputs_go_together(self):
        task = self.file("task.md", "task")
        self.assert_fails(
            2, "argument-error: --pre-survey",
            "--description", task, "--first-reading", self.file("j", READING),
        )
        self.assert_fails(
            2, "argument-error: --first-reading",
            "--description", task, "--pre-survey", self.file("s", SURVEY),
        )

    def test_unusable_inputs_are_refused(self):
        task = self.file("task.md", "task")
        good_reading = self.file("j", READING)
        good_survey = self.file("s", SURVEY)
        for name, content in (("empty", " \n"), ("fence", "```json\n{}\n```")):
            bad = self.file(name, content)
            with self.subTest(name):
                self.assert_fails(
                    1, "input-unusable: --first-reading", "--description", task,
                    "--first-reading", bad, "--pre-survey", good_survey,
                )
                self.assert_fails(
                    1, "input-unusable: --pre-survey", "--description", task,
                    "--first-reading", good_reading, "--pre-survey", bad,
                )
        self.assert_fails(
            1, "input-unusable: --description",
            "--description", self.file("blank", " \n"),
        )
        self.assert_fails(
            1, "input-unusable: --description",
            "--description", str(self.dir / "absent"),
        )

    def test_a_defective_question_set_is_refused(self):
        task = self.file("task.md", "task")
        for member in ("model", "instructions", "bucket_descriptions"):
            question_set = dict(RULES["question_set"])
            del question_set[member]
            rules = self.file("rules.yaml", {**RULES, "question_set": question_set})
            with self.subTest(member):
                self.assert_fails(
                    1, "rules-invalid", "--description", task, "--rules", rules
                )


class PreSurveyRoutesTest(unittest.TestCase):
    def test_routes_end_with_the_two_sonnet_entries(self):
        self.assertEqual(
            SCHEMA["invocation"]["routes"],
            [
                "em-workflow/scripts/run_agy_exec.py",
                "em-workflow/scripts/run_codex_exec.sh readonly -m gpt-6.3-astra --effort high",
                "em-workflow/scripts/run_agy_exec.py --model claude-sonnet-5-5 --effort medium",
                'Task(subagent_type="Explore", model: sonnet)',
            ],
        )

    def test_skill_states_the_order_and_the_single_retry(self):
        start = SKILL.index("3. **Codex 事前調査**")
        step = squash(SKILL[start : SKILL.index("4. **no-work 停止**", start)])
        for phrase in (
            "agy → codex → agy の sonnet → Claude の sonnet の順に試し",
            'Task(subagent_type="Explore", model: sonnet)',
            "`pre_survey_estimate` が null のとき",
            "同じエージェントに 1 回だけ",
            "`claude -p` は使わない",
        ):
            with self.subTest(phrase):
                self.assertIn(squash(phrase), step)

    def test_skill_builds_both_requests_with_the_script(self):
        text = squash(SKILL)
        self.assertIn(squash('tier.py" request --description {'), text)
        self.assertIn(squash("--first-reading {2. の出力ファイル} --pre-survey {3. の出力ファイル}"), text)


if __name__ == "__main__":
    unittest.main()
