"""Tests for task0005 (batch-nonterminal-turn-result): the resume of a
journal-merged task in `em-workflow/references/implement-phase.md` -- the
routing order after the Resume reconcile, the live implementer, a task that is
`failed` in workflow.yaml while the journal says `merged`, and the resume that
finds every task already `merged`.

Covers task0005 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0005.md). One test class
per scenario:

- AC-2 (TS-7), `TestScenarioMixedPendingAndFailed`: the Supporting cast Resume
  paragraph states the five-branch routing order, in that order. The Resume
  reconcile paragraph and Step I.0's unrecorded-merged paragraph cite it and do
  not restate it. For a resume with both a `failed` and a `pending` task, the
  entry goes to I.2.c and selects no `pending` task.
- AC-3 (TS-7, TM-2), `TestScenarioLiveImplementer`: an unrecorded merged task
  with unresolved liveness is not set `merged` in this entry, no cleanup runs,
  nothing is selected, Step I.3 is not entered, and the entry takes the
  gate-rejected terminal naming the task. The clause "the state update still
  applies" no longer occurs.
- AC-4 (TS-7), `TestScenarioFailedPlusJournalMergedInBatch`: a task that is
  `failed` in workflow.yaml with journal last event `merged` gets no automatic
  retry in batch, other failed tasks keep their single retry, the abort phase
  runs once no retry remains and nothing is in flight, and interactive
  handling is unchanged. The Resume reconcile paragraph's failed route cites
  the exception.
- AC-5 (TS-7), `TestScenarioInterruptionBeforeStepI3`: Step I.0 has a
  paragraph after the unrecorded-merged paragraph and before the ABORT
  paragraph that admits `implement` reading `in_progress` with every
  registered task `merged`, runs Step I.1, skips Step I.2, proceeds to Step
  I.3 in the same turn, and states that the ABORT does not apply.

Cross-task safety: this module reads only
`em-workflow/references/implement-phase.md`. It never imports another test
module; every literal is re-declared locally.

Prose assertions compare whitespace-normalized text. A slice is cut from the
raw text, and one assertion never mixes a raw comparison with a normalized one.

Matcher -> negative-proof inventory (each matcher carries a negative proof over
a forged document and a non-vacuity guard showing that the forged document's
unchanged anchors occur in the live text; the forged documents are captured
verbatim from the base revision, not paraphrased):

- `_states_routing_order` (AC-2): negative proof is
  `TestRoutingOrderMatcherCanFail`; non-vacuity guard is
  `test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text`.
- `_cites_routing_order_without_restating` (AC-2): negative proof is
  `TestCitationMatcherCanFail`; non-vacuity guard is
  `test_pre_change_paragraphs_keep_unchanged_anchors_of_the_live_text`.
- `_states_unresolved_liveness_exit` (AC-3): negative proof is
  `TestLiveImplementerMatcherCanFail`; non-vacuity guard is
  `test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text`.
- `_states_failed_plus_journal_merged_batch_rule` (AC-4): negative proof is
  `TestFailedPlusJournalMergedMatcherCanFail`; non-vacuity guard is
  `test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text`.
- `_i0_all_merged_resume_paragraph` (AC-5): negative proof is
  `TestInterruptionMatcherCanFail`; non-vacuity guard is
  `test_pre_change_step_i0_keeps_unchanged_anchors_of_the_live_text`.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

STEP_I0_HEADING = "## Step I.0: Preconditions"
STEP_I1_HEADING = (
    "## Step I.1: Confirm the integration worktree, record the implement baseline"
)
I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
SUPPORTING_CAST_HEADING = "### Supporting cast"
STEP_I3_HEADING = "## Step I.3: Phase completion"

RESUME_LABEL = "**Resume**"
RESUME_RECONCILE_LABEL = "**Resume reconcile**"
REGION_L_OPENING = "For each selected task T"

# --- Step I.0 anchors. ---

I0_UNRECORDED_OPENING = "A mid-phase resume is admitted likewise when"
I0_ABORT_OPENING = "A non-fresh entry that is not a SPEC-change re-entry"
I0_ABORT_SENTENCE_FRAGMENT = (
    "is therefore a protocol error, not a fresh idle state to wait out: ABORT "
    "the phase immediately with a clear report naming the offending "
    "workflow.yaml state, rather than looping through Step I.2 with nothing to "
    "launch."
)
I0_STEP_A6_OPENING = "The failed-entry restoration of"
# One source line, so that the raw-text locators below find it.
I0_ALL_MERGED_OPENING = (
    "A resume is admitted as well when `implement` reads `in_progress` and"
)
I0_ALL_MERGED_PHRASES = (
    "A resume is admitted as well when `implement` reads `in_progress` and "
    "every registered task is `merged` in workflow.yaml",
    "the original process ended after the wake commit that recorded the last "
    "merge and before Step I.3's commit",
    "Step I.1 runs as usual",
    "Step I.2 is skipped",
    "the phase proceeds in the same turn to Step I.3",
    "The ABORT below does not apply to this entry.",
)

# --- Routing order (AC-2). ---

ROUTING_INTRO_PHRASE = (
    "After the reconcile one routing order applies to the entry, and this "
    "paragraph is the one place it is stated; the first matching branch "
    "applies"
)
ROUTING_BRANCH_ANCHORS = (
    "A Residual outcome, or any task with unresolved liveness, takes the "
    "existing gate-rejected terminal: nothing is selected and Step I.3 is not "
    "entered.",
    "Otherwise, any task whose reconciled state is `failed`, or whose "
    "workflow.yaml status is `failed`, sends the entry to I.2.c's failure "
    "handling, whether or not anything is launchable. No `pending` task is "
    "selected in this entry; selection resumes only as I.2.c allows. This "
    "branch does not apply when some task is still in-flight whose completion "
    "notification the current process cannot receive (it holds no "
    "outstanding `Task()` for it); branch 4 applies instead.",
    "Otherwise, any `pending` task goes to normal selection and launch, only "
    "when the selection (after free slots, per I.2.a's selection rules) is at "
    "least one.",
    "Otherwise, any task remains in-flight whose completion notification the "
    "current process cannot receive (for example, one whose implementer a "
    "separate process is judged to still be running) while the current "
    "process holds no outstanding `Task()` and the selection would be zero: "
    "Step I.3 is not entered, and the turn takes the stop branch instead of "
    "waiting for a wake that will not arrive.",
    "Otherwise, when every task is `merged`, the phase proceeds to I.3 in the "
    "same turn.",
)
NO_PENDING_SELECTED_PHRASE = "No `pending` task is selected in this entry"
# The sentence the live document replaced: it names no precedence.
OLD_ROUTING_SENTENCE = (
    "a `failed` task goes to I.2.c, `pending` tasks go to selection"
)
ROUTING_CITATION_PHRASE = (
    "the routing order stated in the Resume paragraph at the end of Step I.2"
)
RECONCILE_ROUTING_CITATION_PHRASE = (
    "the routing order that applies once it has run, are stated in the Resume "
    "paragraph at the end of Step I.2 (cited, not restated)"
)
I0_ROUTING_CITATION_PHRASE = (
    "the routing order stated in the Resume paragraph at the end of Step I.2 "
    "applies (cited, not restated)"
)

# --- Unresolved liveness (AC-3). ---

LIVENESS_EXIT_PHRASES = (
    "An unrecorded merged task has unresolved liveness when",
    "Such a task is not set `merged` in this entry",
    "cleanup does not run for it",
    "The entry selects nothing and does not enter Step I.3",
    "it takes the existing gate-rejected terminal, and the report names the "
    "task",
)
OLD_STATE_UPDATE_CLAUSE = "the state update still applies"
OLD_CLEANUP_DEFERRED_CLAUSE = "cleanup is deferred"

# --- Failed in workflow.yaml, merged in the journal (AC-4). ---

FAILED_PLUS_MERGED_PHRASES = (
    "When its journal's last event is `merged`, a batch run selects no "
    "automatic retry for it",
    "Other failed tasks keep their single retry of `implement.failed-task`",
    "When no retry remains to dispatch and nothing is in flight, the abort "
    "phase runs",
    "`references/batch-terminal-line.md`'s `## Stop point coverage` states",
    "Interactive handling is unchanged.",
)
FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE = (
    "A task whose workflow.yaml status is already `failed` is not re-set to "
    "`merged` and goes to I.2.c's failure handling."
)
RECONCILE_FAILED_EXCEPTION_PHRASE = (
    "save a task that is `failed` in workflow.yaml while its journal last "
    "event is `merged`, which gets no automatic retry in batch (the Resume "
    "paragraph at the end of Step I.2, cited, not restated)"
)

# --- Anchors of the forged documents that the live text keeps unchanged. ---

RESUME_UNCHANGED_ANCHORS = (
    "rebuilds state from four sources, never from memory",
    "the wake-phase reconcile (I.2.b) is what re-derives in-flight/failed/"
    "merged classification",
    "A task whose workflow.yaml status is already `failed` is not re-set to "
    "`merged` and goes to I.2.c's failure handling.",
    "A task whose journal's last event is `merged` and whose ancestor check "
    "succeeds is set `merged` without a report",
    "A turn never ends with no outstanding `Task()` and no task to launch",
)
I0_UNCHANGED_ANCHORS = (
    I0_UNRECORDED_OPENING,
    "The entry is handed to Step I.1 → Step I.2.a's Resume reconcile",
    "The ABORT below does not apply to this entry.",
    I0_ABORT_OPENING,
    "ABORT the phase immediately with a clear report naming the offending "
    "workflow.yaml state",
)

# --- Verbatim pre-change wording, captured from the base revision by script,
# not paraphrased. ---

PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH = (
    '   A mid-phase resume is admitted likewise when `implement` reads\n'
    "   `in_progress` and at least one registered task's last journal event is\n"
    '   `merged` while workflow.yaml has not yet recorded that merge (the\n'
    '   original process ended between the merge and the workflow.yaml update).\n'
    "   The entry is handed to Step I.1 → Step I.2.a's Resume reconcile, which\n"
    '   runs the existing ancestry check before updating the state. After the\n'
    '   reconcile, the existing Step I.2 routing applies (a `failed` task goes to\n'
    '   I.2.c, `pending` tasks go to normal selection and launch, and only when\n'
    '   every task is `merged` does the phase proceed to Step I.3). The ABORT below does not apply to this entry. This\n'
    '   condition and the Resume paragraph of Step I.2.a refer to the same fact.\n'
    '\n'
)

PRE_CHANGE_I0_ABORT_PARAGRAPH = (
    '   A non-fresh entry that is not a SPEC-change re-entry and satisfies\n'
    '   neither the rework nor the auto-resume condition — every task `merged`\n'
    '   (or otherwise none `pending`), and no task whose reconciled state is\n'
    '   `failed` — is therefore a protocol error, not a fresh idle state to\n'
    '   wait out: ABORT the phase immediately with a clear report naming the\n'
    '   offending workflow.yaml state, rather than looping through Step I.2\n'
    '   with nothing to launch. An entry for which any identification condition\n'
    '   above does not hold is not a SPEC-change re-entry and falls here.\n'
    '\n'
)

PRE_CHANGE_RESUME_RECONCILE_PARAGRAPH = (
    '**Resume reconcile**: on the entry into Step I.2.a from Step I.1 — a\n'
    '`/em-workflow:develop` re-entry mid-implement, in an interactive run and in a\n'
    "`--batch` run alike — when at least one task's journal last event is\n"
    "`launched`, run I.2.b step 1's reconcile for those tasks as written, before\n"
    'any task is selected in this entry and before this turn ends. The same\n'
    "reconcile also covers each task whose journal's last event is `merged` while\n"
    "workflow.yaml's status is `pending` or `in_progress`; those tasks are handled\n"
    'per the Resume paragraph at the end of Step I.2 (cited, not restated). This paragraph\n'
    'cites that step and restates none of it: I.2.b step 1 alone decides whether a\n'
    "task's recorded agent is live and whether a terminal `failed` is appended,\n"
    'and this paragraph decides neither. It does not apply on the re-entry from\n'
    "I.2.b step 5, nor on the re-launch after I.2.c's retry. The outcomes route\n"
    "as follows: a task the reconcile leaves `failed` goes to I.2.c's failure\n"
    'handling below (batch: the single retry of `implement.failed-task` in\n'
    '`references/batch-policies.yaml`), whichever reason its `failed` event\n'
    "carries (`orphaned`, `stale-launched`, or the stop-tool recorder's); a\n"
    'Residual outcome takes the existing gate-rejected terminal; otherwise\n'
    "selection continues with the reconciled in-flight set. Where I.2.c's\n"
    'failure handling or that terminal needs a write that a wake makes in I.2.b\n'
    'step 3, that step is cited and the write is made as it states, not\n'
    'restated here. The turn never ends waiting for a completion notification\n'
    'while no implementer `Task()` call of the current process is outstanding.\n'
    "When the entry still ends at this section's turn end below, that turn is\n"
    'the launch turn.\n'
    '\n'
)

PRE_CHANGE_RESUME_SECTION = (
    '**Resume**: a `/em-workflow:develop` re-entry mid-implement rebuilds state\n'
    'from four sources, never from memory: workflow.yaml (`tasks.*.status`), the\n'
    'journal (last-event-per-task replay), git actual state (worktree\n'
    'existence, `merge-base --is-ancestor`), and the agent index (`agents.jsonl`,\n'
    'cited from the Agent index writer bullet above, not restated here) as a\n'
    'resolution aid for stops and for I.2.b step\n'
    "1's recovery check — it carries no status\n"
    'semantics of its own. The\n'
    'I.2.a resume guard governs\n'
    'worktree re-creation exactly as before; the wake-phase reconcile (I.2.b) is\n'
    'what re-derives in-flight/failed/merged classification — before the turn\n'
    "ends, by I.2.a's **Resume reconcile** paragraph, when tasks were left\n"
    "`launched`, and on the next wake otherwise. The reconcile's targets also\n"
    "include every task whose journal's last event is `merged` while\n"
    "workflow.yaml's status is `pending` or `in_progress`: it runs I.2.b step\n"
    "1's ancestor check and steps 2-3's state update for each such task before\n"
    'the turn ends. A task whose workflow.yaml status is already `failed` is not\n'
    "re-set to `merged` and goes to I.2.c's failure handling. After the update,\n"
    'the existing Step I.2 branches route: a `failed` task goes to I.2.c,\n'
    '`pending` tasks go to selection, and when every task is `merged`, the phase\n'
    'proceeds to I.3 in the same turn. For such a task, the missing completion report is not a `failed`\n'
    'basis: step 3\'s "malformed/missing report → treat as `failed`" does not\n'
    'apply, because no implementer returns a report on this path. A task whose\n'
    "journal's last event is `merged` and whose ancestor check succeeds is\n"
    "set `merged` without a report. The report's changed-file scope (deviation\n"
    'admission) cannot be verified on this path, and that is stated, not\n'
    'inferred. Each task newly confirmed `merged` this way then gets I.2.b\n'
    "step 4's worktree and branch cleanup before the next task selection or\n"
    "Step I.3, but only after I.2.b step 1's liveness determination (cited, not\n"
    'restated) judges the original implementer ended: a `merged` journal event\n'
    'does not prove it exited. If the implementer is judged still running or\n'
    'cannot be judged ended, keep the worktree and branch (cleanup is deferred;\n'
    'the state update still applies) and report it. A turn never ends with no outstanding `Task()` and no task to launch\n'
    'while a task remains in-flight (for example, one whose implementer a\n'
    'separate process is judged to still be running): that case stops with an\n'
    'existing stop reason instead of waiting for a wake that will not arrive.\n'
    '\n'
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def _slice(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _step_i0(text):
    return _slice(text, STEP_I0_HEADING, STEP_I1_HEADING)


def _i2a_region(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _resume_section(text):
    """The Supporting cast Resume paragraph: from its label up to Step I.3."""
    cast = _slice(text, SUPPORTING_CAST_HEADING, STEP_I3_HEADING)
    return cast[cast.index(RESUME_LABEL):]


def _reconcile_paragraph(text):
    """The I.2.a **Resume reconcile** paragraph, up to the paragraph that opens
    "For each selected task T"."""
    i2a = _i2a_region(text)
    start = i2a.index(RESUME_RECONCILE_LABEL)
    return i2a[start:i2a.index(REGION_L_OPENING, start)]


def _i0_unrecorded_paragraph(step_i0):
    """Step I.0's unrecorded-merged paragraph: from its opening up to the next
    admission or ABORT paragraph."""
    start = step_i0.index(I0_UNRECORDED_OPENING)
    ends = [
        step_i0.find(marker, start + 1)
        for marker in (I0_ALL_MERGED_OPENING, I0_ABORT_OPENING)
    ]
    end = min(i for i in ends if i != -1)
    return step_i0[start:end]


def _forged_step_i0(*paragraphs):
    """A Step I.0 skeleton around the given paragraphs, in order."""
    return (
        f"{STEP_I0_HEADING}\n\n1. Read workflow.yaml.\n\n"
        + "".join(paragraphs)
        + "   The failed-entry restoration of `skills/develop/SKILL.md` Step A.6\n"
        "   sets `implement` back to `pending`.\n\n"
        f"{STEP_I1_HEADING}\n"
    )


def _forged_supporting_cast(resume_section):
    return (
        f"{SUPPORTING_CAST_HEADING}: journal, hooks, resume\n\n"
        "**Stale-`launched` caveat**: placeholder.\n\n"
        f"{resume_section}\n{STEP_I3_HEADING}\n"
    )


def _swap(text, first, second):
    """`text` with the two anchors exchanged, so every branch is still present
    but the order differs."""
    a = text.index(first)
    b = text.index(second)
    assert a < b and a + len(first) <= b
    return (
        text[:a] + second + text[a + len(first):b] + first
        + text[b + len(second):]
    )


# ---------------------------------------------------------------------------
# Matchers
# ---------------------------------------------------------------------------


def _states_routing_order(section):
    """AC-2: the five branches appear, in the fixed order, after the
    first-match intro, and the failed branch selects no `pending` task."""
    text = _normalize_ws(section)
    if ROUTING_INTRO_PHRASE not in text:
        return False
    if OLD_ROUTING_SENTENCE in text:
        return False
    positions = [text.find(anchor) for anchor in ROUTING_BRANCH_ANCHORS]
    if any(p == -1 for p in positions):
        return False
    if positions != sorted(positions) or len(set(positions)) != len(
        ROUTING_BRANCH_ANCHORS
    ):
        return False
    return text.find(ROUTING_INTRO_PHRASE) < positions[0] and (
        NO_PENDING_SELECTED_PHRASE in text[positions[1]:positions[2]]
    )


def _cites_routing_order_without_restating(paragraph, citation_phrase):
    """AC-2: a citing paragraph names the Resume paragraph's routing order and
    carries none of the five branches."""
    text = _normalize_ws(paragraph)
    return citation_phrase in text and not any(
        anchor in text for anchor in ROUTING_BRANCH_ANCHORS
    ) and OLD_ROUTING_SENTENCE not in text


def _states_unresolved_liveness_exit(section):
    """AC-3: the four statements plus the gate-rejected terminal naming the
    task, and neither the old clause nor a deferred cleanup."""
    text = _normalize_ws(section)
    return all(phrase in text for phrase in LIVENESS_EXIT_PHRASES) and (
        OLD_STATE_UPDATE_CLAUSE not in text
        and OLD_CLEANUP_DEFERRED_CLAUSE not in text
    )


def _states_failed_plus_journal_merged_batch_rule(section):
    """AC-4: no automatic retry for the task, other failed tasks keep theirs,
    the abort phase follows, and interactive handling is unchanged."""
    text = _normalize_ws(section)
    return FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE in text and all(
        phrase in text for phrase in FAILED_PLUS_MERGED_PHRASES
    )


def _reconcile_names_failed_exception(paragraph):
    return RECONCILE_FAILED_EXCEPTION_PHRASE in _normalize_ws(paragraph)


def _i0_all_merged_resume_paragraph(step_i0):
    """AC-5: the paragraph that admits `in_progress` with every registered
    task `merged`, placed after the unrecorded-merged paragraph and before the
    ABORT paragraph. Returns it, or None when it is missing or misplaced."""
    start = step_i0.find(I0_ALL_MERGED_OPENING)
    if start == -1:
        return None
    unrecorded = step_i0.find(I0_UNRECORDED_OPENING)
    abort = step_i0.find(I0_ABORT_OPENING)
    if unrecorded == -1 or abort == -1:
        return None
    if not unrecorded < start < abort:
        return None
    paragraph = step_i0[start:abort]
    normalized = _normalize_ws(paragraph)
    if not all(phrase in normalized for phrase in I0_ALL_MERGED_PHRASES):
        return None
    return paragraph


# ---------------------------------------------------------------------------
# AC-2: mixed pending and failed -> I.2.c first, no pending selected
# ---------------------------------------------------------------------------


class TestScenarioMixedPendingAndFailed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.resume = _resume_section(text)
        cls.reconcile = _reconcile_paragraph(text)
        cls.step_i0 = _step_i0(text)

    def test_ac2_resume_paragraph_states_the_five_branches_in_order(self):
        self.assertTrue(_states_routing_order(self.resume))

    def test_ac2_failed_entry_selects_no_pending_task(self):
        text = _normalize_ws(self.resume)
        failed_branch = text.index(ROUTING_BRANCH_ANCHORS[1])
        pending_branch = text.index(ROUTING_BRANCH_ANCHORS[2])
        self.assertLess(failed_branch, pending_branch)
        self.assertIn(
            NO_PENDING_SELECTED_PHRASE, text[failed_branch:pending_branch]
        )

    def test_ac2_order_is_stated_once_in_the_document(self):
        text = _normalize_ws(_read())
        for anchor in ROUTING_BRANCH_ANCHORS:
            with self.subTest(anchor=anchor[:40]):
                self.assertEqual(text.count(anchor), 1)

    def test_ac2_old_sentence_without_precedence_is_gone(self):
        self.assertNotIn(OLD_ROUTING_SENTENCE, _normalize_ws(_read()))

    def test_ac2_reconcile_paragraph_cites_the_order(self):
        self.assertTrue(
            _cites_routing_order_without_restating(
                self.reconcile, RECONCILE_ROUTING_CITATION_PHRASE
            )
        )

    def test_ac2_step_i0_unrecorded_paragraph_cites_the_order(self):
        paragraph = _i0_unrecorded_paragraph(self.step_i0)
        self.assertTrue(
            _cites_routing_order_without_restating(
                paragraph, I0_ROUTING_CITATION_PHRASE
            )
        )

    def test_ac2_step_i0_unrecorded_paragraph_keeps_its_admission(self):
        text = _normalize_ws(_i0_unrecorded_paragraph(self.step_i0))
        for anchor in (
            "`in_progress` and at least one registered task's last journal "
            "event is `merged` while workflow.yaml has not yet recorded that "
            "merge",
            "The entry is handed to Step I.1 → Step I.2.a's Resume "
            "reconcile",
            "The ABORT below does not apply to this entry.",
        ):
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, text)


class TestRoutingOrderMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for `_states_routing_order`."""

    @classmethod
    def setUpClass(cls):
        cls.live = _resume_section(_read())

    def test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text(
        self,
    ):
        # Non-vacuity guard: the forged document is a real excerpt, so a
        # rejection below means "no routing order", not "unrelated fixture".
        pre = _normalize_ws(PRE_CHANGE_RESUME_SECTION)
        live = _normalize_ws(self.live)
        for anchor in RESUME_UNCHANGED_ANCHORS:
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre)
                self.assertIn(anchor, live)

    def test_accepts_the_live_resume_paragraph(self):
        self.assertTrue(_states_routing_order(self.live))

    def test_rejects_the_pre_change_resume_paragraph(self):
        self.assertIn(
            OLD_ROUTING_SENTENCE, _normalize_ws(PRE_CHANGE_RESUME_SECTION)
        )
        self.assertFalse(_states_routing_order(PRE_CHANGE_RESUME_SECTION))

    def test_rejects_a_paragraph_that_keeps_the_sentence_without_precedence(
        self,
    ):
        forged = self.live + (
            "\nAfter the update, the existing Step I.2 branches route: "
            "a `failed` task goes to I.2.c, `pending` tasks go to selection.\n"
        )
        self.assertFalse(_states_routing_order(forged))

    def test_rejects_a_paragraph_with_two_branches_swapped(self):
        text = _normalize_ws(self.live)
        for first, second in (
            (0, 1),
            (1, 2),
            (2, 3),
            (3, 4),
            (0, 3),
            (0, 4),
        ):
            with self.subTest(swapped=(first, second)):
                forged = _swap(
                    text,
                    ROUTING_BRANCH_ANCHORS[first],
                    ROUTING_BRANCH_ANCHORS[second],
                )
                self.assertNotEqual(forged, text)
                self.assertFalse(_states_routing_order(forged))

    def test_rejects_a_paragraph_missing_any_one_branch(self):
        text = _normalize_ws(self.live)
        for index, anchor in enumerate(ROUTING_BRANCH_ANCHORS):
            with self.subTest(missing_branch=index + 1):
                forged = text.replace(anchor, "")
                self.assertNotEqual(forged, text)
                self.assertFalse(_states_routing_order(forged))

    def test_rejects_a_failed_branch_that_does_not_stop_pending_selection(
        self,
    ):
        text = _normalize_ws(self.live)
        forged = text.replace(
            " " + NO_PENDING_SELECTED_PHRASE
            + "; selection resumes only as I.2.c allows.",
            "",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_routing_order(forged))

    def test_rejects_a_paragraph_without_the_first_match_intro(self):
        text = _normalize_ws(self.live)
        forged = text.replace(ROUTING_INTRO_PHRASE, "")
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_routing_order(forged))


class TestCitationMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_cites_routing_order_without_restating`."""

    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.reconcile = _reconcile_paragraph(text)
        cls.i0 = _i0_unrecorded_paragraph(_step_i0(text))

    def test_pre_change_paragraphs_keep_unchanged_anchors_of_the_live_text(
        self,
    ):
        pre_i0 = _normalize_ws(PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH)
        live_i0 = _normalize_ws(self.i0)
        for anchor in (
            "The entry is handed to Step I.1 → Step I.2.a's Resume "
            "reconcile",
            "The ABORT below does not apply to this entry.",
        ):
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre_i0)
                self.assertIn(anchor, live_i0)
        pre_reconcile = _normalize_ws(PRE_CHANGE_RESUME_RECONCILE_PARAGRAPH)
        live_reconcile = _normalize_ws(self.reconcile)
        for anchor in (
            "I.2.b step 1 alone decides whether a task's recorded agent is "
            "live",
            "a Residual outcome takes the existing gate-rejected terminal",
        ):
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre_reconcile)
                self.assertIn(anchor, live_reconcile)

    def test_accepts_the_live_citing_paragraphs(self):
        self.assertTrue(
            _cites_routing_order_without_restating(
                self.reconcile, RECONCILE_ROUTING_CITATION_PHRASE
            )
        )
        self.assertTrue(
            _cites_routing_order_without_restating(
                self.i0, I0_ROUTING_CITATION_PHRASE
            )
        )

    def test_rejects_the_pre_change_citing_paragraphs(self):
        self.assertFalse(
            _cites_routing_order_without_restating(
                PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
                I0_ROUTING_CITATION_PHRASE,
            )
        )
        self.assertFalse(
            _cites_routing_order_without_restating(
                PRE_CHANGE_RESUME_RECONCILE_PARAGRAPH,
                RECONCILE_ROUTING_CITATION_PHRASE,
            )
        )

    def test_rejects_a_citing_paragraph_that_restates_a_branch(self):
        for anchor in ROUTING_BRANCH_ANCHORS:
            with self.subTest(anchor=anchor[:40]):
                forged = self.reconcile + " " + anchor
                self.assertFalse(
                    _cites_routing_order_without_restating(
                        forged, RECONCILE_ROUTING_CITATION_PHRASE
                    )
                )

    def test_rejects_a_citing_paragraph_that_keeps_the_old_sentence(self):
        forged = self.i0 + (
            " After the reconcile, the existing Step I.2 routing applies "
            "(" + OLD_ROUTING_SENTENCE + ")."
        )
        self.assertFalse(
            _cites_routing_order_without_restating(
                forged, I0_ROUTING_CITATION_PHRASE
            )
        )


# ---------------------------------------------------------------------------
# AC-3: a live implementer (unresolved liveness)
# ---------------------------------------------------------------------------


class TestScenarioLiveImplementer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.text = text
        cls.resume = _resume_section(text)
        cls.reconcile = _reconcile_paragraph(text)

    def test_ac3_resume_paragraph_states_the_liveness_exit(self):
        self.assertTrue(_states_unresolved_liveness_exit(self.resume))

    def test_ac3_the_state_update_still_applies_clause_is_gone_everywhere(
        self,
    ):
        self.assertNotIn(OLD_STATE_UPDATE_CLAUSE, _normalize_ws(self.text))

    def test_ac3_liveness_is_cited_from_step_1_not_restated(self):
        text = _normalize_ws(self.resume)
        self.assertIn(
            "The original implementer is judged ended only when a positive "
            "end signal for that specific launch is observed, the same "
            "evidence I.2.b step 1 accepts for its own launched candidates "
            "(cited, not restated)",
            text,
        )

    def test_ac3_the_exit_is_the_existing_gate_rejected_terminal(self):
        text = _normalize_ws(self.resume)
        self.assertIn(
            "I.2.c's existing cause enumeration for that terminal already "
            "names this state (cited, not restated)",
            text,
        )

    def test_ac3_branch_one_of_the_routing_order_covers_the_liveness_exit(
        self,
    ):
        text = _normalize_ws(self.resume)
        self.assertIn(ROUTING_BRANCH_ANCHORS[0], text)
        self.assertLess(
            text.index("has unresolved liveness when"),
            text.index(ROUTING_BRANCH_ANCHORS[0]),
        )

    def test_ac3_reconcile_paragraph_routes_the_liveness_exit_to_the_terminal(
        self,
    ):
        text = _normalize_ws(self.reconcile)
        self.assertIn(
            "a Residual outcome takes the existing gate-rejected terminal, "
            "and so does an unrecorded merged task with unresolved liveness",
            text,
        )

    def test_ac3_reconcile_paragraph_keeps_the_tm2_guards(self):
        text = _normalize_ws(self.reconcile)
        self.assertNotRegex(text, r"\bstop tool\b|TaskStop")
        self.assertNotRegex(
            text, r"journal-append|journal_append|append helper"
        )
        self.assertNotRegex(
            text,
            r"(?i)\b(?:elapsed|idle|threshold|timeout|timed out|minutes?|"
            r"seconds?|hours?|days?|older than|no activity|stale for)\b",
        )


class TestLiveImplementerMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_states_unresolved_liveness_exit`."""

    @classmethod
    def setUpClass(cls):
        cls.live = _resume_section(_read())

    def test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text(
        self,
    ):
        pre = _normalize_ws(PRE_CHANGE_RESUME_SECTION)
        live = _normalize_ws(self.live)
        for anchor in RESUME_UNCHANGED_ANCHORS:
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre)
                self.assertIn(anchor, live)

    def test_accepts_the_live_resume_paragraph(self):
        self.assertTrue(_states_unresolved_liveness_exit(self.live))

    def test_rejects_the_pre_change_resume_paragraph(self):
        pre = _normalize_ws(PRE_CHANGE_RESUME_SECTION)
        self.assertIn(OLD_STATE_UPDATE_CLAUSE, pre)
        self.assertFalse(
            _states_unresolved_liveness_exit(PRE_CHANGE_RESUME_SECTION)
        )

    def test_rejects_a_paragraph_that_keeps_the_old_clause(self):
        forged = self.live + (
            "\nIf the implementer is judged still running, keep the worktree "
            "and branch (cleanup is deferred; the state update still applies) "
            "and report it.\n"
        )
        self.assertFalse(_states_unresolved_liveness_exit(forged))

    def test_rejects_a_paragraph_that_lets_the_phase_enter_step_i3(self):
        text = _normalize_ws(self.live)
        forged = text.replace(
            "The entry selects nothing and does not enter Step I.3",
            "The entry selects nothing and proceeds to Step I.3",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_unresolved_liveness_exit(forged))

    def test_rejects_a_paragraph_missing_any_one_statement(self):
        text = _normalize_ws(self.live)
        for phrase in LIVENESS_EXIT_PHRASES:
            with self.subTest(phrase=phrase[:40]):
                forged = text.replace(phrase, "")
                self.assertNotEqual(forged, text)
                self.assertFalse(_states_unresolved_liveness_exit(forged))

    def test_rejects_a_paragraph_that_sets_the_task_merged(self):
        text = _normalize_ws(self.live)
        forged = text.replace(
            "Such a task is not set `merged` in this entry",
            "Such a task is set `merged` in this entry",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_unresolved_liveness_exit(forged))


# ---------------------------------------------------------------------------
# AC-4: failed in workflow.yaml, merged in the journal, in batch
# ---------------------------------------------------------------------------


class TestScenarioFailedPlusJournalMergedInBatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.resume = _resume_section(text)
        cls.reconcile = _reconcile_paragraph(text)

    def test_ac4_resume_paragraph_states_the_batch_handling(self):
        self.assertTrue(
            _states_failed_plus_journal_merged_batch_rule(self.resume)
        )

    def test_ac4_the_reason_is_the_launch_guard_denial(self):
        text = _normalize_ws(self.resume)
        self.assertIn(
            "because the launch guard denies a launch whose journal last "
            "event is `merged` (the launch guard bullet above, cited, not "
            "restated)",
            text,
        )

    def test_ac4_failed_kind_follows_the_i2c_rule(self):
        text = _normalize_ws(self.resume)
        self.assertIn(
            "its `failed_kind` follows I.2.c's existing rule, which gives "
            "`decision` for a task whose last event is not `failed`",
            text,
        )

    def test_ac4_reconcile_paragraph_failed_route_cites_the_exception(self):
        self.assertTrue(_reconcile_names_failed_exception(self.reconcile))

    def test_ac4_the_exception_is_stated_in_the_resume_paragraph_only(self):
        text = _normalize_ws(_read())
        self.assertEqual(
            text.count(
                "When its journal's last event is `merged`, a batch run "
                "selects no automatic retry for it"
            ),
            1,
        )

    def test_ac4_i2c_batch_paragraph_is_not_edited(self):
        # The batch retry sentence of I.2.c stays as written; the exception
        # lives in the Resume paragraph.
        text = _normalize_ws(_read())
        self.assertIn(
            "auto-select **retry** ONCE per task (kept worktree, I.2.a resume "
            "guard). A task that fails a second time → **abort phase**",
            text,
        )


class TestFailedPlusJournalMergedMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_states_failed_plus_journal_merged_batch_rule` and
    `_reconcile_names_failed_exception`."""

    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.live = _resume_section(text)
        cls.reconcile = _reconcile_paragraph(text)

    def test_pre_change_resume_section_keeps_unchanged_anchors_of_the_live_text(
        self,
    ):
        pre = _normalize_ws(PRE_CHANGE_RESUME_SECTION)
        live = _normalize_ws(self.live)
        for anchor in (FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE,):
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre)
                self.assertIn(anchor, live)

    def test_accepts_the_live_resume_paragraph(self):
        self.assertTrue(
            _states_failed_plus_journal_merged_batch_rule(self.live)
        )

    def test_rejects_the_pre_change_resume_paragraph(self):
        self.assertFalse(
            _states_failed_plus_journal_merged_batch_rule(
                PRE_CHANGE_RESUME_SECTION
            )
        )

    def test_rejects_a_paragraph_where_the_task_gets_the_single_retry(self):
        text = _normalize_ws(self.live)
        forged = text.replace(
            "a batch run selects no automatic retry for it",
            "a batch run selects the single retry of "
            "`implement.failed-task` for it",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_failed_plus_journal_merged_batch_rule(forged))

    def test_rejects_a_paragraph_missing_any_one_statement(self):
        text = _normalize_ws(self.live)
        for phrase in FAILED_PLUS_MERGED_PHRASES:
            with self.subTest(phrase=phrase[:40]):
                forged = text.replace(phrase, "")
                self.assertNotEqual(forged, text)
                self.assertFalse(
                    _states_failed_plus_journal_merged_batch_rule(forged)
                )

    def test_rejects_a_paragraph_that_re_sets_the_task_merged(self):
        text = _normalize_ws(self.live)
        forged = text.replace(
            FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE,
            "A task whose workflow.yaml status is already `failed` is "
            "re-set to `merged`.",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_states_failed_plus_journal_merged_batch_rule(forged))

    def test_reconcile_exception_matcher_accepts_live_and_rejects_pre_change(
        self,
    ):
        self.assertTrue(_reconcile_names_failed_exception(self.reconcile))
        self.assertFalse(
            _reconcile_names_failed_exception(
                PRE_CHANGE_RESUME_RECONCILE_PARAGRAPH
            )
        )

    def test_reconcile_exception_matcher_rejects_a_route_without_the_citation(
        self,
    ):
        text = _normalize_ws(self.reconcile)
        forged = text.replace(
            " (the Resume paragraph at the end of Step I.2, cited, not "
            "restated)",
            "",
        )
        self.assertNotEqual(forged, text)
        self.assertFalse(_reconcile_names_failed_exception(forged))


