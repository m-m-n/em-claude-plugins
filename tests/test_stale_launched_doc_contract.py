"""Tests for task0003 (stale-launched-retry-recovery): the three owning
documentation sites -- the I.2.b Orphan recovery block, the
Stale-`launched` caveat, and the journal writer-set paragraph -- state the
new same-session branch, its six new residual reason codes and the new
`failed` reason value, with the writer set itself unchanged; and the
abort-phase bullet attributes the new reason value exactly as it
attributes `orphaned`.

Covers task0003 Acceptance Criteria
(feature-docs/stale-launched-retry-recovery/tasks/task0003.md):

- AC-1 (FR10a): the I.2.b Orphan recovery block contains all six new
  reason codes verbatim, in the fixed evidence order relative to one
  another, and states both conjuncts plus the explicit insufficiency of an
  elapsed-time threshold and of an idle interval.
- AC-2 (FR10a): the same block states that the recorded session identity
  is never used as the stop target, and names `stale-launched` as the
  reason the helper is invoked with on the new branch.
- AC-3 (FR10b): the Stale-`launched` caveat covers a stop that delivers
  neither a subagent-stop nor a stop-tool event, naming the extended
  same-session branch as the mechanism that closes it.
- AC-4 (FR10c): the writer-set paragraph names `stale-launched` as an
  additive value of the existing `failed` reason field, and the writer-set
  enumeration itself is unchanged.
- AC-5 (FR12): the abort-phase bullet attributes the external-cause
  `failed_kind` value to a journal `failed` event whose reason is
  `orphaned` or `stale-launched` (since
  implement-queue-state-script/task0004 the bullet writes the queue state
  script's `failure_policy.abort_failed_kind`, and the script owns that
  attribution), while the batch-mode second-failure
  paragraph is byte-identical to the pinned text below (rewritten by
  orphaned-infra-resume/task0001: it classifies the kind over every task
  reconciled `failed` at abort time instead of writing the
  decision-required value unconditionally).
- AC-6 (FR13): this module asserts AC-1 through AC-5 against the real
  documentation files, and each matcher has a negative proof against a
  forged sample that the matcher must reject.
- AC-7 (FR10): covered by the pre-existing documentation-pinning modules
  (`test_implement_routeback_gate.py`, `test_failed_kind_write_paths.py`)
  continuing to pass unmodified -- not re-asserted here.
- AC-8: this module imports only the standard library.

Follows the established convention (standard library only, document text
read from the repository root computed from this module's own path,
module-level constants for each literal read once by a positive test and
once by a negative-proof test, whitespace-normalized matching unless a raw
line-wrap position matters).

orphan-recovery-plan/task0002 (FR8, FR10) replaced the liveness and
orphan-recovery part of I.2.b step 1 with the plan-mode protocol of
`recover-orphaned-task.py`, which owns the evaluation order and the reason
codes. The I.2.b part of this module follows: the six reason codes, the two
conjuncts, the insufficiency statement, the recorded-identity statement and
the `stale-launched` invocation sentence are now ABSENT from I.2.b. The test
names are kept because test-docs records name them; every absence matcher is
shown against `PRE_CHANGE_EXTENDED_CHAIN_SAMPLE`, the verbatim pre-change
text that carried the wording. The Stale-`launched` caveat, the workflow
schema and abort-phase parts are unchanged.
`TestPlanModeSentencesPresent` pins three of the new I.2.b sentences.
"""

import ast
import hashlib
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"

I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast"
STEP_I3_HEADING = "## Step I.3: Phase completion"
RESUME_HEADING = "**Resume**"
BATCH_PARAGRAPH_MARKER = "Batch mode (`references/batch-mode.md`"


def _read_implement_phase():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _read_workflow_schema():
    return WORKFLOW_SCHEMA_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text)


def _slice(text, start_marker, end_marker, start_from=0):
    start = text.index(start_marker, start_from)
    end = text.index(end_marker, start)
    return text[start:end]


def _i2b_section(text):
    return _slice(text, I2B_HEADING, I2C_HEADING)


