"""Doc-contract tests for task0003 (routeback-deferred-findings): I.2.b step
1 routes a stale `launched` task with one or both artifacts missing through
the same not-live proof chain as the both-present candidates (Agent index
lookup -> Recovery -> Orphan recovery -> Same-session extension), with
artifact absence treated as evidence only and Residual kept only for the
unproven case; the Orphan recovery and Same-session extension text is
widened to cover the joined candidates; and the candidate-set predicate
that resolves `bc57aa350bb027c7` is pinned without being rewritten (finding
`12839a507a7df994` is resolved by the same edit, since the widened text
above is the rework that closes it).

Covers task0003 Acceptance Criteria
(feature-docs/routeback-deferred-findings/tasks/task0003.md):

- AC-1 (FR1): I.2.b step 1 states the three-conjunct condition (journal
  last event `launched`; at least one artifact absent, with the
  both-absent and each partial state named; the task's `Task()` call not
  among this reconcile step's own currently-outstanding calls) and the
  joining order Agent index lookup -> Recovery -> Orphan recovery ->
  Same-session extension, with the lookup stated as keyed by task id,
  needing no worktree, and citing the Agent index writer's
  orchestrator-read rule.
- AC-2 (FR1, NFR5): the same text states that artifact absence is evidence
  and never by itself a termination proof; names the five unchanged
  elements as unchanged; states that on proof a terminal `failed` under an
  existing reason enters the journal, step 1 re-replays within the same
  reconcile step, and steps 3 and 5 and I.2.c see `failed` with retry and
  route back to planning reachable; and states that Residual applies only
  when no proof is obtained.
- AC-3 (FR1): the pre-change R1 wording ("A second, independent condition
  triggers this same recovery without an Agent index lookup" and "no
  stop-tool call occurs and this condition falls to the same Residual
  treatment") is absent from `implement-phase.md`; each absence matcher has
  a negative proof against the verbatim pre-change R1 block with a
  retained-anchor guard; every retained literal listed in the task plan's
  Design section still matches.
- AC-4 (FR2): the pre-change R2/R3/R4 wording ("journal last event
  `launched`, task worktree and task branch both present", "the task
  worktree and the task branch are both observed present (else
  `task-artifacts-missing`)" and "<observed task worktree path>") is
  absent from I.2.b, each with a negative proof against its own verbatim
  pre-change sample; the R2, R3 and R4 statements are present; the six
  extended-chain codes still occur in their fixed first-occurrence order
  within I.2.b.
- AC-5 (FR3): pins, within I.2.b, the predicate "whose `Task()` call is
  not among this reconcile step's own currently-outstanding calls" and the
  Same-session extension's `stale-launched` invocation statement; a paired
  negative proof shows the loop-2 restriction literal is present in its
  verbatim sample (captured from commit `0d9d0dc4`) and absent from the
  current I.2.b; this module docstring records `bc57aa350bb027c7` as
  resolved at HEAD with these two passages as the basis.
- AC-6 (NFR4): for each of the sixteen SC6 reason codes (one module-level
  constant listing the closed set), the count of its backtick-quoted token
  in the whole of `implement-phase.md` equals its count within I.2.b; a
  negative proof shows the check flags a forged copy with one code placed
  outside I.2.b.
- AC-7 (FR10, NFR8): this module imports only the standard library (AST
  check); it matches on whitespace-normalized text through module-level
  constants each read by a positive test and its negative proof; it
  modifies no existing test module.

Also covers canonical-worktree-path-guards task0003 Acceptance Criteria
(feature-docs/canonical-worktree-path-guards/tasks/task0003.md):

- AC-1 (FR5, TS10): the `--task-worktree` clause of the Same-session
  extension invocation contract (`R4_NEW_STATEMENT`) states that the
  identity-binding step compares the value with the Agent index entry's
  recorded worktree after resolving links on both sides
  (TestTaskWorktreeComparisonResolvesLinks).
- AC-2 (FR5, TS10): "as a plain string" is absent from I.2.b, with a
  negative proof against a verbatim pre-change excerpt of the clause
  (TestTaskWorktreeComparisonResolvesLinks).
- AC-3 (TS10): every pre-existing test of this module is kept unchanged.
- AC-4 (NFR1, TS14): the standard-library import check
  (TestModuleImportsStdlibOnly) covers the whole module.

Follows the established convention (standard library only, document text
read from the repository root computed from this module's own path,
module-level constants for each literal read once by a positive test and
once by a negative proof, whitespace-normalized matching unless byte
identity is the point).

orphan-recovery-plan/task0002 (FR8, FR10) replaced the liveness and
orphan-recovery part of I.2.b step 1 with the plan-mode protocol of
`recover-orphaned-task.py`. That part no longer states the three-conjunct
derivations, the joining order, the fixed evaluation order, the reason codes,
the evidence options or the third case; the script owns them. This module
follows: each pin on that removed wording is an absence assertion, and every
absence matcher is shown against `PRE_CHANGE_REGION_SAMPLE`, the verbatim
pre-change text of that part (the samples already in this module keep working
on their stored text). The outstanding-call predicate, the retained anchor,
the surviving literals, the loop-2 restriction guard and the reason-code
placement check are unchanged. The test names are kept because test-docs
records name them. `TestPlanModeSentencesPresent` pins three of the new
sentences.
"""

import ast
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"


def _read_implement_phase():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text)


def _slice(text, start_marker, end_marker, start_from=0):
    start = text.index(start_marker, start_from)
    end = text.index(end_marker, start)
    return text[start:end]


def _i2b_section(text):
    return _slice(text, I2B_HEADING, I2C_HEADING)