# ---------------------------------------------------------------------------
# AC-5: interruption between the last merged commit and Step I.3
# ---------------------------------------------------------------------------


class TestScenarioInterruptionBeforeStepI3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.step_i0 = _step_i0(_read())

    def test_ac5_step_i0_admits_in_progress_with_every_task_merged(self):
        paragraph = _i0_all_merged_resume_paragraph(self.step_i0)
        self.assertIsNotNone(paragraph)

    def test_ac5_the_paragraph_sits_between_the_unrecorded_and_abort_paragraphs(
        self,
    ):
        unrecorded = self.step_i0.index(I0_UNRECORDED_OPENING)
        admitted = self.step_i0.index(I0_ALL_MERGED_OPENING)
        abort = self.step_i0.index(I0_ABORT_OPENING)
        step_a6 = self.step_i0.index(I0_STEP_A6_OPENING)
        self.assertLess(unrecorded, admitted)
        self.assertLess(admitted, abort)
        self.assertLess(abort, step_a6)

    def test_ac5_the_paragraph_is_a_single_paragraph(self):
        paragraph = _i0_all_merged_resume_paragraph(self.step_i0)
        self.assertIsNotNone(paragraph)
        self.assertNotIn("\n\n", paragraph.rstrip())

    def test_ac5_the_abort_sentence_stays_as_written(self):
        self.assertIn(I0_ABORT_SENTENCE_FRAGMENT, _normalize_ws(self.step_i0))
        self.assertEqual(self.step_i0.count(I0_ABORT_OPENING), 1)

    def test_ac5_the_abort_paragraph_is_byte_identical_to_the_base_revision(
        self,
    ):
        start = self.step_i0.index("   " + I0_ABORT_OPENING)
        end = self.step_i0.index("   " + I0_STEP_A6_OPENING)
        self.assertEqual(
            self.step_i0[start:end], PRE_CHANGE_I0_ABORT_PARAGRAPH
        )


class TestInterruptionMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_i0_all_merged_resume_paragraph`."""

    @classmethod
    def setUpClass(cls):
        cls.live = _step_i0(_read())

    def test_pre_change_step_i0_keeps_unchanged_anchors_of_the_live_text(self):
        pre = _normalize_ws(
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH
            + PRE_CHANGE_I0_ABORT_PARAGRAPH
        )
        live = _normalize_ws(self.live)
        for anchor in I0_UNCHANGED_ANCHORS:
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, pre)
                self.assertIn(anchor, live)

    def test_accepts_the_live_step_i0(self):
        self.assertIsNotNone(_i0_all_merged_resume_paragraph(self.live))

    def test_rejects_a_step_i0_built_from_the_pre_change_paragraphs(self):
        forged = _forged_step_i0(
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
            PRE_CHANGE_I0_ABORT_PARAGRAPH,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_step_i0_where_the_paragraph_follows_the_abort(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        forged = _forged_step_i0(
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
            PRE_CHANGE_I0_ABORT_PARAGRAPH,
            paragraph,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_step_i0_where_the_paragraph_precedes_the_unrecorded(
        self,
    ):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        forged = _forged_step_i0(
            paragraph,
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
            PRE_CHANGE_I0_ABORT_PARAGRAPH,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_paragraph_missing_any_one_statement(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        normalized = _normalize_ws(paragraph)
        for phrase in I0_ALL_MERGED_PHRASES:
            with self.subTest(phrase=phrase[:40]):
                edited = normalized.replace(phrase, "")
                self.assertNotEqual(edited, normalized)
                # The matcher reads the raw text, so the forged document is
                # rebuilt around the edited paragraph.
                rebuilt = _forged_step_i0(
                    PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
                    "   " + edited + "\n\n",
                    PRE_CHANGE_I0_ABORT_PARAGRAPH,
                )
                self.assertIsNone(_i0_all_merged_resume_paragraph(rebuilt))

    def test_rejects_a_paragraph_that_does_not_skip_step_i2(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        edited = _normalize_ws(paragraph).replace(
            "Step I.2 is skipped", "Step I.2 runs"
        )
        self.assertNotEqual(edited, _normalize_ws(paragraph))
        rebuilt = _forged_step_i0(
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
            "   " + edited + "\n\n",
            PRE_CHANGE_I0_ABORT_PARAGRAPH,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(rebuilt))


if __name__ == "__main__":
    unittest.main()
