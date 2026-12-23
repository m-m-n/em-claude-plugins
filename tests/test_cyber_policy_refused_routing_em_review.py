"""Tests for task0005 (security-review-cyber-policy-refusal): em-review's
Phase R2b routes a `cyber_policy_refused` skip to the next chain entry, and
the em-review README lists it in the group that advances to the next entry.

Covers the task0005 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0005.md):

- AC-1 (FR5): the Phase R2b retryable-reasons table of
  em-review/references/review-phase.md has four data rows. The last is
  literal L2 byte-exact; the header, the separator and the three existing rows
  are the pre-existing lines. Table lines are compared exactly.
  (retire-muse-spark task0002, FR6: the row `contributor_consent_missing` was
  removed, the wording of the other three rows no longer names Vertex,
  LiteLLM or the proxy, and `rate_limited` advances to the next entry of a
  different harness; the test names that records list keep the old counts in
  their names.)
- AC-2 (FR5): review-phase.md with the L2 line removed equals its base-commit
  content byte for byte (sha256 of the reconstructed text against the digest
  of the base-commit file).
- AC-3 (FR6): the README hop paragraph contains
  "`cyber_policy_refused` は次のエントリへ、", `cyber_policy_refused` does
  not occur in the part of the paragraph from "`rate_limited`" on, and the
  README with that group removed equals its base-commit content byte for byte.
  (retire-muse-spark task0008, FR7, FR9: `cyber_policy_refused` is now the
  only member of the next-entry group, and `rate_limited` /
  `budget_exhausted` / `harness_unavailable` are the different-harness
  group.)
- AC-5 (TS-8): the matchers pass on the real files and reject each forged
  text built below (table without L2, L2 advancing to a different harness, L2
  moved above an existing row, an existing row altered, README paragraph
  without the new value, README paragraph with the new value moved into the
  different-harness group).
- AC-6 (TS-10): this module imports only standard-library modules.

Standard library only. The Phase R2b section is sliced from its heading to
the next phase heading; the README paragraph from its first words to the next
blank line.
"""

import ast
import hashlib
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-review" / "references" / "review-phase.md"
README_PATH = REPO_ROOT / "em-review" / "README.md"

# sha256 of the two documents at the task's base commit. Pins of pre-change
# content: the real file with only the task's insertion removed must hash to
# these digests.
# Refreshed by task0002 of retire-muse-spark (FR3, FR4, FR6, FR7): the
# review-phase digest below is the digest of the document without the L2
# line, taken after Phase R0, Phase R2, Phase R2b, Phase R3 and the Phase R5
# example stated the claude fable entry and no longer named litellm or the
# contributor tier, and the table lost the rows only those harnesses could
# return. The construction (the document without the L2 line) is unchanged.
# Refreshed when the agy harness was added.
BASE_REVIEW_PHASE_SHA256 = (
    "d2ea763d05ee036cc45aea648673fadfa0c99062a0425013bd5a9c045c99705e"
)
# Refreshed when the agy harness was added.
# Refreshed when codex became the second entry of every chain.
# Refreshed by task0008 of retire-muse-spark (FR2, FR7, FR9): the README
# digest below is the digest of the README without the next-entry group, taken
# after the README described the four chain entry kinds, the SPEC.md FR2
# chain table with a chain for comprehensive, the walk rule and the
# requirements without vertex-review and LiteLLM.
# Refreshed when the claude fable entry left the security, architecture and
# comprehensive chains.
BASE_README_SHA256 = (
    "58edd92e7af8b04728bf2005e5b41de6e65a3d20e63b86ec6b9aaf52191d5b72"
)

R2B_HEADING = "## Phase R2b: Cross-model fallback (chain walk)"
PHASE_HEADING_PREFIX = "## Phase "

