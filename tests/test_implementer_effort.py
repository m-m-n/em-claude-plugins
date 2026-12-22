"""The implementer agent's frontmatter pins its model and effort."""

import re
import unittest
from pathlib import Path

IMPLEMENTER_PATH = (
    Path(__file__).resolve().parent.parent / "em-workflow" / "agents" / "implementer.md"
)


class TestImplementerModelAndEffort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frontmatter = IMPLEMENTER_PATH.read_text(encoding="utf-8").split("---\n")[1]

    def _values(self, field):
        return re.findall(rf"^{field}: (.+)$", self.frontmatter, re.MULTILINE)

    def test_model_is_sonnet(self):
        self.assertEqual(self._values("model"), ["sonnet"])

    def test_effort_is_medium(self):
        self.assertEqual(self._values("effort"), ["medium"])


if __name__ == "__main__":
    unittest.main()
