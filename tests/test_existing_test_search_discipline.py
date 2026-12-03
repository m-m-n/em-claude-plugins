"""Tests for task0001 (tests-yaml-existing-test-search):
em-workflow/skills/tdd-testing/SKILL.md gains a new section requiring
implementers to search for existing tests before an acceptance-test entry
in `*.tests.yaml` declares that no existing test covers a criterion, and
em-workflow/agents/implementer.md Step 4c references that section.

Covers task0001 Acceptance Criteria
(feature-docs/tests-yaml-existing-test-search/tasks/task0001.md):

- AC-1 (FR1): the new SKILL.md section states the two trigger forms
  (`tests: []` / `red_confirmed: false` citing absence) and that searching
  by repository-relative path and filename is mandatory, including for
  build/lint-verified criteria.
- AC-2 (FR2): the same section states the found-case recording rules (list
  under `tests:`, the three-part red_reason shape, red_confirmed reflects
  the observed fact) and the synthetic-fixture exclusion, and restates the
  not-found case.
- AC-3 (FR3, NFR4): implementer.md's Step 4c range references the SKILL.md
  section by skill name and heading string, and that heading exists as a
  real heading line in SKILL.md. (The "no `# Task assignment` heading"
  half of AC-3 is verified by
  tests/test_check_plugin_invariants.py::TestRepositoryLevelInvariant
  against the real repository, not here -- see this task's tests.yaml.)
- AC-4 (FR4, NFR1): this module itself -- discovered by `unittest
  discover`, standard-library-only imports, NFR1 naming.
- AC-5 (FR4): each matcher (M1-M5) has a negative case: a fake sample
  missing the element it checks fails, and a fake sample with every
  element present passes.

Judgement is confined to the text sliced out by heading (Test Notes: "判定
は切り出した範囲の中だけで行う"), never the surrounding document, and is
identifier-word based rather than exact-sentence based, tolerant of case
and line-break placement (Test Notes).

Tests for task0001 (tdd-red-reason-observed-branch): the found-case rule of
the same SKILL.md section chooses the red_reason form by the recorded
red_confirmed value, so one `*.tests.yaml` entry never records both an
observed red and "no red state occurred for this change".

Covers task0001 Acceptance Criteria
(feature-docs/tdd-red-reason-observed-branch/tasks/task0001.md):

- AC-3 (FR4): matcher M6 and its two halves -- (a) the three-part
  red_reason shape bound to `red_confirmed: false`, (b) the observed-failure
  rule bound to `red_confirmed: true` -- each judged inside one block
  (split_into_blocks), applied to the live section by the M6 real-file test
  (TestMatcherM6BranchedRedReason.test_real_skill_section_passes). It also
  carries AC-1 and AC-2 for the live found-case list.
- AC-4 (FR5): four self-contained fakes (branched full, unconditional,
  not-observed-only, observed-only) give the half-by-half and whole-matcher
  results; every negative fake carries the decoys that a check over the
  whole section, or over a whole list, would pass.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "tdd-testing" / "SKILL.md"
IMPLEMENTER_PATH = REPO_ROOT / "em-workflow" / "agents" / "implementer.md"

# The new SKILL.md section's heading text (module-wide single source, per
# Test Notes: "モジュール内の定数として1か所で持つ").
SECTION_TITLE = "Search existing tests before declaring none exist"

STEP_4C_START_HEADING = "#### 4c. Write the test record"
STEP_5_HEADING = "### Step 5: Commit"


def _read(path):
    return path.read_text(encoding="utf-8")


def _extract_section_to_next_heading(text, start_heading, heading_marker="## "):
    """Slice from `start_heading` to the next line starting with
    `heading_marker` (or end of text). Raises ValueError -- reported as a
    test error, never silently returning empty text -- if `start_heading`
    is not present."""
    start = text.index(start_heading)
    rest = text[start + len(start_heading):]
    m = re.search(r"^" + re.escape(heading_marker), rest, re.MULTILINE)
    end = start + len(start_heading) + (m.start() if m else len(rest))
    return text[start:end]


def _extract_section_between(text, start_heading, end_heading):
    """Slice from `start_heading` up to (not including) `end_heading`.
    Raises ValueError -- reported as a test error -- if either heading is
    missing."""
    start = text.index(start_heading)
    end = text.index(end_heading, start)
    return text[start:end]


def _normalize(text):
    """Case- and line-break-insensitive substring matching surface."""
    return re.sub(r"\s+", " ", text.lower())


def heading_exists_as_heading_line(doc_text, heading_title):
    """True iff `heading_title` appears as the text of an ATX heading line
    (any level) somewhere in `doc_text` -- not merely as running prose."""
    pattern = r"^#{1,6}\s*" + re.escape(heading_title) + r"\s*$"
    return bool(re.search(pattern, doc_text, re.MULTILINE))


# --- Matchers ---------------------------------------------------------
#
# Each takes the already-sliced section text and returns True iff every
# element it is responsible for is present. Identifier-word based, per
# Test Notes, not full-sentence matching.

def matches_m1_trigger_and_mandatory_search(section_text):
    """M1: E1 (both trigger forms: `tests: []` and `red_confirmed: false`
    citing an absence) + E2 (searching is mandatory)."""
    n = _normalize(section_text)
    return (
        "tests: []" in n
        and "red_confirmed: false" in n
        and "must" in n
        and "search" in n
    )


def matches_m2_search_keys(section_text):
    """M2: E3 -- both repository-relative path and filename (basename)."""
    n = _normalize(section_text)
    return "relative path" in n and "basename" in n


def matches_m3_found_case(section_text):
    """M3: E4 (list tests: as module/class), E5 (red_reason three-part
    shape: dedicated module out of scope / existing test detects / no red
    occurred), E6 (red_confirmed reflects the observed fact)."""
    n = _normalize(section_text)
    lists_tests = (
        "tests:" in n
        and ("module" in n or "class" in n)
        and "list" in n
    )
    red_reason_shape = (
        "out of scope" in n
        and "detect" in n
        and "no red state" in n
    )
    red_confirmed_observed = "red_confirmed" in n and "observ" in n
    return lists_tests and red_reason_shape and red_confirmed_observed


def matches_m4_synthetic_fixture_exclusion(section_text):
    """M4: E7 -- a hit against a synthetic/fixture copy is excluded."""
    n = _normalize(section_text)
    names_synthetic = "synthetic" in n or "fixture" in n
    excludes_it = (
        "does not count" in n
        or "discard" in n
        or "not count as coverage" in n
    )
    return names_synthetic and excludes_it


def matches_m5_reference(step4c_text, skill_text, section_title=SECTION_TITLE):
    """M5: implementer.md's Step 4c range names the tdd-testing skill and
    the section heading string, and that heading genuinely exists as a
    heading line in the referenced document."""
    n = _normalize(step4c_text)
    references_skill = "tdd-testing" in n
    references_heading = section_title.lower() in n
    heading_is_real = heading_exists_as_heading_line(skill_text, section_title)
    return references_skill and references_heading and heading_is_real


# --- Branch matcher M6 (tdd-red-reason-observed-branch task0001) --------
#
# The found-case rule chooses the red_reason form by the recorded
# red_confirmed value. Each condition is bound to its content only inside
# one block, so a literal elsewhere in the section (the trigger sentence,
# the red_confirmed decision item) cannot satisfy the binding.

_LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def split_into_blocks(section_text):
    """Split sliced section text into blocks: a paragraph that is not a
    list is one block; each list item together with its continuation lines
    is one block; a nested list item is a block of its own. A whole list is
    never returned as a single block."""
    blocks = []
    current = []

    def flush():
        if current:
            blocks.append("\n".join(current))
            current.clear()

    for line in section_text.splitlines():
        if not line.strip():
            flush()
        elif _LIST_MARKER.match(line):
            flush()
            current.append(line)
        else:
            current.append(line)
    flush()
    return blocks


def _is_list_item_block(block):
    return bool(_LIST_MARKER.match(block))


def matches_m6a_not_observed_shape(section_text):
    """M6 (a): some single block binds `red_confirmed: false` to the
    three-part red_reason shape (out of scope / detect / no red state)."""
    for block in split_into_blocks(section_text):
        n = _normalize(block)
        if (
            "red_confirmed: false" in n
            and "out of scope" in n
            and "detect" in n
            and "no red state" in n
        ):
            return True
    return False


def matches_m6b_observed_failure_rule(section_text):
    """M6 (b): some single block binds `red_confirmed: true` to a
    red_reason that states the observed failure, and states that the
    three-part shape is not used there."""
    for block in split_into_blocks(section_text):
        n = _normalize(block)
        says_shape_not_used = (
            re.search(r"\b(?:not|never)\b|n't", n) is not None
            and ("three-part" in n or "no red state" in n)
        )
        if (
            "red_confirmed: true" in n
            and "red_reason" in n
            and "observ" in n
            and "fail" in n
            and says_shape_not_used
        ):
            return True
    return False


def matches_m6_branched_red_reason(section_text):
    """M6: both halves hold."""
    return matches_m6a_not_observed_shape(
        section_text
    ) and matches_m6b_observed_failure_rule(section_text)


# --- Fake samples for negative proofs (AC-5) ---------------------------
#
# Self-contained: independent of the real documents' wording, so these
# stay meaningful even if the real prose is later rephrased.

FAKE_FULL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_SECTION_MISSING_M1 = """## Search existing tests before declaring none exist