def _i2c_section(text):
    return _slice(text, I2C_HEADING, SUPPORTING_CAST_HEADING)


def _caveat_section(text):
    supporting_cast = _slice(text, SUPPORTING_CAST_HEADING, STEP_I3_HEADING)
    return _slice(supporting_cast, "Stale-`launched` caveat", RESUME_HEADING)


# task0006 (subagent-report-write-block) adds the "Same-cause write rejection"
# paragraph after the batch-mode paragraph, as the last item of I.2.c. The
# byte-identity pins below compare everything before that paragraph; the
# paragraph itself is covered by tests/test_write_rejection_parent_docs.py.
SAME_CAUSE_LABEL = "**Same-cause write rejection**"


def _without_same_cause_paragraph(text):
    """`text` cut at the Same-cause write rejection paragraph when present,
    so the pinned text is compared on its own."""
    cut = text.find(SAME_CAUSE_LABEL)
    return text if cut == -1 else text[:cut]


def _batch_paragraph(i2c_section_text):
    start = i2c_section_text.index(BATCH_PARAGRAPH_MARKER)
    return _without_same_cause_paragraph(i2c_section_text[start:]).rstrip()


# Verbatim excerpt of I.2.b step 1's Same-session extension at
# orphan-recovery-plan/task0002's base commit, before the plan-mode protocol
# replaced it. It carries the six reason codes in their fixed order, both
# conjuncts, the insufficiency statement, the recorded-identity statement and
# the `stale-launched` invocation sentence that the absence assertions below
# look for.
PRE_CHANGE_EXTENDED_CHAIN_SAMPLE = (
    "     Same-session extension: the `same-session` condition above is no\n"
    "     longer necessarily terminal. When the orchestrator can supply\n"
    "     explicit evidence beyond what the fixed order above already gathers,\n"
    "     it makes one further attempt before treating `same-session` as\n"
    "     final. Same-session death is proven ONLY by both of the following\n"
    "     conjuncts together: explicit harness evidence that THIS launch's\n"
    "     execution terminated, and an explicit not-running (or absent)\n"
    "     stop-tool result for the SAME bound agent identity; no elapsed-time\n"
    "     threshold and no transcript or output-file idle interval\n"
    "     substitutes for either conjunct. This extended chain gathers\n"
    "     evidence in this fixed order, stopping at the first unmet condition\n"
    "     with the named residual reason code and invoking nothing further:\n"
    "     each of the task worktree and the task branch observations is\n"
    "     supplied as exactly `yes` or `no` (else `task-artifacts-missing`),\n"
    "     with both values carried as evidence and neither one, by itself,\n"
    "     ending the chain (SC-2); the stop target's identity is\n"
    "     uniquely bound to the selected Agent index entry (else\n"
    "     `agent-identity-unproven`); the harness reports THIS launch's\n"
    "     execution as terminated (else `agent-termination-unproven`, or\n"
    "     `agent-still-live` when the harness instead reports it still\n"
    "     running); the stop call reports the bound identity not running\n"
    "     (else `stop-result-unproven`); and the launch identity observed\n"
    "     when this chain started still matches the launch identity at\n"
    "     append time (else `launch-changed`). The recorded session identity\n"
    "     is never used as the stop target on this branch, exactly as on the\n"
    "     branch above. Only when every condition holds does this branch\n"
    "     invoke `em-workflow/scripts/journal-append-failed.py` exactly once,\n"
    "     with the task id and reason `stale-launched`, and it leaves the\n"
    "     journal unchanged on any residual outcome exactly as the branch\n"
    "     above does."
)

# Present in the sample above and in the live I.2.b: guards the absence
# assertions against passing because the sample or the section is the wrong
# place.
SAMPLE_RETAINED_ANCHOR = "journal unchanged"

