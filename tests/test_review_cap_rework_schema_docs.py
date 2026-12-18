"""Tests for task0002 (review-cap-same-feature-rework): the batch-mode row,
the batch block examples and the workflow-schema text that describe the
same-feature review rework and its two caps.

Covers task0002 Acceptance Criteria
(feature-docs/review-cap-same-feature-rework/tasks/task0002.md):

- AC-2 (FR1, NFR2, TS-2): batch-mode.md's `review.residual-critical-high`
  row states the per-launch rework, the Rework-pending stop with the
  same-feature rework on the next launch, the cap stop, and that residual
  findings are never marked `deferred` in batch; it carries none of the
  defer-at-cap wording and still cites `references/review-phase.md` Phase R5.
- AC-3 (FR4, TS-4): both batch block examples (batch-mode.md and
  workflow-schema.md) show `review_rework` with `finding_counts`, and the
  `## `batch` block` section of workflow-schema.md defines both counters
  with the unset-read rule and cites Phase R5 for the caps; the text added
  to either file carries no numeral.
- AC-4 (FR1, TS-2): workflow-schema.md's review block example shows
  `rework_pending_round`, and its comment cites the Rework-pending stop and
  the Pending review rework of review-phase.md Phase R5.
- AC-5 (FR6, TS-5): the review block comment on `residual_critical_high`
  states that `deferred` is counted, and the workflow rule on
  `review.residual_critical_high > 0` has no batch auto-defer arm.

This is a documentation-contract module: unit-level assertions over the raw
text of two reference files. It imports the standard library only, imports
no other test module and reads nothing from the feature's own docs.

Matcher -> negative-proof inventory (every matcher is run against the
base_commit text of its region, kept below as a negative sample, and against
forged variants that each drop one required element; every slicer has a
non-vacuity check):

- `_row_states_same_feature_rework` (AC-2): negative proofs are
  TestRowMatcherCanFail.test_matcher_rejects_base_commit_row and
  TestRowMatcherCanFail.test_matcher_rejects_row_missing_one_element;
  non-vacuity is TestRowMatcherCanFail.test_base_commit_row_is_well_formed
  and TestBatchModeRow.test_row_slice_is_non_vacuous.
- `_row_has_no_defer_at_cap_wording` (AC-2): negative proof is
  TestRowMatcherCanFail.test_defer_wording_matcher_flags_each_phrase.
- `_has_review_rework_mapping` (AC-3): negative proofs are
  TestBatchExampleMatcherCanFail.
- `_paragraph_defines_review_counters` (AC-3): negative proofs are
  TestCounterParagraphMatcherCanFail.
- `_has_rework_pending_round_key` (AC-4): negative proofs are
  TestReviewBlockMatcherCanFail.
- `_residual_comment_counts_deferred` (AC-5): negative proof is
  TestReviewBlockMatcherCanFail.
- `_rule_has_no_batch_auto_defer_arm` (AC-5): negative proofs are
  TestRuleMatcherCanFail.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"

ROW_GATE_ID = "`review.residual-critical-high`"
BATCH_MODE_EXAMPLE_HEADING = "## workflow.yaml `batch` block"
SCHEMA_BATCH_SECTION_HEADING = "## `batch` block"
RULE_BULLET_START = "- `review.residual_critical_high > 0`"

ROW_LEFT_CELL = (
    "`review.residual-critical-high` — Phase R5 completion gate when "
    "`residual_critical_high > 0` (`references/review-phase.md`: another "
    "round / rework / explicit acceptance, via AskUserQuestion)"
)
ROW_POINTER = "Full detail: `references/review-phase.md` Phase R5"

# The defer-at-cap wording of the base_commit row. None of it may remain.
DEFER_AT_CAP_PHRASES = (
    "complete the step",
    "cap 1",
    "mark residuals",
    "rework cap reached",
)

# ---------------------------------------------------------------------
# base_commit text of every edited region, kept as negative samples
# ---------------------------------------------------------------------

BASE_ROW = (
    "| `review.residual-critical-high` — Phase R5 completion gate when "
    "`residual_critical_high > 0` (`references/review-phase.md`: another "
    "round / rework / explicit acceptance, via AskUserQuestion) | "
    "Auto-rework once (`batch.review_rework_count` cap 1); at cap, mark "
    "residuals `deferred` with reason `\"batch mode: rework cap reached\"` "
    "and complete the step. Full detail: `references/review-phase.md` "
    "Phase R5 |"
)

BASE_BATCH_MODE_EXAMPLE = (
    "batch:                       # created by the orchestrator on the first\n"
    "  review_rework_count: 0     #   --batch run that touches this feature\n"
    "  verify_rework:\n"
    "    rounds: 0\n"
    "    failed_id_counts: {}\n"
    "  infra_resume:\n"
    "    rounds: 0\n"
    "    cap: 2\n"
)

BASE_SCHEMA_BATCH_EXAMPLE = (
    "batch:                             # present only after a --batch run touched\n"
    "  review_rework_count: 0           #   this feature (references/batch-mode.md).\n"
    "  verify_rework:                   # rework history read by the verify\n"
    "    rounds: 0                      #   phase's lineage-cap / hard-cap\n"
    "    failed_id_counts: {}           #   judgment — see \"## `batch` block\"\n"
    "                                   #   below for meaning and the retired-key\n"
    "                                   #   note. Never used to activate batch\n"
    "                                   #   mode — that is the --batch flag's\n"
    "                                   #   per-invocation job\n"
    "  infra_resume:                    # infra auto-resume record — see\n"
    "    rounds: 0                      #   \"## `batch` block\" below for the\n"
    "    cap: 2                         #   unset-read rule; the consuming\n"
    "                                   #   judgment lives in scripts/next-action.py\n"
)

BASE_REVIEW_BLOCK = (
    "review:                            # phase-state SUMMARY only (details: reviews/roundN.yaml)\n"
    "  status: pending                  # pending | in_progress | completed | failed\n"
    "  rounds_completed: 0\n"
    "  residual_critical_high: 0        # gate: workflow may not complete while > 0\n"
    "  needs_rework: false              # true → send back to implement phase\n"
)

BASE_RULE = (
    "- `review.residual_critical_high > 0` blocks the workflow from completing:\n"
    "  the orchestrator must either loop the review phase, route back to\n"
    "  implement (`needs_rework: true`), or get an explicit user decision. In\n"
    "  batch mode the \"explicit user decision\" arm is replaced by the capped\n"
    "  auto-rework + auto-defer rule (references/batch-mode.md decision table).\n"
)

BASE_COUNTER_PARAGRAPH = (
    "`review_rework_count` is unchanged by this feature. `verify_rework`\n"
    "carries the history the verify phase's lineage-cap / hard-cap judgment\n"
    "reads and updates each round (`rounds`, `failed_id_counts`); the\n"
    "judgment itself — cap values, the counting rule, the two caps'\n"
    "independent evaluation, and the outcome at cap — is defined once in\n"
    "`skills/develop/SKILL.md`「verify フェーズ」and is not restated here.\n"
)


# ---------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse every whitespace run to one space."""
    return " ".join(text.split())