Search by both the file's repository-relative path and its basename.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M2 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M3 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M4 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.
"""

FAKE_STEP4C_WITH_REFERENCE = (
    "#### 4c. Write the test record\n\n"
    "Follow the tdd-testing skill's "
    '"Search existing tests before declaring none exist" section before '
    "declaring an absence.\n"
)

FAKE_STEP4C_NO_REFERENCE = (
    "#### 4c. Write the test record\n\n"
    "Write the test record file as usual.\n"
)

FAKE_STEP4C_WRONG_HEADING = (
    "#### 4c. Write the test record\n\n"
    "Follow the tdd-testing skill's "
    '"A heading that does not exist anywhere" section before declaring an '
    "absence.\n"
)

FAKE_SKILL_WITH_HEADING = (
    "# tdd-testing\n\n"
    "## Search existing tests before declaring none exist\n\n"
    "Body.\n"
)

FAKE_SKILL_WITHOUT_HEADING = (
    "# tdd-testing\n\n"
    "## Some other section\n\n"
    "Body.\n"
)


# --- Fake sections for the M6 branch matcher (FR5) ----------------------
#
# Self-contained. Every negative fake carries the decoys that make a check
# over the whole section, or over a whole list, pass: `red_confirmed: false`
# in the trigger sentence and in another item of the same list as the
# red_reason item, and `red_confirmed: true` with "observed" and "fail"
# wording in the red_confirmed decision item.

FAKE_BRANCHED_FULL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- When you record `red_confirmed: false`, write `red_reason` in this
  three-part shape: a dedicated module is out of scope, the existing test
  detects the behavior, no red state occurred for this change.
- When you record `red_confirmed: true`, write `red_reason` as the
  failure you observed: which test failed and what failure it reported.
  The three-part shape above is not used there.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_UNCONDITIONAL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- Write `red_reason` in this shape: a dedicated module is out of scope,
  but the existing test detects the behavior; no red state occurred for
  this change.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_NOT_OBSERVED_ONLY_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- When you record `red_confirmed: false`, write `red_reason` in this
  three-part shape: a dedicated module is out of scope, the existing test
  detects the behavior, no red state occurred for this change.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_OBSERVED_ONLY_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- Write `red_reason` in this three-part shape: a dedicated module is out
  of scope, the existing test detects the behavior, no red state occurred
  for this change.
- When you record `red_confirmed: true`, write `red_reason` as the
  failure you observed: which test failed and what failure it reported.
  The three-part shape above is not used there.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""


class TestSectionExtractionHelper(unittest.TestCase):
    """The extraction helpers fail loudly -- never silently return empty
    text -- when a heading is missing (Design: '空のテキストで黙って通さ
    ない')."""

    def test_missing_start_heading_raises(self):
        with self.assertRaises(ValueError):
            _extract_section_to_next_heading("no headings here", "## Nope")

    def test_missing_end_heading_raises(self):
        with self.assertRaises(ValueError):
            _extract_section_between("### Start\nbody", "### Start", "### Missing")

    def test_extracts_up_to_next_level2_heading(self):
        text = "## A\nbody a\n## B\nbody b\n"
        section = _extract_section_to_next_heading(text, "## A")
        self.assertIn("body a", section)
        self.assertNotIn("body b", section)

    def test_extracts_to_end_of_text_when_no_further_heading(self):
        text = "## Only\nbody only\n"
        section = _extract_section_to_next_heading(text, "## Only")
        self.assertIn("body only", section)


class TestMatcherM1TriggerAndMandatorySearch(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m1_trigger_and_mandatory_search(FAKE_FULL_SECTION))

    def test_fake_section_missing_trigger_and_mandate_fails(self):
        self.assertFalse(
            matches_m1_trigger_and_mandatory_search(FAKE_SECTION_MISSING_M1)
        )

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        self.assertTrue(
            matches_m1_trigger_and_mandatory_search(section), section
        )


class TestMatcherM2SearchKeys(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m2_search_keys(FAKE_FULL_SECTION))

    def test_fake_section_missing_search_keys_fails(self):
        self.assertFalse(matches_m2_search_keys(FAKE_SECTION_MISSING_M2))

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        self.assertTrue(matches_m2_search_keys(section), section)


class TestMatcherM3FoundCase(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m3_found_case(FAKE_FULL_SECTION))

    def test_fake_section_missing_found_case_fails(self):
        self.assertFalse(matches_m3_found_case(FAKE_SECTION_MISSING_M3))

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        self.assertTrue(matches_m3_found_case(section), section)


class TestMatcherM4SyntheticFixtureExclusion(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m4_synthetic_fixture_exclusion(FAKE_FULL_SECTION))

    def test_fake_section_missing_exclusion_fails(self):
        self.assertFalse(
            matches_m4_synthetic_fixture_exclusion(FAKE_SECTION_MISSING_M4)
        )

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        self.assertTrue(matches_m4_synthetic_fixture_exclusion(section), section)


class TestMatcherM5Reference(unittest.TestCase):
    def test_fake_full_reference_and_real_heading_passes(self):
        self.assertTrue(
            matches_m5_reference(FAKE_STEP4C_WITH_REFERENCE, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_step4c_missing_reference_fails(self):
        self.assertFalse(
            matches_m5_reference(FAKE_STEP4C_NO_REFERENCE, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_step4c_references_a_heading_absent_from_skill_fails(self):
        self.assertFalse(
            matches_m5_reference(FAKE_STEP4C_WRONG_HEADING, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_reference_present_but_skill_lacks_the_heading_fails(self):
        self.assertFalse(
            matches_m5_reference(
                FAKE_STEP4C_WITH_REFERENCE, FAKE_SKILL_WITHOUT_HEADING
            )
        )

    def test_real_implementer_step4c_references_real_skill_section(self):
        implementer_text = _read(IMPLEMENTER_PATH)
        step4c = _extract_section_between(
            implementer_text, STEP_4C_START_HEADING, STEP_5_HEADING
        )
        skill_text = _read(SKILL_PATH)
        self.assertTrue(
            matches_m5_reference(step4c, skill_text), step4c
        )


class TestNewSectionHeadingExistsInSkillDocument(unittest.TestCase):
    """AC-3's other half: the heading implementer.md references must be a
    genuine heading line in SKILL.md, not merely quoted prose."""

    def test_section_title_is_a_real_heading_line_in_skill_md(self):
        skill_text = _read(SKILL_PATH)
        self.assertTrue(heading_exists_as_heading_line(skill_text, SECTION_TITLE))


def _has_negative_fake_decoys(section_text):
    """True iff the sample carries the decoys every negative M6 fake must
    contain: `red_confirmed: false` in a non-list paragraph (the trigger
    sentence) and in a list item other than the red_reason item, and
    `red_confirmed: true` with observed/fail wording in a list item that
    has no red_reason (the red_confirmed decision item)."""
    blocks = split_into_blocks(section_text)
    in_trigger = any(
        not _is_list_item_block(b) and "red_confirmed: false" in _normalize(b)
        for b in blocks
    )
    in_other_item = any(
        _is_list_item_block(b)
        and "red_confirmed: false" in _normalize(b)
        and "no red state" not in _normalize(b)
        for b in blocks
    )
    in_decision_item = any(
        _is_list_item_block(b)
        and "red_confirmed: true" in _normalize(b)
        and "observ" in _normalize(b)
        and "fail" in _normalize(b)
        and "red_reason" not in _normalize(b)
        for b in blocks
    )
    return in_trigger and in_other_item and in_decision_item


class TestBlockSplitter(unittest.TestCase):
    """The binding of a condition to its content is only as good as the
    block boundaries: a list item is one block, never the whole list."""

    def test_non_list_paragraph_is_one_block(self):
        text = "first line\nsecond line\n\nnext paragraph\n"
        self.assertEqual(
            split_into_blocks(text),
            ["first line\nsecond line", "next paragraph"],
        )

    def test_list_item_with_continuation_lines_is_one_block(self):
        text = "- item one\n  continues here\n- item two\n"
        self.assertEqual(
            split_into_blocks(text),
            ["- item one\n  continues here", "- item two"],
        )

    def test_nested_list_item_is_a_block_of_its_own(self):
        text = "- parent\n  - child\n- sibling\n"
        self.assertEqual(
            split_into_blocks(text), ["- parent", "  - child", "- sibling"]
        )

    def test_whole_list_is_never_a_single_block(self):
        text = "intro:\n\n- a\n- b\n- c\n"
        self.assertEqual(len(split_into_blocks(text)), 4)

    def test_list_directly_after_a_paragraph_line_starts_a_new_block(self):
        text = "changed file:\n- first\n"
        self.assertEqual(split_into_blocks(text), ["changed file:", "- first"])


class TestMatcherM6BranchedRedReason(unittest.TestCase):
    """M6: the found-case rule chooses the red_confirmed-specific red_reason
    form -- (a) the three-part shape bound to `red_confirmed: false`, (b)
    the observed-failure rule bound to `red_confirmed: true` -- each inside
    one block (AC-3, AC-4)."""

    def test_branched_full_fake_passes_both_halves_and_whole(self):
        self.assertTrue(matches_m6a_not_observed_shape(FAKE_BRANCHED_FULL_SECTION))
        self.assertTrue(
            matches_m6b_observed_failure_rule(FAKE_BRANCHED_FULL_SECTION)
        )
        self.assertTrue(matches_m6_branched_red_reason(FAKE_BRANCHED_FULL_SECTION))

    def test_unconditional_fake_fails_both_halves_and_whole(self):
        self.assertFalse(matches_m6a_not_observed_shape(FAKE_UNCONDITIONAL_SECTION))
        self.assertFalse(
            matches_m6b_observed_failure_rule(FAKE_UNCONDITIONAL_SECTION)
        )
        self.assertFalse(matches_m6_branched_red_reason(FAKE_UNCONDITIONAL_SECTION))

    def test_not_observed_only_fake_passes_a_fails_b_fails_whole(self):
        self.assertTrue(
            matches_m6a_not_observed_shape(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(
            matches_m6b_observed_failure_rule(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(
            matches_m6_branched_red_reason(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )

    def test_observed_only_fake_fails_a_passes_b_fails_whole(self):
        self.assertFalse(matches_m6a_not_observed_shape(FAKE_OBSERVED_ONLY_SECTION))
        self.assertTrue(
            matches_m6b_observed_failure_rule(FAKE_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(matches_m6_branched_red_reason(FAKE_OBSERVED_ONLY_SECTION))

    def test_negative_fakes_contain_the_decoys(self):
        negatives = {
            "unconditional": FAKE_UNCONDITIONAL_SECTION,
            "not-observed-only": FAKE_NOT_OBSERVED_ONLY_SECTION,
            "observed-only": FAKE_OBSERVED_ONLY_SECTION,
        }
        for label, sample in negatives.items():
            with self.subTest(fake=label):
                self.assertTrue(_has_negative_fake_decoys(sample))

    def test_decoy_check_rejects_a_sample_without_decoys(self):
        self.assertFalse(
            _has_negative_fake_decoys("## S\n\n- a plain item\n")
        )

    def test_whole_section_check_would_pass_the_unconditional_fake(self):
        # Why the binding is judged per block: the section-wide identifier
        # words of both halves are all present in the unconditional fake.
        n = _normalize(FAKE_UNCONDITIONAL_SECTION)
        for word in (
            "red_confirmed: false",
            "red_confirmed: true",
            "red_reason",
            "out of scope",
            "detect",
            "no red state",
            "observ",
            "fail",
        ):
            with self.subTest(word=word):
                self.assertIn(word, n)

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        halves = (
            "a (not-observed shape): %s; b (observed-failure rule): %s"
            % (
                matches_m6a_not_observed_shape(section),
                matches_m6b_observed_failure_rule(section),
            )
        )
        self.assertTrue(
            matches_m6_branched_red_reason(section), halves + "\n" + section
        )


if __name__ == "__main__":
    unittest.main()
