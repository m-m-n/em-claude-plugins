"""Document tests for task0003 (scenario-id-canonical-form): the rework-side
rule documents state that scenario-ID sets are read from whole ID cells and
that a needed VERIFICATION.md yielding no ID is rejected with `rework-index`.

Covers task0003 Acceptance Criteria
(feature-docs/scenario-id-canonical-form/tasks/task0003.md):

- AC-1: Section 12 of `em-workflow/references/rework-task-synthesis.md` ends
  with a paragraph (not a list item) that states: the post-change set, the
  baseline set and the VERIFICATION.md diff are read from whole ID cells of
  the scenario table only, with the ID cell cited to the plan-writing skill's
  scenario ID rule; one `rework-index` error per needed file that yields no
  ID, naming the file and the ID form; no acceptance and no "is not a new
  VERIFICATION.md scenario" error against such a set; an absent baseline is
  still the empty set, a set no judgement needs gives no error, and the
  handling of an unreadable file is unchanged.
- AC-2 and AC-4 are the unchanged existing modules
  `tests/test_rework_docs_only_route_doc.py`,
  `tests/test_rework_planner_docs_only_doc.py` and
  `tests/test_worker_contracts_planning.py`; they are run with no edit and are
  not re-asserted here.
- AC-3: item 3 of the four validation checks of
  `em-workflow/references/contracts/rework-planner-contract.md` holds one
  sentence citing `references/rework-task-synthesis.md` Section 12 for the
  whole-ID-cell reading and the zero-extraction rejection, without
  restating the rule.
- AC-5: this module asserts AC-1 and AC-3 with a negative proof per matcher
  against an in-test sample of the pre-change text of each document, and
  imports the standard library only.
- AC-6 (no change to plugin.json / marketplace.json; no new suite failure) is
  verified by running `python3 -m unittest discover -s tests`, not
  re-asserted here.

Per IMPLEMENTATION.md Conventions ("Document tests"): standard library only,
files located relative to this module's path, anchors on literal headings and
on the opening sentence of the four validation checks, phrase assertions on
whitespace-normalized text so a line wrap does not break them, and at least
one negative proof per matcher. Per test/README.md no test module imports
another, so every helper is local to this module.

The pre-change samples below are copied from the two documents at the base
commit of task0003 (before this task edited them).
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNTHESIS_PATH = REPO_ROOT / "em-workflow" / "references" / "rework-task-synthesis.md"
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "contracts" / "rework-planner-contract.md"
)

SECTION_12_HEADING = "## 12. Validation"
SECTION_13_HEADING = "## 13. Execution adapter"
FOUR_CHECKS_START = "The validation script (5.11.1) performs these four checks:"
FOUR_CHECKS_END_HEADING = "## `payload.shared_contract_rationale`"


# ---------------------------------------------------------------------------
# Pre-change samples (the base revision of each document), embedded so that
# every matcher can be shown failing on the text it is meant to reject.
# ---------------------------------------------------------------------------

PRE_CHANGE_SYNTHESIS_SECTIONS = (
    "## 12. Validation\n"
    "\n"
    "Machine-checkable rules a validator applies against the synthesis output:\n"
    "\n"
    "- Every synthesized task appears as a key in `rework_index`.\n"
    "- Every ID listed in a task's `covered_by_existing` exists in the input's\n"
    "  `verification_index`.\n"
    "- Rename-aware coverage: the previous bullet is refined as follows for\n"
    "  `covered_by_existing` IDs, and every rejection below carries the code\n"
    "  `rework-index`. A declared pair is a `scenario_renames` mapping under\n"
    "  `payload.doc_corrections` whose `from` and `to` are both non-empty strings.\n"
    "  The document diff is available when `--feature-dir` and `--baseline-dir`\n"
    "  are both given and the feature directory holds `VERIFICATION.md`. The\n"
    "  post-change set is the scenario IDs that the feature directory's\n"
    "  `VERIFICATION.md` defines; the baseline set is the scenario IDs that the\n"
    "  baseline directory's `VERIFICATION.md` defines, empty when that file is\n"
    "  absent. When a set is needed and the `VERIFICATION.md` it comes from\n"
    "  exists but cannot be read as text, the check reports one `rework-index`\n"
    "  error that names the file, and no ID is accepted on the strength of that\n"
    "  set. Each `covered_by_existing` ID is judged by the first of these rules\n"
    "  that matches:\n"
    "  - The ID is the `from` of any declared pair: rejected, with or without the\n"
    "    diff, even when the ID is a key of `verification_index`. A declared\n"
    "    pair's `from` is never accepted as `covered_by_existing`.\n"
    "  - The ID is a key of `verification_index`: with the diff available it is\n"
    "    accepted only when it is in the post-change set, whether or not the ID\n"
    "    has anything to do with a rename; without the diff it is accepted as\n"
    "    before, so a key unrelated to any rename is not affected.\n"
    "  - The ID is the `to` of one or more declared pairs: with the diff\n"
    "    available it is accepted only when EVERY declared pair with that `to`\n"
    "    meets all four conditions: the pair's `from` is a key of\n"
    "    `verification_index`, its `to` is in the post-change set, its `from` is\n"
    "    in the baseline set, and its `from` is not in the post-change set.\n"
    "    Without the diff a rename is never accepted (fail-closed); the\n"
    "    rejection message names what is missing (`--feature-dir`,\n"
    "    `--baseline-dir`, or the feature directory's `VERIFICATION.md`) and is\n"
    "    worded differently from the message for an ID that no declared pair\n"
    "    renames.\n"
    "  - Any other ID: rejected, with the message for an ID that no declared pair\n"
    "    renames.\n"
    "  - With the diff available, every accepted `covered_by_existing` ID is\n"
    "    therefore in the post-change set.\n"
    "- Every ID listed in a task's `new_scenarios` exists in the VERIFICATION.md\n"
    "  diff the synthesis produced.\n"
    "- When `new_scenarios` is non-empty, the same IDs also appear in the\n"
    "  `requirements_patch`'s `tests_append`.\n"
    "- No task has BOTH `covered_by_existing` and `new_scenarios` empty\n"
    "  (Section 8).\n"
    "- A `new_scenarios` claim made while no `VERIFICATION.md` exists in the\n"
    "  current feature directory is rejected outright, fail-closed, distinctly\n"
    "  from a claim rejected merely because no baseline directory was supplied\n"
    "  (Section 8a).\n"
    "- No synthesized task's `files` (an `append_rework` entry) contains a path\n"
    "  whose first path segment is exactly `feature-docs`, with `\\` treated as `/`\n"
    "  and with empty and `.` segments dropped (Section 7).\n"
    "- No synthesized task's `files` (an `append_rework` entry) holds a new\n"
    "  report-artifact name: a name that `skills/plan-writing/SKILL.md`'s\n"
    "  `## Report Artifact Names` matches and that is not a regular file at the base\n"
    "  commit. Each is reported with the error code `report-name-new-file`, and the\n"
    "  check needs the two values that Section 10 step 3 passes.\n"
    "- An `append_rework` patch whose `tasks_patch.entries` is absent or empty\n"
    "  never returns `implement` to `pending`: its `step_patches` hold exactly\n"
    "  one entry, for the origin step only, with `set.status` equal to\n"
    "  `pending`, and none targets `implement` (Section 9, Docs-only correction\n"
    "  route).\n"
    "  - Origin step: the `type` of `rework_source` in the input envelope\n"
    "    (`review` or `verify`) when the validator holds that envelope and\n"
    "    `rework_source` is a mapping with a `type`. With no envelope (for\n"
    "    example `--kind workflow-patch` alone), with no `rework_source`, or\n"
    "    with a `rework_source` mapping that has no `type` key, the origin step\n"
    "    is either `verify` or `review`. A `rework_source` that is not a\n"
    "    mapping, or a `type` that is present but is not exactly the string\n"
    "    `review` or `verify` (null, a non-string, or any other string), leaves\n"
    "    no origin step that can match: the patch is rejected (fail-closed).\n"
    "  - An entry whose `step_id` is `implement` is rejected whatever its\n"
    "    `set.status` is.\n"
    "  - The check is structural: it applies with and without `--dry-run-apply`,\n"
    "    and on both routes that validate the patch, the result's\n"
    "    `workflow_patch` under `--kind worker-result` and the patch under\n"
    "    `--kind workflow-patch`.\n"
    "  - Codes: every entry whose `step_id` is `implement` reports\n"
    "    `docs-only-implement-reset`. Any other violation, that is\n"
    "    `step_patches` not being a list of exactly one mapping, an entry for a\n"
    "    step other than the origin step, or a `set.status` that is not the\n"
    "    string `pending`, reports `docs-only-step-patches` once per patch, with\n"
    "    a message that names the violated condition. An `implement` entry\n"
    "    therefore reports both codes.\n"
    "\n"
    "## 13. Execution adapter\n"
    "\n"
    "The worker that performs this synthesis today is `agents/rework-planner.md`;\n"
    "its input/output envelope (including the common worker envelope fields) is\n"
    "`references/contracts/rework-planner-contract.md`. This document states the\n"
    "contract the RESULT must satisfy; the adapter document states how the\n"
    "current worker is invoked to produce it. A future change of executing\n"
    "worker updates only the adapter, never this contract.\n"
)

PRE_CHANGE_CONTRACT_CHECKS = (
    "The validation script (5.11.1) performs these four checks:\n"
    "\n"
    "1. Every rework task appears in `rework_index`.\n"
    "2. Every ID in `covered_by_existing` already exists in `verification_index`;\n"
    "   an ID outside `verification_index` passes only through a declared\n"
    "   `scenario_renames` pair (`payload.doc_corrections`, below) that has it as\n"
    "   `to`, and only when the document diff that check 3 uses is available\n"
    "   (the feature directory and the pre-change directory both supplied, and a\n"
    "   `VERIFICATION.md` in the feature directory). Every declared pair with that\n"
    "   `to` must then have its `from` in `verification_index`, its `to` in the\n"
    "   post-change `VERIFICATION.md`, its `from` in the pre-change\n"
    "   `VERIFICATION.md` (the other side of that diff), and its `from` absent\n"
    "   from the post-change `VERIFICATION.md`. Without the diff a rename is never\n"
    "   accepted, and the rejection names the missing diff input, distinctly from\n"
    "   the rejection of an ID that no declared pair renames. An ID that is the\n"
    "   `from` of a declared pair never passes, even when it is a key of\n"
    "   `verification_index`. When the diff is available, an ID in\n"
    "   `verification_index` must also be in the post-change `VERIFICATION.md`. A\n"
    "   `VERIFICATION.md` that cannot be read as text is rejected. Every rejection\n"
    "   carries the code `rework-index`;\n"
    "   `references/rework-task-synthesis.md` Section 12 states the full rule\n"
    "   (cited, not restated).\n"
    "3. Every ID in `new_scenarios` actually exists in the `VERIFICATION.md` diff\n"
    "   (i.e. the scenario was really added, not merely claimed).\n"
    "4. If `new_scenarios` is non-empty, the same IDs also appear in the\n"
    "   `workflow_patch`'s `requirements_patch.entries.*.set.tests_append`.\n"
    "\n"
    "Check 3 depends on a supplied baseline: it establishes \"really added\" only\n"
    "by diffing the rework-planner's `VERIFICATION.md` against a baseline copy of\n"
    "that document, so it can determine newness only when both the feature\n"
    "directory and a baseline directory are supplied to the validator. Without a\n"
    "baseline, newness cannot be established from the current document alone —\n"
    "the rework-planner itself wrote it, so its mere presence there proves\n"
    "nothing.\n"
    "\n"
    "**The most-reducing tier.** At that tier `VERIFICATION.md` does not exist —\n"
    "`references/rework-task-synthesis.md` Section 8a (cited, not restated) is\n"
    "the owning statement of which route into rework applies there and why. From\n"
    "this worker's side, the consequence is: the rework-planner cannot declare\n"
    "`new_scenarios` until the tier has been upgraded and a baseline\n"
    "`VERIFICATION.md` exists to extend; declaring `new_scenarios` while the\n"
    "feature directory's `VERIFICATION.md` is still absent is rejected by check 3\n"
    "fail-closed, with an error naming the absent-document case distinctly from\n"
    "the no-baseline-directory case.\n"
    "\n"
    "## `payload.shared_contract_rationale`\n"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse whitespace, so a wrapped line does not hide a phrase."""
    return re.sub(r"\s+", " ", text).strip()