def _heading_section(text, heading):
    """The section that opens with the heading LINE `heading` and ends before
    the next level-2 heading. The heading is matched as a whole line, so the
    quoted mention of a heading inside a YAML comment is never mistaken for
    it."""
    opener = re.search("^" + re.escape(heading) + "$", text, re.MULTILINE)
    if opener is None:
        raise AssertionError(f"no heading line {heading!r}")
    following = re.compile(r"^## ", re.MULTILINE).search(text, opener.end())
    end = following.start() if following else len(text)
    return text[opener.start():end]


def _has_numeral(text):
    """True iff `text` carries a digit once the label `Phase R5` (the
    existing citation form, which names a phase) is set aside."""
    return re.search(r"\d", text.replace("Phase R5", "")) is not None


PHASE_R5_CITATION = re.compile(r"references/review-phase\.md`?\s+Phase R5")


def _cites_phase_r5(text):
    return PHASE_R5_CITATION.search(_norm(text)) is not None


def _gate_row(batch_mode_text):
    rows = [
        line
        for line in batch_mode_text.splitlines()
        if line.startswith("| " + ROW_GATE_ID)
    ]
    if len(rows) != 1:
        raise AssertionError(
            f"expected exactly one gate row for {ROW_GATE_ID}, got {len(rows)}"
        )
    return rows[0]


def _cells(row):
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _batch_mode_example(batch_mode_text):
    section = _heading_section(batch_mode_text, BATCH_MODE_EXAMPLE_HEADING)
    match = re.search(r"```yaml\n(.*?)```", section, re.DOTALL)
    if match is None:
        raise AssertionError("no fenced yaml example in the batch block section")
    return match.group(1)


def _schema_batch_example(schema_text):
    match = re.search(r"^batch:", schema_text, re.MULTILINE)
    if match is None:
        raise AssertionError("no top-level 'batch:' key in workflow-schema.md")
    return schema_text[match.start():schema_text.index("```", match.start())]


def _schema_review_example(schema_text):
    match = re.search(r"^review:", schema_text, re.MULTILINE)
    if match is None:
        raise AssertionError("no top-level 'review:' key in workflow-schema.md")
    return schema_text[match.start():schema_text.index("\nrequirements:", match.start())]


def _schema_batch_section(schema_text):
    return _heading_section(schema_text, SCHEMA_BATCH_SECTION_HEADING)


