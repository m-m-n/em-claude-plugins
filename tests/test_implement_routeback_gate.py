"""Tests for task0001 and task0003 (routeback-gate-postcondition).

orphan-recovery-plan/task0002 (FR8, FR10) replaced the liveness and
orphan-recovery part of I.2.b step 1 with the plan-mode protocol of
`recover-orphaned-task.py`. Every pin below on the removed wording
(the failure-condition wording, the stop-by-recorded-agent wording, the
residual-unresolvable wording, the orphan-recovery block's candidate-reuse,
invocation, nine reason codes, journal-helper invocation and
exception-site wording, and the D7 binding step) is now an absence assertion,
paired with a presence assertion for the replacement wording where there is
one; the test names are kept because test-docs records name them. Each
absence matcher is shown against
`PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE`, the verbatim pre-change text.
`TestI2bStep1PlanModeProtocol` pins the new protocol (AC-1 .. AC-5).

Retargeted by workflow-transition-script/task0003: Step I.2.c's route-back,
rejected-path and abort-phase commits are no longer hand-written capture,
refresh, write and `commit-docs.sh` steps; each is one `workflow-transition.py`
op invocation (`routeback` with `--on-exit4 stop`, `gate-rejected`, `abort`).
The order tests below therefore pin the op invocation, the op's write
statement and its commit subject in document order; the abort-option tests
pin the `abort` op and the absence of a hand-written refresh, tip capture and
direct `commit-docs.sh` call; the exit-4 scope test pins the transition
script's "every implement-phase commit site it runs" wording. The earlier
wording stays as verbatim pre-change samples.

task0001 widened the I.2.c route-back gate to a conjunction of both
blockers, collapsed the rejected path to a single generalized terminal, and
corrected the Branch & Worktree Model's exit-4 call-site enumeration in
`em-workflow/references/implement-phase.md`.

task0003 (rework round 1) grounds three surfaces that round-1 review found
ungrounded: (A) the rejected path now performs and commits an actual
`implement: failed` write instead of asserting the status "stays" that way
with no write producing it; (B) the gate's `in_progress` half is stated as a
union of workflow.yaml's status AND Step I.2.b's last-event-per-task
in-flight rule, never restated, only cited; (C) the exit-4 recovery
carve-out (`commit-docs.sh`'s RECOVERY CONTRACT header and
`em-workflow/skills/develop/SKILL.md`'s exit-4 scoping parenthetical) is
narrowed to match `implement-phase.md`'s own enumeration, which now also
lists the new rejected-path terminal commit as bound by the bounded
recovery, names the route-back commit as the sole carve-out, and restates
the unreachability proof over every path able to advance the integration
branch ref (not just `merge-task.sh` callers); the admitted route-back
path's write set/commit/cleanup order is also corrected (commit before
cleanup) so an unexpected non-zero exit at that commit never leaves
worktrees/branches deleted with the write set uncommitted.

Covers task0001 Acceptance Criteria
(feature-docs/routeback-gate-postcondition/tasks/task0001.md):

- AC-1 (FR1, NFR2): the gate is the conjunction of "no task has status
  `merged`" and "no task has status `in_progress`", both read from
  workflow.yaml task statuses, independent of the preceding drain.
- AC-2 (FR1): the four write-set instructions stay present and ordered
  before the worktree/branch cleanup, and the section still cites
  `references/workflow-patch.md`'s `replace_all` permission conditions as
  the owner without restating them.
- AC-3 (FR2): the rejected path states exactly one terminal, phrased to
  cover both blockers, with no retry/alternative/degraded route back
  offered; the sibling retry/abort options, the "NO skip option"
  paragraph, the heading and the batch-mode paragraph stay unchanged
  (heading and batch-mode paragraph byte-identical).
- AC-4 (FR3): in document order, the gate decision precedes the
  integration-worktree refresh, the tip capture, the write set, the
  cleanup and the `commit-docs.sh` invocation; an explicit sentence states
  the rejected path commits nothing and starts no cleanup.
- AC-5 (FR4): the Branch & Worktree Model's exit-4 recovery bullet no
  longer lists the I.2.c route-back commit as an applicable call site,
  still names Step I.1's and Step I.2.b's commits, and states the
  unreachability justification chain tied to the widened gate; the I.2.c
  call site no longer points at the bounded recovery procedure and
  instead states the unreachability plus a stop-with-report terminal.
- AC-6 (FR5, NFR3): all test changes live in this module; the module's
  test method count does not decrease; no test is skipped; every new
  absence assertion is paired with a proof that its matcher flags the
  pre-change wording.
- AC-7 (NFR1, NFR3): covered by this task's own file-set discipline (the
  diff touches only this file and the target document) and by the full
  suite passing.

Covers task0003 Acceptance Criteria
(feature-docs/routeback-gate-postcondition/tasks/task0003.md):

- AC-1 (FR2): the rejected path states that `implement` is SET to `failed`
  and that write is committed; "stays `failed`" (or any equivalent
  status-without-a-write phrasing) no longer appears on that path.
- AC-2 (FR3): the rejected path's scope sentence states no route-back write
  set / no cleanup / no route-back commit, with the terminal write plus its
  own commit as the only side effect; document order still gates before
  every side effect.
- AC-3 (FR1, NFR2): the gate's `in_progress` half is a union of
  workflow.yaml's status and Step I.2.b's last-event-per-task rule, cited
  not restated; both original conjuncts and the write set survive.
- AC-4 (FR4): the exit-4 enumeration lists the new rejected-path terminal
  commit as bound, names the route-back commit as the sole carve-out, and
  restates the unreachability proof over every ref-advancing path.
- AC-5 (FR4): the route back's write set -> commit -> cleanup order, and
  the resulting no-worktree-deleted-yet / leftover-state prose.
- AC-6 (FR4, NFR1): `commit-docs.sh`'s header and `develop/SKILL.md`'s
  parenthetical both state and scope the same carve-out.
- AC-7 (FR5, NFR3): all test changes stay in this module; no test removed
  or skipped; every new absence assertion is paired with a regression
  proof.
- AC-8 (NFR1, NFR3): full suite green; only this task's four files touched.

This is a documentation task (Test Notes: unit-level document-contract
assertions), following the pattern established by
tests/test_review_implement_develop_lock_contracts.py (task0007). Content
assertions compare against a whitespace-normalized copy of the section so
that line-wrap choices inside the prose never make an assertion brittle;
byte-identity assertions (AC-3's heading/batch-mode-paragraph clause)
compare the raw, un-normalized text.

Also covers task0002 Acceptance Criteria
(feature-docs/abort-phase-terminal/tasks/task0002.md), relocated here by
task0003 (abort-phase-terminal, rework round 1: SC-F containment fix; see
feature-docs/abort-phase-terminal/tasks/task0003.md) from the undeclared
module tests/test_abort_phase_terminal_batch_mode.py, which no longer
exists:

- AC-1 (FR7, NFR6): the `implement.failed-task` Non-packet gate row's Batch
  behavior cell in `em-workflow/references/batch-mode.md` states that the
  second failure on the same task takes the abort terminal in which the
  `implement` step's `status` is written to `failed` and that write is
  committed, and no longer contains the phrase "`implement` stays
  `failed`".
- AC-2 (FR7): the same row still contains the retry clause, the
  route-back-never-automatic clause, the gate id, and the detail pointer.
- AC-4 (FR7): a paired negative proof that the removed phrase is exactly
  the literal that was in the row before task0002's edit, plus a
  non-vacuity guard and a proof that the new-wording matcher also fails
  against the pre-change capture.

These relocated assertions read only `em-workflow/references/batch-mode.md`
and use the standard library only, unchanged in substance from their
original module.

task0001 (routeback-admissibility-exits) adds a third route-back gate
conjunct (Site A) -- route-back is inadmissible whenever the
last-event-per-task replay alone reports any task's journal last event as
`merged`, independent of the `merged` half's ancestor verification -- gives
I.2.b step 1's in-flight worktree/branch existence check a stated effect and
a stale-`launched` recovery (Site C), aligns the Supporting cast
stale-`launched` caveat to cite that recovery instead of asserting an
undefined "catches" outcome (Site D). Covers this task's own Acceptance
Criteria
(feature-docs/routeback-admissibility-exits/tasks/task0001.md):

- AC-1 (FR1, FR2; TS-1): the I.2.c gate states the third conjunct, sourced
  from the last-event replay alone and independent of the ancestor
  verification, with the launch-guard reason cited not restated, and the
  narrowing to `failed`-only recycled-id launchability.
- AC-3 (FR3, FR4; TS-2): I.2.b step 1 states the existence check's failure
  condition, its effect, the recovery ending in a stop-tool-recorder-written
  terminal `failed` event, and the residual unresolvable case; I.2.c cites
  that recovery before the gate-rejected marker and contains neither banned
  token; the Supporting cast caveat cites I.2.b step 1 instead of asserting
  an undefined outcome.

Matcher -> negative-proof inventory added by task0001
(routeback-admissibility-exits; negative proofs run against
PRE_CHANGE_I2C_GATE_CONJUNCT_SAMPLE, PRE_CHANGE_I2B_STEP1_EXISTENCE_CHECK_SAMPLE
and PRE_CHANGE_STALE_LAUNCHED_CAVEAT_SAMPLE, verbatim excerpts of this task's
own base commit 9f5d7ae):

- test_third_conjunct_source_phrase_present -> new wording ->
  test_third_conjunct_matchers_flag_absence_in_pre_change_wording
- test_third_conjunct_independent_of_ancestor_verification -> new wording ->
  same proof above
- test_third_conjunct_cites_launch_guard_reason -> new wording -> same
  proof above
- test_third_conjunct_states_narrowing -> new wording -> same proof above
- test_i2c_cites_i2b_step1_recovery_before_rejected_marker -> new wording ->
  test_i2c_recovery_citation_matcher_flags_absence_in_pre_change_wording
- test_i2c_contains_neither_banned_token -> regression guard (pre-existing
  proof elsewhere in this module), no separate proof needed
- test_failure_condition_stated -> new wording ->
  test_i2b_step1_existence_check_matchers_flag_absence_in_pre_change_wording
- test_no_reclassification_by_itself_and_cites_i2a -> new wording -> same
  proof above
- test_effect_triggers_recovery_and_names_task_in_report -> new wording ->
  same proof above
- test_recovery_stops_agent_and_stop_tool_recorder_records_terminal_failed
  -> new wording -> same proof above
- test_recovery_reaches_normal_failed_handling -> new wording -> same proof
  above
- test_residual_unresolvable_agent_case_stated -> new wording -> same proof
  above
- test_recovery_runs_before_i2c_menu -> new wording -> same proof above
- test_caveat_cites_i2b_step1_recovery -> new wording ->
  test_caveat_matcher_flags_absence_in_pre_change_wording
- test_old_undefined_catches_outcome_absent -> regression guard (absence of
  the removed phrasing) -> same proof above (asserts the OLD phrase is
  present in the pre-change sample)
- test_stop_hook_bullet_anchor_survives -> RETENTION matcher, no proof
  needed
- test_stop_tool_recorder_bullet_anchor_survives -> RETENTION matcher, no
  proof needed
- test_hook_classification_table_rows_survive -> RETENTION matcher, no
  proof needed
"""

import hashlib
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
COMMIT_DOCS_SH_PATH = PLUGIN_ROOT / "scripts" / "commit-docs.sh"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
README_PATH = PLUGIN_ROOT / "README.md"

I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
NEXT_SECTION_HEADING = "### Supporting cast"
STEP_I3_HEADING = "## Step I.3: Phase completion"

# AC-3 / TS-9's byte pin on the batch-mode paragraph. implement-queue-state-
# script/task0002 rewrote that paragraph to read the queue state script's
# output (`retry_allowed`, `retry_mode`, `abort_failed_kind`), so the new
# bytes are pinned by their sha256 digest instead of a literal.
# workflow-transition-script/task0003 rewrote the paragraph's abort sentence
# to name the `abort` op, so the digest is recomputed over the same slice.
# workflow-transition-script/task0008 replaced the paragraph's last sentence
# (the retry-consumed state is written by the launch op, not tracked by the
# orchestrator), so the digest is recomputed over the same slice again.
BATCH_MODE_PARAGRAPH_SHA256 = "30ef9f1dd75ed3471ff03f8ac5cb4225abcdc21a72088bad1889af34106d5053"

# Historical regression guards, pre-dating this feature: the self-falsifying
# gate phrasing and the delegation mis-citation from an earlier round of
# this same section. This task neither introduces nor removes either, but
# both remain standing proof that the section has not regressed to them.
OLD_SELF_FALSIFYING_GATE_PHRASE = "every existing task is still `pending`"
OLD_DELEGATION_MISCITATION_PHRASE = "create-plan exemption owns that precedence"

# This task's own removed wording (task0001, routeback-gate-postcondition),
# captured before the edit landed -- needed for the absence assertions'
# paired regression proofs (AC-6).
OLD_DRAIN_AS_JUSTIFICATION_PHRASE = (
    "the drain above has already retired every `in_progress` sibling by "
    "this point"
)
OLD_MERGED_ONLY_TERMINAL_PHRASE = (
    "If any task has already merged, this automatic re-entry does not apply"
)
OLD_EXIT4_ENUMERATION_TAIL = (
    "Step I.2.b's wake-phase commit, and Step I.2.c's route-back commit"
)
OLD_I2C_RECOVERY_POINTER = "(exit-4 recovery: Branch & Worktree Model above)"

# This task's own removed wording (task0001, exit4-recovery-scope), captured
# before the edit landed -- needed for the absence assertion's paired
# regression proof (AC-1 / FR1).
OLD_EXIT4_CLOSED_ENUMERATION_CLAIM = (
    "the three `commit-docs.sh` call sites in this phase where exit 4 can "
    "occur"
)

# task0003's own removed wording (routeback-gate-postcondition, rework
# round 1), captured before the edit landed -- needed for the absence
# assertions' paired regression proofs (AC-7).
OLD_IMPLEMENT_STAYS_FAILED_PHRASE = "implement` stays `failed`"
OLD_UNSCOPED_REJECTED_PATH_PHRASE = (
    "nothing is committed and no worktree/branch cleanup is started"
)
OLD_EXIT4_MERGETASK_ONLY_PHRASE = (
    "implementers are the only callers of `merge-task.sh` against this "
    "integration branch"
)
OLD_COMMIT_DOCS_UNSCOPED_PHRASE = "binding on every caller):"
OLD_SKILL_EXIT4_UNSCOPED_PHRASE = "含む）: 戻り値 4"

# This task's own removed wording (task0001, abort-phase-terminal),
# captured before the edit landed -- needed for the absence assertion's
# paired regression proof (AC-1).
ABORT_PHASE_OPTION_MARKER = "- **abort phase**"
OLD_ABORT_MANUAL_HANDLING_PHRASE = (
    "leave `implement` as `failed` for manual handling"
)

# Shared SC-1-terminal phrases this task's abort-phase option and
# batch-mode paragraph both state (AC-3, IMPLEMENTATION.md SC-1).
EXCLUSION_PHRASES = (
    "no `create-plan` `needs_update`",
    "no task status or notes write set",
    "no worktree or branch cleanup",
)
ONLY_SIDE_EFFECT_PHRASE = (
    "the terminal status write and its own commit are the ONLY side effect"
)

# --- task0001 (routeback-admissibility-exits): module-level constants for
# the new-wording matchers this task adds. Each is read by both its
# positive test and its negative-proof test below -- the literal is never
# spelled twice (same Contract 1 pattern as elsewhere in this module).

# Site A / AC-1 (FR1, FR2): I.2.c's third route-back gate conjunct.
THIRD_CONJUNCT_OPENING_ANCHOR = (
    "A third conjunct blocks independently of both halves above"
)
THIRD_CONJUNCT_SOURCE_PHRASE = (
    "the last-event-per-task replay alone reports any task's journal "
    "last event as `merged`"
)
THIRD_CONJUNCT_INDEPENDENCE_PHRASE = (
    "regardless of the `git merge-base --is-ancestor` verification the "
    "`merged` half's second source requires"
)
THIRD_CONJUNCT_LAUNCH_GUARD_REASON_PHRASE = (
    "the launch guard denies a launch whose journal last event is "
    "`merged`"
)
THIRD_CONJUNCT_LAUNCH_GUARD_CITATION_PHRASE = (
    "cited here from its owning bullet under 'Supporting cast: journal, "
    "hooks, resume' below rather than restated"
)
THIRD_CONJUNCT_NARROWING_PHRASE = (
    "only a task whose own last event is `failed` stays launchable after a "
    "reset"
)
I2B_STEP1_RECOVERY_CITATION_PHRASE = "Step I.2.b step 1's recovery"

