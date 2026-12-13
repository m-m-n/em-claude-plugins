"""Document contract tests for task0002 (orphaned-infra-resume): the retry
rule that applies after the develop skill's infra auto-resume, written as one
labeled paragraph at the end of Step I.2.c of
`em-workflow/references/implement-phase.md`.

Covers task0002 Acceptance Criteria
(feature-docs/orphaned-infra-resume/tasks/task0002.md):

- AC-1: the label occurs exactly once, inside Step I.2.c, after the
  Same-cause block's last bullet and before `### Supporting cast`; the
  paragraph applies to batch runs and says the retry-consumed record in
  `tasks.{T}.notes` names the infra auto-resume round (the performed count
  read at dispatch time), citing `references/workflow-schema.md`.
- AC-2: the counting rule for an externally caused failed task, and the
  consequence after an infra auto-resume (one more automatic retry on the
  kept worktree, no `notes` edit).
- AC-3: the auto-resume does not reset `tasks.{T}.status`; the resumed phase
  does not re-derive the abort from an earlier round's records.
- AC-4: the marker check comes first and wins in every round.
- AC-5: the count advances only through the develop skill's single
  auto-resume write set; at most one automatic retry per externally caused
  task per round; the abort terminal-commit exception grants no additional
  retry; no stop reason code, no `gate_id`, no `workflow.yaml` key other
  than `tasks.{T}.notes` and `tasks.{T}.status`.
- AC-6: interactive runs are unaffected; the Same-cause block, from its
  label to its last bullet, is byte-identical to the base revision.
- AC-7: standard library only, whitespace-normalized exact-wording
  constants, a negative proof for every matcher against the base-revision
  Step I.2.c tail and against synthetic variants, and non-vacuity guards.

Region ownership (IMPLEMENTATION.md): this module reads only the new
paragraph (from its label to `### Supporting cast`) and the Same-cause block
(byte-identical to the base revision). It never slices or pins the `Batch
mode` paragraph or the Branch & Worktree Model, which another task edits.
It does not import from, and is not imported by, any other test module.

Content assertions compare against a whitespace-normalized copy of the
section, so a line-wrap choice never makes a prose assertion brittle. The
Same-cause block comparison is on the raw text, since AC-6 asks for
byte-identity.
"""

import re
import unittest
from pathlib import Path

IMPLEMENT_PHASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "em-workflow"
    / "references"
    / "implement-phase.md"
)

LABEL = "**Retry after an infra auto-resume**"
SAME_CAUSE_LABEL = "**Same-cause write rejection**"
SAME_CAUSE_LAST_BULLET = (
    "- Every failure without the marker is handled as before."
)
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast: journal, hooks, resume"
# merged-task-branch-cleanup, task0005: the "Retry of a set-aside failure"
# block of Step I.2.c sits between the Same-cause block and this module's
# paragraph. The label and the end of its last bullet anchor the adjacency pin
# below; the block itself is owned (and pinned) by
# tests/test_implement_phase_task_set_aside_docs.py.
SET_ASIDE_RETRY_LABEL = "**Retry of a set-aside failure**"
SET_ASIDE_RETRY_LAST_BULLET_END = (
    "`failure_policy.abort_failed_kind` of the output."
)

# The Same-cause block, from its label to the end of its last bullet.
# Captured verbatim; never paraphrase it. implement-queue-state-script/
# task0002 reworded it to read the queue state script's `retry_allowed`
# instead of stating the judgment, so this holds those bytes.
# workflow-transition-script/task0008 (rework round 1) reworded the Batch
# bullet so that no launch passes a marker task in `--retried` (the launch op
# writes the retry-consumed record and never overwrites the marker), so this
# holds the bytes after that edit.
BASE_SAME_CAUSE_BLOCK = """\
**Same-cause write rejection**: a failed task whose `tasks.{T}.notes`
begins with the marker that Step I.2.b step 3 writes
(`report-name-write-rejected:`) failed on a cause a retry cannot fix, so
the handling above changes for that task only, as follows. The script
reports `retry_allowed` false for such a task.

- In-flight tasks drain as before.
- Interactive: **retry** is not offered for a task whose `retry_allowed`
  is false; the other options are offered as before.
- Batch: such a task consumes no retry, so no launch passes it in
  `--retried` and no retry-consumed record is written over the marker (a launch
  that did pass it would stop with `input_invalid`, the marker kept). When no
  retry remains to dispatch and nothing is in flight, the abort phase runs; its
  single write adds no task status or notes write set, so the marker stays in
  `notes`. The stop binds as `references/batch-terminal-line.md`'s
  `## Stop point coverage` states.
- On a resume after an interruption, the marker is read from committed
  `notes`, so no automatic retry runs for that task.
- The stop report carries the target path, the rejection text and the
  resume condition: complete the final-path correction by re-running
  develop naming the feature (`references/workflow-patch.md`, section
  `## Final-path correction`; `skills/develop/SKILL.md` Step A.6).
- Every failure without the marker is handled as before."""

