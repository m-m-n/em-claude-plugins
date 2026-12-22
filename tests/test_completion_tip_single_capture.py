"""Tests for task0001 (completion-tip-single-capture): Step I.3 of
`em-workflow/references/implement-phase.md` names the step-1
`$COMPLETION_TIP` capture as the single source of the `completed_at_commit`
value in the command sequence itself, including on an exit-4 retry.

Covers task0001 Acceptance Criteria
(feature-docs/completion-tip-single-capture/tasks/task0001.md):

- AC-1 (FR1, TS1): in the whitespace-normalized Step I.3 section, the span
  from "on the worktree just refreshed" up to the next "commit-docs.sh"
  contains `completed_at_commit` and `$COMPLETION_TIP`, and states that the
  written `completed_at_commit` is step 1's `$COMPLETION_TIP` and that the
  opening sentence's command substitution is not evaluated separately.
- AC-2 (FR1, TS2): that same span contains neither "rev-parse" nor "$(git",
  and step 3 as a whole contains no command substitution of its own.
- AC-3 (FR2, TS3): one sentence-or-paragraph of Step I.3 refers to the exit-4
  retry and contains `completed_at_commit` and `$COMPLETION_TIP`, stating that
  `completed_at_commit` is re-written with the freshly re-captured
  `$COMPLETION_TIP`, the value passed as `commit-docs.sh`'s third argument on
  that retry.
- AC-4 (FR4, TS4): a verbatim pre-change step 3 sample is held in this
  module; the TS1 matcher yields no match on it; a non-vacuity guard asserts
  the sample is non-empty and contains `completed_at_commit`; the module
  imports only the standard library and no other test module.

AC-5 / AC-6 / AC-7 are covered by the existing tests passing unmodified
(`tests/test_rework_synthesis_contract.py`,
`tests/test_exit4_tip_argument_consistency.py`,
`tests/test_tip_capture_idiom_uniformity.py`), a full-suite run, and the
task's diff scope; they are not re-asserted here.

Later change (workflow-transition-script/task0003): Step I.3 no longer spells
the four-step capture, refresh, write and commit sequence; it runs the
`complete` op of `workflow-transition.py`, and the op is the single source of
`completed_at_commit` -- the value it writes is the tip it captured, which is
also the commit's third argument (rule R2), on every attempt. The matchers
below therefore pin the op's wording: the binding of `completed_at_commit` to
the captured tip, the absence of any command substitution of the orchestrator's
own in Step I.3, and the re-write from the re-captured tip on an exit-4 retry.
The verbatim pre-change samples stay as pre-change samples.

This module reads only `em-workflow/references/implement-phase.md`. It does
not import from, and is not imported by, any other test module.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

STEP_I3_HEADING = "## Step I.3: Phase completion"
FAILURE_CONTAINMENT_HEADING = "## Failure containment"

# The op anchor: the sentence of Step I.3 that states what the `complete` op
# writes.
OP_CALL = (
    "python3 {transition_script} --op complete --feature {feature} "
    "--project-root {project_root}"
)
WRITE_ANCHOR = "The op sets the `implement` step's `status = completed`"
COMMIT_DOCS = "commit-docs.sh"
COMPLETED_AT_COMMIT = "completed_at_commit"
COMPLETION_TIP = "$COMPLETION_TIP"

# Binding wording asserted in Step I.3 (AC-1). Each constant is read by its
# positive test; the pre-change samples below lack them.
BINDING_PHRASE = "`completed_at_commit` to the tip it captured from the branch ref"
SAME_CAPTURE_PHRASE = "are both the one captured tip (rule R2)"
SAME_COMMIT_PHRASE = "so they denote the SAME commit"

# Exit-4 retry wording asserted in Step I.3 (AC-3).
EXIT4_RETRY_PHRASE = "exit-4 retry"
REWRITTEN_PHRASE = "re-writes"
RECAPTURED_PHRASE = "re-captured"
THIRD_ARGUMENT_PHRASE = "third argument"

# --- pre-change wording samples, copied verbatim from the base revision of
# em-workflow/references/implement-phase.md BEFORE this task's edit landed.
# Not paraphrased, not reconstructed after the edit.

SAMPLE_STEP3_PRE_CHANGE = (
    "3. **write**, on the worktree just refreshed, the `implement` step's\n"
    "   `status = completed` and `completed_at_commit` set above\n"
    "4. **commit** that write with the captured tip as the third argument —\n"
    '   `commit-docs.sh {integration_worktree} "docs({feature}): implement phase\n'
    '   completed" "$COMPLETION_TIP"` (the third argument is `expected_base_tip`;\n'
    "   exit-4 recovery: Branch & Worktree Model above)\n"
)

SAMPLE_CLOSING_PARAGRAPH_PRE_CHANGE = (
    "`$COMPLETION_TIP` and the `completed_at_commit` value above are both\n"
    "derived from the same step-1 capture, so they denote the SAME commit. On\n"
    "an exit-4 retry, both values are re-derived together from a fresh\n"
    "capture, so this invariant continues to hold across retries.\n"
)


# Wording this feature added and task0003 of workflow-transition-script then
# replaced; verbatim from the base revision of implement-phase.md.
SAMPLE_PRE_SCRIPT_STEP3 = (
    "3. **write**, on the worktree just refreshed, the `implement` step's\n"
    "   `status = completed` and `completed_at_commit` set above — the\n"
    "   `completed_at_commit` value written is the value of `$COMPLETION_TIP`\n"
    "   captured in step 1, and the command substitution in this section's\n"
    "   opening sentence is not evaluated as a separate command; its value is\n"
    "   the one step 1 captured\n"
)

SAMPLE_PRE_SCRIPT_CLOSING_PARAGRAPH = (
    "`$COMPLETION_TIP` and the `completed_at_commit` value above are both\n"
    "derived from the same step-1 capture (step 3 binds them), so they denote\n"
    "the SAME commit. On an exit-4 retry (the Branch & Worktree Model's exit-4\n"
    "recovery), `completed_at_commit` is re-written with the freshly\n"
    "re-captured `$COMPLETION_TIP` — the same value passed as\n"
    "`commit-docs.sh`'s third argument on that retry — so the two values still\n"
    "name the same commit across retries.\n"
)


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse all whitespace runs (including line-wrap newlines) to a
    single space, so multi-word assertions never depend on where a line
    happens to wrap."""
    return re.sub(r"\s+", " ", text)


