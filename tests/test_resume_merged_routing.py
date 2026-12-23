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

Rewritten under implement-entry-script/task0002 (FR20): Step I.0 now calls
the entry script and acts on the route it returns, so the Step I.0 anchors
below are the counterparts of the old paragraphs in the new item 5: the
`mid_resume` bullet (was the unrecorded-merged paragraph), the `skip_to_i3`
and `all_merged` bullets (was the all-merged resume paragraph), and the ABORT
bullet for a non-zero exit status and `protocol_error` (was the ABORT
paragraph). Every class name and every method name is kept; the
`PRE_CHANGE_I0_*` constants stay as the verbatim negative samples.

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
# Each opening sits on one source line, so that the raw-text locators below
# find it.

I0_UNRECORDED_OPENING = "`mid_resume`: the entry is handed to Step I.1"
I0_ABORT_OPENING = (
    "A non-zero exit status, and `protocol_error`: ABORT the phase"
)
I0_ABORT_SENTENCE_FRAGMENT = (
    "ABORT the phase immediately with a clear report. For `protocol_error` "
    "the report quotes `reason` as data; for a non-zero exit status it names "
    "Step I.0 and the exit status (no document was printed). Step I.1 does "
    "not run."
)
I0_STEP_A6_OPENING = "The failed-entry restoration of"
I0_ALL_MERGED_OPENING = (
    "`skip_to_i3` true (`spec_change`, and `all_merged` with `skip_to_i3`"
)
I0_ALL_MERGED_PHRASES = (
    "`skip_to_i3` true (`spec_change`, and `all_merged` with `skip_to_i3` "
    "true)",
    "Step I.1 runs as usual",
    "Step I.2 is skipped",
    "the phase proceeds in the same turn to Step I.3",
    "`all_merged` with `skip_to_i3` false: the existing gate-rejected "
    "terminal, naming the tasks `reason` lists",
    "Step I.2's Resume reconcile is not entered",
)
# The new raw bullets, pinned byte for byte (the mid_resume bullet and the
# ABORT bullet are also what the forged documents below are built from).
I0_MID_RESUME_BULLET_RAW = (
    "   - `mid_resume`: the entry is handed to Step I.1, then to Step I.2.a's\n"
    "     Resume reconcile, which resolves the tasks that Step I.2.b step 1's\n"
    "     in-flight classification has not reached yet. After the reconcile, the\n"
    "     routing order stated in the Resume paragraph at the end of Step I.2\n"
    "     applies (cited, not restated).\n"
)
I0_ABORT_BULLET_RAW = (
    "   - A non-zero exit status, and `protocol_error`: ABORT the phase\n"
    "     immediately with a clear report. For `protocol_error` the report quotes\n"
    "     `reason` as data; for a non-zero exit status it names Step I.0 and the\n"
    "     exit status (no document was printed). Step I.1 does not run.\n"
    "\n"
)

# --- Routing order (AC-2). ---