# Step I.2.c's tail as it stands in the base revision: the Same-cause block
# followed by the next heading. The new paragraph is absent from it.
BASE_I2C_TAIL = (
    BASE_SAME_CAUSE_BLOCK
    + "\n\n"
    + SUPPORTING_CAST_HEADING
    + "\n\n**Journal** (`journal.jsonl`, sibling of the per-task worktree "
    "directories\n"
)

# --- exact-wording constants (matched after whitespace normalization) ------

# AC-1
BATCH_ONLY = "this applies to batch runs only"
CITES_BATCH_PARAGRAPH = (
    "It qualifies two statements of the `Batch mode` paragraph above, which "
    "it cites by name"
)
CITES_RETRY_ONCE = "its auto-selected **retry**"
CITES_TRACKING = (
    "its tracking of the retry-consumed state per task in `tasks.{T}.notes`"
)
NAMES_ROUND = (
    "names the infra auto-resume round in which the retry was dispatched"
)
ROUND_IS_PERFORMED_COUNT = (
    "That round is the performed count of the infra auto-resume record in "
    "the batch block of workflow.yaml, read when the retry is dispatched"
)
SCHEMA_CITATION = (
    "`references/workflow-schema.md` owns that record's key, its meaning "
    "and its unset reading, and none of them is restated here"
)
NO_NEW_KEY = "no new workflow.yaml key appears"

# AC-2
# implement-queue-state-script/task0002: the externally caused kind is read
# from the script's `failure_policy.tasks.{T}.failed_kind`, not restated.
EXTERNALLY_CAUSED = (
    "it reads each failed task's `failure_policy.tasks.{T}.failed_kind` from "
    "a script run made without `--retry-consumed`"
)
COUNTS_ONLY_CURRENT = (
    "the automatic retry counts as consumed only when the task's record "
    "names the current performed count"
)
EARLIER_ROUND_NOT_COUNTED = (
    "A record naming an earlier count, or a record written before this rule "
    "that names no round (read as count zero), is not counted"
)
OTHER_TASKS_AS_BEFORE = (
    "For any other failed task, a record of any round counts, as before"
)
CONSEQUENCE = (
    "After an infra auto-resume (`skills/develop/SKILL.md`, the auto-resume "
    "block), the resumed phase dispatches one more automatic retry for each "
    "such task, on its kept worktree (I.2.a resume guard)"
)
NO_NOTES_EDIT = "nobody edits `tasks.{T}.notes` by hand"

# AC-3
NO_STATUS_RESET = "The auto-resume does not reset `tasks.{T}.status`"
NO_REDERIVE = (
    "It does not re-derive the abort from records of an earlier round"
)
REACHED_THROUGH_OWN_HANDLING = (
    "the task is reached through this phase's own reconcile and failure "
    "handling (Step I.2.b and this section)"
)

# AC-4
MARKER_FIRST = "The marker check comes first"
MARKER_NEVER_A_RECORD = (
    "a `notes` value beginning with `report-name-write-rejected:` is never "
    "read as a retry-consumed record, whatever text follows the marker"
)
NO_RETRY_ANY_ROUND = "That task gets no automatic retry in any round"
MARKER_UNTOUCHED = (
    "This route never removes, rewrites or ignores the marker"
)
SAME_CAUSE_UNCHANGED = (
    "the handling of the same-cause block above applies unchanged"
)

# AC-5
COUNT_ADVANCES_ONLY_THROUGH = (
    "The performed count advances only through the develop skill's single "
    "auto-resume write set (`skills/develop/SKILL.md`, the auto-resume "
    "block)"
)
AT_MOST_ONE_PER_ROUND = (
    "each externally caused task gets at most one automatic retry per "
    "round, and the cap bounds the rounds"
)
TERMINAL_COMMIT_EXCEPTION = (
    "A resume through the Branch & Worktree Model's abort terminal-commit "
    "exception does not advance the count, so it grants no additional "
    "retry, consistent with that exception"
)

