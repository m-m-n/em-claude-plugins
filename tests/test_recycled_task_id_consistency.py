"""Tests for task0001 (recycled-task-id-consistency): harmonizing the
recycled-task-id rule across its four sites and gating the I.2.c route-back
on a terminal-journal-event precondition, in
`em-workflow/references/implement-phase.md`.

Covers task0001 Acceptance Criteria
(feature-docs/recycled-task-id-consistency/tasks/task0001.md):

- AC-1 (FR1): Step I.2.b step 3's `failed` write-back is keyed off step 1's
  reconciled state, not off the journal last event directly; the
  journal-only phrasing is gone; the `merged` half and the
  report-is-`failed`/malformed clause are unchanged.
- AC-2 (FR2): I.2.a keeps the sole normative recycled-task-id statement;
  I.2.b step 1 keeps its citation of it unchanged.
- AC-3 (FR3): the I.2.c route-back bullet gains a terminal-journal-last-
  event precondition, positioned before the ordered workflow.yaml write
  set; the existing "no task has status `merged`" gate survives.
- AC-4 (FR4): a non-terminal journal last event makes route-back
  INAPPLICABLE -- no partial write, `implement` stays `failed`, report
  names the offending tasks, control returns via develop's stop condition
  3 / "abort phase"; no "rework" or "append" anywhere in I.2.c.
- AC-5 (FR5): I.2.a states id recycling arises only through I.2.c's
  route-back plus the planner's `replace_all` renumbering, and that,
  given AC-3's precondition, `status: pending` + journal last event
  `launched` can never arise; the retained in-flight sentence survives.
- AC-6 (FR6): a sentence scopes the recycled-task-id rule to the
  orchestrator's interpretation of the journal, naming all four hooks and
  stating they never consult `tasks.{T}.status` (never the stronger,
  false "never reads workflow.yaml").
- AC-7 (NFR1, NFR3, NFR4): the full suite (including the six protected
  pre-existing modules) stays green; no bare `git ... commit`/`add -A`
  line is introduced -- verified by the untouched
  tests/test_implement_routeback_gate.py and by running the whole suite.
- AC-8 (NFR5): this module exists, is discovered, implements TS-1 .. TS-10,
  and gives each new matcher a negative-proof test.

Content assertions compare against a whitespace-normalized copy of each
section (line-wrap choices never make an assertion brittle); byte-identity
assertions (TS-7, TS-8, TS-9) compare the raw, un-normalized text.

task0003 (verify-sourced rework, TS-14 / SC-6) extends this module with
negative proofs for the eight matchers below that assert NEW post-change
wording and previously had none: each keeps its literal in one module-level
constant shared by its positive test and its negative-proof test (Contract
1), and the negative proofs run against captured pre-change wording samples
(Contract 2) in `TestValidationDetectsRegressions`, guarded for non-vacuity
in `TestPreChangeSampleGuards` (Contract 4).

Matcher -> negative-proof inventory (AC-5; every matcher in this module):

- test_reconciled_state_phrasing_present -> new wording ->
  test_reconciled_state_phrase_matcher_flags_absence_in_pre_change_wording
- test_journal_only_phrasing_absent -> new wording (pre-existing proof) ->
  test_journal_only_phrase_matcher_flags_the_pre_change_wording
- test_merged_half_unchanged -> RETENTION matcher, no proof needed
- test_report_failed_or_malformed_clause_survives -> RETENTION matcher, no
  proof needed
- test_i2a_normative_statement_present -> RETENTION matcher (statement
  unchanged by task0001's edit), no proof needed
- test_i2b_step1_citation_present -> RETENTION matcher, no proof needed
- test_precondition_names_terminal_event_with_merged_and_failed -> new
  wording (pre-existing proof) ->
  test_precondition_matcher_flags_absence_in_pre_change_wording
- test_precondition_precedes_ordered_write_set -> derivative ordering check
  on the same literal proven by
  test_precondition_matcher_flags_absence_in_pre_change_wording; no separate
  proof needed
- test_existing_merged_gate_survives -> RETENTION matcher, no proof needed
- test_inapplicable_branch_states_implement_stays_failed -> new wording ->
  test_inapplicable_marker_and_implement_stays_failed_flag_pre_change_wording
- test_inapplicable_branch_cites_stop_condition_3_and_abort_phase -> new
  wording (slice-anchor shape) ->
  test_inapplicable_anchored_slice_cannot_be_taken_on_pre_change_wording
- test_inapplicable_branch_names_no_partial_write -> new wording ->
  test_no_partial_write_phrases_matcher_flags_pre_change_wording
- test_no_rework_or_append_anywhere_in_i2c -> regression guard (pre-existing
  proof) -> test_rework_append_matcher_flags_the_bad_wording
- test_unreachability_sentence_present -> new wording (slice-anchor shape)
  -> test_unreachability_opening_anchor_matcher_flags_absence_in_pre_change_wording
- test_retained_in_flight_sentence_survives -> RETENTION matcher, no proof
  needed
- test_scope_sentence_names_all_four_hooks -> new wording (conjunction
  shape) -> test_four_hooks_conjunction_matcher_fails_on_pre_change_wording
- test_scope_sentence_states_status_never_consulted -> new wording ->
  test_status_never_consulted_matcher_flags_absence_in_pre_change_wording
- test_scope_sentence_governs_only_orchestrator_interpretation -> new
  wording ->
  test_orchestrator_only_scope_matcher_flags_absence_in_pre_change_wording
- test_no_never_reads_workflow_yaml_claim_anywhere -> regression guard
  (pre-existing proof) ->
  test_never_reads_workflow_yaml_matcher_flags_the_bad_wording
- TestProtectedRawLiteralsSurvive.* (TS-7), TestWakePhaseCommitLiteralSurvives
  (TS-8), TestI2cHeadingAndBatchModeParagraphByteIdentical.* (TS-9),
  TestI2cOrderings.* (TS-10) -> regression guards over pre-existing literals
  and orderings, no proof needed

task0001 (recycled-task-id-contract) removes the "governs only ... with one
explicit exception" contradiction from I.2.a's recycled-task-id scope
sentence, aligns the Supporting cast Stop-hook bullet with it, records the
hooks' narrower unlaunched-detection rule (no `status != merged` condition),
and adds the machine-readable hook classification table both sites cite.
Covers this task's own Acceptance Criteria
(feature-docs/recycled-task-id-contract/tasks/task0001.md):

- AC-1 (FR1): the scope sentence is single and self-consistent -- it names
  who applies the carve-out and who does not, with no "only X ... with an
  exception" construction -> TestI2aScopeStatementIsSelfConsistent.
- AC-2 (FR2): the Stop-hook bullet states the same classification as I.2.a
  and cites the classification table ->
  TestStopHookBulletCitesClassificationTable.
- AC-3 (FR4): I.2.a records, with its reason, that the hooks detect
  unlaunched solely from journal-event absence, never promising the
  `status != merged` protection only the orchestrator's own rule applies ->
  TestUnlaunchedDetectionDivergenceRecorded.
- AC-5 (FR3): `TestRecycledTaskIdRuleScopedToOrchestrator` is rewritten (name
  kept) into two independent group assertions derived from
  `tests/test_hook_classification_pin.py`'s parsed table -- the
  does-not-read group (floor 3) and the reads group (floor 1) -- each with
  its own non-vacuity guard, so a break on one side cannot mask on the
  other. Its hook names are never hardcoded here (NFR4): they come from the
  parsed table, imported, not restated.

Matcher -> negative-proof inventory added by task0001 (recycled-task-id-
contract; every matcher's negative proof runs against
PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE or PRE_CHANGE_STOP_HOOK_BULLET_SAMPLE,
verbatim excerpts of this task's own base commit
b28a7166e8dce876075fc550ada7fdd7027211fa):

- test_two_parties_phrase_present -> new wording ->
  test_two_parties_phrase_matcher_flags_absence_in_pre_change_wording
- test_contradictory_only_with_exception_construction_absent -> regression
  guard (absence of the removed construction) ->
  test_contradictory_construction_matcher_flags_the_pre_change_wording
- test_stop_hook_bullet_cites_classification_table -> new wording ->
  test_stop_hook_citation_matcher_flags_absence_in_pre_change_wording
- test_stop_hook_bullet_matches_i2a_classification -> new wording -> same
  proof above
- test_unlaunched_solely_from_absence_phrase_present -> new wording ->
  test_unlaunched_divergence_matchers_flag_absence_in_pre_change_wording
- test_narrower_than_orchestrator_rule_stated -> new wording -> same proof
  above
- test_reason_states_missed_first_launch_detection -> new wording -> same
  proof above (renamed by task0001 (divergence-fail-open-wording); see
  below)
- TestRecycledTaskIdRuleScopedToOrchestrator's group-placement tests -> new
  wording (group anchors) ->
  test_group_anchors_absent_in_pre_change_wording

task0001 (routeback-admissibility-exits) replaces I.2.a's unreachability
premise -- the one the trust-but-verify path falsifies -- with a premise
resting on Step I.2.c's new third gate conjunct (journal last event `merged`,
read from the journal alone, independent of the ancestor verification). The
paragraph's conclusion (the inheritance invariant and the failed-only
carve-out scoping) is retained verbatim, as are the in-flight sentence and
the unreachability slice anchors. Covers this task's own AC-2
(feature-docs/routeback-admissibility-exits/tasks/task0001.md):

Matcher -> negative-proof inventory added by task0001
(routeback-admissibility-exits; negative proofs run against
PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE, a verbatim excerpt of this task's
own base commit 9f5d7ae):

- test_new_premise_names_journal_last_event_conjunct -> new wording ->
  test_new_premise_matcher_flags_absence_in_pre_change_wording
- test_old_falsified_premise_absent -> regression guard (absence of the
  removed premise) -> same proof above (asserts the OLD phrase is present
  in the pre-change sample)
- test_inheritance_invariant_conclusion_survives -> re-grounded by task0003
  below -> test_inheritance_invariant_conclusion_matcher_flags_absence_in_pre_change_wording
- test_failed_only_carve_out_sentence_survives -> RETENTION matcher, no
  proof needed
- test_in_flight_sentence_survives -> RETENTION matcher, no proof needed
- test_unreachability_slice_anchors_survive -> RETENTION matcher, no proof
  needed

task0003 (routeback-admissibility-exits, verify round 2 / VF-1..VF-3)
re-grounds three matchers whose shared anchor -- "no retired task id can
leave a `merged` last event behind for a renumbered task to inherit" --
`tests/test_routeback_reset_scope_consistency.py` (outside the declared
change set) now asserts is ABSENT from I.2.a, having superseded it with a
recursion invariant of its own. `test_inheritance_invariant_conclusion_survives`
is re-grounded on INHERITANCE_INVARIANT_CONCLUSION_PHRASE, paired with a new
negative proof (same pre-change sample as task0001's premise proofs above).
The two retained-anchor guards in `TestPreChangeSampleGuards` move from that
superseded literal to CARVE_OUT_CORRECTLY_SCOPED_PHRASE -- present in both
pre-change samples, in the live I.2.a section, and never asserted absent by
any module outside the declared change set -- renamed
test_i2a_unreachability_tail_sample_retains_carve_out_scoped_anchor and
test_task0002_i2a_premise_sample_retains_carve_out_scoped_anchor
respectively (names kept describing what each now proves). Covers this
task's own AC-1..AC-6
(feature-docs/routeback-admissibility-exits/tasks/task0003.md).

task0017 (feature-docs/goal-vs-spec-divergence review round2 rework)
strengthens the premise `TestUnreachablePendingLaunchedCombination` cites:
`references/workflow-patch.md`'s re-planning task-id allocation rule now
also requires a re-planning `replace_all`'s `entries` to re-declare every
task id already registered in `workflow.yaml` (never drop one), on top of
the existing "never re-issue a retired id, allocate new ones above the
highest registered id" guarantee this class's tests already pin. This
module's own assertions are unaffected: they check only that
`implement-phase.md`'s citation contains the substring "allocation rule"
and omits "task0001"/"renumber" (`test_unreachability_sentence_cites_
allocation_rule`) -- a citation, not a restatement, so a stronger cited
rule does not change what is asserted here. `implement-phase.md` itself
belongs to task0020 this round and is not read as changed content by any
module this task owns (Test Notes: "Do not assert over ... implement-
phase.md from any module this task owns ... Document agreement across
the two tasks is a verify-phase item").

task0001 (divergence-fail-open-wording) rewords the I.2.a divergence
paragraph so it no longer calls the hooks' false-BLOCK behavior
"fail-open" -- it states the missed-first-launch rationale instead, names
the consecutive-block cap that bounds the false BLOCK, and adds two
phrases on I.2.b step 1's relationship to the divergence (its no-event
reconcile classification is also status-agnostic; `status != merged`
takes effect only as I.2.a's selection-time filter). A short matching note
is attached to I.2.b step 1 itself. Covers this task's own Acceptance
Criteria (feature-docs/divergence-fail-open-wording/tasks/task0001.md):

- AC-1 (FR1, NFR2): the divergence span (from
  UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE through AUTHORITATIVE_SOURCE_PHRASE)
  contains no "fail-open" substring and all four NFR2 phrases ->
  TestDivergenceSpanExcludesFailOpenWording.
- AC-2 (FR1): the span contains DIVERGENCE_REASON_PHRASE's new rationale
  value and FALSE_BLOCK_CAP_BOUND_PHRASE ->
  TestUnlaunchedDetectionDivergenceRecorded /
  TestDivergenceSpanExcludesFailOpenWording.
- AC-3 (FR2): the span contains RECONCILE_STATUS_AGNOSTIC_PHRASE and
  SELECTION_TIME_FILTER_PHRASE -> same classes.
- AC-4 (FR3): the I.2.b section contains
  I2B_NO_EVENT_STATUS_AGNOSTIC_NOTE_PHRASE and still contains "the
  recycled-task-id rule in I.2.a above" -> TestI2bStep1NoEventClassificationNote.
- AC-5 (FR4): PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE and
  PRE_CHANGE_I2B_STEP1_SAMPLE hold verbatim commit-4999893 samples, each
  guarded by a self-check, and negative-proofed against every AC-2/AC-3/
  AC-4 phrase above; the renamed
  test_reason_states_missed_first_launch_detection carries no "fail_open"
  / "fail-open" in its name, and the only remaining in-module reference to
  the old name is this docstring's historical note above -> TestPreChangeSampleGuards /
  TestValidationDetectsRegressions.
- AC-6 (FR5): covered by the existing test_plugin_version_parity in
  tests/test_check_plugin_invariants.py, not by a new test here (Test
  Notes).
- AC-7: the full suite (`python3 -m unittest discover -s tests`) stays
  green, including the pins this task does not touch (NFR1, the hook
  classification table and its anchor, the I.2.a Select line).

Matcher -> negative-proof inventory added by task0001
(divergence-fail-open-wording; every matcher's negative proof runs against
PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE or PRE_CHANGE_I2B_STEP1_SAMPLE,
verbatim excerpts of this task's own base commit
4999893afb381fd129b648a992c3a9222770597e):

- test_reason_states_missed_first_launch_detection -> new wording ->
  test_missed_first_launch_rationale_matcher_flags_absence_in_pre_change_divergence_wording
- test_false_block_bounded_by_consecutive_block_cap -> new wording ->
  test_cap_bound_matcher_flags_absence_in_pre_change_divergence_wording
- test_i2b_relationship_stated -> new wording ->
  test_i2b_relationship_matchers_flag_absence_in_pre_change_divergence_wording
- TestDivergenceSpanExcludesFailOpenWording.test_span_contains_no_fail_open_substring
  -> regression guard (absence of the removed term) -> proved directly by
  TestPreChangeSampleGuards.test_divergence_paragraph_sample_retains_old_fail_open_phrase,
  which asserts the OLD phrase IS present in the pre-change sample
- test_note_phrase_present (TestI2bStep1NoEventClassificationNote) -> new
  wording ->
  test_i2b_note_matcher_flags_absence_in_pre_change_i2b_wording

task0002 (prelaunch-inprogress-routeback) rewrites the I.2.a sentence that
opens "Given I.2.c's route-back precondition" so it no longer claims
`status: pending` combined with journal last event `launched` can never
arise: it states when the combination arises and that the in-flight rule
governs it. `test_unreachability_sentence_present`,
`test_unreachability_sentence_cites_allocation_rule` and
`test_unreachability_slice_anchors_survive` follow the wording: they anchor
on UNREACHABILITY_TERMINAL_PHRASE instead of "can never arise.". The
allocation-rule, no-`task0001` and no-"renumber" checks are kept. Every
pre-change sample constant and the tests that run on samples (including the
inline pre-change allocation-rule sample in `TestValidationDetectsRegressions`)
describe historical text and stay unchanged.
"""

