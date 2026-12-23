"""Tests for task0003 (batch-nonterminal-turn-result): a develop re-entry
mid-implement that finds tasks left `launched` runs I.2.b step 1's reconcile
before its turn ends, in `em-workflow/references/implement-phase.md`.

Covers task0003 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0003.md):

- AC-3 (FR5, TS-5): I.2.a has a labelled paragraph placed before the
  paragraph that opens "For each selected task T". For an entry from Step I.1
  with at least one task whose journal last event is `launched`, it requires
  I.2.b step 1's reconcile to run before selection and before the turn ends
  (citing step 1 without restating it), routes `failed` outcomes to I.2.c
  (batch: `implement.failed-task`), routes a Residual outcome to the
  gate-rejected terminal, and states that the turn never ends waiting for a
  completion notification while no implementer `Task()` call of the current
  process is outstanding. The paragraph's label contains neither
  `**Resume**` nor `**Resume guard**`, because other modules slice on them.
- AC-4 (FR5, TS-5): the Resume paragraph under 'Supporting cast' keeps
  "rebuilds state from four sources, never from memory" and "the wake-phase
  reconcile (I.2.b) is what re-derives", and cites the new I.2.a paragraph by
  its label; it no longer relies only on "that first post-resume wake".
- AC-5 (TM-2): the new paragraph names I.2.b step 1 as the only decider of
  liveness and of the terminal `failed` append, invokes neither the harness
  stop tool nor the journal-append helper on its own, and states no
  elapsed-time criterion. I.2.b from its heading through step 1 is
  byte-identical to the base revision (a digest of the raw slice).

orphan-recovery-plan/task0002 (FR8, FR10) replaced the liveness and
orphan-recovery part of I.2.b step 1 with the plan-mode protocol of
`recover-orphaned-task.py`, so the AC-5 digest and length below hold the
slice as it reads now (the test names are kept because test-docs records
name them). `TestPlanModeSentencesPresent` pins three of the new sentences
inside that slice.

Cross-task safety: this module reads only
`em-workflow/references/implement-phase.md`. It never imports another test
module; every literal is re-declared locally.

Prose assertions compare whitespace-normalized text; the byte-identity
assertion (AC-5) compares raw text. One assertion never mixes the two.

Matcher -> negative-proof inventory (each matcher carries a negative proof
over a forged document and a non-vacuity guard showing it accepts the live
text):

- `_resume_reconcile_paragraph` (locates the labelled paragraph in I.2.a):
  negative proof is
  `TestParagraphLocatorCanFail.test_returns_none_for_the_pre_change_i2a`;
  non-vacuity guard is `test_finds_the_forged_paragraph` and
  `test_pre_change_anchors_are_in_the_live_document`.
- the AC-3 element matchers (`ELEMENT_MATCHERS`): negative proof is
  `TestElementMatchersCanFail.test_each_matcher_rejects_a_paragraph_without_its_element`;
  non-vacuity guard is `test_each_matcher_accepts_the_forged_paragraph`.
- `_resume_paragraph_cites_reconcile` (AC-4): negative proof is
  `TestResumeMatcherCanFail.test_rejects_the_pre_change_resume_paragraph`;
  non-vacuity guard is `test_accepts_the_forged_resume_paragraph` and
  `test_pre_change_resume_paragraph_keeps_the_pinned_anchors`.
- `_calls_stop_tool_directly`, `_calls_append_helper_directly` and
  `_states_elapsed_time_criterion` (AC-5): negative proof is
  `TestLivenessGuardMatchersCanFail`; non-vacuity guard is
  `test_clean_forged_paragraph_is_not_flagged`.
- the digest comparison (AC-5): sensitivity proof is
  `TestAC5Step1Untouched.test_digest_is_sensitive_to_a_one_character_change`.

Addendum (batch-nonterminal-turn-result, task0005): the trigger and the
Resume citation follow the new wording.

- The paragraph's trigger names two conditions, a task whose journal last
  event is `launched` and an unrecorded merged task (journal last event
  `merged` while workflow.yaml's status is not `merged`). Either runs the
  reconcile before selection and before the turn ends.
  `_states_trigger` requires both; its negative proof is
  `TestElementMatchersCanFail.test_trigger_matcher_rejects_a_paragraph_whose_trigger_names_only_launched`,
  built from the paragraph as it stood before task0005 (captured verbatim in
  `PRE_TASK0005_RESUME_RECONCILE_PARAGRAPH`), with the non-vacuity guard
  `test_pre_task0005_paragraph_keeps_the_unchanged_trigger_anchors`.
- The Supporting cast Resume paragraph names both conditions as handled before
  the turn ends and carries neither "on the next wake" nor "that first
  post-resume wake". `_resume_paragraph_cites_reconcile` rejects the paragraph
  as it stood before task0005 (captured verbatim in
  `PRE_TASK0005_RESUME_PARAGRAPH`, which keeps "and on the next wake
  otherwise"); its negative proofs are
  `TestResumeMatcherCanFail.test_rejects_the_paragraph_as_it_stood_before_task0005`
  and `test_rejects_a_paragraph_that_keeps_and_on_the_next_wake_otherwise`,
  with the non-vacuity guard
  `test_pre_task0005_resume_paragraph_keeps_the_unchanged_anchors`.
- The I.2.b-through-step-1 digest, the TM-2 checks and every other pin are
  unchanged.
"""

import hashlib
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast"
STEP_I3_HEADING = "## Step I.3: Phase completion"

# Region L opens at the paragraph that opens "For each selected task T"; the
# new paragraph sits immediately before it.
REGION_L_OPENING = "For each selected task T"
# implement-queue-state-script/task0002: the selection-rules paragraph is now
# the Queue state script paragraph and the retry paragraph that follows it.
SELECTION_RULES_LAST_PARAGRAPH_ANCHOR = (
    "failure always routes through I.2.c's user decision first"
)

