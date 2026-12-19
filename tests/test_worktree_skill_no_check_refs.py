"""Doc-contract tests for task0002 (merged-task-branch-cleanup): the rule
that the implementer creates no branch or other ref to check something.

`em-workflow/skills/worktree-task-workflow/SKILL.md` tells the implementer,
in its "Worktree boundaries" section, never to create a branch or any other
ref to check something and to check directly with `git rev-parse` or
`git merge-base --is-ancestor`. This module pins that bullet and detects its
removal or a variant that names only one of the two commands.

Scope: assertions touch only this task's own document. The section is located
by its heading (from the heading up to the next "## " heading, headings inside
fenced code ignored), never by line numbers, and the text is
whitespace-normalized so that line wrapping does not matter.

Covers this task's Acceptance Criteria
(feature-docs/merged-task-branch-cleanup/tasks/task0002.md):

- AC-1 (FR9): the section has exactly one bullet that forbids creating a
  branch or ref for checking and names both commands; the bullet sits after
  the bullet that forbids entering other tasks' worktrees; the other bullets
  of the section stay as they were at base_commit.
- AC-2 (FR10, TS-6): the matcher `rule_bullets` finds the rule on the live
  file, finds nothing in the verbatim base_commit excerpt of the section, and
  rejects synthetic bullets that name only one of the two commands.
- AC-3 (NFR4, TM-4): SKILL.md contains no absolute path under a home
  directory and no Notion URL; both detectors are proven on synthetic text.
- AC-4 (NFR1): this module imports only the standard library, writes no
  files and is collected by `python3 -m unittest discover -s tests`.

Follows the established convention: standard library only, repository root
computed from this module's own path, whitespace-normalized matching.
"""

import ast
import fnmatch
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "worktree-task-workflow" / "SKILL.md"

SECTION_NAME = "Worktree boundaries"

PROHIBITION = "Never create a branch or any other ref to check something."
COMMAND_REV_PARSE = "`git rev-parse`"
COMMAND_IS_ANCESTOR = "`git merge-base --is-ancestor`"

# The boundary bullet that the rule bullet follows (anchor for AC-1 placement).
ENTER_WORKTREES_BULLET = (
    "- Never enter other tasks' worktrees. Never check out another branch in "
    "yours. Never detach HEAD."
)

# The "Worktree boundaries" section of SKILL.md exactly as it stood at
# base_commit (f35f5adcf), copied from
# `git show f35f5adcf:em-workflow/skills/worktree-task-workflow/SKILL.md`
# (heading line up to, not including, the next "## " heading). It holds no
# rule bullet; it is the negative proof for the matcher and the reference for
# "the other bullets stay as they were".
BASE_SECTION_EXCERPT = """## Worktree boundaries

- Work ONLY inside `worktree_path`. The only outside paths you may touch:
  - Read: `task_plan_path`, `implementation_md_path` (main worktree docs).
  - Execute: `merge_script`.
- **Never modify `feature-docs/**`** — in your worktree OR the main tree.
  `workflow.yaml` is orchestrator-owned; editing it inside a task branch
  manufactures merge conflicts. Your reporting channel is your final JSON,
  not the state file.
- Never enter other tasks' worktrees. Never check out another branch in
  yours. Never detach HEAD.
- Stay within the task plan's file scope. A file outside `expected_files`
  that genuinely must change: make the minimal change and record it under
  `deviations` in your report. `tests_yaml_path` is exempt — it is part of
  every task's output, never a deviation.

"""

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_BULLET_START = re.compile(r"^\s*[-*]\s")

# AC-3 detectors. The Notion hosts are the ones listed in
# em-workflow/references/doc-redaction.md; a home path is `/home/<name>` or
# `/Users/<name>` that does not continue a longer relative path.
NOTION_URL = re.compile(
    r"(?<![A-Za-z0-9-])(?:https?://)?(?:[A-Za-z0-9-]+\.)*notion\.(?:so|site|com)"
    r"(?![A-Za-z0-9-])",
    re.IGNORECASE,
)
HOME_PATH = re.compile(r"(?<![\w.~/-])/(?:home|Users)/[\w.-]+")


def _read_skill():
    return SKILL_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse whitespace runs (including line-wrap newlines) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def section_text(text, name):
    """The section whose heading text is `name`: from the line after its
    heading up to (not including) the next heading of the same or a higher
    level, or end of file. Headings inside fenced code blocks are ignored.
    Raises AssertionError when the heading is absent."""
    lines = text.splitlines()
    in_fence = False
    start = None
    level = None
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(line)
        if not match:
            continue
        depth = len(match.group(1))
        if start is None:
            if match.group(2) == name:
                start = i + 1
                level = depth
            continue
        if depth <= level:
            return "\n".join(lines[start:i])
    if start is None:
        raise AssertionError("heading not found: " + name)
    return "\n".join(lines[start:])


