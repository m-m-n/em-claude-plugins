"""Structural checks for behavior inference in requirements-analyst.

Each check slices the section a rule belongs to and compares
whitespace-normalized text, so a removed or emptied section fails.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1] / "em-workflow"
AGENT_PATH = PLUGIN_ROOT / "agents" / "requirements-analyst.md"
CONTRACT_PATH = PLUGIN_ROOT / "references" / "contracts" / "analyst-contract.md"

SUB_FIELDS = ("person", "behavior", "trouble", "function")
HANDOVER_FIELDS = ("behavior_record", "unadopted_candidates")
GATE_IDS = {
    "create-spec.requirement-clarification",
    "create-spec.design-step",
}


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return " ".join(text.split())


def _section(text, start_heading, end_heading):
    """The normalized body between two heading lines; never empty."""
    start = text.index(start_heading + "\n") + len(start_heading)
    end = text.index("\n" + end_heading, start)
    body = _normalize(text[start:end])
    if not body:
        raise AssertionError(f"section {start_heading!r} is empty")
    return body


def _full_mode_section():
    return _section(
        _read(AGENT_PATH),
        "### `analysis_mode: full`",
        "### `analysis_mode: design_system_detection`",
    )


class _Assertions(unittest.TestCase):
    def assert_states(self, section, *phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)


class TestBehaviorInference(_Assertions):
    """AC-1 and AC-2."""

    def setUp(self):
        self.full = _full_mode_section()

    def test_ac1_people_time_order_and_origin(self):
        self.assert_states(
            self.full,
            "including those who do not operate the screen directly",
            "from before use to after use",
            '"behavior → trouble → function"',
            "keeps the person, behavior and trouble it came from",
            "needed to satisfy the request, which are adopted",
            "the rest, which are candidates",
        )

    def test_ac2_screen_definition(self):
        self.assert_states(
            self.full,
            "adds or changes a screen the user operates or views "
            "(Web, mobile or desktop GUI)",
            "command-line output only has no screen",
        )

    def test_ac2_no_screen_means_no_inference(self):
        self.assert_states(
            self.full,
            "For a feature without a screen, perform no inference",
            "no candidate and no candidate question",
            "`behavior_record` and `unadopted_candidates` are both empty lists",
        )

    def test_ac2_inferred_even_when_design_step_is_skipped(self):
        self.assert_states(
            self.full,
            "regardless of `analysis_scope`",
            "even when the design step is recommended as `skipped`",
        )


class TestScopeChoice(_Assertions):
    """AC-3 and AC-4."""

    def setUp(self):
        self.full = _full_mode_section()

    def test_ac3_candidate_questions_in_interactive_run(self):
        self.assert_states(
            self.full,
            "Interactive run with one or more candidates",
            "`create-spec.requirement-clarification` gate",
            "shows the functions needed to satisfy the request as already "
            "adopted",
            "carries the behavior and trouble it came from",
            '"add none of these" option',
            "at most 3 candidates",
            "the remaining candidates go to further questions",
            "Interactive run without a candidate: no candidate question",
        )

    def test_ac4_unattended_adoption(self):
        self.assert_states(
            self.full,
            "Unattended run (the envelope's `mode` is `batch`)",
            "only the functions needed to satisfy the request are adopted",
            "the rest are returned in `unadopted_candidates`",
            "the choice is not turned into a question",
        )

    def test_ac4_silent_assumption_prohibition_stays(self):
        self.assert_states(self.full, "never a silently-adopted assumption")


class TestContractHandoverFields(_Assertions):
    """AC-5."""

    def setUp(self):
        text = _read(CONTRACT_PATH)
        self.snapshot = _section(
            text,
            "## `analysis_snapshot` (returned with `status: needs_user_input`)",
            "## ",
        )
        self.completed = _section(
            text, "## `completed` payload (`analysis_mode: full`)", "## "
        )
        self.detection = _section(
            text,
            "## `analysis_mode: design_system_detection` "
            "(lightweight, backfill-only)",
            "## ",
        )

    def test_ac5_snapshot_names_both_fields_with_sub_fields(self):
        sub_fields = ", ".join(f"`{name}`" for name in SUB_FIELDS)
        self.assert_states(
            self.snapshot,
            f"`behavior_record` — list of {sub_fields}",
            "`unadopted_candidates` — list with the same four sub-fields",
        )

    def test_ac5_completed_names_both_fields_under_resolved_requirements(self):
        start = self.completed.index("- `resolved_requirements`:")
        end = self.completed.index("- `project_detection`")
        self.assert_states(
            self.completed[start:end],
            "`behavior_record`",
            "`unadopted_candidates`",
            "same shape as in `analysis_snapshot`",
        )

    def test_ac5_detection_section_names_neither_field(self):
        for field in HANDOVER_FIELDS:
            with self.subTest(field=field):
                self.assertNotIn(field, self.detection)


class TestBoundaryAndPins(_Assertions):
    """AC-6."""

    def test_ac6_presentation_boundary_with_exception(self):
        self.assert_states(
            _full_mode_section(),
            "what the user can do on the screen, the information needed, and "
            "the states needed (empty, error, loading, boundary)",
            "Do not write presentation, such as tables or cards",
            "when the request specifies a presentation, write only that "
            "specification",
        )

    def test_ac6_tools_line_is_unchanged(self):
        frontmatter = _read(AGENT_PATH).split("---\n")[1]
        self.assertIn("tools: Read, Glob, Grep", frontmatter.splitlines())

    def test_ac6_gate_ids_are_exactly_the_existing_two(self):
        for path in (AGENT_PATH, CONTRACT_PATH):
            with self.subTest(path=path.name):
                found = set(re.findall(r"create-spec\.[a-z0-9-]+", _read(path)))
                self.assertEqual(found, GATE_IDS)


if __name__ == "__main__":
    unittest.main()
