"""The design step renders the mockups and dispatches the designer once more to
review the images. The designer itself still has no shell tool.
"""

import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "em-workflow"


def _between(relative, start, end):
    text = (PLUGIN / relative).read_text(encoding="utf-8")
    begin = text.index(start)
    return " ".join(text[begin : text.index(end, begin)].split())


class VisualReviewDocs(unittest.TestCase):
    def assert_phrases(self, section, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)

    def test_develop_step(self):
        self.assert_phrases(
            _between("skills/develop/SKILL.md", "#### モックの見直し", "### verify フェーズ"),
            (
                "scripts/render-mockups.py",
                "1 回だけ",
                "`skipped` が null でない",
                "`design_inputs.rendered_mockups`",
                "`replace_own`",
                "`allowed_write_roots` は空",
                "コミットしない",
            ),
        )

    def test_step_completion_waits_for_the_review(self):
        self.assertIn(
            "「モックの見直し」を済ませてから",
            _between("skills/develop/SKILL.md", "### design ステップ分岐", "#### モックの見直し"),
        )

    def test_designer_process(self):
        self.assert_phrases(
            _between("agents/designer.md", "### D5: Visual review", "## Output"),
            (
                "`design_inputs.rendered_mockups` is not empty",
                "D1 to D4 are skipped",
                "Read every image",
                "Write nothing when nothing needs fixing",
                "Open item",
            ),
        )

    def test_contract(self):
        self.assert_phrases(
            _between(
                "references/contracts/designer-contract.md",
                "## Visual review dispatch",
                "## Token yaml/html linkage",
            ),
            (
                "at most one",
                "`replace_own`",
                "`allowed_write_roots` is empty",
                "not listed in `targets`",
            ),
        )
        self.assertIn(
            "`rendered_mockups`",
            _between(
                "references/contracts/designer-contract.md",
                "## `digest_inputs`",
                "## `completed` payload",
            ),
        )


if __name__ == "__main__":
    unittest.main()
