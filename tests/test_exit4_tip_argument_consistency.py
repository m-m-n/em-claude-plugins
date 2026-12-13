"""Tests for task0001 (exit4-tip-argument): making Step I.2.a's launch-time
task status / task branch write and Step I.3's implement-completed /
completed-commit write pass a captured `expected_base_tip` as
`commit-docs.sh`'s third argument, in
`em-workflow/references/implement-phase.md`.

Covers task0001 Acceptance Criteria
(feature-docs/exit4-tip-argument/tasks/task0001.md):

- AC-1 (FR2, NFR1): Step I.2.a's text contains, in order, the tip capture
  into a named variable (from the integration branch ref, via `rev-parse`),
  the refresh of the integration worktree to the integration BRANCH NAME
  (not the captured variable -- the integration worktree's HEAD is an
  attached symref, so resetting to a captured SHA would move the branch
  ref itself backward and could silently discard a concurrent
  merge-task.sh merge; resetting to the branch name moves the ref to
  where it already points), the `tasks.{T}.status = in_progress` /
  `tasks.{T}.branch` write for every task selected in that single entry, and
  a `commit-docs.sh` invocation naming every such task whose third argument
  is the captured variable; ordering is normative (capture precedes
  refresh, refresh precedes write, write precedes commit) and exit-4
  cross-references the Branch & Worktree Model.
- AC-2 (FR3, NFR1): Step I.3's text contains the same four elements in the
  same order (capture from the branch ref, refresh to the branch name,
  write, commit) for the implement-completed / completed-commit write,
  with the same exit-4 cross-reference.
- AC-3 (FR4): the Step I.3 completion sentence survives byte-for-byte
  including its internal newline; every element AC-2 adds lies strictly
  before or strictly after that span; the rework-synthesis contract test
  module is absent from this task's diff (not asserted here -- a diff
  property, not a document property).
- AC-4 (FR5): Step I.2.a states that this capture/refresh/write/commit
  sequence runs ONCE per entry into Step I.2.a, including the refill
  re-entry from Step I.2.b step 5, covering every task selected in that
  entry with a single capture, a single refresh, one write set, and one
  commit; a fresh tip is captured on every such entry; `$RECONCILE_TIP` is
  never reused as the third argument; every occurrence of `RECONCILE_TIP`
  inside the I.2.a section lies within that statement.
- AC-5 (FR1, NFR4): every call site the exit-4 recovery bullet enumerates
  has a three-argument `commit-docs.sh` invocation in its own step's text;
  the bullet's enumeration wording and Step I.2.c's route-back carve-out are
  unchanged.
- AC-6 (NFR2, NFR3): full-suite green and retention inventory hold (checked
  by running the whole suite, not by this module alone).
- AC-7: this module exists, is discovered by
  `python3 -m unittest discover -s tests`, imports only the standard
  library and no other test module, covers TS3 / TS4 / TS5 and the
  six-site correspondence, and gives every new-wording matcher a negative
  proof against a captured pre-change sample plus a non-vacuity guard.

Later change (workflow-transition-script/task0003): the six sites above no
longer spell the capture, the refresh and the `commit-docs.sh` call by hand.
Each runs its op through `workflow-transition.py` (`launch`, `complete`,
`start`, `wake`, `gate-rejected`, `abort`; `routeback` passes
`--on-exit4 stop`), which captures the tip from the branch ref, refreshes by
branch name, writes and commits with the captured tip as the third argument.
The pins below therefore follow the script form: the op invocation at each
site, the third-argument statement, the capture-first statement, and the
exit-4 cross-reference. The wording the earlier features pinned stays here as
verbatim pre-change samples (negative proofs).

This module reads only `em-workflow/references/implement-phase.md`. It does
not import from, and is not imported by, any other test module.

Content assertions compare against a whitespace-normalized copy of the
relevant section (line-wrap choices never make a prose assertion brittle);
byte-identity assertions compare the raw, un-normalized text -- the two are
never mixed in one assertion (IMPLEMENTATION.md Conventions).
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
STEP_I3_HEADING = "## Step I.3: Phase completion"
FAILURE_CONTAINMENT_HEADING = "## Failure containment"
BRANCH_WORKTREE_HEADING = "## Branch & Worktree Model"
STEP_I0_HEADING = "## Step I.0"

# --- module-level constants for every matcher asserting NEW post-change
# wording. Each constant is read by both its positive test and its
# negative-proof test below -- the literal is never spelled twice.

COMMON_CALL = "--feature {feature} --project-root {project_root}"
LAUNCH_OP_CALL = (
    f"python3 {{transition_script}} --op launch {COMMON_CALL} --tasks {{tasks}} "
    "--selection-extent {selection_extent} --set-aside-failed {set_aside_failed}"
)
LAUNCH_TIP_WRITE_STATUS = "tasks.{T}.status = in_progress"
LAUNCH_TIP_WRITE_BRANCH = "tasks.{T}.branch"
THIRD_ARGUMENT_STATEMENT = (
    "with the captured tip as the third argument of `commit-docs.sh`, the "
    "`expected_base_tip`"
)
CAPTURE_FIRST_STATEMENT = (
    "Capture precedes refresh, and refresh always targets the branch NAME"
)

COMPLETE_OP_CALL = f"python3 {{transition_script}} --op complete {COMMON_CALL}"
COMPLETION_TIP_WRITE = "status = completed"

# The defective refresh: resets to a captured SHA rather than to the branch
# name. The integration worktree is a linked worktree whose HEAD is an
# attached symref to the branch, so `reset --hard` on a captured SHA moves
# the BRANCH REF itself backward and can silently discard a concurrent
# merge-task.sh merge commit landed between capture and refresh. Used only as
# a negative anchor (must NOT appear in either section).
LAUNCH_CAPTURED_SHA_REFRESH_CMD = (
    'git -C {integration_worktree} reset --hard "$LAUNCH_TIP"'
)
COMPLETION_CAPTURED_SHA_REFRESH_CMD = (
    'git -C {integration_worktree} reset --hard "$COMPLETION_TIP"'
)

REFILL_STATEMENT_PHRASE = "ONCE per entry into Step I.2.a"
REFILL_REENTRY_NAMED_PHRASE = "refill re-entry from Step I.2.b step 5"
NO_EARLIER_CAPTURE_PHRASE = (
    "The orchestrator passes no tip to any op, so no earlier capture can reach "
    "this entry's commit"
)

# Pinned Step I.3 completion sentence, byte-for-byte including its internal
# punctuation: the `complete` op opening, the replacement of the sentence the
# earlier feature pinned.
PINNED_COMPLETION_SENTENCE = (
    "When every task is `merged`, run the `complete` op:"
)

EXIT4_CROSS_REFERENCE_PHRASE = "exit-4 recovery: Branch & Worktree Model above"

# The sentence the earlier feature (exit4-tip-argument) pinned, kept as a
# verbatim pre-change sample.
PRE_SCRIPT_COMPLETION_SENTENCE = (
    "When every task is `merged`: set `implement` step `status = completed`,\n"
    '`completed_at_commit = $(git rev-parse "em-workflow/{feature}/integration")`.'
)
PRE_SCRIPT_COMPLETION_TIP_CAPTURE = (
    "COMPLETION_TIP=$(git -C {integration_worktree} rev-parse "
    "em-workflow/{feature}/integration)"
)
PRE_SCRIPT_LAUNCH_TIP_CAPTURE = (
    "LAUNCH_TIP=$(git -C {integration_worktree} rev-parse "
    "em-workflow/{feature}/integration)"
)
PRE_SCRIPT_RECONCILE_STATEMENT = "$RECONCILE_TIP` is never reused"

# --- pre-change wording samples, captured BEFORE this task's edit landed --
# verbatim excerpts of em-workflow/references/implement-phase.md as it read
# prior to this change. Not paraphrased, not reconstructed after the edit.

SAMPLE_I2A_PRE_CHANGE = (
    "For each selected task T, create its worktree:\n"
    "\n"
    "```bash\n"
    'git worktree add -b "em-workflow/{feature}/{T}" "$WT_ROOT/{T}" \\\n'
    '    "em-workflow/{feature}/integration"\n'
    "```\n"
    "\n"
    "Branch point = integration branch AT THIS MOMENT (includes every task "
    "merged\n"
    "so far). Set `tasks.{T}.status = in_progress`, `tasks.{T}.branch` in\n"
    "workflow.yaml.\n"
)

SAMPLE_I3_PRE_CHANGE = (
    "## Step I.3: Phase completion\n"
    "\n"
    "When every task is `merged`: set `implement` step `status = "
    "completed`,\n"
    '`completed_at_commit = $(git rev-parse "em-workflow/{feature}/'
    'integration")`.\n'
    "There is no other way to complete this phase — a non-merged task "
    "always\n"
    "resolves via retry, route-back-to-planning, or abort (I.2.c). Report "
    "overall\n"
    "stats (tasks, conflict retries, failures) in 1-3 lines and return "
    "control to\n"
    "the develop state machine (review phase follows; no test run here —\n"
    "integrated verification is the review/verify phases' job).\n"
)


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse all whitespace runs (including line-wrap newlines) to a
    single space, so multi-word assertions never depend on where a line
    happens to wrap."""
    return re.sub(r"\s+", " ", text)