# The new sentences of I.2.b step 1 (orphan-recovery-plan/task0002).
PLAN_MODE_INVOCATION_PHRASE = (
    "invokes `RECOVER_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/"
    "recover-orphaned-task.py` (resolved per Step I.0 step 4) in plan mode "
    "with `{project_root}` (the main working tree) as its working "
    "directory, with `--plan`, `--feature {feature}`, "
    "`--project-root {project_root}` and `--outstanding` listing this "
    "reconcile step's own currently-outstanding calls (omitted when there "
    "are none)"
)
UNRESOLVED_RECOVER_SCRIPT_PHRASE = (
    "When RECOVER_SCRIPT cannot be resolved, nothing is invoked — no other "
    "location, in particular no cwd-relative path, is tried — every target "
    "task is Residual, and the journal is unchanged"
)
MIXED_OUTCOME_PHRASE = (
    "Mixed appends and residuals: after the appends, re-read "
    "`queue-state.py`; Resume takes the residual first and ends, and the "
    "appended `failed` events stay"
)
NEW_SENTENCES = (
    PLAN_MODE_INVOCATION_PHRASE,
    UNRESOLVED_RECOVER_SCRIPT_PHRASE,
    MIXED_OUTCOME_PHRASE,
)


# --- AC-1: six new reason codes, fixed order, both conjuncts, insufficiency
# -----------------------------------------------------------------------

RESIDUAL_CODES_IN_ORDER = (
    "task-artifacts-missing",
    "agent-identity-unproven",
    "agent-termination-unproven",
    "agent-still-live",
    "stop-result-unproven",
    "launch-changed",
)

CONJUNCT_TERMINATION_PHRASE = (
    "explicit harness evidence that THIS launch's execution terminated"
)
CONJUNCT_STOP_RESULT_PHRASE = (
    "an explicit not-running (or absent) stop-tool result for the SAME "
    "bound agent identity"
)
INSUFFICIENCY_PHRASE = (
    "no elapsed-time threshold and no transcript or output-file idle "
    "interval substitutes for either conjunct"
)