# AC-6
INTERACTIVE_UNAFFECTED = "interactive runs are unaffected"

ALLOWED_BACKTICKED_KEYS = {
    "tasks.{T}.notes",
    "tasks.{T}.status",
    "notes",
}
FORBIDDEN_BACKTICKED_TOKENS = {
    "failed_kind",
    "infra_resume",
    "rounds",
    "cap",
    "batch",
    "decision",
    "routeback_failed_journal_line",
}
STOP_POINT_NAMES = (
    "implement-second-failure",
    "stop-condition",
)


# --- helpers ---------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize(text):
    """Collapse every whitespace run (line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _i2c(text):
    """Step I.2.c: from its heading to the next heading, or "" when either
    anchor is absent."""
    begin = text.find(I2C_HEADING)
    if begin == -1:
        return ""
    stop = text.find(SUPPORTING_CAST_HEADING, begin)
    if stop == -1:
        return ""
    return text[begin:stop]


def _paragraph(text):
    """The new paragraph: from its label to the Supporting cast heading,
    trailing blank lines dropped; "" when the label or the heading is
    absent."""
    begin = text.find(LABEL)
    if begin == -1:
        return ""
    stop = text.find(SUPPORTING_CAST_HEADING, begin)
    if stop == -1:
        return ""
    return text[begin:stop].rstrip("\n")


def _same_cause_block(text):
    """The Same-cause block: from its label to the end of its last bullet;
    "" when either anchor is absent."""
    begin = text.find(SAME_CAUSE_LABEL)
    if begin == -1:
        return ""
    end = text.find(SAME_CAUSE_LAST_BULLET, begin)
    if end == -1:
        return ""
    return text[begin : end + len(SAME_CAUSE_LAST_BULLET)]


# --- I.2.c-wide detectors (local copies of the discipline the suite runs) ---

_BOTH_VALUES_TOGETHER_RE = re.compile(
    r"`infra`\s*(?:/|,|\bor\b|\band\b)\s*`decision`"
    r"|`decision`\s*(?:/|,|\bor\b|\band\b)\s*`infra`"
)
_GLOSS_PAIRS = (
    ("infrastructure-caused", "decision-caused"),
    ("external-cause", "implementation-failure"),
)
_MISSING_VALUE_PHRASES = (
    "absent `failed_kind`",
    "missing `failed_kind`",
    "`failed_kind` is absent",
    "`failed_kind` is missing",
)


def _restates_definition(text):
    if _BOTH_VALUES_TOGETHER_RE.search(text):
        return True
    for pair in _GLOSS_PAIRS:
        if all(marker in text for marker in pair):
            return True
    return any(phrase in text for phrase in _MISSING_VALUE_PHRASES)


# --- matchers (each gets a negative proof in TestNegativeProofs) -----------


def _assert_scope_and_round(test, paragraph):
    """AC-1: batch only, cites the Batch mode paragraph by name, names the
    round in the record, the round is the performed count read at dispatch,
    cites workflow-schema.md, adds no workflow.yaml key."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertTrue(normalized.startswith(LABEL), "label is not the first text")
    test.assertIn(BATCH_ONLY, normalized)
    test.assertIn(CITES_BATCH_PARAGRAPH, normalized)
    test.assertIn(CITES_RETRY_ONCE, normalized)
    test.assertIn(CITES_TRACKING, normalized)
    test.assertIn(NAMES_ROUND, normalized)
    test.assertIn(ROUND_IS_PERFORMED_COUNT, normalized)
    test.assertIn(SCHEMA_CITATION, normalized)
    test.assertIn(NO_NEW_KEY, normalized)


def _assert_counting_and_consequence(test, paragraph):
    """AC-2: the counting rule for an externally caused failed task, the
    other tasks as before, and the consequence after an auto-resume."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertIn(EXTERNALLY_CAUSED, normalized)
    test.assertIn(COUNTS_ONLY_CURRENT, normalized)
    test.assertIn(EARLIER_ROUND_NOT_COUNTED, normalized)
    test.assertIn(OTHER_TASKS_AS_BEFORE, normalized)
    test.assertIn(CONSEQUENCE, normalized)
    test.assertIn(NO_NOTES_EDIT, normalized)


def _assert_status_and_rederive(test, paragraph):
    """AC-3: no status reset, no re-derivation from an earlier round."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertIn(NO_STATUS_RESET, normalized)
    test.assertIn(NO_REDERIVE, normalized)
    test.assertIn(REACHED_THROUGH_OWN_HANDLING, normalized)