def _i2a_section(text):
    start = text.index(I2A_HEADING)
    end = text.index(I2B_HEADING, start)
    return text[start:end]


def _i3_section(text):
    start = text.index(STEP_I3_HEADING)
    end = text.index(FAILURE_CONTAINMENT_HEADING, start)
    return text[start:end]


def _branch_worktree_model_section(text):
    start = text.index(BRANCH_WORKTREE_HEADING)
    end = text.index(STEP_I0_HEADING, start)
    return text[start:end]


def _bare_git_commit_or_add_lines(text):
    """Lines that are actual shell invocations (start with `git`, ignoring
    markdown backticks/indentation) touching `commit` or `add -A` -- as
    opposed to prose that merely mentions "git commit" inside a sentence."""
    out = []
    for line in text.splitlines():
        stripped = line.strip().strip("`")
        if re.match(r"^git\s", stripped) and re.search(
            r"\b(commit\b|add -A\b)", stripped
        ):
            out.append(line.strip())
    return out


def _fenced_or_inline_items(section):
    """Fenced-block lines (layout indentation removed) and whitespace-
    normalized inline code spans of SECTION."""
    fence = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)
    items = [
        line.strip()
        for m in fence.finditer(section)
        for line in m.group(1).split("\n")
        if line.strip()
    ]
    masked = fence.sub(lambda m: " " * len(m.group(0)), section)
    items += [
        _normalize_ws(m.group(1)).strip()
        for m in re.finditer(r"`([^`]+)`", masked, re.DOTALL)
    ]
    return items


