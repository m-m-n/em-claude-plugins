"""Tests for task0004 (security-review-cyber-policy-refusal): em-workflow's
Phase R2b routes a `cyber_policy_refused` skip to the next chain entry, and
the em-workflow README lists the value in the group that advances to the next
entry.

Covers the task0004 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0004.md):

- AC-1 (FR5): the Phase R2b retryable-reasons table of
  em-workflow/references/review-phase.md has four data rows. The first three
  are the pre-existing rows, byte-identical; the fourth and last is literal L2
  (`cyber_policy_refused`, advancing to `the next entry in the chain`). The
  header and the separator are the pre-existing lines. Table lines are
  compared exactly, one by one. (retire-muse-spark task0002, FR6: the rows
  `review_data_too_large` and `contributor_consent_missing` were removed, the
  wording of the other three rows no longer names Vertex, LiteLLM or the proxy,
  and `rate_limited` advances to the next entry of a different harness; the
  test names that records list keep the old counts in their names.)
- AC-2 (FR5): review-phase.md with the L2 line removed equals its base-commit
  content byte for byte (a sha256 pin computed from the file at the base
  commit of this task).
- AC-3 (FR6): the README hop paragraph holds the group
  "`cyber_policy_refused` は次のエントリへ、", `cyber_policy_refused` is
  absent from the part of the paragraph from "`rate_limited`" on, and the
  README with that group removed equals its base-commit content byte for byte
  (a sha256 pin computed from the file at the base commit). (retire-muse-spark
  task0008, FR7, FR9: `cyber_policy_refused` is now the only member of the
  next-entry group, and `rate_limited` / `budget_exhausted` /
  `harness_unavailable` are the different-harness group.)
- AC-5 (TS-8): each matcher passes on the real files and rejects each forged
  text built below (the table without L2, L2 advancing to the next entry of a
  different harness, L2 moved above an existing row, an existing row altered,
  the README paragraph without the new value, the README paragraph with the
  new value moved into the different-harness group).
- AC-6 (TS-10): this module imports the standard library only.

The Phase R2b section is sliced from its heading to the next phase heading;
the table is the first run of lines starting with a pipe after the header
line. The base-commit digests are recorded below; they are the sha256 of the
two files at the base commit of task0004.
"""

import ast
import hashlib
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
REVIEW_PHASE_PATH = PLUGIN_ROOT / "references" / "review-phase.md"
README_PATH = PLUGIN_ROOT / "README.md"

R2B_HEADING = "## Phase R2b: Cross-model fallback (chain walk)"
PHASE_HEADING_PREFIX = "## Phase "

# The routing table, line by line, exactly as the document carries it at the
# base commit, followed by literal L2 (IMPLEMENTATION.md, Shared literals).
TABLE_HEADER = "| `skip_reason` | What it means | Advance to |"
TABLE_SEPARATOR = "|---|---|---|"
EXISTING_ROWS = (
    "| `rate_limited` | upstream congestion (agy or Codex rate limit) "
    "| the next entry of a **different** harness |",
    "| `budget_exhausted` | the harness's own budget is spent "
    "| the next entry of a **different** harness |",
    "| `harness_unavailable` | the harness could not be reached at all "
    "(wrapper missing, CLI unavailable) | the next entry of a "
    "**different** harness |",
)
L2 = (
    "| `cyber_policy_refused` | Codex refused the review under OpenAI's "
    "cyber_policy | the next entry in the chain |"
)
EXPECTED_TABLE_LINES = (TABLE_HEADER, TABLE_SEPARATOR, *EXISTING_ROWS, L2)

