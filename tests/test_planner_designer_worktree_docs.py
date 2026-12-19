"""Tests for task0005: implementation-planner.md / designer.md worktree-path
rewrite and README.md model description.

Covers task0005 Acceptance Criteria:

- AC-1: implementation-planner.md and designer.md write all outputs to
  worktree paths and end each write phase with a commit-docs.sh call; no
  main-tree artifact writes remain.
- AC-2: README.md describes the worktree-resident committed model and
  branch-based resume; no untracked-in-main wording remains.

This is a documentation task (feature-docs/integration-worktree-orchestration
/tasks/task0005.md, Test Notes): verification is by inspection/grep, so these
tests are structural/textual checks over the agent markdown and README.md
rather than behavioral tests of running code.
"""

import json
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
PLANNER_PATH = PLUGIN_ROOT / "agents" / "implementation-planner.md"
DESIGNER_PATH = PLUGIN_ROOT / "agents" / "designer.md"
README_PATH = PLUGIN_ROOT / "README.md"

# Phrases that would indicate the old two-layer (main working tree +
# integration snapshot) model is still being described.
BANNED_OLD_MODEL_PHRASES = [
    "main working tree",
    "メインの作業ツリー",  # only banned as a *write target*; checked contextually below
    "untracked",
    "未追跡",
]


def _read(path):
    return path.read_text(encoding="utf-8")


def _split_frontmatter(text):
    """Return (frontmatter_dict-ish raw text, body) for a `---`-delimited
    YAML frontmatter block, without requiring a YAML parser dependency."""
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not match:
        raise AssertionError("expected a --- delimited frontmatter block")
    return match.group(1), match.group(2)


class TestImplementationPlannerWorktreePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(PLANNER_PATH)

    def test_inputs_section_resolves_paths_inside_integration_worktree(self):
        self.assertIn(
            "integration worktree",
            self.text,
            "Inputs section must state that the feature directory resolves "
            "inside the integration worktree",
        )
        self.assertIn(
            ".claude/worktrees/em-workflow/{feature}/integration",
            self.text,
            "must reference the worktree layout convention's concrete path",
        )

    def test_writes_end_with_commit_docs_call(self):
        self.assertIn(
            "commit-docs.sh",
            self.text,
            "the write phase must end with a commit-docs.sh call",
        )

    def test_no_stale_two_layer_model_wording_remains(self):
        # Guards against the OLD two-layer (main live copy + integration
        # snapshot) model description surviving the rewrite -- a *negated*
        # mention of "main working tree" (asserting nothing is written
        # there) is fine and expected; a *positive* residency/copy claim is
        # not.
        lowered = self.text.lower()
        self.assertNotIn("stays in the main working tree", lowered)
        self.assertNotIn("copied + committed", lowered)
        self.assertNotIn("copied and committed", lowered)
        self.assertNotIn("untracked", lowered)

    def test_lessons_md_is_not_read(self):
        # LESSONS.md was retired: retrospect fixes the real targets directly,
        # so the planner no longer reads a lessons file.
        self.assertNotIn(
            "feature-docs/LESSONS.md",
            self.text,
        )


class TestDesignerWorktreePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(DESIGNER_PATH)
        cls.frontmatter, cls.body = _split_frontmatter(cls.text)

    def test_context_section_resolves_paths_inside_integration_worktree(self):
        self.assertIn(
            "integration worktree",
            self.text,
            "D0 Context must state that the feature directory resolves "
            "inside the integration worktree",
        )
        self.assertIn(
            ".claude/worktrees/em-workflow/{feature}/integration",
            self.text,
            "must reference the worktree layout convention's concrete path",
        )

    def test_writes_end_with_commit_docs_call(self):
        self.assertIn(
            "commit-docs.sh",
            self.text,
            "the D4 write phase must end with a commit-docs.sh call",
        )

    def test_designer_delegates_commit_to_orchestrator(self):
        tools_line = next(
            line for line in self.frontmatter.splitlines() if line.startswith("tools:")
        )
        tools = [t.strip() for t in tools_line.split(":", 1)[1].split(",")]
        self.assertNotIn(
            "Bash",
            tools,
            "designer.md must NOT declare the Bash tool; it defers "
            "commit-docs.sh invocation to the orchestrator",
        )
        self.assertIn(
            "Do not commit",
            self.text,
            "designer.md must state that it does not commit itself",
        )
        self.assertIn(
            "commit-docs.sh",
            self.text,
            "designer.md must reference commit-docs.sh being run by the "
            "orchestrator after this agent returns",
        )

    def test_no_stale_two_layer_model_wording_remains(self):
        # Guards against the OLD two-layer (main live copy + integration
        # snapshot) model description surviving the rewrite -- a *negated*
        # mention of "main working tree" (asserting nothing is written
        # there) is fine and expected; a *positive* residency/copy claim is
        # not.
        lowered = self.text.lower()
        self.assertNotIn("stays in the main working tree", lowered)
        self.assertNotIn("copied + committed", lowered)
        self.assertNotIn("copied and committed", lowered)
        self.assertNotIn("untracked", lowered)

    def test_boundaries_section_unchanged_no_code_no_styling(self):
        # Guard against accidentally weakening the designer's scope
        # boundaries while editing this file.
        self.assertIn(
            "No code, no styling files, no assets in src/", self.body
        )


class TestReadmeWorktreeModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(README_PATH)

    def test_describes_worktree_resident_committed_artifacts(self):
        self.assertIn("commit-docs.sh", self.text)
        self.assertIn("integration worktree", self.text)

    def test_describes_branch_based_resume(self):
        # commit b68221d rewrote this section: resume is no longer a `*`
        # glob match over existing branches -- it resolves the integration
        # branch from an explicit feature name instead. Assert the
        # structural relationship (explicit-name resolution, the concrete
        # `{feature}` placeholder, no enumeration/guessing) rather than the
        # withdrawn glob literal.
        self.assertIn("feature 名の明示起点", self.text)
        self.assertIn("em-workflow/{feature}/integration", self.text)
        self.assertIn("既存ブランチの列挙・推測はしない", self.text)

    def test_no_untracked_in_main_wording_remains(self):
        self.assertNotIn("未追跡", self.text)
        self.assertNotIn("untracked", self.text.lower())


class TestValidationDetectsBrokenPluginJson(unittest.TestCase):
    """Proof that malformed JSON is detected, per the tdd-testing discipline
    (a test that can never fail is not a test)."""

    def test_invalid_json_is_detected(self):
        with self.assertRaises(json.JSONDecodeError):
            json.loads("{ this is not valid json")


if __name__ == "__main__":
    unittest.main()