class TestStepI2aLaunchTimeWriteHasTipArgument(unittest.TestCase):
    """AC-1 / TS3 (task0003 form): Step I.2.a runs the `launch` op, states the
    workflow.yaml write, states the captured tip as the commit's third
    argument, keeps the capture-first reasoning, and cross-references the
    exit-4 recovery."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2a_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_launch_op_invocation_present(self):
        self.assertIn(LAUNCH_OP_CALL, _fenced_or_inline_items(self.raw_section))

    def test_workflow_yaml_write_present(self):
        self.assertIn(LAUNCH_TIP_WRITE_STATUS, self.section)
        self.assertIn(LAUNCH_TIP_WRITE_BRANCH, self.section)

    def test_captured_tip_is_the_commit_third_argument(self):
        self.assertIn(THIRD_ARGUMENT_STATEMENT, self.section)

    def test_invocation_precedes_the_third_argument_statement_and_the_reasoning(self):
        call_idx = self.section.index(LAUNCH_OP_CALL)
        arg_idx = self.section.index(THIRD_ARGUMENT_STATEMENT, call_idx)
        reasoning_idx = self.section.index(CAPTURE_FIRST_STATEMENT, arg_idx)
        self.assertLess(call_idx, arg_idx)
        self.assertLess(arg_idx, reasoning_idx)

    def test_no_hand_written_capture_refresh_or_commit_remains(self):
        self.assertNotIn("LAUNCH_TIP", self.section)
        self.assertNotIn("reset --hard", self.section)
        self.assertNotIn(_normalize_ws(LAUNCH_CAPTURED_SHA_REFRESH_CMD), self.section)
        for item in _fenced_or_inline_items(self.raw_section):
            self.assertFalse(item.startswith("commit-docs.sh "), item)

    def test_capture_first_reasoning_stays(self):
        self.assertIn(CAPTURE_FIRST_STATEMENT, self.section)

    def test_exit4_case_cross_references_branch_worktree_model(self):
        self.assertIn(EXIT4_CROSS_REFERENCE_PHRASE, self.section)

    def test_branch_point_sentence_survives(self):
        self.assertIn(
            "Branch point = integration branch AT THIS MOMENT (includes "
            "every task merged so far).",
            self.section,
        )


class TestStepI3CompletionWriteHasTipArgument(unittest.TestCase):
    """AC-2 / TS4 (task0003 form): Step I.3 runs the `complete` op for the
    implement-completed / completed-commit write, states the captured tip as
    the commit's third argument, and cross-references the exit-4 recovery."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i3_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_complete_op_invocation_present(self):
        self.assertIn(COMPLETE_OP_CALL, _fenced_or_inline_items(self.raw_section))

    def test_workflow_yaml_write_present(self):
        self.assertIn(COMPLETION_TIP_WRITE, self.section)
        self.assertIn("completed_at_commit", self.section)

    def test_captured_tip_is_the_commit_third_argument(self):
        self.assertIn(THIRD_ARGUMENT_STATEMENT, self.section)

    def test_invocation_precedes_the_third_argument_statement(self):
        call_idx = self.section.index(COMPLETE_OP_CALL)
        arg_idx = self.section.index(THIRD_ARGUMENT_STATEMENT, call_idx)
        self.assertLess(call_idx, arg_idx)

    def test_no_hand_written_capture_refresh_or_commit_remains(self):
        self.assertNotIn("COMPLETION_TIP", self.section)
        self.assertNotIn("reset --hard", self.section)
        self.assertNotIn(
            _normalize_ws(COMPLETION_CAPTURED_SHA_REFRESH_CMD), self.section
        )
        for item in _fenced_or_inline_items(self.raw_section):
            self.assertFalse(item.startswith("commit-docs.sh "), item)

    def test_exit4_case_cross_references_branch_worktree_model(self):
        self.assertIn(EXIT4_CROSS_REFERENCE_PHRASE, self.section)

    def test_pinned_sentence_precedes_the_invocation(self):
        pinned_idx = self.section.index(_normalize_ws(PINNED_COMPLETION_SENTENCE))
        call_idx = self.section.index(COMPLETE_OP_CALL)
        self.assertLess(pinned_idx, call_idx)