# Verbatim text of I.2.b step 1's first nested bullet (the liveness and
# orphan-recovery part) at orphan-recovery-plan/task0002's base commit,
# before the plan-mode protocol replaced it. Every wording this module's
# absence assertions look for sits in it; copied with its line breaks and
# indentation, never reconstructed.
PRE_CHANGE_REGION_SAMPLE = (
    "   - Worktree/branch existence, PLUS live-agent absence, for tasks the\n"
    "     journal claims are in-flight — the check FAILS when a task's journal\n"
    "     last event is `launched` while the task worktree and the task branch\n"
    "     both exist. That two-conjunct condition is necessary but not\n"
    "     sufficient by itself: it only identifies the candidate set to run the\n"
    "     live check against, and the check FAILS only if, in addition, the\n"
    "     task's recorded agent is not live. This is the allowed-but-never-started state, since I.2.a\n"
    "     creates both artifacts before the launch call that records\n"
    "     `launched`, and what distinguishes that stale state from a normally\n"
    "     in-flight implementer that also has both artifacts is that the\n"
    "     stale one's `Task()` call has already returned without a\n"
    "     corresponding journal terminal event, while the in-flight one's has\n"
    "     not. A task whose `Task()` call has not yet returned is live by that\n"
    "     fact alone and is never touched by this check, regardless of how\n"
    "     long it has been running — the orchestrator is single-threaded and\n"
    "     never observes such a task except through its own eventual return,\n"
    "     which is what keeps this check from conflicting with I.2.c's drain\n"
    "     guarantee that a failure never rolls back or cancels siblings\n"
    "     already running. Excluding such a task from the candidate set is\n"
    "     not the cross-turn memory I.2.a's state-derivation rule bans: that\n"
    "     rule bans re-deriving in-flight status from a memory of a prior\n"
    "     turn, but a `Task()` call this same reconcile step is still waiting\n"
    "     on has not reached a prior turn at all — it is an outstanding call\n"
    "     in the current turn, the same same-turn bookkeeping the drain step\n"
    "     above already relies on to know how many launches are outstanding.\n"
    "     That bookkeeping never survives past this turn: once control\n"
    "     returns to the user, or a session ends, no orchestrator process\n"
    "     remains holding it, so after any Resume every candidate is\n"
    "     evaluated purely by the observable procedure below, with no\n"
    "     exemption — this is what Resume's four sources need to record\n"
    "     nothing about whether a given `Task()` call ever returned.\n"
    "     Consequently, the candidate set is exactly: a task whose journal\n"
    "     last event is `launched`, whose worktree and branch both exist, and\n"
    "     whose `Task()` call is not among this reconcile step's own\n"
    "     currently-outstanding calls. The not-live set is defined\n"
    "     independently of the candidate set, not by it: a candidate enters\n"
    "     the not-live set only when this check itself performs the Agent\n"
    "     index lookup for its recorded agent and that lookup either finds\n"
    "     no live match or cannot resolve it at all. The check therefore\n"
    "     does consult the Agent index directly, as its own step, not as\n"
    "     something deferred to Recovery — Recovery could not otherwise\n"
    "     determine which tasks belong in the not-live set to begin with.\n"
    "     What the check never does is call the\n"
    "     harness stop tool to probe liveness: the stop tool is invoked only\n"
    "     in Recovery below, after this check has already placed a task in the\n"
    "     not-live set. Two distinct\n"
    "     not-live cases exist: the lookup resolves to a candidate for\n"
    "     Recovery to hand to the harness stop tool, or the lookup itself is\n"
    "     unresolvable or ambiguous, in which case no stop-tool call occurs at\n"
    "     all and that case alone falls through to the Residual case below.\n"
    "     A failed check does not reclassify\n"
    "     the task by itself: the script's `tasks.{T}.state`, read as Step\n"
    "     I.2.a's Queue state script paragraph states, stays\n"
    "     authoritative, cited here rather than restated. Effect of the\n"
    "     failure: it triggers the recovery below and names the task in the\n"
    "     phase report. Recovery: the wake phase resolves that task's recorded\n"
    "     agent through the Agent index writer's orchestrator-read rule and\n"
    "     stops it through the harness stop tool; the stop-tool recorder —\n"
    "     cited from its own bullet under 'Supporting cast: journal, hooks,\n"
    "     resume' below, not restated here — records the task's terminal\n"
    "     `failed` event, so the next replay reconciles the task as `failed`\n"
    "     and it reaches the normal failed handling in I.2.c, where retry and\n"
    "     route-back are both available. That next replay is this same\n"
    "     wake-phase reconcile step re-reading the journal after the\n"
    "     stop-tool call above, not a subsequent wake: step 1 re-replays the\n"
    "     journal within this reconcile step, so the task's reconciled state\n"
    "     already reads `failed` by the time step 3 and step 5 consume it for\n"
    "     this wake. A third case exists alongside the\n"
    "     two the previous paragraph defines: the Agent index lookup\n"
    "     resolves to a candidate, but the harness stop tool stops nothing,\n"
    "     or the stop-tool recorder does not append a terminal event for\n"
    "     it. In that case the journal is unchanged exactly as it is in the\n"
    "     unresolvable/ambiguous case, so this third case receives the same\n"
    "     Residual treatment described next, not the failed handling above.\n"
    "     Residual: when the Agent index\n"
    "     lookup is unresolvable or ambiguous, the journal is unchanged, the\n"
    "     task stays in-flight, `routeback.admissible` is false (the script\n"
    "     lists the task as an `in_flight` entry of `routeback.blockers`), and\n"
    "     the phase takes the existing gate-rejected terminal, with the task\n"
    "     named in the report. A second, independent condition also joins this same not-live\n"
    "     determination. All three conjuncts are required: the task's journal\n"
    "     last event is `launched`; at least one of the task worktree and the\n"
    "     task branch does not exist — covering the both-absent state, where\n"
    "     neither the task worktree nor the task branch exists, and each partial\n"
    "     state, where the task worktree exists but the task branch does not, or\n"
    "     the task branch exists but the task worktree does not; and the task's\n"
    "     `Task()` call is not among this reconcile step's own\n"
    "     currently-outstanding calls. Such a task joins the same not-live\n"
    "     determination as the both-present candidate set above, in this order:\n"
    "     the Agent index lookup, keyed by task id and needing no worktree,\n"
    "     performed through the Agent index writer's orchestrator-read rule —\n"
    "     cited, not restated, IMPLEMENTATION.md D6; Recovery, the harness stop\n"
    "     tool, then the stop-tool recorder's terminal `failed`; Orphan\n"
    "     recovery, the legacy chain below; the Same-session extension below.\n"
    "     Artifact absence here is observed evidence carried into that chain and\n"
    "     is never, by itself, proof that the agent terminated. Unchanged by\n"
    "     this condition, and named here as unchanged: the outstanding-call\n"
    "     exclusion above, the termination conjunct, the stop-result conjunct,\n"
    "     the agent-identity binding, and the append-time launch-identity\n"
    "     recheck. On proof, a terminal `failed` enters the journal under an\n"
    "     existing reason — `orphaned`, `stale-launched`, or the stop-tool\n"
    "     recorder's own — step 1 re-replays the journal within this same\n"
    "     reconcile step, and steps 3 and 5 and I.2.c see `failed`, with retry\n"
    "     and route back to planning both reachable. The Residual case above\n"
    "     applies to this condition too, and only when no proof is obtained.\n"
    "     Writing the journal is never this phase's own role, except through the\n"
    "     Supporting cast Journal bullet's exception below — cited, not\n"
    "     restated. This recovery runs during this wake-phase reconcile step,\n"
    "     hence before I.2.c's user-facing menu is offered.\n"
    "\n"
    "     Orphan recovery: for exactly the not-live candidate set already\n"
    "     established above — journal last event `launched`, with the task\n"
    "     worktree and the task branch either both present or with at least one\n"
    "     of them absent per the condition joined above, and the Agent index\n"
    "     lookup resolving to no live agent (unresolvable, ambiguous, or the\n"
    "     third case where the stop tool stops nothing) — the orchestrator makes\n"
    "     one further attempt before the Residual above is taken as final. It first emits a marker token into\n"
    "     its own transcript via a command run immediately before the next step\n"
    "     (IMPLEMENTATION.md D2), then invokes\n"
    "     `RECOVER_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/recover-orphaned-task.py`\n"
    "     (resolved per Step I.0 step 4) for the candidate task with\n"
    "     `{project_root}` (the main working tree) as its working directory,\n"
    "     passing that marker (or, when the orchestrator's own session identity\n"
    "     and start time are already known some other way, those values\n"
    "     directly — D2 form 1 takes precedence over the marker scan). That\n"
    "     script gathers evidence in this fixed order, stopping at the first\n"
    "     unmet condition with the named residual reason code and invoking\n"
    "     nothing further: an Agent index entry exists for the task (else\n"
    "     `no-agent-entry`); that entry is bound to the launch under recovery,\n"
    "     per D7 — its own `at` is not earlier than the `at` of the LAST\n"
    "     `launched` journal event recorded for the task by more than D7's\n"
    "     tolerance, with both timestamps parsing and comparable, skipped\n"
    "     entirely when the journal records no `launched` event for the task at\n"
    "     all (else `stale-agent-entry`); the entry carries a session identity\n"
    "     (else `no-session-id`); the identity passes SC5's format-validation\n"
    "     rule (else `invalid-session-id`); the current session's identity and\n"
    "     start time resolve per D2 (else `current-session-unknown`); the\n"
    "     recorded identity differs from the current one (else `same-session`);\n"
    "     the D1-derived transcripts directory exists and the assembled\n"
    "     transcript path resolves inside it (else `transcripts-dir-missing`);\n"
    "     the transcript yields at least one usable timestamp (else\n"
    "     `transcript-unreadable`); and that newest usable timestamp is strictly\n"
    "     older than the current session's start, per D3 (else\n"
    "     `transcript-active`). Only when every condition holds does it invoke\n"
    "     `em-workflow/scripts/journal-append-failed.py` exactly once, with the\n"
    "     task id and reason `orphaned`; that helper takes the journal's\n"
    "     exclusive advisory lock, replays it, and appends `failed` only when\n"
    "     the task's final event is still `launched` (a no-op when it is\n"
    "     already `merged` or `failed`). This invocation is one of the\n"
    "     invocation sites of the single helper exception the Supporting cast\n"
    "     Journal bullet below states — the other orchestrator-caused site\n"
    "     being this step's own ancestor-check branch — cited here, not\n"
    "     restated. Any residual outcome from either script leaves the journal\n"
    "     byte-identical\n"
    "     to its pre-call content: the Residual above stands unchanged as this\n"
    "     candidate's outcome. When RECOVER_SCRIPT cannot be resolved, whether\n"
    "     for this invocation or for the re-invocation under the Same-session\n"
    "     extension below, nothing is invoked — no other location, in\n"
    "     particular no cwd-relative path, is tried — and this candidate's\n"
    "     outcome is the Residual above, with the journal unchanged. Full\n"
    "     contract: IMPLEMENTATION.md's SC2\n"
    "     (`journal-append-failed.py`), SC3 (`recover-orphaned-task.py`), SC6\n"
    "     (the reason-code set) and D7 (the launch-binding rule).\n"
    "\n"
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
    "     above does.\n"
    "\n"
    "     Invocation contract for this branch: the orchestrator re-invokes\n"
    "     the same\n"
    "     `RECOVER_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/recover-orphaned-task.py`\n"
    "     (resolved per Step I.0 step 4) for the same candidate task with\n"
    "     `{project_root}` (the main working tree) as its working directory,\n"
    "     and with the same journal, Agent-index and identity inputs the call\n"
    "     above already passes, plus at least one of seven evidence inputs —\n"
    "     `--worktree-present yes|no`, `--branch-present yes|no`,\n"
    "     `--task-worktree` set to the task's expected worktree path\n"
    "     (`$WT_ROOT/{T}`), supplied whether or not that path exists and\n"
    "     compared by the identity-binding step with the Agent index entry's\n"
    "     recorded worktree after resolving links on both sides (SC-2),\n"
    "     `--stop-target <the agent identity the stop call was made\n"
    "     against>`, `--launch-termination\n"
    "     terminated|running|launch-accepted|error|output-idle` (only\n"
    "     `terminated` proves the step; `running` yields agent-still-live;\n"
    "     `launch-accepted`, `error`, `output-idle`, any unrecognized token and\n"
    "     an absent input all yield agent-termination-unproven — never round one\n"
    "     of them up to `terminated`), `--stop-result not-running|error`, and\n"
    "     `--stop-result-target <the identity the stop result is about>`.\n"
    "     Supplying one or more of them is what opts into this extended chain;\n"
    "     supplying none reproduces the terminal `same-session` outcome of the\n"
    "     branch above unchanged. On full proof that script — never the\n"
    "     orchestrator — invokes `em-workflow/scripts/journal-append-failed.py`\n"
    "     itself, passing `--launch-at` set to the launch identity observed when\n"
    "     this chain started, which is what lets the helper compare launch\n"
    "     identity rather than merely the event name inside its own lock."
)