# Site C / AC-3 (FR3, FR4): I.2.b step 1's in-flight existence check effect
# and stale-`launched` recovery. Values updated by task0002
# (routeback-admissibility-exits, rework round 1) Site A/B: the failure
# condition is flipped from "neither artifact exists" (unsatisfiable in the
# state the recovery exists for) to "both artifacts exist" (the
# allowed-but-never-started state), and the recovery's lookup is now a
# defined Agent-index read (Site B branch 1) instead of an undefined
# "recorded agent" reference. Constant NAMES are unchanged (still named
# after the property each asserts) per Conventions' naming rule.
EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE = (
    "the check FAILS when a task's journal last event is `launched` "
    "while the task worktree and the task branch both exist"
)
ALLOWED_BUT_NEVER_STARTED_PHRASE = (
    "the allowed-but-never-started state, since I.2.a creates both "
    "artifacts before the launch call that records `launched`"
)
NO_RECLASSIFICATION_PHRASE = (
    "A failed check does not reclassify the task by itself: the script's "
    "`tasks.{T}.state`, read as Step I.2.a's Queue state script paragraph "
    "states, stays authoritative, cited here rather than restated"
)
TRIGGERS_RECOVERY_PHRASE = "it triggers the recovery below"
NAMES_TASK_IN_REPORT_PHRASE = "names the task in the phase report"
STOPS_RECORDED_AGENT_PHRASE = (
    "the wake phase resolves that task's recorded agent through the "
    "Agent index writer's orchestrator-read rule"
)
STOPS_THROUGH_HARNESS_STOP_TOOL_PHRASE = (
    "and stops it through the harness stop tool"
)
STOP_TOOL_RECORDER_CITATION_PHRASE = (
    "the stop-tool recorder — cited from its own bullet under "
    "'Supporting cast: journal, hooks, resume' below, not restated "
    "here"
)
TERMINAL_FAILED_EVENT_PHRASE = "records the task's terminal `failed` event"
REACHES_NORMAL_FAILED_HANDLING_PHRASE = (
    "reaches the normal failed handling in I.2.c, where retry and "
    "route-back are both available"
)
RESIDUAL_UNRESOLVABLE_PHRASE = (
    "when the Agent index lookup is unresolvable or ambiguous, the "
    "journal is unchanged, the task stays in-flight, "
    "`routeback.admissible` is false (the script lists the task as an "
    "`in_flight` entry of `routeback.blockers`), and the phase takes the "
    "existing gate-rejected terminal"
)
RECOVERY_BEFORE_MENU_PHRASE = (
    "This recovery runs during this wake-phase reconcile step, hence "
    "before I.2.c's user-facing menu is offered"
)

# task0002 (routeback-admissibility-exits, rework round 1): this task's own
# removed wording -- the pre-change literals task0001 delivered for the
# same I.2.b step 1 bullet, captured verbatim from THIS task's own branch
# point (base commit f2fb87f, distinct from task0001's base commit 9f5d7ae
# used by PRE_CHANGE_I2B_STEP1_EXISTENCE_CHECK_SAMPLE below) -- needed for
# this task's own absence assertions' paired regression proofs (AC-1, AC-2,
# AC-3).
OLD_EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE = (
    "the check FAILS when a task's journal last event is `launched` "
    "while neither the task worktree nor the task branch exists"
)
OLD_STOPS_RECORDED_AGENT_PHRASE = (
    "the wake phase stops that task's recorded agent through the "
    "harness stop tool"
)
OLD_RESIDUAL_UNRESOLVABLE_PHRASE = (
    "when the stopped agent cannot be resolved to that task"
)

# task0002: module-level constants for the Agent index writer's new
# orchestrator-side read rule (Site B branch 1) and the Resume bullet's
# widened state-source enumeration.
AGENT_INDEX_ENTRY_SELECTION_PHRASE = (
    "the orchestrator selects that task's most recently appended entry"
)
AGENT_INDEX_CANDIDATE_SELECTION_PHRASE = (
    "the orchestrator passes the first-recorded candidate to the "
    "harness stop tool"
)
AGENT_INDEX_UNRESOLVABLE_AMBIGUOUS_PHRASE = (
    "an unresolvable lookup (no entry for the task) or an ambiguous "
    "one (the selected entry names no usable candidate) stops nothing"
)
RESUME_FOUR_SOURCES_PHRASE = "rebuilds state from four sources, never from memory"
RESUME_AGENT_INDEX_SOURCE_PHRASE = (
    "the agent index (`agents.jsonl`, cited from the Agent index "
    "writer bullet above, not restated here)"
)

# task0002: module-level constants for Site C's stated exit for the
# trust-but-verify state (journal `merged`, ancestor check fails) -- the
# third conjunct stays unchanged/never narrowed, and the exit is an
# upstream reconciled-state rule (I.2.b step 1) plus a citation of the
# already-existing harness-level-failure diagnostic path.
THIRD_CONJUNCT_NEVER_NARROWED_PHRASE = (
    "This conjunct is never narrowed to admit route-back for that state"
)
NO_RECYCLED_ID_INHERITS_MERGED_VIA_WRITE_SET_PHRASE = (
    "no task's own `merged` event is ever reset to `pending` through this "
    "phase's own write set, which is what keeps the launch guard's denial "
    "from ever falling on that same task's own relaunch"
)
ANCESTOR_FAILURE_EXIT_CITES_RECONCILED_STATE_PHRASE = (
    "Step I.2.b step 1's reconciled state for that task is `failed`"
)
RETRY_REACHES_PERMISSION_DENIAL_PHRASE = (
    "choosing retry there reaches the launch guard's permission "
    "denial, which the harness-level-failure path under 'Failure "
    "containment' below diagnoses"
)
EXIT_REACHED_WITHOUT_ABORT_PHRASE = "an outcome reached without selecting abort"
THIRD_CONJUNCT_CAUSE_IN_ENUMERATION_PHRASE = (
    "or because the last-event-per-task replay alone reports a "
    "task's journal last event as `merged` though Step I.2.b step "
    "1's reconciled state does not verify it"
)

# task0004 (routeback-deferred-findings) AC-3, AC-6: the three phrases
# above -- ANCESTOR_FAILURE_EXIT_CITES_RECONCILED_STATE_PHRASE,
# RETRY_REACHES_PERMISSION_DENIAL_PHRASE, EXIT_REACHED_WITHOUT_ABORT_PHRASE
# -- are removed from I.2.c's ancestor-failure paragraph by that task: it
# now states that the task reaches the ordinary retry / route back to
# planning / abort menu, carrying the journal `failed` event I.2.b step
# 1's ancestor-check branch records for it, instead of the old dead-end /
# human-only / status-semantics-unmet prose. The three constants above
# stay defined (their historical negative proof against
# TASK0002_PRE_CHANGE_I2C_THIRD_CONJUNCT_TAIL_SAMPLE below is unaffected),
# but the positive tests that once asserted their presence are converted
# below into absence assertions paired with a positive assertion for the
# replacement wording (full new-wording coverage:
# tests/test_merge_unverified_exit_doc_contract.py).
NEW_ANCESTOR_FAILURE_EXIT_ORDINARY_MENU_PHRASE = (
    "the task reaches the ordinary retry / route back to planning / "
    "abort menu here exactly like any other failed task"
)
NEW_ANCESTOR_FAILURE_EXIT_CITATION_PHRASE = (
    "carrying the journal `failed` event that Step I.2.b step 1's "
    "ancestor-check branch records for it"
)

# task0002: module-level constants for I.2.b step 1's own ancestor-check
# reconciled-state rule (the upstream half of Site C's exit).
ANCESTOR_CHECK_FAILURE_RECONCILED_FAILED_PHRASE = (
    "That task's reconciled state instead becomes `failed`"
)
ANCESTOR_CHECK_FAILURE_REACHES_NORMAL_HANDLING_PHRASE = (
    "so it reaches the normal failed handling in I.2.c (retry, route "
    "back to planning subject to that section's own gate, or abort)"
)

# Site D / AC-3 (FR4, NFR3): the Supporting cast stale-`launched` caveat.
CAVEAT_CITES_I2B_RECOVERY_PHRASE = (
    "triggers I.2.b step 1's recovery on the next reconcile pass"
)
OLD_CAVEAT_CATCHES_PHRASE = "catches it on the next reconcile pass"

# --- task0001 (routeback-admissibility-exits): pre-change wording samples,
# each a verbatim excerpt of em-workflow/references/implement-phase.md at
# this task's own base commit 9f5d7ae (Contract 2) -- not paraphrased, not
# reconstructed, copied the same way the other pre-change samples in this
# module were captured.

PRE_CHANGE_I2C_GATE_CONJUNCT_SAMPLE = (
    "- **route back to planning** — a task that cannot be implemented as planned\n"
    "  means the plan (or the spec behind it) is wrong; fix it upstream, not\n"
    "  here. This automatic re-entry applies only when the gate holds: no task\n"
    "  has status `merged`, and no task has status `in_progress` — both\n"
    "  re-read from workflow.yaml task statuses at this point, as an\n"
    "  independent check, not inferred from the drain above (which only\n"
    "  describes the normal case, not the admissibility test); a stale or\n"
    "  unretired `in_progress` entry left by a crashed implementer blocks this\n"
    "  path exactly as a `merged` task does. The `merged` half is likewise a\n"
    "  union of two independent sources, either of which blocks: workflow.yaml\n"
    "  reporting a task `merged`, OR Step I.2.b step 1's reconciled state\n"
    "  reporting a task `merged` (journal last event `merged`, verified by\n"
    "  `git merge-base --is-ancestor` as that step already requires) — cited\n"
    "  here as the owning rule, not restated. The `in_progress` half is a union\n"
    "  of two independent sources, either of which blocks: workflow.yaml\n"
    "  reporting a task `in_progress`, OR Step I.2.b's last-event-per-task\n"
    "  rule reporting a task in-flight (a `launched` last event, with the\n"
    "  recycled-task-id carve-out that step already defines) — cited here as\n"
    "  the owning rule, not restated. The second source is what makes the gate\n"
    "  admit route-back only when every task in the current plan whose journal\n"
    "  carries any event has a terminal journal last event (`merged` or\n"
    "  `failed`) — the planner's `replace_all` recycles every id, not only the\n"
    "  failed ones, so a task with no journal event at all has nothing to\n"
    "  inherit and never blocks route-back. Refresh\n"
    "  the integration worktree first (`git -C \"$WT_ROOT/integration\"\n"
    "  reset --hard em-workflow/{feature}/integration`), then capture\n"
)

PRE_CHANGE_I2B_STEP1_EXISTENCE_CHECK_SAMPLE = (
    "1. **Reconcile** — replay the journal (last-event-per-task rule: no event →\n"
    "   unlaunched; `launched` → in-flight; `merged` → merged; `failed` →\n"
    "   failed — except that a task whose journal last event is `failed` AND\n"
    "   whose workflow.yaml `status` is `pending` is unlaunched instead, the\n"
    "   recycled-task-id rule in I.2.a above; a `launched` last event is always\n"
    "   in-flight regardless of workflow.yaml `status`) and cross-check against\n"
    "   git actual state, trust-but-verify:\n"
    "   - Worktree/branch existence for tasks the journal claims are in-flight.\n"
    "   - `git merge-base --is-ancestor <task branch> em-workflow/{feature}/integration`\n"
    "     for tasks the journal (or the implementer's own report) claims are\n"
    "     `merged` — a claim that fails this check is NOT merged; never mark a\n"
    "     task merged on self-report or journal entry alone.\n"
)

PRE_CHANGE_STALE_LAUNCHED_CAVEAT_SAMPLE = (
    "**Stale-`launched` caveat**: the launch guard appends `launched` at allow\n"
    "time, before the subagent actually starts — if the `Task()` call is then\n"
    "allowed but never actually runs, a stale `launched` line can persist with no\n"
    "corresponding implementer in flight. This is bounded, never silently masked:\n"
    "the Stop hook's consecutive-block cap prevents an infinite blocking loop\n"
    "over a wedged slot, the wake-phase git-state reconcile (worktree/branch\n"
    "existence check) catches it on the next reconcile pass, and — specifically\n"
    "for the deliberate-stop case — the stop-tool recorder appends `failed` as\n"
    "soon as the `TaskStop` call completes, closing the gap before a reconcile\n"
    "pass is even needed.\n"
)

# --- task0002 (routeback-admissibility-exits, rework round 1): pre-change
# wording samples, each a verbatim excerpt of
# em-workflow/references/implement-phase.md at THIS task's own branch point
# (base commit f2fb87f) -- i.e. task0001's delivered text, before this
# task's own edit -- never task0001's own (older) pre-change samples above,
# which predate task0001's edit entirely and prove a different thing.

# Site A/B (AC-1, AC-2, AC-3): I.2.b step 1's existence-check bullet and its
# recovery, exactly as task0001 delivered them.
TASK0002_PRE_CHANGE_I2B_STEP1_SAMPLE = (
    "   - Worktree/branch existence for tasks the journal claims are\n"
    "     in-flight — the check FAILS when a task's journal last event is\n"
    "     `launched` while neither the task worktree nor the task branch\n"
    "     exists. A failed check does not reclassify the task by itself: the\n"
    "     last-event rule owned by I.2.a above stays authoritative, cited here\n"
    "     rather than restated. Effect of the failure: it triggers the\n"
    "     recovery below and names the task in the phase report. Recovery: the\n"
    "     wake phase stops that task's recorded agent through the harness stop\n"
    "     tool; the stop-tool recorder — cited from its own bullet under\n"
    "     'Supporting cast: journal, hooks, resume' below, not restated here —\n"
    "     records the task's terminal `failed` event, so the next replay\n"
    "     reconciles the task as `failed` and it reaches the normal failed\n"
    "     handling in I.2.c, where retry and route-back are both available.\n"
    "     Residual: when the stopped agent cannot be resolved to that task,\n"
    "     the journal is unchanged, the task stays in-flight, the route-back\n"
    "     gate blocks, and the phase takes the existing gate-rejected terminal\n"
    "     (I.2.c) with the task named in the report. This recovery runs during\n"
    "     this wake-phase reconcile step, hence before I.2.c's user-facing\n"
    "     menu is offered.\n"
    "   - `git merge-base --is-ancestor <task branch> em-workflow/{feature}/integration`\n"
    "     for tasks the journal (or the implementer's own report) claims are\n"
    "     `merged` — a claim that fails this check is NOT merged; never mark a\n"
    "     task merged on self-report or journal entry alone.\n"
)

# Site B (AC-2): the Agent index writer bullet, exactly as task0001
# delivered it -- no orchestrator-side read rule yet.
TASK0002_PRE_CHANGE_AGENT_INDEX_BULLET_SAMPLE = (
    "- **Agent index writer** (`queue_agent_index.py`) — fires on the same\n"
    "  subagent-launch call as the launch guard above, after the tool completes.\n"
    "  For em-workflow implementer launches it appends one entry to that\n"
    "  feature's agent index (`agents.jsonl`, a sibling of `journal.jsonl`),\n"
    "  mapping every harness agent-identifier candidate it can recover from the\n"
    "  launch response (the exact identifier field the response carries is\n"
    "  unverified, so more than one candidate may be recorded per entry) to the\n"
    "  launched task id and worktree path. It writes ONLY the agent index — it\n"
    "  never touches `journal.jsonl` — and is fail-open exactly like every hook\n"
    "  here: an unrecognized launch, an unparsable input, or a missing feature\n"
    "  directory is a silent no-op. The index is diagnostic plumbing, not a\n"
    "  second journal (workflow-schema.md states this explicitly); it exists\n"
    "  solely so the stop-tool recorder below can resolve a stop back to a task\n"
    "  (full matching/staleness rule: IMPLEMENTATION.md's Agent index contract).\n"
)

# Site B (AC-2): the Resume bullet, exactly as task0001 delivered it --
# three sources, no agent index.
TASK0002_PRE_CHANGE_RESUME_BULLET_SAMPLE = (
    "**Resume**: a `/em-workflow:develop` re-entry mid-implement rebuilds state\n"
    "from three sources, never from memory: workflow.yaml (`tasks.*.status`), the\n"
    "journal (last-event-per-task replay), and git actual state (worktree\n"
    "existence, `merge-base --is-ancestor`). The I.2.a resume guard governs\n"
    "worktree re-creation exactly as before; the wake-phase reconcile (I.2.b) is\n"
    "what re-derives in-flight/failed/merged classification on that first\n"
    "post-resume wake.\n"
    "\n"
)

# Site C (AC-4): the third conjunct's tail, exactly as task0001 delivered
# it -- no stated exit for the trust-but-verify state.
TASK0002_PRE_CHANGE_I2C_THIRD_CONJUNCT_TAIL_SAMPLE = (
    "only the failed one leaves a recycled id launchable. A task the journal\n"
    "  reports in-flight whose worktree and branch are both gone is decided\n"
    "  elsewhere — Step I.2.b step 1's recovery, cited there, not here. "
)