# The routing table, line by line, exactly as the document carries it.
TABLE_HEADER = "| `skip_reason` | What it means | Advance to |"
TABLE_SEPARATOR = "|---|---|---|"
OLD_ROWS = (
    "| `rate_limited` | upstream congestion (agy or Codex rate limit) "
    "| the next entry of a **different** harness |",
    "| `budget_exhausted` | the harness's own budget is spent "
    "| the next entry of a **different** harness |",
    "| `harness_unavailable` | the harness could not be reached at all "
    "(wrapper missing, CLI unavailable) | the next entry of a "
    "**different** harness |",
)
# L2 (IMPLEMENTATION.md C4).
NEW_ROW = (
    "| `cyber_policy_refused` | Codex refused the review under OpenAI's "
    "cyber_policy | the next entry in the chain |"
)
EXPECTED_TABLE_LINES = (TABLE_HEADER, TABLE_SEPARATOR, *OLD_ROWS, NEW_ROW)

README_PARAGRAPH_START = "R2b はスキップ理由が retryable なときだけチェーンを進める"
# Refreshed by task0008 of retire-muse-spark (FR7, FR9): the next-entry group
# holds `cyber_policy_refused` alone; the group of the three other retryable
# values starts at `rate_limited`.
NEXT_ENTRY_GROUP = "`cyber_policy_refused` は次のエントリへ、"
DIFFERENT_HARNESS_ANCHOR = "`rate_limited`"
NEW_README_INSERTION = NEXT_ENTRY_GROUP


def _read_bytes(path):
    return path.read_bytes()


def _read_text(path):
    return path.read_text(encoding="utf-8")


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _r2b_section(text):
    """The Phase R2b section: its heading to the next phase heading (or the
    end of the text)."""
    start = text.find(R2B_HEADING)
    if start == -1:
        return ""
    body_start = start + len(R2B_HEADING)
    following = text.find("\n" + PHASE_HEADING_PREFIX, body_start)
    return text[start:] if following == -1 else text[start : following + 1]


def _table_line_indices(section):
    lines = section.splitlines()
    return lines, [i for i, line in enumerate(lines) if line.startswith("|")]


def _readme_paragraph(text):
    """The README hop paragraph: from its first words to the next blank line
    (or the end of the text)."""
    start = text.find(README_PARAGRAPH_START)
    if start == -1:
        return ""
    end = text.find("\n\n", start)
    return text[start:] if end == -1 else text[start:end]


def table_matches(section):
    """AC-1: the section holds one contiguous table whose lines are exactly
    the header, the separator, the three existing rows and L2 as the last row."""
    lines, indices = _table_line_indices(section)
    if not indices:
        return False
    if indices != list(range(indices[0], indices[0] + len(indices))):
        return False
    return tuple(lines[i] for i in indices) == EXPECTED_TABLE_LINES


def review_phase_base_matches(text):
    """AC-2: the document with the L2 line removed equals the base-commit
    document byte for byte. The L2 line must occur exactly once."""
    line = NEW_ROW + "\n"
    if text.count(line) != 1:
        return False
    reconstructed = text.replace(line, "", 1)
    return _sha256(reconstructed.encode("utf-8")) == BASE_REVIEW_PHASE_SHA256


def readme_paragraph_matches(paragraph):
    """AC-3: the paragraph carries the next-entry group with the new value
    and does not mention the new value from `budget_exhausted` on."""
    if NEXT_ENTRY_GROUP not in paragraph:
        return False
    anchor = paragraph.find(DIFFERENT_HARNESS_ANCHOR)
    if anchor == -1:
        return False
    if paragraph.find(NEXT_ENTRY_GROUP) > anchor:
        return False
    return "cyber_policy_refused" not in paragraph[anchor:]


def readme_base_matches(text):
    """AC-3: the README with the inserted ` / `cyber_policy_refused`` removed
    equals the base-commit README byte for byte. The insertion must occur
    exactly once."""
    if text.count(NEW_README_INSERTION) != 1:
        return False
    reconstructed = text.replace(NEW_README_INSERTION, "", 1)
    return _sha256(reconstructed.encode("utf-8")) == BASE_README_SHA256