# sha256 of the two files at the base commit of task0004.
# Refreshed by task0004 of review-realistic-occurrence-criterion
# (FR4, FR10, FR12, FR13): the review-phase digest below is the digest of the
# document without the L2 line, taken after Phase R5 gained the
# `no realistic occurrence` dismissal reason, the statement that it is not read
# back into `round_context`, and the statement that the three paths bypassing
# the evaluator leave the occurrence condition to the reviewers. The
# construction (the document without the L2 line) is unchanged; the README
# digest is unchanged.
# Refreshed by task0001 of review-accountability-run-id-match (FR1, FR3):
# Phase R3b's accountability floor paragraph stated the dismissal-side match
# (the reporting run's `run_id`, the exact `file` and `line`) and the step 5
# sentence named the `findings` side of the floor as the user of `same_site`.
# The construction (the document without the L2 line) is unchanged.
# Refreshed by review-r6-dismissed-site-listing (FR3): the review-phase digest
# below is the digest of the document without the L2 line, taken after Phase R6
# came to render every entry of `dismissed_sites`, without filtering by
# severity. The construction is unchanged; the README digest is unchanged.
# Recomputed at the merge of the two features above: the digest covers both
# edits.
# Refreshed by task0001 of review-accountability-findings-run-match (FR1, FR2, FR3).
# Refreshed by task0002 of vulnerability-composite-site-file (FR2-FR7, FR10).
# Refreshed by task0001 of review-dismissal-report-match (FR1-FR7, FR9): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R0 step 8, Phase R3b (the match paragraph and the
# evaluator-failure degradation paragraph) and Phase R5 (the record example and
# the gate paragraph) stated the match of `not reproduced` entries. The
# construction (the document without the L2 line) is unchanged.
# Refreshed by task0003 of review-dismissal-report-match (FR3, FR9): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R3a, Phase R3b (step 1 and the axis 2 and site identity
# paragraphs) and the Phase R5 gate paragraph stated that a composite `file`
# value is read by its manifest part. The construction is unchanged.
# Recomputed at the merge of vulnerability-composite-site-file and
# review-dismissal-report-match: the digest covers both edits.
# Refreshed by task0001 of review-floor-lift-needs-approval (FR1-FR5): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R3b's accountability floor paragraph stated the
# floor-lifted mark and Phase R4's candidate gate passage and batch paragraph
# stated the approval condition. The construction (the document without the L2
# line) is unchanged.
# Refreshed by task0002 of review-floor-lift-needs-approval (FR1-FR5): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R3b's accountability floor paragraph stated that the need
# for approval is judged on each finding and Phase R4's candidate gate passage
# and batch paragraph stated the approval condition per finding, the line
# mapping of the held site and the skip of every merged finding. The
# construction (the document without the L2 line) is unchanged.
# Refreshed by task0002 of retire-muse-spark (FR3, FR4, FR6, FR7): the
# review-phase digest below is the digest of the document without the L2
# line, taken after Phase R0, Phase R2, Phase R2b, Phase R3 and the Phase R5
# example stated the claude fable entry and no longer named litellm or the
# contributor tier, and the table lost the rows only those harnesses could
# return. The construction (the document without the L2 line) is unchanged.
# Refreshed when the agy harness was added.
# Refreshed by task0002 of review-deleted-paths (FR1, FR2, FR4-FR7): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R0 steps 2 and 3, Phase R2, Phase R3a, Phase R3b steps 1 and
# 7, Phase R4 and Phase R5 stated the `deleted_files` list. The construction
# (the document without the L2 line) is unchanged.
# Refreshed by task0004 of review-deleted-paths (FR2, FR4, FR5): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R0 step 3 stated both review commands with `--no-renames`
# and that the command compares the baseline with the working tree at the time
# it runs, and cited review-protocol.md and review-evaluation-contract.md for a
# deleted path whose diff is missing or holds content other than the deletion.
# The digest also covers the edits review round 1 made to the document after
# the line above. The construction (the document without the L2 line) is
# unchanged.
# Refreshed by task0002 of rework-review-expected-status (FR2): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R5's interactive rework path, batch paragraph and
# spec-change gate abort block stated that the `review.status = pending` write
# targets the `review:` summary block and leaves the review step in
# `workflow[]` at `in_progress`. The construction (the document without the L2
# line) is unchanged.
# Refreshed by review-cap-same-feature-rework task0001 (FR1, FR3-FR7): the
# review-phase digest below is the digest of the document without the L2 line,
# taken after Phase R0 gained its entry paragraph, Phase R4's triage filing
# gained the exclusion and the per-launch dedup, and Phase R5 gained the
# `rework_cap` key, the residual count definition, the reworded completion
# gate, the batch decision order and the three new blocks. The construction
# is unchanged; the README digest is unchanged.
# Refreshed by the review-cap-same-feature-rework review fix: the Pending review rework paragraph gained the removal on the Section 10 SPEC.md-change transition.
REVIEW_PHASE_BASE_SHA256 = (
    "fe75f7acbdcb6929d1fea18b4be044c5f16a95b2a10fed650fd1471b8b01af9d"
)
# Refreshed when the agy harness was added.
# Refreshed when codex became the second entry of every chain.
# Refreshed when the batch consultation gained the codex entry.
# Refreshed by task0008 of retire-muse-spark (FR1, FR7, FR9): the README
# digest below is the digest of the README without the next-entry group, taken
# after the README described the four chain entry kinds, the SPEC.md FR1
# chain table, the walk rule, the nine PreToolUse(Bash) hooks and the
# requirements without vertex-review and LiteLLM.
# Refreshed when the merge skill row gained the local base fast-forward.
# Refreshed for the designer's visual review: the designer row of the agent
# table names the one review of the rendered mockups.
# Refreshed when the claude fable entry left the security, architecture and
# comprehensive chains.
# Refreshed when the runtime enforcement item named the exception for
# connected device tests.
# Refreshed by feature-docs/tier-size-bands: the README line on light changes now
# names the `direct` tier.
# Refreshed by verify-worktree-cwd-check: the runtime enforcement item names the
# `cd` form for the orchestrator as well as the implementer.
# Refreshed by merge-skip-verify-no-conflict: the merge skill row states that
# the verification commands run only for a conflict resolution.
# Refreshed by mockup-screen-visual-check: the verify line states the
# comparison of mockups and screens and the human check for the rest.
README_BASE_SHA256 = (
    "a5b783eb750852b8ae6922f11c7d0c9ee9a4c38eac85c864de71358493d8a12d"
)

