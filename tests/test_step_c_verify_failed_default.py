"""Tests for task0004 (batch-verify-rework-lineage-cap): Step C's completion-
method AskUserQuestion switches its recommended default when `verify.status`
is `failed`, plus the FR10 non-change guard over review's cap behaviour and
the NFR2 non-change guard over `rework-task-synthesis.md`.

Covers task0004 Acceptance Criteria
(feature-docs/batch-verify-rework-lineage-cap/tasks/task0004.md):

- AC-1 (FR9): Step C's completion-method step still offers the three choices
  (merge into `{base_branch}` / keep the branch / create a PR) -- the choice
  set is not narrowed.
- AC-2 (FR9): the recommended default switches to "keep the branch" ONLY
  when `verify.status` is `failed`; the old unconditional
  "default is merge" wording is gone.
- AC-3 (FR9): when `verify.status` is `failed`, the question text discloses
  both the failed fact and the `failed_items` count.
- AC-4 (FR9, regression): batch's auto-selection (no question, "keep the
  branch" chosen automatically, no merge/push/PR) wording is unchanged.
- AC-5 (FR10): review-phase.md's Phase R5 batch paragraph still carries the
  `batch.review_rework_count` counter, and batch-mode.md's
  `review.residual-critical-high` row is unchanged. Rewritten by
  review-cap-same-feature-rework task0001 (FR1, FR4, FR8): the other two
  elements of the defer-at-cap behaviour (`resolution: deferred` and the
  `"batch mode: rework cap reached"` reason string) are gone from the review
  phase; the cap behaviour is now the `**Rework cap stop**` block with the
  `finding cap: 2` and `total cap: 3` sentences. (The row is refreshed by
  review-cap-same-feature-rework/task0002: it now states the same-feature
  rework and no longer the defer-at-cap behaviour; see
  TestBatchModeResidualCriticalHighRowUnchanged.)
- AC-6 (FR10): review-phase.md never references the verify-side lineage
  counter names.
- AC-7 (NFR2): `rework-task-synthesis.md`'s Invariant 7 wording is present
  (this task does not modify that file).
- AC-8 (NFR3, NFR4): this module imports the Python standard library only,
  and the conditional-default matcher used for AC-2/AC-3 is proven able to
  fail against a synthetic text carrying the old unconditional
  "default is merge" wording.

This is a documentation-contract task (Test Notes: unit-level assertions
over raw file text, no runtime behaviour to integration-test), following the
pattern established by tests/test_batch_stop_contract_skill_wiring.py --
independent helper functions local to this module (no cross-module import).

Section-boundary note (Test Notes / IMPLEMENTATION.md D3): Step C's own
level-2 heading is task0002's sole property in this feature and may change
text before this task's worktree merges with task0002's. This module never
uses that heading as a slice boundary; it slices on the numbered-step labels
("1. **完了方式の決定**" / "2. **worktree / ブランチ掃除**"), which neither
task0004 nor task0002 renames.

Matcher -> negative-proof inventory:

- `_states_conditional_default_and_failed_disclosure` (AC-2/AC-3's
  combined matcher): negative proof is
  TestConditionalDefaultMatcherCanFail.test_matcher_rejects_old_unconditional_default_text
  (a forged excerpt reproducing the pre-task0004 unconditional
  "default is merge" wording verbatim), non-vacuity guard is
  TestConditionalDefaultMatcherCanFail.test_forged_old_unconditional_text_is_well_formed_and_found.
- `_has_review_cap_regression_markers` (AC-5's review-phase.md batch
  paragraph pin, rewritten by review-cap-same-feature-rework task0001):
  negative proofs are
  TestReviewCapRegressionMatcherCanFail.test_matcher_rejects_text_missing_cap_markers
  (a forged paragraph with the cap markers replaced) and
  TestReviewCapRegressionMatcherCanFail.test_matcher_rejects_the_defer_at_cap_text
  (the base_commit text, which still defers at the cap), non-vacuity guards
  are
  TestReviewCapRegressionMatcherCanFail.test_forged_text_is_well_formed_and_missing_markers
  and
  TestReviewCapRegressionMatcherCanFail.test_matcher_accepts_a_well_formed_cap_stop_text.
- `_has_batch_auto_select_phrase` (repo-suite-pinned-test-drift/task0002,
  AC-4's batch auto-select wording pin, retargeted to the current SKILL.md
  sentence): negative proof is
  TestBatchAutoSelectMatcherCanFail.test_matcher_rejects_old_phrase_only_text
  (a forged excerpt carrying only the phrase's pre-`--pr` wording),
  non-vacuity guard is
  TestBatchAutoSelectMatcherCanFail.test_forged_text_is_well_formed_and_differs_from_current_phrase.
- `_has_non_packet_gates_reference` (repo-suite-pinned-test-drift/task0002,
  FR3's Non-packet gates table reference, which wraps across SKILL.md's
  lines 918-919): accept proof is
  TestNonPacketGatesReferenceMatcherCanFail.test_matcher_accepts_wrapped_reference,
  reject proofs are
  TestNonPacketGatesReferenceMatcherCanFail.test_matcher_rejects_missing_reference
  and
  TestNonPacketGatesReferenceMatcherCanFail.test_matcher_rejects_reference_with_altered_word.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
REVIEW_PHASE_PATH = PLUGIN_ROOT / "references" / "review-phase.md"
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
REWORK_SYNTHESIS_PATH = PLUGIN_ROOT / "references" / "rework-task-synthesis.md"

# Step C's numbered-step labels: stable across task0002 (which owns only the
# section's level-2 heading and later paragraphs, per IMPLEMENTATION.md D3)
# and task0004 (this task, which owns only step 1's body). Neither task
# renames these labels, so they are safe slice boundaries (Test Notes).
STEP_1_LABEL = "1. **完了方式の決定**"
STEP_2_LABEL = "2. **worktree / ブランチ掃除**"

# AC-1: the three completion-method choices, unchanged bullet markers.
CHOICE_MARKERS = (
    "**`{base_branch}` にマージ**",
    "**ブランチを残す**",
    "**PR を作成**",
)

# AC-2: the conditional default-switch wording this task introduces.
NON_FAILED_DEFAULT_PHRASE = (
    "`verify.status` が `failed` 以外なら「`{base_branch}` にマージ」"
)
FAILED_DEFAULT_PHRASE = "`verify.status` が `failed` なら「ブランチを残す」"

# AC-3: the failed-fact + failed_items-count disclosure requirement.
FAILED_DISCLOSURE_PHRASE = (
    "`verify.status` が `failed` のときは、質問文に verify が failed で"
    "ある事実と `failed_items` の件数を明記する"
)

# AC-2 negative proof: the pre-task0004 unconditional "default is merge"
# wording (contiguous: default clause immediately followed by the batch
# auto-select clause, with no condition on verify.status in between).
OLD_UNCONDITIONAL_DEFAULT_PHRASE = (
    "デフォルト（推奨表示）は「`{base_branch}` にマージ」（batch:"
)

# AC-4 regression: batch's auto-selection wording, unchanged by this task
# (task0004). repo-suite-pinned-test-drift/task0002: a prior feature
# (batch-pr-option) prefixed the sentence with the `--pr` 未指定なら
# condition; this pin follows that current wording, still compared after
# _strip_ws (D4).
BATCH_AUTO_SELECT_PHRASE = (
    "batch: `--pr` 未指定なら質問せず自動で「ブランチを残す」を選ぶ。"
    "マージ・push・PR 作成のいずれも行わない"
)

# repo-suite-pinned-test-drift/task0002 (FR3): the Non-packet gates table
# reference. Wraps across SKILL.md's lines 918-919 (D4), so it is matched
# after _strip_ws on both sides, same as BATCH_AUTO_SELECT_PHRASE above.
NON_PACKET_GATES_REFERENCE_PHRASE = "`batch-mode.md` の Non-packet gates 表"

# AC-5: review-phase.md's Phase R5 batch paragraph boundaries and its three
# cap-behaviour elements (FR10 non-change guard). Boundaries are markers no
# task in this feature touches (Design section 2 / IMPLEMENTATION.md D2
# exception): the batch-mode paragraph's own opening sentence and the next
# heading.
REVIEW_PHASE_BATCH_START = "Batch mode (develop-駆動 only): no offer"
REVIEW_PHASE_NEXT_HEADING = "## Phase R6: Report (Japanese)"

REVIEW_REWORK_COUNTER = "batch.review_rework_count"
# review-cap-same-feature-rework task0001: the two strings below are the
# defer-at-cap text the review phase no longer carries; they are now the
# phrases the matcher rejects.
REVIEW_DEFERRED_RESOLUTION = "resolution: deferred"
REVIEW_DEFERRED_REASON = '"batch mode: rework cap reached"'
REVIEW_CAP_STOP_LABEL = "**Rework cap stop**"
REVIEW_FINDING_CAP_SENTENCE = "finding cap: 2"
REVIEW_TOTAL_CAP_SENTENCE = "total cap: 3"

# AC-6: verify-side lineage counter names that review-phase.md must never
# reference (IMPLEMENTATION.md Shared Components: the `batch` block's
# verify-side keys, plus the old pre-feature key for good measure).
VERIFY_SIDE_COUNTER_NAMES = (
    "verify_rework_count",
    "verify_rework.rounds",
    "verify_rework.failed_id_counts",
)

# AC-7: rework-task-synthesis.md's Invariant 7 (Section 11), which this task
# does not modify.
INVARIANT_7_PHRASE = (
    "Interactive and batch never differ in task synthesis rules; they "
    "differ only in how a rework round is selected and in the retry/round "
    "cap."
)


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _strip_ws(text):
    # Strip ALL whitespace (not collapse to one space): the Japanese prose
    # in these documents hard-wraps without a space at the break point, so
    # collapsing to a single space would inject whitespace the source never
    # had and break substring matches that span a wrap (same rationale as
    # tests/test_batch_stop_contract_skill_wiring.py's helper of the same
    # name). Applied identically on both sides of every comparison below,
    # this remains a correct exact-content check for the English Invariant
    # 7 sentence too.
    return re.sub(r"\s+", "", text)


def _states_conditional_default_and_failed_disclosure(text):
    """AC-2/AC-3's combined matcher: true iff `text` states the default
    switch conditionally on `verify.status` (both branches), states the
    failed-fact + failed_items-count disclosure requirement, AND does not
    also carry the old unconditional "default is merge" wording."""
    stripped = _strip_ws(text)
    has_condition = (
        _strip_ws(NON_FAILED_DEFAULT_PHRASE) in stripped
        and _strip_ws(FAILED_DEFAULT_PHRASE) in stripped
    )
    has_disclosure = _strip_ws(FAILED_DISCLOSURE_PHRASE) in stripped
    old_unconditional_present = _strip_ws(OLD_UNCONDITIONAL_DEFAULT_PHRASE) in stripped
    return has_condition and has_disclosure and not old_unconditional_present


def _has_review_cap_regression_markers(text):
    """AC-5's review-phase.md batch-paragraph pin matcher (rewritten by
    review-cap-same-feature-rework task0001): true iff `text` carries the
    counter, the Rework cap stop label and its two cap sentences, and carries
    neither the `resolution: deferred` marking nor the "rework cap reached"
    reason string of the base_commit defer-at-cap behaviour."""
    return (
        REVIEW_REWORK_COUNTER in text
        and REVIEW_CAP_STOP_LABEL in text
        and REVIEW_FINDING_CAP_SENTENCE in text
        and REVIEW_TOTAL_CAP_SENTENCE in text
        and REVIEW_DEFERRED_RESOLUTION not in text
        and REVIEW_DEFERRED_REASON not in text
    )


def _has_batch_auto_select_phrase(text):
    """AC-4 / NFR3 matcher (repo-suite-pinned-test-drift/task0002): true
    iff `text` states the current batch auto-select sentence, compared
    after _strip_ws on both sides so the hard-wrap in the source does not
    break the match."""
    return _strip_ws(BATCH_AUTO_SELECT_PHRASE) in _strip_ws(text)


def _has_non_packet_gates_reference(text):
    """FR3 / NFR3 matcher (repo-suite-pinned-test-drift/task0002): true iff
    `text` carries the Non-packet gates table reference, compared after
    _strip_ws on both sides so a wrap across a line break with leading
    indentation (SKILL.md's lines 918-919, D4) does not break the match."""
    return _strip_ws(NON_PACKET_GATES_REFERENCE_PHRASE) in _strip_ws(text)


class TestStepCCompletionMethodChoicesRetained(unittest.TestCase):
    """AC-1: the three-choice AskUserQuestion is unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, STEP_1_LABEL, STEP_2_LABEL)

    def test_three_choice_markers_present(self):
        for marker in CHOICE_MARKERS:
            self.assertIn(marker, self.section)

    def test_askuserquestion_and_three_way_wording_present(self):
        self.assertIn("AskUserQuestion", self.section)
        self.assertIn("の三択", self.section)


class TestStepCVerifyFailedDefaultWiring(unittest.TestCase):
    """AC-2, AC-3: the conditional default switch and failed-disclosure
    wording are present in Step C's completion-method step."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, STEP_1_LABEL, STEP_2_LABEL)

    def test_conditional_default_and_disclosure_present_without_old_wording(self):
        self.assertTrue(
            _states_conditional_default_and_failed_disclosure(self.section),
            "expected the conditional default switch and the failed-fact / "
            "failed_items-count disclosure to be present, with the old "
            "unconditional 'default is merge' wording gone",
        )

    def test_non_failed_branch_default_is_merge(self):
        self.assertIn(
            _strip_ws(NON_FAILED_DEFAULT_PHRASE), _strip_ws(self.section)
        )

    def test_failed_branch_default_is_keep_branch(self):
        self.assertIn(_strip_ws(FAILED_DEFAULT_PHRASE), _strip_ws(self.section))

    def test_failed_disclosure_requirement_present(self):
        self.assertIn(
            _strip_ws(FAILED_DISCLOSURE_PHRASE), _strip_ws(self.section)
        )


class TestConditionalDefaultMatcherCanFail(unittest.TestCase):
    """AC-8 / Test Notes: negative proof plus non-vacuity guard for
    `_states_conditional_default_and_failed_disclosure` -- a forged excerpt
    reproducing the pre-task0004 unconditional "default is merge" wording
    verbatim, with no condition and no disclosure."""

    FORGED_OLD_UNCONDITIONAL_TEXT = (
        f"{STEP_1_LABEL}: AskUserQuestion —\n"
        "「integration ブランチ `em-workflow/{feature}/integration` を"
        "どうする？」の三択。デフォルト（推奨表示）は「`{base_branch}` に"
        "マージ」（batch: 質問せず自動で「ブランチを残す」を選ぶ。マージ・"
        "push・PR 作成のいずれも行わない）\n"
        f"{STEP_2_LABEL}: ...\n"
    )

    def test_forged_old_unconditional_text_is_well_formed_and_found(self):
        # Non-vacuity guard: the slicer finds it, and it genuinely carries
        # the old unconditional phrase -- so the rejection below exercises
        # the conditional-wording check, not a slicing or fixture defect.
        section = _section(
            self.FORGED_OLD_UNCONDITIONAL_TEXT, STEP_1_LABEL, STEP_2_LABEL
        )
        self.assertIn(
            _strip_ws(OLD_UNCONDITIONAL_DEFAULT_PHRASE), _strip_ws(section)
        )

    def test_matcher_rejects_old_unconditional_default_text(self):
        section = _section(
            self.FORGED_OLD_UNCONDITIONAL_TEXT, STEP_1_LABEL, STEP_2_LABEL
        )
        self.assertFalse(
            _states_conditional_default_and_failed_disclosure(section),
            "matcher failed to detect the old unconditional 'default is "
            "merge' wording",
        )


class TestBatchAutoSelectRegressionUnchanged(unittest.TestCase):
    """AC-4: batch's auto-selection wording (no question, 'keep the
    branch' chosen automatically, no merge/push/PR) is unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, STEP_1_LABEL, STEP_2_LABEL)

    def test_batch_auto_select_wording_present(self):
        self.assertTrue(
            _has_batch_auto_select_phrase(self.section),
            "expected the current batch auto-select sentence to be present",
        )

    def test_batch_non_packet_gates_reference_present(self):
        self.assertTrue(
            _has_non_packet_gates_reference(self.section),
            "expected the Non-packet gates table reference to be present",
        )
        self.assertIn("`develop.completion`", self.section)


class TestBatchAutoSelectMatcherCanFail(unittest.TestCase):
    """AC-4 / NFR3: negative proof plus non-vacuity guard for
    `_has_batch_auto_select_phrase` -- a forged excerpt carrying only the
    pre-`--pr` wording this phrase held before repo-suite-pinned-test-drift/
    task0002, not the current phrase."""

    OLD_BATCH_AUTO_SELECT_PHRASE_ONLY_TEXT = (
        "batch: 質問せず自動で「ブランチを残す」を選ぶ。マージ・push・"
        "PR 作成のいずれも行わない"
    )

    def test_forged_text_is_well_formed_and_differs_from_current_phrase(self):
        # Non-vacuity guard: the forged text is genuinely the old wording,
        # distinct from the current phrase -- so the rejection below
        # exercises the comparison, not a fixture defect.
        self.assertNotEqual(
            _strip_ws(self.OLD_BATCH_AUTO_SELECT_PHRASE_ONLY_TEXT),
            _strip_ws(BATCH_AUTO_SELECT_PHRASE),
        )

    def test_matcher_rejects_old_phrase_only_text(self):
        self.assertFalse(
            _has_batch_auto_select_phrase(
                self.OLD_BATCH_AUTO_SELECT_PHRASE_ONLY_TEXT
            ),
            "matcher failed to detect the missing `--pr` 未指定なら condition",
        )


class TestNonPacketGatesReferenceMatcherCanFail(unittest.TestCase):
    """FR3 / NFR3: accept proof plus reject proofs for
    `_has_non_packet_gates_reference` -- a wrapped occurrence (matching
    SKILL.md's lines 918-919 line break with leading indentation) is
    accepted; a missing reference and a reference with one word altered are
    both rejected."""

    WRAPPED_REFERENCE_TEXT = (
        "...マージ・push・PR 作成のいずれも行わない — `batch-mode.md` の\n"
        "   Non-packet gates 表、`develop.completion`）\n"
    )
    MISSING_REFERENCE_TEXT = (
        "...マージ・push・PR 作成のいずれも行わない）\n"
    )
    ALTERED_WORD_TEXT = (
        "...マージ・push・PR 作成のいずれも行わない — `batch-mode.md` の\n"
        "   Non-packet gates 一覧、`develop.completion`）\n"
    )

    def test_forged_texts_are_well_formed(self):
        # Non-vacuity guard: the wrapped text genuinely spans a line break
        # with indentation between "の" and "Non-packet" (the same shape as
        # the source), the missing-reference text carries no "Non-packet"
        # occurrence at all, and the altered text swaps one word ("表" ->
        # "一覧") while keeping the rest intact.
        self.assertIn("`batch-mode.md` の\n", self.WRAPPED_REFERENCE_TEXT)
        self.assertIn("   Non-packet gates 表", self.WRAPPED_REFERENCE_TEXT)
        self.assertNotIn("Non-packet", self.MISSING_REFERENCE_TEXT)
        self.assertIn("Non-packet gates 一覧", self.ALTERED_WORD_TEXT)
        self.assertNotIn("Non-packet gates 表", self.ALTERED_WORD_TEXT)

    def test_matcher_accepts_wrapped_reference(self):
        self.assertTrue(
            _has_non_packet_gates_reference(self.WRAPPED_REFERENCE_TEXT),
            "matcher failed to accept a reference wrapped across a line "
            "break with indentation",
        )

    def test_matcher_rejects_missing_reference(self):
        self.assertFalse(
            _has_non_packet_gates_reference(self.MISSING_REFERENCE_TEXT)
        )

    def test_matcher_rejects_reference_with_altered_word(self):
        self.assertFalse(
            _has_non_packet_gates_reference(self.ALTERED_WORD_TEXT),
            "matcher failed to detect the altered word",
        )


class TestReviewPhaseCapNonRegression(unittest.TestCase):
    """AC-5 (FR10): review-phase.md's Phase R5 batch paragraph and the blocks
    after it carry the counter and the cap stop, and no longer defer at the
    cap. The class was written for the unchanged defer-at-cap behaviour of
    batch-verify-rework-lineage-cap and is rewritten by
    review-cap-same-feature-rework task0001 (FR8)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEW_PHASE_PATH)
        cls.section = _section(
            cls.text, REVIEW_PHASE_BATCH_START, REVIEW_PHASE_NEXT_HEADING
        )

    def test_review_cap_regression_markers_present(self):
        self.assertTrue(
            _has_review_cap_regression_markers(self.section),
            "expected the batch.review_rework_count counter, the Rework cap "
            "stop label with its finding cap and total cap sentences, and "
            "neither the resolution: deferred marking nor the "
            "rework-cap-reached reason string in review-phase.md's Phase R5 "
            "batch paragraph and the blocks after it",
        )


class TestReviewCapRegressionMatcherCanFail(unittest.TestCase):
    """AC-5 / Test Notes: negative proof plus non-vacuity guard for
    `_has_review_cap_regression_markers` -- a synthetic paragraph where the
    cap-behaviour markers have been replaced (review's cap description has
    disappeared)."""

    FORGED_TEXT_MISSING_CAP_MARKERS = (
        "Batch mode (develop-駆動 only): no offer. When the counter is "
        "already >= 1: mark each residual finding `resolution: dismissed` "
        "with `resolution_reason: \"batch mode: something else\"` and "
        "complete the step.\n\n"
        "## Phase R6: Report (Japanese)\n"
    )

    # The base_commit behaviour: counter, deferral and reason string, and no
    # Rework cap stop.
    BASE_COMMIT_DEFER_AT_CAP_TEXT = (
        "Batch mode (develop-駆動 only): no offer -- auto-rework with cap 1. "
        "When `batch.review_rework_count == 0` in workflow.yaml: rework. "
        "When the counter is already >= 1: mark each residual finding "
        "`resolution: deferred` with "
        "`resolution_reason: \"batch mode: rework cap reached\"` and "
        "complete the step.\n\n"
        "## Phase R6: Report (Japanese)\n"
    )

    # A well-formed cap stop text: counter, label, both cap sentences and no
    # deferral.
    WELL_FORMED_CAP_STOP_TEXT = (
        "Batch mode (develop-駆動 only): no offer. Each rework adds 1 to "
        "`batch.review_rework_count`.\n\n"
        "**Rework cap stop**: `finding cap: 2` is reached when ...; "
        "`total cap: 3` is reached when ... The findings stay "
        "`unresolved`.\n\n"
        "## Phase R6: Report (Japanese)\n"
    )

    def test_forged_text_is_well_formed_and_missing_markers(self):
        section = _section(
            self.FORGED_TEXT_MISSING_CAP_MARKERS,
            REVIEW_PHASE_BATCH_START,
            REVIEW_PHASE_NEXT_HEADING,
        )
        self.assertNotIn(REVIEW_DEFERRED_RESOLUTION, section)
        self.assertNotIn(REVIEW_DEFERRED_REASON, section)

    def test_matcher_rejects_text_missing_cap_markers(self):
        section = _section(
            self.FORGED_TEXT_MISSING_CAP_MARKERS,
            REVIEW_PHASE_BATCH_START,
            REVIEW_PHASE_NEXT_HEADING,
        )
        self.assertFalse(_has_review_cap_regression_markers(section))

    def test_matcher_rejects_the_defer_at_cap_text(self):
        section = _section(
            self.BASE_COMMIT_DEFER_AT_CAP_TEXT,
            REVIEW_PHASE_BATCH_START,
            REVIEW_PHASE_NEXT_HEADING,
        )
        self.assertIn(REVIEW_REWORK_COUNTER, section)
        self.assertIn(REVIEW_DEFERRED_RESOLUTION, section)
        self.assertFalse(_has_review_cap_regression_markers(section))

    def test_matcher_accepts_a_well_formed_cap_stop_text(self):
        section = _section(
            self.WELL_FORMED_CAP_STOP_TEXT,
            REVIEW_PHASE_BATCH_START,
            REVIEW_PHASE_NEXT_HEADING,
        )
        self.assertTrue(_has_review_cap_regression_markers(section))

    def test_matcher_rejects_a_cap_stop_text_that_also_defers(self):
        forged = self.WELL_FORMED_CAP_STOP_TEXT.replace(
            "The findings stay `unresolved`.",
            "The findings are marked `resolution: deferred`.",
        )
        self.assertNotEqual(forged, self.WELL_FORMED_CAP_STOP_TEXT)
        section = _section(
            forged, REVIEW_PHASE_BATCH_START, REVIEW_PHASE_NEXT_HEADING
        )
        self.assertFalse(_has_review_cap_regression_markers(section))


class TestBatchModeResidualCriticalHighRowUnchanged(unittest.TestCase):
    """AC-5 (FR10), refreshed by review-cap-same-feature-rework/task0002
    (FR1, FR8): batch-mode.md's `review.residual-critical-high` Non-packet
    gates row. The class and its first two method names are kept so the
    earlier feature's test record still resolves them; the row itself is
    no longer unchanged: its right cell now states the same-feature rework
    (at most one automatic rework per launch, the Rework-pending stop, the
    Rework cap stop, nothing deferred in batch) instead of the defer-at-cap
    behaviour. The left cell, the gate description, is unchanged. Scoped to
    this single row (Test Notes: other tasks change other rows/sections of
    this same file, so a whole-file check would break on their unrelated
    changes)."""

    # The pre-task0002 defer-at-cap wording, none of which may remain.
    OLD_DEFER_AT_CAP_PHRASES = (
        "Auto-rework once (`batch.review_rework_count` cap 1)",
        "at cap, mark residuals `deferred`",
        "batch mode: rework cap reached",
        "complete the step",
    )

    @classmethod
    def setUpClass(cls):
        cls.text = _read(BATCH_MODE_PATH)
        rows = [
            line
            for line in cls.text.splitlines()
            if "`review.residual-critical-high`" in line
        ]
        cls.row_line = rows[0]
        cls.row_count = len(rows)
        cells = cls.row_line.strip().strip("|").split("|")
        cls.left_cell = cells[0].strip()
        cls.right_cell = " ".join(cells[1].split())

    def test_row_present(self):
        self.assertEqual(self.row_count, 1)
        self.assertIn("`review.residual-critical-high`", self.row_line)

    def test_row_states_completion_gate_and_auto_rework_cap_behaviour(self):
        self.assertIn(
            "Phase R5 completion gate when `residual_critical_high > 0`",
            self.left_cell,
        )
        self.assertIn("At most one automatic rework per launch", self.right_cell)
        self.assertIn(
            "the run stops at the Rework-pending stop and the next launch "
            "reworks the same feature",
            self.right_cell,
        )
        self.assertIn("finding cap", self.right_cell)
        self.assertIn("total cap", self.right_cell)
        self.assertIn("the review is left `failed`", self.right_cell)
        self.assertIn(
            "Residual findings are never marked `deferred` in batch",
            self.right_cell,
        )
        self.assertIn("references/review-phase.md` Phase R5", self.right_cell)

    def test_row_no_longer_carries_the_defer_at_cap_wording(self):
        for phrase in self.OLD_DEFER_AT_CAP_PHRASES:
            with self.subTest(phrase):
                self.assertNotIn(phrase, self.right_cell)

    def test_old_defer_at_cap_row_is_what_the_check_rejects(self):
        # Non-vacuity / negative proof: the base_commit row text carries
        # every phrase the check above forbids.
        base_right_cell = (
            "Auto-rework once (`batch.review_rework_count` cap 1); at cap, "
            "mark residuals `deferred` with reason "
            "`\"batch mode: rework cap reached\"` and complete the step. "
            "Full detail: `references/review-phase.md` Phase R5"
        )
        for phrase in self.OLD_DEFER_AT_CAP_PHRASES:
            with self.subTest(phrase):
                self.assertIn(phrase, base_right_cell)


class TestReviewPhaseNeverReferencesVerifySideCounters(unittest.TestCase):
    """AC-6 (FR10): review-phase.md never references the verify-side
    lineage counter names."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEW_PHASE_PATH)

    def test_verify_side_counter_names_absent(self):
        for name in VERIFY_SIDE_COUNTER_NAMES:
            self.assertNotIn(
                name,
                self.text,
                f"review-phase.md must not reference the verify-side "
                f"counter name {name!r}",
            )

    def test_verify_side_counter_names_are_non_trivial_non_vacuity(self):
        # Non-vacuity: these names are real, non-empty tokens (not e.g. an
        # empty string that would trivially pass the absence check above).
        for name in VERIFY_SIDE_COUNTER_NAMES:
            self.assertTrue(name)


class TestReworkTaskSynthesisInvariant7Unchanged(unittest.TestCase):
    """AC-7 (NFR2): `rework-task-synthesis.md`'s Invariant 7 wording is
    present. This task does not modify this file."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REWORK_SYNTHESIS_PATH)

    def test_invariant_7_present(self):
        self.assertIn(_strip_ws(INVARIANT_7_PHRASE), _strip_ws(self.text))


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-8 / NFR3, NFR4: this module imports the Python standard library
    only."""

    def test_own_imports_are_all_stdlib(self):
        with open(__file__, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=__file__)

        stdlib_names = set(sys.stdlib_module_names)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

        self.assertTrue(imported, "expected at least one import in this module")
        non_stdlib = imported - stdlib_names
        self.assertEqual(non_stdlib, set(), f"non-stdlib imports found: {non_stdlib}")


if __name__ == "__main__":
    unittest.main()