import importlib.util
import re
import unittest
from pathlib import Path

# Sibling module owns the classification table's parser, per NFR4 -- one
# parser, one source of truth, never duplicated here. Loaded via an
# absolute path (matching tests/test_check_plugin_invariants.py's
# convention) rather than a bare import, so this module collects
# correctly regardless of invocation form (`python3 -m unittest
# tests.test_recycled_task_id_consistency` from the repo root, or
# `unittest discover -s tests`) instead of depending on tests/ being on
# sys.path. The registered module name is kept distinct from the real
# module name so it cannot collide with a discover-loaded copy.
_PIN_PATH = Path(__file__).resolve().parent / "test_hook_classification_pin.py"
_pin_spec = importlib.util.spec_from_file_location(
    "_hook_classification_pin", _PIN_PATH
)
hook_classification_pin = importlib.util.module_from_spec(_pin_spec)
_pin_spec.loader.exec_module(hook_classification_pin)

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
NEXT_SECTION_HEADING = "### Supporting cast"
STEP_I3_HEADING = "## Step I.3: Phase completion"

# The removed, journal-only write-back phrasing (TS-1 / AC-1).
OLD_JOURNAL_ONLY_PHRASE = "for every task whose last journal event is `failed`"

# TS-9's byte-identical literal, copied here per the task plan rather than
# imported from tests/test_implement_routeback_gate.py (that module is not
# imported and not modified). Brought to the post-change text by
# implement-failed-kind/task0002, then by orphaned-infra-resume/task0001:
# the batch second-failure abort now writes `failed_kind` by the
# abort-phase option's rule applied to every task reconciled `failed` at
# abort time (`infra` only when each such task failed from a journal
# `failed` event whose reason is `orphaned` or `stale-launched` and none
# carries the write-rejection marker, `decision` otherwise), and routes
# each value. orphaned-infra-resume/task0005 then widened the classified set
# to the union of the tasks reconciled `failed` and the tasks workflow.yaml
# reports as `status: failed`, and added the sentence saying the two members
# can diverge, so this literal holds the new bytes.
PRE_CHANGE_BATCH_MODE_PARAGRAPH = (
    "Batch mode (`references/batch-mode.md`'s Non-packet gates table,\n"
    "`implement.failed-task`): no AskUserQuestion —\n"
    "after the drain, auto-select **retry** ONCE per task (kept worktree, I.2.a\n"
    "resume guard). A task that fails a second time → **abort phase**: refresh\n"
    "the integration worktree, capture the tip, then set and commit the\n"
    "`implement` step's `status` to `failed`, together with `failed_kind`\n"
    "following the abort-phase option's rule above, applied to the union of\n"
    "every task whose Step I.2.b step 1 reconciled state is `failed` and\n"
    "every task that workflow.yaml reports as `status: failed`, at the moment\n"
    "the abort runs — via `commit-docs.sh` (no `create-plan` `needs_update`,\n"
    "no task status or notes write set, no worktree or branch cleanup — the\n"
    "terminal status write and its own commit are the ONLY side effect), then\n"
    "report and stop. The two members can diverge — Step I.2.b step 3 owns\n"
    "workflow.yaml's own `failed` write, cited here not restated — as the\n"
    "route-back write set above already uses the same union. The value is\n"
    "`infra` only when each such task's failure\n"
    "originates from a journal `failed` event whose reason is `orphaned` or\n"
    "`stale-launched` and no such task's `notes` begins with\n"
    "`report-name-write-rejected:`. Every other case writes `decision`: at\n"
    "least one such task with another reason, a last event other than\n"
    "`failed`, or no journal event, or with `notes` beginning with\n"
    "`report-name-write-rejected:`. No other signal is read. A `decision`\n"
    "value returns control via develop's stop condition 3, firing on the\n"
    "next Step B iteration reading `implement: failed`; the run's stop is\n"
    "bound as before, since `references/batch-terminal-line.md` already gives\n"
    "`implement-second-failure` precedence over `stop-condition-3`. An\n"
    "`infra` value is handled at that same iteration by the develop skill's\n"
    "automatic resume (`skills/develop/SKILL.md`, the auto-resume block),\n"
    "which resumes the phase below its cap and stops at the cap. The external\n"
    "service cuts a follow-up task only when the run stops.\n"
    "Route-back-to-planning is never\n"
    "taken automatically. Track the retry-consumed state per task in\n"
    "`tasks.{T}.notes`.\n"
    "\n"
)

# --- task0003 (D8): module-level constants for the eight new-wording
# matchers this task adds negative proofs for. Each constant is read by
# both its positive test above and its negative-proof test in
# TestValidationDetectsRegressions below -- the literal is never spelled
# twice (Contract 1 / AC-1).

# AC-1 (FR1) group: I.2.b step 3's reconciled-state write-back phrasing.
RECONCILED_STATE_PHRASE = "step 1 reconciled state is `failed`"