README_HOP_ANCHOR = "R2b はスキップ理由が retryable なときだけチェーンを進める"
README_VALUE = "`cyber_policy_refused`"
# Refreshed by task0008 of retire-muse-spark (FR7, FR9): the next-entry group
# holds `cyber_policy_refused` alone; the group of the three other retryable
# values starts at `rate_limited`. The part of the README this task added to
# the base text is the group itself.
README_NEXT_ENTRY_GROUP = "`cyber_policy_refused` は次のエントリへ、"
README_INSERTION = README_NEXT_ENTRY_GROUP
README_OTHER_GROUP_START = "`rate_limited`"


def _read(path):
    return path.read_text(encoding="utf-8")


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _r2b_section(text):
    """The Phase R2b section: its heading to the next phase heading (or the
    end of the text)."""
    start = text.find(R2B_HEADING)
    if start == -1:
        return ""
    body_start = start + len(R2B_HEADING)
    following = text.find("\n" + PHASE_HEADING_PREFIX, body_start)
    return text[start:] if following == -1 else text[start : following + 1]


def _table_lines(section):
    """The first run of lines starting with a pipe after the header line,
    the header line included."""
    lines = section.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.startswith(TABLE_HEADER)),
        None,
    )
    if start is None:
        return []
    table = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        table.append(line)
    return table


def _paragraph(text, anchor):
    """The line of `text` that contains `anchor` (the README keeps a
    paragraph on one line); an empty string when none does."""
    for line in text.splitlines():
        if anchor in line:
            return line
    return ""


def table_matches(text):
    """AC-1: the table lines are exactly the header, the separator, the three
    existing rows and L2 as the last row."""
    return tuple(_table_lines(_r2b_section(text))) == EXPECTED_TABLE_LINES


def review_phase_without_l2_is_base(text):
    """AC-2: L2 occurs on exactly one line, and removing that line gives the
    base-commit file byte for byte."""
    if text.count(L2 + "\n") != 1 or text.count(L2) != 1:
        return False
    return _sha256(text.replace(L2 + "\n", "", 1)) == REVIEW_PHASE_BASE_SHA256


def readme_group_matches(readme):
    """AC-3: the hop paragraph holds the next-entry group with the new value
    last, and the new value is absent from the part from `budget_exhausted`
    on."""
    paragraph = _paragraph(readme, README_HOP_ANCHOR)
    if not paragraph or README_NEXT_ENTRY_GROUP not in paragraph:
        return False
    if README_OTHER_GROUP_START not in paragraph:
        return False
    other_group = paragraph[paragraph.index(README_OTHER_GROUP_START) :]
    return README_VALUE not in other_group


def readme_without_insertion_is_base(readme):
    """AC-3: the insertion occurs once, and removing it gives the base-commit
    file byte for byte."""
    if readme.count(README_INSERTION) != 1:
        return False
    return _sha256(readme.replace(README_INSERTION, "", 1)) == README_BASE_SHA256