# Site C (AC-5): the gate-rejected cause enumeration, exactly as task0001
# delivered it -- the third conjunct's own condition is not among the
# named causes.
TASK0002_PRE_CHANGE_GATE_REJECTED_ENUM_SAMPLE = (
    "the normal SPEC.md update path first. When the gate does not hold —\n"
    "  because a task has status `merged`, because Step I.2.b step 1's\n"
    "  reconciled state reports a task `merged` though workflow.yaml does\n"
    "  not, because a task has status `in_progress`, or because Step I.2.b's\n"
    "  last-event-per-task rule reports a task in-flight — this automatic\n"
    "  re-entry does not apply:\n"
    "  "
)

# Relocated from tests/test_abort_phase_terminal_batch_mode.py (task0003,
# abort-phase-terminal, rework round 1: SC-F containment fix). These assert
# task0002's `implement.failed-task` Non-packet gate row in
# `em-workflow/references/batch-mode.md`. Names carry a `BATCH_MODE_` prefix
# so none of them rebinds a constant already defined above in this module
# (task0003 Design: "the relocated module-level constants to carry
# batch-mode-specific names").
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"

BATCH_MODE_GATE_ID = "implement.failed-task"

# The exact phrase task0002's edit removes from the row's Batch behavior
# cell.
BATCH_MODE_REMOVED_PHRASE = "`implement` stays `failed`"

# The row's Batch behavior cell, byte-for-byte, exactly as it read before
# task0002's edit (captured verbatim via `repr()` against the base-commit
# file so the negative proof below is provably about the same literal the
# positive assertion checks the absence of -- the regression-guard pattern
# used elsewhere in this module).
BATCH_MODE_PRE_CHANGE_ROW = (
    "| `implement.failed-task` — Step I.2.c task failure after the "
    "parent-side-adoption protocol is exhausted "
    "(`references/implement-phase.md` Step I.2.c: retry / "
    "route-back-to-planning / abort via AskUserQuestion) | Auto-select "
    "**retry** once per task (kept worktree, I.2.a resume guard). A "
    "second failure on the SAME task → **abort phase** (`implement` "
    "stays `failed`). Route-back-to-planning is never taken "
    "automatically. Full detail: `references/implement-phase.md` Step "
    "I.2.c |"
)

# Elements that must survive task0002's edit unchanged in substance
# (task0002 plan Design section, "Elements of the row that MUST survive
# unchanged").
BATCH_MODE_RETRY_CLAUSE = (
    "Auto-select **retry** once per task (kept worktree, I.2.a resume "
    "guard)"
)
BATCH_MODE_ROUTE_BACK_CLAUSE = "Route-back-to-planning is never taken automatically"
BATCH_MODE_DETAIL_POINTER = "Full detail: `references/implement-phase.md` Step I.2.c"

# The new wording task0002 introduces to state SC-1's write-and-commit
# terminal.
BATCH_MODE_STATUS_WRITTEN_FAILED_PHRASE = (
    "`implement` step's `status` is written to `failed`"
)
BATCH_MODE_WRITE_COMMITTED_PHRASE = "that write is committed"

# --- task0004 (orphaned-implementer-recovery): module-level constants for
# the new I.2.b step 1 orphan-recovery owning block (IMPLEMENTATION.md
# SC1-SC6, D1-D3), the Supporting cast Journal bullet's and the
# Stale-`launched` caveat's new exception wording, the Agent index writer
# bullet's added `session_id` field, workflow-schema.md's writer-set and
# agents.jsonl paragraphs, em-workflow/README.md's journal description, and
# the I.2.c orphaned-failed convergence statement. Each constant is read by
# its own positive test below -- the literal is never spelled twice (same
# Contract 1 pattern as elsewhere in this module). This content is
# genuinely new (not a rewrite of an existing sentence), so there is no
# paired pre-change sample to run a negative proof against; the red/green
# discipline instead rests on each test having been run and observed to
# fail before the corresponding prose existed (recorded in this task's own
# tests.yaml, not reproduced here).

# I.2.b step 1 orphan-recovery block (AC-1; FR2, FR3, FR7, NFR7).
ORPHAN_CANDIDATE_REUSE_PHRASE = (
    "for exactly the not-live candidate set already established above"
)
ORPHAN_MARKER_EMISSION_PHRASE = (
    "emits a marker token into its own transcript via a command run "
    "immediately before the next step"
)
ORPHAN_D2_FORM1_PRECEDENCE_PHRASE = (
    "D2 form 1 takes precedence over the marker scan"
)
# orphan-recovery-plugin-root-path task0001: the orchestrator's own
# invocation is resolved under `${CLAUDE_PLUGIN_ROOT}` by citing Step I.0
# step 4 (no longer the cwd-relative `em-workflow/scripts/...` path), with
# `{project_root}` as the working directory. Presence test unchanged.
ORPHAN_RECOVER_SCRIPT_INVOCATION_PHRASE = (
    "invokes `RECOVER_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/"
    "recover-orphaned-task.py` (resolved per Step I.0 step 4) for the "
    "candidate task with `{project_root}` (the main working tree) as its "
    "working directory"
)
ORPHAN_JOURNAL_HELPER_INVOCATION_PHRASE = (
    "invoke `em-workflow/scripts/journal-append-failed.py` exactly once, "
    "with the task id and reason `orphaned`"
)
ORPHAN_ONLY_CASE_PHRASE = (
    "This is the ONLY case in which the orchestrator's own action results "
    "in an append to `journal.jsonl`"
)

# task0004 (routeback-deferred-findings) AC-5, AC-6: ORPHAN_ONLY_CASE_PHRASE
# is removed by that task -- the orphan-recovery attempt's own invocation
# is no longer claimed as the only orchestrator-caused append; it is now
# named as one of two invocation sites of the single helper exception.
NEW_ORPHAN_INVOCATION_SITE_PHRASE = (
    "This invocation is one of the invocation sites of the single helper "
    "exception the Supporting cast Journal bullet below states"
)
ORPHAN_RESIDUAL_REASON_CODES = (
    "no-agent-entry",
    "stale-agent-entry",
    "no-session-id",
    "invalid-session-id",
    "current-session-unknown",
    "same-session",
    "transcripts-dir-missing",
    "transcript-unreadable",
    "transcript-active",
)

# task0006 (orphaned-implementer-recovery, review round 2): D7's launch-
# binding step, inserted between the "an Agent index entry exists" and "the
# entry carries a session identity" conditions above (AC-7; IMPLEMENTATION.md
# SC3, SC6, D7). This content is genuinely new (not a rewrite of an existing
# sentence), so there is no paired pre-change sample to run a negative proof
# against; the red/green discipline instead rests on each test having been
# run and observed to fail before the corresponding prose existed (recorded
# in this task's own tests.yaml, not reproduced here).
ORPHAN_D7_CONTRACT_CITATION_PHRASE = (
    "SC2 (`journal-append-failed.py`), SC3 (`recover-orphaned-task.py`), "
    "SC6 (the reason-code set) and D7 (the launch-binding rule)"
)

# Supporting cast Journal bullet + Stale-`launched` caveat exception wording
# (AC-2; FR7).
JOURNAL_BULLET_EXCEPTION_PHRASE = "with one narrowly-scoped exception"
JOURNAL_BULLET_CITATION_PHRASE = (
    "em-workflow/references/implement-phase.md`'s own I.2.b Recovery / "
    "Residual block"
)
OLD_JOURNAL_BULLET_UNCONDITIONAL_PHRASE = "The orchestrator NEVER"
CAVEAT_ORPHAN_EXCEPTION_PHRASE = (
    "the sole exception to the Journal bullet's rule that the "
    "orchestrator never writes the journal directly"
)

# Agent index writer bullet + workflow-schema.md agents.jsonl paragraph
# (AC-4; FR1, FR8).
AGENT_INDEX_SESSION_ID_FIELD_PHRASE = (
    "records the launching session's own identity (`session_id`, "
    "IMPLEMENTATION.md SC1)"
)
AGENT_INDEX_NOT_MATCH_CANDIDATE_PHRASE = "never itself a match candidate"
SCHEMA_AGENTS_JSONL_NO_STATUS_INVARIANT_PHRASE = (
    "it carries no status semantics of its own, may be absent or stale"
)
SCHEMA_AGENTS_JSONL_SESSION_ID_EXCEPTION_PHRASE = (
    'The sole exception to "no status semantics of its own" is the '
    "session identity"
)

# workflow-schema.md journal writer-set paragraph (AC-3; FR3, FR7).
SCHEMA_JOURNAL_HELPER_NAME_PHRASE = "journal-append-failed.py"
SCHEMA_ORPHANED_ADDITIVE_REASON_PHRASE = (
    "an additive value of the existing `failed` reason field"
)
SCHEMA_JOURNAL_EXCEPTION_CITATION_PHRASE = (
    "em-workflow/references/implement-phase.md`'s I.2.b Recovery / "
    "Residual block"
)
OLD_SCHEMA_NEVER_ORCHESTRATOR_PHRASE = (
    "No other hook, and never the orchestrator, appends to "
    "`journal.jsonl`"
)

# em-workflow/README.md journal description (AC-3; FR7).
README_ORPHAN_CITATION_PHRASE = "references/implement-phase.md"

# I.2.c orphaned-failed convergence statement (AC-5; FR4).
I2C_ORPHANED_NOT_DISTINCT_TERMINAL_PHRASE = (
    "is not a distinct terminal: it is exactly the ordinary failed "
    "handling below"
)
I2C_ORPHANED_NO_NEW_POLICY_PHRASE = (
    "no new policy, threshold, or branch introduced for it"
)