def bullets(text):
    """Every bullet of `text` (top level or nested) as one whitespace-
    normalized string, wrapped continuation lines joined to their bullet.
    A blank line or the start of the next bullet ends a bullet."""
    out = []
    current = []

    def flush():
        if current:
            out.append(_normalize_ws(" ".join(current)))
            current.clear()

    for line in text.splitlines():
        if not line.strip():
            flush()
        elif _BULLET_START.match(line):
            flush()
            current.append(line)
        elif current:
            current.append(line)
    flush()
    return out


def is_rule_bullet(bullet):
    """The FR9 rule: one bullet that forbids creating a branch or any other
    ref to check something and names both direct-check commands."""
    return (
        PROHIBITION in bullet
        and COMMAND_REV_PARSE in bullet
        and COMMAND_IS_ANCESTOR in bullet
    )


def rule_bullets(text):
    """The bullets of `text` that satisfy `is_rule_bullet`."""
    return [b for b in bullets(text) if is_rule_bullet(b)]


def live_section():
    return section_text(_read_skill(), SECTION_NAME)


def find_notion_urls(text):
    return NOTION_URL.findall(text)


def find_home_paths(text):
    return HOME_PATH.findall(text)


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            imported.add((node.module or "").split(".")[0])
    return imported


class TestSectionLocation(unittest.TestCase):
    """The section is located and scoped by heading."""

    def test_section_text_ends_at_next_heading_of_same_or_higher_level(self):
        text = "## A\n\nbody a\n\n### A sub\n\nsub\n\n## B\n\nbody b\n"
        a = section_text(text, "A")
        self.assertIn("body a", a)
        self.assertIn("sub", a)
        self.assertNotIn("body b", a)

    def test_section_text_ignores_headings_inside_fenced_code(self):
        text = "## A\n\nbefore\n\n```\n## not a heading\n```\n\nafter\n\n## B\n\nb\n"
        a = section_text(text, "A")
        self.assertIn("before", a)
        self.assertIn("after", a)
        self.assertNotIn("## B", a)

    def test_section_text_raises_for_missing_heading(self):
        with self.assertRaises(AssertionError):
            section_text("## A\n\nx\n", "Missing")

    def test_live_section_is_not_vacuous_and_stops_before_the_next_section(self):
        section = _normalize_ws(live_section())
        self.assertIn("Work ONLY inside `worktree_path`", section)
        self.assertIn("Stay within the task plan's file scope", section)
        self.assertNotIn("Commit granularity", section)

    def test_bullets_joins_wrapped_lines_and_splits_nested_bullets(self):
        text = "- a b\n  c\n  - nested\n- d\n\nnot a bullet\n"
        self.assertEqual(bullets(text), ["- a b c", "- nested", "- d"])


class TestAC1RuleBullet(unittest.TestCase):
    """AC-1 (FR9)."""

    def test_ac1_section_has_exactly_one_rule_bullet(self):
        found = rule_bullets(live_section())
        self.assertEqual(len(found), 1, bullets(live_section()))

    def test_ac1_rule_bullet_names_both_commands_in_the_same_bullet(self):
        (bullet,) = rule_bullets(live_section())
        self.assertIn(COMMAND_REV_PARSE, bullet)
        self.assertIn(COMMAND_IS_ANCESTOR, bullet)

    def test_ac1_rule_bullet_follows_the_enter_other_worktrees_bullet(self):
        found = bullets(live_section())
        rule_positions = [i for i, b in enumerate(found) if is_rule_bullet(b)]
        self.assertEqual(len(rule_positions), 1, found)
        position = rule_positions[0]
        self.assertGreater(position, 0)
        self.assertEqual(found[position - 1], ENTER_WORKTREES_BULLET)

    def test_ac1_rule_bullet_is_two_sentences_naming_only_those_two_commands(self):
        (bullet,) = rule_bullets(live_section())
        body = bullet[len("- "):]
        sentences = [s for s in re.split(r"(?<=\.)\s+", body) if s]
        self.assertEqual(len(sentences), 2, sentences)
        self.assertEqual(sentences[0], PROHIBITION)
        self.assertEqual(
            re.findall(r"`[^`]*`", bullet), [COMMAND_REV_PARSE, COMMAND_IS_ANCESTOR]
        )

    def test_ac1_other_bullets_of_the_section_stay_as_at_base_commit(self):
        base = bullets(section_text(BASE_SECTION_EXCERPT, SECTION_NAME))
        live = [b for b in bullets(live_section()) if not is_rule_bullet(b)]
        self.assertEqual(live, base)