class TestStepI3PinnedCompletionSentenceByteIdentical(unittest.TestCase):
    """AC-3 (task0003 form): the Step I.3 `complete` op sentence is present
    byte-for-byte, it opens the section, and the elements the op adds lie
    strictly after it. Raw-text assertion -- never normalized."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.raw_section = _i3_section(cls.text)

    def test_pinned_sentence_present_byte_for_byte(self):
        self.assertIn(PINNED_COMPLETION_SENTENCE, self.text)

    def test_the_sentence_opens_the_section_body(self):
        body = self.raw_section.split("\n\n", 1)[1]
        self.assertTrue(body.startswith(PINNED_COMPLETION_SENTENCE), body[:120])

    def test_the_invocation_lies_strictly_after_the_pinned_span(self):
        pinned_end = self.raw_section.index(PINNED_COMPLETION_SENTENCE) + len(
            PINNED_COMPLETION_SENTENCE
        )
        call_idx = self.raw_section.index(
            "python3 {transition_script} --op complete", pinned_end
        )
        self.assertGreaterEqual(call_idx, pinned_end)

    def test_there_is_no_other_way_sentence_follows_the_op_text(self):
        section = self.raw_section
        third_arg_idx = section.index("third argument of `commit-docs.sh`")
        no_other_way_idx = section.index(
            "There is no other way to complete this phase"
        )
        self.assertLess(third_arg_idx, no_other_way_idx)


class TestRefillStatement(unittest.TestCase):
    """AC-4 / TS5 (task0003 form): the fresh-capture-on-every-entry statement
    names the refill re-entry, and states that the orchestrator passes no tip
    to any op, so the wake op's capture (taken at Step I.2.b step 2, before
    step 3's own commit advanced the tip) cannot reach this entry's commit."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2a_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_fresh_capture_on_every_entry_stated(self):
        self.assertIn(REFILL_STATEMENT_PHRASE, self.section)

    def test_refill_reentry_named(self):
        self.assertIn(REFILL_REENTRY_NAMED_PHRASE, self.section)

    def test_no_earlier_capture_reaches_the_launch_commit(self):
        self.assertIn(NO_EARLIER_CAPTURE_PHRASE, self.section)

    def test_the_wake_capture_site_is_named_as_the_stale_one(self):
        idx = self.section.index(NO_EARLIER_CAPTURE_PHRASE)
        window = self.section[idx : idx + 300]
        self.assertIn("the wake op's, taken at Step I.2.b step 2", window)

    def test_no_reconcile_tip_variable_remains_in_the_section(self):
        self.assertNotIn("RECONCILE_TIP", self.raw_section)


