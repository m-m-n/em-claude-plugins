"""Document-content tests for task0001 (mockup-screen-visual-check): the
planner writes the comparison of a mockup and its screen as an automated item
of VERIFICATION.md, and as a human check with a reason when the screen cannot
be captured.

Covers task0001 Acceptance Criteria
(feature-docs/mockup-screen-visual-check/tasks/task0001.md):

- AC-1: the planner agent's bullet.
- AC-2: the rule section of the plan-writing skill, capture conditions.
- AC-3: the VERIFICATION.md template.
- AC-4: the human check for a screen that cannot be captured.
- AC-5: the invariant list, the README line, and no Markdown file of the
  plugin keeping the old rule.
- AC-6: this module imports the standard library only.

Every check is paired with a copy of a text on which it fails.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
PLANNER_PATH = PLUGIN_ROOT / "agents" / "implementation-planner.md"
SKILL_PATH = PLUGIN_ROOT / "skills" / "plan-writing" / "SKILL.md"
PHASE_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
README_PATH = PLUGIN_ROOT / "README.md"

BULLET_START = "- When the design step is `completed`,"
RULES_HEADING = "## Mockup Comparison Rules"
TEMPLATE_HEADING = "## VERIFICATION.md Template (feature-wide)"
CHECKLIST_HEADING = "## Pre-Save Self-Verification Checklist (MANDATORY)"
COMPARISON_HEADING = "## Mockup Comparison"
E2E_HEADING = "## E2E Testing"
MANUAL_HEADING = "## Manual Testing (E2E Not Possible)"
NOT_IMPLEMENTED_MARKER = (
    "The following are named as planning invariants but are **not implemented"
)
CANONICAL_MARKER = "**Canonical validator invocation**"
README_LINE_MARKER = "├─ verify "

OLD_BULLET = """\
- When the design step is `completed`, include a mockup visual-comparison
  item (モックとの目視照合) in VERIFICATION.md's manual-verification
  section, listing the mockup files to compare against.
"""
OLD_INVARIANT = """\
- When `design` is `completed`, VERIFICATION.md includes a manual visual
  comparison step.
"""
OLD_README_LINE = (
    "    ├─ verify        VERIFICATION.md に基づく統合検証"
    "（ビルド / テスト / E2E）"
)
OLD_TEMPLATE = """\
## Test Verification
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-N | {scenario} | {outcome} | Unit/Integration |

## E2E Testing
- [ ] {automatable scenario}