def _counter_paragraph(section_text):
    paragraphs = re.split(r"\n\s*\n", section_text)
    hits = [p for p in paragraphs if "`review_rework_count`" in p]
    if not hits:
        raise AssertionError("no paragraph mentions `review_rework_count`")
    return hits[0]


def _rule_bullet(schema_text):
    start = schema_text.index(RULE_BULLET_START)
    end = schema_text.index("\n\n", start)
    return schema_text[start:end + 1]


_ENTRY = re.compile(
    r"^(?P<indent> *)(?P<key>[A-Za-z_][\w.]*):[ \t]*"
    r"(?P<value>[^#\n]*?)[ \t]*(?:#.*)?$"
)


def _entries(block):
    """(line index, indent, key, value) of every `key: value` line of a YAML
    example; comments, sequence items and blank lines are skipped."""
    found = []
    for index, line in enumerate(block.splitlines()):
        match = _ENTRY.match(line)
        if match:
            found.append(
                (index, len(match["indent"]), match["key"], match["value"])
            )
    return found


def _entry_comment(block, key):
    """The comment that starts on the entry's own line plus the
    comment-only lines directly below it, whitespace-normalised."""
    lines = block.splitlines()
    for index, _indent, entry_key, _value in _entries(block):
        if entry_key != key:
            continue
        parts = []
        if "#" in lines[index]:
            parts.append(lines[index].split("#", 1)[1])
        follower = index + 1
        while follower < len(lines) and lines[follower].strip().startswith("#"):
            parts.append(lines[follower].strip().lstrip("#"))
            follower += 1
        return _norm(" ".join(parts))
    raise AssertionError(f"no entry {key!r} in the example")


# ---------------------------------------------------------------------
# matchers
# ---------------------------------------------------------------------


def _row_states_same_feature_rework(row):
    """AC-2: true iff the row's right cell states the per-launch rework, the
    Rework-pending stop with the same-feature rework on the next launch, the
    cap stop (finding cap / total cap, review left `failed`, nothing filed,
    nothing merged), that residual findings are never marked `deferred` in
    batch, ends with the Phase R5 pointer, and carries no numeral; the left
    cell is the unchanged gate description."""
    cells = _cells(row)
    if len(cells) != 2 or cells[0] != ROW_LEFT_CELL:
        return False
    cell = _norm(cells[1])
    lowered = cell.lower()
    return (
        "at most one automatic rework per launch" in lowered
        and "Rework-pending stop" in cell
        and "the next launch reworks the same feature" in lowered
        and "finding cap" in lowered
        and "total cap" in lowered
        and "Rework cap stop" in cell
        and "the review is left `failed`" in lowered
        and "nothing is filed" in lowered
        and "nothing merges" in lowered
        and "never marked `deferred` in batch" in lowered
        and cell.endswith(ROW_POINTER)
        and not _has_numeral(cell)
    )


def _row_has_no_defer_at_cap_wording(row):
    """AC-2: true iff the right cell carries none of the defer-at-cap
    phrases (compared case-insensitively)."""
    lowered = _norm(_cells(row)[1]).lower()
    return not any(phrase in lowered for phrase in DEFER_AT_CAP_PHRASES)


def _has_review_rework_mapping(block):
    """AC-3: true iff the example shows a `review_rework` mapping holding a
    `finding_counts` entry with an empty value, directly after
    `review_rework_count` and directly before `verify_rework`."""
    entries = _entries(block)
    keys = [entry[2] for entry in entries]
    if keys.count("review_rework") != 1:
        return False
    at = keys.index("review_rework")
    if at == 0 or at + 3 > len(entries):
        return False
    before, mapping, child, after = (
        entries[at - 1], entries[at], entries[at + 1], entries[at + 2],
    )
    return (
        before[2] == "review_rework_count"
        and before[1] == mapping[1]
        and mapping[3] == ""
        and child[2] == "finding_counts"
        and child[1] > mapping[1]
        and child[3] == "{}"
        and after[2] == "verify_rework"
        and after[1] == mapping[1]
    )


def _count_comment_says_cumulative_applied(block):
    comment = _entry_comment(block, "review_rework_count").lower()
    return (
        "cumulative" in comment
        and "applied" in comment
        and "review-sourced" in comment
    )


def _paragraph_defines_review_counters(paragraph):
    """AC-3: true iff the paragraph defines `review_rework_count` and
    `review_rework.finding_counts`, states the unset-read rule, cites Phase R5
    for the caps without restating them, and carries no numeral."""
    text = _norm(paragraph)
    return (
        "`review_rework_count`" in text
        and "cumulative" in text
        and "applied" in text
        and "review-sourced" in text
        and "`review_rework.finding_counts`" in text
        and "`stable_id`" in text
        and re.search(r"absent[^.]*read as unset", text) is not None
        and "finding cap" in text
        and "total cap" in text
        and _cites_phase_r5(text)
        and "not restated here" in text
        and not _has_numeral(text)
    )


