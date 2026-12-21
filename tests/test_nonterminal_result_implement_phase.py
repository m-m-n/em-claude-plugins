"""Tests for task0003 (batch-nonterminal-turn-result): the implement phase's
batch launch-turn and wake-turn ends point at the structured-result SSOT's
non-terminal result instead of the marker line, in
`em-workflow/references/implement-phase.md`.

Covers task0003 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0003.md):

- AC-1 (FR4, TS-3): in I.2.a's "End the turn" paragraph and in I.2.b's
  "Batch mode" paragraph, the `--batch` sentence states that the turn's
  final assistant message is the result `references/batch-terminal-line.md`
  defines under `## Result on a non-terminal turn` and nothing else. Each
  holds exactly once in its region, and neither region names the marker
  line or `batch-mode.md`.
- AC-2 (FR4, NFR3): I.2.b's "Batch mode" paragraph keeps its pinned opening
  verbatim (raw text, line break included), keeps the withheld and the
  unchanged lists, and states for the I.3 branch that no non-terminal
  result is emitted because the turn does not end there.
  `implement-phase.md` contains no literal that IMPLEMENTATION.md's SC3
  forbids in a wiring document.

Cross-task safety: this module asserts only this document's own citation
(IMPLEMENTATION.md SC2); it never reads `batch-terminal-line.md`, so it does
not depend on whether another task's edit has merged into this worktree.
Every literal is re-declared locally; nothing is imported from another test
module.

Matcher -> negative-proof inventory (each matcher carries a negative proof
over a forged document built from the real pre-change wording, and a
non-vacuity guard showing it accepts the live text):

- `_nonterminal_turn_citations` / `_region_cites_result_once`
  (the `--batch` turn-end citation, once per region, no marker line, no
  `batch-mode.md`): negative proof is
  `TestCitationMatcherCanFail.test_rejects_pre_change_marker_line_sentence_in_either_region`
  and `test_rejects_a_region_that_still_names_the_marker_line`; non-vacuity
  guard is `test_accepts_well_formed_forged_regions` and
  `test_forged_pre_change_regions_are_real_slices_of_the_same_anchors`.
- `_i3_branch_states_no_result` (the I.3 branch of I.2.b's Batch mode
  paragraph): negative proof is
  `TestI3BranchMatcherCanFail.test_rejects_pre_change_i3_branch`; non-vacuity
  guard is `test_accepts_well_formed_forged_i3_branch`.
- `_sc3_literal_violations` (whole-file SC3 literal absence): negative proof
  is `TestSc3MatcherCanFail.test_flags_each_forbidden_literal`; non-vacuity
  guard is `test_forged_clean_text_is_not_flagged`.
- The raw opening literal and the withheld / unchanged lists are retention
  pins over unchanged wording, exempt from a negative proof.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"

# --- AC-1 literals (IMPLEMENTATION.md SC2: the citation form). ---

SSOT_PATH_CITATION = "references/batch-terminal-line.md"
SSOT_HEADING_CITATION = "## Result on a non-terminal turn"
# emit-batch-result-script/task0004 (FR6, FR7): the turn-end sentence names
# the output of `scripts/emit-batch-result.py`; the stop point is chosen by
# the first-match rule of `## Result on a non-terminal turn` (I.2.a) or is
# `wake` (I.2.b).
SCRIPT_CITATION = "scripts/emit-batch-result.py"
NONTERMINAL_RESULT_TURN_RE = re.compile(
    r"[Ii]n a `--batch` run,? .{0,200}?this (?:wake )?turn's final assistant "
    r"message is the `scripts/emit-batch-result\.py` output with "
    r".{0,250}?and nothing else"
)
I2A_STOP_POINT_PHRASE = (
    "output with the stop point that the first-match rule of "
    "`references/batch-terminal-line.md`'s `## Result on a non-terminal turn` "
    "selects (`launch`, or `wake` for a wake turn that re-enters I.2.a), and "
    "nothing else."
)
I2B_STOP_POINT_PHRASE = "output with stop point `wake` and nothing else:"
# The retired shape (base commit of emit-batch-result-script): the turn's
# final message "is the result `references/batch-terminal-line.md` defines
# under `## Result on a non-terminal turn`". Kept to prove the retargeted
# matcher rejects it and that neither region still says it.
BASE_RESULT_SENTENCE_RE = re.compile(
    r"[Ii]n a `--batch` run,? .{0,200}?this (?:wake )?turn's final assistant "
    r"message is the result `references/batch-terminal-line\.md` defines "
    r"under `## Result on a non-terminal turn` and nothing else"
)
MARKER_LINE_TERM = "marker line"
BATCH_MODE_DOCUMENT = "batch-mode.md"

# --- AC-2 literals. ---

# Raw text: the opening is pinned by other modules as a raw literal, line
# break after "re-enters" included, up to and including the dash.
BATCH_MODE_PARAGRAPH_OPENING_RAW = (
    "**Batch mode**: in a `--batch` run, this applies only when step 5 "
    "re-enters\nthe launch phase (I.2.a) and ends the turn again —"
)
BATCH_MODE_PARAGRAPH_LABEL = "**Batch mode**: in a `--batch` run"
WITHHELD_LIST_PHRASE = (
    "step 1's reconcile enumeration, step 4's cleanup listing and step 5's "
    "refill narration are withheld from the main context"
)
UNCHANGED_LIST_PHRASE = (
    "while the reconcile itself, the wake commit in step 3, the journal it "
    "records against, the worktree cleanup in step 4 and step 5's re-entry "
    "into I.2.a are unchanged"
)
I3_BRANCH_RE = re.compile(
    r"If instead every task is now `merged` and step 5 proceeds to Step "
    r"I\.3, this turn has not reached a terminal state and does not end "
    r"here, so no non-terminal result is emitted for this turn; execution "
    r"continues into Step I\.3 and beyond, with output suppression still "
    r"applying to this wake turn's own steps 1/4/5 narration as above\."
)

# --- IMPLEMENTATION.md SC3: what a wiring document never contains. ---

SC3_STATE_LITERAL = "phase_done"
SC3_REASON_CODES = (
    "step_stuck",
    "step_needs_intervention",
    "workflow_yaml_unparseable",
    "git_setup_aborted",
    "gate_fail_closed",
    "gate_option_unavailable",
    "implement_task_failed",
    "verify_rework_cap_reached",
    "completion_aborted",
    "feature_resolution_aborted",
    "docs_commit_conflict_aborted",
    "context_budget_reached",
    "no_work_required",
    "unmapped_stop",
)
SC3_SENTINEL = "no-step"
SC3_SHAPES = ("state=", "step=", "reason=")
SC3_KEY_TOKENS = (
    "`state`",
    "`step`",
    "`reason`",
    "`detail`",
    "`feature`",
    "`branch`",
    "`pr_url`",
    "`resume_conditions`",
)
SC3_PREFIXES = ("EM_WORKFLOW_TERMINAL:", "EM_WORKFLOW_PROGRESS:")

# --- Verbatim pre-change wording, captured from the base revision of the
# document by script (`git show <base>:em-workflow/references/implement-phase.md`),
# not paraphrased. ---

PRE_CHANGE_I2A_END_THE_TURN = (
    "**End the turn** after the launch-state commit, or after its omission when\n"
    "the write set is empty — no polling, no synchronous wait. In a `--batch`\n"
    "run, this turn's final assistant message is the marker line\n"
    "`references/batch-mode.md` defines and nothing else."
)
PRE_CHANGE_I2B_BATCH_MODE_PARAGRAPH = (
    "**Batch mode**: in a `--batch` run, this applies only when step 5 re-enters\n"
    "the launch phase (I.2.a) and ends the turn again — in that case, this wake\n"
    "turn's final assistant message is the marker line `references/batch-mode.md`\n"
    "defines and nothing else: step 1's reconcile enumeration, step 4's cleanup\n"
    "listing and step 5's refill narration are withheld from the main context,\n"
    "while the reconcile itself, the wake commit in step 3, the journal it\n"
    "records against, the worktree cleanup in step 4 and step 5's re-entry into\n"
    "I.2.a are unchanged. If instead every task is now `merged` and step 5\n"
    "proceeds to Step I.3, this turn has not reached a terminal state and does\n"
    "not end here, so the marker line is not emitted; execution continues into\n"
    "Step I.3 and beyond, with output suppression still applying to this wake\n"
    "turn's own steps 1/4/5 narration as above."
)
PRE_CHANGE_I3_BRANCH = (
    "If instead every task is now `merged` and step 5 proceeds to Step I.3, "
    "this turn has not reached a terminal state and does not end here, so "
    "the marker line is not emitted; execution continues into Step I.3 and "
    "beyond, with output suppression still applying to this wake turn's own "
    "steps 1/4/5 narration as above."
)

# Wording of the two regions at the base commit of emit-batch-result-script
# (the result defined by `## Result on a non-terminal turn`), verbatim.
BASE_I2A_END_THE_TURN = (
    "**End the turn** after the launch-state commit, or after its omission when\n"
    "the write set is empty — no polling, no synchronous wait. In a `--batch`\n"
    "run, this turn's final assistant message is the result\n"
    "`references/batch-terminal-line.md` defines under\n"
    "`## Result on a non-terminal turn` and nothing else."
)
BASE_I2B_BATCH_MODE_PARAGRAPH = (
    "**Batch mode**: in a `--batch` run, this applies only when step 5 re-enters\n"
    "the launch phase (I.2.a) and ends the turn again — in that case, this wake\n"
    "turn's final assistant message is the result\n"
    "`references/batch-terminal-line.md` defines under\n"
    "`## Result on a non-terminal turn` and nothing else: step 1's reconcile\n"
    "enumeration, step 4's cleanup listing and step 5's refill narration are\n"
    "withheld from the main context, while the reconcile itself, the wake\n"
    "commit in step 3, the journal it records against, the worktree cleanup in\n"
    "step 4 and step 5's re-entry into I.2.a are unchanged. If instead every\n"
    "task is now `merged` and step 5 proceeds to Step I.3, this turn has not\n"
    "reached a terminal state and does not end here, so no non-terminal result\n"
    "is emitted for this turn; execution continues into Step I.3 and beyond,\n"
    "with output suppression still applying to this wake turn's own steps\n"
    "1/4/5 narration as above."
)

# Well-formed forged wording that carries the new citation.
FORGED_I2A_END_THE_TURN = (
    "**End the turn** after the launch-state commit, or after its omission when\n"
    "the write set is empty — no polling, no synchronous wait. In a `--batch`\n"
    "run, this turn's final assistant message is the\n"
    "`scripts/emit-batch-result.py` output with the stop point that the\n"
    "first-match rule of `references/batch-terminal-line.md`'s\n"
    "`## Result on a non-terminal turn` selects (`launch`, or `wake` for a wake\n"
    "turn that re-enters I.2.a), and nothing else."
)
FORGED_I2B_BATCH_MODE_PARAGRAPH = (
    "**Batch mode**: in a `--batch` run, this applies only when step 5 re-enters\n"
    "the launch phase (I.2.a) and ends the turn again — in that case, this wake\n"
    "turn's final assistant message is the `scripts/emit-batch-result.py` output\n"
    "with stop point `wake` and nothing else: step 1's reconcile\n"
    "enumeration, step 4's cleanup listing and step 5's refill narration are\n"
    "withheld from the main context, while the reconcile itself, the wake\n"
    "commit in step 3, the journal it records against, the worktree cleanup in\n"
    "step 4 and step 5's re-entry into I.2.a are unchanged. If instead every\n"
    "task is now `merged` and step 5 proceeds to Step I.3, this turn has not\n"
    "reached a terminal state and does not end here, so no non-terminal result\n"
    "is emitted for this turn; execution continues into Step I.3 and beyond,\n"
    "with output suppression still applying to this wake turn's own steps\n"
    "1/4/5 narration as above."
)

# Anchors present in the pre-change wording, in the forged wording and in the
# live document, so a rejection is never a slicing or fixture defect.
I2A_NON_VACUITY_ANCHOR = (
    "**End the turn** after the launch-state commit, or after its omission "
    "when the write set is empty"
)
I2B_NON_VACUITY_ANCHOR = (
    "this applies only when step 5 re-enters the launch phase (I.2.a) and "
    "ends the turn again"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse hard line wraps to single spaces, so a prose matcher never
    depends on where a line happens to wrap."""
    return re.sub(r"\s+", " ", text).strip()