class TestAC2MatcherNegativeProofs(unittest.TestCase):
    """AC-2 (FR10, TS-6): the matcher is not vacuous, and it fails on the
    base_commit excerpt and on synthetic one-command bullets."""

    WELL_FORMED = (
        "- Never create a branch or any other ref to check something. Check\n"
        "  directly with `git rev-parse` or `git merge-base --is-ancestor`.\n"
    )

    def test_base_excerpt_is_a_non_empty_section_without_a_rule_bullet(self):
        section = section_text(BASE_SECTION_EXCERPT, SECTION_NAME)
        self.assertIn("Never enter other tasks' worktrees", _normalize_ws(section))
        self.assertGreaterEqual(len(bullets(section)), 6)
        self.assertEqual(rule_bullets(section), [])

    def test_matcher_accepts_a_well_formed_rule_bullet(self):
        self.assertEqual(len(rule_bullets(self.WELL_FORMED)), 1)

    def test_matcher_rejects_a_bullet_naming_only_rev_parse(self):
        text = (
            "- Never create a branch or any other ref to check something. "
            "Check directly with `git rev-parse`.\n"
        )
        self.assertEqual(rule_bullets(text), [])

    def test_matcher_rejects_a_bullet_naming_only_is_ancestor(self):
        text = (
            "- Never create a branch or any other ref to check something. "
            "Check directly with `git merge-base --is-ancestor`.\n"
        )
        self.assertEqual(rule_bullets(text), [])

    def test_matcher_rejects_both_commands_without_the_prohibition(self):
        text = "- Check with `git rev-parse` or `git merge-base --is-ancestor`.\n"
        self.assertEqual(rule_bullets(text), [])

    def test_matcher_rejects_the_prohibition_without_the_commands(self):
        text = "- Never create a branch or any other ref to check something.\n"
        self.assertEqual(rule_bullets(text), [])

    def test_matcher_rejects_commands_split_over_two_bullets(self):
        text = (
            "- Never create a branch or any other ref to check something. "
            "Use `git rev-parse`.\n"
            "- Or use `git merge-base --is-ancestor`.\n"
        )
        self.assertEqual(rule_bullets(text), [])

    def test_matcher_counts_a_duplicated_rule_bullet_twice(self):
        self.assertEqual(len(rule_bullets(self.WELL_FORMED + self.WELL_FORMED)), 2)


class TestAC3Redaction(unittest.TestCase):
    """AC-3 (NFR4, TM-4)."""

    def test_ac3_skill_contains_no_absolute_home_path(self):
        self.assertEqual(find_home_paths(_read_skill()), [])

    def test_ac3_skill_contains_no_notion_url(self):
        self.assertEqual(find_notion_urls(_read_skill()), [])

    def test_ac3_home_path_detector_flags_each_home_form(self):
        for text in (
            "see /home/someone/project/file.md",
            "see `/Users/someone/project`",
            "(/home/someone)",
        ):
            with self.subTest(text=text):
                self.assertEqual(len(find_home_paths(text)), 1)

    def test_ac3_home_path_detector_ignores_relative_and_tilde_paths(self):
        for text in (
            "see em-workflow/skills/x/SKILL.md",
            "see ~/.claude/plugins",
            "see relative/home/user/file",
            "the home directory",
        ):
            with self.subTest(text=text):
                self.assertEqual(find_home_paths(text), [])

    def test_ac3_notion_detector_flags_each_listed_host(self):
        for text in (
            "https://www.notion.so/page-abc",
            "https://team.notion.site/page",
            "http://notion.com/x",
            "www.notion.so/page",
        ):
            with self.subTest(text=text):
                self.assertEqual(len(find_notion_urls(text)), 1)

    def test_ac3_notion_detector_ignores_other_text(self):
        for text in (
            "a notion of order",
            "https://example.com/notion",
            "https://annotion.so.example.org/x",
            "<notion-url>",
        ):
            with self.subTest(text=text):
                self.assertEqual(find_notion_urls(text), [])

    def test_ac3_a_text_with_both_forbidden_items_is_flagged_by_both(self):
        text = "log at /home/someone/x and page https://www.notion.so/abc"
        self.assertEqual(len(find_home_paths(text)), 1)
        self.assertEqual(len(find_notion_urls(text)), 1)


class TestAC4Mechanics(unittest.TestCase):
    """AC-4 (NFR1)."""

    def _source(self):
        return Path(__file__).read_text(encoding="utf-8")

    def test_this_module_imports_only_the_standard_library(self):
        imported = _imported_top_level_modules(self._source())
        self.assertTrue(imported)
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])

    def test_this_module_writes_no_files(self):
        tree = ast.parse(self._source())
        writers = {
            "write_text",
            "write_bytes",
            "mkdir",
            "makedirs",
            "touch",
            "unlink",
            "rmdir",
            "rename",
            "remove",
        }
        offenders = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr in writers:
                offenders.append(func.attr)
            if isinstance(func, ast.Name) and func.id == "open":
                offenders.append("open")
        self.assertEqual(offenders, [])
        self.assertEqual(
            sorted(
                _imported_top_level_modules(self._source())
                & {"subprocess", "tempfile", "shutil"}
            ),
            [],
        )

    def test_this_module_is_collected_by_unittest_discover_in_tests(self):
        path = Path(__file__).resolve()
        self.assertEqual(path.parent, REPO_ROOT / "tests")
        self.assertTrue(fnmatch.fnmatch(path.name, "test*.py"))


if __name__ == "__main__":
    unittest.main()