# AC-4 (FR4) group: the I.2.c rejected branch -- the path taken when the
# route-back gate does not hold. The gate's second source (Step I.2.b's
# last-event-per-task rule) is what a non-terminal journal last event
# trips, so that case reaches this branch and never reaches the write set.
REJECTED_PATH_MARKER = "When the gate does not hold"
IMPLEMENT_TERMINAL_FAILED_PHRASE = "sets the `implement` step's `status` to `failed`"
STOP_CONDITION_3_PHRASE = "stop condition 3"
ABORT_PHASE_TERMINAL_PHRASE = 'the same terminal as the "abort phase" option below'
NO_ROUTE_BACK_SIDE_EFFECT_PHRASE = (
    "There is no route-back write set, no worktree/branch cleanup and no "
    "route-back commit on this path"
)
ONLY_SIDE_EFFECT_PHRASE = (
    "the terminal status write and its own commit are the ONLY side effect"
)

# AC-5 (FR5) group: the I.2.a unreachability sentence's opening anchor.
UNREACHABILITY_OPENING_ANCHOR = "Given I.2.c's route-back precondition"
# prelaunch-inprogress-routeback/task0002: the sentence this anchor opens no
# longer ends "can never arise." -- it states when `status: pending` +
# journal last event `launched` arises and ends with this terminal phrase.
UNREACHABILITY_TERMINAL_PHRASE = (
    "the recycled-task-id carve-out above does not apply to it."
)

# AC-6 (FR6) group: the I.2.a scope sentence.
HOOK_FILENAMES = (
    "queue_launch_guard.py",
    "queue_stop_guard.py",
    "queue_failure_net.py",
    "queue_taskstop_net.py",
)
STATUS_NEVER_CONSULTED_PHRASE = "never consult `tasks.{T}.status`"
ORCHESTRATOR_ONLY_SCOPE_PHRASE = (
    "governs only the orchestrator's interpretation of the journal"
)

# --- task0003 (D8): pre-change wording samples, one per group, each a
# verbatim excerpt of em-workflow/references/implement-phase.md at the
# implement phase's base commit b73c6e69e4ee81519d0e6f7f8f6a03ec06b5db24
# (Contract 2). Not paraphrased, not reconstructed -- copied the same way
# TS-9's byte-identity literal was copied.

# AC-1 group sample: I.2.b step 3's write-back sentence, including its
# `merged` half (RETAINED anchor) and its report clause.
PRE_CHANGE_I2B_STEP3_WRITE_BACK_SAMPLE = (
    "set `tasks.{T}.status = merged` for every task verified\n"
    "   merged, `= failed` for every task whose last journal event is "
    "`failed`\n"
    "   or whose report is `failed`/malformed"
)

# AC-4 group sample: the I.2.c route-back bullet, from its opening gate
# sentence ("no task has status `merged`" -- RETAINED anchor) through the
# ordered workflow.yaml write set.
PRE_CHANGE_I2C_ROUTEBACK_SAMPLE = (
    "This automatic re-entry applies only when no task has status\n"
    "  `merged` — the absence of any `merged` task; the drain above has\n"
    "  already retired every `in_progress` sibling by this point. Refresh\n"
    "  the integration worktree first (`git -C \"$WT_ROOT/integration\"\n"
    "  reset --hard em-workflow/{feature}/integration`), then capture\n"
    "  `ROUTEBACK_TIP=$(git -C \"$WT_ROOT/integration\" rev-parse HEAD)`,\n"
    "  then make one ordered workflow.yaml write set: set `create-plan` to\n"
    "  `needs_update`, set the `implement` step back to `pending`, record\n"
    "  each failed task's failure reason (the implementer's report\n"
    "  `notes`) in `tasks.{T}.notes`, and set\n"
    "  **every** failed task's `tasks.{T}.status` back to `pending`"
)

# AC-5 group sample: the I.2.a recycled-task-id paragraph, from the
# normative statement through the retained in-flight sentence (RETAINED
# anchor).
PRE_CHANGE_I2A_RECYCLED_PARAGRAPH = (
    "Recycled task id: workflow.yaml's status wins over a stale journal "
    "event\n"
    "here — a task whose workflow.yaml `status` is `pending` while the\n"
    "journal's last event for that id is `failed` counts as "
    "**unlaunched**, not\n"
    "failed. This carve-out is deliberately scoped to `failed` only, to "
    "stay\n"
    "consistent with `queue_launch_guard.py`, which reads only the "
    "journal's\n"
    "last event (never workflow.yaml) and allows a post-`failed` launch "
    "as the\n"
    "legitimate retry path. A task whose journal last event is "
    "`launched` is\n"
    "always in-flight, regardless of workflow.yaml `status` — never "
    "reinterpret\n"
    "it as unlaunched, since the launch guard would deny that launch."
)

# AC-6 group sample: the same I.2.a paragraph -- it already named
# `queue_launch_guard.py` (RETAINED anchor) before the change.
PRE_CHANGE_I2A_HOOK_PARENTHETICAL_SAMPLE = PRE_CHANGE_I2A_RECYCLED_PARAGRAPH

# --- task0001 (abort-phase-terminal): the closing batch-mode paragraph's
# old status-without-a-write phrasing, captured before this task's edit
# landed -- needed for this task's own absence assertion's paired
# regression proof (AC-2). Distinct from PRE_CHANGE_BATCH_MODE_PARAGRAPH
# above, which this task updates to the POST-change bytes for TS-9's
# byte-pin check.
OLD_BATCH_MODE_STAYS_FAILED_REPORT_STOP_PHRASE = (
    "implement stays `failed`, report and stop"
)
OLD_BATCH_MODE_PARAGRAPH_BEFORE_ABORT_TERMINAL = (
    "Batch mode (`references/batch-mode.md`'s Non-packet gates table,\n"
    "`implement.failed-task`): no AskUserQuestion —\n"
    "after the drain, auto-select **retry** ONCE per task (kept worktree, I.2.a\n"
    "resume guard). A task that fails a second time → **abort phase** (implement\n"
    "stays `failed`, report and stop; the external service cuts a follow-up\n"
    "task). Route-back-to-planning is never taken automatically. Track the\n"
    "retry-consumed state per task in `tasks.{T}.notes`.\n"
    "\n"
)

# --- task0001 (recycled-task-id-contract): module-level constants for the
# new-wording matchers this task adds. Each is read by both its positive
# test above and its negative-proof test below -- the literal is never
# spelled twice (same Contract 1 pattern as task0003's block above).

# AC-1 (FR1) group: the recycled-task-id scope statement is now a single,
# self-consistent statement -- who applies the carve-out (two parties) and
# who does not (the other three), no "only X ... with an exception"
# construction.
TWO_PARTIES_PHRASE = (
    "is applied by two parties: the orchestrator's own interpretation of "
    "the journal (this rule), and the Stop hook, `queue_stop_guard.py`, "
    "which reads `tasks.{T}.status` and applies the identical carve-out "
    "itself"
)
CONTRADICTORY_CONSTRUCTION_PHRASE = (
    "governs only the orchestrator's interpretation of the journal, with "
    "one explicit exception"
)

# AC-5 (FR3) group: the two group-placement anchors the split assertions
# slice on. Hook NAMES are never hardcoded alongside these -- they come
# from the parsed classification table (NFR4).
DOES_NOT_READ_OPENING_ANCHOR = "The other three queue hooks —"
DOES_NOT_READ_CLOSING_PHRASE = "never consult `tasks.{T}.status`"
READS_OPENING_ANCHOR = "and the Stop hook,"
READS_CLOSING_PHRASE = "applies the identical carve-out itself"

# AC-2 (FR2) group: the Supporting cast Stop-hook bullet cites the
# classification table and states the same classification as I.2.a.
STOP_HOOK_TABLE_CITATION_PHRASE = (
    "Classification (hook classification table above): **reads** "
    "`tasks.{T}.status`"
)
STOP_HOOK_MATCHES_I2A_PHRASE = "matching I.2.a's classification exactly"

# AC-3 (FR4) group: the hooks' narrower unlaunched-detection rule, recorded
# with its reason.
UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE = (
    "detect a task as **unlaunched** solely from the absence of any "
    "journal event for that task id — never from `tasks.{T}.status`"
)
NARROWER_THAN_ORCHESTRATOR_PHRASE = (
    "narrower than the orchestrator's own selection rule above, which "
    "additionally excludes any task whose `status` reads `merged`"
)
NO_EQUIVALENT_EXCLUSION_PHRASE = "the hooks carry no equivalent exclusion"

# task0001 (divergence-fail-open-wording): DIVERGENCE_REASON_PHRASE's value
# is rewritten to state the rationale for treating a no-journal-event task
# as unlaunched (missed-first-launch detection) instead of calling the
# hooks' behavior "fail-open" -- the constant NAME is kept (it still
# describes the same role: the divergence paragraph's stated reason),
# per Conventions' naming rule.
DIVERGENCE_REASON_PHRASE = (
    "treating a task with no journal event at all as unlaunched is what "
    "detects a missed first launch"
)
AUTHORITATIVE_SOURCE_PHRASE = (
    "the orchestrator protocol above together with the I.2.a resume guard "
    "remain the authoritative source of task state"
)

# task0001 (divergence-fail-open-wording): the false-BLOCK consequence and
# its bound (design item 3) -- the consecutive-block cap value itself is
# NOT asserted here (out of scope, NFR1); only the bound's existence and
# the cap-exceeded fallback are pinned.
FALSE_BLOCK_CAP_BOUND_PHRASE = (
    "this false BLOCK is bounded by the consecutive-block cap (3), and "
    "once the cap is exceeded the hook emits a warning and lets the turn "
    "end"
)

# task0001 (divergence-fail-open-wording): the I.2.b step 1 relationship
# (design item 4) -- two independent phrases, one for the status-agnostic
# no-event reconcile classification and one for the selection-time filter,
# so a break in either half fails only that half's assertion.
RECONCILE_STATUS_AGNOSTIC_PHRASE = (
    "I.2.b step 1's reconcile also classifies a task with no journal "
    "event as unlaunched the same way, without consulting status"
)
SELECTION_TIME_FILTER_PHRASE = (
    "the `status != merged` exclusion takes effect as I.2.a's "
    "selection-time filter"
)

# task0001 (divergence-fail-open-wording): the FR3 note attached to I.2.b
# step 1's "no event → unlaunched" classification -- states the same
# status-agnostic scoping FR2 states in I.2.a's divergence paragraph, and
# names I.2.a's selection condition as where `status != merged` takes
# effect. Scoped to the no-event case only (SPEC A7): worded so it cannot
# be confused with the separate `failed` + `pending` recycled-task-id
# carve-out a few clauses later in the same step, which DOES read status.
I2B_NO_EVENT_STATUS_AGNOSTIC_NOTE_PHRASE = (
    "this no-event classification does not consult the `workflow.yaml` "
    "status; the `status != merged` exclusion is applied by I.2.a's "
    "selection condition"
)