def _has_rework_pending_round_key(block):
    """AC-4: true iff the review block example shows `rework_pending_round`
    with the value null directly after `needs_rework`, and its comment cites
    the Rework-pending stop and the Pending review rework of Phase R5."""
    entries = _entries(block)
    keys = [entry[2] for entry in entries]
    if keys.count("rework_pending_round") != 1:
        return False
    at = keys.index("rework_pending_round")
    if at == 0 or entries[at - 1][2] != "needs_rework":
        return False
    if entries[at][3] != "null":
        return False
    comment = _entry_comment(block, "rework_pending_round")
    return (
        "Rework-pending stop" in comment
        and "Pending review rework" in comment
        and _cites_phase_r5(comment)
    )


def _residual_comment_counts_deferred(block):
    """AC-5: true iff the comment on `residual_critical_high` states that
    `deferred` is counted and cites Phase R5 for the definition."""
    comment = _entry_comment(block, "residual_critical_high")
    return (
        "`deferred`" in comment
        and "counts" in comment
        and _cites_phase_r5(comment)
    )


def _rule_has_no_batch_auto_defer_arm(bullet):
    """AC-5: true iff the rule gives batch no explicit-acceptance arm and no
    capped auto-rework + auto-defer arm, points at the Rework-pending stop
    and the Rework cap stop of Phase R5, and keeps the interactive part."""
    text = _norm(bullet)
    lowered = text.lower()
    return (
        "auto-defer" not in lowered
        and "capped auto-rework" not in lowered
        and "In batch mode there is no explicit-acceptance arm" in text
        and "the run reworks the same feature or stops" in text
        and "Rework-pending stop" in text
        and "Rework cap stop" in text
        and _cites_phase_r5(text)
        and "loop the review phase" in text
        and "route back to implement (`needs_rework: true`)" in text
        and "explicit user decision" in text
    )


# ---------------------------------------------------------------------
# AC-2: batch-mode.md row
# ---------------------------------------------------------------------


class TestBatchModeRow(unittest.TestCase):
    """AC-2 (FR1, NFR2, TS-2)."""

    @classmethod
    def setUpClass(cls):
        cls.row = _gate_row(_read(BATCH_MODE_PATH))

    def test_row_slice_is_non_vacuous(self):
        cells = _cells(self.row)
        self.assertEqual(len(cells), 2)
        self.assertEqual(cells[0], ROW_LEFT_CELL)
        self.assertTrue(cells[1])

    def test_row_states_same_feature_rework(self):
        self.assertTrue(
            _row_states_same_feature_rework(self.row),
            "the review.residual-critical-high row must state the per-launch "
            "rework, the Rework-pending stop, the cap stop and that residual "
            "findings are never marked deferred in batch; got: "
            f"{_cells(self.row)[1]!r}",
        )

    def test_row_has_no_defer_at_cap_wording(self):
        self.assertTrue(
            _row_has_no_defer_at_cap_wording(self.row),
            f"defer-at-cap wording remains: {_cells(self.row)[1]!r}",
        )

    def test_row_still_cites_phase_r5(self):
        self.assertTrue(_cites_phase_r5(_cells(self.row)[1]))