def _i3_section(text):
    start = text.index(STEP_I3_HEADING)
    end = text.index(FAILURE_CONTAINMENT_HEADING, start)
    return text[start:end]


def _write_span(normalized):
    """The text from the op's write sentence up to the end of the paragraph
    that states the binding, in an already whitespace-normalized text. Fails
    explicitly when the anchor is missing -- a missing anchor never yields an
    empty span that a matcher could pass or fail vacuously."""
    start = normalized.find(WRITE_ANCHOR)
    if start == -1:
        raise AssertionError(f"write anchor {WRITE_ANCHOR!r} not found")
    end = normalized.find(SAME_COMMIT_PHRASE, start)
    if end == -1:
        raise AssertionError(
            f"{SAME_COMMIT_PHRASE!r} not found after the write anchor"
        )
    return normalized[start : end + len(SAME_COMMIT_PHRASE)]


def _ts1_matches(text):
    """TS1 matcher: the write span states that `completed_at_commit` is the
    tip the op captured and that it is the commit's third argument too."""
    span = _write_span(_normalize_ws(text))
    return BINDING_PHRASE in span and SAME_CAPTURE_PHRASE in span


def _paragraphs(raw_section):
    """Blank-line-separated blocks of a raw (un-normalized) section, each
    whitespace-normalized."""
    return [
        _normalize_ws(block).strip()
        for block in re.split(r"\n\s*\n", raw_section)
        if block.strip()
    ]