class TestI2bSixNewResidualCodesInFixedOrder(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-4: the six extended-chain reason codes
    are no longer in I.2.b; the script's docstring owns them. The test names
    are kept; each assertion below is an absence assertion or a proof that
    the absence matcher would flag the pre-change wording."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.sample = _normalize_ws(PRE_CHANGE_EXTENDED_CHAIN_SAMPLE)

    def test_all_six_codes_present(self):
        # Converted to an absence assertion (the name is kept).
        for code in RESIDUAL_CODES_IN_ORDER:
            with self.subTest(code=code):
                self.assertNotIn(f"`{code}`", self.i2b)

    def test_codes_appear_in_fixed_relative_order(self):
        # The pre-change sample carries the six codes in the fixed order the
        # absence matcher above used to pin; the live I.2.b carries none.
        positions = [
            self.sample.index(f"`{code}`") for code in RESIDUAL_CODES_IN_ORDER
        ]
        self.assertEqual(positions, sorted(positions))
        self.assertTrue(
            all(f"`{code}`" not in self.i2b for code in RESIDUAL_CODES_IN_ORDER)
        )

    def test_negative_proof_missing_code_is_detected(self):
        # Placing the pre-change wording into I.2.b makes the absence
        # matcher fire for every code.
        forged = self.i2b + " " + self.sample
        for code in RESIDUAL_CODES_IN_ORDER:
            with self.subTest(code=code):
                self.assertIn(f"`{code}`", forged)

    def test_negative_proof_out_of_order_codes_detected(self):
        # Swap two codes' positions in a forged copy of the sample; the
        # order check must then fail (positions no longer sorted).
        forged = self.sample.replace(
            "`task-artifacts-missing`", "`__PLACEHOLDER__`"
        ).replace("`launch-changed`", "`task-artifacts-missing`").replace(
            "`__PLACEHOLDER__`", "`launch-changed`"
        )
        positions = [forged.index(f"`{code}`") for code in RESIDUAL_CODES_IN_ORDER]
        self.assertNotEqual(positions, sorted(positions))

    def test_pre_change_sample_retains_anchor(self):
        self.assertIn(SAMPLE_RETAINED_ANCHOR, self.sample)
        self.assertIn(SAMPLE_RETAINED_ANCHOR, self.i2b)


class TestI2bConjunctsAndInsufficiencyStated(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-4: the two conjuncts and the
    insufficiency statement are no longer in I.2.b (the script's docstring
    owns them). The test names are kept; the assertions are absence
    assertions, each shown against the pre-change sample."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.sample = _normalize_ws(PRE_CHANGE_EXTENDED_CHAIN_SAMPLE)

    def test_termination_conjunct_present(self):
        # Converted to an absence assertion (the name is kept).
        self.assertNotIn(CONJUNCT_TERMINATION_PHRASE, self.i2b)

    def test_stop_result_conjunct_present(self):
        # Converted to an absence assertion (the name is kept).
        self.assertNotIn(CONJUNCT_STOP_RESULT_PHRASE, self.i2b)

    def test_insufficiency_statement_present(self):
        # Converted to an absence assertion (the name is kept).
        self.assertNotIn(INSUFFICIENCY_PHRASE, self.i2b)

    def test_negative_proof_termination_conjunct_absent_when_removed(self):
        self.assertIn(CONJUNCT_TERMINATION_PHRASE, self.sample)

    def test_negative_proof_stop_result_conjunct_absent_when_removed(self):
        self.assertIn(CONJUNCT_STOP_RESULT_PHRASE, self.sample)

    def test_negative_proof_insufficiency_absent_when_removed(self):
        self.assertIn(INSUFFICIENCY_PHRASE, self.sample)


# --- AC-2: recorded identity never the stop target; stale-launched reason
# -----------------------------------------------------------------------

RECORDED_IDENTITY_NOT_STOP_TARGET_PHRASE = (
    "The recorded session identity is never used as the stop target on "
    "this branch"
)
STALE_LAUNCHED_INVOCATION_PHRASE = (
    "invoke `em-workflow/scripts/journal-append-failed.py` exactly once, "
    "with the task id and reason `stale-launched`"
)


class TestI2bRecordedIdentityAndStaleLaunchedReason(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-4: the recorded-identity statement and
    the `stale-launched` helper invocation sentence belong to the script now
    and are absent from I.2.b. The test names are kept; each assertion is an
    absence assertion or a proof against the pre-change sample."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.sample = _normalize_ws(PRE_CHANGE_EXTENDED_CHAIN_SAMPLE)

    def test_recorded_identity_never_stop_target(self):
        # Converted to an absence assertion (the name is kept).
        self.assertNotIn(RECORDED_IDENTITY_NOT_STOP_TARGET_PHRASE, self.i2b)

    def test_stale_launched_invocation_named(self):
        # Converted to an absence assertion (the name is kept).
        self.assertNotIn(STALE_LAUNCHED_INVOCATION_PHRASE, self.i2b)

    def test_negative_proof_identity_statement_absent_when_removed(self):
        self.assertIn(RECORDED_IDENTITY_NOT_STOP_TARGET_PHRASE, self.sample)

    def test_negative_proof_invocation_absent_when_removed(self):
        self.assertIn(STALE_LAUNCHED_INVOCATION_PHRASE, self.sample)


class TestPlanModeSentencesPresent(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-1, AC-3 (FR8): I.2.b step 1 states the
    plan-mode invocation, the unresolved-RECOVER_SCRIPT rule and the
    mixed-outcome rule."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))

    def test_each_new_sentence_present(self):
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.i2b)

    def test_forged_sanity_each_sentence_detected_if_removed(self):
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b.replace(phrase, ""))

    def test_new_sentences_absent_from_the_pre_change_sample(self):
        sample = _normalize_ws(PRE_CHANGE_EXTENDED_CHAIN_SAMPLE)
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, sample)


# --- AC-3: Stale-`launched` caveat gains the fifth mechanism -------------

CAVEAT_NEITHER_EVENT_PHRASE = (
    "a stop that delivers neither a subagent-stop nor a stop-tool event"
)
CAVEAT_EXTENDED_BRANCH_PHRASE = (
    "orphan-recovery attempt's extended same-session branch"
)


class TestCaveatCoversFifthMechanism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.caveat = _normalize_ws(_caveat_section(_read_implement_phase()))

    def test_covers_neither_event_stop(self):
        self.assertIn(CAVEAT_NEITHER_EVENT_PHRASE, self.caveat)

    def test_names_extended_same_session_branch(self):
        self.assertIn(CAVEAT_EXTENDED_BRANCH_PHRASE, self.caveat)

    def test_negative_proof_neither_event_phrase_absent_when_removed(self):
        forged = self.caveat.replace(CAVEAT_NEITHER_EVENT_PHRASE, "")
        self.assertNotIn(CAVEAT_NEITHER_EVENT_PHRASE, forged)

    def test_negative_proof_extended_branch_absent_when_removed(self):
        forged = self.caveat.replace(CAVEAT_EXTENDED_BRANCH_PHRASE, "")
        self.assertNotIn(CAVEAT_EXTENDED_BRANCH_PHRASE, forged)


# --- AC-4: writer-set paragraph additive value + unchanged writer set ----

SCHEMA_STALE_LAUNCHED_ADDITIVE_PHRASE = (
    "also appends `failed` with reason `stale-launched`, a second "
    "additive value of the existing `failed` reason field, adding no "
    "writer"
)

WRITER_SET_START_MARKER = "Its writer set is unambiguous"
# set-aside-launch-prompt-scripts/task0003: the paragraph's last helper
# sentence names the record mode of `set-aside-task.py` as the caller of
# the helper (a caller, adding no writer), so the writer enumeration ends
# where that sentence begins; the caller is not a sixth writer. That
# sentence itself is pinned by tests/test_set_aside_script_docs.py.
WRITER_SET_END_MARKER = "invoked only by the record mode of"

EXPECTED_WRITER_NAMES = frozenset(
    {
        "merge-task.sh",
        "queue_launch_guard.py",
        "queue_failure_net.py",
        "queue_taskstop_net.py",
        "journal-append-failed.py",
    }
)

_BACKTICK_NAME_RE = re.compile(r"`([\w./-]+)`")


def _writer_set_slice(text):
    return _slice(text, WRITER_SET_START_MARKER, WRITER_SET_END_MARKER) + (
        WRITER_SET_END_MARKER
    )


def _extract_script_names(slice_text):
    names = set()
    for match in _BACKTICK_NAME_RE.findall(slice_text):
        basename = match.rsplit("/", 1)[-1]
        if basename.endswith(".py") or basename.endswith(".sh"):
            names.add(basename)
    return names


class TestWorkflowSchemaWriterSetAdditiveAndUnchanged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _read_workflow_schema()
        cls.normalized = _normalize_ws(cls.section)
        cls.writer_slice = _writer_set_slice(cls.section)

    def test_states_stale_launched_additive_value(self):
        self.assertIn(SCHEMA_STALE_LAUNCHED_ADDITIVE_PHRASE, self.normalized)

    def test_negative_proof_additive_phrase_absent_when_removed(self):
        forged = self.normalized.replace(SCHEMA_STALE_LAUNCHED_ADDITIVE_PHRASE, "")
        self.assertNotIn(SCHEMA_STALE_LAUNCHED_ADDITIVE_PHRASE, forged)

    def test_writer_set_enumeration_unchanged(self):
        names = _extract_script_names(self.writer_slice)
        self.assertEqual(names, EXPECTED_WRITER_NAMES)

    def test_negative_proof_added_writer_is_detected(self):
        forged = self.writer_slice.replace(
            "`merge-task.sh`", "`merge-task.sh`, `queue_new_writer.py`"
        )
        names = _extract_script_names(forged)
        self.assertNotEqual(names, EXPECTED_WRITER_NAMES)
        self.assertIn("queue_new_writer.py", names)

    def test_negative_proof_removed_writer_is_detected(self):
        forged = self.writer_slice.replace("`queue_failure_net.py`", "")
        names = _extract_script_names(forged)
        self.assertNotEqual(names, EXPECTED_WRITER_NAMES)
        self.assertNotIn("queue_failure_net.py", names)


# --- AC-5: abort-phase bullet attribution + batch paragraph unchanged ----

# implement-queue-state-script/task0004: the interactive abort-phase bullet no
# longer states the per-task attribution of the two reasons; it writes the
# value the queue state script reports as `failure_policy.abort_failed_kind`
# (the case table of the script's own tests holds the attribution). The
# bullet is read from its label up to the no-skip paragraph.
ABORT_BOTH_REASONS_PHRASE = (
    "the failing task's failure originates from a journal `failed` event "
    "whose reason is `orphaned` or `stale-launched`"
)
# workflow-transition-script/task0003: the bullet runs the `abort` op, whose
# own run of the queue state script supplies the value.
ABORT_SCRIPT_VALUE_PHRASE = (
    "valued `failure_policy.abort_failed_kind` of the queue state script run "
    "it makes at the moment the abort runs"
)
ABORT_BULLET_START = "- **abort phase**"
ABORT_BULLET_END = "There is NO skip option"

# The batch-mode paragraph's byte pin. implement-queue-state-script/task0002
# rewrote that paragraph to read the queue state script's output
# (`retry_allowed`, `retry_mode`, `abort_failed_kind`), so the new bytes are
# pinned by their sha256 digest instead of a literal.
# workflow-transition-script/task0003 rewrote its abort sentence to name the
# `abort` op, so the digest is recomputed over the same slice.
# workflow-transition-script/task0008 replaced the paragraph's last sentence
# (the launch op writes the retry-consumed record; the orchestrator writes no
# `notes` for it), so the digest is recomputed over the same slice again.
BATCH_PARAGRAPH_SHA256 = "3f5afac3b8998bc2200d89db7656c75f5b9134a8d6a5952d0873f36f33f62a18"


class TestAbortBulletAttributesBothReasons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i2c_raw = _i2c_section(_read_implement_phase())
        cls.i2c = _normalize_ws(cls.i2c_raw)

    def _abort_bullet(self, text):
        start = text.index(ABORT_BULLET_START)
        return text[start:text.index(ABORT_BULLET_END, start)]

    # The two tests below keep their names (test IDs are recorded elsewhere);
    # their assertions now pin the script-valued abort of task0004.
    def test_abort_bullet_attributes_orphaned_or_stale_launched(self):
        bullet = self._abort_bullet(self.i2c)
        self.assertIn(ABORT_SCRIPT_VALUE_PHRASE, bullet)
        self.assertNotIn(ABORT_BOTH_REASONS_PHRASE, self.i2c)

    def test_negative_proof_stale_launched_disjunct_absent_when_removed(self):
        forged = self._abort_bullet(self.i2c).replace(
            "`failure_policy.abort_failed_kind`", "`failed_kind`"
        )
        self.assertNotIn(ABORT_SCRIPT_VALUE_PHRASE, forged)
        forged = self.i2c + (
            " `infra` when " + ABORT_BOTH_REASONS_PHRASE + ", `decision` otherwise"
        )
        self.assertIn(ABORT_BOTH_REASONS_PHRASE, forged)

    def test_batch_paragraph_byte_identical_to_pre_change_text(self):
        actual = _batch_paragraph(self.i2c_raw)
        self.assertEqual(
            hashlib.sha256(actual.encode("utf-8")).hexdigest(),
            BATCH_PARAGRAPH_SHA256,
        )

    def test_negative_proof_batch_paragraph_mismatch_detected(self):
        actual = _batch_paragraph(self.i2c_raw)
        forged = actual.replace("`decision`", "`infra`") + " "
        self.assertNotEqual(
            hashlib.sha256(forged.encode("utf-8")).hexdigest(),
            BATCH_PARAGRAPH_SHA256,
        )


# --- AC-8: module imports only the standard library ----------------------


class TestModuleImportsStdlibOnly(unittest.TestCase):
    def test_module_uses_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        allowed = {"ast", "hashlib", "re", "unittest", "pathlib"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, allowed, f"non-stdlib import: {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, allowed, f"non-stdlib import: {node.module}")


if __name__ == "__main__":
    unittest.main()