class TestRowMatcherCanFail(unittest.TestCase):
    """Negative proofs and non-vacuity for the AC-2 matchers."""

    GOOD_ROW = (
        "| " + ROW_LEFT_CELL + " | "
        "At most one automatic rework per launch. When the launch's rework "
        "is used up, the run stops at the Rework-pending stop and the next "
        "launch reworks the same feature. When the finding cap or the total "
        "cap is reached (Rework cap stop), the review is left `failed` for a "
        "human: nothing is filed for those findings and nothing merges. "
        "Residual findings are never marked `deferred` in batch. "
        + ROW_POINTER + " |"
    )

    # Each variant drops (or breaks) exactly one required element of GOOD_ROW.
    BROKEN_VARIANTS = {
        "per-launch rework": (
            "At most one automatic rework per launch. ", ""),
        "Rework-pending stop": ("Rework-pending stop", "pending stop"),
        "next launch same feature": (
            "the next launch reworks the same feature", "the run ends"),
        "finding cap": ("finding cap or the ", ""),
        "total cap": ("total cap", "limit"),
        "Rework cap stop": ("(Rework cap stop)", ""),
        "left failed": ("the review is left `failed`", "the review ends"),
        "nothing filed": ("nothing is filed", "findings are filed"),
        "nothing merges": ("nothing merges", "the merge proceeds"),
        "never deferred": (
            "never marked `deferred` in batch", "marked `deferred` in batch"),
        "pointer": (ROW_POINTER, "See the phase"),
        "numeral": ("nothing merges", "nothing merges after 2 reworks"),
    }

    def test_base_commit_row_is_well_formed(self):
        self.assertEqual(len(_cells(BASE_ROW)), 2)
        self.assertEqual(_cells(BASE_ROW)[0], ROW_LEFT_CELL)
        self.assertTrue(BASE_ROW.startswith("| " + ROW_GATE_ID))

    def test_good_row_is_accepted(self):
        self.assertTrue(_row_states_same_feature_rework(self.GOOD_ROW))
        self.assertTrue(_row_has_no_defer_at_cap_wording(self.GOOD_ROW))

    def test_matcher_rejects_base_commit_row(self):
        self.assertFalse(_row_states_same_feature_rework(BASE_ROW))

    def test_matcher_rejects_row_missing_one_element(self):
        for label, (old, new) in self.BROKEN_VARIANTS.items():
            with self.subTest(label):
                self.assertIn(old, self.GOOD_ROW)
                broken = self.GOOD_ROW.replace(old, new)
                self.assertNotEqual(broken, self.GOOD_ROW)
                self.assertFalse(_row_states_same_feature_rework(broken))

    def test_matcher_rejects_a_row_whose_left_cell_changed(self):
        broken = self.GOOD_ROW.replace("another round", "one more round")
        self.assertNotEqual(broken, self.GOOD_ROW)
        self.assertFalse(_row_states_same_feature_rework(broken))

    def test_base_commit_row_carries_every_defer_phrase(self):
        # Non-vacuity: the phrase list really describes the old row.
        lowered = _norm(_cells(BASE_ROW)[1]).lower()
        for phrase in DEFER_AT_CAP_PHRASES:
            with self.subTest(phrase):
                self.assertIn(phrase, lowered)

    def test_defer_wording_matcher_flags_each_phrase(self):
        self.assertFalse(_row_has_no_defer_at_cap_wording(BASE_ROW))
        for phrase in DEFER_AT_CAP_PHRASES:
            with self.subTest(phrase):
                row = self.GOOD_ROW.replace(
                    "in batch.", f"in batch ({phrase.upper()}).", 1
                )
                self.assertNotEqual(row, self.GOOD_ROW)
                self.assertFalse(_row_has_no_defer_at_cap_wording(row))


# ---------------------------------------------------------------------
# AC-3: the two batch block examples and the `## `batch` block` section
# ---------------------------------------------------------------------


class TestBatchBlockExamples(unittest.TestCase):
    """AC-3 (FR4, TS-4): both batch block examples."""

    @classmethod
    def setUpClass(cls):
        cls.batch_mode_example = _batch_mode_example(_read(BATCH_MODE_PATH))
        cls.schema_example = _schema_batch_example(_read(SCHEMA_PATH))

    def test_example_slices_are_non_vacuous(self):
        for name, block in (
            ("batch-mode.md", self.batch_mode_example),
            ("workflow-schema.md", self.schema_example),
        ):
            with self.subTest(name):
                keys = [entry[2] for entry in _entries(block)]
                self.assertEqual(keys[0], "batch")
                self.assertIn("review_rework_count", keys)
                self.assertIn("verify_rework", keys)
                self.assertIn("infra_resume", keys)

    def test_batch_mode_example_shows_review_rework_finding_counts(self):
        self.assertTrue(_has_review_rework_mapping(self.batch_mode_example))

    def test_schema_example_shows_review_rework_finding_counts(self):
        self.assertTrue(_has_review_rework_mapping(self.schema_example))

    def test_schema_example_comment_says_cumulative_applied_reworks(self):
        self.assertTrue(
            _count_comment_says_cumulative_applied(self.schema_example),
            _entry_comment(self.schema_example, "review_rework_count"),
        )

    def test_examples_keep_the_verify_and_infra_keys(self):
        for block in (self.batch_mode_example, self.schema_example):
            text = _norm(block)
            self.assertIn("failed_id_counts: {}", text)
            self.assertIn("rounds: 0", text)
            self.assertIn("cap: 2", text)