def _normalized_region_sample():
    return _normalize_ws(PRE_CHANGE_REGION_SAMPLE)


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


# Present in the sample above and in the live I.2.b: guards the absence
# assertions against passing because the sample or the section is the wrong
# place.
REGION_SAMPLE_RETAINED_ANCHOR = "Worktree/branch existence, PLUS live-agent absence"

# The new text's own statement that artifact presence is evidence only.
NEW_ARTIFACT_EVIDENCE_PHRASE = (
    "their presence never excludes a task, and never proves, by itself, "
    "that the agent terminated"
)
NEW_REPLAY_PHRASE = (
    "step 1 re-replays the journal within this same reconcile step, so "
    "steps 3 and 5 and I.2.c see `failed`"
)


# --- AC-1: three-conjunct condition + joining order -----------------------

CONJUNCT_LAST_EVENT_LAUNCHED = "the task's journal last event is `launched`"
CONJUNCT_ARTIFACT_BOTH_ABSENT = (
    "the both-absent state, where neither the task worktree nor the task "
    "branch exists"
)
CONJUNCT_ARTIFACT_PARTIAL_STATE = (
    "each partial state, where the task worktree exists but the task "
    "branch does not, or the task branch exists but the task worktree "
    "does not"
)
CONJUNCT_TASK_CALL_NOT_OUTSTANDING = (
    "the task's `Task()` call is not among this reconcile step's own "
    "currently-outstanding calls"
)