def _forge(text, old, new):
    """Replace `old` with `new` once; the replacement must hit, so a forged
    text never silently equals the real one."""
    if old not in text:
        raise AssertionError(f"forge anchor not found: {old!r}")
    return text.replace(old, new, 1)


class RealDocumentCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = _read_text(REVIEW_PHASE_PATH)
        cls.section = _r2b_section(cls.document)
        cls.readme = _read_text(README_PATH)
        cls.paragraph = _readme_paragraph(cls.readme)


class TestAC1RoutingTable(RealDocumentCase):
    def test_r2b_section_is_found(self):
        self.assertTrue(self.section.startswith(R2B_HEADING))

    def test_table_has_exactly_five_data_rows(self):
        # The name is kept so the records that list it keep resolving; the
        # table has four data rows since retire-muse-spark task0002.
        _, indices = _table_line_indices(self.section)
        # header + separator + four data rows
        self.assertEqual(len(indices), 6)

    def test_header_separator_and_old_rows_are_byte_identical(self):
        lines, indices = _table_line_indices(self.section)
        rows = [lines[i] for i in indices]
        self.assertEqual(rows[0], TABLE_HEADER)
        self.assertEqual(rows[1], TABLE_SEPARATOR)
        self.assertEqual(tuple(rows[2:5]), OLD_ROWS)

    def test_last_row_is_literal_l2(self):
        lines, indices = _table_line_indices(self.section)
        self.assertEqual(lines[indices[-1]], NEW_ROW)

    def test_last_row_advances_to_the_next_entry_in_the_chain(self):
        lines, indices = _table_line_indices(self.section)
        cells = [c.strip() for c in lines[indices[-1]].strip().strip("|").split("|")]
        self.assertEqual(cells[0], "`cyber_policy_refused`")
        self.assertEqual(cells[2], "the next entry in the chain")

    def test_table_matcher_passes_on_real_text(self):
        self.assertTrue(table_matches(self.section))


class TestAC2ReviewPhaseBaseEquality(RealDocumentCase):
    def test_document_without_the_l2_line_equals_the_base_commit_bytes(self):
        self.assertTrue(review_phase_base_matches(self.document))

    def test_l2_line_occurs_exactly_once(self):
        self.assertEqual(self.document.count(NEW_ROW + "\n"), 1)

    def test_base_matcher_reads_the_bytes_of_the_real_file(self):
        reconstructed = _read_bytes(REVIEW_PHASE_PATH).replace(
            (NEW_ROW + "\n").encode("utf-8"), b"", 1
        )
        self.assertEqual(_sha256(reconstructed), BASE_REVIEW_PHASE_SHA256)


class TestAC3ReadmeParagraph(RealDocumentCase):
    def test_paragraph_is_found(self):
        self.assertTrue(self.paragraph.startswith(README_PARAGRAPH_START))

    def test_paragraph_contains_the_next_entry_group(self):
        self.assertIn(NEXT_ENTRY_GROUP, self.paragraph)

    def test_value_does_not_occur_from_budget_exhausted_on(self):
        anchor = self.paragraph.find(DIFFERENT_HARNESS_ANCHOR)
        self.assertNotEqual(anchor, -1)
        self.assertNotIn("cyber_policy_refused", self.paragraph[anchor:])

    def test_value_occurs_once_in_the_paragraph(self):
        self.assertEqual(self.paragraph.count("cyber_policy_refused"), 1)

    def test_paragraph_matcher_passes_on_real_text(self):
        self.assertTrue(readme_paragraph_matches(self.paragraph))

    def test_readme_without_the_insertion_equals_the_base_commit_bytes(self):
        self.assertTrue(readme_base_matches(self.readme))

    def test_base_matcher_reads_the_bytes_of_the_real_file(self):
        reconstructed = _read_bytes(README_PATH).replace(
            NEW_README_INSERTION.encode("utf-8"), b"", 1
        )
        self.assertEqual(_sha256(reconstructed), BASE_README_SHA256)