# --- AC-3 literals. ---

RESUME_RECONCILE_LABEL = "**Resume reconcile**"
# Labels other modules slice on; the new label contains neither.
SLICED_LABELS = ("**Resume**", "**Resume guard**")

TRIGGER_ENTRY_PHRASE = "on the entry into Step I.2.a from Step I.1"
TRIGGER_BOTH_MODES_PHRASE = (
    "in an interactive run and in a `--batch` run alike"
)
TRIGGER_LAUNCHED_PHRASE = (
    "when at least one task's journal last event is `launched`"
)
TRIGGER_UNRECORDED_MERGED_PHRASE = (
    "or at least one task is an unrecorded merged task (its journal's last "
    "event is `merged` while workflow.yaml's status is not `merged`)"
)
TRIGGER_EXCLUSIONS_PHRASE = (
    "It does not apply on the re-entry from I.2.b step 5, nor on the "
    "re-launch after I.2.c's retry."
)
ACTION_PHRASE = (
    "run I.2.b step 1's reconcile for those tasks as written, before any "
    "task is selected in this entry and before this turn ends"
)
CITE_NOT_RESTATE_PHRASE = "This paragraph cites that step and restates none of it"
ONLY_DECIDER_PHRASE = (
    "I.2.b step 1 alone decides whether a task's recorded agent is live and "
    "whether a terminal `failed` is appended, and this paragraph decides "
    "neither"
)
ROUTE_FAILED_PHRASE = (
    "a task the reconcile leaves `failed` goes to I.2.c's failure handling "
    "below (batch: the single retry of `implement.failed-task` in "
    "`references/batch-policies.yaml`)"
)
ROUTE_FAILED_REASONS_PHRASE = (
    "whichever reason its `failed` event carries (`orphaned`, "
    "`stale-launched`, or the stop-tool recorder's)"
)
ROUTE_RESIDUAL_PHRASE = (
    "a Residual outcome takes the existing gate-rejected terminal"
)
ROUTE_OTHERWISE_PHRASE = (
    "otherwise selection continues with the reconciled in-flight set"
)
STEP3_CITATION_PHRASE = (
    "Where I.2.c's failure handling or that terminal needs a write that a "
    "wake makes in I.2.b step 3, that step is cited and the write is made "
    "as it states, not restated here"
)
PROHIBITION_PHRASE = (
    "The turn never ends waiting for a completion notification while no "
    "implementer `Task()` call of the current process is outstanding"
)
LAUNCH_TURN_PHRASE = (
    "When the entry still ends at this section's turn end below, that turn "
    "is the launch turn"
)

# Step 1's own wording (the not-live check, Recovery, Orphan recovery, the
# Same-session extension, Residual). The paragraph cites step 1 and
# restates none of it.
STEP1_RESTATEMENT_PHRASES = (
    "not-live set",
    "Orphan recovery",
    "Same-session extension",
    "Agent index lookup",
    "recover-orphaned-task",
    "outstanding-call exclusion",
    "termination conjunct",
    "stop-result conjunct",
    "agent-identity binding",
    "launch-identity recheck",
)

# The existing sentence Region P pins with an exact count; the new
# paragraph must not repeat it.
IN_FLIGHT_SENTENCE = (
    "A task whose journal last event is `launched` is always in-flight, "
    "regardless of workflow.yaml `status`"
)
SELECTION_RULE_WORDING = (
    "Select unlaunched tasks (no journal event yet and `status != merged`, "
    "ascending task-id order)"
)

# --- AC-4 literals. ---

RESUME_LABEL = "**Resume**"
RESUME_FOUR_SOURCES_PHRASE = "rebuilds state from four sources, never from memory"
RESUME_AGENT_INDEX_PHRASE = (
    "the agent index (`agents.jsonl`, cited from the Agent index writer "
    "bullet above, not restated here)"
)
RESUME_WAKE_RECONCILE_PHRASE = "the wake-phase reconcile (I.2.b) is what re-derives"
RESUME_OLD_RELIANCE_PHRASE = "that first post-resume wake"
RESUME_NEXT_WAKE_PHRASE = "on the next wake"
# No wording that defers the reconcile of either condition to a later wake.
RESUME_DEFERRAL_PHRASES = (RESUME_OLD_RELIANCE_PHRASE, RESUME_NEXT_WAKE_PHRASE)
RESUME_CITATION_RE = re.compile(
    r"re-derives in-flight/failed/merged classification \u2014 before the "
    r"turn ends, by I\.2\.a's \*\*Resume reconcile\*\* paragraph, when at "
    r"least one task was left `launched` or at least one task is an "
    r"unrecorded merged task\."
)
RESUME_MERGED_TARGET_RE = re.compile(
    r"journal's last event is `merged`", re.IGNORECASE
)
RESUME_MERGED_PROCEEDS_RE = re.compile(
    r"proceeds to (?:Step )?I\.3 in the same turn", re.IGNORECASE
)
STALE_LAUNCHED_CAVEAT_LABEL = "**Stale-`launched` caveat**"

# --- AC-5 literals. ---