## Manual Testing (E2E Not Possible)
- [ ] {human-judgment scenario}
"""

OLD_RULE_RE = re.compile(
    r"manual visual comparison|visual-comparison item|目視照合"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _flat(text):
    return " ".join(text.split())


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _require_all(text, needles):
    flat = _flat(text)
    for needle in needles:
        _require(needle in flat, "missing: %r" % needle)


def _section(text, heading):
    """From the `heading` line to the next `## ` line, both found outside
    fenced code blocks."""
    lines = []
    inside = False
    fenced = False
    for line in text.splitlines():
        if not fenced and line.startswith("## "):
            if inside:
                break
            inside = line == heading
        if line.startswith("```"):
            fenced = not fenced
        if inside:
            lines.append(line)
    _require(bool(lines), "no section %r" % heading)
    return "\n".join(lines) + "\n"


def _template_block(skill_text):
    section = _section(skill_text, TEMPLATE_HEADING)
    start = section.index("```markdown\n") + len("```markdown\n")
    return section[start : section.index("\n```", start)] + "\n"


def _bullet(text, start):
    """The top-level bullet that starts with `start`, with its continuation
    lines."""
    lines = text.splitlines()
    found = [i for i, line in enumerate(lines) if line.startswith(start)]
    _require(len(found) == 1, "%d bullets start with %r" % (len(found), start))
    bullet = [lines[found[0]]]
    for line in lines[found[0] + 1 :]:
        if not line.startswith("  "):
            break
        bullet.append(line)
    return "\n".join(bullet) + "\n"


def check_planner_bullet(bullet):
    _require_all(
        bullet,
        (
            "for each screen that has a mockup whether it can be captured",
            "`skills/plan-writing/SKILL.md`",
            '"Mockup Comparison Rules"',
            "automated item of VERIFICATION.md",
            "`Visual comparison`",
            "give the image output to a task",
            "a physical device, a real login or a real external service",
            "cannot be captured",
            "human check",
            "with its reason",
        ),
    )
    _require(OLD_RULE_RE.search(_flat(bullet)) is None, "old rule kept")


def check_capture_rules(rules):
    _require_all(
        rules,
        (
            "a command of `project.components` runs a test that writes a PNG "
            "image of the screen",
            "For Web, the test runs in a browser",
            "For Android, it is a connected device test",
            "`em-workflow/scripts/run-connected-e2e.py`",
            "on the emulator it starts",
            "A test that this plan adds to such a command counts",
            "When no test writes the image yet, the plan gives the image "
            "output to a task, in its `files` and acceptance criteria",
            "a local build and test data only",
            "A screen that needs a physical device, a real login or a real "
            "external service cannot be captured",
        ),
    )


def check_item_rules(rules):
    _require_all(
        rules,
        (
            "relative to the root of the integration worktree",
            "ignored by git",
            "writes the image on every run",
            "test type `Visual comparison`",
            "one entry with the same ID in the section `## Mockup Comparison`",
            "a requirement of SPEC.md or a decision in DESIGN.md",
            "A difference without such a source is not listed",
        ),
    )


def check_template(template):
    _require(
        "| TS-N | {scenario} | {outcome} | Unit/Integration/Visual comparison |"
        in template,
        "no `Visual comparison` test type",
    )
    lines = template.splitlines()
    _require(COMPARISON_HEADING in lines, "no comparison section")
    start = lines.index(COMPARISON_HEADING)
    _require(E2E_HEADING in lines, "no E2E section")
    following = [l for l in lines[start + 1 :] if l.startswith("## ")]
    _require(
        following[:1] == [E2E_HEADING],
        "the comparison section is not directly before the E2E section",
    )
    body = "\n".join(lines[start : lines.index(E2E_HEADING)])
    _require_all(
        body,
        (
            "omit this section when there is no comparison item",
            "### TS-N",
            "Mockup: {mockup file}",
            "{screen image path}",
            "{state it shows}",
            "{component}",
            "{command field}",
            "Allowed differences",
            "{requirement of SPEC.md or decision in DESIGN.md}",
            "none",
        ),
    )


def check_template_manual_line(template):
    manual = _section(template, MANUAL_HEADING)
    _require(
        any(
            line.startswith("- [ ] ")
            and "{mockup file}" in line
            and "{reason" in line
            for line in manual.splitlines()
        ),
        "no human check line with a mockup file and a reason",
    )


def check_human_check_rule(rules):
    _require_all(
        rules,
        (
            "A screen that cannot be captured is one checklist line in the "
            "section `## Manual Testing (E2E Not Possible)`",
            "with the mockup file and the reason",
            "also starts with the TS-n ID of the item",
        ),
    )


def check_checklist(checklist):
    item = _bullet(checklist, "- [ ] Each screen with a mockup")
    _require_all(item, ("comparison item", "human check line with a reason"))


def check_invariant(block):
    _require_all(
        block,
        (
            "each screen that has a mockup",
            "comparison item",
            "human check line with its reason",
        ),
    )
    _require(OLD_RULE_RE.search(_flat(block)) is None, "old rule kept")


def check_readme_line(line):
    _require_all(line, ("モックと画面の照合", "人の確認", "理由"))


def check_no_old_rule(texts):
    kept = [name for name, text in texts if OLD_RULE_RE.search(_flat(text))]
    _require(not kept, "old rule kept in %r" % kept)


def _readme_line(readme):
    lines = [l for l in readme.splitlines() if README_LINE_MARKER in l]
    _require(len(lines) == 1, "%d verify lines" % len(lines))
    return lines[0]


class TestAC1PlannerBullet(unittest.TestCase):
    def test_bullet_states_the_decision_for_each_screen(self):
        check_planner_bullet(_bullet(_read(PLANNER_PATH), BULLET_START))

    def test_check_fails_on_the_old_bullet(self):
        with self.assertRaises(AssertionError):
            check_planner_bullet(OLD_BULLET)


class TestAC2CaptureRules(unittest.TestCase):
    def rules(self):
        return _section(_read(SKILL_PATH), RULES_HEADING)

    def test_rules_state_when_a_screen_can_be_captured(self):
        check_capture_rules(self.rules())

    def test_rules_state_the_content_of_a_comparison_item(self):
        check_item_rules(self.rules())

    def test_check_fails_without_the_exclusion(self):
        forged = _flat(self.rules()).replace("a real login", "a login")
        with self.assertRaises(AssertionError):
            check_capture_rules(forged)

    def test_check_fails_without_the_source_rule(self):
        forged = _flat(self.rules()).replace("is not listed", "is listed")
        with self.assertRaises(AssertionError):
            check_item_rules(forged)


class TestAC3Template(unittest.TestCase):
    def test_template_holds_the_comparison_item(self):
        check_template(_template_block(_read(SKILL_PATH)))

    def test_check_fails_on_the_old_template(self):
        with self.assertRaises(AssertionError):
            check_template(OLD_TEMPLATE)


class TestAC4HumanCheck(unittest.TestCase):
    def test_template_manual_section_shows_mockup_and_reason(self):
        check_template_manual_line(_template_block(_read(SKILL_PATH)))

    def test_rules_require_mockup_and_reason(self):
        check_human_check_rule(_section(_read(SKILL_PATH), RULES_HEADING))

    def test_checklist_covers_each_screen(self):
        check_checklist(_section(_read(SKILL_PATH), CHECKLIST_HEADING))

    def test_checks_fail_on_the_old_texts(self):
        with self.assertRaises(AssertionError):
            check_template_manual_line(OLD_TEMPLATE)
        with self.assertRaises(AssertionError):
            check_human_check_rule(OLD_BULLET)
        with self.assertRaises(AssertionError):
            check_checklist("- [ ] THREAT-MODEL.md is written.\n")


class TestAC5AgreeingDocuments(unittest.TestCase):
    def test_invariant_list_states_the_new_rule(self):
        phase = _read(PHASE_PATH)
        start = phase.index(NOT_IMPLEMENTED_MARKER)
        check_invariant(phase[start : phase.index(CANONICAL_MARKER, start)])

    def test_readme_line_states_the_new_rule(self):
        check_readme_line(_readme_line(_read(README_PATH)))

    def test_no_markdown_file_of_the_plugin_keeps_the_old_rule(self):
        paths = sorted(PLUGIN_ROOT.rglob("*.md"))
        self.assertIn(PLANNER_PATH, paths)
        check_no_old_rule(
            [(p.relative_to(REPO_ROOT).as_posix(), _read(p)) for p in paths]
        )

    def test_checks_fail_on_the_old_texts(self):
        with self.assertRaises(AssertionError):
            check_invariant(OLD_INVARIANT)
        with self.assertRaises(AssertionError):
            check_readme_line(OLD_README_LINE)
        for text in (OLD_BULLET, OLD_INVARIANT):
            with self.assertRaises(AssertionError):
                check_no_old_rule([("old.md", text)])


def _non_stdlib_imports(source):
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    return names - set(sys.stdlib_module_names)


class TestAC6StandardLibraryOnly(unittest.TestCase):
    def test_module_imports_the_standard_library_only(self):
        self.assertEqual(_non_stdlib_imports(_read(Path(__file__))), set())

    def test_check_detects_a_third_party_import(self):
        self.assertEqual(_non_stdlib_imports("import yaml\n"), {"yaml"})


if __name__ == "__main__":
    unittest.main()
