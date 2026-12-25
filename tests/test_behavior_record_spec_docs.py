"""Structural tests for the behavior record in the specification documents.

Covers spec-writer.md and the REQUIREMENTS.md / SPEC.md templates: where the
two handover fields are written, when they are omitted, and that neither
document holds presentation the request did not specify.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1] / "em-workflow"
SPEC_WRITER = PLUGIN_ROOT / "agents" / "spec-writer.md"
SPEC_TEMPLATE = PLUGIN_ROOT / "references" / "templates" / "spec-document.md"
REQUIREMENTS_TEMPLATE = (
    PLUGIN_ROOT / "references" / "templates" / "requirements-document.md"
)

RENDERING = "## Rendering REQUIREMENTS.md and SPEC.md"
BEHAVIOR_LABEL = "**Behavior record:**"
CANDIDATES_LABEL = "**Candidates not adopted:**"
BEHAVIOR_HEADING = "### 3.3 行動・困りごと・機能の対応"
CANDIDATES_HEADING = "### 3.4 採用しなかった候補機能"
EN_STATES = "(empty, error, loading, boundary)"


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def section(path, heading):
    """The text under `heading` up to the next heading of the same or a higher level.

    Sliced by heading lines, not by fences: the templates nest fences.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    level = len(heading) - len(heading.lstrip("#"))
    boundary = re.compile(r"#{1,%d} " % level)
    start = lines.index(heading) + 1
    body = []
    for line in lines[start:]:
        if boundary.match(line):
            break
        body.append(line)
    return "\n".join(body)


class TestSpecWriterRendering(unittest.TestCase):
    def setUp(self):
        self.text = normalize(section(SPEC_WRITER, RENDERING))

    def test_ac1_writes_both_fields_into_the_record_place_of_both_documents(self):
        self.assertIn(
            "Write `requirements_analysis`'s `behavior_record` and "
            "`unadopted_candidates` into the behavior record place of both "
            "REQUIREMENTS.md and SPEC.md",
            self.text,
        )
        self.assertIn("In the reduced tier only SPEC.md is written", self.text)

    def test_ac1_adds_nothing_of_its_own(self):
        self.assertIn(
            "Copy person, behavior, trouble and function from the fields in "
            "the order given",
            self.text,
        )
        self.assertIn(
            "Add no entry, no inference of your own and no link to a "
            "requirement ID",
            self.text,
        )

    def test_ac2_omits_both_blocks_when_both_lists_are_empty(self):
        self.assertIn(
            "When both lists are empty, write neither block in either document",
            self.text,
        )

    def test_ac2_says_none_when_only_the_candidate_list_is_empty(self):
        self.assertIn(
            "When only `unadopted_candidates` is empty, write in the "
            "candidates place that there is none",
            self.text,
        )

    def test_ac2_candidate_is_not_a_requirement(self):
        self.assertIn("a candidate gets no FR / NFR ID", self.text)
        self.assertIn("does not enter `payload.spec_index.requirements`", self.text)

    def test_ac5_states_the_presentation_boundary_for_both_documents(self):
        self.assertIn("Presentation boundary** (both documents)", self.text)
        self.assertIn("what the user can do on the screen", self.text)
        self.assertIn("the information needed", self.text)
        self.assertIn(EN_STATES, self.text)
        self.assertIn(
            "When the request specifies a presentation, write only that "
            "specification",
            self.text,
        )