def _assert_marker_first(test, paragraph):
    """AC-4: the marker check comes first, the marker is never a record, no
    retry in any round, the marker is left alone, the Same-cause handling is
    unchanged."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertIn(MARKER_FIRST, normalized)
    test.assertIn(MARKER_NEVER_A_RECORD, normalized)
    test.assertIn(NO_RETRY_ANY_ROUND, normalized)
    test.assertIn(MARKER_UNTOUCHED, normalized)
    test.assertIn(SAME_CAUSE_UNCHANGED, normalized)
    test.assertLess(
        normalized.index(MARKER_FIRST), normalized.index(MARKER_NEVER_A_RECORD)
    )


def _assert_bound(test, paragraph):
    """AC-5 (content): the count advances only through the single write
    set, one retry per round, the terminal-commit exception grants none."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertIn(COUNT_ADVANCES_ONLY_THROUGH, normalized)
    test.assertIn(AT_MOST_ONE_PER_ROUND, normalized)
    test.assertIn(TERMINAL_COMMIT_EXCEPTION, normalized)


def _assert_interactive_unaffected(test, paragraph):
    """AC-6 (content): interactive runs are unaffected."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertIn(INTERACTIVE_UNAFFECTED, normalized)


def _assert_literal_discipline(test, paragraph):
    """AC-5 (literals): no stop reason code, no gate_id, no workflow.yaml
    key beyond tasks.{T}.notes and tasks.{T}.status, no kind value
    enumeration, no gloss pair, no missing-value phrase, no unset-read
    default."""
    normalized = _normalize(paragraph)
    test.assertTrue(normalized, "no Retry after an infra auto-resume paragraph")
    test.assertNotIn("gate_id", normalized)
    for name in STOP_POINT_NAMES:
        test.assertNotIn(name, normalized)
    tokens = re.findall(r"`([^`]+)`", normalized)
    snake = [t for t in tokens if re.fullmatch(r"[a-z]+(?:_[a-z]+)+", t)]
    test.assertEqual(snake, [], "snake_case code or key in backticks")
    for token in tokens:
        test.assertNotIn(token, FORBIDDEN_BACKTICKED_TOKENS)
        if token.startswith(("tasks.", "batch.", "verify.", "implement.")):
            test.assertIn(token, ALLOWED_BACKTICKED_KEYS)
    test.assertNotIn("rounds: 0", normalized)
    test.assertNotIn("cap: 2", normalized)
    test.assertNotIn(SAME_CAUSE_LABEL, normalized)
    test.assertFalse(
        _restates_definition(normalized), "restates the failed_kind definition"
    )


# --- live document ---------------------------------------------------------


class _Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.i2c = _i2c(cls.text)
        cls.paragraph = _paragraph(cls.text)


class TestRegionsAreLocated(_Case):
    """Non-vacuity guard: every region the tests below scope to exists, and
    the constants they match are not trivially short."""

    def test_i2c_region_exists(self):
        self.assertGreater(len(self.i2c), 0)

    def test_paragraph_region_exists(self):
        self.assertGreater(len(self.paragraph), 200)

    def test_same_cause_block_region_exists(self):
        self.assertGreater(len(_same_cause_block(self.text)), 200)

    def test_base_constants_carry_their_anchors(self):
        self.assertTrue(BASE_SAME_CAUSE_BLOCK.startswith(SAME_CAUSE_LABEL))
        self.assertTrue(BASE_SAME_CAUSE_BLOCK.endswith(SAME_CAUSE_LAST_BULLET))
        self.assertNotIn(LABEL, BASE_I2C_TAIL)

    def test_every_wording_constant_is_substantial(self):
        for constant in (
            BATCH_ONLY,
            CITES_BATCH_PARAGRAPH,
            CITES_RETRY_ONCE,
            CITES_TRACKING,
            NAMES_ROUND,
            ROUND_IS_PERFORMED_COUNT,
            SCHEMA_CITATION,
            NO_NEW_KEY,
            EXTERNALLY_CAUSED,
            COUNTS_ONLY_CURRENT,
            EARLIER_ROUND_NOT_COUNTED,
            OTHER_TASKS_AS_BEFORE,
            CONSEQUENCE,
            NO_NOTES_EDIT,
            NO_STATUS_RESET,
            NO_REDERIVE,
            REACHED_THROUGH_OWN_HANDLING,
            MARKER_FIRST,
            MARKER_NEVER_A_RECORD,
            NO_RETRY_ANY_ROUND,
            MARKER_UNTOUCHED,
            SAME_CAUSE_UNCHANGED,
            COUNT_ADVANCES_ONLY_THROUGH,
            AT_MOST_ONE_PER_ROUND,
            TERMINAL_COMMIT_EXCEPTION,
            INTERACTIVE_UNAFFECTED,
        ):
            with self.subTest(constant=constant[:40]):
                self.assertGreater(len(constant), 20)


class TestAC1LabelPlacementAndRound(_Case):
    def test_label_occurs_exactly_once_in_the_document(self):
        self.assertEqual(self.text.count(LABEL), 1)

    def test_label_is_inside_step_i2c(self):
        self.assertIn(LABEL, self.i2c)

    def test_paragraph_follows_the_same_cause_last_bullet_by_one_blank_line(self):
        # merged-task-branch-cleanup, task0005: the "Retry of a set-aside
        # failure" block now sits between the Same-cause block and this
        # paragraph. The pin keeps its intent -- this paragraph is the last
        # labeled paragraph of Step I.2.c and follows the Same-cause block --
        # and is restated for the one block in between: the Same-cause block
        # is followed by one blank line and that block, and that block's last
        # bullet is followed by one blank line and this paragraph.
        block = _same_cause_block(self.text)
        end_of_block = self.text.index(block) + len(block)
        self.assertEqual(self.text[end_of_block : end_of_block + 2], "\n\n")
        between = self.text[end_of_block + 2 : self.text.index(LABEL)]
        self.assertTrue(between.startswith(SET_ASIDE_RETRY_LABEL))
        self.assertTrue(
            between.endswith(SET_ASIDE_RETRY_LAST_BULLET_END + "\n\n"), between[-80:]
        )
        self.assertFalse(between.endswith("\n\n\n"))
        self.assertEqual(between.count("\n\n**"), 0)

    def test_the_block_between_is_absent_from_the_base_tail(self):
        # Non-vacuity of the adjacency pin above: the base revision's Step
        # I.2.c tail has no such block, and the block's anchors are live.
        self.assertNotIn(SET_ASIDE_RETRY_LABEL, BASE_I2C_TAIL)
        self.assertEqual(self.text.count(SET_ASIDE_RETRY_LABEL), 1)
        self.assertEqual(self.text.count(SET_ASIDE_RETRY_LAST_BULLET_END), 1)

    def test_paragraph_precedes_the_supporting_cast_heading_by_one_blank_line(self):
        tail = self.text[self.text.index(LABEL) :]
        stop = tail.index(SUPPORTING_CAST_HEADING)
        self.assertTrue(tail[:stop].endswith("\n\n"))
        self.assertFalse(tail[:stop].endswith("\n\n\n"))

    def test_paragraph_does_not_carry_the_same_cause_label(self):
        self.assertNotIn(SAME_CAUSE_LABEL, self.paragraph)

    def test_scope_and_round_in_the_record(self):
        _assert_scope_and_round(self, self.paragraph)


class TestAC2CountingAndConsequence(_Case):
    def test_counting_rule_and_consequence(self):
        _assert_counting_and_consequence(self, self.paragraph)


class TestAC3StatusNotResetAndNoRederivation(_Case):
    def test_status_is_not_reset_and_the_abort_is_not_rederived(self):
        _assert_status_and_rederive(self, self.paragraph)


class TestAC4MarkerWinsInEveryRound(_Case):
    def test_marker_check_first_and_never_a_record(self):
        _assert_marker_first(self, self.paragraph)


class TestAC5BoundAndLiteralDiscipline(_Case):
    def test_count_advances_only_through_the_single_write_set(self):
        _assert_bound(self, self.paragraph)

    def test_paragraph_keeps_clear_of_the_literal_discipline(self):
        _assert_literal_discipline(self, self.paragraph)

    def test_step_i2c_as_a_whole_still_keeps_clear_of_the_detectors(self):
        self.assertFalse(_restates_definition(self.i2c))


class TestAC6InteractiveUnaffectedAndSameCauseBlockUnchanged(_Case):
    def test_interactive_runs_are_unaffected(self):
        _assert_interactive_unaffected(self, self.paragraph)

    def test_same_cause_block_is_byte_identical_to_the_base_revision(self):
        self.assertEqual(_same_cause_block(self.text), BASE_SAME_CAUSE_BLOCK)

    def test_same_cause_label_occurs_once_in_the_document(self):
        self.assertEqual(self.text.count(SAME_CAUSE_LABEL), 1)


# --- negative proofs -------------------------------------------------------


class TestNegativeProofs(_Case):
    """Each matcher rejects the base-revision Step I.2.c tail, where the
    paragraph is absent, and a synthetic variant with the statement it
    asserts removed."""

    MATCHERS = (
        _assert_scope_and_round,
        _assert_counting_and_consequence,
        _assert_status_and_rederive,
        _assert_marker_first,
        _assert_bound,
        _assert_interactive_unaffected,
    )

    def _must_fail(self, matcher, sample):
        with self.assertRaises(AssertionError):
            matcher(self, sample)

    def _without(self, clause):
        """The live paragraph with `clause` removed (after normalization of
        line wraps), proven to differ from the live paragraph."""
        normalized = _normalize(self.paragraph)
        self.assertIn(clause, normalized)
        variant = normalized.replace(clause, "")
        self.assertNotEqual(variant, normalized)
        return variant

    def test_the_base_tail_has_no_paragraph(self):
        self.assertEqual(_paragraph(BASE_I2C_TAIL), "")

    def test_every_matcher_rejects_the_base_revision_tail(self):
        sample = _paragraph(BASE_I2C_TAIL)
        for matcher in self.MATCHERS + (_assert_literal_discipline,):
            with self.subTest(matcher=matcher.__name__):
                self._must_fail(matcher, sample)

    def test_every_content_matcher_rejects_the_whole_base_tail_as_a_paragraph(self):
        for matcher in self.MATCHERS:
            with self.subTest(matcher=matcher.__name__):
                self._must_fail(matcher, BASE_I2C_TAIL)

    def test_every_matcher_accepts_the_live_paragraph(self):
        for matcher in self.MATCHERS + (_assert_literal_discipline,):
            with self.subTest(matcher=matcher.__name__):
                matcher(self, self.paragraph)

    def test_scope_matcher_rejects_a_paragraph_without_the_batch_only_clause(self):
        self._must_fail(_assert_scope_and_round, self._without(BATCH_ONLY))

    def test_scope_matcher_rejects_a_paragraph_without_the_round_in_the_record(self):
        self._must_fail(_assert_scope_and_round, self._without(NAMES_ROUND))

    def test_scope_matcher_rejects_a_paragraph_without_the_schema_citation(self):
        self._must_fail(_assert_scope_and_round, self._without(SCHEMA_CITATION))

    def test_counting_matcher_rejects_the_earlier_round_clause_removed(self):
        self._must_fail(
            _assert_counting_and_consequence,
            self._without(EARLIER_ROUND_NOT_COUNTED),
        )

    def test_counting_matcher_rejects_the_current_count_clause_removed(self):
        self._must_fail(
            _assert_counting_and_consequence, self._without(COUNTS_ONLY_CURRENT)
        )

    def test_counting_matcher_rejects_the_consequence_removed(self):
        self._must_fail(_assert_counting_and_consequence, self._without(CONSEQUENCE))

    def test_status_matcher_rejects_the_no_reset_clause_removed(self):
        self._must_fail(_assert_status_and_rederive, self._without(NO_STATUS_RESET))

    def test_status_matcher_rejects_the_no_rederivation_clause_removed(self):
        self._must_fail(_assert_status_and_rederive, self._without(NO_REDERIVE))

    def test_marker_matcher_rejects_the_marker_first_clause_removed(self):
        self._must_fail(_assert_marker_first, self._without(MARKER_FIRST))

    def test_marker_matcher_rejects_the_never_a_record_clause_removed(self):
        self._must_fail(_assert_marker_first, self._without(MARKER_NEVER_A_RECORD))

    def test_marker_matcher_rejects_the_no_retry_in_any_round_clause_removed(self):
        self._must_fail(_assert_marker_first, self._without(NO_RETRY_ANY_ROUND))

    def test_marker_matcher_rejects_the_marker_untouched_clause_removed(self):
        self._must_fail(_assert_marker_first, self._without(MARKER_UNTOUCHED))

    def test_marker_matcher_rejects_a_marker_clause_that_comes_after_the_record(self):
        normalized = _normalize(self.paragraph)
        variant = normalized.replace(MARKER_FIRST, "") + " " + MARKER_FIRST
        self.assertNotEqual(variant, normalized)
        self._must_fail(_assert_marker_first, variant)

    def test_bound_matcher_rejects_the_single_write_set_clause_removed(self):
        self._must_fail(_assert_bound, self._without(COUNT_ADVANCES_ONLY_THROUGH))

    def test_bound_matcher_rejects_the_per_round_bound_removed(self):
        self._must_fail(_assert_bound, self._without(AT_MOST_ONE_PER_ROUND))

    def test_bound_matcher_rejects_the_terminal_commit_exception_removed(self):
        self._must_fail(_assert_bound, self._without(TERMINAL_COMMIT_EXCEPTION))

    def test_interactive_matcher_rejects_the_clause_removed(self):
        self._must_fail(
            _assert_interactive_unaffected, self._without(INTERACTIVE_UNAFFECTED)
        )

    def test_literal_matcher_rejects_added_literals(self):
        live = _normalize(self.paragraph)
        additions = (
            "`gate_id`",
            "`implement_task_failed`",
            "`implement-second-failure`",
            "`stop-condition-3`",
            "`failed_kind`",
            "`infra` or `decision`",
            "`decision` / `infra`",
            "`rounds: 0`",
            "rounds: 0",
            "cap: 2",
            "`batch.infra_resume`",
            "`tasks.{T}.routeback_failed_journal_line`",
            "`infra_resume`",
            "**Same-cause write rejection**",
            "an infrastructure-caused failure and a decision-caused one",
            "an external-cause value and an implementation-failure value",
            "when `failed_kind` is missing",
        )
        for addition in additions:
            with self.subTest(addition=addition):
                self._must_fail(_assert_literal_discipline, live + " " + addition)

    def test_detectors_fire_on_synthetic_variants_and_not_on_empty_text(self):
        self.assertFalse(_restates_definition(""))
        self.assertTrue(_restates_definition("`infra` or `decision`"))
        self.assertTrue(
            _restates_definition("infrastructure-caused and decision-caused")
        )
        self.assertTrue(_restates_definition("the `failed_kind` is missing"))
        self.assertTrue(_restates_definition(self.i2c + "\n\n`decision` and `infra`"))

    def test_same_cause_comparison_rejects_a_changed_block(self):
        changed = BASE_SAME_CAUSE_BLOCK.replace(
            "Every failure without the marker is handled as before.",
            "Every failure without the marker is handled as before, except "
            "after an auto-resume.",
        )
        self.assertNotEqual(changed, BASE_SAME_CAUSE_BLOCK)
        self.assertNotEqual(_same_cause_block(changed), BASE_SAME_CAUSE_BLOCK)

    def test_same_cause_comparison_rejects_a_changed_interior_bullet(self):
        changed = BASE_SAME_CAUSE_BLOCK.replace(
            "- In-flight tasks drain as before.", "- In-flight tasks drain."
        )
        self.assertNotEqual(changed, BASE_SAME_CAUSE_BLOCK)
        self.assertNotEqual(_same_cause_block(changed), BASE_SAME_CAUSE_BLOCK)

    def test_same_cause_comparison_is_raw_not_whitespace_normalized(self):
        rewrapped = BASE_SAME_CAUSE_BLOCK.replace(
            "begins with the marker that Step I.2.b step 3 writes\n",
            "begins with the marker that Step I.2.b step 3 writes ",
        )
        self.assertNotEqual(rewrapped, BASE_SAME_CAUSE_BLOCK)
        self.assertEqual(_normalize(rewrapped), _normalize(BASE_SAME_CAUSE_BLOCK))
        self.assertNotEqual(_same_cause_block(rewrapped), BASE_SAME_CAUSE_BLOCK)

    def test_placement_checks_fail_when_the_paragraph_moves_before_the_block(self):
        moved = self.text.replace(
            self.paragraph + "\n\n", ""
        ).replace(
            _same_cause_block(self.text),
            self.paragraph + "\n\n" + _same_cause_block(self.text),
        )
        self.assertNotEqual(moved, self.text)
        block = _same_cause_block(moved)
        end_of_block = moved.index(block) + len(block)
        self.assertFalse(moved[end_of_block + 2 :].startswith(LABEL))


if __name__ == "__main__":
    unittest.main()