# --- task0001 (recycled-task-id-contract): pre-change wording samples, each
# a verbatim excerpt of em-workflow/references/implement-phase.md at this
# task's own base commit b28a7166e8dce876075fc550ada7fdd7027211fa (Contract
# 2) -- not paraphrased, not reconstructed, copied the same way the other
# pre-change samples in this module were captured.

# The I.2.a scope-sentence tail this task replaced in full -- from the old
# "governs only ... with one explicit exception" sentence through the old
# "journal itself stays append-only" sentence. Used for both the AC-1 and
# the AC-3 negative proofs (AC-3's divergence wording is entirely new, so
# it is provably absent from this same pre-change tail).
PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE = (
    "This recycled-task-id rule governs only the orchestrator's\n"
    "interpretation of the journal, with one explicit exception:\n"
    "`queue_stop_guard.py` applies this same recycled-task-id carve-out "
    "itself\n"
    "(see the Stop-hook bullet under 'Supporting cast: journal, hooks, "
    "resume'\n"
    "below, which states the same classification). The other three "
    "hooks —\n"
    "`queue_launch_guard.py`,\n"
    "`queue_failure_net.py` and `queue_taskstop_net.py` — derive a task's "
    "state\n"
    "from the journal's last event alone and never consult "
    "`tasks.{T}.status`\n"
    "(see 'Supporting cast: journal, hooks, resume' below). The journal "
    "itself\n"
    "stays append-only (see Supporting cast below) — only the "
    "interpretation of\n"
    "its events is scoped by this rule."
)

# --- task0001 (divergence-fail-open-wording): pre-change wording samples,
# each a verbatim excerpt of em-workflow/references/implement-phase.md at
# this task's own base commit 4999893afb381fd129b648a992c3a9222770597e
# (Contract 2) -- not paraphrased, not reconstructed, copied the same way
# the other pre-change samples in this module were captured.

# The I.2.a divergence paragraph this task rewrites, copied verbatim (the
# whole paragraph, matching the task plan's line range 298-308 at that
# commit).
PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE = (
    "The other three queue hooks detect a task as **unlaunched** solely "
    "from the absence of\n"
    "any journal event for that task id — never from `tasks.{T}.status`.\n"
    "`queue_stop_guard.py` is the exception: as described above, it also "
    "reads\n"
    "`tasks.{T}.status` to apply the recycled-task-id carve-out that "
    "reclassifies\n"
    "a `failed` + `pending` task as unlaunched. This is\n"
    "narrower than the orchestrator's own selection rule above, which\n"
    "additionally excludes any task whose `status` reads `merged`; the "
    "hooks\n"
    "carry no equivalent exclusion. This divergence is recorded, not "
    "fixed: the\n"
    "hooks are fail-open nets, not authorities (see 'Supporting cast: "
    "journal,\n"
    "hooks, resume' below), and the orchestrator protocol above together "
    "with\n"
    "the I.2.a resume guard remain the authoritative source of task "
    "state."
)

# I.2.b step 1's reconcile bullet this task adds a note to, copied verbatim
# (matching the task plan's line range 465-471 at the same commit).
PRE_CHANGE_I2B_STEP1_SAMPLE = (
    "1. **Reconcile** — replay the journal (last-event-per-task rule: no "
    "event →\n"
    "   unlaunched; `launched` → in-flight; `merged` → merged; `failed` "
    "→\n"
    "   failed — except that a task whose journal last event is `failed` "
    "AND\n"
    "   whose workflow.yaml `status` is `pending` is unlaunched instead, "
    "the\n"
    "   recycled-task-id rule in I.2.a above; a `launched` last event is "
    "always\n"
    "   in-flight regardless of workflow.yaml `status`) and cross-check "
    "against\n"
    "   git actual state, trust-but-verify:"
)

# --- task0001 (routeback-admissibility-exits): module-level constants for
# the I.2.a unreachability premise replacement. Each is read by both its
# positive test and its negative-proof test below -- the literal is never
# spelled twice (same Contract 1 pattern as the blocks above).

# AC-2 group: the falsified premise this task removes (task0001's own
# pre-change wording, historical -- superseded again by task0002 below).
OLD_MERGED_UNDER_EITHER_SOURCE_PREMISE = (
    "Because route-back proceeds only when no task is `merged` under "
    "either source"
)
# AC-2 group / task0002 AC-6 (FR2, NFR3; TS-13): the current premise,
# rewritten again by task0002 (routeback-admissibility-exits, rework round
# 1) Site D to name its owning section explicitly (I.2.a is ABOVE I.2.c in
# the document, so the conjunct is "below", never "above") and to read as
# one premise with a single causal construction. Value updated by task0002
# -- constant NAME unchanged since it still describes the same property
# (the premise names the journal-last-event conjunct), per Conventions'
# naming rule.
NEW_JOURNAL_LAST_EVENT_PREMISE_PHRASE = (
    "Because Step I.2.c's route-back gate below blocks route-back "
    "whenever any task's journal last event is `merged`"
)
PREMISE_INDEPENDENT_OF_ANCESTOR_CHECK_PHRASE = "independent of the ancestor check"

# task0002 (routeback-admissibility-exits, rework round 1): the mis-citation
# task0001's OWN premise carried -- I.2.c is BELOW I.2.a, never "above" --
# and which task0002's Site D removes.
OLD_GATE_CONJUNCT_ABOVE_MISCITATION_PHRASE = (
    "the third route-back gate conjunct above"
)

# The Supporting cast Stop-hook bullet before this task's edit -- used for
# the AC-2 negative proof.
PRE_CHANGE_STOP_HOOK_BULLET_SAMPLE = (
    "- **Stop hook** (`queue_stop_guard.py`) — fires when the "
    "orchestrator's turn\n"
    "  ends. Replays the journal and workflow.yaml, applying the same\n"
    "  recycled-task-id carve-out as I.2.a above — a task whose journal "
    "last\n"
    "  event is `failed` and whose workflow.yaml `status` reads "
    "`pending`\n"
    "  reclassifies as unlaunched, not failed; if refillable slots and\n"
    "  unlaunched tasks exist and no task's reconciled state is "
    "`failed`, it\n"
    "  BLOCKS (exit 2) naming the tasks to launch — catching a forgotten "
    "refill\n"
    "  after a wake phase. A consecutive-block cap (3, tracked in a "
    "sidecar\n"
    "  next to the journal)\n"
    "  prevents it from wedging the session on unexpected state; "
    "exceeding the\n"
    "  cap yields a warning and lets the turn end. Does not write the "
    "journal."
)


# --- task0001 (routeback-admissibility-exits): pre-change wording sample,
# a verbatim excerpt of em-workflow/references/implement-phase.md at this
# task's own base commit 9f5d7ae (Contract 2) -- not paraphrased, not
# reconstructed, copied the same way the other pre-change samples in this
# module were captured. Spans from the unreachability slice's opening
# anchor through the falsified premise's conclusion, i.e. the whole
# sentence whose premise this task replaces.
PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE = (
    "Given I.2.c's\n"
    "route-back precondition below, which admits only tasks with a terminal\n"
    "journal last event, and the planner's `replace_all` renumbering from\n"
    "`task0001` that is the sole source of any recycled id, a re-numbered task\n"
    "can only ever inherit a retired id's terminal events — so workflow.yaml\n"
    "`status: pending` combined with journal last event `launched` can never\n"
    "arise. Because route-back proceeds only when no task is `merged` under\n"
    "either source (the widened I.2.c gate above), no retired task id can\n"
    "leave a `merged` last event behind for a renumbered task to inherit, so\n"
    "the recycled-task-id carve-out above stays correctly scoped to `failed`\n"
    "only."
)

# task0002 (routeback-admissibility-exits, rework round 1) Site D: this
# task's own pre-change wording sample, a verbatim excerpt of
# em-workflow/references/implement-phase.md at THIS task's own branch
# point (base commit f2fb87f) -- i.e. task0001's delivered premise, before
# this task's edit -- distinct from PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE
# above, which predates task0001's edit entirely and proves a different
# thing.
TASK0002_PRE_CHANGE_I2A_PREMISE_SAMPLE = (
    "arise. Because route-back proceeds only when no task's journal last event\n"
    "is `merged`, read from the journal directly, so the justification\n"
    "survives a failing ancestor check (the third route-back gate conjunct\n"
    "above), no retired task id can leave a `merged` last event behind for a\n"
    "renumbered task to inherit, so the recycled-task-id carve-out above stays\n"
    "correctly scoped to `failed` only."
)

# --- task0003 (routeback-admissibility-exits, verify round 2 / VF-1..VF-3):
# `tests/test_routeback_reset_scope_consistency.py` -- outside this
# feature's declared change set -- superseded the paragraph's old
# conclusion literal ("no retired task id can leave a `merged` last event
# behind for a renumbered task to inherit") with a recursion invariant of
# its own (that module's RECURSION_INVARIANT_PHRASE) and now asserts the
# old literal's ABSENCE from I.2.a (Pinned-literal registry, direction of a
# pin). The three matchers below that required the old literal are
# re-grounded on wording the live document actually carries.

# Site A (VF-1): the paragraph's conclusion, re-grounded on its own "can
# never carry an inherited merged journal last event" clause -- a
# deliberately narrower slice than the outside module's full
# RECURSION_INVARIANT_PHRASE (which additionally states the "no retired
# task id is ever re-issued" premise), so the two modules do not pin one
# identical byte string (Test Notes).
INHERITANCE_INVARIANT_CONCLUSION_PHRASE = (
    "a task whose workflow.yaml `status` is `pending` can never carry an "
    "inherited `merged` journal last event"
)