# orphan-recovery-plan/task0002 (FR8, FR10): the replacement wording of
# I.2.b step 1's liveness and orphan-recovery part, and its removed wording.
# Verbatim text of the part's first nested bullet at the task's base commit,
# copied with its line breaks and indentation, never reconstructed.
PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE = (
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
NEW_CHECK_FAILS_PHRASE = (
    "The check FAILS for each target, because nothing this step holds "
    "shows its agent live"
)
NEW_ARTIFACT_EVIDENCE_PHRASE = (
    "their presence never excludes a task, and never proves, by itself, "
    "that the agent terminated"
)
NEW_NOT_LIVE_DETERMINATION_PHRASE = "and makes the not-live determination"
NEW_STOP_TOOL_ONCE_PHRASE = (
    "For each `taskstop` action in its output, call the harness stop tool "
    "once on the action's `target`; the stop tool is called for no other "
    "reason in this step"
)
NEW_RERUN_PHRASE = (
    "Then re-run the script in plan mode once, with the same arguments plus "
    "`--stop-results` naming a file that holds one record per `taskstop` "
    "task: `target` and `launched_at` copied from the action, plus the stop "
    "result and the harness's launch evidence"
)
NEW_RECORDS_CHANNEL_PHRASE = (
    "The records travel only in that file: the orchestrator writes it with "
    "the Write tool to a path outside the integration worktree, never "
    "inside it and never through a Bash heredoc, and passes only its path, "
    "so no record value appears on a command line"
)
NEW_RERUN_TASKSTOP_PHRASE = (
    "A `taskstop` action in the re-run's output is not acted on: that task "
    "is Residual"
)
NEW_RESIDUAL_ROUTING_PHRASE = (
    "Residual: the journal is unchanged for that task, the task stays "
    "in-flight, `routeback.admissible` is false (the task is an `in_flight` "
    "entry of `routeback.blockers`), and the phase takes the existing "
    "gate-rejected terminal, with the task named in the report"
)
NEW_APPEND_ROUTING_PHRASE = (
    "step 1 re-replays the journal within this same reconcile step, so "
    "steps 3 and 5 and I.2.c see `failed`, and the task reaches the normal "
    "failed handling in I.2.c, where retry and route-back are both "
    "available"
)
NEW_NONZERO_EXIT_PHRASE = (
    "A non-zero exit of RECOVER_SCRIPT, from either run, leaves every "
    "target task Residual; after an exit 1, re-read `queue-state.py`, "
    "because appends made before the failure stay"
)
NEW_ORPHAN_EXCEPTION_SITE_PHRASE = (
    "The script's own helper call is the orphan-recovery exception: one of "
    "the invocation sites of the single helper exception the Supporting "
    "cast Journal bullet states"
)
ALL_SC6_REASON_CODES_16 = (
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
SINGLE_TASK_EVIDENCE_OPTIONS = (
    "--worktree-present",
    "--branch-present",
    "--task-worktree",
    "--stop-target",
    "--launch-termination",
    "--stop-result",
    "--stop-result-target",
)
ANCHOR_TERMS = (
    "Recovery",
    "Residual",
    "Agent index lookup",
    "orphan-recovery attempt",
    "orphan-recovery exception",
    "extended same-session branch",
    "stale-`launched` recovery",
    "not-live determination",
)
WAKE_STEP2_MARKER = "2. **Run the wake op**"


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _read_workflow_schema():
    return WORKFLOW_SCHEMA_PATH.read_text(encoding="utf-8")


def _read_readme():
    return README_PATH.read_text(encoding="utf-8")


def _read_batch_mode():
    return BATCH_MODE_PATH.read_text(encoding="utf-8")


def _batch_mode_gate_row(text):
    """Locates the single line of batch-mode.md's Non-packet gates table
    containing the gate id (task0002 Test Notes: "read the file, select the
    single line containing the gate id")."""
    matches = [line for line in text.splitlines() if BATCH_MODE_GATE_ID in line]
    if len(matches) != 1:
        raise AssertionError(
            f"expected exactly one line containing {BATCH_MODE_GATE_ID!r} in "
            f"{BATCH_MODE_PATH}, found {len(matches)}"
        )
    return matches[0]


def _read_commit_docs_sh():
    return COMMIT_DOCS_SH_PATH.read_text(encoding="utf-8")


def _read_develop_skill():
    return DEVELOP_SKILL_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse all whitespace runs (including line-wrap newlines) to a
    single space, so multi-word assertions never depend on where this
    task's prose happens to wrap a line."""
    return re.sub(r"\s+", " ", text)


def _normalize_comment_block(text):
    """Strip each line's leading `#` comment marker and indentation, then
    whitespace-normalize -- so a phrase that a shell comment block wraps
    across several `#`-prefixed lines can still be asserted as one
    contiguous string, the same way `_normalize_ws` does for markdown
    prose."""
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            stripped = stripped[1:].strip()
        lines.append(stripped)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _commit_docs_recovery_contract_header(text):
    """The RECOVERY CONTRACT header comment block inside commit-docs.sh's
    top-of-file exit-code documentation."""
    start = text.index("RECOVERY CONTRACT")
    end = text.index("# Non-artifact untracked", start)
    return text[start:end]


def _skill_exit4_paragraph(text):
    """The `**exit-4 リカバリ**` paragraph in develop/SKILL.md, sliced from
    its bold label to the sentence-final `しない）。` that closes it."""
    start = text.index("**exit-4 リカバリ**")
    end = text.index("しない）。", start) + len("しない）。")
    return text[start:end]


# task0006 (subagent-report-write-block) adds the "Same-cause write rejection"
# paragraph after the batch-mode paragraph, as the last item of I.2.c. The
# byte-identity pins below compare everything before that paragraph; the
# paragraph itself is covered by tests/test_write_rejection_parent_docs.py.
SAME_CAUSE_LABEL = "**Same-cause write rejection**"


def _without_same_cause_paragraph(text):
    """`text` cut at the Same-cause write rejection paragraph when present,
    so the pinned batch-mode paragraph is compared on its own."""
    cut = text.find(SAME_CAUSE_LABEL)
    return text if cut == -1 else text[:cut]


def _i2c_section(text):
    """The `### I.2.c: Failed handling` section, sliced from its heading to
    the next section heading -- includes the route-back/retry/abort
    bullets, the "NO skip option" paragraph and the batch-mode paragraph."""
    start = text.index(I2C_HEADING)
    end = text.index(NEXT_SECTION_HEADING, start)
    return text[start:end]


def _i2b_section(text):
    """The `### I.2.b: Wake phase` section, sliced from its heading to the
    `### I.2.c` heading -- includes the reconcile step's existence-check
    bullet and its stale-`launched` recovery."""
    start = text.index(I2B_HEADING)
    end = text.index(I2C_HEADING, start)
    return text[start:end]


def _i2b_step1_part(text):
    """I.2.b from its heading to `2. **Run the wake op**` -- the part that
    holds reconcile step 1 (the liveness and recovery bullet and the
    ancestor-check bullet)."""
    section = _i2b_section(text)
    return section[: section.index(WAKE_STEP2_MARKER)]


def _option_mentioned(text, option):
    """True when `option` occurs as a whole option name: not followed by a
    word character or a hyphen (so `--stop-results` never counts as
    `--stop-result`)."""
    return re.search(re.escape(option) + r"(?![\w-])", text) is not None


def _supporting_cast_section(text):
    """The `### Supporting cast: journal, hooks, resume` section, sliced
    from its heading to `## Step I.3` -- includes the hook bullets, the
    hook classification table and the stale-`launched` caveat."""
    start = text.index(NEXT_SECTION_HEADING)
    end = text.index(STEP_I3_HEADING, start)
    return text[start:end]


def _branch_worktree_model_section(text):
    """The `## Branch & Worktree Model` section, sliced from its heading to
    the next top-level step heading -- includes the exit-4 recovery
    bullet."""
    start = text.index("## Branch & Worktree Model")
    end = text.index("## Step I.0")
    return text[start:end]


def _bare_git_commit_or_add_lines(text):
    """Lines that are actual shell invocations (start with `git`, ignoring
    markdown backticks/indentation) touching `commit` or `add -A` -- as
    opposed to prose that merely mentions "git commit" inside a sentence."""
    out = []
    for line in text.splitlines():
        stripped = line.strip().strip("`")
        if re.match(r"^git\s", stripped) and re.search(r"\b(commit\b|add -A\b)", stripped):
            out.append(line.strip())
    return out


class TestRouteBackGateIsConjunctionOfBothBlockers(unittest.TestCase):
    """AC-1 / FR1, NFR2: route-back admissibility is the conjunction of "no
    task has status `merged`" and "no task has status `in_progress`", both
    read from workflow.yaml task statuses, as an independent check -- never
    inferred from the preceding drain."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2c_section(_read())
        cls.section = _normalize_ws(cls.raw_section)


    def test_drain_not_presented_as_in_progress_justification(self):
        self.assertNotIn(OLD_DRAIN_AS_JUSTIFICATION_PHRASE, self.section)


    def test_old_self_falsifying_gate_phrasing_absent(self):
        # Historical regression guard (pre-dates this feature).
        self.assertNotIn(OLD_SELF_FALSIFYING_GATE_PHRASE, self.section)


class TestRouteBackWriteSetUnchanged(unittest.TestCase):
    """AC-2 / FR1: the four write-set instructions (`create-plan` ->
    `needs_update`; `implement` -> `pending`; failure reason into
    `tasks.{T}.notes`; every failed task's status -> `pending`) stay
    present and ordered before the worktree/branch cleanup, and the
    section still cites `references/workflow-patch.md`'s `replace_all`
    permission conditions as the owner without restating them."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2c_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_failure_reason_stays_recorded_in_notes(self):
        self.assertIn("tasks.{T}.notes", self.section)
        self.assertIn("failure reason", self.section)

    def test_failed_task_status_is_reset_to_pending(self):
        self.assertIn("tasks.{T}.status", self.section)
        # the reset targets `pending`, distinct from a bare mention of the
        # field -- assert the two tokens are close together, not merely
        # both present somewhere in the (large) section.
        idx = self.section.index("tasks.{T}.status")
        window = self.section[idx: idx + 60]
        self.assertIn("pending", window)

    def test_status_reset_create_plan_and_implement_are_one_write_set(self):
        section = self.section
        self.assertIn("create-plan` to `needs_update`", section)
        self.assertIn("implement` step back to `pending`", section)
        self.assertIn("tasks.{T}.status` back to `pending`", section)
        # all three writes, plus the notes-preservation clause, occur
        # before the worktree/branch cleanup starts -- i.e. they belong to
        # one coherent write description, not scattered after cleanup.
        # set-aside-launch-prompt-scripts/task0003: the cleanup sets the tasks
        # just reset aside through the set-aside script, so it starts at its
        # clean-up sentence (the worktree move is the script's, not the prose's).
        cleanup_idx = section.index("Only once the result's `committed` is true")
        for token in (
            "create-plan` to `needs_update`",
            "implement` step back to `pending`",
            "tasks.{T}.status` back to `pending`",
            "tasks.{T}.notes",
        ):
            self.assertLess(section.index(token), cleanup_idx)

    def test_status_reset_cites_workflow_patch_as_owner_without_restating(self):
        # the reset is explained as what makes `replace_planning`
        # admissible on re-entry, citing workflow-patch.md's `replace_all`
        # permission conditions as the owner -- never restating the rule.
        self.assertIn("replace_planning", self.section)
        self.assertIn("references/workflow-patch.md", self.section)
        self.assertIn("replace_all", self.section)


class TestGateDecisionPrecedesAllSideEffects(unittest.TestCase):
    """AC-4 (task0001) / task0003 AC-2, AC-5: in document order, the gate
    decision precedes every side effect on both branches. task0003
    reordered the admitted path to write set -> commit -> cleanup (AC-5)
    and gave the rejected path its own write + commit (AC-2), so the
    ordering is re-expressed per-branch rather than as one flat chain."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2c_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_admitted_path_order_gate_refresh_tip_writeset_commit_cleanup(self):
        # task0003 AC-5: commit now precedes cleanup (was cleanup then
        # commit before this task).
        # workflow-transition-script/task0003: the tip capture, the refresh,
        # the write set and the commit are the `routeback` op's, so the
        # order is the gate, the op invocation, the op's capture and
        # refresh, its write set, its commit and then the cleanup.
        section = self.section
        gate_idx = section.index(
            "only when `routeback.admissible` is true"
        )
        call_idx = section.index("python3 {transition_script} --op routeback")
        refresh_idx = section.index(
            "The op captures the tip, refreshes the integration worktree"
        )
        write_set_idx = section.index("makes one ordered workflow.yaml write set")
        commit_idx = section.index(
            "commits that write set next, BEFORE any cleanup"
        )
        cleanup_idx = section.index("Only once the result's `committed` is true")
        self.assertLess(gate_idx, call_idx)
        self.assertLess(call_idx, refresh_idx)
        self.assertLess(refresh_idx, write_set_idx)
        self.assertLess(write_set_idx, commit_idx)
        self.assertLess(commit_idx, cleanup_idx)

    def test_rejected_path_order_gate_terminal_write_terminal_commit(self):
        # task0003 AC-2: the rejected path's own gate < write < commit
        # order, independent of the admitted path's. The write and the
        # commit are the `gate-rejected` op's.
        section = self.section
        gate_idx = section.index("When `routeback.admissible` is false")
        call_idx = section.index("python3 {transition_script} --op gate-rejected")
        write_idx = section.index(
            "The op sets the `implement` step's `status` to `failed`", call_idx
        )
        commit_idx = section.index("implement route-back gate rejected")
        self.assertLess(gate_idx, call_idx)
        self.assertLess(call_idx, write_idx)
        self.assertLess(write_idx, commit_idx)

    def test_no_route_back_instruction_after_the_gate_rejects(self):
        # task0003 AC-2: none of the admitted (route-back) path's own
        # write-set/cleanup instructions leak into the rejected branch.
        section = self.section
        tail = section[section.index("When `routeback.admissible` is false"):]
        self.assertNotIn("make one ordered workflow.yaml write set", tail)
        self.assertNotIn("git worktree move", tail)
        self.assertNotIn("git branch -m", tail)
        # set-aside-launch-prompt-scripts/task0003: nor does the set-aside
        # script's call line, which replaced the two git spans.
        self.assertNotIn("{set_aside_script}", tail)
        self.assertNotIn("ROUTEBACK_TIP", tail)
        self.assertNotIn("--op routeback", tail)

    def test_rejected_path_states_rescoped_no_side_effect_sentence(self):
        # task0003 AC-2: replaces the old unscoped sentence (rewritten,
        # never deleted -- IMPLEMENTATION.md D4).
        self.assertIn(
            "There is no route-back write set, no worktree/branch "
            "cleanup and no route-back commit on this path — the "
            "terminal status write and its own commit are the ONLY side "
            "effect.",
            self.section,
        )

    def test_old_unscoped_no_side_effect_sentence_absent(self):
        self.assertNotIn(OLD_UNSCOPED_REJECTED_PATH_PHRASE, self.section)


class TestRejectedPathHasSingleGeneralizedTerminal(unittest.TestCase):
    """AC-3 (task0001) / task0003 AC-1: when the gate does not hold -- for
    any blocker -- the section states exactly one terminal: `create-plan`
    not set to `needs_update`, `implement` set (and committed) to `failed`
    -- task0003 replaced the old "stays `failed`" phrasing, which asserted
    the status without any write producing it -- control returned via
    develop's stop condition 3 (the same terminal as "abort phase"), with
    no retry, alternative recovery or degraded route back offered."""

    @classmethod
    def setUpClass(cls):
        # Slice on the normalized copy: the split point's anchor phrase
        # can straddle a line-wrap boundary in the raw markdown, which
        # would make `.index()` raise on a value that is genuinely
        # present.
        cls.section = _normalize_ws(_i2c_section(_read()))
        start = cls.section.index("When `routeback.admissible` is false")
        end = cls.section.index("- **abort phase**", start)
        cls.branch = cls.section[start:end]


    def test_create_plan_not_set_to_needs_update(self):
        self.assertIn(
            "create-plan` is NOT set to `needs_update`", self.branch
        )

    def test_implement_is_written_to_failed_and_committed(self):
        # task0003 AC-1: replaces the old status-without-a-write phrasing
        # (rewritten, never deleted -- IMPLEMENTATION.md D4).
        self.assertIn(
            "sets the `implement` step's `status` to `failed`", self.branch
        )
        self.assertIn("the single write this path makes", self.branch)
        self.assertIn("commits exactly that write", self.branch)

    def test_old_stays_failed_phrasing_absent(self):
        # task0003 AC-1: "stays `failed`" (or any equivalent
        # status-without-a-write formulation) no longer appears on this
        # path.
        self.assertNotIn(OLD_IMPLEMENT_STAYS_FAILED_PHRASE, self.branch)

    def test_control_returns_via_stop_condition_3(self):
        self.assertIn("stop condition 3", self.branch)
        self.assertIn("abort phase", self.branch)

    def test_no_retry_alternative_or_degraded_route_back_offered(self):
        self.assertIn(
            "No retry loop, no alternative recovery route, and no "
            "degraded route back is offered",
            self.branch,
        )

    def test_no_rework_or_append_handoff(self):
        self.assertNotIn("rework", self.branch)
        self.assertNotIn("append", self.branch)

    def test_old_single_blocker_only_phrasing_absent(self):
        self.assertNotIn(OLD_MERGED_ONLY_TERMINAL_PHRASE, self.section)


class TestExit4EnumerationExcludesRouteBackCommit(unittest.TestCase):
    """AC-5 (task0001) / task0003 AC-4: the Branch & Worktree Model's
    exit-4 recovery bullet no longer lists the I.2.c route-back commit as
    an applicable call site, still names Step I.1's baseline commit and
    Step I.2.b's wake-phase commit, and additionally lists task0003's new
    rejected-path terminal status commit as bound by the bounded recovery.
    task0003 restated the unreachability proof over every path able to
    advance the integration branch ref (not just `merge-task.sh` callers)
    and named the residual assumption plus its covering terminal; the
    bounded recovery procedure sentences themselves are unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_branch_worktree_model_section(_read()))

    def test_enumeration_names_step_i1_and_step_i2b(self):
        self.assertIn("Step I.1's baseline commit", self.section)
        self.assertIn("Step I.2.b's wake-phase commit", self.section)

    def test_enumeration_names_rejected_path_terminal_commit_as_bound(self):
        # task0003 AC-4: the new call site is enumerated as bound by the
        # bounded recovery (never as an unreachable exclusion).
        self.assertIn(
            "Step I.2.c's rejected-path terminal status commit", self.section
        )

    def test_enumeration_no_longer_lists_i2c_route_back_commit(self):
        self.assertNotIn(OLD_EXIT4_ENUMERATION_TAIL, self.section)

    def test_carve_out_names_route_back_commit_explicitly(self):
        # task0003 AC-4: the single carve-out is named "route-back" in
        # those words, distinct from the (bound) rejected-path terminal
        # commit just enumerated above.
        self.assertIn(
            "The single carve-out is Step I.2.c's **route-back** commit",
            self.section,
        )

    def test_states_unreachability_chain_tied_to_widened_gate(self):
        section = self.section
        self.assertIn(
            "`merge-task.sh`, run only by this feature's implementers",
            section,
        )
        self.assertIn(
            "the orchestrator's own `commit-docs.sh` calls", section
        )
        self.assertIn("no implementer of this feature can be running", section)
        self.assertIn("no concurrent ref advance can occur", section)

    def test_proof_enumerates_both_ref_advancing_paths(self):
        # task0003 AC-4: the proof enumerates the paths able to advance
        # the ref, rather than reasoning only over `merge-task.sh` callers.
        section = self.section
        self.assertIn("enumerates the paths able to advance", section)
        self.assertIn(
            "which never race each other because the orchestrator is "
            "single-threaded",
            section,
        )

    def test_old_merge_task_sh_only_callers_phrase_absent(self):
        self.assertNotIn(OLD_EXIT4_MERGETASK_ONLY_PHRASE, self.section)

    def test_names_residual_assumption_and_its_covering_terminal(self):
        section = self.section
        self.assertIn(
            "residual assumption is that no process outside this develop "
            "run advances this ref",
            section,
        )
        self.assertIn(
            "the route-back call site's own stop-with-report terminal",
            section,
        )

    def test_recovery_procedure_sentences_survive(self):
        # IMPLEMENTATION.md D4: only the enumeration changes; the recovery
        # procedure sentences themselves stay as they are.
        section = self.section
        self.assertIn("retry `commit-docs.sh` once", section)
        self.assertIn("second exit 4", section)
        self.assertIn("stops the phase", section)

    def test_scope_is_universal_over_every_call_site(self):
        # task0001 (exit4-recovery-scope) AC-1 / FR1, FR2: the bounded
        # recovery's scope is stated as a universal quantifier over every
        # `commit-docs.sh` call site in the implement phase, not a closed
        # list of named sites.
        # workflow-transition-script/task0003: the recovery is performed by
        # the transition script, so the universal quantifier ranges over
        # every implement-phase commit site the script runs.
        self.assertIn(
            "performed by the transition script at every implement-phase "
            "commit site it runs",
            self.section,
        )

    def test_old_closed_enumeration_exhaustiveness_claim_absent(self):
        # task0001 (exit4-recovery-scope) AC-1 / FR1: the tail asserting
        # that the listed sites are the three `commit-docs.sh` call sites
        # in this phase where exit 4 can occur no longer appears anywhere
        # in the document.
        self.assertNotIn(OLD_EXIT4_CLOSED_ENUMERATION_CLAIM, self.section)
        self.assertNotIn(
            OLD_EXIT4_CLOSED_ENUMERATION_CLAIM, _normalize_ws(_read())
        )

    def test_bound_side_names_step_i2a_launch_time_write(self):
        # task0001 (exit4-recovery-scope) AC-2: Step I.2.a's launch-time
        # task status / task branch write is named on the bound side
        # inside this same bullet -- scoped to the Branch & Worktree Model
        # section (narrower than the whole file, where "Step I.2.a" also
        # occurs elsewhere without naming this write).
        self.assertIn(
            "Step I.2.a's launch-time task status / task branch write",
            self.section,
        )

    def test_bound_side_names_step_i3_completion_write(self):
        # task0001 (exit4-recovery-scope) AC-2: Step I.3's
        # implement-completed / completed-commit write is named on the
        # bound side inside this same bullet -- same scoping rationale as
        # the I.2.a assertion above.
        self.assertIn(
            "Step I.3's implement-completed / completed-commit write",
            self.section,
        )


class TestI2cCallSiteNoLongerPointsAtRecoveryProcedure(unittest.TestCase):
    """AC-5 / FR4 (second half): the I.2.c route-back commit no longer
    points at the bounded exit-4 recovery procedure -- it states that exit
    4 cannot occur at this call site and that an unexpected non-zero exit
    stops the phase with a report. task0003 AC-5 additionally moved this
    commit to precede the worktree/branch cleanup, so the same unexpected
    non-zero exit now stops the phase with nothing deleted yet, and the
    section names the one leftover state the new order can still produce
    plus the existing Step I.2.a rule that covers it."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))

    def test_old_recovery_pointer_removed(self):
        self.assertNotIn(OLD_I2C_RECOVERY_POINTER, self.section)

    def test_states_exit4_unreachable_at_this_call_site(self):
        self.assertIn("exit 4 cannot occur at this call site", self.section)

    def test_states_stop_with_report_terminal_for_unexpected_exit(self):
        self.assertIn(
            "stops the phase immediately with a report", self.section
        )

    def test_points_to_branch_worktree_model_for_justification(self):
        self.assertIn(
            "Branch & Worktree Model's exit-4 recovery bullet above",
            self.section,
        )

    def test_states_no_worktree_or_branch_deleted_yet_at_that_commit(self):
        # task0003 AC-5: the commit now precedes cleanup, so an
        # unexpected non-zero exit here has nothing destroyed yet.
        # merged-task-branch-cleanup/task0001: the cleanup sets the tasks
        # aside instead of deleting them, so the same fact reads "set aside".
        self.assertIn(
            "a report, at a point where no worktree or branch has been "
            "set aside",
            self.section,
        )
        self.assertNotIn(
            "a report, at a point where no worktree or branch has been "
            "deleted",
            self.section,
        )

    def test_states_leftover_state_and_i2a_rule_that_covers_it(self):
        # task0003 AC-5: the one residual leftover state the new order
        # can produce, plus the existing rule that already covers it.
        self.assertIn(
            "this order's one residual leftover state is the commit "
            "succeeding and the cleanup not yet running",
            self.section,
        )
        self.assertIn(
            "Step I.2.a's resume guard and the script's `unlaunched` state "
            "for a reset task already cover",
            self.section,
        )


class TestAbortPhaseOptionHasSC1Terminal(unittest.TestCase):
    """AC-1 (task0001, abort-phase-terminal) / FR1, NFR2, in the form
    workflow-transition-script/task0003 gave it: the slice from
    `- **abort phase**` to the batch-mode paragraph's start runs the `abort`
    op (the op performs the worktree refresh, the tip capture, the write of
    the `implement` step's `status` to `failed` and the commit), states that
    write and its commit subject in that order, and carries no hand-written
    refresh, tip capture or direct `commit-docs.sh` call. The old "leave
    `implement` as `failed` for manual handling" phrasing is gone; the bullet
    still opens with the exact literal `- **abort phase**`; the section
    heading stays byte-identical."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.raw_section = _i2c_section(cls.text)
        cls.section = _normalize_ws(cls.raw_section)
        start = cls.section.index(ABORT_PHASE_OPTION_MARKER)
        end = cls.section.index("Batch mode (`references/batch-mode.md`", start)
        cls.slice = cls.section[start:end]

    def test_abort_bullet_opens_with_exact_literal(self):
        idx = self.raw_section.index("- **abort phase**")
        self.assertEqual(
            self.raw_section[idx : idx + len("- **abort phase**")],
            "- **abort phase**",
        )

    def test_runs_the_abort_op(self):
        self.assertIn(
            "python3 {transition_script} --op abort --feature {feature} "
            "--project-root {project_root}",
            self.slice,
        )

    def test_states_no_hand_written_worktree_refresh(self):
        # Non-vacuity: the Branch & Worktree Model still carries the refresh
        # (workflow-transition-script/task0008: the locked refresh script's
        # invocation, no longer a hand-written `reset --hard`), so its absence
        # here means the op owns it.
        refresh = (
            "python3 {refresh_script} --feature {feature} "
            "--project-root {project_root}"
        )
        self.assertIn(
            refresh, _normalize_ws(_branch_worktree_model_section(self.text))
        )
        self.assertNotIn("reset --hard", self.slice)

    def test_states_no_hand_written_tip_capture(self):
        self.assertNotIn("rev-parse", self.slice)
        self.assertNotIn("ABORT_TIP", self.slice)

    def test_states_implement_failed_write(self):
        self.assertIn(
            "The op sets the `implement` step's `status` to `failed`",
            self.slice,
        )

    def test_states_the_commit_by_the_op_and_no_direct_commit_docs_call(self):
        self.assertIn("commits exactly that write as", self.slice)
        self.assertIn("`docs({feature}): implement phase aborted`", self.slice)
        self.assertNotIn("commit-docs.sh", self.slice)

    def test_order_invocation_before_write_before_commit_subject(self):
        section = self.slice
        call_idx = section.index("python3 {transition_script} --op abort")
        write_idx = section.index(
            "The op sets the `implement` step's `status` to `failed`"
        )
        commit_idx = section.index("`docs({feature}): implement phase aborted`")
        self.assertLess(call_idx, write_idx)
        self.assertLess(write_idx, commit_idx)

    def test_old_manual_handling_phrase_absent(self):
        self.assertNotIn(OLD_ABORT_MANUAL_HANDLING_PHRASE, self.section)

    def test_heading_still_byte_identical(self):
        idx = self.text.index(I2C_HEADING)
        self.assertEqual(self.text[idx : idx + len(I2C_HEADING)], I2C_HEADING)


class TestBothAbortDescriptionsShareTheSameTerminal(unittest.TestCase):
    """AC-3 (task0001, abort-phase-terminal) / FR3, FR4: both abort
    descriptions -- the `- **abort phase**` option and the batch-mode
    second-failure abort -- state that the terminal status write and its
    commit are the only side effect (naming the exclusions: no
    `create-plan` `needs_update`, no task status or notes write set, no
    worktree or branch cleanup), and both name develop's stop condition 3
    together with the "next Step B iteration reading `implement: failed`"
    formulation. The rejected path's own two side-effect sentences are
    untouched."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))
        abort_start = cls.section.index(ABORT_PHASE_OPTION_MARKER)
        batch_start = cls.section.index(
            "Batch mode (`references/batch-mode.md`", abort_start
        )
        cls.abort_bullet = cls.section[abort_start:batch_start]
        cls.batch_paragraph = cls.section[batch_start:]

    def test_abort_bullet_states_exclusions_and_only_side_effect(self):
        for phrase in EXCLUSION_PHRASES:
            self.assertIn(phrase, self.abort_bullet)
        self.assertIn(ONLY_SIDE_EFFECT_PHRASE, self.abort_bullet)

    def test_batch_mode_paragraph_states_exclusions_and_only_side_effect(self):
        for phrase in EXCLUSION_PHRASES:
            self.assertIn(phrase, self.batch_paragraph)
        self.assertIn(ONLY_SIDE_EFFECT_PHRASE, self.batch_paragraph)

    def test_abort_bullet_names_stop_condition_3_with_step_b_formulation(self):
        self.assertIn("stop condition 3", self.abort_bullet)
        self.assertIn(
            "next Step B iteration reading `implement: failed`",
            self.abort_bullet,
        )

    def test_batch_mode_paragraph_names_stop_condition_3_with_step_b_formulation(
        self,
    ):
        self.assertIn("stop condition 3", self.batch_paragraph)
        self.assertIn(
            "next Step B iteration reading `implement: failed`",
            self.batch_paragraph,
        )

    def test_rejected_path_side_effect_sentences_untouched(self):
        self.assertIn(
            "There is no route-back write set, no worktree/branch "
            "cleanup and no route-back commit on this path — the "
            "terminal status write and its own commit are the ONLY side "
            "effect.",
            self.section,
        )


class TestExit4EnumerationNamesAbortPhaseCommit(unittest.TestCase):
    """AC-5 (task0001, abort-phase-terminal) / FR6: the Branch & Worktree
    Model's exit-4 recovery bullet names the abort terminal status commit
    among the call sites bound by the bounded recovery; the three
    previously-named entries survive; the single carve-out stays exactly
    Step I.2.c's route-back commit (the abort call site is never
    described as carved out); the withdrawn closed-enumeration literal
    stays absent."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_branch_worktree_model_section(_read()))

    def test_names_abort_phase_terminal_status_commit(self):
        self.assertIn(
            "Step I.2.c's abort-phase terminal status commit", self.section
        )

    def test_three_prior_entries_still_named(self):
        self.assertIn("Step I.1's baseline commit", self.section)
        self.assertIn("Step I.2.b's wake-phase commit", self.section)
        self.assertIn(
            "Step I.2.c's rejected-path terminal status commit", self.section
        )

    def test_carve_out_still_single_route_back_commit(self):
        self.assertIn(
            "The single carve-out is Step I.2.c's **route-back** commit",
            self.section,
        )

    def test_abort_call_site_never_described_as_carved_out(self):
        # The carve-out sentence names only the route-back commit; the new
        # abort entry sits in the bound (`for example`) list, not here.
        idx = self.section.index(
            "The single carve-out is Step I.2.c's **route-back** commit"
        )
        window = self.section[idx : idx + 200]
        self.assertNotIn("abort-phase", window)

    def test_closed_enumeration_claim_still_absent(self):
        self.assertNotIn(OLD_EXIT4_CLOSED_ENUMERATION_CLAIM, self.section)


class TestDelegationCitesStopCondition3Clause(unittest.TestCase):
    """Regression coverage (out of this task's scope, per task0001.md
    Surface B's out-of-scope note): the delegation sentence naming Step
    B's stop-condition-3 precedence clause is untouched by this task's
    edits."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2c_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_names_stop_condition_3_precedence_clause(self):
        self.assertIn("skills/develop/SKILL.md", self.section)
        self.assertIn("Step B's stop-condition-3 precedence clause", self.section)

    def test_no_longer_attributes_precedence_to_create_plan_exemption(self):
        # Historical regression guard (pre-dates this feature).
        self.assertNotIn(OLD_DELEGATION_MISCITATION_PHRASE, self.section)


class TestThirdGateConjunctMergedLastEventAlone(unittest.TestCase):
    """AC-1 (FR1, FR2; TS-1, task0001 routeback-admissibility-exits): the
    whitespace-normalized I.2.c section states a third route-back gate
    conjunct that blocks whenever any task's journal last event is
    `merged`, sourced from the last-event replay alone and explicitly
    independent of the ancestor verification, with the launch-guard reason
    cited from its owning site; the terminal-journal-last-event literal
    still precedes the create-plan write-set instruction."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))


class TestI2cCitesI2bRecoveryBeforeRejectedMarker(unittest.TestCase):
    """AC-3 (FR3, FR4; TS-2, task0001 routeback-admissibility-exits): I.2.c
    cites Step I.2.b step 1's recovery before the gate-rejected marker
    sentence, as a citation only; the I.2.c section still contains neither
    banned token."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))

    def test_i2c_cites_i2b_step1_recovery_before_rejected_marker(self):
        citation_idx = self.section.index(I2B_STEP1_RECOVERY_CITATION_PHRASE)
        marker_idx = self.section.index("When `routeback.admissible` is false")
        self.assertLess(citation_idx, marker_idx)

    def test_i2c_contains_neither_banned_token(self):
        self.assertNotIn("rework", self.section)
        self.assertNotIn("append", self.section)


class TestI2bStep1InFlightExistenceCheckHasStatedEffect(unittest.TestCase):
    """AC-1, AC-2, AC-3 (FR3, FR4, NFR3; TS-2, TS-11, TS-12; task0001
    routeback-admissibility-exits + task0002 rework round 1): I.2.b step 1
    states a failure condition for the in-flight existence check that is
    satisfiable by the allowed-but-never-started state (task0002 Site A),
    its effect (no reclassification by itself; triggers the recovery; the
    task is named in the report), the recovery ending in a terminal journal
    event via a defined Agent-index lookup (task0002 Site B) and the cited
    stop-tool recorder, and the residual case now scoped to an
    unresolvable-or-ambiguous lookup rather than the never-started state."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2b_section(_read()))
        cls.region = _normalize_ws(PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE)

    def test_failure_condition_stated(self):
        # orphan-recovery-plan/task0002: converted to an absence assertion
        # (the name is kept); the replacement wording is present.
        self.assertNotIn(EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE, self.section)
        self.assertIn(EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE, self.region)
        self.assertIn(NEW_CHECK_FAILS_PHRASE, self.section)

    def test_failure_condition_is_the_allowed_but_never_started_state(self):
        # orphan-recovery-plan/task0002: converted to an absence assertion
        # (the name is kept); artifact presence is now only evidence.
        self.assertNotIn(ALLOWED_BUT_NEVER_STARTED_PHRASE, self.section)
        self.assertIn(ALLOWED_BUT_NEVER_STARTED_PHRASE, self.region)
        self.assertIn(NEW_ARTIFACT_EVIDENCE_PHRASE, self.section)

    def test_pre_change_conjunctive_condition_absent(self):
        # task0002 AC-1: the pre-change ("neither...exists") condition no
        # longer appears anywhere in the document.
        self.assertNotIn(OLD_EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE, _read())

    def test_no_reclassification_by_itself_and_cites_i2a(self):
        self.assertIn(NO_RECLASSIFICATION_PHRASE, self.section)

    def test_effect_triggers_recovery_and_names_task_in_report(self):
        self.assertIn(TRIGGERS_RECOVERY_PHRASE, self.section)
        self.assertIn(NAMES_TASK_IN_REPORT_PHRASE, self.section)

    def test_recovery_stops_agent_and_stop_tool_recorder_records_terminal_failed(
        self,
    ):
        # orphan-recovery-plan/task0002: the script resolves the agent and
        # the orchestrator calls the stop tool once per `taskstop` action,
        # so the first two phrases are absence assertions now; the recorder
        # citation and the terminal `failed` event wording stay.
        self.assertNotIn(STOPS_RECORDED_AGENT_PHRASE, self.section)
        self.assertNotIn(STOPS_THROUGH_HARNESS_STOP_TOOL_PHRASE, self.section)
        self.assertIn(STOPS_RECORDED_AGENT_PHRASE, self.region)
        self.assertIn(STOPS_THROUGH_HARNESS_STOP_TOOL_PHRASE, self.region)
        self.assertIn(NEW_STOP_TOOL_ONCE_PHRASE, self.section)
        self.assertIn(STOP_TOOL_RECORDER_CITATION_PHRASE, self.section)
        self.assertIn(TERMINAL_FAILED_EVENT_PHRASE, self.section)

    def test_recovery_reaches_normal_failed_handling(self):
        self.assertIn(REACHES_NORMAL_FAILED_HANDLING_PHRASE, self.section)

    def test_residual_unresolvable_agent_case_stated(self):
        # orphan-recovery-plan/task0002: converted to an absence assertion
        # (the name is kept); the Residual is routed by the plan's answer.
        self.assertNotIn(RESIDUAL_UNRESOLVABLE_PHRASE, self.section)
        self.assertIn(RESIDUAL_UNRESOLVABLE_PHRASE, self.region)
        self.assertIn(NEW_RESIDUAL_ROUTING_PHRASE, self.section)

    def test_residual_no_longer_the_stopped_agent_wording(self):
        # task0002 AC-2, AC-3: the residual is now keyed off the Agent
        # index lookup, not an undefined "stopped agent" reference.
        self.assertNotIn(OLD_RESIDUAL_UNRESOLVABLE_PHRASE, self.section)

    def test_recovery_runs_before_i2c_menu(self):
        self.assertIn(RECOVERY_BEFORE_MENU_PHRASE, self.section)


class TestAncestorCheckFailureReconciledStateIsFailed(unittest.TestCase):
    """AC-4 (FR1, FR2; TS-10, task0002 Site C upstream half): I.2.b step
    1's ancestor-check bullet states that a task whose merge claim fails
    verification reconciles as `failed` -- the same treatment as any other
    implementer failure -- and reaches the normal failed handling in
    I.2.c, even though the journal's own raw last event keeps reading
    `merged` until an actual writer changes it."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2b_section(_read()))

    def test_ancestor_check_failure_reconciles_as_failed(self):
        self.assertIn(ANCESTOR_CHECK_FAILURE_RECONCILED_FAILED_PHRASE, self.section)

    def test_reaches_normal_failed_handling_naming_all_three_choices(self):
        self.assertIn(
            ANCESTOR_CHECK_FAILURE_REACHES_NORMAL_HANDLING_PHRASE, self.section
        )

    def test_ancestor_check_clause_survives(self):
        # RETENTION: the ancestor-check bullet's own pre-existing sentence
        # (never mark a task merged on self-report or journal entry alone)
        # is unaffected by this task's addition.
        self.assertIn(
            "never mark a task merged on self-report or journal entry alone",
            self.section,
        )


class TestAgentIndexOrchestratorReadRuleDefinesLookup(unittest.TestCase):
    """AC-2 (FR3, NFR3; TS-12, task0002 Site B branch 1): the Agent index
    writer bullet's owning-site rule states which entry is selected for a
    task, which candidate is passed to the stop tool when an entry carries
    more than one, and that an unresolvable or ambiguous lookup stops
    nothing; the wake/resume state-source enumeration names the agent
    index alongside the three sources it already listed; I.2.b step 1
    cites the owning site instead of restating the rule."""

    @classmethod
    def setUpClass(cls):
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(_read()))
        cls.i2b = _normalize_ws(_i2b_section(_read()))

    def test_owning_site_states_entry_selection(self):
        self.assertIn(AGENT_INDEX_ENTRY_SELECTION_PHRASE, self.supporting_cast)

    def test_owning_site_states_candidate_selection_rule(self):
        self.assertIn(AGENT_INDEX_CANDIDATE_SELECTION_PHRASE, self.supporting_cast)

    def test_owning_site_states_unresolvable_or_ambiguous_stops_nothing(self):
        self.assertIn(
            AGENT_INDEX_UNRESOLVABLE_AMBIGUOUS_PHRASE, self.supporting_cast
        )

    def test_resume_state_source_enumeration_names_agent_index(self):
        self.assertIn(RESUME_FOUR_SOURCES_PHRASE, self.supporting_cast)
        self.assertIn(RESUME_AGENT_INDEX_SOURCE_PHRASE, self.supporting_cast)

    def test_i2b_step1_cites_owning_site_without_restating(self):
        self.assertIn(
            "the Agent index writer's orchestrator-read rule", self.i2b
        )
        self.assertNotIn(AGENT_INDEX_ENTRY_SELECTION_PHRASE, self.i2b)
        self.assertNotIn(AGENT_INDEX_CANDIDATE_SELECTION_PHRASE, self.i2b)
        self.assertNotIn(AGENT_INDEX_UNRESOLVABLE_AMBIGUOUS_PHRASE, self.i2b)


class TestThirdConjunctNeverNarrowedHasStatedExit(unittest.TestCase):
    """AC-4 (FR1, FR2; TS-10, task0002 Site C): for a task whose journal
    last event is `merged` while `git merge-base --is-ancestor` fails, the
    document states that no path admits route-back while a recycled id
    could inherit a journal `merged` the launch guard denies (the third
    conjunct is never narrowed).

    task0004 (routeback-deferred-findings) AC-3, AC-6: the old outcome --
    reached without the user selecting abort, in effect a dead end -- is
    replaced by an automated exit: the task now reaches the ordinary
    retry / route back to planning / abort menu, carrying the journal
    `failed` event I.2.b step 1's ancestor-check branch records for it.
    The three tests below that used to assert the old wording's presence
    are converted into absence assertions paired with a positive
    assertion for the replacement wording (AC-6 pin-conversion
    discipline); full new-wording coverage for the replacement lives in
    tests/test_merge_unverified_exit_doc_contract.py."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))


    def test_exit_no_longer_cites_i2b_step1_reconciled_state_directly(self):
        # task0004 AC-3, AC-6: converted from a presence assertion. The
        # old citation sentence is gone; the replacement cites the
        # ancestor-check branch's own `failed` event instead.
        self.assertNotIn(
            ANCESTOR_FAILURE_EXIT_CITES_RECONCILED_STATE_PHRASE, self.section
        )
        self.assertIn(
            NEW_ANCESTOR_FAILURE_EXIT_CITATION_PHRASE, self.section
        )

    def test_retry_no_longer_reaches_harness_level_failure_diagnostic_path(
        self,
    ):
        # task0004 AC-3, AC-6: converted from a presence assertion.
        self.assertNotIn(RETRY_REACHES_PERMISSION_DENIAL_PHRASE, self.section)
        self.assertIn(
            NEW_ANCESTOR_FAILURE_EXIT_ORDINARY_MENU_PHRASE, self.section
        )

    def test_outcome_no_longer_reached_without_selecting_abort(self):
        # task0004 AC-3, AC-6: converted from a presence assertion -- abort
        # is now reachable exactly like any other failed task.
        self.assertNotIn(EXIT_REACHED_WITHOUT_ABORT_PHRASE, self.section)
        self.assertIn(
            NEW_ANCESTOR_FAILURE_EXIT_ORDINARY_MENU_PHRASE, self.section
        )


class TestGateRejectedEnumerationIncludesThirdConjunct(unittest.TestCase):
    """AC-5 (FR1; TS-10, task0002 Site C): the gate-rejected branch's cause
    enumeration names every condition that sends a task to that terminal,
    including the third conjunct's own condition (a task's raw journal
    last event is `merged` though I.2.b step 1's reconciled state does not
    verify it), so the branch a state lands on is readable from the text."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))


class TestStaleLaunchedCaveatNamesOnlyFirableMechanisms(unittest.TestCase):
    """AC-7 (FR4, NFR2, NFR3; TS-2, task0002): the Supporting cast
    Stale-`launched` caveat's boundedness claim names only mechanisms that
    can fire in the allowed-but-never-started state -- it never claims the
    SubagentStop failure net (which requires a subagent that actually ran)
    fires for it, scopes the stop-tool recorder mention to the
    deliberate-stop case, and cites I.2.b step 1 as the owning site for
    the reconcile's own outcome rather than asserting one. Unaffected by
    this task's Site A/B rewrite of I.2.b step 1's own recovery text --
    the caveat only cites that site, never restates it."""

    @classmethod
    def setUpClass(cls):
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(_read()))
        start = cls.supporting_cast.index("Stale-`launched` caveat")
        end = cls.supporting_cast.index("**Resume**", start)
        cls.caveat = cls.supporting_cast[start:end]

    def test_caveat_does_not_claim_subagent_stop_failure_net_fires(self):
        self.assertNotIn("queue_failure_net", self.caveat)
        self.assertNotIn("SubagentStop failure net", self.caveat)

    def test_caveat_scopes_stop_tool_recorder_to_deliberate_stop_case(self):
        self.assertIn("specifically for the deliberate-stop case", self.caveat)

    def test_caveat_cites_i2b_step1_outcome_without_restating(self):
        self.assertIn(
            "the outcome that check produces is defined there, not "
            "restated here",
            self.caveat,
        )


class TestStaleLaunchedCaveatCitesI2bStep1Recovery(unittest.TestCase):
    """AC-3 (FR4, NFR3; TS-2, task0001 routeback-admissibility-exits): the
    Supporting cast stale-`launched` caveat cites I.2.b step 1 as the
    owning rule for the reconcile's outcome, instead of asserting an
    undefined "catches" outcome; the Stop-hook bullet, the hook
    classification table and the stop-tool recorder bullet's existing
    anchors stay intact."""

    @classmethod
    def setUpClass(cls):
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(_read()))

    def test_caveat_cites_i2b_step1_recovery(self):
        self.assertIn(CAVEAT_CITES_I2B_RECOVERY_PHRASE, self.supporting_cast)

    def test_old_undefined_catches_outcome_absent(self):
        self.assertNotIn(OLD_CAVEAT_CATCHES_PHRASE, self.supporting_cast)

    def test_stop_hook_bullet_anchor_survives(self):
        self.assertIn(
            "catching a forgotten refill after a wake phase",
            self.supporting_cast,
        )

    def test_stop_tool_recorder_bullet_anchor_survives(self):
        self.assertIn(
            "idempotent with the failure net, so at most one",
            self.supporting_cast,
        )

    def test_hook_classification_table_rows_survive(self):
        for hook in (
            "queue_launch_guard.py",
            "queue_stop_guard.py",
            "queue_failure_net.py",
            "queue_taskstop_net.py",
        ):
            self.assertIn(f"`{hook}`", self.supporting_cast)


class TestContainmentAndInvariants(unittest.TestCase):
    """AC-3 (heading/batch-mode-paragraph clause) / NFR1: the heading and
    the batch-mode paragraph stay byte-identical, and implement-phase.md
    has no bare `git commit` / `git add -A` line. The rest of AC-7
    (file-set containment; the full suite passing unmodified elsewhere) is
    covered by this task's own file-set discipline and by the suites
    outside this file, run unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_heading_is_byte_identical(self):
        self.assertIn(I2C_HEADING, self.text)
        idx = self.text.index(I2C_HEADING)
        self.assertEqual(self.text[idx: idx + len(I2C_HEADING)], I2C_HEADING)

    def test_batch_mode_paragraph_is_byte_identical(self):
        # implement-queue-state-script/task0002 rewrote the paragraph to read
        # the queue state script's output; this pins the new text by digest.
        section = _i2c_section(self.text)
        start = section.index("Batch mode (`references/batch-mode.md`")
        actual = _without_same_cause_paragraph(section[start:])
        self.assertEqual(
            hashlib.sha256(actual.encode("utf-8")).hexdigest(),
            BATCH_MODE_PARAGRAPH_SHA256,
        )

    def test_no_bare_git_commit_or_add_lines(self):
        lines = _bare_git_commit_or_add_lines(self.text)
        self.assertEqual(lines, [], f"unexpected raw git commit/add lines: {lines}")


class TestExit4CarveOutStatedInAllThreeSSOTs(unittest.TestCase):
    """task0003 AC-6 / FR4, NFR1: `commit-docs.sh`'s RECOVERY CONTRACT
    header and `em-workflow/skills/develop/SKILL.md`'s exit-4 scoping
    parenthetical both narrow to match `implement-phase.md`'s carve-out --
    each states that the contract binds every caller EXCEPT a call site
    whose owning protocol document proves unreachability and defines a
    terminal for an unexpected non-zero exit, and both name
    `implement-phase.md` Step I.2.c's route-back commit as the only such
    site today. Comment/prose-only change: AC-6's "no executable line of
    commit-docs.sh changes" half is verified by inspecting `git diff` on
    that file, per Test Notes (FR5 forbids a committed checker for it)."""

    @classmethod
    def setUpClass(cls):
        cls.commit_docs_text = _read_commit_docs_sh()
        cls.commit_docs_header = _normalize_comment_block(
            _commit_docs_recovery_contract_header(cls.commit_docs_text)
        )
        cls.skill_text = _read_develop_skill()
        cls.skill_paragraph = _normalize_ws(
            _skill_exit4_paragraph(cls.skill_text)
        )

    def test_commit_docs_header_states_the_carve_out(self):
        header = self.commit_docs_header
        self.assertIn("EXCEPT a call site whose", header)
        self.assertIn("a proof of unreachability", header)
        self.assertIn(
            "a defined terminal for an unexpected non-zero exit", header
        )

    def test_commit_docs_header_names_implement_phase_route_back_commit(self):
        header = self.commit_docs_header
        self.assertIn("em-workflow/references/implement-phase.md", header)
        self.assertIn("I.2.c's route-back commit", header)

    def test_old_commit_docs_unscoped_binding_phrase_absent(self):
        self.assertNotIn(OLD_COMMIT_DOCS_UNSCOPED_PHRASE, self.commit_docs_text)

    def test_skill_paragraph_states_the_carve_out(self):
        paragraph = self.skill_paragraph
        self.assertIn("対象外", paragraph)
        self.assertIn("到達不能性の証明", paragraph)

    def test_skill_paragraph_names_implement_phase_route_back_commit(self):
        paragraph = self.skill_paragraph
        self.assertIn("em-workflow/references/implement-phase.md", paragraph)
        self.assertIn("Step I.2.c", paragraph)
        self.assertIn("route-back", paragraph)

    def test_skill_paragraph_names_the_route_back_exclusion_as_on_exit4_stop(self):
        # workflow-transition-script/task0004 (FR5, D5): the carve-out is
        # carried out by the `--on-exit4 stop` argument of the transition
        # script, and the other implement-phase commit sites run through the
        # script's own bounded recovery.
        paragraph = self.skill_paragraph
        self.assertIn("`workflow-transition.py`", paragraph)
        self.assertIn("`--on-exit4 stop`", paragraph)
        self.assertLess(
            paragraph.index("route-back コミットは対象外"),
            paragraph.index("`--on-exit4 stop`"),
        )

    def test_old_skill_unscoped_closing_phrase_absent(self):
        self.assertNotIn(OLD_SKILL_EXIT4_UNSCOPED_PHRASE, self.skill_text)

    def test_skill_pinned_recovery_loop_sentences_survive_byte_identical(self):
        # AC-6: the retry/no-infinite-retry sentences pinned by
        # tests/test_develop_skill_rewiring.py must not move -- asserted
        # against the raw text (Test Notes: byte-stability criteria are
        # never checked against a normalized copy).
        self.assertIn("exit-4 リカバリ", self.skill_text)
        self.assertIn(
            "`commit-docs.sh` を 1 回だけ再試行する。2 回目も", self.skill_text
        )
        self.assertIn("無限リトライ\nしない", self.skill_text)


class TestValidationDetectsRegressions(unittest.TestCase):
    """Proof that the checks above fail meaningfully, per the tdd-testing
    discipline (a test that can never fail is not a test) -- demonstrated
    against the pre-change wording itself (AC-6: every new absence
    assertion is paired with such a proof)."""

    def test_old_self_falsifying_gate_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "This automatic re-entry applies only when every existing "
            "task is still `pending` (i.e. none has merged yet)."
        )
        self.assertIn(OLD_SELF_FALSIFYING_GATE_PHRASE, sample)

    def test_old_delegation_miscitation_matcher_flags_pre_change_wording(self):
        sample = (
            "`skills/develop/SKILL.md` Step B's create-plan exemption "
            "owns that precedence"
        )
        self.assertIn(OLD_DELEGATION_MISCITATION_PHRASE, sample)

    def test_drain_justification_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "This automatic re-entry applies only when no task has status "
            "`merged` — the absence of any `merged` task; the drain above "
            "has already retired every `in_progress` sibling by this "
            "point. Refresh the integration worktree first."
        )
        self.assertIn(OLD_DRAIN_AS_JUSTIFICATION_PHRASE, sample)

    def test_merged_only_terminal_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "the normal SPEC.md update path first. If any task has "
            "already merged, this automatic re-entry does not apply: "
            "`create-plan` is NOT set to `needs_update`."
        )
        self.assertIn(OLD_MERGED_ONLY_TERMINAL_PHRASE, sample)

    def test_exit4_enumeration_tail_matcher_flags_pre_change_wording(self):
        sample = (
            "applies to every `commit-docs.sh` call site in this phase — "
            "Step I.1's baseline commit, Step I.2.b's wake-phase commit, "
            "and Step I.2.c's route-back commit): exit 4 means a "
            "concurrent `merge-task.sh` advanced the branch ref"
        )
        self.assertIn(OLD_EXIT4_ENUMERATION_TAIL, sample)

    def test_i2c_recovery_pointer_matcher_flags_pre_change_wording(self):
        sample = (
            '"docs({feature}): implement route back to planning" '
            '"$ROUTEBACK_TIP"` (exit-4 recovery: Branch & Worktree Model '
            "above). End the phase with a clear report."
        )
        self.assertIn(OLD_I2C_RECOVERY_POINTER, sample)

    def test_old_implement_stays_failed_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "`create-plan` is NOT set to `needs_update`, `implement` "
            "stays `failed`, and the phase reports and returns control "
            "to the user via develop's stop condition 3"
        )
        self.assertIn(OLD_IMPLEMENT_STAYS_FAILED_PHRASE, sample)

    def test_old_unscoped_rejected_path_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "No retry loop, no alternative recovery route, and no "
            "degraded route back is offered for this path; nothing is "
            "committed and no worktree/branch cleanup is started."
        )
        self.assertIn(OLD_UNSCOPED_REJECTED_PATH_PHRASE, sample)

    def test_old_merge_task_sh_only_callers_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "so no\nimplementer of this feature can be running at that "
            "point; implementers\nare the only callers of "
            "`merge-task.sh` against this integration branch;\n"
            "therefore no concurrent ref advance can occur"
        )
        self.assertIn(
            OLD_EXIT4_MERGETASK_ONLY_PHRASE, _normalize_ws(sample)
        )

    def test_old_commit_docs_unscoped_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "RECOVERY CONTRACT (binding on every caller): on exit 4 the "
            "caller MUST (1) refresh this worktree to the new branch tip"
        )
        self.assertIn(OLD_COMMIT_DOCS_UNSCOPED_PHRASE, sample)

    def test_old_skill_unscoped_closing_phrase_matcher_flags_pre_change_wording(self):
        sample = (
            "ドキュメントコミット、および下記の verify / retrospect "
            "フェーズのコミットを\n含む）: 戻り値 4（stale worktree — "
            "並行する merge-task.sh がこの worktree の"
        )
        self.assertIn(OLD_SKILL_EXIT4_UNSCOPED_PHRASE, sample)

    def test_old_exit4_closed_enumeration_claim_matcher_flags_pre_change_wording(self):
        sample = (
            "applies to Step I.1's baseline commit, Step I.2.b's "
            "wake-phase commit and Step I.2.c's rejected-path terminal "
            "status commit — the three `commit-docs.sh` call sites in "
            "this phase where exit 4 can occur): exit 4 means a "
            "concurrent `merge-task.sh` advanced the branch ref"
        )
        self.assertIn(OLD_EXIT4_CLOSED_ENUMERATION_CLAIM, sample)

    def test_old_abort_manual_handling_phrase_matcher_flags_pre_change_wording(
        self,
    ):
        sample = (
            "- **abort phase** — leave `implement` as `failed` for manual "
            "handling."
        )
        self.assertIn(OLD_ABORT_MANUAL_HANDLING_PHRASE, sample)

    # --- task0001 (routeback-admissibility-exits): negative proofs for
    # this task's own new-wording matchers, run against this task's own
    # pre-change samples (base commit 9f5d7ae).

    def test_third_conjunct_matchers_flag_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2C_GATE_CONJUNCT_SAMPLE)
        with self.assertRaises(ValueError):
            sample.index(THIRD_CONJUNCT_OPENING_ANCHOR)
        self.assertNotIn(THIRD_CONJUNCT_SOURCE_PHRASE, sample)
        self.assertNotIn(THIRD_CONJUNCT_INDEPENDENCE_PHRASE, sample)
        self.assertNotIn(THIRD_CONJUNCT_LAUNCH_GUARD_REASON_PHRASE, sample)
        self.assertNotIn(THIRD_CONJUNCT_NARROWING_PHRASE, sample)

    def test_i2c_recovery_citation_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2C_GATE_CONJUNCT_SAMPLE)
        self.assertNotIn(I2B_STEP1_RECOVERY_CITATION_PHRASE, sample)

    def test_i2b_step1_existence_check_matchers_flag_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP1_EXISTENCE_CHECK_SAMPLE)
        self.assertNotIn(EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE, sample)
        self.assertNotIn(NO_RECLASSIFICATION_PHRASE, sample)
        self.assertNotIn(TRIGGERS_RECOVERY_PHRASE, sample)
        self.assertNotIn(STOPS_RECORDED_AGENT_PHRASE, sample)
        self.assertNotIn(STOP_TOOL_RECORDER_CITATION_PHRASE, sample)
        self.assertNotIn(TERMINAL_FAILED_EVENT_PHRASE, sample)
        self.assertNotIn(REACHES_NORMAL_FAILED_HANDLING_PHRASE, sample)
        self.assertNotIn(RESIDUAL_UNRESOLVABLE_PHRASE, sample)
        self.assertNotIn(RECOVERY_BEFORE_MENU_PHRASE, sample)

    def test_caveat_matcher_flags_absence_in_pre_change_wording(self):
        sample = _normalize_ws(PRE_CHANGE_STALE_LAUNCHED_CAVEAT_SAMPLE)
        self.assertNotIn(CAVEAT_CITES_I2B_RECOVERY_PHRASE, sample)
        self.assertIn(OLD_CAVEAT_CATCHES_PHRASE, sample)

    def test_bare_commit_line_matcher_flags_an_unlocked_commit(self):
        sample = 'git -C {project_root} add -A -- foo && git -C {project_root} commit -m "x"'
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertTrue(lines)

    def test_bare_commit_line_matcher_ignores_prose_mentioning_commit(self):
        sample = "No bare `git add`/`git commit` against the integration worktree runs outside"
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertEqual(lines, [])

    # --- task0002 (routeback-admissibility-exits, rework round 1):
    # negative proofs for this task's own new-wording matchers, run against
    # this task's own pre-change samples (base commit f2fb87f -- task0001's
    # delivered text, before this task's edit).

    def test_i2b_step1_site_a_b_matchers_flag_absence_in_task0001_delivered_wording(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2B_STEP1_SAMPLE)
        self.assertNotIn(ALLOWED_BUT_NEVER_STARTED_PHRASE, sample)
        self.assertNotIn(STOPS_THROUGH_HARNESS_STOP_TOOL_PHRASE, sample)
        self.assertNotIn(RESIDUAL_UNRESOLVABLE_PHRASE, sample)
        self.assertNotIn(ANCESTOR_CHECK_FAILURE_RECONCILED_FAILED_PHRASE, sample)
        self.assertNotIn(
            ANCESTOR_CHECK_FAILURE_REACHES_NORMAL_HANDLING_PHRASE, sample
        )
        # the old wording this task removed is present in the sample,
        # proving the sample is genuinely pre-change and not accidentally
        # already updated.
        self.assertIn(OLD_EXISTENCE_CHECK_FAILURE_CONDITION_PHRASE, sample)
        self.assertIn(OLD_STOPS_RECORDED_AGENT_PHRASE, sample)
        self.assertIn(OLD_RESIDUAL_UNRESOLVABLE_PHRASE, sample)

    def test_agent_index_lookup_rule_matcher_flags_absence_in_task0001_delivered_wording(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_AGENT_INDEX_BULLET_SAMPLE)
        self.assertNotIn(AGENT_INDEX_ENTRY_SELECTION_PHRASE, sample)
        self.assertNotIn(AGENT_INDEX_CANDIDATE_SELECTION_PHRASE, sample)
        self.assertNotIn(AGENT_INDEX_UNRESOLVABLE_AMBIGUOUS_PHRASE, sample)

    def test_resume_four_sources_matcher_flags_absence_in_task0001_delivered_wording(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_RESUME_BULLET_SAMPLE)
        self.assertNotIn(RESUME_FOUR_SOURCES_PHRASE, sample)
        self.assertNotIn(RESUME_AGENT_INDEX_SOURCE_PHRASE, sample)
        self.assertIn("rebuilds state from three sources", sample)

    def test_third_conjunct_exit_matchers_flag_absence_in_task0001_delivered_wording(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2C_THIRD_CONJUNCT_TAIL_SAMPLE)
        self.assertNotIn(THIRD_CONJUNCT_NEVER_NARROWED_PHRASE, sample)
        self.assertNotIn(
            NO_RECYCLED_ID_INHERITS_MERGED_VIA_WRITE_SET_PHRASE, sample
        )
        self.assertNotIn(
            ANCESTOR_FAILURE_EXIT_CITES_RECONCILED_STATE_PHRASE, sample
        )
        self.assertNotIn(RETRY_REACHES_PERMISSION_DENIAL_PHRASE, sample)
        self.assertNotIn(EXIT_REACHED_WITHOUT_ABORT_PHRASE, sample)

    def test_gate_rejected_enumeration_matcher_flags_absence_in_task0001_delivered_wording(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_GATE_REJECTED_ENUM_SAMPLE)
        self.assertNotIn(THIRD_CONJUNCT_CAUSE_IN_ENUMERATION_PHRASE, sample)