class TestSixSiteCorrespondence(unittest.TestCase):
    """FR1 / NFR4 mechanical part (task0003 form): each of the six
    enumerated call sites' own section carries the invocation of the op that
    performs its commit; the route-back carve-out is the one site that
    passes `--on-exit4 stop`."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def _op_invocations(self, section, op):
        return [
            item
            for item in _fenced_or_inline_items(section)
            if item.startswith("python3 {transition_script} ")
            and f" --op {op} " in item + " "
        ]

    def test_step_i1_baseline_commit_has_tip_argument(self):
        idx = self.text.index("## Step I.1")
        end = self.text.index("## Step I.2", idx)
        self.assertTrue(self._op_invocations(self.text[idx:end], "start"))

    def test_step_i2a_launch_time_write_has_tip_argument(self):
        self.assertTrue(self._op_invocations(_i2a_section(self.text), "launch"))

    def test_step_i2b_wake_phase_commit_has_tip_argument(self):
        start = self.text.index(I2B_HEADING)
        end = self.text.index(I2C_HEADING, start)
        self.assertTrue(self._op_invocations(self.text[start:end], "wake"))

    def test_step_i2c_rejected_path_terminal_commit_has_tip_argument(self):
        start = self.text.index(I2C_HEADING)
        end = self.text.index("### Supporting cast", start)
        section = self.text[start:end]
        rejected_idx = section.index("When `routeback.admissible` is false")
        abort_idx = section.index("- **abort phase**", rejected_idx)
        self.assertTrue(
            self._op_invocations(section[rejected_idx:abort_idx], "gate-rejected")
        )

    def test_step_i2c_abort_phase_terminal_commit_has_tip_argument(self):
        start = self.text.index(I2C_HEADING)
        end = self.text.index("### Supporting cast", start)
        section = self.text[start:end]
        abort_idx = section.index("- **abort phase**")
        batch_idx = section.index("Batch mode (", abort_idx)
        self.assertTrue(self._op_invocations(section[abort_idx:batch_idx], "abort"))

    def test_step_i3_completion_write_has_tip_argument(self):
        self.assertTrue(self._op_invocations(_i3_section(self.text), "complete"))

    def test_step_i2c_routeback_commit_has_no_tip_argument_carve_out(self):
        start = self.text.index(I2C_HEADING)
        end = self.text.index("When `routeback.admissible` is false", start)
        routeback_section = self.text[start:end]
        calls = self._op_invocations(routeback_section, "routeback")
        self.assertTrue(calls)
        for call in calls:
            self.assertTrue(call.endswith(" --on-exit4 stop"), call)
        # The carve-out: this call site is documented as unreachable for
        # exit 4, not as bound by the bounded recovery the other five sites
        # use.
        self.assertIn("cannot occur at this call site", routeback_section)


class TestExit4RecoveryBulletUnchanged(unittest.TestCase):
    """AC-5: the exit-4 recovery bullet's enumeration wording and Step
    I.2.c's route-back carve-out are unchanged by this task."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_branch_worktree_model_section(_read()))

    def test_bullet_names_step_i2a_launch_time_write(self):
        self.assertIn(
            "Step I.2.a's launch-time task status / task branch write",
            self.section,
        )

    def test_bullet_names_step_i3_completion_write(self):
        self.assertIn(
            "Step I.3's implement-completed / completed-commit write",
            self.section,
        )

    def test_bullet_names_all_six_sites(self):
        for phrase in (
            "Step I.1's baseline commit",
            "Step I.2.a's launch-time task status / task branch write",
            "Step I.2.b's wake-phase commit",
            "Step I.2.c's rejected-path terminal status commit",
            "Step I.2.c's abort-phase terminal status commit",
            "Step I.3's implement-completed / completed-commit write",
        ):
            self.assertIn(phrase, self.section)

    def test_routeback_carve_out_survives(self):
        self.assertIn(
            "The single carve-out is Step I.2.c's **route-back** commit",
            self.section,
        )


