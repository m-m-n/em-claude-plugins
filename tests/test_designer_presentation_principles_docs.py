"""em-workflow/agents/designer.md decides the presentation by four principles
rooted in the behavior record (D1b), records the intent in Decisions (D4) and
checks the rendered mockups against the same principles (D5).

These are static tests of the rule text.
"""

import re
import unittest
from pathlib import Path

DESIGNER_PATH = (
    Path(__file__).resolve().parent.parent / "em-workflow" / "agents" / "designer.md"
)

D1 = "### D1: Decision inventory"
D1B = "### D1b: Presentation principles"
D2 = "### D2: tokens.yaml"
D4 = "### D4: DESIGN.md"
D5 = "### D5: Visual review"
OUTPUT = "## Output"
RULES = "## Design Artifact Rules"
PROCESS = "## Process"

# One distinctive phrase per principle.
PRINCIPLES = (
    "Build expression specific to the subject from the user's troubles, "
    "not from decoration",
    "Place an unfamiliar operation as a continuation of a familiar one",
    "Limit the accent color to one meaning",
    "If the color scheme would also work for a different subject, choose again",
)


def _normalize(text):
    return re.sub(r"\s+", " ", text)


def _raw_between(start, end):
    text = DESIGNER_PATH.read_text(encoding="utf-8")
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def _between(start, end):
    return _normalize(_raw_between(start, end))


class _Section(unittest.TestCase):
    def assert_phrases(self, section, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)


class PrinciplesStep(_Section):
    def test_step_sits_between_d1_and_d2(self):
        text = DESIGNER_PATH.read_text(encoding="utf-8")
        self.assertLess(text.index(D1 + "\n"), text.index(D1B + "\n"))
        self.assertLess(text.index(D1B + "\n"), text.index(D2))

    def test_states_the_four_principles(self):
        self.assert_phrases(_between(D1B, D2), PRINCIPLES)

    def test_applied_before_presentation_and_tokens(self):
        self.assert_phrases(
            _between(D1B, D2),
            ("before any presentation is decided and before tokens are drafted",),
        )

    def test_input_is_the_behavior_record(self):
        self.assert_phrases(
            _between(D1B, D2),
            (
                "behavior record in SPEC.md or REQUIREMENTS.md",
                "Candidates not adopted get no design decision",
            ),
        )

    def test_existing_design_system_is_followed(self):
        self.assert_phrases(
            _between(D1B, D2),
            (
                "existing design system",
                "follow it",
                "color scheme is the system's",
                "principle 4 does not start a new choice of colors",
            ),
        )

    def test_continues_without_a_behavior_record(self):
        self.assert_phrases(
            _between(D1B, D2),
            (
                "no behavior record",
                "do not stop",
                "user profile and the UI requirements",
                "record those grounds in DESIGN.md",
            ),
        )


class IntentRecord(_Section):
    def test_d4_records_the_intent_in_decisions(self):
        self.assert_phrases(
            _between(D4, D5),
            (
                "intent of the presentation decided by the D1b principles",
                "in Decisions",
                "which trouble it comes from",
                "meaning given to the accent color",
                "implementation-planner can write the intent into a task plan "
                "without looking at the mockup",
            ),
        )

    def test_design_md_structure_stays(self):
        headings = re.findall(r"^## .+$", _raw_between(D4, "Write every artifact"), re.M)
        self.assertEqual(headings, ["## Decisions", "## Rationale", "## Open items"])

    def test_implementers_still_never_read_mockups(self):
        self.assertIn(
            "implementers never read them",
            _between(RULES, PROCESS),
        )


class PrincipleCheck(_Section):
    def test_d5_checks_against_the_principles(self):
        self.assert_phrases(
            _between(D5, OUTPUT),
            (
                "against the four principles in D1b",
                "decisions of D1 to D4 are not made again",
            ),
        )

    def test_d5_does_not_repeat_the_principles(self):
        section = _between(D5, OUTPUT)
        for principle in PRINCIPLES:
            with self.subTest(principle=principle):
                self.assertNotIn(principle, section)

    def test_d5_keeps_its_existing_rules(self):
        self.assert_phrases(
            _between(D5, OUTPUT),
            (
                "`design_inputs.rendered_mockups` is not empty",
                "D1 to D4 are skipped",
                "Read every image",
                "Fix what you find in the mockup itself",
                "A problem that needs a token change becomes an Open item",
                "Write nothing when nothing needs fixing",
            ),
        )


class UnchangedParts(_Section):
    def test_tools_line(self):
        self.assertIn(
            "\ntools: Read, Write, Glob, Grep\n",
            DESIGNER_PATH.read_text(encoding="utf-8"),
        )

    def test_returns_no_packet_and_no_patch(self):
        self.assertIn(
            "This agent returns neither a `question_packet` nor a `workflow_patch`",
            _between(OUTPUT, "## Boundaries"),
        )

    def test_write_policy_scope(self):
        section = _normalize(
            DESIGNER_PATH.read_text(encoding="utf-8").split("## Boundaries")[1]
        )
        self.assert_phrases(
            section,
            (
                "exactly three fixed paths are governed by `write_policy.targets` "
                "— DESIGN.md, `design-system/tokens.yaml`, and "
                "`design-system/tokens.html`",
            ),
        )

    def test_artifact_rules_do_not_hold_the_principles(self):
        section = _between(RULES, PROCESS)
        for principle in PRINCIPLES:
            with self.subTest(principle=principle):
                self.assertNotIn(principle, section)


if __name__ == "__main__":
    unittest.main()