def _slice(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _i2a_region(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _i2b_region(text):
    return _slice(text, I2B_HEADING, I2C_HEADING)


def _forged_document(i2a_body, i2b_body):
    """A minimal document with the three headings the module slices on."""
    return (
        f"{I2A_HEADING}\n\n{i2a_body}\n\n"
        f"{I2B_HEADING}\n\n{i2b_body}\n\n"
        f"{I2C_HEADING}\n\nplaceholder\n"
    )


# ---------------------------------------------------------------------------
# Matchers
# ---------------------------------------------------------------------------


def _nonterminal_turn_citations(region):
    """AC-1 matcher: every `--batch` sentence of the region that states the
    turn's final assistant message is the SSOT's non-terminal result and
    nothing else."""
    return NONTERMINAL_RESULT_TURN_RE.findall(_normalize_ws(region))


def _region_cites_result_once(region):
    """AC-1 matcher: the citation holds exactly once, and the region names
    neither the marker line nor `batch-mode.md`."""
    normalized = _normalize_ws(region)
    return (
        len(_nonterminal_turn_citations(region)) == 1
        and MARKER_LINE_TERM not in normalized
        and BATCH_MODE_DOCUMENT not in normalized
    )


def _i2a_names_first_match_stop_point(region):
    """AC-3 matcher (I.2.a): the `--batch` sentence names the script output
    with the stop point chosen by the first-match rule of
    `## Result on a non-terminal turn`."""
    return I2A_STOP_POINT_PHRASE in _normalize_ws(region)


def _i2b_names_stop_point_wake(region):
    """AC-3 matcher (I.2.b): the batch paragraph names stop point `wake`."""
    return I2B_STOP_POINT_PHRASE in _normalize_ws(region)


def _cites_section_as_format_definition(region):
    """AC-3 matcher: the region still says the turn's final message is the
    result that `## Result on a non-terminal turn` defines (the retired
    shape: the section as the definition of the result's format)."""
    return bool(BASE_RESULT_SENTENCE_RE.search(_normalize_ws(region)))


def _i3_branch_states_no_result(region):
    """AC-2 matcher: the I.3 branch states no non-terminal result is
    emitted for the turn because the turn does not end there."""
    return bool(I3_BRANCH_RE.search(_normalize_ws(region)))


def _sc3_literal_violations(text):
    """IMPLEMENTATION.md SC3: the forbidden literals found in `text`."""
    violations = []
    if SC3_STATE_LITERAL in text:
        violations.append(SC3_STATE_LITERAL)
    for code in SC3_REASON_CODES:
        if code in text:
            violations.append(code)
    if SC3_SENTINEL in text:
        violations.append(SC3_SENTINEL)
    for shape in SC3_SHAPES:
        if shape in text:
            violations.append(shape)
    if all(token in text for token in SC3_KEY_TOKENS):
        violations.append("all eight key tokens")
    for prefix in SC3_PREFIXES:
        if prefix in text:
            violations.append(prefix)
    return violations


# ---------------------------------------------------------------------------
# AC-1: the two turn-end sentences
# ---------------------------------------------------------------------------


class TestAC1TurnEndSentences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.i2a = _i2a_region(text)
        cls.i2b = _i2b_region(text)

    def test_i2a_end_the_turn_cites_the_result_exactly_once(self):
        self.assertEqual(len(_nonterminal_turn_citations(self.i2a)), 1, self.i2a)

    def test_i2b_batch_mode_paragraph_cites_the_result_exactly_once(self):
        self.assertEqual(len(_nonterminal_turn_citations(self.i2b)), 1, self.i2b)

    def test_i2a_citation_sits_in_the_end_the_turn_paragraph(self):
        normalized = _normalize_ws(self.i2a)
        end_idx = normalized.index("**End the turn**")
        match = NONTERMINAL_RESULT_TURN_RE.search(normalized)
        self.assertIsNotNone(match)
        self.assertLess(end_idx, match.start())

    def test_i2b_citation_sits_in_the_batch_mode_paragraph(self):
        normalized = _normalize_ws(self.i2b)
        label_idx = normalized.index(BATCH_MODE_PARAGRAPH_LABEL)
        match = NONTERMINAL_RESULT_TURN_RE.search(normalized)
        self.assertIsNotNone(match)
        self.assertLess(label_idx, match.start())

    def test_i2a_end_the_turn_keeps_its_first_sentence(self):
        self.assertIn(
            "**End the turn** after the launch-state commit, or after its "
            "omission when the write set is empty — no polling, no "
            "synchronous wait.",
            _normalize_ws(self.i2a),
        )

    def test_neither_region_names_the_marker_line(self):
        for name, region in (("I.2.a", self.i2a), ("I.2.b", self.i2b)):
            with self.subTest(region=name):
                self.assertNotIn(MARKER_LINE_TERM, _normalize_ws(region))

    def test_neither_region_names_batch_mode_as_the_owner_of_the_message(self):
        for name, region in (("I.2.a", self.i2a), ("I.2.b", self.i2b)):
            with self.subTest(region=name):
                self.assertNotIn(BATCH_MODE_DOCUMENT, region)

    def test_each_region_matches_the_combined_matcher(self):
        self.assertTrue(_region_cites_result_once(self.i2a))
        self.assertTrue(_region_cites_result_once(self.i2b))

    def test_i2a_names_the_script_output_with_the_first_match_stop_point(self):
        self.assertTrue(_i2a_names_first_match_stop_point(self.i2a), self.i2a)

    def test_i2b_names_the_script_output_with_stop_point_wake(self):
        self.assertTrue(_i2b_names_stop_point_wake(self.i2b), self.i2b)

    def test_each_region_names_the_script(self):
        for name, region in (("I.2.a", self.i2a), ("I.2.b", self.i2b)):
            with self.subTest(region=name):
                self.assertEqual(
                    _normalize_ws(region).count(f"`{SCRIPT_CITATION}`"), 1
                )

    def test_neither_region_cites_the_section_as_the_format_definition(self):
        for name, region in (("I.2.a", self.i2a), ("I.2.b", self.i2b)):
            with self.subTest(region=name):
                self.assertFalse(_cites_section_as_format_definition(region))
                self.assertNotIn(
                    "defines under `## Result on a non-terminal turn`",
                    _normalize_ws(region),
                )

    def test_i2a_cites_the_section_only_as_the_first_match_rule(self):
        normalized = _normalize_ws(self.i2a)
        self.assertIn(
            "the first-match rule of `references/batch-terminal-line.md`'s "
            "`## Result on a non-terminal turn`",
            normalized,
        )
        self.assertEqual(normalized.count(SSOT_HEADING_CITATION), 1)

    def test_i2b_batch_paragraph_does_not_cite_the_section(self):
        self.assertNotIn(SSOT_HEADING_CITATION, _normalize_ws(self.i2b))


class TestCitationMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for the AC-1 matchers."""

    def test_forged_pre_change_regions_are_real_slices_of_the_same_anchors(self):
        # Non-vacuity guard: the forged pre-change wording carries the same
        # anchors as the live document, so a rejection below is about the
        # marker-line sentence and not about a slicing or fixture defect.
        live = _read()
        forged = _forged_document(
            PRE_CHANGE_I2A_END_THE_TURN, PRE_CHANGE_I2B_BATCH_MODE_PARAGRAPH
        )
        for anchor, live_region, forged_region in (
            (I2A_NON_VACUITY_ANCHOR, _i2a_region(live), _i2a_region(forged)),
            (I2B_NON_VACUITY_ANCHOR, _i2b_region(live), _i2b_region(forged)),
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, _normalize_ws(live_region))
                self.assertIn(anchor, _normalize_ws(forged_region))

    def test_rejects_pre_change_marker_line_sentence_in_either_region(self):
        forged = _forged_document(
            PRE_CHANGE_I2A_END_THE_TURN, PRE_CHANGE_I2B_BATCH_MODE_PARAGRAPH
        )
        for name, region in (
            ("I.2.a", _i2a_region(forged)),
            ("I.2.b", _i2b_region(forged)),
        ):
            with self.subTest(region=name):
                self.assertEqual(_nonterminal_turn_citations(region), [])
                self.assertFalse(_region_cites_result_once(region))

    def test_rejects_a_forged_document_with_the_pre_change_wording_in_one_region(
        self,
    ):
        only_i2a_changed = _forged_document(
            PRE_CHANGE_I2A_END_THE_TURN, FORGED_I2B_BATCH_MODE_PARAGRAPH
        )
        only_i2b_changed = _forged_document(
            FORGED_I2A_END_THE_TURN, PRE_CHANGE_I2B_BATCH_MODE_PARAGRAPH
        )
        self.assertFalse(_region_cites_result_once(_i2a_region(only_i2a_changed)))
        self.assertTrue(_region_cites_result_once(_i2b_region(only_i2a_changed)))
        self.assertTrue(_region_cites_result_once(_i2a_region(only_i2b_changed)))
        self.assertFalse(_region_cites_result_once(_i2b_region(only_i2b_changed)))

    def test_rejects_a_region_that_still_names_the_marker_line(self):
        forged = _forged_document(
            FORGED_I2A_END_THE_TURN
            + "\nThe marker line stays out of this turn.",
            FORGED_I2B_BATCH_MODE_PARAGRAPH,
        )
        self.assertFalse(_region_cites_result_once(_i2a_region(forged)))

    def test_rejects_a_region_that_names_batch_mode_as_the_owner(self):
        forged = _forged_document(
            FORGED_I2A_END_THE_TURN
            + "\n`references/batch-mode.md` owns what such a turn emits.",
            FORGED_I2B_BATCH_MODE_PARAGRAPH,
        )
        self.assertFalse(_region_cites_result_once(_i2a_region(forged)))

    def test_rejects_a_region_that_cites_the_result_twice(self):
        forged = _forged_document(
            FORGED_I2A_END_THE_TURN + "\n" + FORGED_I2A_END_THE_TURN,
            FORGED_I2B_BATCH_MODE_PARAGRAPH,
        )
        self.assertFalse(_region_cites_result_once(_i2a_region(forged)))

    def test_rejects_a_citation_without_and_nothing_else(self):
        edited = FORGED_I2A_END_THE_TURN.replace(" and nothing else", "")
        self.assertNotEqual(edited, FORGED_I2A_END_THE_TURN)
        forged = _forged_document(edited, FORGED_I2B_BATCH_MODE_PARAGRAPH)
        self.assertFalse(_region_cites_result_once(_i2a_region(forged)))

    def test_rejects_a_citation_without_the_heading_citation(self):
        # Retargeted by emit-batch-result-script/task0004 (name kept): the
        # I.2.a sentence must still name the first-match rule of the
        # `## Result on a non-terminal turn` section as the place where the
        # stop point is chosen.
        edited = FORGED_I2A_END_THE_TURN.replace(
            "the stop point that the\nfirst-match rule of "
            "`references/batch-terminal-line.md`'s\n"
            "`## Result on a non-terminal turn` selects (`launch`, or `wake` for a "
            "wake\nturn that re-enters I.2.a)",
            "the stop point",
        )
        self.assertNotEqual(edited, FORGED_I2A_END_THE_TURN)
        forged = _forged_document(edited, FORGED_I2B_BATCH_MODE_PARAGRAPH)
        self.assertFalse(_i2a_names_first_match_stop_point(_i2a_region(forged)))

    def test_base_wording_is_real_slice_of_the_same_anchors(self):
        # Non-vacuity guard: the base wording carries the anchors of the live
        # document, so a rejection below is about the retired sentence.
        forged = _forged_document(BASE_I2A_END_THE_TURN, BASE_I2B_BATCH_MODE_PARAGRAPH)
        live = _read()
        for anchor, live_region, forged_region in (
            (I2A_NON_VACUITY_ANCHOR, _i2a_region(live), _i2a_region(forged)),
            (I2B_NON_VACUITY_ANCHOR, _i2b_region(live), _i2b_region(forged)),
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, _normalize_ws(live_region))
                self.assertIn(anchor, _normalize_ws(forged_region))

    def test_rejects_the_base_wording_in_either_region(self):
        forged = _forged_document(BASE_I2A_END_THE_TURN, BASE_I2B_BATCH_MODE_PARAGRAPH)
        for name, region in (
            ("I.2.a", _i2a_region(forged)),
            ("I.2.b", _i2b_region(forged)),
        ):
            with self.subTest(region=name):
                self.assertEqual(_nonterminal_turn_citations(region), [])
                self.assertFalse(_region_cites_result_once(region))
                self.assertTrue(_cites_section_as_format_definition(region))
        self.assertFalse(_i2a_names_first_match_stop_point(_i2a_region(forged)))
        self.assertFalse(_i2b_names_stop_point_wake(_i2b_region(forged)))

    def test_accepts_the_well_formed_forged_regions_for_the_stop_points(self):
        forged = _forged_document(
            FORGED_I2A_END_THE_TURN, FORGED_I2B_BATCH_MODE_PARAGRAPH
        )
        self.assertTrue(_i2a_names_first_match_stop_point(_i2a_region(forged)))
        self.assertTrue(_i2b_names_stop_point_wake(_i2b_region(forged)))
        self.assertFalse(_cites_section_as_format_definition(_i2a_region(forged)))
        self.assertFalse(_cites_section_as_format_definition(_i2b_region(forged)))

    def test_rejects_an_i2b_paragraph_without_stop_point_wake(self):
        edited = FORGED_I2B_BATCH_MODE_PARAGRAPH.replace(
            "with stop point `wake` and nothing else", "and nothing else"
        )
        self.assertNotEqual(edited, FORGED_I2B_BATCH_MODE_PARAGRAPH)
        self.assertFalse(_i2b_names_stop_point_wake(edited))

    def test_accepts_well_formed_forged_regions(self):
        forged = _forged_document(
            FORGED_I2A_END_THE_TURN, FORGED_I2B_BATCH_MODE_PARAGRAPH
        )
        self.assertTrue(_region_cites_result_once(_i2a_region(forged)))
        self.assertTrue(_region_cites_result_once(_i2b_region(forged)))
        self.assertIn(SSOT_PATH_CITATION, FORGED_I2A_END_THE_TURN.replace("\n", " "))
        self.assertIn(
            SSOT_HEADING_CITATION, FORGED_I2A_END_THE_TURN.replace("\n", " ")
        )
        self.assertIn(
            f"`{SCRIPT_CITATION}`", FORGED_I2B_BATCH_MODE_PARAGRAPH.replace("\n", " ")
        )


# ---------------------------------------------------------------------------
# AC-2: the Batch mode paragraph keeps its opening, lists and I.3 branch
# ---------------------------------------------------------------------------


class TestAC2BatchModeParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.i2b_raw = _i2b_region(text)
        cls.i2b = _normalize_ws(cls.i2b_raw)

    def test_pinned_opening_is_kept_verbatim_on_raw_text(self):
        self.assertEqual(self.i2b_raw.count(BATCH_MODE_PARAGRAPH_OPENING_RAW), 1)

    def test_withheld_list_is_kept(self):
        self.assertIn(WITHHELD_LIST_PHRASE, self.i2b)

    def test_unchanged_list_is_kept(self):
        self.assertIn(UNCHANGED_LIST_PHRASE, self.i2b)

    def test_withheld_list_follows_the_citation_and_precedes_the_unchanged_list(
        self,
    ):
        citation = NONTERMINAL_RESULT_TURN_RE.search(self.i2b)
        self.assertIsNotNone(citation)
        withheld_idx = self.i2b.index(WITHHELD_LIST_PHRASE)
        unchanged_idx = self.i2b.index(UNCHANGED_LIST_PHRASE)
        self.assertLess(citation.end(), withheld_idx)
        self.assertLess(withheld_idx, unchanged_idx)

    def test_i3_branch_states_no_non_terminal_result_because_the_turn_does_not_end(
        self,
    ):
        self.assertTrue(_i3_branch_states_no_result(self.i2b), self.i2b)

    def test_i3_branch_follows_the_unchanged_list(self):
        match = I3_BRANCH_RE.search(self.i2b)
        self.assertIsNotNone(match)
        self.assertLess(self.i2b.index(UNCHANGED_LIST_PHRASE), match.start())


class TestI3BranchMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for `_i3_branch_states_no_result`."""

    def test_rejects_pre_change_i3_branch(self):
        self.assertFalse(_i3_branch_states_no_result(PRE_CHANGE_I3_BRANCH))
        # Non-vacuity: the pre-change branch shares its opening with the
        # live one, so the rejection is about the marker-line clause.
        self.assertIn(
            "this turn has not reached a terminal state and does not end here",
            PRE_CHANGE_I3_BRANCH,
        )

    def test_rejects_a_branch_that_drops_the_does_not_end_reason(self):
        normalized = _normalize_ws(FORGED_I2B_BATCH_MODE_PARAGRAPH)
        edited = normalized.replace(
            "this turn has not reached a terminal state and does not end "
            "here, so ",
            "",
        )
        self.assertNotEqual(edited, normalized)
        self.assertFalse(_i3_branch_states_no_result(edited))

    def test_accepts_well_formed_forged_i3_branch(self):
        self.assertTrue(_i3_branch_states_no_result(FORGED_I2B_BATCH_MODE_PARAGRAPH))


class TestAC2NoSc3LiteralInTheDocument(unittest.TestCase):
    def test_implement_phase_contains_no_sc3_literal(self):
        self.assertEqual(_sc3_literal_violations(_read()), [])


class TestSc3MatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for `_sc3_literal_violations`."""

    def test_forged_clean_text_is_not_flagged(self):
        self.assertEqual(
            _sc3_literal_violations(
                FORGED_I2A_END_THE_TURN + "\n" + FORGED_I2B_BATCH_MODE_PARAGRAPH
            ),
            [],
        )

    def test_flags_each_forbidden_literal(self):
        forbidden = (
            [SC3_STATE_LITERAL, SC3_SENTINEL]
            + list(SC3_REASON_CODES)
            + list(SC3_SHAPES)
            + list(SC3_PREFIXES)
        )
        for literal in forbidden:
            with self.subTest(literal=literal):
                forged = FORGED_I2A_END_THE_TURN + f"\nThe turn carries {literal}."
                self.assertEqual(_sc3_literal_violations(forged), [literal])

    def test_flags_all_eight_key_tokens_together(self):
        forged = FORGED_I2A_END_THE_TURN + "\n" + " ".join(SC3_KEY_TOKENS)
        self.assertEqual(_sc3_literal_violations(forged), ["all eight key tokens"])

    def test_does_not_flag_a_single_key_token(self):
        forged = FORGED_I2A_END_THE_TURN + "\nThe `reason` texts are data."
        self.assertEqual(_sc3_literal_violations(forged), [])


if __name__ == "__main__":
    unittest.main()