class TestRegressionGuards(unittest.TestCase):
    """AC-6 / NFR2, NFR3: retention inventory items scoped to this module --
    heading byte-identity, the whole-file bare-git-line invariant, and the
    Step I.2.b commit literal this task must not disturb."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_i2a_heading_is_byte_identical(self):
        idx = self.text.index(I2A_HEADING)
        self.assertEqual(self.text[idx : idx + len(I2A_HEADING)], I2A_HEADING)

    def test_i3_heading_is_byte_identical(self):
        idx = self.text.index(STEP_I3_HEADING)
        self.assertEqual(
            self.text[idx : idx + len(STEP_I3_HEADING)], STEP_I3_HEADING
        )

    def test_step_i2b_commit_subject_survives(self):
        start = self.text.index(I2B_HEADING)
        end = self.text.index(I2C_HEADING, start)
        self.assertIn(
            "`docs({feature}): implement wake phase reconcile`",
            _normalize_ws(self.text[start:end]),
        )

    def test_step_i1_commit_subject_survives(self):
        idx = self.text.index("## Step I.1")
        end = self.text.index("## Step I.2", idx)
        self.assertIn(
            "`docs({feature}): implement phase start`",
            _normalize_ws(self.text[idx:end]),
        )

    def test_no_bare_git_commit_or_add_lines(self):
        lines = _bare_git_commit_or_add_lines(self.text)
        self.assertEqual(
            lines, [], f"unexpected raw git commit/add lines: {lines}"
        )

    def test_i2c_section_still_has_no_routeback_tip_leak_outside_routeback(self):
        section = self.text[
            self.text.index(I2C_HEADING) : self.text.index(
                "### Supporting cast"
            )
        ]
        rejected_idx = section.index("When `routeback.admissible` is false")
        after_rejected = section[rejected_idx:]
        self.assertNotIn("ROUTEBACK_TIP", after_rejected)


class TestValidationDetectsRegressions(unittest.TestCase):
    """D8 / TS-8: proof that every new-wording matcher above fails
    meaningfully -- demonstrated against captured pre-change wording
    samples, each with a non-vacuity guard so the proof cannot silently
    degrade into a tautology."""

    def test_i2a_matchers_fail_against_pre_change_sample(self):
        sample = _normalize_ws(SAMPLE_I2A_PRE_CHANGE)
        self.assertNotIn(LAUNCH_OP_CALL, sample)
        self.assertNotIn(THIRD_ARGUMENT_STATEMENT, sample)
        self.assertNotIn(CAPTURE_FIRST_STATEMENT, sample)
        self.assertNotIn(REFILL_STATEMENT_PHRASE, sample)
        self.assertNotIn(NO_EARLIER_CAPTURE_PHRASE, sample)

    def test_i2a_sample_retains_branch_point_anchor(self):
        # Non-vacuity guard: the sample still contains a retained anchor,
        # so the negative proof above is not vacuous.
        sample = _normalize_ws(SAMPLE_I2A_PRE_CHANGE)
        self.assertIn(
            "Branch point = integration branch AT THIS MOMENT (includes "
            "every task merged so far).",
            sample,
        )

    def test_i3_matchers_fail_against_pre_change_sample(self):
        sample = _normalize_ws(SAMPLE_I3_PRE_CHANGE)
        self.assertNotIn(COMPLETE_OP_CALL, sample)
        self.assertNotIn(THIRD_ARGUMENT_STATEMENT, sample)
        self.assertNotIn(PINNED_COMPLETION_SENTENCE, sample)

    def test_i3_sample_retains_the_earlier_pinned_sentence_anchor(self):
        # Non-vacuity guard.
        self.assertIn(PRE_SCRIPT_COMPLETION_SENTENCE, SAMPLE_I3_PRE_CHANGE)

    def test_hand_written_capture_matchers_flag_the_pre_script_text(self):
        # The text base_commit carried before the script: the hand-written
        # captures the new matchers reject.
        launch = _normalize_ws(PRE_SCRIPT_LAUNCH_TIP_CAPTURE)
        completion = _normalize_ws(PRE_SCRIPT_COMPLETION_TIP_CAPTURE)
        self.assertIn("LAUNCH_TIP", launch)
        self.assertIn("COMPLETION_TIP", completion)
        self.assertNotIn(LAUNCH_OP_CALL, launch)
        self.assertNotIn(COMPLETE_OP_CALL, completion)
        self.assertIn("RECONCILE_TIP", PRE_SCRIPT_RECONCILE_STATEMENT)

    def test_bare_commit_line_matcher_flags_an_unlocked_commit(self):
        sample = (
            'git -C {project_root} add -A -- foo && git -C {project_root} '
            'commit -m "x"'
        )
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertTrue(lines)

    def test_bare_commit_line_matcher_ignores_prose_mentioning_commit(self):
        sample = (
            "No bare `git add`/`git commit` against the integration "
            "worktree runs outside"
        )
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