JOIN_ORDER_LOOKUP_WITH_CITATION = (
    "the Agent index lookup, keyed by task id and needing no worktree, "
    "performed through the Agent index writer's orchestrator-read rule"
)
JOIN_ORDER_RECOVERY = (
    "Recovery, the harness stop tool, then the stop-tool recorder's "
    "terminal `failed`"
)
JOIN_ORDER_ORPHAN_RECOVERY = "Orphan recovery, the legacy chain below"
JOIN_ORDER_SAME_SESSION_EXTENSION = "the Same-session extension below"

JOIN_ORDER_STAGES = (
    JOIN_ORDER_LOOKUP_WITH_CITATION,
    JOIN_ORDER_RECOVERY,
    JOIN_ORDER_ORPHAN_RECOVERY,
    JOIN_ORDER_SAME_SESSION_EXTENSION,
)


# orphan-recovery-plan/task0002: the three-conjunct derivation and the
# both-absent / partial-state wording are removed from I.2.b; the
# outstanding-call predicate stays (the new text states it for the targets).
REMOVED_CONJUNCT_PHRASES = (
    CONJUNCT_LAST_EVENT_LAUNCHED,
    CONJUNCT_ARTIFACT_BOTH_ABSENT,
    CONJUNCT_ARTIFACT_PARTIAL_STATE,
)


class TestR1ThreeConjunctConditionPresent(unittest.TestCase):
    """The three-conjunct derivation is absent from I.2.b now; the
    outstanding-call predicate is still stated. The test names are kept."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.region = _normalized_region_sample()

    def test_all_three_conjuncts_present(self):
        # Converted to absence assertions for the derivation wording (the
        # name is kept); the outstanding-call predicate stays present.
        for phrase in REMOVED_CONJUNCT_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b)
        self.assertIn(CONJUNCT_TASK_CALL_NOT_OUTSTANDING, self.i2b)

    def test_negative_proof_each_conjunct_removed_is_detected(self):
        # Each absence matcher fires on the pre-change wording.
        for phrase in REMOVED_CONJUNCT_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.region)
        forged = self.i2b.replace(CONJUNCT_TASK_CALL_NOT_OUTSTANDING, "")
        self.assertNotIn(CONJUNCT_TASK_CALL_NOT_OUTSTANDING, forged)

    def test_region_sample_retains_anchor(self):
        self.assertIn(REGION_SAMPLE_RETAINED_ANCHOR, self.region)
        self.assertIn(REGION_SAMPLE_RETAINED_ANCHOR, self.i2b)


class TestR1JoiningOrderInFixedRelativeOrder(unittest.TestCase):
    """The joining order (Agent index lookup -> Recovery -> Orphan recovery
    -> Same-session extension) is the script's evaluation order now and is
    absent from I.2.b. The test names are kept; the order is checked on the
    pre-change sample."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.region = _normalized_region_sample()

    def test_all_four_stages_present(self):
        # Converted to absence assertions (the name is kept).
        for phrase in JOIN_ORDER_STAGES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b)

    def test_stages_appear_in_fixed_relative_order(self):
        # The order the absence matchers used to pin holds in the
        # pre-change sample.
        positions = [self.region.index(phrase) for phrase in JOIN_ORDER_STAGES]
        self.assertEqual(positions, sorted(positions))

    def test_negative_proof_missing_stage_is_detected(self):
        # Placing the pre-change wording into I.2.b makes the absence
        # matcher fire for the stage.
        forged = self.i2b + " " + self.region
        self.assertIn(JOIN_ORDER_ORPHAN_RECOVERY, forged)

    def test_negative_proof_out_of_order_stages_detected(self):
        forged = self.region.replace(
            JOIN_ORDER_LOOKUP_WITH_CITATION, "__PLACEHOLDER__"
        ).replace(
            JOIN_ORDER_SAME_SESSION_EXTENSION, JOIN_ORDER_LOOKUP_WITH_CITATION
        ).replace("__PLACEHOLDER__", JOIN_ORDER_SAME_SESSION_EXTENSION)
        positions = [forged.index(phrase) for phrase in JOIN_ORDER_STAGES]
        self.assertNotEqual(positions, sorted(positions))


# --- AC-2: evidence-only, unchanged elements, on-proof outcome, Residual --

ARTIFACT_ABSENCE_EVIDENCE_ONLY = (
    "observed evidence carried into that chain and is never, by itself, "
    "proof that the agent terminated"
)
FIVE_UNCHANGED_ELEMENTS = (
    "the outstanding-call exclusion above, the termination conjunct, the "
    "stop-result conjunct, the agent-identity binding, and the "
    "append-time launch-identity recheck"
)
ON_PROOF_JOURNAL_ENTRY = (
    "a terminal `failed` enters the journal under an existing reason "
    "— `orphaned`, `stale-launched`, or the stop-tool recorder's own"
)
ON_PROOF_REPLAY_AND_REACHABILITY = (
    "step 1 re-replays the journal within this same reconcile step, and "
    "steps 3 and 5 and I.2.c see `failed`, with retry and route back to "
    "planning both reachable"
)
RESIDUAL_ONLY_WHEN_NO_PROOF = (
    "The Residual case above applies to this condition too, and only "
    "when no proof is obtained"
)

AC2_PHRASES = (
    ARTIFACT_ABSENCE_EVIDENCE_ONLY,
    FIVE_UNCHANGED_ELEMENTS,
    ON_PROOF_JOURNAL_ENTRY,
    ON_PROOF_REPLAY_AND_REACHABILITY,
    RESIDUAL_ONLY_WHEN_NO_PROOF,
)