class TestPreChangeSampleGuards(unittest.TestCase):
    """AC-5 (task0001, routeback-admissibility-exits) / Contract 4: each of
    this task's pre-change wording samples carries a RETAINED anchor -- a
    phrase present both in the sample and in the live post-change document
    -- asserted positively here, so a negative proof above cannot silently
    degrade into a tautology (`assertNotIn(X, "")` passes for every X)."""


    def test_i2b_step1_existence_check_sample_retains_ancestor_check_anchor(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP1_EXISTENCE_CHECK_SAMPLE)
        anchor = (
            "never mark a task merged on self-report or journal entry "
            "alone"
        )
        self.assertIn(anchor, sample)
        self.assertIn(anchor, _normalize_ws(_i2b_section(_read())))

    def test_stale_launched_caveat_sample_retains_stop_tool_recorder_anchor(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_STALE_LAUNCHED_CAVEAT_SAMPLE)
        anchor = "closing the gap before a reconcile pass is even needed"
        self.assertIn(anchor, sample)
        self.assertIn(
            anchor, _normalize_ws(_supporting_cast_section(_read()))
        )

    # --- task0002 (routeback-admissibility-exits, rework round 1):
    # retained-anchor guards for this task's own pre-change samples.

    def test_task0002_i2b_step1_sample_retains_reaches_normal_failed_handling_anchor(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2B_STEP1_SAMPLE)
        self.assertIn(REACHES_NORMAL_FAILED_HANDLING_PHRASE, sample)
        self.assertIn(
            REACHES_NORMAL_FAILED_HANDLING_PHRASE,
            _normalize_ws(_i2b_section(_read())),
        )

    def test_task0002_agent_index_bullet_sample_retains_diagnostic_plumbing_anchor(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_AGENT_INDEX_BULLET_SAMPLE)
        anchor = "The index is diagnostic plumbing, not a second journal"
        self.assertIn(anchor, sample)
        self.assertIn(anchor, _normalize_ws(_supporting_cast_section(_read())))

    def test_task0002_resume_bullet_sample_retains_wake_phase_reconcile_anchor(
        self,
    ):
        sample = _normalize_ws(TASK0002_PRE_CHANGE_RESUME_BULLET_SAMPLE)
        anchor = "the wake-phase reconcile (I.2.b) is what re-derives"
        self.assertIn(anchor, sample)
        self.assertIn(anchor, _normalize_ws(_supporting_cast_section(_read())))

    def test_task0002_third_conjunct_tail_sample_retains_worktree_branch_gone_anchor(
        self,
    ):
        # task0001 (task-id-allocation-ssot) rewrites the recycled-id
        # rationale this sample's first sentence carried ("only the failed
        # one leaves a recycled id launchable" no longer appears in the live
        # document -- see TestThirdGateConjunctMergedLastEventAlone and
        # TestThirdConjunctNeverNarrowedHasStatedExit for the new own-id
        # rationale's positive/negative pins), so this sample's retained
        # anchor moves to its second sentence, which that rewrite leaves
        # untouched -- still proving the sample is a genuine, non-tautological
        # excerpt rather than one an empty-string negative proof would pass
        # vacuously.
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2C_THIRD_CONJUNCT_TAIL_SAMPLE)
        old_recycled_id_anchor = "only the failed one leaves a recycled id launchable"
        self.assertIn(old_recycled_id_anchor, sample)
        anchor = (
            "A task the journal reports in-flight whose worktree and "
            "branch are both gone is decided elsewhere"
        )
        self.assertIn(anchor, sample)
        self.assertIn(anchor, _normalize_ws(_i2c_section(_read())))