# Base revision of this task: the integration branch tip the task branch was
# created from. The digest below covers the raw slice from the I.2.b heading
# up to the start of step 2. implement-queue-state-script/task0002 replaced
# step 1's lead-in (the state-judgment rules it restated) with a read of the
# queue state script's `tasks.{T}.state` and updated two citations of the
# replaced text, so the digest and length hold the post-change slice.
# orphan-recovery-plan/task0002 replaced the liveness and orphan-recovery
# bullet of step 1 with the plan-mode protocol of `recover-orphaned-task.py`;
# the digest and length below are those of the slice after that change (the
# slice before it hashed to
# efba3dbe37bc94dec3539a165fac154ab351487a08ade51f1d2212213bb4ac8b, length
# 18905).
BASE_COMMIT = "550ea81bc85ed1a955093519905f30673dca2c52"
# workflow-transition-script/task0003 replaced step 2 (the hand-written
# `RECONCILE_TIP` capture and refresh) with the `wake` op, so the slice's end
# anchor is the new step 2 opening; the slice itself (heading through step 1)
# is byte-identical, which the unchanged digest and length show.
I2B_THROUGH_STEP1_END = "2. **Run the wake op**"
I2B_THROUGH_STEP1_SHA256 = (
    "666d8e48cae73d4644e2031ff5544163b90db913850540066effd933ec5bf13e"
)
I2B_THROUGH_STEP1_LENGTH = 9037
PRE_TASK0002_I2B_THROUGH_STEP1_SHA256 = (
    "efba3dbe37bc94dec3539a165fac154ab351487a08ade51f1d2212213bb4ac8b"
)
PRE_TASK0002_I2B_THROUGH_STEP1_LENGTH = 18905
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
STOP_TOOL_RE = re.compile(r"\bstop tool\b|TaskStop")
APPEND_HELPER_RE = re.compile(r"journal-append|journal_append|append helper")
ELAPSED_TIME_RE = re.compile(
    r"\b(?:elapsed|idle|threshold|timeout|timed out|minutes?|seconds?|"
    r"hours?|days?|older than|no activity|stale for)\b",
    re.IGNORECASE,
)

# --- Verbatim pre-change wording, captured from the base revision by
# script, not paraphrased. ---

PRE_CHANGE_I2A_TAIL = (
    "Tasks whose reconciled state is `failed` are NEVER selected here: a failure\n"
    "always routes through I.2.c's user decision first (FR1 — no automatic\n"
    "retry). Only after the user chooses \"retry\" is that task re-dispatched (on\n"
    "its kept worktree via the resume guard below); the launch guard then admits\n"
    "it because a post-`failed` launch is the legitimate retry path. For the\n"
    "ancestor-check-failed case, I.2.b step 1's ancestor-check branch (cited\n"
    "here, not restated) records a journal `failed` event, so the launch guard\n"
    "admits the retry; only when that invocation records nothing does the\n"
    "journal last event stay `merged`, and in that remaining case the launch\n"
    "guard denies the retry.\n"
    "\n"
    "For each selected task T (every task selected in this single entry into\n"
    "Step I.2.a), create its worktree:\n"
)
PRE_CHANGE_RESUME_PARAGRAPH = (
    "**Resume**: a `/em-workflow:develop` re-entry mid-implement rebuilds state\n"
    "from four sources, never from memory: workflow.yaml (`tasks.*.status`), the\n"
    "journal (last-event-per-task replay), git actual state (worktree\n"
    "existence, `merge-base --is-ancestor`), and the agent index (`agents.jsonl`,\n"
    "cited from the Agent index writer bullet above, not restated here) as a\n"
    "resolution aid for stops and for I.2.b step\n"
    "1's recovery check — it carries no status\n"
    "semantics of its own. The\n"
    "I.2.a resume guard governs\n"
    "worktree re-creation exactly as before; the wake-phase reconcile (I.2.b) is\n"
    "what re-derives in-flight/failed/merged classification on that first\n"
    "post-resume wake.\n"
)