# Site B (VF-2, VF-3): both retained-anchor guards move to this anchor --
# present in both pre-change samples and in the live I.2.a section, and
# never asserted absent from I.2.a by any module outside the declared
# change set (unlike the old anchor, which that module now asserts
# absent).
CARVE_OUT_CORRECTLY_SCOPED_PHRASE = (
    "the recycled-task-id carve-out above stays correctly scoped to "
    "`failed` only"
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


def _i2b_section(text):
    start = text.index(I2B_HEADING, text.index(I2A_HEADING))
    end = text.index(I2C_HEADING, start)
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
    start = text.index(I2C_HEADING)
    end = text.index(NEXT_SECTION_HEADING, start)
    return text[start:end]


def _supporting_cast_section(text):
    start = text.index(NEXT_SECTION_HEADING)
    end = text.index(STEP_I3_HEADING, start)
    return text[start:end]


class TestWakePhaseWriteBackKeyedOffReconciledState(unittest.TestCase):
    """TS-1 / AC-1 (FR1): step 3's `failed` write-back names step 1's
    reconciled state; the journal-only phrasing is gone; the `merged` half
    and the report-is-`failed`/malformed clause survive."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2b_section(_read()))

    def test_reconciled_state_phrasing_present(self):
        self.assertIn(RECONCILED_STATE_PHRASE, self.section)

    def test_journal_only_phrasing_absent(self):
        self.assertNotIn(OLD_JOURNAL_ONLY_PHRASE, self.section)

    def test_merged_half_unchanged(self):
        self.assertIn(
            "set `tasks.{T}.status = merged` for every task verified merged",
            self.section,
        )

    def test_report_failed_or_malformed_clause_survives(self):
        self.assertIn("or whose report is `failed`/malformed", self.section)


class TestRecycledTaskIdRuleStaysSingleSource(unittest.TestCase):
    """TS-2 / AC-2 (FR2): I.2.a keeps the sole normative statement; I.2.b
    step 1 keeps its citation of it unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.i2a = _normalize_ws(_i2a_section(cls.text))
        cls.i2b = _normalize_ws(_i2b_section(cls.text))

    def test_i2a_normative_statement_present(self):
        self.assertIn(
            "Recycled task id: workflow.yaml's status wins over a stale "
            "journal event here",
            self.i2a,
        )

    def test_i2b_step1_citation_present(self):
        self.assertIn("the recycled-task-id rule in I.2.a above", self.i2b)


class TestRouteBackPreconditionRequiresTerminalEvent(unittest.TestCase):
    """TS-3 / AC-3 (FR3): the precondition names a terminal journal last
    event with both `merged` and `failed`, positioned before the ordered
    write set; the existing "no task has status `merged`" gate survives."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))

    def test_precondition_names_terminal_event_with_merged_and_failed(self):
        self.assertIn(
            "terminal journal last event (`merged` or `failed`)", self.section
        )

    def test_precondition_precedes_ordered_write_set(self):
        precondition_idx = self.section.index(
            "terminal journal last event (`merged` or `failed`)"
        )
        write_set_idx = self.section.index("`create-plan` to `needs_update`")
        self.assertLess(precondition_idx, write_set_idx)

    def test_existing_merged_gate_survives(self):
        self.assertIn("no task has status `merged`", self.section)


class TestNonTerminalEventMakesRouteBackInapplicable(unittest.TestCase):
    """TS-4 / AC-4 (FR4): a non-terminal journal last event makes
    route-back inapplicable -- it trips the gate's second source (Step
    I.2.b's last-event-per-task rule), so control lands on the rejected
    path: `implement` is written to `failed` as that path's single write
    and control returns via develop's stop condition 3 / "abort phase";
    no "rework" or "append" anywhere in I.2.c."""

    @classmethod
    def setUpClass(cls):
        cls.raw_section = _i2c_section(_read())
        cls.section = _normalize_ws(cls.raw_section)

    def test_rejected_path_writes_implement_failed(self):
        self.assertIn(REJECTED_PATH_MARKER, self.section)
        self.assertIn(IMPLEMENT_TERMINAL_FAILED_PHRASE, self.section)

    def test_rejected_path_cites_stop_condition_3_and_abort_phase(self):
        # Anchor on the rejected-path opening (new text) so this proves
        # the NEW branch cites stop condition 3 / abort phase, not merely
        # that the pre-existing merged-task branch already did.
        idx = self.section.index(REJECTED_PATH_MARKER)
        branch = self.section[idx:]
        self.assertIn(STOP_CONDITION_3_PHRASE, branch)
        self.assertIn(ABORT_PHASE_TERMINAL_PHRASE, branch)

    def test_rejected_path_names_no_partial_write(self):
        self.assertIn(NO_ROUTE_BACK_SIDE_EFFECT_PHRASE, self.section)
        self.assertIn(ONLY_SIDE_EFFECT_PHRASE, self.section)

    def test_no_rework_or_append_anywhere_in_i2c(self):
        self.assertNotIn("rework", self.section)
        self.assertNotIn("append", self.section)


class TestUnreachablePendingLaunchedCombination(unittest.TestCase):
    """TS-5 / AC-5 (FR5): the unreachability sentence mentions the
    re-planning `replace_all`'s allocation-rule guarantee together with
    `launched` and `pending`; the retained in-flight sentence survives.

    prelaunch-inprogress-routeback/task0002: the sentence no longer claims
    `status: pending` combined with journal last event `launched` can never
    arise; it states when that combination arises and ends at
    UNREACHABILITY_TERMINAL_PHRASE. The slice and its content checks below
    follow that terminal phrase; they still pin the `replace_all` /
    `launched` / `pending` tokens and the allocation-rule citation.

    task0013 (goal-vs-spec-divergence, review round 1 rework) replaces the
    sentence's premise: it no longer bases the reasoning on the planner's
    `replace_all` "renumbering tasks from `task0001`" (false once the
    SPEC-change transition can reach re-planning with `merged` tasks
    present, without going through I.2.c's own gate at all). The premise is
    now `references/workflow-patch.md`'s re-planning task-id allocation
    rule -- cited, never restated -- so the old renumbering wording must
    not resurface."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2a_section(_read()))

    def test_unreachability_sentence_present(self):
        idx = self.section.index(UNREACHABILITY_OPENING_ANCHOR)
        end = self.section.index(UNREACHABILITY_TERMINAL_PHRASE, idx) + len(
            UNREACHABILITY_TERMINAL_PHRASE
        )
        sentence = self.section[idx:end]
        self.assertIn("replace_all", sentence)
        self.assertIn("launched", sentence)
        self.assertIn("pending", sentence)

    def test_unreachability_sentence_cites_allocation_rule(self):
        idx = self.section.index(UNREACHABILITY_OPENING_ANCHOR)
        end = self.section.index(UNREACHABILITY_TERMINAL_PHRASE, idx) + len(
            UNREACHABILITY_TERMINAL_PHRASE
        )
        sentence = self.section[idx:end]
        self.assertIn("allocation rule", sentence)
        self.assertNotIn("task0001", sentence)
        self.assertNotIn("renumber", sentence)

    def test_old_renumbering_premise_absent_from_i2a(self):
        self.assertNotIn(
            "the planner's `replace_all` re-numbers tasks from", self.section
        )
        self.assertNotIn("task0001", self.section)

    def test_retained_in_flight_sentence_survives(self):
        self.assertIn(
            "A task whose journal last event is `launched` is always "
            "in-flight, regardless of workflow.yaml `status`",
            self.section,
        )


class TestRecycledTaskIdRuleScopedToOrchestrator(unittest.TestCase):
    """TS-6 / AC-5 (FR3, recycled-task-id-contract task0001): the two hook
    groups -- does-not-read and reads -- are each derived from
    `test_hook_classification_pin.py`'s parsed classification table and
    asserted in their OWN independent group assertion, so a break in
    either group's I.2.a wording fails only that group's assertion, never
    the other's. Each group asserts its own non-emptiness FIRST (floor of
    three for does-not-read, one for reads -- FR3's own wording) so an
    emptied group cannot make the loop vacuously pass. Hook names are never
    hardcoded here (NFR4): they come from the parsed table.

    Retains the pre-existing "never read workflow.yaml" absence guard
    (unrelated to the split, still a valid regression guard)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.i2a = _normalize_ws(_i2a_section(cls.text))
        rows = hook_classification_pin.parse_classification_table()
        cls.does_not_read_group = sorted(
            Path(path).name
            for path, classification in rows
            if classification == hook_classification_pin.DOES_NOT_READ_STATUS
        )
        cls.reads_group = sorted(
            Path(path).name
            for path, classification in rows
            if classification == hook_classification_pin.READS_STATUS
        )

    def test_does_not_read_group_is_non_empty(self):
        self.assertGreaterEqual(len(self.does_not_read_group), 3)

    def test_does_not_read_group_placed_correctly_in_i2a(self):
        start = self.i2a.index(DOES_NOT_READ_OPENING_ANCHOR)
        end = self.i2a.index(DOES_NOT_READ_CLOSING_PHRASE, start) + len(
            DOES_NOT_READ_CLOSING_PHRASE
        )
        slice_ = self.i2a[start:end]
        for hook in self.does_not_read_group:
            self.assertIn(f"`{hook}`", slice_)

    def test_reads_group_is_non_empty(self):
        self.assertGreaterEqual(len(self.reads_group), 1)

    def test_reads_group_placed_correctly_in_i2a(self):
        start = self.i2a.index(READS_OPENING_ANCHOR)
        end = self.i2a.index(READS_CLOSING_PHRASE, start) + len(
            READS_CLOSING_PHRASE
        )
        slice_ = self.i2a[start:end]
        for hook in self.reads_group:
            self.assertIn(f"`{hook}`", slice_)

    def test_no_never_reads_workflow_yaml_claim_anywhere(self):
        self.assertNotIn("never read workflow.yaml", self.text)
        self.assertNotIn("never reads workflow.yaml", self.text)


class TestI2aScopeStatementIsSelfConsistent(unittest.TestCase):
    """AC-1 (FR1, recycled-task-id-contract task0001): the recycled-task-id
    scope statement in I.2.a is a single, self-consistent statement -- it
    names who applies the carve-out (the orchestrator and the Stop hook)
    and who does not (the other three queue hooks), and contains no
    "only X ... with an exception that contradicts X" construction."""

    @classmethod
    def setUpClass(cls):
        cls.i2a = _normalize_ws(_i2a_section(_read()))

    def test_two_parties_phrase_present(self):
        self.assertIn(TWO_PARTIES_PHRASE, self.i2a)

    def test_contradictory_only_with_exception_construction_absent(self):
        self.assertNotIn(CONTRADICTORY_CONSTRUCTION_PHRASE, self.i2a)
        self.assertNotIn("governs only", self.i2a)


class TestI2aUnreachabilityPremiseRestsOnJournalLastEventConjunct(
    unittest.TestCase
):
    """AC-2 (FR2; TS-3, task0001 routeback-admissibility-exits), rewritten
    again by task0002 (routeback-admissibility-exits, rework round 1) Site
    D / AC-6 (FR2, NFR3; TS-13): the I.2.a premise names Step I.2.c (the
    owning section of the gate conjunct) explicitly, states its position
    correctly (I.2.c is below I.2.a, never "above"), and reads as one
    premise with a single causal construction. The paragraph's conclusion
    (the inheritance invariant and the failed-only carve-out scoping), the
    in-flight sentence and the unreachability slice anchors (the opening
    anchor and UNREACHABILITY_TERMINAL_PHRASE) all survive.

    task0003 (routeback-admissibility-exits, verify round 2 / VF-1):
    `test_inheritance_invariant_conclusion_survives` is re-grounded --
    `tests/test_routeback_reset_scope_consistency.py` (outside this
    feature's declared change set) superseded the old conclusion literal
    with a recursion invariant of its own and now asserts the old
    literal's ABSENCE from I.2.a, so this test asserts the live document's
    own "can never carry an inherited merged journal last event" clause
    instead (INHERITANCE_INVARIANT_CONCLUSION_PHRASE), never the outside
    module's full RECURSION_INVARIANT_PHRASE literal verbatim."""

    @classmethod
    def setUpClass(cls):
        cls.i2a = _normalize_ws(_i2a_section(_read()))

    def test_old_falsified_premise_absent(self):
        # Historical regression guard (task0001's own removed premise).
        self.assertNotIn(OLD_MERGED_UNDER_EITHER_SOURCE_PREMISE, self.i2a)

    def test_new_premise_names_journal_last_event_conjunct(self):
        self.assertIn(NEW_JOURNAL_LAST_EVENT_PREMISE_PHRASE, self.i2a)
        self.assertIn(PREMISE_INDEPENDENT_OF_ANCESTOR_CHECK_PHRASE, self.i2a)

    def test_old_gate_conjunct_above_miscitation_absent(self):
        # task0002 AC-6: the pre-change premise sentence (which cited the
        # gate conjunct as "above", though I.2.c is below I.2.a) is absent.
        self.assertNotIn(OLD_GATE_CONJUNCT_ABOVE_MISCITATION_PHRASE, self.i2a)

    def test_premise_has_single_causal_construction(self):
        # task0002 AC-6: one "Because" paired with exactly one "so" -- the
        # doubled causal construction ("Because ..., so ..., ... so ...")
        # task0001 left behind is gone.
        start = self.i2a.index(NEW_JOURNAL_LAST_EVENT_PREMISE_PHRASE)
        end = self.i2a.index(
            "correctly scoped to `failed` only.", start
        ) + len("correctly scoped to `failed` only.")
        sentence = self.i2a[start:end]
        self.assertEqual(sentence.count("Because "), 1)
        self.assertEqual(sentence.count(" so "), 1)

    def test_inheritance_invariant_conclusion_survives(self):
        self.assertIn(INHERITANCE_INVARIANT_CONCLUSION_PHRASE, self.i2a)

    def test_failed_only_carve_out_sentence_survives(self):
        self.assertIn(CARVE_OUT_CORRECTLY_SCOPED_PHRASE, self.i2a)
        self.assertIn(
            "This carve-out is deliberately scoped to `failed` only",
            self.i2a,
        )

    def test_in_flight_sentence_survives(self):
        self.assertIn(
            "A task whose journal last event is `launched` is always "
            "in-flight, regardless of workflow.yaml `status`",
            self.i2a,
        )

    def test_unreachability_slice_anchors_survive(self):
        self.assertIn(UNREACHABILITY_OPENING_ANCHOR, self.i2a)
        self.assertIn(UNREACHABILITY_TERMINAL_PHRASE, self.i2a)


class TestStopHookBulletCitesClassificationTable(unittest.TestCase):
    """AC-2 (FR2, recycled-task-id-contract task0001): the Stop-hook bullet
    under 'Supporting cast: journal, hooks, resume' states the same
    classification as I.2.a and cites the classification table."""

    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.supporting_cast = _normalize_ws(_supporting_cast_section(text))
        cls.i2a = _normalize_ws(_i2a_section(text))

    def test_stop_hook_bullet_cites_classification_table(self):
        self.assertIn(STOP_HOOK_TABLE_CITATION_PHRASE, self.supporting_cast)

    def test_stop_hook_bullet_matches_i2a_classification(self):
        self.assertIn(STOP_HOOK_MATCHES_I2A_PHRASE, self.supporting_cast)
        # Both sites assert the identical classification value for this
        # hook -- read from the fixed vocabulary, never restated (NFR4).
        self.assertIn(
            hook_classification_pin.READS_STATUS, self.supporting_cast
        )
        self.assertIn(hook_classification_pin.READS_STATUS, self.i2a)


class TestUnlaunchedDetectionDivergenceRecorded(unittest.TestCase):
    """AC-3 (FR4, recycled-task-id-contract task0001): I.2.a states, with
    its reason, that the hooks treat a task as unlaunched solely from the
    absence of a journal event for that id, and nowhere promises the
    `status != merged` protection that only the orchestrator's own
    selection rule applies.

    task0001 (divergence-fail-open-wording): the reason is no longer
    "the hooks are fail-open nets, not authorities" (AC-1, AC-2) -- it
    states the missed-first-launch rationale and the false-BLOCK
    consecutive-block-cap bound instead, and gains two more pinned phrases
    on I.2.b step 1's relationship to this rule (AC-3)."""

    @classmethod
    def setUpClass(cls):
        cls.i2a = _normalize_ws(_i2a_section(_read()))

    def test_unlaunched_solely_from_absence_phrase_present(self):
        self.assertIn(UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE, self.i2a)

    def test_narrower_than_orchestrator_rule_stated(self):
        self.assertIn(NARROWER_THAN_ORCHESTRATOR_PHRASE, self.i2a)
        self.assertIn(NO_EQUIVALENT_EXCLUSION_PHRASE, self.i2a)

    def test_reason_states_missed_first_launch_detection(self):
        self.assertIn(DIVERGENCE_REASON_PHRASE, self.i2a)
        self.assertIn(AUTHORITATIVE_SOURCE_PHRASE, self.i2a)

    def test_false_block_bounded_by_consecutive_block_cap(self):
        self.assertIn(FALSE_BLOCK_CAP_BOUND_PHRASE, self.i2a)

    def test_i2b_relationship_stated(self):
        self.assertIn(RECONCILE_STATUS_AGNOSTIC_PHRASE, self.i2a)
        self.assertIn(SELECTION_TIME_FILTER_PHRASE, self.i2a)


class TestDivergenceSpanExcludesFailOpenWording(unittest.TestCase):
    """AC-1, AC-2, AC-3 (task0001, divergence-fail-open-wording): within the
    whitespace-normalized I.2.a section, the divergence span -- from the
    start of UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE through the end of
    AUTHORITATIVE_SOURCE_PHRASE -- contains no "fail-open" substring, and
    every phrase pinned for the new rationale, the cap bound and the I.2.b
    relationship lies inside it (not merely somewhere in I.2.a). The check
    is limited to this span, not the whole document, because the
    Supporting cast section keeps "All of the hooks above are fail-open
    nets, not authorities" verbatim (NFR1, out of scope; SPEC A4/A8)."""

    @classmethod
    def setUpClass(cls):
        i2a = _normalize_ws(_i2a_section(_read()))
        start = i2a.index(UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE)
        end = i2a.index(AUTHORITATIVE_SOURCE_PHRASE, start) + len(
            AUTHORITATIVE_SOURCE_PHRASE
        )
        cls.span = i2a[start:end]

    def test_span_contains_no_fail_open_substring(self):
        self.assertNotIn("fail-open", self.span)

    def test_span_contains_nfr2_phrases(self):
        for phrase in (
            UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE,
            NARROWER_THAN_ORCHESTRATOR_PHRASE,
            NO_EQUIVALENT_EXCLUSION_PHRASE,
            AUTHORITATIVE_SOURCE_PHRASE,
        ):
            self.assertIn(phrase, self.span)

    def test_span_contains_new_rationale_and_cap_bound(self):
        self.assertIn(DIVERGENCE_REASON_PHRASE, self.span)
        self.assertIn(FALSE_BLOCK_CAP_BOUND_PHRASE, self.span)

    def test_span_contains_i2b_relationship_phrases(self):
        self.assertIn(RECONCILE_STATUS_AGNOSTIC_PHRASE, self.span)
        self.assertIn(SELECTION_TIME_FILTER_PHRASE, self.span)


class TestI2bStep1NoEventClassificationNote(unittest.TestCase):
    """AC-4 (FR3, task0001 divergence-fail-open-wording): I.2.b step 1's
    "no event → unlaunched" classification carries a note stating it does
    not consult the workflow.yaml status and that the `status != merged`
    exclusion is applied by I.2.a's selection condition; the pre-existing
    citation of the recycled-task-id rule (for the SEPARATE `failed` +
    `pending` carve-out clause) survives verbatim."""

    @classmethod
    def setUpClass(cls):
        cls.i2b = _normalize_ws(_i2b_section(_read()))

    def test_note_phrase_present(self):
        self.assertIn(I2B_NO_EVENT_STATUS_AGNOSTIC_NOTE_PHRASE, self.i2b)

    def test_recycled_task_id_citation_survives(self):
        self.assertIn("the recycled-task-id rule in I.2.a above", self.i2b)


class TestProtectedRawLiteralsSurvive(unittest.TestCase):
    """TS-7: both line-wrap-sensitive literals of IMPLEMENTATION.md D3 are
    present in the raw (un-normalized) text, with the Step I.0 one
    occurring earlier in the file than the Step I.2.a one."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_step_i2a_select_literal_survives(self):
        literal = (
            "`tasks.*.status`. Select\n"
            "unlaunched tasks (no journal event yet and `status != merged`, "
            "ascending"
        )
        self.assertIn(
            literal,
            self.text,
            "Step I.2.a's `Select` / `unlaunched tasks (...) ascending` "
            "line-wrap literal was reflowed",
        )

    def test_step_i0_pending_literal_survives(self):
        literal = 'in `tasks` whose\n   `status == pending`'
        self.assertIn(
            literal,
            self.text,
            "Step I.0's `require at least one task in `tasks` whose` / "
            "`status == pending` line-wrap literal was reflowed",
        )

    def test_step_i0_literal_precedes_step_i2a_literal(self):
        i0_idx = self.text.index('in `tasks` whose\n   `status == pending`')
        i2a_idx = self.text.index(
            "`tasks.*.status`. Select\nunlaunched tasks (no journal event "
            "yet and `status != merged`, ascending"
        )
        self.assertLess(i0_idx, i2a_idx)


class TestWakePhaseCommitLiteralSurvives(unittest.TestCase):
    """TS-8: the I.2.b step 3 commit literal survives with its exact
    newline and three-space continuation indent."""

    def test_commit_literal_survives(self):
        literal = (
            '`commit-docs.sh {integration_worktree} "docs({feature}): '
            "implement wake\n"
            '   phase reconcile" "$RECONCILE_TIP"`'
        )
        self.assertIn(
            literal,
            _read(),
            "I.2.b step 3's commit-docs.sh line-wrap literal was reflowed",
        )


class TestI2cHeadingAndBatchModeParagraphByteIdentical(unittest.TestCase):
    """TS-9: the I.2.c heading is byte-identical, and the batch-mode
    paragraph is still the byte-identical tail of the I.2.c section."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_heading_is_byte_identical(self):
        idx = self.text.index(I2C_HEADING)
        self.assertEqual(self.text[idx: idx + len(I2C_HEADING)], I2C_HEADING)

    def test_batch_mode_paragraph_is_byte_identical_tail(self):
        section = _i2c_section(self.text)
        start = section.index("Batch mode (`references/batch-mode.md`")
        actual = _without_same_cause_paragraph(section[start:])
        self.assertEqual(actual, PRE_CHANGE_BATCH_MODE_PARAGRAPH)


class TestBatchModeParagraphRestatesSC1Terminal(unittest.TestCase):
    """AC-2 (task0001, abort-phase-terminal) / FR2: the closing batch-mode
    paragraph describes the same refresh / `implement: failed` write /
    `commit-docs.sh` / report sequence as the rejected path and the
    abort-phase option, still names the Non-packet gates table and
    `implement.failed-task`, no longer contains the old
    status-without-a-write phrasing, and -- on the raw text -- is still
    the section's final content before `### Supporting cast`."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.raw_section = _i2c_section(cls.text)
        cls.section = _normalize_ws(cls.raw_section)
        cls.paragraph = cls.section[
            cls.section.index("Batch mode (`references/batch-mode.md`") :
        ]

    def test_names_non_packet_gates_table_and_gate_id(self):
        self.assertIn("Non-packet gates table", self.paragraph)
        self.assertIn("`implement.failed-task`", self.paragraph)

    def test_states_refresh(self):
        self.assertIn("refresh the integration worktree", self.paragraph)

    def test_states_implement_failed_write_via_commit_docs_sh(self):
        # implement-failed-kind/task0002 inserts the `failed_kind` clause
        # between the `status` write and the `commit-docs.sh` mention, so
        # the two halves are asserted separately rather than as one
        # contiguous literal.
        self.assertIn(
            "set and commit the `implement` step's `status` to `failed`",
            self.paragraph,
        )
        self.assertIn("via `commit-docs.sh`", self.paragraph)

    def test_states_report_and_stop(self):
        self.assertIn("report and stop", self.paragraph)

    def test_old_stays_failed_report_and_stop_phrase_absent(self):
        self.assertNotIn(
            OLD_BATCH_MODE_STAYS_FAILED_REPORT_STOP_PHRASE, self.section
        )

    def test_paragraph_still_final_content_before_supporting_cast(self):
        idx = self.text.index(NEXT_SECTION_HEADING)
        tail_before_heading = _without_same_cause_paragraph(self.text[:idx])
        # exactly one blank line separates the paragraph's end from the
        # next heading -- i.e. the raw text ends "...notes`.\n\n" right
        # before "### Supporting cast".
        self.assertTrue(
            tail_before_heading.endswith("`tasks.{T}.notes`.\n\n")
        )

    def test_retains_auto_retry_once_per_task_rule(self):
        self.assertIn("auto-select **retry** ONCE per task", self.paragraph)

    def test_retains_route_back_never_automatic(self):
        self.assertIn(
            "Route-back-to-planning is never taken automatically",
            self.paragraph,
        )

    def test_retains_retry_consumed_state_note(self):
        self.assertIn(
            "Track the retry-consumed state per task in `tasks.{T}.notes`",
            self.paragraph,
        )


class TestI2cOrderings(unittest.TestCase):
    """TS-10: normalized I.2.c orderings survive -- first `tasks.{T}.status`
    has `pending` within 60 characters; the four write tokens precede
    `git worktree move` (merged-task-branch-cleanup/task0001: the cleanup
    sets the tasks aside, formerly `git worktree remove --force`); the first
    `commit-docs.sh` precedes
    cleanup, which precedes `End the phase with a`. The commit-before-
    cleanup order is owned by I.2.c itself: an unexpected non-zero exit at
    the route-back commit must not leave the write set uncommitted with
    worktrees already deleted."""

    @classmethod
    def setUpClass(cls):
        cls.section = _normalize_ws(_i2c_section(_read()))

    def test_first_tasks_status_has_pending_within_60_chars(self):
        idx = self.section.index("tasks.{T}.status")
        window = self.section[idx: idx + 60]
        self.assertIn("pending", window)

    def test_write_tokens_precede_cleanup(self):
        cleanup_idx = self.section.index("git worktree move")
        for token in (
            "`create-plan` to `needs_update`",
            "`implement` step back to `pending`",
            "`tasks.{T}.status` back to `pending`",
            "`tasks.{T}.notes`",
        ):
            self.assertLess(self.section.index(token), cleanup_idx)

    def test_commit_precedes_cleanup_precedes_end_of_phase_report(self):
        cleanup_idx = self.section.index("git worktree move")
        commit_idx = self.section.index("commit-docs.sh")
        report_idx = self.section.index("End the phase with a")
        self.assertLess(commit_idx, cleanup_idx)
        self.assertLess(cleanup_idx, report_idx)


class TestValidationDetectsRegressions(unittest.TestCase):
    """Proof that the checks above fail meaningfully, per the tdd-testing
    discipline (a test that can never fail is not a test) -- one
    negative-proof per new matcher, demonstrated against pre-change (or
    hypothetically-bad) wording samples."""

    def test_journal_only_phrase_matcher_flags_the_pre_change_wording(self):
        sample = (
            "set `tasks.{T}.status = merged` for every task verified "
            "merged, `= failed` for every task whose last journal event "
            "is `failed` or whose report is `failed`/malformed"
        )
        self.assertIn(OLD_JOURNAL_ONLY_PHRASE, sample)

    def test_never_reads_workflow_yaml_matcher_flags_the_bad_wording(self):
        sample = (
            "these hooks derive a task's state from the journal alone "
            "and never read workflow.yaml"
        )
        self.assertIn("never read workflow.yaml", sample)

    def test_precondition_matcher_flags_absence_in_pre_change_wording(self):
        # The I.2.c route-back bullet's opening, as it read before this
        # task's edit -- no terminal-journal-event precondition anywhere.
        sample = _normalize_ws(
            "This automatic re-entry applies only when no task has status "
            "`merged` — the absence of any `merged` task; the drain above "
            "has already retired every `in_progress` sibling by this "
            "point. Refresh the integration worktree first (`git -C "
            '"$WT_ROOT/integration" reset --hard '
            "em-workflow/{feature}/integration`), then capture..."
        )
        self.assertNotIn("terminal journal last event", sample)

    def test_rework_append_matcher_flags_the_bad_wording(self):
        sample = "the failed task is queued for rework before the next retry"
        self.assertIn("rework", sample)
        other_sample = "the failure reason is appended to the report"
        self.assertIn("append", other_sample)

    def test_allocation_rule_citation_matcher_flags_the_pre_change_wording(
        self,
    ):
        # task0013 (goal-vs-spec-divergence): the pre-change "Reason:"
        # sentence, verbatim, before this task's edit landed -- no
        # allocation-rule citation, only the renumbering premise this task
        # replaces.
        sample = _normalize_ws(
            "Reason: I.2.c's route back to planning is the only writer "
            "that resets a task's status to `pending`, and the planner's "
            "`replace_all` re-numbers tasks from `task0001`, so the "
            "`pending` + `failed` combination only ever arises when a "
            "re-planned task inherited a retired id's journal events. "
            "Given I.2.c's route-back precondition below, which admits "
            "only tasks with a terminal journal last event, and the "
            "planner's `replace_all` renumbering from `task0001` that is "
            "the sole source of any recycled id, a re-numbered task can "
            "only ever inherit a retired id's terminal events — so "
            "workflow.yaml `status: pending` combined with journal last "
            "event `launched` can never arise."
        )
        self.assertIn("task0001", sample)
        self.assertNotIn("allocation rule", sample)

    # --- task0003 (D8 / TS-14 / SC-6): negative proofs for the eight
    # matchers that assert NEW post-change wording and previously had no
    # proof they would flag the pre-change document.

    def test_reconciled_state_phrase_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP3_WRITE_BACK_SAMPLE)
        self.assertNotIn(RECONCILED_STATE_PHRASE, sample)

    def test_rejected_path_marker_and_implement_failed_flag_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2C_ROUTEBACK_SAMPLE)
        self.assertNotIn(REJECTED_PATH_MARKER, sample)
        self.assertNotIn(IMPLEMENT_TERMINAL_FAILED_PHRASE, sample)

    def test_rejected_path_anchored_slice_cannot_be_taken_on_pre_change_wording(
        self,
    ):
        # The matcher slices the section from the rejected-path marker
        # onward before checking "stop condition 3" / the abort-phase
        # terminal phrase. On the pre-change sample the marker is absent,
        # so that slice cannot be taken at all -- proving the surviving
        # "abort phase" mention elsewhere in the pre-change document could
        # not satisfy this matcher (it never reaches that check).
        sample = _normalize_ws(PRE_CHANGE_I2C_ROUTEBACK_SAMPLE)
        with self.assertRaises(ValueError):
            sample.index(REJECTED_PATH_MARKER)

    def test_no_partial_write_phrases_matcher_flags_pre_change_wording(self):
        sample = _normalize_ws(PRE_CHANGE_I2C_ROUTEBACK_SAMPLE)
        self.assertNotIn(NO_ROUTE_BACK_SIDE_EFFECT_PHRASE, sample)
        self.assertNotIn(ONLY_SIDE_EFFECT_PHRASE, sample)

    def test_unreachability_opening_anchor_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        # The matcher slices from this opening anchor to a closing anchor
        # before checking the three tokens. Those tokens (`launched`,
        # `pending`) DO occur elsewhere in the pre-change paragraph, so
        # proving the matcher flags the pre-change wording must be about
        # the slice anchor, not the tokens: the opening anchor is absent,
        # so the slice -- and therefore the matcher -- cannot be formed.
        sample = _normalize_ws(PRE_CHANGE_I2A_RECYCLED_PARAGRAPH)
        with self.assertRaises(ValueError):
            sample.index(UNREACHABILITY_OPENING_ANCHOR)

    def test_four_hooks_conjunction_matcher_fails_on_pre_change_wording(self):
        # The matcher is a conjunction over all four hook names. The
        # pre-change paragraph already named the first one, so the proof
        # must show the conjunction fails because of the other three --
        # not assert that all four are absent (that would be false).
        sample = _normalize_ws(PRE_CHANGE_I2A_HOOK_PARENTHETICAL_SAMPLE)
        self.assertIn(f"`{HOOK_FILENAMES[0]}`", sample)
        for hook in HOOK_FILENAMES[1:]:
            self.assertNotIn(f"`{hook}`", sample)

    def test_status_never_consulted_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2A_HOOK_PARENTHETICAL_SAMPLE)
        self.assertNotIn(STATUS_NEVER_CONSULTED_PHRASE, sample)

    def test_orchestrator_only_scope_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2A_HOOK_PARENTHETICAL_SAMPLE)
        self.assertNotIn(ORCHESTRATOR_ONLY_SCOPE_PHRASE, sample)


    def test_old_batch_mode_stays_failed_phrase_matcher_flags_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(OLD_BATCH_MODE_PARAGRAPH_BEFORE_ABORT_TERMINAL)
        self.assertIn(OLD_BATCH_MODE_STAYS_FAILED_REPORT_STOP_PHRASE, sample)

    # --- task0001 (recycled-task-id-contract): negative proofs for this
    # task's own new-wording matchers, run against this task's own
    # pre-change samples (base commit
    # b28a7166e8dce876075fc550ada7fdd7027211fa).

    def test_two_parties_phrase_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE)
        self.assertNotIn(TWO_PARTIES_PHRASE, sample)

    def test_contradictory_construction_matcher_flags_the_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE)
        self.assertIn(CONTRADICTORY_CONSTRUCTION_PHRASE, sample)
        self.assertIn("governs only", sample)

    def test_stop_hook_citation_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_STOP_HOOK_BULLET_SAMPLE)
        self.assertNotIn(STOP_HOOK_TABLE_CITATION_PHRASE, sample)
        self.assertNotIn(STOP_HOOK_MATCHES_I2A_PHRASE, sample)

    def test_unlaunched_divergence_matchers_flag_absence_in_pre_change_wording(
        self,
    ):
        # AC-3's whole paragraph is brand new (no prior sentence stated
        # anything about the hooks' unlaunched-detection rule at all), so
        # every one of its phrases must be provably absent from the
        # pre-change tail sample.
        sample = _normalize_ws(PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE)
        self.assertNotIn(UNLAUNCHED_SOLELY_FROM_ABSENCE_PHRASE, sample)
        self.assertNotIn(NARROWER_THAN_ORCHESTRATOR_PHRASE, sample)
        self.assertNotIn(NO_EQUIVALENT_EXCLUSION_PHRASE, sample)
        self.assertNotIn(DIVERGENCE_REASON_PHRASE, sample)
        self.assertNotIn(AUTHORITATIVE_SOURCE_PHRASE, sample)

    # --- task0001 (routeback-admissibility-exits): negative proof for the
    # I.2.a unreachability premise replacement, run against this task's own
    # pre-change sample (base commit 9f5d7ae).

    def test_new_premise_matcher_flags_absence_in_pre_change_wording(self):
        sample = _normalize_ws(PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE)
        self.assertNotIn(NEW_JOURNAL_LAST_EVENT_PREMISE_PHRASE, sample)
        self.assertIn(OLD_MERGED_UNDER_EITHER_SOURCE_PREMISE, sample)

    def test_new_premise_matcher_flags_absence_in_task0001_delivered_wording(
        self,
    ):
        # task0002 (routeback-admissibility-exits, rework round 1) Site D:
        # proof this task's own new-wording matchers would have failed
        # against task0001's DELIVERED premise (this task's own pre-change
        # branch point, base commit f2fb87f) -- distinct from
        # PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE above, which predates
        # task0001's edit entirely and proves a different thing.
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2A_PREMISE_SAMPLE)
        self.assertNotIn(NEW_JOURNAL_LAST_EVENT_PREMISE_PHRASE, sample)
        self.assertNotIn(PREMISE_INDEPENDENT_OF_ANCESTOR_CHECK_PHRASE, sample)
        self.assertIn(OLD_GATE_CONJUNCT_ABOVE_MISCITATION_PHRASE, sample)

    # --- task0003 (routeback-admissibility-exits, verify round 2 / VF-1):
    # negative proof for the re-grounded inheritance-invariant conclusion,
    # run against the same pre-change sample used for the premise proofs
    # above (the conclusion clause is absent from it just as the old
    # premise it replaces was).

    def test_inheritance_invariant_conclusion_matcher_flags_absence_in_pre_change_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE)
        self.assertNotIn(INHERITANCE_INVARIANT_CONCLUSION_PHRASE, sample)

    def test_group_anchors_absent_in_pre_change_wording(self):
        # The split assertions' own opening anchors did not exist in the
        # pre-change wording (the old sentence used a different
        # conjunction, "The other three hooks —", without the word
        # "queue"), so the anchored slice used by the new group-placement
        # matchers cannot even be formed against the old text.
        sample = _normalize_ws(PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE)
        with self.assertRaises(ValueError):
            sample.index(DOES_NOT_READ_OPENING_ANCHOR)
        with self.assertRaises(ValueError):
            sample.index(READS_OPENING_ANCHOR)

    # --- task0001 (divergence-fail-open-wording): negative proofs for this
    # task's own new-wording matchers, run against this task's own
    # pre-change samples (base commit
    # 4999893afb381fd129b648a992c3a9222770597e).

    def test_missed_first_launch_rationale_matcher_flags_absence_in_pre_change_divergence_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE)
        self.assertNotIn(DIVERGENCE_REASON_PHRASE, sample)

    def test_cap_bound_matcher_flags_absence_in_pre_change_divergence_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE)
        self.assertNotIn(FALSE_BLOCK_CAP_BOUND_PHRASE, sample)

    def test_i2b_relationship_matchers_flag_absence_in_pre_change_divergence_wording(
        self,
    ):
        sample = _normalize_ws(PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE)
        self.assertNotIn(RECONCILE_STATUS_AGNOSTIC_PHRASE, sample)
        self.assertNotIn(SELECTION_TIME_FILTER_PHRASE, sample)

    def test_i2b_note_matcher_flags_absence_in_pre_change_i2b_wording(self):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP1_SAMPLE)
        self.assertNotIn(I2B_NO_EVENT_STATUS_AGNOSTIC_NOTE_PHRASE, sample)


class TestPreChangeSampleGuards(unittest.TestCase):
    """AC-2 / Contract 4: each pre-change wording sample carries a RETAINED
    anchor -- a phrase present both in the sample and in the post-change
    document -- asserted positively here. A sample that was emptied,
    truncated past the relevant sentence, or replaced with unrelated text
    fails one of these guards, so a negative proof above cannot silently
    degrade into a tautology (`assertNotIn(X, "")` passes for every X)."""

    def test_i2b_step3_sample_retains_merged_half(self):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP3_WRITE_BACK_SAMPLE)
        self.assertIn(
            "set `tasks.{T}.status = merged` for every task verified merged",
            sample,
        )

    def test_i2c_routeback_sample_retains_merged_gate(self):
        sample = _normalize_ws(PRE_CHANGE_I2C_ROUTEBACK_SAMPLE)
        self.assertIn("no task has status `merged`", sample)

    def test_i2a_recycled_paragraph_sample_retains_in_flight_sentence(self):
        sample = _normalize_ws(PRE_CHANGE_I2A_RECYCLED_PARAGRAPH)
        self.assertIn(
            "A task whose journal last event is `launched` is always "
            "in-flight",
            sample,
        )

    def test_i2a_hook_parenthetical_sample_retains_queue_launch_guard(self):
        sample = _normalize_ws(PRE_CHANGE_I2A_HOOK_PARENTHETICAL_SAMPLE)
        self.assertIn(f"`{HOOK_FILENAMES[0]}`", sample)

    def test_old_batch_mode_paragraph_sample_retains_gate_id_anchor(self):
        sample = _normalize_ws(OLD_BATCH_MODE_PARAGRAPH_BEFORE_ABORT_TERMINAL)
        self.assertIn("`implement.failed-task`", sample)

    def test_i2a_scope_tail_sample_retains_same_classification_anchor(self):
        # "which states the same classification" survives verbatim across
        # this task's edit (the new text only appends "and cites the
        # classification table" after it) -- a RETAINED anchor present in
        # both the pre-change sample and the live post-change document.
        sample = _normalize_ws(PRE_CHANGE_I2A_SCOPE_TAIL_SAMPLE)
        anchor = "which states the same classification"
        self.assertIn(anchor, sample)
        self.assertIn(anchor, _normalize_ws(_i2a_section(_read())))

    def test_i2a_unreachability_tail_sample_retains_carve_out_scoped_anchor(
        self,
    ):
        # task0003 (verify round 2 / VF-2): re-grounded from the superseded
        # "no retired task id can leave ... to inherit" literal --
        # `tests/test_routeback_reset_scope_consistency.py` (outside the
        # declared change set) now asserts that literal's ABSENCE from
        # I.2.a, which disqualifies it as an anchor (Conventions 3's
        # non-forbidden condition). CARVE_OUT_CORRECTLY_SCOPED_PHRASE
        # survives verbatim across this task's edit instead -- a RETAINED
        # anchor present in both the pre-change sample and the live
        # post-change document, and not forbidden by any outside module.
        sample = _normalize_ws(PRE_CHANGE_I2A_UNREACHABILITY_TAIL_SAMPLE)
        self.assertIn(CARVE_OUT_CORRECTLY_SCOPED_PHRASE, sample)
        self.assertIn(
            CARVE_OUT_CORRECTLY_SCOPED_PHRASE,
            _normalize_ws(_i2a_section(_read())),
        )

    def test_task0002_i2a_premise_sample_retains_carve_out_scoped_anchor(
        self,
    ):
        # task0002 (routeback-admissibility-exits, rework round 1) Site D /
        # task0003 (verify round 2 / VF-3): re-grounded for the same reason
        # as the guard above -- CARVE_OUT_CORRECTLY_SCOPED_PHRASE survives
        # verbatim across this task's own edit too, a RETAINED anchor
        # present in both this task's own pre-change sample and the live
        # post-change document.
        sample = _normalize_ws(TASK0002_PRE_CHANGE_I2A_PREMISE_SAMPLE)
        self.assertIn(CARVE_OUT_CORRECTLY_SCOPED_PHRASE, sample)
        self.assertIn(
            CARVE_OUT_CORRECTLY_SCOPED_PHRASE,
            _normalize_ws(_i2a_section(_read())),
        )

    def test_stop_hook_bullet_sample_retains_forgotten_refill_anchor(self):
        # "catching a forgotten refill after a wake phase" survives
        # verbatim across this task's edit -- a RETAINED anchor present in
        # both the pre-change sample and the live post-change document.
        sample = _normalize_ws(PRE_CHANGE_STOP_HOOK_BULLET_SAMPLE)
        anchor = "catching a forgotten refill after a wake phase"
        self.assertIn(anchor, sample)
        self.assertIn(
            anchor, _normalize_ws(_supporting_cast_section(_read()))
        )

    # --- task0001 (divergence-fail-open-wording): self-checks (SPEC A8) for
    # this task's own pre-change samples -- each asserts the sample
    # contains an expected OLD phrase, so an empty or wrong sample cannot
    # make this task's negative proofs above pass vacuously.

    def test_divergence_paragraph_sample_retains_old_fail_open_phrase(self):
        sample = _normalize_ws(PRE_CHANGE_DIVERGENCE_PARAGRAPH_SAMPLE)
        self.assertIn("the hooks are fail-open nets, not authorities", sample)

    def test_i2b_step1_sample_identifies_no_event_classification(self):
        sample = _normalize_ws(PRE_CHANGE_I2B_STEP1_SAMPLE)
        self.assertIn(
            "last-event-per-task rule: no event → unlaunched", sample
        )


if __name__ == "__main__":
    unittest.main()