ROUTING_INTRO_PHRASE = (
    "After the reconcile, run the queue state script again and route the "
    "entry by its `resume_route`; this paragraph is the one place the "
    "routes are acted on"
)
# implement-queue-state-script/task0002: the routing order is the script's
# `resume_route` (case table of task0001, QR-10); the paragraph now holds one
# action for each of the six routes, in the order the script applies them.
ROUTING_BRANCH_ANCHORS = (
    "- `gate_rejected_terminal`: the existing gate-rejected terminal. Nothing "
    "is selected and Step I.3 is not entered.",
    "- `failure_handling`: I.2.c's failure handling, whether or not anything "
    "is launchable. No `pending` task is selected in this entry; selection "
    "resumes only as I.2.c allows.",
    "- `launch`: launch `selectable` (Step I.2.a).",
    "- `stop_unreceivable`: Step I.3 is not entered, and the turn takes the "
    "stop branch instead of waiting for a wake that will not arrive.",
    "- `phase_complete`: the phase proceeds to Step I.3 in the same turn.",
    "- `none`: wait for the outstanding `Task()` notifications.",
)
NO_PENDING_SELECTED_PHRASE = "No `pending` task is selected in this entry"
# emit-batch-result-script/task0004 (FR7): the second sentence of the
# `stop_unreceivable` bullet. The stop point is the one that
# `## Stop point coverage` (table and Fallback rule) selects, and the script
# derives `reason` from it. The first sentence stays byte-identical (the
# anchor above).
STOP_UNRECEIVABLE_SECOND_SENTENCE = (
    "The result's stop point is the one that "
    "`references/batch-terminal-line.md`'s `## Stop point coverage` (table "
    "and Fallback rule) selects, and `scripts/emit-batch-result.py` derives "
    "`reason` from it (cited, not restated)."
)
# The second sentence at the base commit of emit-batch-result-script: it
# named the stop-point table and fallback rule as the source of `reason`.
BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE = (
    "The result's `reason` is derived from "
    "`references/batch-terminal-line.md`'s stop-point table and fallback "
    "rule (cited, not restated)."
)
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
# The old admission statements, which the live Step I.0 no longer holds (the
# entry script owns the conditions).
I0_OLD_ADMISSION_PHRASES = (
    "at least one registered task's last journal event is `merged` while "
    "workflow.yaml has not yet recorded that merge",
    "every registered task is `merged` in workflow.yaml",
    "The ABORT below does not apply to this entry.",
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

# implement-queue-state-script/task0004: the Resume sentence on an already
# `failed` task no longer sends it to I.2.c's failure handling
# unconditionally. It follows the script's `resume_route`, and the stop route
# comes first when an unreceivable in-flight task exists. The first phrase
# pins that routing sentence in place of the old "and goes to I.2.c's failure
# handling" clause.
FAILED_PLUS_MERGED_PHRASES = (
    "Where it goes next follows `resume_route` in the routing paragraph "
    "below: `failure_handling` sends it to I.2.c's failure handling, and "
    "`stop_unreceivable` comes before failure handling when an unreceivable "
    "in-flight task exists",
    "Whether a batch run selects an automatic retry for it is read from its "
    "`failure_policy.tasks.{T}.retry_allowed`, as I.2.c states",
    "When no retry remains to dispatch and nothing is in flight, the abort "
    "phase runs and writes `failure_policy.abort_failed_kind`",
    "`references/batch-terminal-line.md`'s `## Stop point coverage` states",
    "Interactive handling is unchanged.",
)
# The part of the sentence that both the pre-change sample and the live text
# carry (the live text ends it after "`merged`").
FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE = (
    "A task whose workflow.yaml status is already `failed` is not re-set to "
    "`merged`"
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
    FAILED_PLUS_MERGED_NOT_RE_SET_PHRASE,
    "A task whose journal's last event is `merged` and whose ancestor check "
    "succeeds is set `merged` without a report",
    "A turn never ends with no outstanding `Task()` and no task to launch",
)
I0_UNCHANGED_ANCHORS = (
    "Step I.2.a's Resume reconcile",
    "ABORT the phase immediately with a clear report",
)

# --- Verbatim pre-change wording, captured from the base revision by script,
# not paraphrased. ---

PRE_CHANGE_I0_UNRECORDED_OPENING = "A mid-phase resume is admitted likewise when"
PRE_CHANGE_I0_ABORT_OPENING = "A non-fresh entry that is not a SPEC-change re-entry"
PRE_CHANGE_I0_ALL_MERGED_OPENING = (
    "A resume is admitted as well when `implement` reads `in_progress` and"
)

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


def _stop_unreceivable_bullet(text):
    """The `stop_unreceivable` bullet of the routing paragraph, normalized:
    from its pinned first sentence up to the next route bullet; None when the
    first sentence or the next bullet is missing."""
    normalized = _normalize_ws(text)
    start = normalized.find(ROUTING_BRANCH_ANCHORS[3])
    end = normalized.find(ROUTING_BRANCH_ANCHORS[4], start)
    if start == -1 or end == -1:
        return None
    return normalized[start:end]


def _stop_unreceivable_names_stop_point_coverage(text):
    """AC-4: the bullet keeps its first sentence, then states that the stop
    point is chosen by `## Stop point coverage` (table and Fallback rule) and
    that the script derives the reason; the retired derivation sentence is
    gone."""
    bullet = _stop_unreceivable_bullet(text)
    if bullet is None:
        return False
    return (
        bullet.startswith(ROUTING_BRANCH_ANCHORS[3])
        and STOP_UNRECEIVABLE_SECOND_SENTENCE in bullet
        and BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE not in bullet
    )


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
        # Kept under its id (earlier records name it); it now proves the six
        # routes of `resume_route`.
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
        # Now: the `mid_resume` bullet hands the entry to Step I.1 and then
        # to Step I.2.a's Resume reconcile, and the old admission conditions
        # (the script's) are not restated.
        text = _normalize_ws(_i0_unrecorded_paragraph(self.step_i0))
        for anchor in (
            "`mid_resume`: the entry is handed to Step I.1, then to Step "
            "I.2.a's Resume reconcile",
            I0_ROUTING_CITATION_PHRASE,
        ):
            with self.subTest(anchor=anchor[:40]):
                self.assertIn(anchor, text)
        for old in I0_OLD_ADMISSION_PHRASES:
            with self.subTest(old=old[:40]):
                self.assertNotIn(old, _normalize_ws(self.step_i0))


class TestStopUnreceivableStopPoint(unittest.TestCase):
    """AC-4 (emit-batch-result-script/task0004; FR7): the `stop_unreceivable`
    bullet keeps its first sentence and its second sentence follows the new
    owner of the derivation."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_bullet_keeps_the_first_sentence_byte_identical(self):
        # The pinned sentence is matched on the raw text with its line
        # breaks, so a rewrap of the bullet is noticed.
        raw_first_sentence = (
            "- `stop_unreceivable`: Step I.3 is not entered, and the turn "
            "takes the stop\n  branch instead of waiting for a wake that "
            "will not arrive."
        )
        self.assertEqual(self.text.count(raw_first_sentence), 1)

    def test_bullet_names_stop_point_coverage_and_the_script(self):
        self.assertTrue(_stop_unreceivable_names_stop_point_coverage(self.text))

    def test_bullet_no_longer_derives_reason_from_the_stop_point_table(self):
        self.assertNotIn(
            BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE,
            _stop_unreceivable_bullet(self.text),
        )

    def test_stop_unreceivable_second_sentence_occurs_once(self):
        self.assertEqual(
            _normalize_ws(self.text).count(STOP_UNRECEIVABLE_SECOND_SENTENCE), 1
        )


class TestStopUnreceivableMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_stop_unreceivable_names_stop_point_coverage`."""

    @classmethod
    def setUpClass(cls):
        cls.live = _read()
        cls.bullet = _stop_unreceivable_bullet(cls.live)

    def _with_second_sentence(self, sentence):
        edited = self.bullet.replace(STOP_UNRECEIVABLE_SECOND_SENTENCE, sentence)
        return _normalize_ws(self.live).replace(self.bullet, edited)

    def test_live_bullet_is_accepted(self):
        self.assertTrue(_stop_unreceivable_names_stop_point_coverage(self.live))

    def test_base_second_sentence_is_rejected(self):
        # Non-vacuity: the base sentence carries the same citation of the
        # contract document and "(cited, not restated)", so the rejection is
        # about the missing stop-point selection and the missing script.
        self.assertIn("(cited, not restated)", BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE)
        self.assertIn(
            "`references/batch-terminal-line.md`",
            BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE,
        )
        forged = self._with_second_sentence(BASE_STOP_UNRECEIVABLE_SECOND_SENTENCE)
        self.assertNotEqual(forged, _normalize_ws(self.live))
        self.assertFalse(_stop_unreceivable_names_stop_point_coverage(forged))

    def test_second_sentence_without_the_script_is_rejected(self):
        forged = self._with_second_sentence(
            STOP_UNRECEIVABLE_SECOND_SENTENCE.replace(
                "`scripts/emit-batch-result.py` derives", "the turn derives"
            )
        )
        self.assertFalse(_stop_unreceivable_names_stop_point_coverage(forged))

    def test_second_sentence_without_the_table_and_fallback_rule_is_rejected(self):
        forged = self._with_second_sentence(
            STOP_UNRECEIVABLE_SECOND_SENTENCE.replace(
                " (table and Fallback rule)", ""
            )
        )
        self.assertFalse(_stop_unreceivable_names_stop_point_coverage(forged))

    def test_a_changed_first_sentence_is_rejected(self):
        forged = _normalize_ws(self.live).replace(
            "instead of waiting for a wake that will not arrive.",
            "instead of waiting for a wake.",
        )
        self.assertNotEqual(forged, _normalize_ws(self.live))
        self.assertFalse(_stop_unreceivable_names_stop_point_coverage(forged))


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
        for anchor in ("Step I.2.a's Resume reconcile",):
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

    def test_ac4_failed_kind_is_read_from_the_script_output(self):
        text = _normalize_ws(self.resume)
        self.assertIn(
            "the abort phase runs and writes "
            "`failure_policy.abort_failed_kind`",
            text,
        )

    def test_ac4_reconcile_paragraph_failed_route_cites_the_exception(self):
        self.assertTrue(_reconcile_names_failed_exception(self.reconcile))

    def test_ac4_the_reading_is_stated_in_the_resume_paragraph_only(self):
        text = _normalize_ws(_read())
        self.assertEqual(
            text.count(
                "Whether a batch run selects an automatic retry for it is "
                "read from its `failure_policy.tasks.{T}.retry_allowed`"
            ),
            1,
        )

    def test_ac4_i2c_batch_paragraph_reads_retry_allowed(self):
        # The exception for a journal `merged` task is the script's
        # `retry_allowed`; I.2.c's Batch mode paragraph reads the same field.
        text = _normalize_ws(_read())
        self.assertIn(
            "auto-select **retry** for a task only when its "
            "`failure_policy.tasks.{T}.retry_allowed` is true",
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
            "is read from its `failure_policy.tasks.{T}.retry_allowed`",
            "is the single retry of `implement.failed-task`",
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
    """Now: the `skip_to_i3` and `all_merged` bullets of item 5 admit
    `in_progress` with every registered task `merged`, skip Step I.2 and go
    to Step I.3 in the same turn."""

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
        # Now: the ABORT bullet is pinned byte for byte to its new text, and
        # the pre-change ABORT paragraph is gone.
        start = self.step_i0.index("   - " + I0_ABORT_OPENING)
        end = self.step_i0.index("   " + I0_STEP_A6_OPENING)
        self.assertEqual(self.step_i0[start:end], I0_ABORT_BULLET_RAW)
        self.assertNotIn(PRE_CHANGE_I0_ABORT_PARAGRAPH, self.step_i0)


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
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        # Non-vacuity: the forged skeleton the rejections below are built
        # from passes when it is well formed (the pinned mid_resume bullet,
        # the live paragraph, the pinned ABORT bullet, in that order).
        forged = _forged_step_i0(
            I0_MID_RESUME_BULLET_RAW,
            "   - " + paragraph.rstrip("- ").rstrip() + "\n",
            I0_ABORT_BULLET_RAW,
        )
        self.assertIsNotNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_step_i0_built_from_the_pre_change_paragraphs(self):
        forged = _forged_step_i0(
            PRE_CHANGE_I0_UNRECORDED_MERGED_PARAGRAPH,
            PRE_CHANGE_I0_ABORT_PARAGRAPH,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))
        self.assertIn(PRE_CHANGE_I0_UNRECORDED_OPENING, forged)
        self.assertIn(PRE_CHANGE_I0_ABORT_OPENING, forged)
        self.assertNotIn(I0_ALL_MERGED_OPENING, forged)

    def test_rejects_a_step_i0_where_the_paragraph_follows_the_abort(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        forged = _forged_step_i0(
            I0_MID_RESUME_BULLET_RAW,
            I0_ABORT_BULLET_RAW,
            "   - " + paragraph,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_step_i0_where_the_paragraph_precedes_the_unrecorded(
        self,
    ):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        forged = _forged_step_i0(
            "   - " + paragraph,
            I0_MID_RESUME_BULLET_RAW,
            I0_ABORT_BULLET_RAW,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(forged))

    def test_rejects_a_paragraph_missing_any_one_statement(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        normalized = _normalize_ws(paragraph)
        # The paragraph ends where the ABORT bullet opens, so it carries the
        # bullet marker that precedes that opening; the forged text below
        # supplies its own.
        normalized = normalized.rstrip("- ").strip()
        for phrase in I0_ALL_MERGED_PHRASES:
            with self.subTest(phrase=phrase[:40]):
                edited = normalized.replace(phrase, "")
                self.assertNotEqual(edited, normalized)
                # The matcher reads the raw text, so the forged document is
                # rebuilt around the edited paragraph.
                rebuilt = _forged_step_i0(
                    I0_MID_RESUME_BULLET_RAW,
                    "   - " + edited + "\n",
                    I0_ABORT_BULLET_RAW,
                )
                self.assertIsNone(_i0_all_merged_resume_paragraph(rebuilt))

    def test_rejects_a_paragraph_that_does_not_skip_step_i2(self):
        paragraph = _i0_all_merged_resume_paragraph(self.live)
        self.assertIsNotNone(paragraph)
        normalized = _normalize_ws(paragraph).rstrip("- ").strip()
        edited = normalized.replace("Step I.2 is skipped", "Step I.2 runs")
        self.assertNotEqual(edited, normalized)
        rebuilt = _forged_step_i0(
            I0_MID_RESUME_BULLET_RAW,
            "   - " + edited + "\n",
            I0_ABORT_BULLET_RAW,
        )
        self.assertIsNone(_i0_all_merged_resume_paragraph(rebuilt))


if __name__ == "__main__":
    unittest.main()
