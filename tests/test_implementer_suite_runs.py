"""The implementer runs the full suite twice: the baseline run, and one final
run after the test record is written. In between it runs only related tests.
"""

import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENTER_PATH = PLUGIN / "agents" / "implementer.md"
TDD_SKILL_PATH = PLUGIN / "skills" / "tdd-testing" / "SKILL.md"


def _between(path, start, end):
    text = path.read_text(encoding="utf-8")
    begin = text.index(start)
    return " ".join(text[begin : text.index(end, begin)].split())


class PhraseTestCase(unittest.TestCase):
    def assert_phrases(self, section, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)


class TestImplementer(PhraseTestCase):
    @classmethod
    def setUpClass(cls):
        cls.step_4a = _between(IMPLEMENTER_PATH, "#### 4a.", "#### 4b.")
        cls.step_4b = _between(IMPLEMENTER_PATH, "#### 4b.", "#### 4c.")
        cls.step_4c = _between(IMPLEMENTER_PATH, "#### 4c.", "### Step 5")
        cls.step_6 = _between(IMPLEMENTER_PATH, "### Step 6", "### Step 7")

    def test_baseline_run_stays_mandatory(self):
        self.assert_phrases(
            self.step_4a,
            (
                "Before creating or editing a single file, run `project_commands.test`",
                "This run is mandatory.",
            ),
        )

    def test_only_related_tests_run_while_implementing(self):
        self.assert_phrases(
            self.step_4b,
            (
                "run only the related tests",
                "the tests you wrote or changed and the existing tests that "
                "exercise the files you changed",
                "When the related tests cannot be run on their own, run "
                "`project_commands.test` instead.",
            ),
        )

    def test_regression_verdict_comes_from_the_final_run(self):
        self.assertIn("The final run in 4c decides this", self.step_4b)
        self.assertIn(
            "`final_failures` minus `baseline_failures` MUST be empty", self.step_4b
        )

    def test_one_final_run_after_the_record(self):
        self.assert_phrases(
            self.step_4c,
            (
                "After writing the record, run `project_commands.test` once",
                "This is the final run",
                "Finish the build and the format command before it.",
                "Fill in `final_failures` from this run",
                "that edit alone needs no further run",
            ),
        )

    def test_any_later_change_repeats_the_final_run(self):
        self.assertIn(
            "After any other change to a file the suite reads, the final run "
            "is repeated",
            self.step_4c,
        )

    def test_conflict_cycle_keeps_its_runs(self):
        self.assert_phrases(
            self.step_6,
            (
                "re-run the suite right after adopting the parent side",
                "the suite is always re-run",
            ),
        )


class TestTddSkill(PhraseTestCase):
    @classmethod
    def setUpClass(cls):
        cls.procedure = _between(
            TDD_SKILL_PATH, "## Test-first procedure", "## Translating"
        )

    def test_full_suite_runs_at_the_start_and_once_at_the_end(self):
        self.assert_phrases(
            self.procedure,
            (
                "run the suite and record which tests already fail",
                "In steps 2 to 5, run only the related tests",
                "Run the full suite once at the end",
            ),
        )


if __name__ == "__main__":
    unittest.main()