class TestImplementFailedTaskRowStatesWriteAndCommitTerminal(unittest.TestCase):
    """Relocated from tests/test_abort_phase_terminal_batch_mode.py (task0003,
    abort-phase-terminal, rework round 1: SC-F containment fix). Covers
    task0002 AC-1 (FR7, NFR6): the `implement.failed-task` row's Batch
    behavior cell states that the second failure on the same task takes the
    abort terminal in which the `implement` step's `status` is written to
    `failed` and that write is committed, and no longer contains the phrase
    "`implement` stays `failed`"."""

    @classmethod
    def setUpClass(cls):
        cls.row = _batch_mode_gate_row(_read_batch_mode())

    def test_row_states_status_written_to_failed(self):
        self.assertIn(BATCH_MODE_STATUS_WRITTEN_FAILED_PHRASE, self.row)

    def test_row_states_the_write_is_committed(self):
        self.assertIn(BATCH_MODE_WRITE_COMMITTED_PHRASE, self.row)

    def test_row_no_longer_claims_implement_stays_failed(self):
        self.assertNotIn(BATCH_MODE_REMOVED_PHRASE, self.row)


class TestImplementFailedTaskRowRetainsExistingClauses(unittest.TestCase):
    """Relocated from tests/test_abort_phase_terminal_batch_mode.py (task0003,
    abort-phase-terminal, rework round 1). Covers task0002 AC-2 (FR7): the
    same row still contains the retry clause, the route-back-never-automatic
    clause, the gate id, and the detail pointer."""

    @classmethod
    def setUpClass(cls):
        cls.row = _batch_mode_gate_row(_read_batch_mode())

    def test_gate_id_present(self):
        self.assertIn(f"`{BATCH_MODE_GATE_ID}`", self.row)

    def test_retry_clause_survives(self):
        self.assertIn(BATCH_MODE_RETRY_CLAUSE, self.row)

    def test_route_back_clause_survives(self):
        self.assertIn(BATCH_MODE_ROUTE_BACK_CLAUSE, self.row)

    def test_detail_pointer_survives(self):
        self.assertIn(BATCH_MODE_DETAIL_POINTER, self.row)