def _forge(text, old, new):
    """Replace `old` with `new` once; the replacement must hit, so a forged
    text is never accidentally identical to the real one."""
    assert old in text, f"{old!r} not in the text"
    forged = text.replace(old, new, 1)
    assert forged != text, "mutation did not apply"
    return forged


class _Real:
    review_phase = None
    readme = None

    @classmethod
    def load(cls):
        if cls.review_phase is None:
            cls.review_phase = _read(REVIEW_PHASE_PATH)
            cls.readme = _read(README_PATH)


class TestAC1RoutingTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Real.load()
        cls.text = _Real.review_phase

    def test_table_has_six_data_rows_ending_with_l2(self):
        # AC-1. The name is kept so the records that list it keep resolving;
        # the table has four data rows since retire-muse-spark task0002.
        lines = _table_lines(_r2b_section(self.text))
        self.assertEqual(len(lines), 2 + 4)
        self.assertEqual(lines[-1], L2)

    def test_header_separator_and_five_existing_rows_are_unchanged(self):
        # The name is kept so the records that list it keep resolving; there
        # are three existing rows since retire-muse-spark task0002.
        # AC-1
        lines = _table_lines(_r2b_section(self.text))
        self.assertEqual(
            tuple(lines[:-1]), (TABLE_HEADER, TABLE_SEPARATOR, *EXISTING_ROWS)
        )

    def test_table_matcher_passes_on_the_real_text(self):
        # AC-1
        self.assertTrue(table_matches(self.text))

    def test_l2_occurs_once_in_the_document_and_no_note_names_the_value(self):
        # AC-1, AC-2: no note paragraph is added; L2 is the only mention.
        self.assertEqual(self.text.count(L2), 1)
        self.assertEqual(self.text.count("cyber_policy_refused"), 1)


class TestAC2ReviewPhaseWithoutL2IsBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Real.load()
        cls.text = _Real.review_phase

    def test_removing_the_l2_line_restores_the_base_commit_content(self):
        # AC-2
        self.assertTrue(review_phase_without_l2_is_base(self.text))

    def test_the_pin_is_a_digest_of_a_non_trivial_base_text(self):
        # AC-2: non-vacuity -- the reconstructed text is the whole document.
        restored = self.text.replace(L2 + "\n", "", 1)
        self.assertGreater(len(restored), 500)
        self.assertEqual(len(restored), len(self.text) - len(L2) - 1)


class TestAC3ReadmeNextEntryGroup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Real.load()
        cls.readme = _Real.readme

    def test_hop_paragraph_holds_the_next_entry_group(self):
        # AC-3
        self.assertTrue(readme_group_matches(self.readme))

    def test_the_new_value_is_not_in_the_different_harness_group(self):
        # AC-3
        paragraph = _paragraph(self.readme, README_HOP_ANCHOR)
        other_group = paragraph[paragraph.index(README_OTHER_GROUP_START) :]
        self.assertNotIn("cyber_policy_refused", other_group)

    def test_removing_the_insertion_restores_the_base_commit_content(self):
        # AC-3
        self.assertTrue(readme_without_insertion_is_base(self.readme))

    def test_the_value_occurs_only_in_the_hop_paragraph(self):
        # AC-3
        self.assertEqual(self.readme.count("cyber_policy_refused"), 1)
        self.assertIn(
            "cyber_policy_refused", _paragraph(self.readme, README_HOP_ANCHOR)
        )