def _is_exit4_retry_rewrite_unit(unit):
    """TS3 matcher: a unit (sentence-or-paragraph) that refers to the
    exit-4 retry, contains `completed_at_commit`, and states the re-write from
    the re-captured value passed as `commit-docs.sh`'s third argument."""
    return (
        WRITE_ANCHOR not in unit
        and EXIT4_RETRY_PHRASE in unit
        and COMPLETED_AT_COMMIT in unit
        and REWRITTEN_PHRASE in unit
        and RECAPTURED_PHRASE in unit
        and THIRD_ARGUMENT_PHRASE in unit
    )


class TestOpBindsCompletedAtCommitToItsCapture(unittest.TestCase):
    """AC-1 / TS1 (task0003 form): Step I.3 names the tip the `complete` op
    captured as the `completed_at_commit` value, and as the third argument of
    the commit."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i3_section(_read()))
        cls.span = _write_span(cls.section)

    def test_span_binds_the_written_value_to_the_captured_tip(self):
        self.assertIn(BINDING_PHRASE, self.span)
        self.assertTrue(_ts1_matches(_i3_section(_read())))

    def test_span_states_the_value_and_the_third_argument_are_one_capture(self):
        self.assertIn(SAME_CAPTURE_PHRASE, self.span)
        self.assertIn(SAME_COMMIT_PHRASE, self.span)

    def test_the_op_is_invoked_once_before_the_binding_statement(self):
        self.assertEqual(self.section.count(OP_CALL), 1)
        self.assertLess(self.section.index(OP_CALL), self.section.index(WRITE_ANCHOR))

    def test_binding_wording_does_not_repeat_the_write_anchor(self):
        self.assertEqual(self.section.count(WRITE_ANCHOR), 1)


class TestSectionHasNoCommandSubstitutionOfItsOwn(unittest.TestCase):
    """AC-2 / TS2 (task0003 form): Step I.3 carries no capture expression of
    the orchestrator's own."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i3_section(_read()))

    def test_section_contains_no_rev_parse(self):
        self.assertNotIn("rev-parse", self.section)

    def test_section_contains_no_command_substitution(self):
        self.assertNotIn("$(", self.section)
        self.assertNotIn(COMPLETION_TIP, self.section)

    def test_section_contains_no_hard_reset(self):
        self.assertNotIn("reset --hard", self.section)


class TestExit4RetryRewritesFromRecapturedTip(unittest.TestCase):
    """AC-3 / TS3 (task0003 form): Step I.3 states, in one unit, that on an
    exit-4 retry the op re-writes `completed_at_commit` with the freshly
    re-captured tip, the value passed as `commit-docs.sh`'s third argument on
    that retry."""

    @classmethod
    def setUpClass(cls):
        cls.units = _paragraphs(_i3_section(_read()))

    def test_one_unit_states_the_exit4_retry_rewrite(self):
        matching = [u for u in self.units if _is_exit4_retry_rewrite_unit(u)]
        self.assertTrue(
            matching,
            "no Step I.3 paragraph states that the op re-writes "
            "completed_at_commit from the re-captured tip on an exit-4 retry",
        )

    def test_retry_statement_sits_after_the_op_invocation(self):
        section = _normalize_ws(_i3_section(_read()))
        call_idx = section.index(OP_CALL)
        statement = next(
            (u for u in self.units if _is_exit4_retry_rewrite_unit(u)), None
        )
        self.assertIsNotNone(statement, "exit-4 retry statement not found")
        self.assertGreater(section.index(statement), call_idx)

    def test_the_retry_value_is_stated_on_every_attempt(self):
        statement = next(u for u in self.units if _is_exit4_retry_rewrite_unit(u))
        self.assertIn("name the same commit on every attempt", statement)