# The two paragraphs as they stood at the base revision of task0005 (the
# integration tip before its edit), captured from that revision by script,
# not paraphrased. The reconcile paragraph's trigger names only `launched`;
# the Resume paragraph keeps "and on the next wake otherwise".
PRE_TASK0005_RESUME_RECONCILE_PARAGRAPH = (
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

PRE_TASK0005_RESUME_PARAGRAPH = (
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

# --- Well-formed forged wording that carries every required element. ---

FORGED_RESUME_RECONCILE_PARAGRAPH = (
    "**Resume reconcile**: on the entry into Step I.2.a from Step I.1 — a\n"
    "`/em-workflow:develop` re-entry mid-implement, in an interactive run and in a\n"
    "`--batch` run alike — when at least one task's journal last event is\n"
    "`launched`, or at least one task is an unrecorded merged task (its journal's\n"
    "last event is `merged` while workflow.yaml's status is not `merged`), run\n"
    "I.2.b step 1's reconcile for those tasks as written, before\n"
    "any task is selected in this entry and before this turn ends. This paragraph\n"
    "cites that step and restates none of it: I.2.b step 1 alone decides whether a\n"
    "task's recorded agent is live and whether a terminal `failed` is appended,\n"
    "and this paragraph decides neither. It does not apply on the re-entry from\n"
    "I.2.b step 5, nor on the re-launch after I.2.c's retry. The outcomes route\n"
    "as follows: a task the reconcile leaves `failed` goes to I.2.c's failure\n"
    "handling below (batch: the single retry of `implement.failed-task` in\n"
    "`references/batch-policies.yaml`), whichever reason its `failed` event\n"
    "carries (`orphaned`, `stale-launched`, or the stop-tool recorder's); a\n"
    "Residual outcome takes the existing gate-rejected terminal; otherwise\n"
    "selection continues with the reconciled in-flight set. Where I.2.c's\n"
    "failure handling or that terminal needs a write that a wake makes in I.2.b\n"
    "step 3, that step is cited and the write is made as it states, not\n"
    "restated here. The turn never ends waiting for a completion notification\n"
    "while no implementer `Task()` call of the current process is outstanding.\n"
    "When the entry still ends at this section's turn end below, that turn is\n"
    "the launch turn.\n"
)
FORGED_RESUME_PARAGRAPH = (
    "**Resume**: a `/em-workflow:develop` re-entry mid-implement rebuilds state\n"
    "from four sources, never from memory: workflow.yaml (`tasks.*.status`), the\n"
    "journal (last-event-per-task replay), git actual state (worktree\n"
    "existence, `merge-base --is-ancestor`), and the agent index (`agents.jsonl`,\n"
    "cited from the Agent index writer bullet above, not restated here) as a\n"
    "resolution aid for stops and for I.2.b step 1's recovery check — it carries\n"
    "no status semantics of its own. The I.2.a resume guard governs worktree\n"
    "re-creation exactly as before; the wake-phase reconcile (I.2.b) is what\n"
    "re-derives in-flight/failed/merged classification \u2014 before the turn ends,\n"
    "by I.2.a's **Resume reconcile** paragraph, when at least one task was left\n"
    "`launched` or at least one task is an unrecorded merged task.\n"
)
FORGED_MERGED_SENTENCE = (
    "The reconcile's targets also include every task whose journal's last event\n"
    "is `merged` while workflow.yaml's status is not `merged`: it runs I.2.b\n"
    "step 1's ancestor check and steps 2-3's state update for each such task\n"
    "before the turn ends, and when every task is then `merged`, proceeds to I.3\n"
    "in the same turn.\n"
)
# The paragraph as it was before the `merged` clause was added.
FORGED_RESUME_PARAGRAPH_WITHOUT_MERGED = FORGED_RESUME_PARAGRAPH
FORGED_RESUME_PARAGRAPH = FORGED_RESUME_PARAGRAPH + FORGED_MERGED_SENTENCE

# Clean wording used by the AC-5 matcher guards.
CLEAN_PARAGRAPH = FORGED_RESUME_RECONCILE_PARAGRAPH


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def _digest(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _slice(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _i2a_region(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _i2b_through_step1(text):
    """Raw text from the I.2.b heading up to the start of step 2."""
    return _slice(text, I2B_HEADING, I2B_THROUGH_STEP1_END)


def _resume_paragraph_section(text):
    """The Supporting cast Resume paragraph: from its label up to Step I.3."""
    supporting_cast = _slice(text, SUPPORTING_CAST_HEADING, STEP_I3_HEADING)
    start = supporting_cast.index(RESUME_LABEL)
    return supporting_cast[start:]


def _forged_i2a_document(i2a_body):
    return (
        f"{I2A_HEADING}\n\n{i2a_body}\n"
        f"{I2B_HEADING}\n\nplaceholder\n\n{I2C_HEADING}\n\nplaceholder\n"
    )


# ---------------------------------------------------------------------------
# Matchers
# ---------------------------------------------------------------------------


def _resume_reconcile_paragraph(text):
    """AC-3 locator: the raw paragraph in I.2.a that opens with the
    `**Resume reconcile**` label and runs up to the paragraph that opens
    "For each selected task T". None when I.2.a has no such paragraph."""
    i2a = _i2a_region(text)
    start = i2a.find(RESUME_RECONCILE_LABEL)
    if start == -1:
        return None
    end = i2a.find(REGION_L_OPENING, start)
    if end == -1:
        return None
    return i2a[start:end]


def _states_trigger(paragraph):
    return all(
        phrase in paragraph
        for phrase in (
            TRIGGER_ENTRY_PHRASE,
            TRIGGER_BOTH_MODES_PHRASE,
            TRIGGER_LAUNCHED_PHRASE,
            TRIGGER_UNRECORDED_MERGED_PHRASE,
            TRIGGER_EXCLUSIONS_PHRASE,
        )
    )


def _requires_reconcile_before_selection_and_turn_end(paragraph):
    return ACTION_PHRASE in paragraph


def _cites_step1_without_restating(paragraph):
    return CITE_NOT_RESTATE_PHRASE in paragraph and not any(
        phrase in paragraph for phrase in STEP1_RESTATEMENT_PHRASES
    )


def _names_step1_as_only_decider(paragraph):
    return ONLY_DECIDER_PHRASE in paragraph


def _routes_failed_to_i2c(paragraph):
    return ROUTE_FAILED_PHRASE in paragraph and ROUTE_FAILED_REASONS_PHRASE in paragraph


def _routes_residual_to_gate_rejected_terminal(paragraph):
    return ROUTE_RESIDUAL_PHRASE in paragraph


def _otherwise_selection_continues(paragraph):
    return ROUTE_OTHERWISE_PHRASE in paragraph


def _cites_step3_write(paragraph):
    return STEP3_CITATION_PHRASE in paragraph


def _states_no_wait_prohibition(paragraph):
    return PROHIBITION_PHRASE in paragraph


def _names_launch_turn(paragraph):
    return LAUNCH_TURN_PHRASE in paragraph


# element name -> (matcher, the phrase whose removal must make it fail)
ELEMENT_MATCHERS = {
    "trigger": (_states_trigger, TRIGGER_ENTRY_PHRASE),
    "trigger names the unrecorded merged condition": (
        _states_trigger,
        TRIGGER_UNRECORDED_MERGED_PHRASE,
    ),
    "trigger exclusions": (_states_trigger, TRIGGER_EXCLUSIONS_PHRASE),
    "reconcile before selection and turn end": (
        _requires_reconcile_before_selection_and_turn_end,
        "before any task is selected in this entry and before this turn ends",
    ),
    "step 1 cited, not restated": (
        _cites_step1_without_restating,
        CITE_NOT_RESTATE_PHRASE,
    ),
    "step 1 is the only decider": (
        _names_step1_as_only_decider,
        "and this paragraph decides neither",
    ),
    "failed routes to I.2.c": (_routes_failed_to_i2c, "implement.failed-task"),
    "residual routes to the gate-rejected terminal": (
        _routes_residual_to_gate_rejected_terminal,
        "gate-rejected terminal",
    ),
    "otherwise selection continues": (
        _otherwise_selection_continues,
        "reconciled in-flight set",
    ),
    "step 3 write cited": (_cites_step3_write, "I.2.b step 3"),
    "no wait while no call is outstanding": (
        _states_no_wait_prohibition,
        "of the current process is outstanding",
    ),
    "launch turn named": (_names_launch_turn, "that turn is the launch turn"),
}


def _resume_paragraph_cites_reconcile(section):
    """AC-4 matcher: the Resume paragraph keeps its two anchors, cites the
    new I.2.a paragraph by its label, and no longer relies on the first
    post-resume wake."""
    paragraph = _normalize_ws(section)
    return (
        RESUME_FOUR_SOURCES_PHRASE in paragraph
        and RESUME_WAKE_RECONCILE_PHRASE in paragraph
        and RESUME_CITATION_RE.search(paragraph) is not None
        and RESUME_MERGED_TARGET_RE.search(paragraph) is not None
        and RESUME_MERGED_PROCEEDS_RE.search(paragraph) is not None
        and not any(phrase in paragraph for phrase in RESUME_DEFERRAL_PHRASES)
    )


def _calls_stop_tool_directly(paragraph):
    return STOP_TOOL_RE.search(_normalize_ws(paragraph)) is not None


def _calls_append_helper_directly(paragraph):
    return APPEND_HELPER_RE.search(_normalize_ws(paragraph)) is not None


def _states_elapsed_time_criterion(paragraph):
    return ELAPSED_TIME_RE.search(_normalize_ws(paragraph)) is not None


# ---------------------------------------------------------------------------
# AC-3: the labelled paragraph in I.2.a
# ---------------------------------------------------------------------------


class TestAC3ResumeReconcileParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.i2a = _i2a_region(text)
        cls.raw = _resume_reconcile_paragraph(text)
        cls.paragraph = "" if cls.raw is None else _normalize_ws(cls.raw)

    def setUp(self):
        # Each test fails on its own while the paragraph is missing.
        self.assertIsNotNone(
            self.raw, "I.2.a has no **Resume reconcile** paragraph"
        )

    def test_label_contains_neither_label_other_modules_slice_on(self):
        for sliced in SLICED_LABELS:
            with self.subTest(label=sliced):
                self.assertNotIn(sliced, RESUME_RECONCILE_LABEL)

    def test_paragraph_sits_immediately_before_the_for_each_selected_task_paragraph(
        self,
    ):
        label_idx = self.i2a.index(RESUME_RECONCILE_LABEL)
        region_l_idx = self.i2a.index(REGION_L_OPENING)
        self.assertLess(label_idx, region_l_idx)
        self.assertEqual(self.i2a.count(RESUME_RECONCILE_LABEL), 1)
        # It is one paragraph: no blank line inside it.
        self.assertNotIn("\n\n", self.raw.rstrip("\n"))

    def test_paragraph_follows_the_selection_rules(self):
        self.assertLess(
            self.i2a.index(SELECTION_RULES_LAST_PARAGRAPH_ANCHOR),
            self.i2a.index(RESUME_RECONCILE_LABEL),
        )

    def test_paragraph_does_not_contain_the_region_l_opening(self):
        self.assertNotIn(REGION_L_OPENING, self.raw)

    def test_each_element_is_stated(self):
        for name, (matcher, _removed) in ELEMENT_MATCHERS.items():
            with self.subTest(element=name):
                self.assertTrue(matcher(self.paragraph), self.paragraph)

    def test_trigger_names_both_conditions(self):
        self.assertTrue(_states_trigger(self.paragraph))
        self.assertIn(TRIGGER_LAUNCHED_PHRASE, self.paragraph)
        self.assertIn(TRIGGER_UNRECORDED_MERGED_PHRASE, self.paragraph)

    def test_paragraph_does_not_repeat_a_pinned_selection_sentence(self):
        self.assertNotIn(IN_FLIGHT_SENTENCE, self.paragraph)
        self.assertNotIn(SELECTION_RULE_WORDING, self.paragraph)


    def test_paragraph_names_neither_a_new_writer_nor_a_new_journal_helper(self):
        self.assertFalse(_calls_stop_tool_directly(self.paragraph))
        self.assertFalse(_calls_append_helper_directly(self.paragraph))

    def test_no_other_resume_label_in_i2a_changed_the_slicing_labels(self):
        # The existing labels other modules slice on keep their count: the
        # Resume guard exists exactly once in I.2.a, and the bare Resume
        # label only under Supporting cast.
        self.assertEqual(self.i2a.count("**Resume guard**"), 1)
        self.assertNotIn("**Resume**", self.i2a)


class TestParagraphLocatorCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for `_resume_reconcile_paragraph`."""

    def test_pre_change_anchors_are_in_the_live_document(self):
        # Non-vacuity guard: the pre-change tail is a real excerpt of the
        # live document's neighbourhood, so a `None` from the locator below
        # means "paragraph missing", not "fixture unrelated".
        live = _normalize_ws(_i2a_region(_read()))
        for anchor in (
            SELECTION_RULES_LAST_PARAGRAPH_ANCHOR,
            "For each selected task T (every task selected in this single "
            "entry into Step I.2.a), create its worktree:",
            "the launch guard denies the retry.",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, live)
                self.assertIn(anchor, _normalize_ws(PRE_CHANGE_I2A_TAIL))

    def test_returns_none_for_the_pre_change_i2a(self):
        forged = _forged_i2a_document(PRE_CHANGE_I2A_TAIL)
        self.assertIsNone(_resume_reconcile_paragraph(forged))

    def test_finds_the_forged_paragraph(self):
        forged = _forged_i2a_document(
            PRE_CHANGE_I2A_TAIL.split("For each selected task T")[0]
            + FORGED_RESUME_RECONCILE_PARAGRAPH
            + "\nFor each selected task T (every task selected in this single entry into\n"
            "Step I.2.a), create its worktree:\n"
        )
        found = _resume_reconcile_paragraph(forged)
        self.assertIsNotNone(found)
        self.assertEqual(_normalize_ws(found), _normalize_ws(FORGED_RESUME_RECONCILE_PARAGRAPH))

    def test_returns_none_when_the_paragraph_is_not_before_the_region_l_opening(self):
        forged = _forged_i2a_document(
            PRE_CHANGE_I2A_TAIL + "\n" + FORGED_RESUME_RECONCILE_PARAGRAPH
        )
        self.assertIsNone(_resume_reconcile_paragraph(forged))


class TestElementMatchersCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for the AC-3 element matchers."""

    @classmethod
    def setUpClass(cls):
        cls.forged = _normalize_ws(FORGED_RESUME_RECONCILE_PARAGRAPH)

    def test_each_matcher_accepts_the_forged_paragraph(self):
        for name, (matcher, removed) in ELEMENT_MATCHERS.items():
            with self.subTest(element=name):
                self.assertTrue(matcher(self.forged))
                # Non-vacuity: the phrase whose removal is tested below is
                # really in the forged paragraph.
                self.assertIn(removed, self.forged)

    def test_each_matcher_rejects_a_paragraph_without_its_element(self):
        for name, (matcher, removed) in ELEMENT_MATCHERS.items():
            with self.subTest(element=name):
                edited = self.forged.replace(removed, "")
                self.assertNotEqual(edited, self.forged)
                self.assertFalse(matcher(edited))

    def test_cite_matcher_rejects_a_paragraph_that_restates_step_1(self):
        for phrase in STEP1_RESTATEMENT_PHRASES:
            with self.subTest(phrase=phrase):
                edited = self.forged + f" Step 1's {phrase} is run here."
                self.assertFalse(_cites_step1_without_restating(edited))

    def test_matchers_reject_the_pre_change_i2a_tail(self):
        sample = _normalize_ws(PRE_CHANGE_I2A_TAIL)
        for name, (matcher, _removed) in ELEMENT_MATCHERS.items():
            with self.subTest(element=name):
                self.assertFalse(matcher(sample))

    def test_pre_task0005_paragraph_keeps_the_unchanged_trigger_anchors(self):
        # Non-vacuity guard: the paragraph as it stood before task0005 carries
        # every trigger phrase the live paragraph keeps, so the rejection
        # below is for the missing unrecorded-merged condition and not for an
        # unrelated fixture.
        pre = _normalize_ws(PRE_TASK0005_RESUME_RECONCILE_PARAGRAPH)
        live = _normalize_ws(_resume_reconcile_paragraph(_read()))
        for phrase in (
            TRIGGER_ENTRY_PHRASE,
            TRIGGER_BOTH_MODES_PHRASE,
            TRIGGER_LAUNCHED_PHRASE,
            TRIGGER_EXCLUSIONS_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, pre)
                self.assertIn(phrase, live)
        self.assertNotIn("unrecorded merged task", pre)

    def test_trigger_matcher_rejects_a_paragraph_whose_trigger_names_only_launched(
        self,
    ):
        pre = _normalize_ws(PRE_TASK0005_RESUME_RECONCILE_PARAGRAPH)
        self.assertFalse(_states_trigger(pre))

    def test_trigger_matcher_accepts_the_live_paragraph_with_both_conditions(
        self,
    ):
        live = _normalize_ws(_resume_reconcile_paragraph(_read()))
        self.assertTrue(_states_trigger(live))
        self.assertIn(TRIGGER_UNRECORDED_MERGED_PHRASE, live)


# ---------------------------------------------------------------------------
# AC-4: the Resume paragraph under 'Supporting cast'
# ---------------------------------------------------------------------------


class TestAC4ResumeParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _resume_paragraph_section(_read())

    def test_resume_paragraph_cites_the_new_paragraph_and_keeps_its_anchors(self):
        self.assertTrue(_resume_paragraph_cites_reconcile(self.section))

    def test_four_sources_anchor_is_kept(self):
        self.assertIn(RESUME_FOUR_SOURCES_PHRASE, _normalize_ws(self.section))

    def test_agent_index_citation_is_kept(self):
        self.assertIn(RESUME_AGENT_INDEX_PHRASE, _normalize_ws(self.section))

    def test_wake_phase_reconcile_anchor_is_kept(self):
        self.assertIn(RESUME_WAKE_RECONCILE_PHRASE, _normalize_ws(self.section))

    def test_the_cited_label_exists_in_i2a(self):
        self.assertEqual(_i2a_region(_read()).count(RESUME_RECONCILE_LABEL), 1)

    def test_first_post_resume_wake_is_no_longer_the_only_reliance(self):
        self.assertNotIn(RESUME_OLD_RELIANCE_PHRASE, _normalize_ws(self.section))

    def test_no_wording_defers_the_reconcile_to_a_later_wake(self):
        for phrase in RESUME_DEFERRAL_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, _normalize_ws(self.section))

    def test_both_conditions_are_named_as_handled_before_the_turn_ends(self):
        self.assertIsNotNone(
            RESUME_CITATION_RE.search(_normalize_ws(self.section))
        )

    def test_stale_launched_caveat_and_resume_labels_stay_unique_and_in_order(self):
        cast = _slice(_read(), SUPPORTING_CAST_HEADING, STEP_I3_HEADING)
        self.assertEqual(cast.count(STALE_LAUNCHED_CAVEAT_LABEL), 1)
        self.assertEqual(cast.count(RESUME_LABEL), 1)
        self.assertLess(
            cast.index(STALE_LAUNCHED_CAVEAT_LABEL), cast.index(RESUME_LABEL)
        )


class TestResumeMatcherCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for
    `_resume_paragraph_cites_reconcile`."""

    def test_pre_change_resume_paragraph_keeps_the_pinned_anchors(self):
        # Non-vacuity guard: the pre-change paragraph still carries both
        # anchors the live paragraph keeps, so it is rejected for the missing
        # citation and not because the fixture is unrelated.
        pre = _normalize_ws(PRE_CHANGE_RESUME_PARAGRAPH)
        self.assertIn(RESUME_FOUR_SOURCES_PHRASE, pre)
        self.assertIn(RESUME_WAKE_RECONCILE_PHRASE, pre)
        self.assertIn(RESUME_OLD_RELIANCE_PHRASE, pre)
        self.assertIn(RESUME_AGENT_INDEX_PHRASE, pre)

    def test_rejects_the_pre_change_resume_paragraph(self):
        self.assertFalse(_resume_paragraph_cites_reconcile(PRE_CHANGE_RESUME_PARAGRAPH))

    def test_pre_task0005_resume_paragraph_keeps_the_unchanged_anchors(self):
        # Non-vacuity guard: the paragraph as it stood before task0005 keeps
        # the anchors the live paragraph keeps, so it is rejected for the
        # deferral wording and the one-condition citation, not for an
        # unrelated fixture.
        pre = _normalize_ws(PRE_TASK0005_RESUME_PARAGRAPH)
        live = _normalize_ws(_resume_paragraph_section(_read()))
        for phrase in (
            RESUME_FOUR_SOURCES_PHRASE,
            RESUME_AGENT_INDEX_PHRASE,
            RESUME_WAKE_RECONCILE_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, pre)
                self.assertIn(phrase, live)
        self.assertIn(RESUME_NEXT_WAKE_PHRASE, pre)

    def test_rejects_the_paragraph_as_it_stood_before_task0005(self):
        self.assertFalse(
            _resume_paragraph_cites_reconcile(PRE_TASK0005_RESUME_PARAGRAPH)
        )

    def test_rejects_a_paragraph_that_keeps_and_on_the_next_wake_otherwise(
        self,
    ):
        forged = _normalize_ws(FORGED_RESUME_PARAGRAPH).replace(
            "or at least one task is an unrecorded merged task.",
            "or at least one task is an unrecorded merged task, and on the "
            "next wake otherwise.",
        )
        self.assertIn("and on the next wake otherwise", forged)
        self.assertFalse(_resume_paragraph_cites_reconcile(forged))

    def test_rejects_a_paragraph_whose_citation_names_only_launched(self):
        forged = _normalize_ws(FORGED_RESUME_PARAGRAPH).replace(
            "when at least one task was left `launched` or at least one task "
            "is an unrecorded merged task.",
            "when tasks were left `launched`.",
        )
        self.assertNotEqual(forged, _normalize_ws(FORGED_RESUME_PARAGRAPH))
        self.assertFalse(_resume_paragraph_cites_reconcile(forged))

    def test_rejects_a_paragraph_that_keeps_the_old_reliance_wording(self):
        forged = _normalize_ws(FORGED_RESUME_PARAGRAPH) + (
            " It re-derives on that first post-resume wake."
        )
        self.assertFalse(_resume_paragraph_cites_reconcile(forged))

    def test_rejects_a_paragraph_that_cites_the_label_but_keeps_the_old_reliance(
        self,
    ):
        forged = _normalize_ws(FORGED_RESUME_PARAGRAPH) + (
            " Otherwise it waits for that first post-resume wake."
        )
        self.assertFalse(_resume_paragraph_cites_reconcile(forged))

    def test_rejects_a_paragraph_that_drops_the_four_sources_anchor(self):
        edited = FORGED_RESUME_PARAGRAPH.replace("from four sources", "from three sources")
        self.assertNotEqual(edited, FORGED_RESUME_PARAGRAPH)
        self.assertFalse(_resume_paragraph_cites_reconcile(edited))

    def test_rejects_a_paragraph_that_drops_the_wake_reconcile_anchor(self):
        edited = FORGED_RESUME_PARAGRAPH.replace(
            "the wake-phase reconcile (I.2.b) is what\nre-derives",
            "a reconcile is what\nre-derives",
        )
        self.assertNotEqual(edited, FORGED_RESUME_PARAGRAPH)
        self.assertFalse(_resume_paragraph_cites_reconcile(edited))

    def test_rejects_the_paragraph_without_the_merged_target_clause(self):
        self.assertFalse(
            _resume_paragraph_cites_reconcile(FORGED_RESUME_PARAGRAPH_WITHOUT_MERGED)
        )

    def test_rejects_a_paragraph_that_drops_the_same_turn_i3_proceed(self):
        edited = _normalize_ws(FORGED_RESUME_PARAGRAPH).replace(
            "proceeds to I.3 in the same turn", "waits"
        )
        self.assertFalse(_resume_paragraph_cites_reconcile(edited))

    def test_accepts_the_forged_resume_paragraph(self):
        self.assertTrue(_resume_paragraph_cites_reconcile(FORGED_RESUME_PARAGRAPH))


# ---------------------------------------------------------------------------
# AC-5: TM-2, liveness stays with I.2.b step 1
# ---------------------------------------------------------------------------


class TestAC5LivenessStaysWithStep1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = _resume_reconcile_paragraph(_read())
        cls.raw = raw
        cls.paragraph = "" if raw is None else _normalize_ws(raw)

    def setUp(self):
        # Each test fails on its own while the paragraph is missing.
        self.assertIsNotNone(
            self.raw, "I.2.a has no **Resume reconcile** paragraph"
        )

    def test_names_step_1_as_the_only_decider(self):
        self.assertTrue(_names_step1_as_only_decider(self.paragraph))

    def test_invokes_no_harness_stop_tool(self):
        self.assertFalse(_calls_stop_tool_directly(self.paragraph))

    def test_invokes_no_journal_append_helper(self):
        self.assertFalse(_calls_append_helper_directly(self.paragraph))

    def test_states_no_elapsed_time_criterion(self):
        self.assertFalse(_states_elapsed_time_criterion(self.paragraph))


class TestAC5Step1Untouched(unittest.TestCase):
    """I.2.b from its heading through step 1 is pinned by a digest over the
    raw slice. orphan-recovery-plan/task0002 replaced the liveness and
    orphan-recovery bullet of step 1, so the digest and length are those of
    the plan-mode text; the superseded pair is kept as
    `PRE_TASK0002_I2B_THROUGH_STEP1_*`."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _i2b_through_step1(_read())

    def test_i2b_heading_through_step_1_is_byte_identical_to_the_base_revision(self):
        # The name is kept; the digest pins the slice as the plan-mode text
        # of orphan-recovery-plan/task0002 reads, and the slice no longer
        # hashes to the superseded pair.
        self.assertEqual(len(self.raw), I2B_THROUGH_STEP1_LENGTH)
        self.assertEqual(_digest(self.raw), I2B_THROUGH_STEP1_SHA256)
        self.assertNotEqual(
            _digest(self.raw), PRE_TASK0002_I2B_THROUGH_STEP1_SHA256
        )
        self.assertNotEqual(
            len(self.raw), PRE_TASK0002_I2B_THROUGH_STEP1_LENGTH
        )

    def test_digest_is_sensitive_to_a_one_character_change(self):
        # Non-vacuity guard: the comparison above would notice an edit.
        self.assertNotEqual(_digest(self.raw + " "), I2B_THROUGH_STEP1_SHA256)
        self.assertNotEqual(_digest(self.raw[1:]), I2B_THROUGH_STEP1_SHA256)
        self.assertNotEqual(
            _digest(self.raw.replace("reconcile", "Reconcile", 1)),
            I2B_THROUGH_STEP1_SHA256,
        )

    def test_the_slice_runs_from_the_i2b_heading_to_the_step_2_start(self):
        self.assertTrue(self.raw.startswith(I2B_HEADING))
        self.assertIn("1. **Reconcile**", self.raw)
        self.assertNotIn(I2B_THROUGH_STEP1_END, self.raw)
        self.assertEqual(_read().count(I2B_THROUGH_STEP1_END), 1)


class TestPlanModeSentencesPresent(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-1, AC-3 (FR8): the slice the digest
    above pins holds the plan-mode invocation, the unresolved-RECOVER_SCRIPT
    rule and the mixed-outcome rule."""

    @classmethod
    def setUpClass(cls):
        cls.slice = _normalize_ws(_i2b_through_step1(_read()))

    def test_each_new_sentence_present(self):
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.slice)

    def test_forged_sanity_each_sentence_detected_if_removed(self):
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.slice.replace(phrase, ""))


class TestLivenessGuardMatchersCanFail(unittest.TestCase):
    """Negative proof and non-vacuity guard for the AC-5 matchers."""

    def test_clean_forged_paragraph_is_not_flagged(self):
        self.assertFalse(_calls_stop_tool_directly(CLEAN_PARAGRAPH))
        self.assertFalse(_calls_append_helper_directly(CLEAN_PARAGRAPH))
        self.assertFalse(_states_elapsed_time_criterion(CLEAN_PARAGRAPH))

    def test_flags_a_forged_paragraph_with_a_direct_stop_tool_call(self):
        for addition in (
            "It then stops the agent through the harness stop tool.",
            "It calls TaskStop on the recorded agent.",
        ):
            with self.subTest(addition=addition):
                forged = CLEAN_PARAGRAPH + addition
                self.assertTrue(_calls_stop_tool_directly(forged))

    def test_flags_a_forged_paragraph_with_a_direct_append_helper_call(self):
        for addition in (
            "It then runs journal-append-failed.py for the task.",
            "It then calls the append helper itself.",
        ):
            with self.subTest(addition=addition):
                forged = CLEAN_PARAGRAPH + addition
                self.assertTrue(_calls_append_helper_directly(forged))

    def test_flags_a_forged_paragraph_with_an_elapsed_time_shortcut(self):
        for addition in (
            "A task launched more than 30 minutes ago is treated as not live.",
            "A task whose transcript has been idle is treated as dead.",
            "A task past the timeout is failed.",
            "A task older than the threshold is failed.",
        ):
            with self.subTest(addition=addition):
                forged = CLEAN_PARAGRAPH + addition
                self.assertTrue(_states_elapsed_time_criterion(forged))

    def test_stop_tool_recorder_wording_is_not_a_direct_call(self):
        # The paragraph names the stop-tool recorder's reason when it routes
        # outcomes; naming that reason is not calling the stop tool.
        self.assertIn("stop-tool recorder", CLEAN_PARAGRAPH)
        self.assertFalse(_calls_stop_tool_directly(CLEAN_PARAGRAPH))


if __name__ == "__main__":
    unittest.main()