class TestAC5MatchersRejectForgedTexts(unittest.TestCase):
    """Every negative proof first accepts the real text, then rejects the
    forgery."""

    @classmethod
    def setUpClass(cls):
        _Real.load()
        cls.text = _Real.review_phase
        cls.readme = _Real.readme

    # -- the table (AC-1, AC-2) -------------------------------------------

    def test_forged_table_without_l2_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        self.assertTrue(review_phase_without_l2_is_base(self.text))
        forged = _forge(self.text, L2 + "\n", "")
        self.assertEqual(len(_table_lines(_r2b_section(forged))), 2 + 3)
        self.assertFalse(table_matches(forged))
        # The base text itself carries no L2 line, so the removal pin rejects
        # it: it needs the line to be present exactly once.
        self.assertFalse(review_phase_without_l2_is_base(forged))

    def test_forged_l2_advancing_to_a_different_harness_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        forged = _forge(
            self.text,
            L2,
            L2.replace(
                "the next entry in the chain",
                "the next entry of a **different** harness",
            ),
        )
        self.assertFalse(table_matches(forged))
        self.assertFalse(review_phase_without_l2_is_base(forged))

    def test_forged_l2_moved_above_the_row_before_it_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        consent_row = EXISTING_ROWS[-1]
        forged = _forge(
            self.text,
            consent_row + "\n" + L2,
            L2 + "\n" + consent_row,
        )
        self.assertEqual(len(_table_lines(_r2b_section(forged))), 2 + 4)
        self.assertFalse(table_matches(forged))

    def test_forged_l2_moved_to_the_first_data_row_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        removed = _forge(self.text, L2 + "\n", "")
        forged = _forge(removed, EXISTING_ROWS[0], L2 + "\n" + EXISTING_ROWS[0])
        self.assertEqual(len(_table_lines(_r2b_section(forged))), 2 + 4)
        self.assertFalse(table_matches(forged))

    def test_forged_changed_existing_row_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        for row in EXISTING_ROWS:
            with self.subTest(row=row):
                forged = _forge(
                    self.text,
                    row,
                    row.replace("| the next entry", "| the next entries", 1),
                )
                self.assertFalse(table_matches(forged))

    def test_forged_changed_header_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        forged = _forge(
            self.text, TABLE_HEADER, "| `skip_reason` | Meaning | Advance to |"
        )
        self.assertFalse(table_matches(forged))

    def test_forged_l2_with_a_changed_meaning_is_rejected(self):
        self.assertTrue(table_matches(self.text))
        forged = _forge(
            self.text,
            "Codex refused the review under OpenAI's cyber_policy",
            "Codex refused the review",
        )
        self.assertFalse(table_matches(forged))
        self.assertFalse(review_phase_without_l2_is_base(forged))

    def test_forged_extra_edit_outside_the_table_is_rejected_by_the_pin(self):
        self.assertTrue(review_phase_without_l2_is_base(self.text))
        forged = self.text + "\nA note paragraph for the new value.\n"
        self.assertTrue(table_matches(forged))
        self.assertFalse(review_phase_without_l2_is_base(forged))

    # -- the README (AC-3) ------------------------------------------------

    def test_forged_readme_without_the_new_value_is_rejected(self):
        self.assertTrue(readme_group_matches(self.readme))
        self.assertTrue(readme_without_insertion_is_base(self.readme))
        forged = _forge(self.readme, README_INSERTION, "")
        self.assertFalse(readme_group_matches(forged))
        self.assertFalse(readme_without_insertion_is_base(forged))

    def test_forged_readme_with_the_value_in_the_other_group_is_rejected(self):
        self.assertTrue(readme_group_matches(self.readme))
        forged = _forge(
            self.readme,
            "`cyber_policy_refused` は次のエントリへ、"
            "`rate_limited` / `budget_exhausted` / `harness_unavailable` は",
            "`rate_limited` / `budget_exhausted` / `harness_unavailable` / "
            "`cyber_policy_refused` は",
        )
        self.assertFalse(readme_group_matches(forged))

    def test_forged_readme_with_the_value_in_both_groups_is_rejected(self):
        self.assertTrue(readme_group_matches(self.readme))
        forged = _forge(
            self.readme,
            "`harness_unavailable` は**別ハーネス**",
            "`harness_unavailable` / `cyber_policy_refused` は**別ハーネス**",
        )
        self.assertFalse(readme_group_matches(forged))

    def test_forged_readme_with_the_value_ahead_of_the_consent_value(self):
        # The name is kept so the records that list it keep resolving. The
        # consent value was retired (retire-muse-spark task0008, FR7); the
        # next-entry group is the new value alone, so a group that also holds
        # `rate_limited` is not the group.
        self.assertTrue(readme_group_matches(self.readme))
        forged = _forge(
            self.readme,
            "`cyber_policy_refused` は次のエントリへ、`rate_limited` / ",
            "`rate_limited` / `cyber_policy_refused` は次のエントリへ、",
        )
        self.assertFalse(readme_group_matches(forged))

    def test_forged_readme_with_an_extra_edit_is_rejected_by_the_pin(self):
        self.assertTrue(readme_without_insertion_is_base(self.readme))
        forged = _forge(
            self.readme,
            "ホップ数はシャードごとに数える",
            "ホップ数はシャードごとに数えない",
        )
        self.assertTrue(readme_group_matches(forged))
        self.assertFalse(readme_without_insertion_is_base(forged))


class TestAC6OwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        # AC-6
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules.add((node.module or "").split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