class TestBatchExampleMatcherCanFail(unittest.TestCase):
    """Negative proofs and non-vacuity for `_has_review_rework_mapping`."""

    GOOD = (
        "batch:\n"
        "  review_rework_count: 0\n"
        "  review_rework:\n"
        "    finding_counts: {}\n"
        "  verify_rework:\n"
        "    rounds: 0\n"
        "    failed_id_counts: {}\n"
    )

    def test_good_block_is_accepted(self):
        self.assertTrue(_has_review_rework_mapping(self.GOOD))

    def test_matcher_rejects_both_base_commit_examples(self):
        for sample in (BASE_BATCH_MODE_EXAMPLE, BASE_SCHEMA_BATCH_EXAMPLE):
            self.assertTrue(_entries(sample))
            self.assertFalse(_has_review_rework_mapping(sample))

    def test_matcher_rejects_a_mapping_without_finding_counts(self):
        broken = self.GOOD.replace("finding_counts", "other_counts")
        self.assertNotEqual(broken, self.GOOD)
        self.assertFalse(_has_review_rework_mapping(broken))

    def test_matcher_rejects_a_non_empty_finding_counts_value(self):
        broken = self.GOOD.replace("{}", "{a: b}", 1)
        self.assertNotEqual(broken, self.GOOD)
        self.assertFalse(_has_review_rework_mapping(broken))

    def test_matcher_rejects_a_mapping_in_the_wrong_place(self):
        broken = (
            "batch:\n"
            "  review_rework_count: 0\n"
            "  verify_rework:\n"
            "    rounds: 0\n"
            "    failed_id_counts: {}\n"
            "  review_rework:\n"
            "    finding_counts: {}\n"
        )
        self.assertFalse(_has_review_rework_mapping(broken))

    def test_matcher_rejects_finding_counts_not_nested_under_the_mapping(self):
        broken = self.GOOD.replace("    finding_counts", "  finding_counts")
        self.assertNotEqual(broken, self.GOOD)
        self.assertFalse(_has_review_rework_mapping(broken))

    def test_comment_matcher_rejects_the_base_commit_comment(self):
        self.assertFalse(
            _count_comment_says_cumulative_applied(BASE_SCHEMA_BATCH_EXAMPLE)
        )


class TestBatchBlockSection(unittest.TestCase):
    """AC-3 (FR4, TS-4): the `## `batch` block` section of workflow-schema.md."""

    @classmethod
    def setUpClass(cls):
        cls.section = _schema_batch_section(_read(SCHEMA_PATH))
        cls.paragraph = _counter_paragraph(cls.section)

    def test_section_slice_is_non_vacuous(self):
        self.assertTrue(self.section.startswith(SCHEMA_BATCH_SECTION_HEADING))
        self.assertIn("`infra_resume` carries the infra auto-resume record",
                      _norm(self.section))

    def test_paragraph_defines_both_counters(self):
        self.assertTrue(
            _paragraph_defines_review_counters(self.paragraph),
            _norm(self.paragraph),
        )

    def test_old_unchanged_sentence_is_gone(self):
        self.assertNotIn("is unchanged by this feature", _norm(self.section))

    def test_verify_and_infra_paragraphs_stay(self):
        text = _norm(self.section)
        self.assertIn(
            "`verify_rework` carries the history the verify phase's "
            "lineage-cap / hard-cap judgment reads and updates each round",
            text,
        )
        self.assertIn("`skills/develop/SKILL.md`「verify フェーズ」", text)
        self.assertIn("`infra_resume` carries the infra auto-resume record", text)


class TestCounterParagraphMatcherCanFail(unittest.TestCase):
    """Negative proofs and non-vacuity for `_paragraph_defines_review_counters`."""

    GOOD = (
        "`review_rework_count` is the cumulative number of validated\n"
        "review-sourced rework patches applied to the feature, and\n"
        "`review_rework.finding_counts` maps a finding's `stable_id` to the\n"
        "number of applied review-sourced rework patches that targeted it. An\n"
        "absent `batch` block, an absent `review_rework` block, or an absent\n"
        "key is read as unset: the count reads as zero and the mapping as\n"
        "empty. The judgment that consumes them — the finding cap, the total\n"
        "cap and which patches count toward them — is defined once in\n"
        "`references/review-phase.md` Phase R5 and is not restated here.\n"
    )

    BROKEN_VARIANTS = {
        "cumulative": ("cumulative", "running"),
        "finding_counts name": (
            "`review_rework.finding_counts`", "`finding_counts`"),
        "stable_id": ("`stable_id`", "id"),
        "unset-read rule": ("is read as unset", "is rejected"),
        "finding cap": ("the finding cap, ", ""),
        "total cap": ("the total\ncap", "the\nlimit"),
        "Phase R5 citation": (
            "`references/review-phase.md` Phase R5", "the review phase"),
        "not restated": ("is not restated here", "is restated here"),
        "numeral": ("the total\ncap", "the total\ncap of 3"),
    }

    def test_good_paragraph_is_accepted(self):
        self.assertTrue(_paragraph_defines_review_counters(self.GOOD))

    def test_matcher_rejects_the_base_commit_paragraph(self):
        self.assertIn("`review_rework_count`", BASE_COUNTER_PARAGRAPH)
        self.assertFalse(_paragraph_defines_review_counters(BASE_COUNTER_PARAGRAPH))

    def test_matcher_rejects_a_paragraph_missing_one_element(self):
        for label, (old, new) in self.BROKEN_VARIANTS.items():
            with self.subTest(label):
                self.assertIn(old, self.GOOD)
                broken = self.GOOD.replace(old, new)
                self.assertNotEqual(broken, self.GOOD)
                self.assertFalse(_paragraph_defines_review_counters(broken))

    def test_numeral_check_ignores_only_the_phase_label(self):
        self.assertFalse(_has_numeral("the finding cap, Phase R5 and more"))
        self.assertTrue(_has_numeral("the finding cap is 2, Phase R5"))


