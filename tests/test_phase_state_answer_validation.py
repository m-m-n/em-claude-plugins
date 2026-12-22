"""Validator-CLI tests of the phase-state answers fix.

Covers AC-6 of feature-docs/workflow-transition-script/tasks/task0001.md
(FR8, TS-17): `validate-worker-output.py --kind phase-state` reads a missing
answer `question_id` from the answers map key and accepts a null `packet_id`
in a phase-state answer, while `--kind answers` keeps requiring both fields.

Every check drives the validator as a child process through its command line
with a JSON input file, as the existing validator tests do. Phase-state
documents are derived from the committed valid fixture under
em-workflow/references/fixtures/phase-state/ without modifying it.
"""

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = REPO_ROOT / "em-workflow" / "scripts" / "validate-worker-output.py"
BASE_FIXTURE = (
    REPO_ROOT / "em-workflow" / "references" / "fixtures" / "phase-state"
    / "initialized" / "valid-initialized" / "input.json"
)

QUESTION_ID = "requirement.fr4.tbd-resolution"


def stored_answer(**over):
    """An answers entry as phase-state.md stores it: no question_id field."""
    entry = {
        "packet_id": "create-plan-q0001",
        "answered_at": "2026-08-02T16:00:00+09:00",
        "source": "user",
        "answer_mode": "select_or_freeform",
        "selected_option_ids": ["assume"],
        "freeform": "x",
        "normalized_answer": "x",
    }
    entry.update(over)
    return entry


def phase_state_with(answers):
    document = copy.deepcopy(json.loads(BASE_FIXTURE.read_text(encoding="utf-8")))
    document["answers"] = answers
    return document


def child_environment():
    env = dict(os.environ)
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    return env


class ValidatorCommandLine(unittest.TestCase):
    def setUp(self):
        self.assertTrue(VALIDATOR.is_file(), "the validator under test does not exist")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def validate(self, kind, data):
        input_path = self.tmp / "input.json"
        input_path.write_text(json.dumps(data), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", str(VALIDATOR), "--kind", kind,
             "--worker", "implementation-planner", "--input", str(input_path)],
            capture_output=True, text=True, env=child_environment(),
            stdin=subprocess.DEVNULL,
        )

    def error_codes(self, completed):
        return {e["code"] for e in json.loads(completed.stdout)["errors"]}

    def error_messages(self, completed):
        return [e["message"] for e in json.loads(completed.stdout)["errors"]]


class TestAC6PhaseStateAnswers(ValidatorCommandLine):
    """AC-6: the phase-state answers path (TS-17)."""

    def test_an_answer_without_question_id_is_accepted_with_the_key_as_its_question_id(self):
        completed = self.validate(
            "phase-state", phase_state_with({QUESTION_ID: stored_answer()}))
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_an_answer_with_a_null_packet_id_is_accepted(self):
        completed = self.validate(
            "phase-state",
            phase_state_with({QUESTION_ID: stored_answer(question_id=QUESTION_ID, packet_id=None)}))
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_an_answer_without_question_id_and_with_a_null_packet_id_is_accepted(self):
        completed = self.validate(
            "phase-state", phase_state_with({QUESTION_ID: stored_answer(packet_id=None)}))
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_an_answer_that_still_carries_its_question_id_stays_accepted(self):
        completed = self.validate(
            "phase-state",
            phase_state_with({QUESTION_ID: stored_answer(question_id=QUESTION_ID)}))
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_an_answer_without_question_id_is_still_checked_for_its_other_fields(self):
        completed = self.validate(
            "phase-state",
            phase_state_with({QUESTION_ID: stored_answer(answer_mode="not-a-real-mode")}))
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("answer_mode", self.error_codes(completed))
        self.assertNotIn("question_id", self.error_codes(completed))
        self.assertTrue(
            all(m.startswith(f"answers[{QUESTION_ID}]: ") for m in self.error_messages(completed)),
            self.error_messages(completed))

    def test_a_null_packet_id_does_not_excuse_other_faults(self):
        completed = self.validate(
            "phase-state",
            phase_state_with({QUESTION_ID: stored_answer(packet_id=None, source="not-a-source")}))
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("source", self.error_codes(completed))
        self.assertNotIn("packet_id", self.error_codes(completed))


class TestAC6AnswersKindKeepsItsRequirements(ValidatorCommandLine):
    """AC-6: --kind answers is unchanged."""

    def full_answer(self, **over):
        return stored_answer(question_id=QUESTION_ID, **over)

    def test_a_complete_answer_is_accepted(self):
        completed = self.validate("answers", [self.full_answer()])
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_an_answer_without_packet_id_is_rejected(self):
        answer = self.full_answer()
        del answer["packet_id"]
        completed = self.validate("answers", [answer])
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("packet_id", self.error_codes(completed))

    def test_an_answer_with_a_null_packet_id_is_rejected(self):
        completed = self.validate("answers", [self.full_answer(packet_id=None)])
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("packet_id", self.error_codes(completed))

    def test_an_answer_without_question_id_is_rejected(self):
        completed = self.validate("answers", [stored_answer()])
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("question_id", self.error_codes(completed))

    def test_a_question_id_keyed_map_is_judged_the_same_way(self):
        completed = self.validate("answers", {QUESTION_ID: stored_answer()})
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("question_id", self.error_codes(completed))


if __name__ == "__main__":
    unittest.main()