def _flat(text):
    return _norm(text).casefold()


def _lines_between(text, start_heading, end_heading):
    """The lines strictly between two exact heading lines, each of which must
    occur exactly once and in this order."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.rstrip() == start_heading]
    ends = [i for i, line in enumerate(lines) if line.rstrip() == end_heading]
    if len(starts) != 1 or len(ends) != 1 or not starts[0] < ends[0]:
        raise AssertionError(
            f"expected exactly one {start_heading!r} followed by exactly one "
            f"{end_heading!r}, found {len(starts)} and {len(ends)}"
        )
    return lines[starts[0] + 1 : ends[0]]


# A list line of Section 12: a bullet, or an indented continuation of one.
LIST_LINE_RE = re.compile(r"^(?:- |  )")


def section_12_lines(text):
    return _lines_between(text, SECTION_12_HEADING, SECTION_13_HEADING)


def closing_paragraph(section_lines):
    """The text that follows the last list line of the section (its last
    bullet or indented continuation), up to the section's end. Empty when the
    section ends with its list."""
    last_list_line = -1
    for index, line in enumerate(section_lines):
        if line.strip() and LIST_LINE_RE.match(line):
            last_list_line = index
    return "\n".join(section_lines[last_list_line + 1 :]).strip()


def checks_region(text):
    return "\n".join(
        _lines_between(
            text,
            # the opening sentence is a paragraph line, not a heading, but the
            # same exact-line anchoring applies
            FOUR_CHECKS_START,
            FOUR_CHECKS_END_HEADING,
        )
    )


def numbered_item(region, number):
    """Whitespace-normalized text of list item `number.` up to the next
    numbered item (or the end of the region); '' when absent."""
    match = re.search(
        rf"^{number}\. (.*?)(?=^\d+\. |\Z)", region, re.MULTILINE | re.DOTALL
    )
    return _norm(match.group(1)) if match else ""


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


# ---------------------------------------------------------------------------
# AC-1 matchers: the closing paragraph of Section 12 (whitespace-normalized,
# case-folded). Each is a (name, pattern) pair; a matcher holds when its
# pattern is found.
# ---------------------------------------------------------------------------

SECTION_12_MATCHERS = [
    (
        "sets-are-read-from-whole-id-cells",
        r"\(the post-change set, the baseline set and the verification\.md diff\) "
        r"is read from the whole id cells of the document's scenario table only",
    ),
    (
        "id-cell-is-cited-to-the-scenario-id-rule",
        r"the id cell is defined by the scenario id rule of "
        r"`skills/plan-writing/skill\.md` \(cited, not restated here\)",
    ),
    (
        "one-rework-index-error-per-needed-file-with-no-id",
        r"when a set is needed and the `verification\.md` it comes from exists and "
        r"is read as text but yields no scenario id, the check reports one "
        r"`rework-index` error per such file",
    ),
    (
        "message-names-the-file-and-the-id-form",
        r"the message names the file, says whether it is the post-change or the "
        r"baseline document, and states that none of the id cells of its "
        r"scenario table holds a scenario id in a valid form",
    ),
    (
        "no-id-is-accepted-on-the-strength-of-such-a-set",
        r"neither a `covered_by_existing` id nor a `new_scenarios` id is accepted "
        r"on the strength of such a set",
    ),
    (
        "no-misleading-not-a-new-scenario-error",
        r"no \"is not a new verification\.md scenario\" error is reported "
        r"against it",
    ),
    (
        "a-set-no-judgement-needs-gives-no-error",
        r"a set that no judgement needs gives no error",
    ),
    (
        "absent-baseline-is-still-the-empty-set",
        r"an absent baseline `verification\.md` is still the empty set",
    ),
    (
        "unreadable-file-handling-is-unchanged",
        r"the handling of a `verification\.md` that cannot be read as text is "
        r"unchanged",
    ),
]


def matching(paragraph, pattern):
    return re.search(pattern, _flat(paragraph)) is not None


def failing_section_12_matchers(paragraph):
    return [name for name, pattern in SECTION_12_MATCHERS if not matching(paragraph, pattern)]


# ---------------------------------------------------------------------------
# AC-3 matchers: the sentence that item 3 of the four checks gains.
# ---------------------------------------------------------------------------

CONTRACT_MATCHERS = [
    (
        "cites-section-12-of-the-synthesis-document",
        r"`references/rework-task-synthesis\.md` section 12",
    ),
    (
        "names-the-whole-id-cell-reading-of-both-documents",
        r"\bpre-change\b.*\bpost-change\b.*\bwhole id cells\b",
    ),
    (
        "names-the-zero-extraction-rejection-with-its-code",
        r"\byields no scenario id\b.*\brejected\b.*`rework-index`",
    ),
    (
        "says-the-rule-is-cited-not-restated",
        r"\(cited, not restated\)",
    ),
]

# Markers of the rule's own wording in Section 12: a sentence that carries one
# of them restates the rule instead of citing it.
RESTATEMENT_MARKERS = [
    "per such file",
    "none of the id cells",
    "is not a new verification.md scenario",
    "covered_by_existing",
    "on the strength of",
]


def restates_the_rule(text):
    lowered = _flat(text)
    return [marker for marker in RESTATEMENT_MARKERS if marker in lowered]


def failing_contract_matchers(added_text):
    return [
        name for name, pattern in CONTRACT_MATCHERS if not matching(added_text, pattern)
    ]


def added_to_item_three(region, base_region):
    """The text item 3 holds beyond the base revision's item 3, or None when
    item 3 no longer starts with the base text unchanged."""
    base_item = numbered_item(base_region, 3)
    item = numbered_item(region, 3)
    if not base_item or not item.startswith(base_item):
        return None
    return item[len(base_item) :].strip()


# Added text must hold no hyphen-less scenario ID (NFR5), no absolute path and
# no URL.
HYPHENLESS_ID_RE = re.compile(r"(?<![A-Za-z0-9-])TS\d+")
ABSOLUTE_PATH_RE = re.compile(r"(?<![\w.`])/(?:home|Users|tmp|var|etc|usr)/")
URL_RE = re.compile(r"https?://|www\.", re.I)


def forbidden_content(text):
    found = []
    if HYPHENLESS_ID_RE.search(text):
        found.append("hyphen-less scenario ID")
    if ABSOLUTE_PATH_RE.search(text):
        found.append("absolute path")
    if URL_RE.search(text):
        found.append("URL")
    return found


# ---------------------------------------------------------------------------
# AC-1: Section 12 of rework-task-synthesis.md
# ---------------------------------------------------------------------------


class TestAc1Section12ClosingParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SYNTHESIS_PATH)
        cls.lines = section_12_lines(cls.text)
        cls.paragraph = closing_paragraph(cls.lines)

    def test_ac1_section_12_ends_with_a_closing_paragraph(self):
        self.assertTrue(self.paragraph, "Section 12 has no text after its list")

    def test_ac1_closing_paragraph_is_one_block_and_not_a_list_item(self):
        self.assertNotIn("\n\n", self.paragraph)
        for line in self.paragraph.splitlines():
            with self.subTest(line=line[:40]):
                self.assertIsNone(LIST_LINE_RE.match(line))

    def test_ac1_every_statement_of_the_paragraph_is_present(self):
        self.assertEqual(failing_section_12_matchers(self.paragraph), [])

    def test_ac1_paragraph_holds_no_hyphenless_id_absolute_path_or_url(self):
        self.assertEqual(forbidden_content(self.paragraph), [])

    def test_ac1_negative_proof_pre_change_section_12_has_no_closing_paragraph(self):
        pre_lines = section_12_lines(PRE_CHANGE_SYNTHESIS_SECTIONS)
        self.assertEqual(closing_paragraph(pre_lines), "")

    def test_ac1_negative_proof_every_matcher_rejects_the_pre_change_section(self):
        pre_paragraph = closing_paragraph(section_12_lines(PRE_CHANGE_SYNTHESIS_SECTIONS))
        self.assertEqual(
            failing_section_12_matchers(pre_paragraph),
            [name for name, _ in SECTION_12_MATCHERS],
        )

    def test_ac1_negative_proof_every_matcher_rejects_the_pre_change_text_as_a_whole(self):
        # The base Section 12 as one string: no matcher is satisfied by the
        # list that is already there, so none is vacuous against it.
        for name, pattern in SECTION_12_MATCHERS:
            with self.subTest(matcher=name):
                self.assertFalse(matching(PRE_CHANGE_SYNTHESIS_SECTIONS, pattern))

    def test_ac1_negative_proof_each_matcher_needs_its_own_phrase(self):
        for name, pattern in SECTION_12_MATCHERS:
            with self.subTest(matcher=name):
                found = re.search(pattern, _flat(self.paragraph))
                self.assertIsNotNone(found)
                flat = _flat(self.paragraph)
                without = flat[: found.start()] + flat[found.end() :]
                self.assertIn(name, failing_section_12_matchers(without))

    def test_ac1_negative_proof_the_code_of_the_zero_extraction_error_is_rework_index(self):
        # The planner-side check has its own code; the two must not be mixed.
        mutated = self.paragraph.replace("`rework-index`", "`scenario-id-form`")
        self.assertNotEqual(mutated, self.paragraph)
        self.assertEqual(
            failing_section_12_matchers(mutated),
            ["one-rework-index-error-per-needed-file-with-no-id"],
        )

    def test_ac1_negative_proof_whole_cells_are_required(self):
        mutated = _norm(self.paragraph).replace("the whole ID cells", "the ID cells")
        self.assertNotEqual(mutated, _norm(self.paragraph))
        self.assertEqual(
            failing_section_12_matchers(mutated), ["sets-are-read-from-whole-id-cells"]
        )

    def test_ac1_negative_proof_the_content_check_finds_each_forbidden_kind(self):
        # Forged text; the hyphen-less ID is assembled so that this module
        # itself holds none.
        hyphenless = "TS" + "13"
        self.assertEqual(
            forbidden_content(f"see {hyphenless} here"), ["hyphen-less scenario ID"]
        )
        self.assertEqual(forbidden_content("see /home/user/x.md"), ["absolute path"])
        self.assertEqual(forbidden_content("see https://example.com"), ["URL"])
        self.assertEqual(forbidden_content("see TS-13 and `TS-8-T3`"), [])


# ---------------------------------------------------------------------------
# AC-3: check 3 of rework-planner-contract.md
# ---------------------------------------------------------------------------


class TestAc3CheckThreeCitation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.region = checks_region(cls.text)
        cls.base_region = checks_region(PRE_CHANGE_CONTRACT_CHECKS)
        cls.added = added_to_item_three(cls.region, cls.base_region)

    def test_ac3_item_three_keeps_its_base_text_and_gains_text(self):
        self.assertIsNotNone(self.added, "item 3 no longer starts with its base text")
        self.assertTrue(self.added, "item 3 gained no text")

    def test_ac3_item_three_gains_exactly_one_sentence(self):
        self.assertEqual(len(sentences(self.added)), 1, self.added)

    def test_ac3_the_sentence_cites_section_12_for_both_rules(self):
        self.assertEqual(failing_contract_matchers(self.added), [])

    def test_ac3_the_sentence_cites_and_does_not_restate_the_rule(self):
        self.assertEqual(restates_the_rule(self.added), [])

    def test_ac3_the_sentence_holds_no_hyphenless_id_absolute_path_or_url(self):
        self.assertEqual(forbidden_content(self.added), [])

    def test_ac3_the_region_still_holds_exactly_four_numbered_items(self):
        self.assertEqual(re.findall(r"^(\d+)\. ", self.region, re.MULTILINE), list("1234"))

    def test_ac3_negative_proof_pre_change_item_three_has_no_such_sentence(self):
        added = added_to_item_three(self.base_region, self.base_region)
        self.assertEqual(added, "")
        self.assertEqual(
            failing_contract_matchers(added), [name for name, _ in CONTRACT_MATCHERS]
        )
        self.assertEqual(len(sentences(added)), 0)

    def test_ac3_negative_proof_every_matcher_rejects_the_pre_change_item_three(self):
        # Matchers are applied to the text item 3 gains, not to the whole
        # region: item 2 already cites Section 12 for its own rule, and a
        # matcher over the region would be satisfied by that citation.
        base_item_three = numbered_item(self.base_region, 3)
        self.assertTrue(base_item_three)
        for name, pattern in CONTRACT_MATCHERS:
            with self.subTest(matcher=name):
                self.assertFalse(matching(base_item_three, pattern))

    def test_ac3_negative_proof_the_citation_in_item_two_is_not_the_new_sentence(self):
        item_two = numbered_item(self.base_region, 2)
        self.assertIn("section 12", _flat(item_two))
        self.assertIn("(cited, not restated)", _flat(item_two))
        self.assertEqual(
            failing_contract_matchers(item_two),
            [
                "names-the-whole-id-cell-reading-of-both-documents",
                "names-the-zero-extraction-rejection-with-its-code",
            ],
        )

    def test_ac3_negative_proof_each_matcher_needs_its_own_phrase(self):
        for name, pattern in CONTRACT_MATCHERS:
            with self.subTest(matcher=name):
                flat = _flat(self.added)
                found = re.search(pattern, flat)
                self.assertIsNotNone(found)
                without = flat[: found.start()] + flat[found.end() :]
                self.assertIn(name, failing_contract_matchers(without))

    def test_ac3_negative_proof_a_changed_base_item_is_detected(self):
        changed = self.region.replace("really added", "added", 1)
        self.assertNotEqual(changed, self.region)
        self.assertIsNone(added_to_item_three(changed, self.base_region))

    def test_ac3_negative_proof_a_restating_sentence_is_detected(self):
        forged = (
            "When a set is needed and its VERIFICATION.md yields no scenario ID, "
            "the check reports one `rework-index` error per such file, and none "
            "of the ID cells of its scenario table holds a scenario ID in a "
            "valid form."
        )
        self.assertEqual(
            restates_the_rule(forged), ["per such file", "none of the id cells"]
        )

    def test_ac3_negative_proof_a_second_sentence_is_detected(self):
        forged = "The first sentence cites Section 12. A second sentence follows it."
        self.assertEqual(len(sentences(forged)), 2)


# ---------------------------------------------------------------------------
# AC-5: module hygiene.
# ---------------------------------------------------------------------------


class TestAc5ModuleHygiene(unittest.TestCase):
    def test_ac5_module_imports_the_standard_library_only(self):
        tree = ast.parse(_read(Path(__file__).resolve()))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(imported - set(sys.stdlib_module_names), set())

    def test_ac5_negative_proof_a_third_party_import_would_be_detected(self):
        tree = ast.parse("import yaml\nfrom pathlib import Path\n")
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(imported - set(sys.stdlib_module_names), {"yaml"})

    def test_ac5_both_documents_exist_and_are_non_empty(self):
        for path in (SYNTHESIS_PATH, CONTRACT_PATH):
            with self.subTest(path=path.name):
                self.assertTrue(_read(path).strip())

    def test_ac5_samples_are_the_base_text_of_the_anchored_regions(self):
        self.assertTrue(section_12_lines(PRE_CHANGE_SYNTHESIS_SECTIONS))
        self.assertEqual(
            re.findall(r"^(\d+)\. ", checks_region(PRE_CHANGE_CONTRACT_CHECKS), re.MULTILINE),
            list("1234"),
        )


if __name__ == "__main__":
    unittest.main()