# ---------------------------------------------------------------------
# AC-4, AC-5: the review block example and the workflow rule
# ---------------------------------------------------------------------


class TestReviewBlockExample(unittest.TestCase):
    """AC-4 (FR1, TS-2) and the example half of AC-5 (FR6, TS-5)."""

    @classmethod
    def setUpClass(cls):
        cls.block = _schema_review_example(_read(SCHEMA_PATH))

    def test_slice_is_non_vacuous(self):
        keys = [entry[2] for entry in _entries(self.block)]
        self.assertEqual(keys[0], "review")
        self.assertIn("residual_critical_high", keys)
        self.assertIn("needs_rework", keys)

    def test_rework_pending_round_is_shown_and_cites_phase_r5(self):
        self.assertTrue(
            _has_rework_pending_round_key(self.block),
            "review block example must show rework_pending_round after "
            "needs_rework, with a comment citing the Rework-pending stop and "
            "the Pending review rework of Phase R5",
        )

    def test_residual_comment_states_deferred_is_counted(self):
        self.assertTrue(
            _residual_comment_counts_deferred(self.block),
            _entry_comment(self.block, "residual_critical_high"),
        )


class TestReviewBlockMatcherCanFail(unittest.TestCase):
    """Negative proofs and non-vacuity for the review block matchers."""

    GOOD = (
        "review:\n"
        "  residual_critical_high: 0        # gate: workflow may not complete while > 0;\n"
        "                                   #   counts unresolved and `deferred`\n"
        "                                   #   findings (references/review-phase.md\n"
        "                                   #   Phase R5)\n"
        "  needs_rework: false              # true → send back to implement phase\n"
        "  rework_pending_round: null       # round whose residual critical/high\n"
        "                                   #   findings await same-feature rework;\n"
        "                                   #   set at the Rework-pending stop and\n"
        "                                   #   cleared by the Pending review rework\n"
        "                                   #   (references/review-phase.md Phase R5)\n"
    )

    def test_good_block_is_accepted(self):
        self.assertTrue(_has_rework_pending_round_key(self.GOOD))
        self.assertTrue(_residual_comment_counts_deferred(self.GOOD))

    def test_base_commit_block_is_well_formed(self):
        keys = [entry[2] for entry in _entries(BASE_REVIEW_BLOCK)]
        self.assertEqual(keys[0], "review")
        self.assertIn("residual_critical_high", keys)
        self.assertIn("needs_rework", keys)

    def test_matchers_reject_the_base_commit_block(self):
        self.assertFalse(_has_rework_pending_round_key(BASE_REVIEW_BLOCK))
        self.assertFalse(_residual_comment_counts_deferred(BASE_REVIEW_BLOCK))

    def test_matcher_rejects_a_key_in_the_wrong_place(self):
        moved = self.GOOD.replace(
            "  needs_rework: false              # true → send back to implement phase\n",
            "",
        )
        self.assertNotEqual(moved, self.GOOD)
        self.assertFalse(_has_rework_pending_round_key(moved))

    def test_matcher_rejects_a_non_null_value(self):
        broken = self.GOOD.replace("rework_pending_round: null", "rework_pending_round: 2")
        self.assertNotEqual(broken, self.GOOD)
        self.assertFalse(_has_rework_pending_round_key(broken))

    def test_matcher_rejects_a_comment_missing_one_citation(self):
        for label, (old, new) in {
            "Rework-pending stop": ("Rework-pending stop", "pending stop"),
            "Pending review rework": ("Pending review rework", "later rework"),
            "Phase R5": ("(references/review-phase.md Phase R5)", "(see the phase)"),
        }.items():
            with self.subTest(label):
                self.assertIn(old, self.GOOD)
                broken = self.GOOD.replace(old, new)
                self.assertNotEqual(broken, self.GOOD)
                self.assertFalse(_has_rework_pending_round_key(broken))

    def test_residual_matcher_rejects_a_comment_missing_one_element(self):
        for label, (old, new) in {
            "deferred": ("`deferred`", "`dismissed`"),
            "counts": ("counts", "lists"),
            "Phase R5": (
                "(references/review-phase.md\n"
                "                                   #   Phase R5)",
                "(see the phase)",
            ),
        }.items():
            with self.subTest(label):
                self.assertIn(old, self.GOOD)
                broken = self.GOOD.replace(old, new)
                self.assertNotEqual(broken, self.GOOD)
                self.assertFalse(_residual_comment_counts_deferred(broken))