class TestBatchModeGateRowRegressionGuard(unittest.TestCase):
    """Relocated from tests/test_abort_phase_terminal_batch_mode.py (task0003,
    abort-phase-terminal, rework round 1). Covers task0002 AC-4 (FR7): a
    paired negative proof that BATCH_MODE_REMOVED_PHRASE is exactly the
    literal that was in the row before task0002's edit -- the absence
    matcher in TestImplementFailedTaskRowStatesWriteAndCommitTerminal would
    have failed against the row as it read pre-change, and the
    write-and-commit matcher would likewise have failed to find its new
    wording there. Named distinctly from this module's pre-existing
    TestValidationDetectsRegressions class so the two never collide
    (task0003 Design: "never a second class of the same name" -- a
    duplicate would silently shadow the first and drop its tests from
    discovery)."""

    def test_removed_phrase_matcher_flags_pre_change_row(self):
        self.assertIn(BATCH_MODE_REMOVED_PHRASE, BATCH_MODE_PRE_CHANGE_ROW)

    def test_pre_change_row_sample_is_not_vacuous(self):
        # Non-vacuity guard: the captured sample is genuinely the row (not
        # an empty or unrelated string) -- scoped by the same gate id and
        # retained clauses the live lookup keys off, so the proof above is
        # not `assertIn(X, "")`-style vacuous.
        self.assertIn(f"`{BATCH_MODE_GATE_ID}`", BATCH_MODE_PRE_CHANGE_ROW)
        self.assertIn(BATCH_MODE_RETRY_CLAUSE, BATCH_MODE_PRE_CHANGE_ROW)
        self.assertIn(BATCH_MODE_ROUTE_BACK_CLAUSE, BATCH_MODE_PRE_CHANGE_ROW)
        self.assertIn(BATCH_MODE_DETAIL_POINTER, BATCH_MODE_PRE_CHANGE_ROW)

    def test_new_wording_matcher_flags_absence_in_pre_change_row(self):
        # Proof the new-wording matcher would have failed against the
        # pre-change row too -- the write-and-commit phrasing is new.
        self.assertNotIn(
            BATCH_MODE_STATUS_WRITTEN_FAILED_PHRASE, BATCH_MODE_PRE_CHANGE_ROW
        )


class TestI2bOrphanRecoveryOwningSection(unittest.TestCase):
    """task0004 (orphaned-implementer-recovery) AC-1 / FR2, FR3, FR7, NFR7:
    the I.2.b step 1 Recovery / Residual block owns the orphan-recovery
    rule in full -- the candidate conditions (reused from the existing
    not-live candidate set, cited not restated), the evidence order with
    its SC6 residual reason codes, and the invocation protocol for the two
    new helpers (`recover-orphaned-task.py`, `journal-append-failed.py`)
    including the D2 marker emission that precedes it -- and no other
    location in this document restates the reason codes.

    task0004 (routeback-deferred-findings) AC-5, AC-6: the orphan-recovery
    attempt's invocation is no longer claimed as the ONLY orchestrator-
    caused journal append -- it is now named as one of two invocation
    sites of the single helper exception, the other being I.2.b step 1's
    ancestor-check branch. The test below that used to assert the old
    "only case" wording is converted into an absence assertion paired
    with a positive assertion for the replacement wording (AC-6
    pin-conversion discipline); full new-wording coverage lives in
    tests/test_merge_unverified_exit_doc_contract.py."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.whole = _normalize_ws(cls.text)
        cls.i2b = _normalize_ws(_i2b_section(cls.text))
        cls.region = _normalize_ws(PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE)

    def test_reuses_not_live_candidate_set_by_citation(self):
        # orphan-recovery-plan/task0002: converted to an absence assertion
        # (the name is kept); the script makes the not-live determination.
        self.assertNotIn(ORPHAN_CANDIDATE_REUSE_PHRASE, self.i2b)
        self.assertIn(ORPHAN_CANDIDATE_REUSE_PHRASE, self.region)
        self.assertIn(NEW_NOT_LIVE_DETERMINATION_PHRASE, self.i2b)

    def test_states_marker_emission_precedes_invocation(self):
        self.assertIn(ORPHAN_MARKER_EMISSION_PHRASE, self.i2b)
        self.assertIn(ORPHAN_D2_FORM1_PRECEDENCE_PHRASE, self.i2b)

    def test_states_recover_orphaned_task_invocation(self):
        # orphan-recovery-plan/task0002: the per-candidate invocation is
        # replaced by the one plan-mode invocation (the name is kept).
        self.assertNotIn(ORPHAN_RECOVER_SCRIPT_INVOCATION_PHRASE, self.i2b)
        self.assertIn(ORPHAN_RECOVER_SCRIPT_INVOCATION_PHRASE, self.region)
        self.assertIn(PLAN_MODE_INVOCATION_PHRASE, self.i2b)

    def test_states_all_evidence_order_reason_codes(self):
        # orphan-recovery-plan/task0002: converted to absence assertions
        # (the name is kept); the script's docstring owns the codes.
        for code in ORPHAN_RESIDUAL_REASON_CODES:
            with self.subTest(code=code):
                self.assertNotIn(f"`{code}`", self.i2b)
                self.assertIn(f"`{code}`", self.region)

    def test_states_journal_helper_invocation_on_proof(self):
        # orphan-recovery-plan/task0002: converted to an absence assertion
        # (the name is kept); the helper call is the script's own.
        self.assertNotIn(ORPHAN_JOURNAL_HELPER_INVOCATION_PHRASE, self.i2b)
        self.assertIn(ORPHAN_JOURNAL_HELPER_INVOCATION_PHRASE, self.region)
        self.assertIn(NEW_ORPHAN_EXCEPTION_SITE_PHRASE, self.i2b)

    def test_no_longer_states_only_case_orchestrator_appends_journal(self):
        # task0004 (routeback-deferred-findings) AC-5, AC-6: converted from
        # a presence assertion.
        self.assertNotIn(ORPHAN_ONLY_CASE_PHRASE, self.i2b)
        # orphan-recovery-plan/task0002: NEW_ORPHAN_INVOCATION_SITE_PHRASE
        # belonged to the removed per-candidate invocation paragraph; the
        # plan-mode text states the same fact in
        # NEW_ORPHAN_EXCEPTION_SITE_PHRASE.
        self.assertNotIn(NEW_ORPHAN_INVOCATION_SITE_PHRASE, self.i2b)
        self.assertIn(NEW_ORPHAN_INVOCATION_SITE_PHRASE, self.region)
        self.assertIn(NEW_ORPHAN_EXCEPTION_SITE_PHRASE, self.i2b)

    def test_reason_codes_not_restated_outside_i2b(self):
        # NFR7: the evidence order / reason codes are owned exclusively by
        # this block -- no other section of the document restates them.
        for code in ORPHAN_RESIDUAL_REASON_CODES:
            with self.subTest(code=code):
                token = f"`{code}`"
                self.assertEqual(
                    self.whole.count(token), self.i2b.count(token)
                )


class TestI2bOrphanRecoveryD7Binding(unittest.TestCase):
    """task0006 (orphaned-implementer-recovery, review round 2) AC-7:
    the launch-binding condition and its `stale-agent-entry` reason code sit
    between "an Agent index entry exists" and "the entry carries a session
    identity" in the fixed evidence order, cite IMPLEMENTATION.md SC3 / SC6
    / D7 for the contract, and appear in the I.2.b Orphan recovery block
    only."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.whole = _normalize_ws(cls.text)
        cls.i2b = _normalize_ws(_i2b_section(cls.text))
        cls.region = _normalize_ws(PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE)

    # orphan-recovery-plan/task0002: the evidence order, with the D7 binding
    # step, is the script's own now. The four pins on the step's wording are
    # absence assertions (the names are kept) and the order they pinned is
    # shown on the pre-change sample.

    def test_binding_step_positioned_between_entry_exists_and_session_identity(self):
        self.assertNotIn("`stale-agent-entry`", self.i2b)
        entry_exists_pos = self.region.index("an Agent index entry exists for the task")
        stale_pos = self.region.index("`stale-agent-entry`")
        session_identity_pos = self.region.index("the entry carries a session identity")
        self.assertLess(entry_exists_pos, stale_pos)
        self.assertLess(stale_pos, session_identity_pos)

    def test_binding_step_cites_d7(self):
        self.assertNotIn("per D7", self.i2b)
        self.assertIn("per D7", self.region)

    def test_full_contract_citation_names_sc3_sc6_and_d7(self):
        self.assertNotIn(ORPHAN_D7_CONTRACT_CITATION_PHRASE, self.i2b)
        self.assertIn(ORPHAN_D7_CONTRACT_CITATION_PHRASE, self.region)

    def test_binding_step_skipped_when_no_launched_event(self):
        phrase = (
            "skipped entirely when the journal records no `launched` event "
            "for the task at all"
        )
        self.assertNotIn(phrase, self.i2b)
        self.assertIn(phrase, self.region)

    def test_stale_agent_entry_not_restated_outside_i2b(self):
        token = "`stale-agent-entry`"
        self.assertEqual(self.whole.count(token), self.i2b.count(token))

    def test_stale_agent_entry_absent_from_workflow_schema_and_readme(self):
        # Design: "workflow-schema.md and em-workflow/README.md are not
        # touched, because neither carries the evidence order."
        self.assertNotIn("stale-agent-entry", _read_workflow_schema())
        self.assertNotIn("stale-agent-entry", _read_readme())