class TestOpIsTheOnlyWritePathOfTheCompletion(unittest.TestCase):
    """Guard for the section-wide constraints the new wording must obey."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i3_section(_read()))

    def test_section_has_exactly_one_invocation(self):
        self.assertEqual(self.section.count("python3 {transition_script}"), 1)

    def test_section_runs_no_commit_docs_invocation_of_its_own(self):
        self.assertIsNone(re.search(r"commit-docs\.sh [\"${]", self.section))

    def test_no_hard_reset_onto_the_completion_tip(self):
        self.assertNotIn('reset --hard "$COMPLETION_TIP"', self.section)
        self.assertNotIn("reset --hard $COMPLETION_TIP", self.section)


class TestValidationDetectsRegressions(unittest.TestCase):
    """AC-4 / TS4: proof that the matchers fail meaningfully -- demonstrated
    against verbatim pre-change samples, each with a non-vacuity guard so
    the proof cannot silently degrade into a tautology."""

    def test_ts1_matcher_flags_the_pre_change_step3(self):
        # The pre-change step 3 has no write anchor at all: the matcher
        # fails explicitly rather than matching.
        with self.assertRaises(AssertionError):
            _ts1_matches(SAMPLE_STEP3_PRE_CHANGE)

    def test_pre_change_sample_is_non_vacuous(self):
        # Non-vacuity guard: the sample is non-empty and still carries
        # `completed_at_commit`, so the failure above comes from the missing
        # op wording rather than from an empty sample.
        self.assertTrue(SAMPLE_STEP3_PRE_CHANGE.strip())
        self.assertIn(COMPLETED_AT_COMMIT, SAMPLE_STEP3_PRE_CHANGE)
        self.assertIn(
            "`status = completed` and `completed_at_commit` set above",
            _normalize_ws(SAMPLE_STEP3_PRE_CHANGE),
        )

    def test_binding_phrases_absent_from_pre_change_sample(self):
        sample = _normalize_ws(SAMPLE_STEP3_PRE_CHANGE)
        self.assertNotIn(BINDING_PHRASE, sample)
        self.assertNotIn(SAME_CAPTURE_PHRASE, sample)

    def test_the_pre_script_step3_binding_is_not_the_op_binding(self):
        # The wording the earlier feature added to step 3 (verbatim): it
        # bound the value to the step-1 capture, which no longer exists.
        sample = _normalize_ws(SAMPLE_PRE_SCRIPT_STEP3)
        self.assertIn("the value of `$COMPLETION_TIP` captured in step 1", sample)
        self.assertNotIn(BINDING_PHRASE, sample)

    def test_ts3_matcher_yields_no_match_on_pre_change_closing_paragraph(self):
        self.assertFalse(
            _is_exit4_retry_rewrite_unit(
                _normalize_ws(SAMPLE_CLOSING_PARAGRAPH_PRE_CHANGE)
            )
        )

    def test_ts3_matcher_yields_no_match_on_the_pre_script_closing_paragraph(self):
        self.assertFalse(
            _is_exit4_retry_rewrite_unit(
                _normalize_ws(SAMPLE_PRE_SCRIPT_CLOSING_PARAGRAPH)
            )
        )

    def test_pre_change_closing_paragraphs_are_non_vacuous(self):
        # Non-vacuity guard: the paragraphs carry the exit-4 reference and
        # `completed_at_commit`, so only the new re-write wording is missing.
        for sample in (
            SAMPLE_CLOSING_PARAGRAPH_PRE_CHANGE,
            SAMPLE_PRE_SCRIPT_CLOSING_PARAGRAPH,
        ):
            unit = _normalize_ws(sample)
            self.assertIn(EXIT4_RETRY_PHRASE, unit)
            self.assertIn(COMPLETED_AT_COMMIT, unit)
            self.assertIn(COMPLETION_TIP, unit)

    def test_write_span_fails_explicitly_when_anchor_is_missing(self):
        with self.assertRaises(AssertionError):
            _write_span(_normalize_ws("3. **write** the status, then commit"))

    def test_write_span_fails_explicitly_when_the_binding_end_is_missing(self):
        with self.assertRaises(AssertionError):
            _write_span(_normalize_ws(WRITE_ANCHOR + " and nothing else"))


if __name__ == "__main__":
    unittest.main()
