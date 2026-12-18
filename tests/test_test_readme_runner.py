"""Document-contract test for the Unit Tests subsection of `test/README.md`.

Added by task0002 of resumable-test-run
(feature-docs/resumable-test-run/tasks/task0002.md). The README names
`python3 test/run-tests.py` as the repository's unit-test command and states,
in a few lines, the runner behavior of IMPLEMENTATION.md C1.

- AC-1 (TS-9; FR8): `TestUnitTestsCommandBlock` -- the subsection's code block
  holds `python3 test/run-tests.py` and no longer holds
  `python3 -m unittest discover -s tests`.
- AC-2 (TS-9; FR8): `TestUnitTestsExplanationOfUnitsAndRecord` -- the
  subsection names `run-tests-state.json` and `git rev-parse --git-dir`,
  states the 20-file threshold and the four units, that units run one at a
  time, and that the record is not committed and is deleted once every unit
  has passed.
- AC-3 (TS-9; FR8): `TestUnitTestsExplanationOfResume` -- the subsection
  states the resume condition, the split in two of an interrupted unit and
  the stop on an interrupted single-file unit.
- AC-4 (TS-9; FR8): `TestTestIdFormatStatementUnchanged` -- the Test ID format
  statement that names `python3 -m unittest discover -s tests` is still in the
  README. Its wording is pinned by `tests.test_tests_yaml_id_rules_docs` and
  the dependency note by `tests.test_reference_sweep`; both run unchanged.
- AC-5 (FR8): `TestOwnModule` -- this module imports the standard library only
  and is named and placed so `python3 -m unittest discover -s tests` collects
  it.

Every check on the Unit Tests subsection reads `test/README.md` as text,
limits itself to that subsection (from its heading to the next heading) and
is a whitespace-normalized substring check, so Markdown line-wrap placement
does not matter.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
README_PATH = REPO_ROOT / "test" / "README.md"

UNIT_TESTS_HEADING_TITLE = "Unit Tests"
RUNNER_COMMAND = "python3 test/run-tests.py"
PREVIOUS_COMMAND = "python3 -m unittest discover -s tests"

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def _missing(text, phrases):
    """The phrases that the whitespace-normalized `text` does not contain."""
    normalized = _normalize_ws(text)
    return [phrase for phrase in phrases if phrase not in normalized]


def _unit_tests_subsection(text):
    """The Unit Tests subsection: the heading line up to (excluding) the next
    heading line of any level. A `#` line inside a fenced code block is not a
    heading. Raises AssertionError when no such heading exists, so a renamed
    heading fails loudly instead of leaving later checks to run over an empty
    string."""
    lines = text.splitlines()
    start = None
    in_fence = False
    end = len(lines)
    for index, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match is None:
            continue
        if start is None:
            if match.group(2) == UNIT_TESTS_HEADING_TITLE:
                start = index
        else:
            end = index
            break
    if start is None:
        raise AssertionError(
            f"no heading line titled {UNIT_TESTS_HEADING_TITLE!r} in test/README.md"
        )
    return "\n".join(lines[start:end])


def _code_blocks(section_text):
    """The bodies of the fenced code blocks of `section_text`."""
    blocks = []
    current = None
    for line in section_text.splitlines():
        if FENCE_RE.match(line):
            if current is None:
                current = []
            else:
                blocks.append("\n".join(current))
                current = None
            continue
        if current is not None:
            current.append(line)
    return blocks


class _ReadmeCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme_text = _read(README_PATH)
        cls.section = _unit_tests_subsection(cls.readme_text)

    def assert_section_states(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(_missing(self.section, [phrase]), [])


class TestUnitTestsSubsectionExtraction(unittest.TestCase):
    """The scoping of every check below: the subsection ends at the next
    heading, and a `#` line inside a code block is not a heading."""

    SAMPLE = (
        "## Test Execution\n"
        "\n"
        "### Unit Tests\n"
        "```bash\n"
        "# a comment line in the code block\n"
        "python3 test/run-tests.py\n"
        "```\n"
        "Explanation line.\n"
        "\n"
        "## Test File Organization\n"
        "Other section.\n"
    )

    def test_subsection_runs_from_its_heading_to_the_next_heading(self):
        section = _unit_tests_subsection(self.SAMPLE)
        self.assertTrue(section.startswith("### Unit Tests"))
        self.assertIn("Explanation line.", section)
        self.assertNotIn("Other section.", section)

    def test_hash_line_inside_code_block_does_not_end_the_subsection(self):
        section = _unit_tests_subsection(self.SAMPLE)
        self.assertIn("# a comment line in the code block", section)
        self.assertIn("Explanation line.", section)

    def test_missing_heading_raises_instead_of_yielding_an_empty_section(self):
        with self.assertRaises(AssertionError):
            _unit_tests_subsection("## Test Execution\n\nNo such subsection.\n")

    def test_readme_subsection_does_not_reach_the_next_section(self):
        section = _unit_tests_subsection(_read(README_PATH))
        self.assertNotIn("Test File Organization", section)
        self.assertNotIn("Test ID format", section)


class TestUnitTestsCommandBlock(_ReadmeCase):
    """AC-1 (TS-9; FR8)."""

    def test_code_block_contains_the_runner_command(self):
        blocks = _code_blocks(self.section)
        self.assertEqual(len(blocks), 1)
        self.assertIn(RUNNER_COMMAND, blocks[0])

    def test_code_block_does_not_contain_the_previous_command(self):
        blocks = _code_blocks(self.section)
        self.assertEqual(len(blocks), 1)
        self.assertNotIn(PREVIOUS_COMMAND, blocks[0])

    def test_code_block_holds_the_single_runner_command(self):
        blocks = _code_blocks(self.section)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].strip(), RUNNER_COMMAND)


class TestUnitTestsExplanationOfUnitsAndRecord(_ReadmeCase):
    """AC-2 (TS-9; FR8)."""

    def test_names_the_record_file_and_the_git_dir_command(self):
        self.assert_section_states(
            ("run-tests-state.json", "git rev-parse --git-dir")
        )

    def test_states_the_twenty_file_threshold_and_the_four_units(self):
        self.assert_section_states(("more than 20 files", "four units"))

    def test_states_that_units_run_one_at_a_time(self):
        self.assert_section_states(("one at a time",))

    def test_states_that_the_record_is_not_committed_and_is_deleted(self):
        self.assert_section_states(
            ("never committed", "deleted once every unit has passed")
        )


class TestUnitTestsExplanationOfResume(_ReadmeCase):
    """AC-3 (TS-9; FR8)."""

    def test_states_the_resume_condition(self):
        self.assert_section_states(
            ("same HEAD", "no uncommitted change to tracked files")
        )

    def test_states_the_start_over_and_no_record_cases(self):
        self.assert_section_states(("starts over", "without a record"))

    def test_states_the_split_in_two_of_an_interrupted_unit(self):
        self.assert_section_states(("split in two", "first half"))

    def test_states_the_stop_on_an_interrupted_single_file_unit(self):
        self.assert_section_states(("single-file unit", "names the file"))

    def test_states_that_a_failing_unit_stops_the_run_without_being_split(self):
        self.assert_section_states(("stops the run without being split",))


class TestTestIdFormatStatementUnchanged(unittest.TestCase):
    """AC-4 (TS-9; FR8): the statement that an ID is judged as under the
    unittest discover command stays in the README."""

    STATEMENT = (
        "An ID is accepted when it is judged as under "
        f"`{PREVIOUS_COMMAND}` run from the repository root"
    )

    def test_test_id_format_statement_still_names_the_unittest_command(self):
        self.assertEqual(_missing(_read(README_PATH), [self.STATEMENT]), [])


class TestOwnModule(unittest.TestCase):
    """AC-5 (FR8): this module imports the standard library only and is
    collected by `python3 -m unittest discover -s tests`."""

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))

    def imported_top_level_modules(self):
        modules = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        return modules

    def test_only_standard_library_modules_are_imported(self):
        non_stdlib = sorted(
            m
            for m in self.imported_top_level_modules()
            if m not in sys.stdlib_module_names
        )
        self.assertEqual(non_stdlib, [])

    def test_module_is_placed_and_named_for_unittest_discovery(self):
        path = Path(__file__).resolve()
        self.assertEqual(path.parent, REPO_ROOT / "tests")
        self.assertRegex(path.name, r"^test.*\.py$")


if __name__ == "__main__":
    unittest.main()
