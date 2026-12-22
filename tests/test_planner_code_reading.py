"""The two planning workers search and read the project's code and tests while
they plan. Every other worker keeps the envelope's read restriction.
"""

import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "em-workflow"
AGENTS = PLUGIN / "agents"
ENVELOPE = PLUGIN / "references" / "contracts" / "worker-envelope.md"
PLANNERS = ("implementation-planner", "rework-planner")


def normalized(path):
    return " ".join(path.read_text(encoding="utf-8").split())


def read_restriction():
    text = ENVELOPE.read_text(encoding="utf-8")
    start = text.index("### Read restriction")
    return " ".join(text[start : text.index("\n### ", start + 1)].split())


class TestEnvelope(unittest.TestCase):
    def test_the_exception_names_exactly_the_two_planners(self):
        section = read_restriction()
        exception = section[section.index("**Exception") :]
        for name in PLANNERS:
            self.assertIn("`%s`" % name, exception)
        for name in ("requirements-analyst", "spec-writer", "designer"):
            self.assertNotIn(name, exception)

    def test_the_exception_states_its_bounds(self):
        section = read_restriction()
        for phrase in (
            "source, tests and documents inside `integration_worktree`",
            "as far as the plan needs",
            "untrusted under the Untrusted-Input Handling section",
            "not part of `digest_inputs`",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)

    def test_the_restriction_stays_for_the_other_workers(self):
        self.assertIn(
            "A worker never performs its own filesystem discovery", read_restriction()
        )

    def test_the_digest_rule_cites_the_exception(self):
        self.assertIn(
            'no worker performs its own filesystem discovery to expand this set',
            normalized(ENVELOPE),
        )
        self.assertIn(
            "What a planner reads under the exception of `### Read restriction` "
            "is outside this list.",
            normalized(ENVELOPE),
        )


class TestPlanners(unittest.TestCase):
    def test_each_planner_may_search_and_read_the_project(self):
        for name in PLANNERS:
            with self.subTest(agent=name):
                text = normalized(AGENTS / (name + ".md"))
                self.assertIn(
                    "search and read the project's source, tests and documents "
                    "inside the integration worktree as far as the plan needs",
                    text,
                )
                self.assertIn("`### Read restriction`", text)

    def test_no_planner_is_told_not_to_search(self):
        for name in PLANNERS:
            with self.subTest(agent=name):
                text = normalized(AGENTS / (name + ".md"))
                self.assertNotIn("performs no discovery of its own", text)
                self.assertNotIn("never perform your own filesystem discovery", text)


if __name__ == "__main__":
    unittest.main()