class TestR1EvidenceUnchangedOutcomeAndResidual(unittest.TestCase):
    """The five AC2 phrases are the pre-change wording of the artifact
    evidence, the unchanged elements, the on-proof outcome, the replay and
    the Residual-only-without-proof sentence. The plan-mode text words these
    differently (`NEW_ARTIFACT_EVIDENCE_PHRASE`, `NEW_REPLAY_PHRASE`), so the
    old phrases are absent from I.2.b now. The test names are kept."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.region = _normalized_region_sample()

    def test_all_phrases_present(self):
        # Converted to absence assertions (the name is kept); the new
        # wording of the two kept ideas is present.
        for phrase in AC2_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b)
        self.assertIn(NEW_ARTIFACT_EVIDENCE_PHRASE, self.i2b)
        self.assertIn(NEW_REPLAY_PHRASE, self.i2b)

    def test_negative_proof_each_phrase_removed_is_detected(self):
        # Each absence matcher fires on the pre-change wording; each new
        # phrase is absent from it.
        for phrase in AC2_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.region)
        self.assertNotIn(NEW_ARTIFACT_EVIDENCE_PHRASE, self.region)
        self.assertNotIn(NEW_REPLAY_PHRASE, self.region)


# --- AC-3: pre-change R1 wording removed, retained anchor kept -----------

# Verbatim from implement-phase.md at this task's base commit
# (eabf72783f7415e0b7c9103a0de01bd903ea832a), before this task's edit.
PRE_CHANGE_R1_SAMPLE = (
    "Residual: when the Agent index\n"
    "     lookup is unresolvable or ambiguous, the journal is unchanged, the\n"
    "     task stays in-flight, the route-back gate blocks, and the phase\n"
    "     takes the existing gate-rejected terminal, with the task named in\n"
    "     the report. A second, independent condition triggers this same\n"
    "     recovery without an Agent index lookup: a task's journal last event\n"
    "     is `launched` AND the task worktree does not exist AND the task\n"
    "     branch does not exist — neither artifact remains to correlate a\n"
    "     live agent against, so this condition is checked on its own, never\n"
    "     gated on the Agent index resolving \"no live agent\". A partial-artifact\n"
    "     state — the task worktree exists but the task branch does not, or the\n"
    "     task branch exists but the task worktree does not — is not this\n"
    "     condition, but a task's journal last event being `launched` together\n"
    "     with either partial-artifact state also triggers this same recovery,\n"
    "     for the same reason: at least one artifact needed to correlate a live\n"
    "     agent is already gone. Since there is no\n"
    "     candidate to pass to the harness stop tool here, no stop-tool call\n"
    "     occurs and this condition falls to the same Residual treatment as an\n"
    "     unresolvable Agent index lookup above: the journal is unchanged\n"
    "     (writing it is never this phase's role — Supporting cast's Journal\n"
    "     bullet below owns that rule, cited not restated), the task stays\n"
    "     in-flight, the route-back gate blocks, and the phase takes the\n"
    "     existing gate-rejected terminal, with the task named in the report.\n"
    "     This recovery runs during this wake-phase reconcile step, hence\n"
    "     before I.2.c's user-facing menu is offered."
)

R1_RETAINED_ANCHOR = (
    "This recovery runs during this wake-phase reconcile step, hence "
    "before I.2.c's user-facing menu is offered."
)

FORBIDDEN_SECOND_CONDITION_LEADIN = (
    "A second, independent condition triggers this same recovery without "
    "an Agent index lookup"
)
FORBIDDEN_NO_STOP_TOOL_FALLTHROUGH = (
    "no stop-tool call occurs and this condition falls to the same "
    "Residual treatment"
)

# The task plan's Design section's "Retained literals" list: sentences that
# must still match (after whitespace normalization) even though this task
# rewrites the surrounding prose.
ALL_DESIGN_RETAINED_LITERALS = (
    "the check FAILS when a task's journal last event is `launched` while "
    "the task worktree and the task branch both exist",
    "the allowed-but-never-started state, since I.2.a creates both "
    "artifacts before the launch call that records `launched`",
    "when the Agent index lookup is unresolvable or ambiguous, the "
    "journal is unchanged, the task stays in-flight, `routeback.admissible` "
    "is false (the script lists the task as an `in_flight` entry of "
    "`routeback.blockers`), and the phase takes the existing gate-rejected "
    "terminal",
    "This recovery runs during this wake-phase reconcile step, hence "
    "before I.2.c's user-facing menu is offered",
    "reaches the normal failed handling in I.2.c, where retry and "
    "route-back are both available",
    "for exactly the not-live candidate set already established above",
    "the Agent index writer's orchestrator-read rule",
    "explicit harness evidence that THIS launch's execution terminated",
    "an explicit not-running (or absent) stop-tool result for the SAME "
    "bound agent identity",
    "no elapsed-time threshold and no transcript or output-file idle "
    "interval substitutes for either conjunct",
    "The recorded session identity is never used as the stop target on "
    "this branch",
    "invoke `em-workflow/scripts/journal-append-failed.py` exactly once, "
    "with the task id and reason `stale-launched`",
)
# orphan-recovery-plan/task0002: nine of the twelve literals above described
# the derivation, the fixed order or the script's own steps and are removed
# from I.2.b; the three below are still stated there.
DESIGN_RETAINED_LITERALS = tuple(
    phrase
    for phrase in ALL_DESIGN_RETAINED_LITERALS
    if phrase
    in (
        "This recovery runs during this wake-phase reconcile step, hence "
        "before I.2.c's user-facing menu is offered",
        "reaches the normal failed handling in I.2.c, where retry and "
        "route-back are both available",
        "the Agent index writer's orchestrator-read rule",
    )
)
REMOVED_DESIGN_LITERALS = tuple(
    phrase
    for phrase in ALL_DESIGN_RETAINED_LITERALS
    if phrase not in DESIGN_RETAINED_LITERALS
)

# The Supporting cast's own orchestrator-read rule wording (cited, never
# restated, from I.2.b) -- must not appear inside I.2.b itself.
SUPPORTING_CAST_OWN_WORDING = (
    "the orchestrator selects that task's most recently appended entry"
)


class TestR1OldWordingRemovedAndRetainedLiteralsKept(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.sample = _normalize_ws(PRE_CHANGE_R1_SAMPLE)

    def test_forbidden_phrases_absent_from_live_doc(self):
        for phrase in (
            FORBIDDEN_SECOND_CONDITION_LEADIN,
            FORBIDDEN_NO_STOP_TOOL_FALLTHROUGH,
        ):
            with self.subTest(phrase=phrase):
                self.assertNotIn(_normalize_ws(phrase), self.i2b)

    def test_retained_anchor_present_in_live_doc(self):
        self.assertIn(_normalize_ws(R1_RETAINED_ANCHOR), self.i2b)

    def test_negative_proof_forbidden_phrases_present_in_pre_change_sample(
        self,
    ):
        # The matcher above is not vacuous: the pre-change sample -- which
        # also carries the retained anchor, so the sample itself is
        # correctly targeted -- DOES contain both forbidden phrases.
        self.assertIn(_normalize_ws(R1_RETAINED_ANCHOR), self.sample)
        for phrase in (
            FORBIDDEN_SECOND_CONDITION_LEADIN,
            FORBIDDEN_NO_STOP_TOOL_FALLTHROUGH,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(_normalize_ws(phrase), self.sample)

    def test_design_retained_literals_still_match(self):
        self.assertEqual(len(DESIGN_RETAINED_LITERALS), 3)
        for phrase in DESIGN_RETAINED_LITERALS:
            with self.subTest(phrase=phrase):
                self.assertIn(_normalize_ws(phrase), self.i2b)

    def test_removed_design_literals_are_absent_and_in_the_region_sample(self):
        self.assertEqual(len(REMOVED_DESIGN_LITERALS), 9)
        region = _normalized_region_sample()
        for phrase in REMOVED_DESIGN_LITERALS:
            with self.subTest(phrase=phrase):
                self.assertNotIn(_normalize_ws(phrase), self.i2b)
                self.assertIn(_normalize_ws(phrase), region)

    def test_negative_proof_retained_literal_removed_is_detected(self):
        phrase = DESIGN_RETAINED_LITERALS[0]
        forged = self.i2b.replace(_normalize_ws(phrase), "")
        self.assertNotIn(_normalize_ws(phrase), forged)

    def test_supporting_cast_own_wording_not_duplicated_into_i2b(self):
        self.assertNotIn(SUPPORTING_CAST_OWN_WORDING, self.i2b)


# --- AC-4: pre-change R2/R3/R4 wording removed, new statements present ---

PRE_CHANGE_R2_SAMPLE = (
    "Orphan recovery: for exactly the not-live candidate set already\n"
    "     established above — journal last event `launched`, task worktree and\n"
    "     task branch both present, Agent index lookup resolving to no live\n"
    "     agent (unresolvable, ambiguous, or the third case where the stop tool\n"
    "     stops nothing) — the orchestrator makes one further attempt before the\n"
    "     Residual above is taken as final."
)
R2_RETAINED_ANCHOR = "for exactly the not-live candidate set already established above"
FORBIDDEN_R2_BOTH_PRESENT = (
    "journal last event `launched`, task worktree and task branch both "
    "present"
)
R2_NEW_STATEMENT = (
    "with the task worktree and the task branch either both present or "
    "with at least one of them absent per the condition joined above"
)

PRE_CHANGE_R3_SAMPLE = (
    "the task worktree and the task branch are both observed present\n"
    "     (else `task-artifacts-missing`); the stop target's identity is\n"
    "     uniquely bound to the selected Agent index entry (else\n"
    "     `agent-identity-unproven`);"
)
R3_RETAINED_ANCHOR = (
    "the stop target's identity is uniquely bound to the selected Agent "
    "index entry (else `agent-identity-unproven`)"
)
FORBIDDEN_R3_BOTH_OBSERVED_PRESENT = (
    "the task worktree and the task branch are both observed present "
    "(else `task-artifacts-missing`)"
)
R3_NEW_STATEMENT = (
    "each of the task worktree and the task branch observations is "
    "supplied as exactly `yes` or `no` (else `task-artifacts-missing`), "
    "with both values carried as evidence and neither one, by itself, "
    "ending the chain (SC-2)"
)

PRE_CHANGE_R4_SAMPLE = (
    "`--worktree-present yes|no`,\n"
    "     `--branch-present yes|no`, `--task-worktree <observed task\n"
    "     worktree path>`, `--stop-target <the agent identity the stop call\n"
    "     was made against>`,"
)
R4_RETAINED_ANCHOR = "`--branch-present yes|no`"
FORBIDDEN_R4_OBSERVED_PATH = "<observed task worktree path>"
R4_NEW_STATEMENT = (
    "`--task-worktree` set to the task's expected worktree path "
    "(`$WT_ROOT/{T}`), supplied whether or not that path exists and "
    "compared by the identity-binding step with the Agent index entry's "
    "recorded worktree after resolving links on both sides (SC-2)"
)

EXTENDED_CHAIN_CODES_IN_ORDER = (
    "task-artifacts-missing",
    "agent-identity-unproven",
    "agent-termination-unproven",
    "agent-still-live",
    "stop-result-unproven",
    "launch-changed",
)


class TestR2R3R4OldWordingRemovedAndNewStatementsPresent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))

    def test_forbidden_phrases_absent_from_live_doc(self):
        for phrase in (
            FORBIDDEN_R2_BOTH_PRESENT,
            FORBIDDEN_R3_BOTH_OBSERVED_PRESENT,
            FORBIDDEN_R4_OBSERVED_PATH,
        ):
            with self.subTest(phrase=phrase):
                self.assertNotIn(_normalize_ws(phrase), self.i2b)

    def test_retained_anchors_present_in_live_doc(self):
        # Converted: the three anchors sat in the Orphan recovery paragraph,
        # the extended chain and its invocation contract, which are gone from
        # I.2.b (the name is kept). Each anchor is still in the pre-change
        # region sample, which is the shared place the samples come from.
        region = _normalized_region_sample()
        for anchor in (R2_RETAINED_ANCHOR, R3_RETAINED_ANCHOR, R4_RETAINED_ANCHOR):
            with self.subTest(anchor=anchor):
                self.assertNotIn(_normalize_ws(anchor), self.i2b)
                self.assertIn(_normalize_ws(anchor), region)

    def test_negative_proof_forbidden_phrases_present_in_their_samples(self):
        pairs = (
            (FORBIDDEN_R2_BOTH_PRESENT, PRE_CHANGE_R2_SAMPLE, R2_RETAINED_ANCHOR),
            (
                FORBIDDEN_R3_BOTH_OBSERVED_PRESENT,
                PRE_CHANGE_R3_SAMPLE,
                R3_RETAINED_ANCHOR,
            ),
            (FORBIDDEN_R4_OBSERVED_PATH, PRE_CHANGE_R4_SAMPLE, R4_RETAINED_ANCHOR),
        )
        for phrase, sample, anchor in pairs:
            with self.subTest(phrase=phrase):
                normalized_sample = _normalize_ws(sample)
                self.assertIn(_normalize_ws(phrase), normalized_sample)
                self.assertIn(_normalize_ws(anchor), normalized_sample)

    def test_new_statements_present(self):
        # Converted to absence assertions (the name is kept): the three
        # widened statements belong to the script's chain now.
        for phrase in (R2_NEW_STATEMENT, R3_NEW_STATEMENT, R4_NEW_STATEMENT):
            with self.subTest(phrase=phrase):
                self.assertNotIn(_normalize_ws(phrase), self.i2b)

    def test_negative_proof_new_statement_removed_is_detected(self):
        # Each absence matcher fires on the pre-change wording.
        region = _normalized_region_sample()
        for phrase in (R2_NEW_STATEMENT, R3_NEW_STATEMENT, R4_NEW_STATEMENT):
            with self.subTest(phrase=phrase):
                self.assertIn(_normalize_ws(phrase), region)

    def test_extended_chain_codes_still_in_fixed_first_occurrence_order(self):
        # The codes are absent from I.2.b (the name is kept); their fixed
        # first-occurrence order is what the pre-change sample shows.
        for code in EXTENDED_CHAIN_CODES_IN_ORDER:
            with self.subTest(code=code):
                self.assertNotIn(f"`{code}`", self.i2b)
        region = _normalized_region_sample()
        positions = [
            region.index(f"`{code}`") for code in EXTENDED_CHAIN_CODES_IN_ORDER
        ]
        self.assertEqual(positions, sorted(positions))

    def test_negative_proof_out_of_order_extended_codes_detected(self):
        forged = _normalized_region_sample().replace(
            "`task-artifacts-missing`", "`__PLACEHOLDER__`"
        ).replace("`launch-changed`", "`task-artifacts-missing`").replace(
            "`__PLACEHOLDER__`", "`launch-changed`"
        )
        positions = [
            forged.index(f"`{code}`") for code in EXTENDED_CHAIN_CODES_IN_ORDER
        ]
        self.assertNotEqual(positions, sorted(positions))


# --- canonical-worktree-path-guards task0003: --task-worktree comparison --
#
# The `--task-worktree` clause of the Same-session extension invocation
# contract states that the identity-binding step compares the value with the
# Agent index entry's recorded worktree after resolving links on both sides
# (FR5, TS10). `R4_NEW_STATEMENT` above is the full new clause; the pieces
# below prove that the old plain-string comparison wording is gone.

# Verbatim excerpt of the clause from I.2.b of
# em-workflow/references/implement-phase.md as it read at the base revision
# of canonical-worktree-path-guards task0003, before the clause was
# reworded. Taken verbatim; never reconstructed.
PRE_CHANGE_TASK_WORKTREE_CLAUSE_SAMPLE = (
    "     `--task-worktree` set to the task's expected worktree path\n"
    "     (`$WT_ROOT/{T}`), supplied whether or not that path exists and\n"
    "     compared by the identity-binding step as a plain string against the\n"
    "     Agent index entry's recorded worktree (SC-2), `--stop-target <the\n"
)
FORBIDDEN_TASK_WORKTREE_PLAIN_STRING = "as a plain string"
TASK_WORKTREE_CLAUSE_RETAINED_ANCHOR = (
    "`--task-worktree` set to the task's expected worktree path "
    "(`$WT_ROOT/{T}`), supplied whether or not that path exists"
)
TASK_WORKTREE_CLAUSE_REQUIRED_PARTS = (
    "`$WT_ROOT/{T}`",
    "supplied whether or not that path exists",
    "compared by the identity-binding step with the Agent index entry's "
    "recorded worktree",
    "after resolving links on both sides",
)


class TestTaskWorktreeComparisonResolvesLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))
        cls.sample = _normalize_ws(PRE_CHANGE_TASK_WORKTREE_CLAUSE_SAMPLE)

    def test_ac1_new_clause_present_in_live_i2b(self):
        # Converted to an absence assertion (the name is kept): the
        # Same-session extension invocation contract is gone from I.2.b.
        self.assertNotIn(_normalize_ws(R4_NEW_STATEMENT), self.i2b)

    def test_ac1_constant_states_every_required_part_of_the_clause(self):
        statement = _normalize_ws(R4_NEW_STATEMENT)
        for part in TASK_WORKTREE_CLAUSE_REQUIRED_PARTS:
            with self.subTest(part=part):
                self.assertIn(_normalize_ws(part), statement)

    def test_ac1_negative_proof_clause_without_link_resolution_is_detected(self):
        part = TASK_WORKTREE_CLAUSE_REQUIRED_PARTS[-1]
        region = _normalized_region_sample()
        self.assertIn(_normalize_ws(R4_NEW_STATEMENT), region)
        forged_statement = _normalize_ws(R4_NEW_STATEMENT).replace(
            _normalize_ws(part), ""
        )
        self.assertNotIn(_normalize_ws(part), forged_statement)
        forged_region = region.replace(
            _normalize_ws(R4_NEW_STATEMENT), forged_statement
        )
        self.assertNotIn(_normalize_ws(R4_NEW_STATEMENT), forged_region)

    def test_ac2_plain_string_wording_absent_from_live_i2b(self):
        self.assertNotIn(
            _normalize_ws(FORBIDDEN_TASK_WORKTREE_PLAIN_STRING), self.i2b
        )

    def test_ac2_retained_anchor_present_in_live_i2b(self):
        # Converted to an absence assertion (the name is kept): the clause
        # the anchor opens is gone from I.2.b.
        self.assertNotIn(
            _normalize_ws(TASK_WORKTREE_CLAUSE_RETAINED_ANCHOR), self.i2b
        )

    def test_ac2_negative_proof_pre_change_excerpt_holds_phrase_and_anchor(self):
        # The absence search above is not vacuous: the verbatim pre-change
        # excerpt -- which also carries the retained anchor, so the excerpt
        # itself is correctly targeted -- DOES contain the forbidden phrase.
        self.assertIn(
            _normalize_ws(TASK_WORKTREE_CLAUSE_RETAINED_ANCHOR), self.sample
        )
        self.assertIn(
            _normalize_ws(FORBIDDEN_TASK_WORKTREE_PLAIN_STRING), self.sample
        )

    def test_ac2_negative_proof_old_clause_in_i2b_is_detected(self):
        # Placing the pre-change clause into I.2.b makes the absence
        # matcher of test_ac2_plain_string_wording_absent_from_live_i2b fire.
        forged_i2b = self.i2b + " " + self.sample
        self.assertIn(
            _normalize_ws(FORBIDDEN_TASK_WORKTREE_PLAIN_STRING), forged_i2b
        )


# --- AC-5: FR3 pin (bc57aa350bb027c7) + loop-2 negative proof -------------

CANDIDATE_SET_PREDICATE = (
    "whose `Task()` call is not among this reconcile step's own "
    "currently-outstanding calls"
)
STALE_LAUNCHED_INVOCATION = (
    "invoke `em-workflow/scripts/journal-append-failed.py` exactly once, "
    "with the task id and reason `stale-launched`"
)

# Verbatim excerpt from em-workflow/references/implement-phase.md, lines
# 388-396, at commit 0d9d0dc4 ("fix(routeback-admissibility-exits): review
# round 3 loop 2") -- the loop-2 wording that restricted the candidate set
# to `launched` events recorded before the current session started. Taken
# verbatim; never reconstructed.
LOOP2_VERBATIM_SAMPLE = (
    "     ever returned. Consequently, this check's candidate set excludes any\n"
    "     task that the current session's own I.2.a launched: such a task's\n"
    "     `Task()` call may still be running in this same session and this\n"
    "     check has no way to observe that, so it is never eligible for the\n"
    "     liveness probe below regardless of its journal last event. Only a\n"
    "     task whose `launched` event was recorded before the current session\n"
    "     began (i.e. surviving a Resume, so it cannot be this session's own\n"
    "     in-flight call) is eligible to enter the candidate set and be\n"
    "     evaluated by the liveness probe. This check never calls the"
)
LOOP2_RESTRICTION_PHRASE = (
    "Only a task whose `launched` event was recorded before the current "
    "session began"
)


class TestFR3PinAndLoop2RestrictionAbsent(unittest.TestCase):
    """Covers finding bc57aa350bb027c7: resolved at HEAD by pinning the
    candidate-set predicate (never session-keyed) together with the
    Same-session extension's `stale-launched` invocation -- both already
    present, unchanged, in I.2.b -- rather than by rewriting the
    candidate-set sentence. The loop-2 wording that WOULD have
    session-keyed the candidate set is proven absent from the current text.
    """

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read_implement_phase()))

    def test_candidate_set_predicate_pinned(self):
        self.assertIn(_normalize_ws(CANDIDATE_SET_PREDICATE), self.i2b)

    def test_stale_launched_invocation_pinned(self):
        # Converted to an absence assertion (the name is kept): the
        # Same-session extension's helper invocation sentence describes the
        # script's own step and is gone from I.2.b.
        self.assertNotIn(_normalize_ws(STALE_LAUNCHED_INVOCATION), self.i2b)
        self.assertIn(
            _normalize_ws(STALE_LAUNCHED_INVOCATION),
            _normalized_region_sample(),
        )

    def test_negative_proof_pinned_phrases_removed_are_detected(self):
        forged = self.i2b.replace(_normalize_ws(CANDIDATE_SET_PREDICATE), "")
        self.assertNotIn(_normalize_ws(CANDIDATE_SET_PREDICATE), forged)

    def test_loop2_restriction_present_in_its_own_verbatim_sample(self):
        self.assertIn(
            _normalize_ws(LOOP2_RESTRICTION_PHRASE),
            _normalize_ws(LOOP2_VERBATIM_SAMPLE),
        )

    def test_loop2_restriction_absent_from_current_i2b(self):
        self.assertNotIn(_normalize_ws(LOOP2_RESTRICTION_PHRASE), self.i2b)


# --- AC-6: SC6 reason-code placement (NFR4) -------------------------------

# The closed set of sixteen SC6 residual reason codes (recover-orphaned-task.py).
ALL_SC6_REASON_CODES = (
    "no-agent-entry",
    "stale-agent-entry",
    "no-session-id",
    "invalid-session-id",
    "current-session-unknown",
    "same-session",
    "transcripts-dir-missing",
    "transcript-unreadable",
    "transcript-active",
    "journal-not-launched",
    "task-artifacts-missing",
    "agent-identity-unproven",
    "agent-termination-unproven",
    "agent-still-live",
    "stop-result-unproven",
    "launch-changed",
)


def _count_token(text, token):
    return text.count(f"`{token}`")


class TestSC6ReasonCodePlacementConfinedToI2b(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.whole = _read_implement_phase()
        cls.i2b = _i2b_section(cls.whole)

    def test_each_code_count_matches_between_whole_doc_and_i2b(self):
        for code in ALL_SC6_REASON_CODES:
            with self.subTest(code=code):
                self.assertEqual(
                    _count_token(self.whole, code), _count_token(self.i2b, code)
                )

    def test_negative_proof_code_placed_outside_i2b_is_flagged(self):
        # Forge a copy where one SC6 code additionally appears just after
        # the I.2.b/I.2.c boundary (i.e. outside I.2.b, inside I.2.c).
        marker = I2C_HEADING
        idx = self.whole.index(marker) + len(marker)
        forged = (
            self.whole[:idx]
            + " `same-session`"
            + self.whole[idx:]
        )
        forged_i2b = _i2b_section(forged)
        mismatches = [
            code
            for code in ALL_SC6_REASON_CODES
            if _count_token(forged, code) != _count_token(forged_i2b, code)
        ]
        self.assertIn("same-session", mismatches)

    def test_code_absent_from_whole_document_counts_as_passing(self):
        # journal-not-launched is defined in SC6 but currently unused
        # anywhere in implement-phase.md: count 0 in both scopes passes.
        self.assertEqual(_count_token(self.whole, "journal-not-launched"), 0)
        self.assertEqual(_count_token(self.i2b, "journal-not-launched"), 0)


# --- orphan-recovery-plan/task0002: the plan-mode sentences ----------------


class TestPlanModeSentencesPresent(unittest.TestCase):
    """orphan-recovery-plan/task0002 AC-1, AC-3 (FR8): I.2.b step 1 states the
    plan-mode invocation, the unresolved-RECOVER_SCRIPT rule and the
    mixed-outcome rule; none of them is in the pre-change region."""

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

    def test_new_sentences_absent_from_the_pre_change_region(self):
        region = _normalized_region_sample()
        for phrase in NEW_SENTENCES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, region)


# --- AC-7: module imports only the standard library -----------------------


class TestModuleImportsStdlibOnly(unittest.TestCase):
    def test_module_uses_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        allowed = {"ast", "re", "unittest", "pathlib"}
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