class TestSpecTemplate(unittest.TestCase):
    def setUp(self):
        self.stories = section(SPEC_TEMPLATE, "## User Stories")
        self.text = normalize(self.stories)

    def test_ac3_blocks_sit_before_the_first_user_story(self):
        lines = self.stories.splitlines()
        first_story = next(i for i, l in enumerate(lines) if l.startswith("### US1"))
        self.assertLess(lines.index(BEHAVIOR_LABEL), lines.index(CANDIDATES_LABEL))
        self.assertLess(lines.index(CANDIDATES_LABEL), first_story)

    def test_ac3_each_block_has_the_four_items(self):
        header = "| Person | Behavior | Trouble | Function |"
        behavior, _, candidates = self.stories.partition(CANDIDATES_LABEL)
        self.assertIn(BEHAVIOR_LABEL, behavior)
        self.assertIn(header, behavior)
        self.assertIn(header, candidates.partition("### US1")[0])
        self.assertIn("One row per adopted function", self.text)

    def test_ac3_omission_for_a_feature_without_a_screen(self):
        self.assertIn("Omit both blocks", self.text)
        self.assertIn("for a feature without a screen", self.text)

    def test_ac3_candidates_are_not_requirements(self):
        candidates = normalize(self.stories.partition(CANDIDATES_LABEL)[2])
        self.assertIn("These candidates are not requirements.", candidates)
        self.assertIn("write `None.`", candidates)

    def test_ac3_heading_lines_of_the_section_are_unchanged(self):
        headings = [l for l in self.stories.splitlines() if l.startswith("#")]
        self.assertEqual(
            headings,
            ["### US1: {User Story Title}", "### US2: {User Story Title}"],
        )

    def test_ac5_functional_requirements_state_the_presentation_boundary(self):
        text = normalize(section(SPEC_TEMPLATE, "### Functional Requirements"))
        self.assertIn("what the user can do on the screen", text)
        self.assertIn("the information needed", text)
        self.assertIn(EN_STATES, text)
        self.assertIn("only when the request specifies it", text)


class TestRequirementsTemplate(unittest.TestCase):
    ITEMS = "| 人 | 行動 | 困りごと | 機能 |"

    def test_ac4_two_subsections_follow_the_use_case_details(self):
        lines = section(REQUIREMENTS_TEMPLATE, "## 3. ユースケース").splitlines()
        details = lines.index("### 3.2 ユースケース詳細")
        self.assertLess(details, lines.index(BEHAVIOR_HEADING))
        self.assertLess(
            lines.index(BEHAVIOR_HEADING), lines.index(CANDIDATES_HEADING)
        )

    def test_ac4_each_subsection_has_the_four_items(self):
        for heading in (BEHAVIOR_HEADING, CANDIDATES_HEADING):
            with self.subTest(heading=heading):
                self.assertIn(self.ITEMS, section(REQUIREMENTS_TEMPLATE, heading))

    def test_ac4_omission_for_a_feature_without_a_screen(self):
        text = normalize(section(REQUIREMENTS_TEMPLATE, BEHAVIOR_HEADING))
        self.assertIn("画面のないフィーチャー", text)
        self.assertIn("3.3 と 3.4 を見出しごと省略する", text)

    def test_ac4_candidates_are_not_requirements(self):
        text = normalize(section(REQUIREMENTS_TEMPLATE, CANDIDATES_HEADING))
        self.assertIn("ここに挙げる候補機能は要件ではない。", text)
        self.assertIn("「なし」と書く", text)

    def test_ac4_top_level_headings_are_unchanged(self):
        lines = REQUIREMENTS_TEMPLATE.read_text(encoding="utf-8").splitlines()
        numbered = [l for l in lines if re.match(r"## \d+\. ", l)]
        self.assertEqual(
            [l.split(" ")[1] for l in numbered],
            [f"{n}." for n in range(1, 16)],
        )

    def test_ac5_screen_design_field(self):
        text = normalize(section(REQUIREMENTS_TEMPLATE, "### 6.1 画面設計要件"))
        self.assertIn("利用者ができること", text)
        self.assertIn("必要な情報", text)
        self.assertIn("必要な状態（空・エラー・読み込み中・境界）", text)
        self.assertIn("依頼で指定されている場合に限り", text)

    def test_ac5_responsive_field(self):
        text = normalize(section(REQUIREMENTS_TEMPLATE, "### 6.3 レスポンシブ対応"))
        self.assertIn("対応する端末と画面サイズ", text)
        self.assertIn("依頼で指定されている場合に限り", text)


if __name__ == "__main__":
    unittest.main()