class TestWorkflowRule(unittest.TestCase):
    """AC-5 (FR6, TS-5): the workflow rule on `review.residual_critical_high > 0`."""

    @classmethod
    def setUpClass(cls):
        cls.bullet = _rule_bullet(_read(SCHEMA_PATH))

    def test_slice_is_non_vacuous(self):
        self.assertTrue(self.bullet.startswith(RULE_BULLET_START))
        self.assertIn("blocks the workflow from completing", _norm(self.bullet))
        self.assertNotIn("\n- ", self.bullet)

    def test_rule_has_no_batch_auto_defer_arm(self):
        self.assertTrue(
            _rule_has_no_batch_auto_defer_arm(self.bullet),
            _norm(self.bullet),
        )


class TestRuleMatcherCanFail(unittest.TestCase):
    """Negative proofs and non-vacuity for `_rule_has_no_batch_auto_defer_arm`."""

    GOOD = (
        "- `review.residual_critical_high > 0` blocks the workflow from completing:\n"
        "  the orchestrator must either loop the review phase, route back to\n"
        "  implement (`needs_rework: true`), or get an explicit user decision. In\n"
        "  batch mode there is no explicit-acceptance arm: the run reworks the same\n"
        "  feature or stops (references/review-phase.md Phase R5, Rework-pending\n"
        "  stop and Rework cap stop).\n"
    )

    BROKEN_VARIANTS = {
        "no acceptance arm": (
            "there is no explicit-acceptance arm", "there is an acceptance arm"),
        "same feature or stops": (
            "the run reworks the same\n  feature or stops", "the run goes on"),
        "Rework-pending stop": (
            "Rework-pending\n  stop", "Pending\n  stop"),
        "Rework cap stop": ("Rework cap stop", "cap stop"),
        "Phase R5": (
            "references/review-phase.md Phase R5", "references/batch-mode.md"),
        "interactive loop": ("loop the review phase", "stop"),
        "interactive route back": (
            "route back to\n  implement (`needs_rework: true`)", "do nothing"),
        "interactive decision": ("explicit user decision", "silent default"),
        "auto-defer arm": (
            "explicit user decision", "explicit user decision (auto-defer)"),
        "capped auto-rework arm": (
            "explicit user decision",
            "explicit user decision (capped auto-rework)"),
    }

    def test_good_rule_is_accepted(self):
        self.assertTrue(_rule_has_no_batch_auto_defer_arm(self.GOOD))

    def test_matcher_rejects_the_base_commit_rule(self):
        self.assertIn("auto-defer", BASE_RULE)
        self.assertTrue(BASE_RULE.startswith(RULE_BULLET_START))
        self.assertFalse(_rule_has_no_batch_auto_defer_arm(BASE_RULE))

    def test_matcher_rejects_a_rule_missing_one_element(self):
        for label, (old, new) in self.BROKEN_VARIANTS.items():
            with self.subTest(label):
                self.assertIn(old, self.GOOD)
                broken = self.GOOD.replace(old, new)
                self.assertNotEqual(broken, self.GOOD)
                self.assertFalse(_rule_has_no_batch_auto_defer_arm(broken))


# ---------------------------------------------------------------------
# module conventions
# ---------------------------------------------------------------------


class TestOwnModuleConventions(unittest.TestCase):
    """Standard library only, no import of another test module, and no read
    of the feature's own docs."""

    @classmethod
    def setUpClass(cls):
        with open(__file__, encoding="utf-8") as fh:
            cls.source = fh.read()
        cls.tree = ast.parse(cls.source, filename=__file__)

    def test_own_imports_are_all_stdlib(self):
        stdlib_names = set(sys.stdlib_module_names)
        imported = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported, "expected at least one import in this module")
        self.assertEqual(imported - stdlib_names, set())

    def test_reads_only_the_two_reference_files(self):
        read_args = [
            node.args[0]
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_read"
            and node.args
        ]
        names = {arg.id for arg in read_args if isinstance(arg, ast.Name)}
        self.assertTrue(names)
        self.assertLessEqual(names, {"BATCH_MODE_PATH", "SCHEMA_PATH"})

    def test_no_string_literal_points_at_the_feature_docs(self):
        docstrings = set()
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                first = node.body[0] if node.body else None
                if isinstance(first, ast.Expr) and isinstance(
                    first.value, ast.Constant
                ):
                    docstrings.add(id(first.value))
        needle = "feature" + "-docs"
        offenders = [
            node.value
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
            and needle in node.value
        ]
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