class TestAC5MatchersRejectForgedTexts(RealDocumentCase):
    # --- Phase R2b table ---------------------------------------------------

    def test_table_matcher_rejects_table_without_l2(self):
        forged = _forge(self.section, NEW_ROW + "\n", "")
        self.assertFalse(table_matches(forged))

    def test_table_matcher_rejects_l2_advancing_to_a_different_harness(self):
        forged_row = NEW_ROW.replace(
            "the next entry in the chain",
            "the next entry of a **different** harness",
        )
        self.assertNotEqual(forged_row, NEW_ROW)
        forged = _forge(self.section, NEW_ROW, forged_row)
        self.assertFalse(table_matches(forged))

    def test_table_matcher_rejects_l2_moved_above_an_existing_row(self):
        for old_row in OLD_ROWS:
            with self.subTest(above=old_row):
                forged = _forge(self.section, NEW_ROW + "\n", "")
                forged = _forge(forged, old_row + "\n", NEW_ROW + "\n" + old_row + "\n")
                self.assertNotEqual(forged, self.section)
                self.assertFalse(table_matches(forged))

    def test_table_matcher_rejects_an_altered_existing_row(self):
        for old_row in OLD_ROWS:
            with self.subTest(row=old_row):
                forged_row = old_row.replace("the next entry", "the first entry", 1)
                self.assertNotEqual(forged_row, old_row)
                forged = _forge(self.section, old_row, forged_row)
                self.assertFalse(table_matches(forged))

    def test_table_matcher_rejects_an_altered_header_or_separator(self):
        for original, altered in (
            (TABLE_HEADER, "| `skip_reason` | What it means | Advances to |"),
            (TABLE_SEPARATOR, "|---|---|----|"),
        ):
            with self.subTest(line=original):
                forged = _forge(self.section, original, altered)
                self.assertFalse(table_matches(forged))

    def test_table_matcher_rejects_an_extra_row_after_l2(self):
        extra = "| `unknown_reason` | something else | the next entry in the chain |"
        forged = _forge(self.section, NEW_ROW, NEW_ROW + "\n" + extra)
        self.assertFalse(table_matches(forged))

    def test_base_matcher_rejects_document_without_l2(self):
        forged = _forge(self.document, NEW_ROW + "\n", "")
        self.assertFalse(review_phase_base_matches(forged))

    def test_base_matcher_rejects_an_altered_existing_row(self):
        for old_row in OLD_ROWS:
            with self.subTest(row=old_row):
                forged_row = old_row.replace("the next entry", "the first entry", 1)
                forged = _forge(self.document, old_row, forged_row)
                self.assertFalse(review_phase_base_matches(forged))

    def test_base_matcher_rejects_a_second_l2_line(self):
        forged = _forge(self.document, NEW_ROW + "\n", NEW_ROW + "\n" + NEW_ROW + "\n")
        self.assertFalse(review_phase_base_matches(forged))

    def test_base_matcher_rejects_an_added_note_paragraph(self):
        forged = _forge(
            self.document,
            NEW_ROW + "\n",
            NEW_ROW + "\n\nA note nobody asked for.\n",
        )
        self.assertFalse(review_phase_base_matches(forged))

    # --- README hop paragraph ----------------------------------------------

    def test_paragraph_matcher_rejects_paragraph_without_the_new_value(self):
        forged = _forge(self.paragraph, NEW_README_INSERTION, "")
        self.assertNotIn("cyber_policy_refused", forged)
        self.assertFalse(readme_paragraph_matches(forged))

    def test_paragraph_matcher_rejects_value_moved_into_the_different_harness_group(
        self,
    ):
        forged = _forge(self.paragraph, NEW_README_INSERTION, "")
        forged = _forge(
            forged,
            "`budget_exhausted` / `harness_unavailable`",
            "`budget_exhausted` / `harness_unavailable` / `cyber_policy_refused`",
        )
        self.assertIn("cyber_policy_refused", forged)
        self.assertFalse(readme_paragraph_matches(forged))

    def test_paragraph_matcher_rejects_value_in_both_groups(self):
        forged = _forge(
            self.paragraph,
            "`budget_exhausted` / `harness_unavailable`",
            "`budget_exhausted` / `harness_unavailable` / `cyber_policy_refused`",
        )
        self.assertIn(NEXT_ENTRY_GROUP, forged)
        self.assertFalse(readme_paragraph_matches(forged))

    def test_paragraph_matcher_rejects_value_before_rate_limited(self):
        forged = _forge(
            self.paragraph,
            NEXT_ENTRY_GROUP,
            "`cyber_policy_refused` / `rate_limited` は次のエントリへ、",
        )
        self.assertFalse(readme_paragraph_matches(forged))

    def test_paragraph_matcher_rejects_value_grouped_with_rate_limited(self):
        forged = _forge(
            self.paragraph,
            NEXT_ENTRY_GROUP + "`rate_limited` / ",
            "`rate_limited` / `cyber_policy_refused` は次のエントリへ、",
        )
        self.assertFalse(readme_paragraph_matches(forged))

    def test_readme_base_matcher_rejects_readme_without_the_insertion(self):
        forged = _forge(self.readme, NEW_README_INSERTION, "")
        self.assertFalse(readme_base_matches(forged))

    def test_readme_base_matcher_rejects_a_second_insertion(self):
        forged = _forge(
            self.readme,
            NEW_README_INSERTION,
            NEW_README_INSERTION + NEW_README_INSERTION,
        )
        self.assertFalse(readme_base_matches(forged))

    def test_readme_base_matcher_rejects_other_changed_text(self):
        forged = _forge(self.readme, "2 ホップで尽きる", "3 ホップで尽きる")
        self.assertIn(NEW_README_INSERTION, forged)
        self.assertFalse(readme_base_matches(forged))

    def test_forged_texts_are_well_formed_otherwise(self):
        # Non-vacuity: a forged text still carries the heading, the header
        # line, the old rows and the paragraph start, so a rejection is caused
        # by the forged part and not by a broken fixture.
        forged_section = _forge(self.section, NEW_ROW + "\n", "")
        self.assertTrue(forged_section.startswith(R2B_HEADING))
        self.assertIn(TABLE_HEADER, forged_section)
        for row in OLD_ROWS:
            self.assertIn(row, forged_section)
        self.assertNotEqual(forged_section, self.section)
        forged_paragraph = _forge(self.paragraph, NEW_README_INSERTION, "")
        self.assertTrue(forged_paragraph.startswith(README_PARAGRAPH_START))
        self.assertIn(DIFFERENT_HARNESS_ANCHOR, forged_paragraph)
        self.assertNotEqual(forged_paragraph, self.paragraph)

    def test_matchers_pass_on_real_text(self):
        self.assertTrue(table_matches(self.section))
        self.assertTrue(review_phase_base_matches(self.document))
        self.assertTrue(readme_paragraph_matches(self.paragraph))
        self.assertTrue(readme_base_matches(self.readme))


class TestAC6StandardLibraryOnly(unittest.TestCase):
    def test_module_imports_only_standard_library_modules(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        for name in sorted(imported):
            with self.subTest(module=name):
                self.assertIn(name, sys.stdlib_module_names)

    def test_import_scan_sees_the_imports_of_this_module(self):
        source = Path(__file__).read_text(encoding="utf-8")
        for name in ("ast", "hashlib", "sys", "unittest", "pathlib"):
            with self.subTest(module=name):
                self.assertRegex(source, rf"(?m)^(import|from) {name}\b")


if __name__ == "__main__":
    unittest.main()