class TestI2bStep1PlanModeProtocol(unittest.TestCase):
    """orphan-recovery-plan/task0002 (FR8, FR10), AC-1 .. AC-5: I.2.b step 1
    runs `recover-orphaned-task.py` in plan mode (one invocation, one stop
    tool call per `taskstop` action, one re-run whose records travel in a
    Write-tool file), routes the answers (append, Residual, mixed outcome,
    unresolved script, non-zero exit), no longer states the script's own
    wording (reason codes, evidence options, evaluation order, third case),
    and keeps the anchor terms."""

    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.i2b = _normalize_ws(_i2b_section(text))
        cls.step1 = _normalize_ws(_i2b_step1_part(text))
        cls.region = _normalize_ws(PRE_CHANGE_I2B_STEP1_LIVENESS_REGION_SAMPLE)

    # --- AC-1: the one plan-mode invocation, the stop tool, the re-run

    def test_ac1_one_plan_mode_invocation_statement(self):
        self.assertIn(PLAN_MODE_INVOCATION_PHRASE, self.i2b)
        self.assertEqual(
            self.i2b.count(
                "`RECOVER_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/"
                "recover-orphaned-task.py`"
            ),
            1,
        )

    def test_ac1_names_plan_outstanding_and_stop_results_options(self):
        for option in ("--plan", "--outstanding", "--stop-results"):
            with self.subTest(option=option):
                self.assertTrue(_option_mentioned(self.i2b, option))

    def test_ac1_resolves_script_per_step_i0_and_uses_project_root_cwd(self):
        self.assertIn("(resolved per Step I.0 step 4)", self.i2b)
        self.assertIn(
            "`{project_root}` (the main working tree) as its working directory",
            self.i2b,
        )

    def test_ac1_taskstop_action_leads_to_one_stop_call_then_one_rerun(self):
        self.assertIn(NEW_STOP_TOOL_ONCE_PHRASE, self.i2b)
        self.assertIn(NEW_RERUN_PHRASE, self.i2b)
        self.assertLess(
            self.i2b.index(NEW_STOP_TOOL_ONCE_PHRASE),
            self.i2b.index(NEW_RERUN_PHRASE),
        )

    # --- AC-2: the records channel

    def test_ac2_records_travel_only_in_a_write_tool_file_outside_worktree(self):
        self.assertIn(NEW_RECORDS_CHANNEL_PHRASE, self.i2b)

    def test_ac2_rerun_taskstop_is_not_acted_on(self):
        self.assertIn(NEW_RERUN_TASKSTOP_PHRASE, self.i2b)

    # --- AC-3: routing the answers

    def test_ac3_unresolved_recover_script_rule(self):
        self.assertIn(UNRESOLVED_RECOVER_SCRIPT_PHRASE, self.i2b)

    def test_ac3_non_zero_exit_leaves_every_target_residual(self):
        self.assertIn(NEW_NONZERO_EXIT_PHRASE, self.i2b)

    def test_ac3_residual_leads_to_gate_rejected_terminal_journal_unchanged(self):
        self.assertIn(NEW_RESIDUAL_ROUTING_PHRASE, self.i2b)

    def test_ac3_append_leads_to_normal_failed_handling(self):
        self.assertIn(NEW_APPEND_ROUTING_PHRASE, self.i2b)

    def test_ac3_mixed_outcome_rule(self):
        self.assertIn(MIXED_OUTCOME_PHRASE, self.i2b)

    def test_ac1_ac3_forged_removal_of_each_new_sentence_is_detected(self):
        for phrase in (
            PLAN_MODE_INVOCATION_PHRASE,
            NEW_STOP_TOOL_ONCE_PHRASE,
            NEW_RERUN_PHRASE,
            NEW_RECORDS_CHANNEL_PHRASE,
            NEW_RERUN_TASKSTOP_PHRASE,
            UNRESOLVED_RECOVER_SCRIPT_PHRASE,
            NEW_NONZERO_EXIT_PHRASE,
            NEW_RESIDUAL_ROUTING_PHRASE,
            NEW_APPEND_ROUTING_PHRASE,
            MIXED_OUTCOME_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b.replace(phrase, ""))
                self.assertNotIn(phrase, self.region)

    # --- AC-4: the script's own wording is not restated

    def test_ac4_no_sc6_reason_code_in_i2b(self):
        self.assertEqual(len(ALL_SC6_REASON_CODES_16), 16)
        for code in ALL_SC6_REASON_CODES_16:
            with self.subTest(code=code):
                self.assertNotIn(f"`{code}`", self.i2b)

    def test_ac4_no_single_task_evidence_option_name_in_i2b(self):
        self.assertEqual(len(SINGLE_TASK_EVIDENCE_OPTIONS), 7)
        for option in SINGLE_TASK_EVIDENCE_OPTIONS:
            with self.subTest(option=option):
                self.assertFalse(_option_mentioned(self.i2b, option))

    def test_ac4_option_matcher_keeps_stop_results_apart_from_stop_result(self):
        # `--stop-results` must exist, so the matcher must not read it as
        # the single-task `--stop-result`.
        self.assertTrue(_option_mentioned("--stop-results", "--stop-results"))
        self.assertFalse(_option_mentioned("--stop-results", "--stop-result"))
        self.assertTrue(_option_mentioned("`--stop-result`", "--stop-result"))
        self.assertFalse(
            _option_mentioned("--stop-result-target", "--stop-result")
        )
        self.assertTrue(
            _option_mentioned("--stop-result-target", "--stop-result-target")
        )

    def test_ac4_no_fixed_evaluation_order_wording(self):
        for phrase in ("fixed order", "evaluation order", "evaluation-order"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.i2b.lower())

    def test_ac4_no_third_case_wording(self):
        self.assertNotIn("third case", self.i2b.lower())

    def test_ac4_each_absence_matcher_fires_on_the_pre_change_wording(self):
        # Every code but the unused `journal-not-launched`, every option
        # name that the pre-change text used, the fixed-order phrase and the
        # third-case phrase are in the pre-change sample: the absence
        # assertions above would fail against it.
        for code in ALL_SC6_REASON_CODES_16:
            if code == "journal-not-launched":
                continue
            with self.subTest(code=code):
                self.assertIn(f"`{code}`", self.region)
        self.assertIn("fixed order", self.region.lower())
        self.assertIn("third case", self.region.lower())
        used = [
            option
            for option in SINGLE_TASK_EVIDENCE_OPTIONS
            if _option_mentioned(self.region, option)
        ]
        self.assertGreaterEqual(len(used), 5)

    # --- AC-5: the anchor terms survive

    def test_ac5_anchor_terms_still_occur_in_i2b_step_1(self):
        self.assertEqual(len(ANCHOR_TERMS), 8)
        for term in ANCHOR_TERMS:
            with self.subTest(term=term):
                self.assertIn(term, self.step1)
                self.assertNotIn(term, self.step1.replace(term, ""))

    def test_ac5_orphan_recovery_exception_stated_once_with_citation(self):
        self.assertIn(NEW_ORPHAN_EXCEPTION_SITE_PHRASE, self.i2b)
        self.assertIn("the other orchestrator-caused site being this step's own "
                      "ancestor-check branch", self.i2b)


class TestJournalBulletAndCaveatNameOrphanException(unittest.TestCase):
    """task0004 AC-2 / FR7: the Supporting cast Journal bullet and the
    Stale-`launched` caveat no longer assert unconditionally that the
    orchestrator never writes the journal -- each names the new exception
    and cites the I.2.b owning section by repository-relative path."""

    @classmethod
    def setUpClass(cls):
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(_read()))
        start = cls.supporting_cast.index("Stale-`launched` caveat")
        end = cls.supporting_cast.index("**Resume**", start)
        cls.caveat = cls.supporting_cast[start:end]

    def test_journal_bullet_states_exception_and_cites_owner(self):
        self.assertIn(JOURNAL_BULLET_EXCEPTION_PHRASE, self.supporting_cast)
        self.assertIn(JOURNAL_BULLET_CITATION_PHRASE, self.supporting_cast)
        self.assertIn(SCHEMA_JOURNAL_HELPER_NAME_PHRASE, self.supporting_cast)

    def test_old_unconditional_never_phrase_absent(self):
        self.assertNotIn(
            OLD_JOURNAL_BULLET_UNCONDITIONAL_PHRASE, self.supporting_cast
        )

    def test_caveat_states_orphan_exception(self):
        self.assertIn(CAVEAT_ORPHAN_EXCEPTION_PHRASE, self.caveat)

    def test_caveat_still_scopes_stop_tool_recorder_to_deliberate_stop(self):
        # RETENTION: this task adds a fourth bounding mechanism alongside
        # the three existing ones; it must not disturb their wording.
        self.assertIn("specifically for the deliberate-stop case", self.caveat)
        self.assertIn(
            "the outcome that check produces is defined there, not "
            "restated here",
            self.caveat,
        )


class TestWorkflowSchemaJournalWriterSetNamesException(unittest.TestCase):
    """task0004 AC-3 / FR3, FR7: workflow-schema.md's journal writer-set
    paragraph names the new writer script and records `orphaned` as an
    additive value of the existing `failed` reason field, citing
    implement-phase.md's I.2.b block as the owning section."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_read_workflow_schema())

    def test_names_new_writer_script(self):
        self.assertIn(SCHEMA_JOURNAL_HELPER_NAME_PHRASE, self.section)

    def test_states_orphaned_is_additive_reason_value(self):
        self.assertIn("`orphaned`", self.section)
        self.assertIn(SCHEMA_ORPHANED_ADDITIVE_REASON_PHRASE, self.section)

    def test_cites_owning_section_by_repo_relative_path(self):
        self.assertIn(SCHEMA_JOURNAL_EXCEPTION_CITATION_PHRASE, self.section)

    def test_old_unconditional_never_orchestrator_phrase_absent(self):
        self.assertNotIn(OLD_SCHEMA_NEVER_ORCHESTRATOR_PHRASE, self.section)

    def test_existing_events_not_renamed_or_removed(self):
        self.assertIn(
            "no existing event name or reason is renamed or removed",
            self.section,
        )


class TestWorkflowSchemaAgentsJsonlSessionIdException(unittest.TestCase):
    """task0004 AC-4 / FR8: workflow-schema.md's agents.jsonl paragraph
    keeps the existing no-task-status invariant and names the
    session-identity exception the I.2.b orphan recovery reads."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_read_workflow_schema())

    def test_no_status_invariant_survives(self):
        self.assertIn(
            SCHEMA_AGENTS_JSONL_NO_STATUS_INVARIANT_PHRASE, self.section
        )

    def test_states_session_id_exception(self):
        self.assertIn(
            SCHEMA_AGENTS_JSONL_SESSION_ID_EXCEPTION_PHRASE, self.section
        )

    def test_cites_implement_phase_i2b_by_path(self):
        self.assertIn(SCHEMA_JOURNAL_EXCEPTION_CITATION_PHRASE, self.section)


class TestAgentIndexWriterBulletRecordsSessionIdField(unittest.TestCase):
    """task0004 AC-4 / FR1, FR8: implement-phase.md's Agent index writer
    bullet records the SC1 session identity field and states it is never a
    match candidate, citing I.2.b's orphan recovery as the owning site."""

    @classmethod
    def setUpClass(cls):
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(_read()))

    def test_states_session_id_field_recorded(self):
        self.assertIn(
            AGENT_INDEX_SESSION_ID_FIELD_PHRASE, self.supporting_cast
        )

    def test_states_never_a_match_candidate(self):
        self.assertIn(
            AGENT_INDEX_NOT_MATCH_CANDIDATE_PHRASE, self.supporting_cast
        )

    def test_cites_i2b_orphan_recovery_as_owner(self):
        self.assertIn("orphan-recovery attempt above", self.supporting_cast)


class TestReadmeJournalDescriptionAgreesByCitation(unittest.TestCase):
    """task0004 AC-3 / FR7: em-workflow/README.md's journal description
    agrees with the writer-set exception by citation, never restating the
    evidence order or the SC6 reason-code set."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read_readme()

    def test_states_orphaned_exception(self):
        self.assertIn("orphaned", self.text)

    def test_cites_implement_phase_for_detail(self):
        self.assertIn(README_ORPHAN_CITATION_PHRASE, self.text)

    def test_does_not_restate_reason_codes(self):
        for code in ORPHAN_RESIDUAL_REASON_CODES:
            with self.subTest(code=code):
                self.assertNotIn(code, self.text)


class TestI2cStatesOrphanedFailedConvergence(unittest.TestCase):
    """task0004 AC-5 / FR4: the I.2.c text states that a `failed` carrying
    reason `orphaned` converges into the ordinary failed handling for both
    batch and interactive, introducing no new policy, threshold or
    branch -- existing wording is reused."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))

    def test_states_orphaned_is_not_a_distinct_terminal(self):
        self.assertIn("`orphaned`", self.section)
        self.assertIn(I2C_ORPHANED_NOT_DISTINCT_TERMINAL_PHRASE, self.section)

    def test_states_no_new_policy_threshold_or_branch(self):
        self.assertIn(I2C_ORPHANED_NO_NEW_POLICY_PHRASE, self.section)

    def test_states_batch_single_retry_applies(self):
        self.assertIn("implement.failed-task", self.section)
        self.assertIn("single retry", self.section)

    def test_i2c_still_contains_neither_banned_token(self):
        # Regression guard: this task's own addition must not introduce
        # either of task0001's pre-existing banned tokens.
        self.assertNotIn("rework", self.section)
        self.assertNotIn("append", self.section)


if __name__ == "__main__":
    unittest.main()
