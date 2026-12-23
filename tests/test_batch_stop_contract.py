"""Tests for task0001 (batch-structured-result-output): the structured-result
contract SSOT document (`em-workflow/references/batch-terminal-line.md`) and
its structural guards.

Covers task0001 Acceptance Criteria
(feature-docs/batch-structured-result-output/tasks/task0001.md):

- AC-1: the SSOT's level-2 headings are exactly SC2's nine, in SC2's order,
  with `Stop reason codes` immediately followed by `Stop point coverage`;
  `## Result format` states the bare-mapping rule, SC1's eight keys in SC1's
  order, the double-quoted-scalar rule including the empty value, and the
  eight-physical-line invariant.
- AC-2: `## Escaping`'s table extracts to exactly SC3's canonical mapping,
  and the section states the residual four-hex-digit escape ranges and the
  character-by-character / never-re-process rule.
- AC-3: `## Field values` carries one bullet per SC1 key in SC1's order; the
  `detail` bullet states normalization applied before escaping plus the
  non-empty placeholder; the `resume_conditions` bullet states that
  normalization is NOT applied to it; the `feature` / `branch` / `pr_url` /
  `resume_conditions` bullets each state their rule and their empty-string
  case consistently with IMPLEMENTATION.md's Canonical derivation outcomes
  table.
- AC-4: the `reason` domain documents twelve values with
  `context_budget_reached` marked never emitted and absent from the
  coverage table, while `## Stop point coverage` still binds exactly eleven
  stop-point keys to eleven codes bidirectionally and states the named,
  single-code exception; a forged domain that adds the twelfth code as a
  coverage row is rejected by the matcher.
- AC-5: `## Consumer constraints` states all five of FR14's constraints, and
  states that nothing may be dropped, summarized, counted or replaced by a
  pointer to fit the 64 KiB bound.
- AC-6: the literal `EM_WORKFLOW_TERMINAL:` occurs in no file under
  `em-workflow/` -- proved by a recursive sweep of every file below that
  directory with no hand-maintained allowlist, carrying a non-vacuity guard
  proving the sweep read a non-trivial number of files; no description of a
  prefixed four-field line, of a dual emission, or of a compatibility period
  remains in the document.
- AC-7: `## Responsibility boundary` extends the no-confidential-information
  rule to `detail`, `resume_conditions`, `branch` and `pr_url`;
  `## No result on a wait turn` preserves the "no result = abnormal outcome"
  signal; and every pre-existing assertion in this module that pins
  `state` / `step` domain wording passes unmodified in substance (A5) --
  only the retired `key=value` citation shape is updated to the new
  `` `key` `value` `` shape the rewritten document uses throughout.

This module also carries the SC5 forbidden-literal-set check for
`batch-mode.md` (IMPLEMENTATION.md SC5: "task0001 pins the set ... for
batch-mode.md"). `batch-mode.md` itself is task0002's file and is not
edited by this task; this module only asserts its current content does not
restate the SSOT's literals.

Deviations (outside `expected_files`, recorded in the implementer report):
this task's mandated rewrite (headings renamed per SC2, the
`EM_WORKFLOW_TERMINAL:` prefix removed per SC6) invalidates two pins that
live in test modules this task does not otherwise touch:
`tests/test_failed_kind_batch_docs.py`'s `## No line on a wait turn` slice
anchor, and `tests/test_batch_quiet_output_discipline.py`'s seven-heading /
prefix-presence pins against this same document. Both received the minimal
mechanical update needed to track this task's mandated rename/removal --
see this implementer's report for the exact diffs.

Test authoring follows IMPLEMENTATION.md's "Test authoring (NFR4)"
convention: durable invariants over fixed literals wherever a literal would
go stale, negative proof + non-vacuity guard per NEW matcher, pure
regression guards over retained wording exempted. All assertions read raw
file text (`Path.read_text`), so a literal hidden inside a fenced block is
still seen.

Matcher -> negative-proof inventory (new matchers only; matchers inherited
unchanged from the pre-rewrite module -- reason-code table validator,
bidirectional coverage validator, step value-domain / precedence / Step C
asymmetry / none-reserved-range matchers -- keep their existing proofs,
listed once below rather than per rework round since this rewrite folds
every prior round into one document):

- `_assert_well_formed_code_list` (reason-code table extractor validation):
  `test_duplicate_code_is_rejected`, `test_empty_first_cell_is_rejected` /
  `test_duplicate_table_is_otherwise_well_formed`,
  `test_empty_cell_table_is_otherwise_well_formed`.
- `_assert_bidirectional_coverage` (coverage table extractor validation):
  `test_missing_key_is_rejected`, `test_code_outside_set_is_rejected`,
  `test_duplicate_stop_point_key_is_rejected` / the corresponding
  `..._parses_into_a_non_empty_pair_of_sets` tests.
- `_assert_result_format_example_matches_sc1` (NEW, AC-1/AC-3 retargeting
  item 3): `test_missing_key_example_is_rejected`,
  `test_wrong_order_example_is_rejected`,
  `test_wrong_line_count_example_is_rejected` /
  `test_forged_example_missing_a_key_is_otherwise_well_formed`, etc.
- `_assert_escaping_table_matches_sc3` (NEW, AC-2): `test_altered_mapping_is_rejected`
  / `test_forged_table_is_otherwise_well_formed`.
- `_assert_field_values_bullet_order_matches_sc1` (NEW, AC-3): `test_missing_bullet_is_rejected`,
  `test_wrong_order_is_rejected` / non-vacuity guards.
- `_assert_reason_domain_documents_twelve` (NEW, AC-4): `test_coverage_row_added_for_reserved_code_is_rejected`
  / non-vacuity guard.
- `_assert_consumer_constraints_stated` (NEW, AC-5): `test_missing_constraint_is_rejected`
  / non-vacuity guard.
- `_assert_no_sc5_literals` (retargeted from the old four-field-only
  pointer guard, AC-6/D2): per-shape negative proofs in
  `TestSc5LiteralGuardMatcher`.

Edge cases (Test Notes): the escaping-table extractor distinguishes a named
token (`CR`, `LF`, `TAB`) from a backticked literal character, and is not
confused by the backslash characters in the second column
(`test_escaping_table_distinguishes_named_tokens_from_literal_characters`);
the twelve-value `reason` domain and the eleven-row coverage table are
extracted by two different extractors, so AC-4's asymmetry stays testable;
the prefix sweep walks every file under `em-workflow/` via `os.walk`, never
a hand-maintained allowlist, and no longer carves out this document itself
(the prefix must now be absent everywhere, including here).

--- task0008 additions (review round 1 rework, IMPLEMENTATION.md SC11) ---

This module also carries task0008's binding guards for the SSOT
value-rule hardening set closed by
`feature-docs/batch-structured-result-output/tasks/task0008.md`:

- `_assert_confidentiality_beyond_paths_stated` (AC-1, SC11 (a)): the
  "no confidential information beyond paths" wording, restored in
  `## Responsibility boundary`.
- `_assert_in_full_loading_rule_stated` (AC-2, SC11 (b)): the in-full
  loading rule's owner sentence and the single secret-portion redaction
  exception, in `## Field values`.
- `_assert_detail_delimiter_and_byte_verbatim_disclosure_stated` (AC-3,
  SC11 (c)): the `detail` bullet's item delimiter and its
  not-byte-verbatim disclosure.
- `_assert_size_collision_outcome_stated` (AC-4, SC11 (d)): the 64 KiB /
  in-full collision's single defined outcome in `## Consumer
  constraints`.
- `_assert_feature_bullet_states_slug_pattern_literal` (AC-6, SC11 (e)):
  the `feature` bullet's slug pattern literal.
- `_assert_resume_conditions_presence_rule_stated` (AC-7, SC11 (f)):
  replaces the old `non-empty whenever` pin with the new non-whitespace
  wording (FR22).
- `_assert_own_hardening_rules_stated` (AC-8, SC11 (g)+(h)): the
  control-code-point rejection for `detail`/`resume_conditions` plus the
  three shape defenses, anchored on the `OWN_RULES_LABEL` separator so the
  matcher cannot be satisfied by FR14's carried-over list alone (proved by
  `TestOwnHardeningRulesMatcherNegativeProof.test_carried_over_text_alone_does_not_satisfy_the_matcher`).

Every one of these matchers has a negative proof and a non-vacuity guard,
several built from the real pre-change wording (itself "otherwise well
formed" on every point except the one under test). AC-9 (`## Escaping`
and `## Result format` stay byte-identical) is a pure regression guard
and is exempt from a negative proof per NFR4 -- it is proved by this
module's own `git diff` never touching those two sections, not by a new
test.

--- resume-conditions-newline-rejection task0001 additions ---

This module also carries task0001's guards for splitting the shared
own-rules bullet into per-field rules
(`feature-docs/resume-conditions-newline-rejection/tasks/task0001.md`):

- `_assert_own_rules_preamble_stated` (AC-1): the OWN-rules block's
  introductory sentence states the own-hardening framing and the
  carried-over-consumer-behaviour labelling, and drops the blanket
  "cannot fire" claim and its rule-count word. Anchored on
  `OWN_RULES_LABEL` (negative proof:
  `TestOwnRulesPreambleMatcherNegativeProof`).
- `_assert_resume_conditions_exemption_stated` (AC-3): `resume_conditions`
  rejects only a terminal-control code point other than CR/LF/TAB, stated
  as its own bullet with the three code-point literals and the explicit
  not-a-violation statement. Anchored on `OWN_RULES_LABEL` so it cannot be
  satisfied by the pre-change shared bullet or by the carried-over list
  alone (negative proof:
  `TestResumeConditionsExemptionMatcherNegativeProof`).

`_assert_own_hardening_rules_stated` and its `FORGED_OWN_RULES_PARTIAL`
sample are updated in place (not renamed) to the new two-bullet wording,
per task0001's design: the matcher's assertions are unchanged, and the
forged sample still omits the duplicate-key and documented-domain shape
defenses so it is rejected for those, never for the control-code-point
wording.

--- task-tier-reduction/task0004 additions ---

Deviation (outside that task's `expected_files`, recorded in its
implementer report per its own task plan's instruction: "the two
dynamically-extracting modules are inside its declared file set so a
surprise there is handled here rather than reported as a deviation" --
this module is a THIRD, undeclared pinned-cardinality module the same
risk names; task0004's plan directs fixing whatever the whole-suite run
turns up). That task adds one reason code (`no_work_required`) and one
stop point (`no-work-required`) to `batch-terminal-line.md`, raising
`REASON_CODES` / `STOP_POINT_KEYS` from eleven to twelve members each and
the documented `reason` domain (REASON_CODES plus the reserved
`context_budget_reached`) from twelve to thirteen. Updated in place (not
renamed, except where the test name itself states the old count):
`REASON_CODES`, `STOP_POINT_KEYS`, `_KEY_CODE_PAIRS_IN_ORDER` (gains one
pair), `REASON_DOMAIN_ALL` (renamed from `REASON_DOMAIN_TWELVE`, now
count-agnostic), and `TestStopReasonCodes`'s count-pinning tests (renamed
where the old count was in the name). Every matcher and negative proof in
this module is otherwise unchanged in substance -- it is the CONSTANTS
these tests compare the live document against that grow, not the
checking logic.

--- stop-reason-coverage/task0002 additions ---

This module also carries task0002's guards for the two regions
`feature-docs/stop-reason-coverage/tasks/task0002.md` (IMPLEMENTATION.md
SC2) assigns it: the `step` bullet's `no-step` clause (FR6), and the
"Precedence rule:" paragraph (FR7, FR8). task0001's own region (the
`reason` bullet, `## Stop reason codes`, and the rest of `## Stop point
coverage`) is untouched by this task.

- `NO_STEP_STOP_POINTS` (AC-2): gains a fourth member, `stop-condition-4`
  -- the condition-based `no-step` bullet's explicit stop-condition-4
  case. `PRE_CHANGE_NO_STEP_STOP_POINTS` keeps the old three-member value
  for the negative proof below.
- `_assert_no_step_condition_based_wording_stated` (NEW, AC-1/AC-2/TS-7):
  the executed-step/outside-Step-B condition, the example framing, the
  stop-condition-4 case with its fallback to the general rule, and the
  Step A.5 case naming the refusal-pattern hard fail in prose only.
  Negative proof: `TestNoStepConditionBasedWordingMatcherNegativeProof`,
  built from the real pre-change `step` bullet (`PRE_CHANGE_STEP_BULLET`),
  which still matches the `no-step` anchor and still yields its
  pre-change, three-member key set.
- `test_field_values_defines_the_sentinel_and_its_condition`: the
  sentinel-condition assertion moves from the retired "no
  `workflow.yaml` step is in effect" phrase to the new condition phrase
  (AC-1).
- `_assert_precedence_rule_stated` (RETARGETED, AC-3/AC-4/TS-8): now reads
  only the "Precedence rule:" paragraph (`_extract_precedence_rule_paragraph`,
  SC4) rather than the whole `## Stop point coverage` section, and asserts
  the route-based restriction (SPEC FR8's own anchors, "through that
  phase's own abort route" / "no route of the current run produced")
  rather than the retired state-based phrase ("no phase-specific row
  covers", asserted absent). `no-work-required` is asserted not named in
  this paragraph. Negative proof:
  `TestPrecedenceRuleRouteBasedMatcherNegativeProof`, built from the real
  pre-change paragraph (`PRE_CHANGE_PRECEDENCE_PARAGRAPH`). The pre-existing
  table-only negative proof (`TestPrecedenceMatcherNegativeProof`, over a
  forged section with no "Precedence rule:" label at all) is unchanged.
- `_assert_docs_commit_conflict_no_status_stated` (NEW, AC-3/TS-9): the
  paragraph states that `implement-second-failure` and `verify-rework-cap`
  write a step's status `failed`, and that `docs-commit-conflict` aborts
  without writing any status because the failed status write is itself
  its stop cause; the retired collective claim ("all three leave a step's
  status `failed`") is asserted absent. Negative proof:
  `TestDocsCommitConflictNoStatusMatcherNegativeProof`, same
  pre-change paragraph.

Every one of these matchers has a negative proof built from the real
pre-change wording (itself "otherwise well formed" on every point except
the one under test) and a non-vacuity guard, per NFR4.

--- same-run-failed-stop-mapping/task0001 additions ---

This module also carries task0001's guards for the `stop-condition-3`
restriction sentence of the "Precedence rule:" paragraph
(`feature-docs/same-run-failed-stop-mapping/tasks/task0001.md`, FR1, FR4),
which now binds a Step B entry stop to the `stop-condition-3` row for a
`failed` / `needs_update` status of either of two kinds:

- `_assert_earlier_run_failed_binding_stated` (earlier-run half, TS-2): the
  sentence binds a status no route of the current run produced, with a
  `failed` left by an earlier run's `implement-second-failure` as its
  example.
- `_assert_current_run_failed_binding_stated` (current-run half, TS-1,
  TS-5): the sentence binds a status the current run wrote as the ordinary
  failure of a step other than `implement`, only when it was not written
  through a route that has a row of its own, naming `review`'s `failed` and
  `verify`'s `failed` below the rework cap.
- `_assert_same_run_failed_stop_mapping_stated`: both halves.

Negative proof: `TestSameRunFailedStopMappingMatcherNegativeProof`, built
from the real pre-change paragraph (`PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH`,
captured verbatim from the base commit; distinct from the older
`PRE_CHANGE_PRECEDENCE_PARAGRAPH`) -- the whole matcher raises
AssertionError, the earlier-run half passes and the current-run half raises
AssertionError. Non-vacuity guard:
`TestSameRunFailedPreChangeConstantNonVacuity` -- the constant begins with
"Precedence rule:", carries the earlier-run clause and lacks the
current-run clause.

--- batch-nonterminal-turn-result/task0001 additions ---

That task replaces `## No result on a wait turn` with
`## Result on a non-terminal turn` at the same position, so
`CONTRACT_HEADINGS` names the new heading and the wait-turn assertions of
`TestNoResultOnWaitTurnAndSentinel` are retargeted to the new section. The
class and the two retargeted method names are kept, because other features'
`*.tests.yaml` records cite them by ID. The new matcher
`_assert_nonterminal_section_stated` carries its negative proof
(`TestNonTerminalSectionMatcherNegativeProof`, built from the real pre-change
section `PRE_CHANGE_WAIT_TURN_SECTION`) and a non-vacuity guard, and the
`phase_done` meaning is pinned by `_assert_phase_done_two_turn_ends_stated`
with its own proof (`TestPhaseDoneTwoTurnEndsMatcherNegativeProof`, built
from the real pre-change bullet `PRE_CHANGE_PHASE_DONE_SENTENCE`).

--- review-cap-same-feature-rework/task0005 refresh ---

`_assert_phase_done_two_turn_ends_stated` now pins "one of three turn ends"
and the third turn end, the review rework-pending stop with its citation of
`references/review-phase.md` Phase R5, Rework-pending stop. The helper and
`test_phase_done_marks_one_of_two_turn_ends` keep their names. The base
commit sentence is kept as the negative sample
`BASE_COMMIT_TWO_TURN_ENDS_SENTENCE`.

--- develop-next-action-script/task0003 additions (FR13) ---

That task points the sentences that named `skills/develop/SKILL.md` as the
place of the infra automatic-resume / cap decision, or of the `spec_change`
stop decision, at `scripts/next-action.py`. This module refreshes the phrases
it pins for that decision:

- `_assert_cap_cited_at_next_action`: the `stop-condition-3` restriction
  sentence of the "Precedence rule:" paragraph cites `scripts/next-action.py`
  for the automatic-resume cap and no longer cites `skills/develop/SKILL.md`.
  Negative proof: `TestCapCitationMatcherNegativeProof`, built from the real
  pre-change paragraph `PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH`.
- `_spec_change_row_problems` (`TestSpecChangeStopDecisionCitation`): the last
  sentence of phase-state.md's `spec_change` row names `scripts/next-action.py`
  as the place of the suppression / stop rule, and the row's one other
  `skills/develop/SKILL.md` citation (the tier-upgrade procedure) is kept.
  Negative proof: a forged row carrying the retired sentence.
The pre-change paragraph constants above keep their original text; they are
negative samples only.

--- emit-batch-result-script/task0002 additions ---

`scripts/emit-batch-result.py` now owns the escaping, the normalization of
`detail`, the checks and the derivation of `state` and `reason`, so
`references/batch-terminal-line.md` loses `## Escaping`, `## Stop reason
codes` and `## Consumer constraints`, and its `## Result format` states the
single emission rule, the input document rule, the `stop_point` vocabulary and
the exit-1 handling. The live-document checks of this module are retargeted:
the three removed headings are asserted absent, the Result format assertions
describe the delegation to the script, `## Field values` keeps one bullet per
input key (no `reason` bullet), and the reason-code set is read from the
coverage table. Class and method names are kept, because `*.tests.yaml`
records cite them by ID. The matchers whose live section is gone keep their
forged-sample proofs; the two that read the removed section's text use
`PRE_CHANGE_CONSUMER_CONSTRAINTS_SECTION` (verbatim from the base commit).

--- batch-result-doc-test-drift/task0002 additions ---

`## Result format` keeps the `stop_point` vocabulary and the scene each value
is chosen for, and no longer says which `state` and `reason` a value gives:
the four derivation sentences are gone (`_derivation_sentence_problems`, with
`TestResultFormatDerivationSentencesAbsent`). The pair a value gives is read
from the standard output of `scripts/emit-batch-result.py`, run by the probe
`script_outcome` as a subprocess; this is the only place a pair is taken from.
The vocabulary is read from the document (`_documented_stop_points`), and
every outcome check has a negative proof over a forged outcome table
(`_outcome_problems`, `TestScriptOutcomesOfTheVocabulary`). The module-level
constants that hold the old `## Result format` text stay literal.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
CONTRACT_PATH = PLUGIN_ROOT / "references" / "batch-terminal-line.md"
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"

# SC6: the removed prefix literal. No longer something the document must
# contain -- the sweep below proves it ABSENT from every file under
# em-workflow/, including this document itself.
PREFIX = "EM_WORKFLOW_TERMINAL:"
SENTINEL = "no-step"

# SC2 -- retargeted by emit-batch-result-script/task0002 (D1, D2): the script
# `scripts/emit-batch-result.py` owns the escaping, the reason-code
# derivation and the consumer-constraint checks, so `## Escaping`,
# `## Stop reason codes` and `## Consumer constraints` no longer exist and six
# headings remain, in this order. The method name
# `test_nine_level_2_headings_in_order` stays because test records cite it.
CONTRACT_HEADINGS = [
    "Purpose",
    "Result format",
    "Field values",
    "Stop point coverage",
    # batch-nonterminal-turn-result/task0001: replaces "No result on a wait
    # turn" at the same position.
    "Result on a non-terminal turn",
    "Responsibility boundary",
]

# The three headings emit-batch-result-script/task0002 removed.
REMOVED_HEADINGS = ["Escaping", "Stop reason codes", "Consumer constraints"]

# The one invocation `## Result format` states (FR1).
SCRIPT_INVOCATION = (
    "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH"
)

# SC1 -- the eight keys, in the SSOT's fixed order.
SC1_KEYS = [
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
]

# `## Field values` keeps one bullet per input key: the `reason` bullet was
# removed by emit-batch-result-script/task0002 (the script derives `reason`
# from `stop_point`), so the bullet order is SC1_KEYS without `reason`.
FIELD_VALUES_KEYS = [key for key in SC1_KEYS if key != "reason"]

# A4/A5: unchanged by this task -- the eleven reason codes, the eleven
# stop-point keys, the no-step sentinel's stop points, the `state` and
# `step` value domains, and the ordered key/code pairing. Re-declared here
# unmodified from the pre-rewrite module.
#
# Extended by task-tier-reduction/task0004: `no_work_required` /
# `no-work-required` join both sets (twelve members each); see that task's
# docstring addendum near the end of this module.
#
# Extended again by stop-reason-coverage/task0001: `unmapped_stop` /
# `unmapped-terminating-stop` (the catch-all code and coverage row) plus
# `command-refusal` (a second coverage row bound to the existing
# `gate_fail_closed` code) join the sets -- REASON_CODES: thirteen
# members; STOP_POINT_KEYS: fourteen members.
#
# Extended again by git-binding-change-stop/task0003: `git_binding_changed` /
# `git-binding-changed` (the stop after a dispatch that changed the content of
# a git configuration file) join the sets -- REASON_CODES: fourteen members;
# STOP_POINT_KEYS: fifteen members.
REASON_CODES = frozenset(
    {
        "step_stuck",
        "step_needs_intervention",
        "workflow_yaml_unparseable",
        "git_setup_aborted",
        "gate_fail_closed",
        "gate_option_unavailable",
        "implement_task_failed",
        "verify_rework_cap_reached",
        "completion_aborted",
        "feature_resolution_aborted",
        "docs_commit_conflict_aborted",
        "no_work_required",
        "git_binding_changed",
        "unmapped_stop",
    }
)

# FR15/D8: the thirteenth, reserved `reason` value -- documented, never
# bound to a stop point, never emitted by em-workflow.
CONTEXT_BUDGET_REACHED = "context_budget_reached"
REASON_DOMAIN_ALL = REASON_CODES | {CONTEXT_BUDGET_REACHED}

STOP_POINT_KEYS = frozenset(
    {
        "stop-condition-2",
        "stop-condition-3",
        "stop-condition-4",
        "stop-condition-6",
        "fail-closed-abort",
        "policy-option-unavailable",
        "command-refusal",
        "implement-second-failure",
        "verify-rework-cap",
        "step-c-abort",
        "step-a-abort",
        "docs-commit-conflict",
        "no-work-required",
        "git-binding-changed",
        "unmapped-terminating-stop",
    }
)

NO_STEP_STOP_POINTS = frozenset(
    {"stop-condition-6", "step-a-abort", "step-c-abort", "stop-condition-4"}
)

# Pre-change value of NO_STEP_STOP_POINTS (three members), used only by
# task0002's negative proof over the real pre-change `step` bullet -- that
# bullet's `no-step` clause is condition-less and never names
# `stop-condition-4`.
PRE_CHANGE_NO_STEP_STOP_POINTS = frozenset(
    {"stop-condition-6", "step-a-abort", "step-c-abort"}
)

STATE_VALUES = frozenset({"completed", "stopped", "phase_done"})
ONCE_BOUNDARY_STATE_VALUE = "phase_done"

STEP_VALUE_DOMAIN = frozenset(
    {
        "create-spec",
        "design",
        "create-plan",
        "implement",
        "review",
        "verify",
        "retrospect",
        "no-step",
    }
)

# develop-once-option task0005 (D9 rule 1), retargeted for the new
# non-`key=value` citation shape (FR16/SC6 retires `state=completed`
# wholesale): the old restrictive phrasing this task's document must NOT
# contain, verbatim.
NONE_RESERVED_OLD_PHRASE_FIELD_VALUES = "(used only when `state=completed`)"
NONE_RESERVED_OLD_PHRASE_STOP_REASON_CODES = "is reserved for `state=completed`;"

# Ordered pairing used only to build forged coverage samples below -- the
# contract itself treats both STOP_POINT_KEYS and REASON_CODES as unordered.
_KEY_CODE_PAIRS_IN_ORDER = [
    ("stop-condition-2", "step_stuck"),
    ("stop-condition-3", "step_needs_intervention"),
    ("stop-condition-4", "workflow_yaml_unparseable"),
    ("stop-condition-6", "git_setup_aborted"),
    ("fail-closed-abort", "gate_fail_closed"),
    ("policy-option-unavailable", "gate_option_unavailable"),
    # Added by stop-reason-coverage/task0001: `gate_fail_closed`'s second
    # coverage row, for the command-approval refusal-pattern hard fail.
    ("command-refusal", "gate_fail_closed"),
    ("implement-second-failure", "implement_task_failed"),
    ("verify-rework-cap", "verify_rework_cap_reached"),
    ("step-c-abort", "completion_aborted"),
    ("step-a-abort", "feature_resolution_aborted"),
    ("docs-commit-conflict", "docs_commit_conflict_aborted"),
    ("no-work-required", "no_work_required"),
    # Added by git-binding-change-stop/task0003: the stop after a dispatch
    # that changed the content of a git configuration file.
    ("git-binding-changed", "git_binding_changed"),
    # Added by stop-reason-coverage/task0001: the catch-all row.
    ("unmapped-terminating-stop", "unmapped_stop"),
]

# The removed `## Consumer constraints` section's body, verbatim from the base
# commit of emit-batch-result-script/task0002. The matchers that read it
# (`_assert_own_hardening_rules_stated` and the two like it) have no live
# section any more; this text is the input of their non-vacuity proofs, so
# each matcher still has a proof that it can fail.
PRE_CHANGE_CONSUMER_CONSTRAINTS_SECTION = (
    '\\n'
    'The consumer rejects a result that violates any of the following:\\n'
    '\\n'
    '1. `state` `stopped` together with `reason` `none`.\\n'
    '2. `state` `phase_done` without `reason` `none` and an empty\\n'
    '   `resume_conditions`.\\n'
    '3. A `branch` value containing a line terminator or a terminal-control\\n'
    '   code point.\\n'
    '4. A `pr_url` value containing a line terminator or a terminal-control\\n'
    '   code point.\\n'
    '5. A result exceeding 64 KiB, encoded UTF-8, in total.\\n'
    '\\n'
    '`## Escaping` does not help with constraints 3 and 4: the consumer\\n'
    'rejects the value after parsing it, so an escaped control character\\n'
    'inside `branch` or `pr_url` is rejected exactly like a bare one.\\n'
    '\\n'
    'Nothing may be dropped, summarized, replaced by a count, or replaced by a\\n'
    'pointer in order to satisfy the 64 KiB bound. The bound is hard: an\\n'
    'oversize result is never emitted, never truncated to fit. Therefore a run\\n'
    "that cannot satisfy both this bound and `batch-mode.md`'s `## Reporting`\\n"
    '"in full" requirement emits no result for that run, and `## Purpose`\'s\\n'
    'absence signal applies to it: a consumer that sees no result reads an\\n'
    'abnormal outcome. This is a chosen fail-closed behaviour, not an emitter\\n'
    'improvising, and it adds no reason code and no `## Stop point coverage`\\n'
    'row. The assembled content is not lost: it remains in the persisted audit\\n'
    'sources.\\n'
    '\\n'
    "**em-workflow's OWN emitter obligations and rejection rules.** The rules\\n"
    "below are em-workflow's own hardening obligations, stated here as defense\\n"
    'in depth alongside the five carried-over constraints above — they are NOT\\n'
    'carried-over consumer behaviour, and this repository can verify nothing\\n'
    'about how (or whether) the external consumer enforces them.\\n'
    '\\n'
    '- `detail` rejects a line terminator or a terminal-control code point\\n'
    '  after decoding, in the same form as constraints 3 and 4 above:\\n'
    '  `## Field values` already replaces every CR, LF and TAB in `detail`\\n'
    '  with a single space before escaping, so a surviving one means the\\n'
    '  normalization was skipped. `## Escaping` does not help here either: an\\n'
    '  escaped control character inside `detail` is rejected exactly like a\\n'
    '  bare one.\\n'
    '- `resume_conditions` rejects only a terminal-control code point other\\n'
    '  than CR (U+000D), LF (U+000A) or TAB (U+0009) after decoding — a\\n'
    '  decoded CR, LF or TAB inside `resume_conditions` is NOT a violation,\\n'
    "  because `## Field values` defines those as surviving as `## Escaping`'s\\n"
    '  escapes rather than being collapsed. `## Escaping` does not help here\\n'
    '  either: an escaped control character inside `resume_conditions`, other\\n'
    '  than those three, is rejected exactly like a bare one.\\n'
    "- The top-level mapping's key sequence is exactly the eight keys of\\n"
    '  `## Result format`, in that order: a result with a missing, extra or\\n'
    '  reordered key is rejected.\\n'
    "- A key appearing more than once is rejected before any parser's\\n"
    '  last-wins resolution; equivalently, a result that is not exactly eight\\n'
    '  physical lines is rejected on shape alone.\\n'
    '- A `state`, `step` or `reason` value outside its documented domain is\\n'
    '  rejected.\\n'
    '\\n'
    ''
)

# SC3 -- the canonical escaping mapping, as raw Markdown table cell text
# (backticks included), matching how `## Escaping` renders it. Order
# matches the document's row order.
SC3_ESCAPING_PAIRS = [
    (r"`\`", r"`\\`"),
    (r'`"`', r'`\"`'),
    ("CR (U+000D)", r"`\r`"),
    ("LF (U+000A)", r"`\n`"),
    ("TAB (U+0009)", r"`\t`"),
]

HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
BACKTICK_CELL_RE = re.compile(r"^`([^`]*)`$")
FENCED_YAML_RE = re.compile(r"```yaml\n(.*?)```", re.DOTALL)


# --- The script's outcome for a stop point --------------------------------
# `## Result format` names the `stop_point` vocabulary and the scene each
# value is chosen for. `scripts/emit-batch-result.py` derives the `state` and
# the `reason` of each value, so a test takes the pair from the script's
# standard output. The probe writes one valid seven-key input document into a
# private temporary directory, runs the script as a subprocess, and reads the
# pair from the eight lines it prints. No pair is read from the document or
# from a literal stop-point-to-outcome mapping.

_EMIT_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "em-workflow",
    "scripts",
    "emit-batch-result.py",
)

# Input side only (`## Field values`, `step`): the stop points whose `step`
# the input rules fix. Every other stop point takes `implement`.
_PROBE_FIXED_STEP = {
    "completed": "retrospect",
    "verify-rework-cap": "verify",
    "stop-condition-6": "no-step",
    "step-a-abort": "no-step",
    "step-c-abort": "no-step",
}
_PROBE_OUTPUT_KEYS = [
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
]
_PROBE_RESUME_RULE = re.compile(r"^emit-batch-result: rule \(j\) resume_conditions: ")
_PROBE_LINE = re.compile(r'^([a-z_]+): "(.*)"$')
_probe_cache = {}


def _probe_run(stop_point, resume_conditions):
    document = {
        "stop_point": stop_point,
        "step": _PROBE_FIXED_STEP.get(stop_point, "implement"),
        "detail": "probe of the script outcome",
        "resume_conditions": resume_conditions,
        "feature": "sample-feature",
        "branch": "",
        "pr_url": "",
    }
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "em-workflow-batch-result-probe.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        return subprocess.run(
            [sys.executable, _EMIT_SCRIPT, path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )


def script_outcome(stop_point):
    """The (state, reason) pair the script prints for `stop_point`, cached per
    test run. A stop point that is not stopped is rejected with rule (j) while
    `resume_conditions` is non-empty, so the probe runs once more with it
    empty; any other rejection fails with the script's standard error."""
    if stop_point not in _probe_cache:
        done = _probe_run(stop_point, "Resolve it.")
        if done.returncode == 1 and _PROBE_RESUME_RULE.match(done.stderr):
            done = _probe_run(stop_point, "")
        if done.returncode != 0:
            raise AssertionError(
                "emit-batch-result.py rejected the probe of %r (exit %d): %s"
                % (stop_point, done.returncode, done.stderr)
            )
        values = {}
        for line in done.stdout.splitlines():
            match = _PROBE_LINE.match(line)
            if match is None:
                raise AssertionError("unparsed result line: %r" % line)
            values[match.group(1)] = match.group(2)
        if list(values) != _PROBE_OUTPUT_KEYS:
            raise AssertionError("unexpected result keys: %r" % list(values))
        _probe_cache[stop_point] = (values["state"], values["reason"])
    return _probe_cache[stop_point]


_STOP_POINT_LIST = re.compile(
    r"`stop_point` is one of these (\d+) values:\n(.*?)\n\nWhen the script exits 1",
    re.DOTALL,
)


def _documented_stop_points(text):
    """(declared count, names) of the `stop_point` list of `## Result format`,
    in document order. Only the names that open each bullet are read: a state
    or a reason code is never taken from the list."""
    match = _STOP_POINT_LIST.search(text)
    if match is None:
        raise AssertionError("no `stop_point` list in `## Result format`")
    names = []
    for item in re.split(r"^- ", match.group(2), flags=re.MULTILINE):
        item = re.sub(r"\s+", " ", item).strip()
        if not item:
            continue
        head = item.split(" \u2014 ", 1)[0] if " \u2014 " in item else item.split(":", 1)[1]
        names += re.findall(r"`([a-z0-9-]+)`", head.split(". ", 1)[0])
    return int(match.group(1)), names


# The four sentences `## Result format` no longer holds: the script derives
# `state` and `reason` from `stop_point`, so the list gives the vocabulary and
# the scene each value is chosen for, never the pair a value gives.
RESULT_FORMAT_DERIVATION_SENTENCES = (
    "Each gives `state` `stopped` and the reason code of its row in that table",
    "It gives `state` `completed` and `reason` `none`",
    "It gives `state` `phase_done` and `reason` `none`",
    "Each gives `state` `phase_done` and `reason` `none`",
)


def _derivation_sentence_problems(section_text):
    """The derivation sentences found in `## Result format`'s text, compared
    whitespace-normalized; empty means none is stated."""
    normalized = re.sub(r"\s+", " ", section_text)
    return [
        sentence
        for sentence in RESULT_FORMAT_DERIVATION_SENTENCES
        if sentence in normalized
    ]


def _outcome_problems(coverage_pairs, names, outcomes):
    """The ways the script's outcomes (`outcomes` maps a stop point to its
    (state, reason)) break the rule over the listed `names`: each coverage stop
    point gives `stopped` with the code of its row, and every other listed
    value gives a state other than `stopped` with the reason `none`. Empty
    means the outcomes follow the rule."""
    coverage = dict(coverage_pairs)
    problems = []
    for name in names:
        state, reason = outcomes[name]
        if name in coverage:
            if (state, reason) != ("stopped", coverage[name]):
                problems.append("coverage:%s" % name)
        elif state == "stopped" or reason != "none":
            problems.append("non-stop:%s" % name)
    return problems


def _probed_outcomes():
    """The script's (state, reason) for each stop point the live
    `## Result format` lists."""
    _, names = _documented_stop_points(_read(CONTRACT_PATH))
    return {name: script_outcome(name) for name in names}


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses all whitespace runs (including line wraps) to a single
    space, so a multi-word prose phrase check does not depend on exactly
    where the source file happens to wrap a line. Never used for table or
    fenced-block extraction, which depend on newlines as delimiters."""
    return re.sub(r"\s+", " ", text)


def _sections(text):
    """Splits `text` into a dict keyed by level-2 heading text (without the
    leading `## `), each value the body up to the next level-2 heading (or
    end of text). Dict insertion order matches document order, so a caller
    can check heading order via `list(sections.keys())`."""
    matches = list(HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[start:end]
    return sections


def _table_rows(section_text):
    """Yields each data row of a Markdown table in `section_text` as a list
    of cell strings, skipping the header row and the `---` separator row.
    Rows are located by the leading/trailing `|` convention used throughout
    this repository's docs."""
    raw_rows = []
    for line in section_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(c and set(c) <= {"-", " ", ":"} for c in cells):
            continue  # separator row, e.g. |---|---|---|
        raw_rows.append(cells)
    return raw_rows[1:] if raw_rows else []


def _first_column_code(cell):
    """Extracts the code from a single-backticked cell (`` `code` ``), or
    None when the cell is not of that exact shape -- covers both "not
    backticked" and "empty" malformed cells uniformly."""
    match = BACKTICK_CELL_RE.match(cell)
    if match is None:
        return None
    return match.group(1) or None


def _extract_reason_code_table(section_text):
    """Parses the `## Stop reason codes` table's first column into a list
    of codes, duplicates and malformed (None) entries preserved rather than
    deduplicated -- validation is the caller's job
    (`_assert_well_formed_code_list`)."""
    rows = _table_rows(section_text)
    return [_first_column_code(row[0]) for row in rows]


def _assert_well_formed_code_list(test, codes):
    """Validation for the reason-code extractor: no cell failed to parse as
    a single backticked code (a None entry), and no code repeats."""
    test.assertNotIn(
        None, codes, "a reason-code table row's first cell is not a single "
        "backticked, non-empty code"
    )
    test.assertEqual(
        len(codes), len(set(codes)), f"duplicate reason code(s) in {codes}"
    )


def _reason_code_meaning(section_text, code):
    """Extracts the `## Stop reason codes` table's second column (Meaning)
    for the row whose first column is exactly `code`. Returns None when no
    such row is found."""
    for row in _table_rows(section_text):
        if _first_column_code(row[0]) == code:
            return row[1]
    return None


def _assert_gate_fail_closed_coverage_wording_stated(test, meaning_cell):
    """Validation for the `gate_fail_closed` coverage-wording matcher: the
    wording must name only the aborts that survive in both modes plus
    interactive's own aborts, via a collective phrase plus a path citation
    to `question-resolution.md`, without re-enumerating the surviving-abort
    set."""
    test.assertIn("references/question-resolution.md", meaning_cell)
    test.assertIn("both modes", meaning_cell)
    test.assertIn("interactive", meaning_cell)
    for leaked_term in (
        "category: security",
        "category: license",
        "reversible: false",
    ):
        test.assertNotIn(leaked_term, meaning_cell)


def _extract_coverage_table(section_text):
    """Parses the `## Stop point coverage` table into (stop_point_key,
    reason_code) pairs from the first two backticked columns."""
    rows = _table_rows(section_text)
    return [(_first_column_code(row[0]), _first_column_code(row[1])) for row in rows]


def _assert_bidirectional_coverage(test, pairs, expected_keys, expected_codes):
    """Validation for the coverage extractor: every stop-point key appears
    exactly once (multiset equality against `expected_keys`), every bound
    code is a member of `expected_codes`, and every one of `expected_codes`
    is used by at least one row."""
    keys_seen = [key for key, _code in pairs]
    codes_seen = [code for _key, code in pairs]
    test.assertNotIn(
        None, keys_seen, "a coverage row's stop-point key is not a single "
        "backticked, non-empty token"
    )
    test.assertNotIn(
        None, codes_seen, "a coverage row's reason code is not a single "
        "backticked, non-empty token"
    )
    test.assertEqual(
        sorted(keys_seen),
        sorted(expected_keys),
        "every stop-point key must appear exactly once",
    )
    test.assertEqual(
        set(codes_seen),
        set(expected_codes),
        "every reason code must be used by at least one row, and no bound "
        "code may lie outside the closed set",
    )


def _forged_coverage_table(pairs):
    header = "| Stop point | Reason code | Source |\n|---|---|---|\n"
    return header + "".join(
        f"| `{key}` | `{code}` | `skills/develop/SKILL.md` |\n" for key, code in pairs
    )


def _extract_coverage_source_cells(section_text):
    """Parses the `## Stop point coverage` table's third column (raw cell
    text, backticks included) for each data row."""
    return [row[2] for row in _table_rows(section_text)]


def _assert_source_paths_resolve(test, cells):
    """Validation for the Source-column extractor: every cell is a single
    backticked, plugin-relative path that resolves to an existing file
    under `em-workflow/`. Deliberately does NOT use `subTest` -- a
    `subTest`-scoped `AssertionError` is swallowed locally rather than
    propagated to a caller's `assertRaises`, which would break the negative
    proof."""
    for cell in cells:
        path_str = _first_column_code(cell)
        test.assertIsNotNone(
            path_str, f"source cell is not a single backticked path: {cell!r}"
        )
        test.assertTrue(
            (PLUGIN_ROOT / path_str).is_file(),
            f"source path does not resolve to an existing file under "
            f"em-workflow/: {path_str}",
        )


NO_STEP_BULLET_RE = re.compile(
    r"`no-step` applies whenever.*?(?=\n- `|\Z)", re.DOTALL
)
_HYPHENATED_BACKTICK_TOKEN_RE = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")


def _extract_no_step_stop_points(field_values_section_text):
    """Extracts the set of backticked, hyphenated stop-point keys named in
    the `no-step` bullet of `## Field values` -- a structural extraction
    (via the bullet's backtick tokens), not a prose substring search.
    `no-step` itself is excluded (it also matches the hyphenated
    backtick-token shape but is the sentinel, not a stop-point key)."""
    match = NO_STEP_BULLET_RE.search(field_values_section_text)
    if match is None:
        return set()
    tokens = set(_HYPHENATED_BACKTICK_TOKEN_RE.findall(match.group(0)))
    return tokens - {"no-step"}


def _extract_precedence_rule_paragraph(coverage_section_text):
    """task0002 (SC4): slices the "Precedence rule:" paragraph out of the
    full `## Stop point coverage` section text, from its label to the next
    blank line -- task0002's matchers read only this paragraph, never
    task0001's fallback-rule region or the coverage table (SC2/SC4: the two
    tasks' regions never share a matcher). Returns "" when the label is
    absent, so a caller's assertion fails cleanly rather than a bare
    `.index()` raising ValueError."""
    idx = coverage_section_text.find("Precedence rule:")
    if idx == -1:
        return ""
    end = coverage_section_text.find("\n\n", idx)
    if end == -1:
        end = len(coverage_section_text)
    return coverage_section_text[idx:end]


# task0002/FR7/FR8: the retired state-based restriction phrase, replaced by
# the route-based wording. Asserted absent everywhere the new matcher runs.
PRECEDENCE_RULE_OLD_STATE_BASED_PHRASE = "no phase-specific row covers"

# task0002/FR7: the retired, inaccurate collective status claim.
PRECEDENCE_RULE_OLD_ALL_THREE_PHRASE = "all three leave a step's status `failed`"


def _assert_precedence_rule_stated(test, coverage_section_text):
    """Validation for the precedence-rule matcher (task0002/FR7, FR8):
    reads ONLY the "Precedence rule:" paragraph (SC4), not the whole
    `## Stop point coverage` section -- states that a phase-specific stop
    point takes precedence over the generic `stop-condition-N` rows, names
    the three overlapping cases, and restricts `stop-condition-3`'s meaning
    by ROUTE (the current run's own abort route) rather than by state. The
    retired state-based phrase is asserted absent, and `no-work-required`
    is asserted not named in this paragraph (it is a task0001 stop point
    with no route through `stop-condition-3`)."""
    paragraph = _extract_precedence_rule_paragraph(coverage_section_text)
    test.assertTrue(paragraph, "no 'Precedence rule:' paragraph found")
    normalized = _normalize(paragraph)
    test.assertIn(
        "phase-specific stop point takes precedence over the generic",
        normalized,
    )
    for key in ("implement-second-failure", "verify-rework-cap", "docs-commit-conflict"):
        with test.subTest(key=key):
            test.assertIn(f"`{key}`", paragraph)
    test.assertIn("`stop-condition-3`", paragraph)
    test.assertIn("`failed`", paragraph)
    test.assertIn("`needs_update`", paragraph)
    # FR8: route-based restriction, SPEC's own anchor phrases.
    test.assertIn("through that phase's own abort route", normalized)
    test.assertIn("no route of the current run produced", normalized)
    test.assertNotIn(PRECEDENCE_RULE_OLD_STATE_BASED_PHRASE, normalized)
    test.assertNotIn("no-work-required", paragraph)


def _assert_docs_commit_conflict_no_status_stated(test, coverage_section_text):
    """TS-9 (FR7): the Precedence rule paragraph states that
    `implement-second-failure` and `verify-rework-cap` write a step's
    status `failed`, and that `docs-commit-conflict` aborts without
    writing any status because the failed status write is itself its stop
    cause -- replacing the old, inaccurate collective claim that all three
    leave a step's status `failed`."""
    paragraph = _extract_precedence_rule_paragraph(coverage_section_text)
    test.assertTrue(paragraph, "no 'Precedence rule:' paragraph found")
    normalized = _normalize(paragraph)
    test.assertIn("`implement-second-failure`", paragraph)
    test.assertIn("`verify-rework-cap`", paragraph)
    test.assertIn("write a step's status", normalized)
    test.assertIn("`docs-commit-conflict`", paragraph)
    test.assertIn("aborts without writing any status", normalized)
    test.assertIn("the failed status write is", normalized)
    test.assertIn("itself its stop cause", normalized)
    test.assertNotIn(PRECEDENCE_RULE_OLD_ALL_THREE_PHRASE, normalized)


# -- same-run-failed-stop-mapping/task0001 (FR4): same-run `failed` binding --
# The "Precedence rule:" paragraph's `stop-condition-3` restriction sentence
# ("Correspondingly, ... The one such collision") binds a Step B entry stop to
# the `stop-condition-3` row in two cases: (a) a `failed` / `needs_update`
# status no route of the current run produced (an earlier run's leftover),
# and (b) a status the current run wrote as the ordinary failure of a step
# other than `implement`, when it was not written through a route that has a
# row of its own. The matcher below has one half per case.

PRECEDENCE_RESTRICTION_SENTENCE_START = "Correspondingly,"
PRECEDENCE_RESTRICTION_SENTENCE_END = "The one such collision"


def _extract_precedence_restriction_sentence(coverage_section_text):
    """The `stop-condition-3` restriction sentence of the "Precedence rule:"
    paragraph, whitespace-normalized: from "Correspondingly," to the
    sentence that opens the collision description ("The one such
    collision"). Returns "" when either boundary is absent, so a caller's
    assertion fails cleanly."""
    paragraph = _extract_precedence_rule_paragraph(coverage_section_text)
    normalized = _normalize(paragraph)
    start = normalized.find(PRECEDENCE_RESTRICTION_SENTENCE_START)
    if start == -1:
        return ""
    end = normalized.find(PRECEDENCE_RESTRICTION_SENTENCE_END, start)
    if end == -1:
        return ""
    return normalized[start:end]


def _assert_earlier_run_failed_binding_stated(test, coverage_section_text):
    """Earlier-run half (TS-2): the restriction sentence binds a `failed` /
    `needs_update` status no route of the current run produced, with the
    earlier run's `implement-second-failure` leftover as its example."""
    sentence = _extract_precedence_restriction_sentence(coverage_section_text)
    test.assertTrue(sentence, "no `stop-condition-3` restriction sentence found")
    test.assertIn("no route of the current run produced", sentence)
    test.assertIn("a `failed` left by an earlier run's", sentence)


def _assert_current_run_failed_binding_stated(test, coverage_section_text):
    """Current-run half (TS-1, TS-5): the restriction sentence itself binds
    the `stop-condition-3` row to a status the current run wrote as the
    ordinary failure of a step other than `implement`, only when it was not
    written through a route that has a row of its own, naming `review`'s
    `failed` and `verify`'s `failed` below the rework cap."""
    sentence = _extract_precedence_restriction_sentence(coverage_section_text)
    test.assertTrue(sentence, "no `stop-condition-3` restriction sentence found")
    test.assertTrue(
        sentence.startswith(
            "Correspondingly, the `stop-condition-3` row's meaning binds a stop "
            "at Step B's entry evaluation"
        ),
        "the sentence does not bind the `stop-condition-3` row",
    )
    test.assertIn(
        "the current run wrote as the ordinary failure of a step other than "
        "`implement`",
        sentence,
    )
    test.assertIn(
        "not written through a route that has a row of its own", sentence
    )
    test.assertIn("`review`'s `failed`", sentence)
    test.assertIn("`verify`'s `failed` below the rework cap", sentence)


def _assert_same_run_failed_stop_mapping_stated(test, coverage_section_text):
    """The whole matcher: both halves."""
    _assert_earlier_run_failed_binding_stated(test, coverage_section_text)
    _assert_current_run_failed_binding_stated(test, coverage_section_text)


# develop-next-action-script/task0003 (FR13): the place the infra
# automatic-resume cap is decided, as the restriction sentence cites it.
CAP_DECISION_CITATION = "its cap per `scripts/next-action.py`"
RETIRED_DECISION_CITATION = "`skills/develop/SKILL.md`"


def _assert_cap_cited_at_next_action(test, coverage_section_text):
    """The restriction sentence cites `scripts/next-action.py` for the
    automatic-resume cap and no longer cites `skills/develop/SKILL.md`."""
    sentence = _extract_precedence_restriction_sentence(coverage_section_text)
    test.assertTrue(sentence, "no `stop-condition-3` restriction sentence found")
    test.assertIn(CAP_DECISION_CITATION, sentence)
    test.assertNotIn(RETIRED_DECISION_CITATION, sentence)


def _assert_context_budget_reached_exception_stated(test, coverage_section_text):
    """AC-4/D8 (NEW): the coverage section states the named, explicitly-
    scoped exception -- exactly one documented `reason` code has no stop
    point, and that this is intentional, not an omission."""
    normalized = _normalize(coverage_section_text)
    test.assertIn(f"`{CONTEXT_BUDGET_REACHED}`", coverage_section_text)
    test.assertIn("has no stop point", normalized)
    test.assertIn("intentional", normalized)
    test.assertIn("not an omission", normalized)


def _assert_no_sc5_literals(test, text):
    """SC5 (retargeted from the old four-field-only pointer guard): a
    pointer document (here, `batch-mode.md`) must not restate the SSOT's
    field-name tokens in a `key:`- or `key=`-shaped citation, any `state` /
    `step` / `reason` value (including `context_budget_reached`), the
    `no-step` sentinel, the bare `phase_done` boundary literal, or the
    removed SC6 prefix.

    The `key:`-shaped check is deliberately narrow (backtick-wrapped key
    immediately followed by a colon) rather than a bare `key:` substring:
    ordinary English prose in `batch-mode.md` already contains "Full
    detail:" and "a feature:", which a bare substring check would
    misclassify as a restated citation."""
    for key in SC1_KEYS:
        for spelling in (f"{key}=", f"`{key}`:"):
            test.assertNotIn(
                spelling, text, f"found forbidden field-name citation: {spelling!r}"
            )
    for value in sorted(STATE_VALUES):
        for spelling in (
            f"state={value}", f"`state={value}`", f'"state={value}"',
            f"state: {value}", f'state: "{value}"', f"`state: {value}`",
        ):
            test.assertNotIn(spelling, text, f"found forbidden literal: {spelling!r}")
    test.assertNotIn(ONCE_BOUNDARY_STATE_VALUE, text)
    for value in sorted(STEP_VALUE_DOMAIN):
        for spelling in (f"step={value}", f"step: {value}", f'step: "{value}"'):
            test.assertNotIn(spelling, text, f"found forbidden literal: {spelling!r}")
    test.assertNotIn(SENTINEL, text)
    for code in sorted(REASON_DOMAIN_ALL):
        test.assertNotIn(code, text, f"found forbidden reason code literal: {code!r}")
    for spelling in ("reason=none", "reason: none", 'reason: "none"'):
        test.assertNotIn(spelling, text, f"found forbidden literal: {spelling!r}")
    test.assertNotIn(PREFIX, text)


def _extract_result_format_example(section_text):
    """AC-1/AC-3 retargeting item 3 (NEW): extracts the ordered key sequence
    and the physical (non-blank) line count from `## Result format`'s
    fenced YAML example -- the structural artifact the four-field-order
    assertion is replaced by. Returns ([], 0) when no fenced YAML block is
    found."""
    match = FENCED_YAML_RE.search(section_text)
    if match is None:
        return [], 0
    lines = [line for line in match.group(1).splitlines() if line.strip()]
    keys = []
    for line in lines:
        key_match = re.match(r"^([a-z_]+):", line)
        keys.append(key_match.group(1) if key_match else None)
    return keys, len(lines)


def _assert_result_format_example_matches_sc1(test, section_text):
    """Validation for the Result-format example extractor: the example's
    key sequence equals SC1_KEYS exactly (neither narrower nor
    reordered), and it is exactly eight physical lines."""
    keys, line_count = _extract_result_format_example(section_text)
    test.assertEqual(keys, SC1_KEYS)
    test.assertEqual(line_count, 8)


def _extract_escaping_table(section_text):
    """AC-2 (NEW): extracts `## Escaping`'s table as raw (source, emitted)
    cell-text pairs, preserving backticks -- comparison target is
    SC3_ESCAPING_PAIRS, itself raw cell text, so no unwrapping is needed."""
    return [(row[0], row[1]) for row in _table_rows(section_text)]


def _assert_escaping_table_matches_sc3(test, pairs):
    test.assertEqual(pairs, SC3_ESCAPING_PAIRS)


FIELD_VALUES_BULLET_RE = re.compile(r"^- `([a-z_]+)`", re.MULTILINE)


def _field_values_bullet(section_text, key):
    """The top-level `## Field values` bullet that opens with the backticked
    `key`, up to the next key bullet (or the end of the section). Returns ""
    when the bullet is absent."""
    matches = list(FIELD_VALUES_BULLET_RE.finditer(section_text))
    for i, match in enumerate(matches):
        if match.group(1) == key:
            end = matches[i + 1].start() if i + 1 < len(matches) else len(section_text)
            return section_text[match.start():end]
    return ""


def _distinct_coverage_codes(coverage_section_text):
    """The Reason code column of the `## Stop point coverage` table, distinct
    codes in table order (`gate_fail_closed` names two rows)."""
    codes = []
    for _key, code in _extract_coverage_table(coverage_section_text):
        if code not in codes:
            codes.append(code)
    return codes


def _extract_field_values_bullet_order(section_text):
    """AC-3 (NEW): extracts the ordered sequence of backticked key names
    that open each top-level bullet of `## Field values` -- a structural
    extraction (bullet-leading backtick token), not a search for every
    backtick-quoted key mention (which would also pick up cross-references
    inside a bullet's own prose)."""
    return FIELD_VALUES_BULLET_RE.findall(section_text)


def _assert_field_values_bullet_order_matches_sc1(test, section_text):
    """Retargeted by emit-batch-result-script/task0002: the bullets follow
    SC1's key order without `reason` (FIELD_VALUES_KEYS). The function name
    stays because the negative proofs below cite it."""
    test.assertEqual(
        _extract_field_values_bullet_order(section_text), FIELD_VALUES_KEYS
    )


# -- task0008 (SC11) matchers -------------------------------------------------


def _assert_confidentiality_beyond_paths_stated(test, section_text):
    """AC-1/SC11 (a): the confidentiality rule is "no confidential
    information beyond paths" -- SPEC NFR5's exact words -- restored after
    review round 1 found the field scope widened without them."""
    normalized = _normalize(section_text)
    test.assertIn("carry no confidential information beyond paths", normalized)


def _assert_in_full_loading_rule_stated(test, section_text):
    """AC-2/SC11 (b): the in-full loading rule is stated on the owning
    side (`## Field values`), naming `batch-mode.md`'s `## Reporting` as
    the item list's owner without reproducing it, plus the single
    secret-portion redaction exception."""
    normalized = _normalize(section_text)
    test.assertIn("carried in full inside `detail`", normalized)
    test.assertIn("carried in full inside `resume_conditions`", normalized)
    test.assertIn(
        "A count alone, or a pointer alone, satisfies neither", normalized
    )
    test.assertIn("batch-mode.md`'s `## Reporting`", normalized)
    test.assertIn("not reproduced here", normalized)
    test.assertIn("secret", normalized)
    test.assertIn("fixed placeholder", normalized)
    test.assertIn("a redaction", normalized)
    test.assertIn("never a count or a pointer substitution", normalized)
    test.assertIn("never applies to a path", normalized)


def _assert_detail_delimiter_and_byte_verbatim_disclosure_stated(test, section_text):
    """AC-3/SC11 (c): the `detail` bullet states the fixed item delimiter
    and discloses that `detail` is not a byte-verbatim record, naming
    where the verbatim record lives. FR7's normalization sentence itself
    is unchanged (checked separately, regression-style, by
    `test_detail_bullet_states_normalization_before_escaping`)."""
    normalized = _normalize(section_text)
    test.assertIn("separated by a fixed textual delimiter", normalized)
    test.assertIn("not a byte-verbatim record", normalized)
    # Retargeted by emit-batch-result-script/task0002: the script performs
    # the normalization, so the bullet says so instead of stating the rule.
    test.assertIn(
        "the script normalizes the whitespace inside a carried command string",
        normalized,
    )
    test.assertIn("audit-item source map", normalized)


SLUG_PATTERN_LITERAL = r"^[a-z0-9][a-z0-9-]*$"


def _assert_feature_bullet_states_slug_pattern_literal(test, section_text):
    """AC-6/SC11 (e): the `feature` bullet carries the slug pattern
    literal (this document takes the literal branch of the task plan's
    "literal, or a named reference" choice)."""
    test.assertIn(f"`{SLUG_PATTERN_LITERAL}`", section_text)
    test.assertIn("slug pattern", _normalize(section_text))


def _assert_resume_conditions_presence_rule_stated(test, section_text):
    """AC-7/SC11 (f): `resume_conditions` is non-whitespace -- never empty
    AND never whitespace-only -- whenever `state` is `stopped`, matching
    FR12/AC-5 and the presence rule
    `tests/test_structured_result_derivation.py` already verifies (FR22:
    replaces the old `non-empty whenever` pin)."""
    normalized = _normalize(section_text)
    test.assertIn("non-whitespace whenever `state` is `stopped`", normalized)
    test.assertIn("never empty and never whitespace-only", normalized)
    test.assertIn("empty for every other `state`", normalized)


def _assert_size_collision_outcome_stated(test, section_text):
    """AC-4/SC11 (d): the 64 KiB / in-full collision has exactly one
    defined outcome: no result is emitted, `## Purpose`'s absence signal
    applies, and the assembled content remains in its persisted sources --
    never truncation, summarization, a count or a pointer instead."""
    normalized = _normalize(section_text)
    lowered = normalized.lower()
    test.assertIn("64 KiB", normalized)
    test.assertIn("dropped", lowered)
    test.assertIn("summarized", lowered)
    test.assertIn("replaced by a count", lowered)
    test.assertIn("replaced by a pointer", lowered)
    test.assertIn("never emitted", lowered)
    test.assertIn("emits no result", lowered)
    test.assertIn("abnormal outcome", lowered)
    test.assertIn("persisted", lowered)
    test.assertIn("no reason code", lowered)


OWN_RULES_LABEL = "em-workflow's OWN emitter obligations and rejection rules"


def _split_consumer_constraints_own_rules(section_text):
    """AC-8 (NEW): splits `## Consumer constraints` at OWN_RULES_LABEL into
    (carried_over_text, own_rules_text). Returns (section_text, "") when
    the label is absent, so a caller's assertions against the (empty)
    second half fail cleanly rather than silently matching the
    carried-over list alone."""
    idx = section_text.find(OWN_RULES_LABEL)
    if idx == -1:
        return section_text, ""
    return section_text[:idx], section_text[idx:]


def _assert_own_hardening_rules_stated(test, section_text):
    """AC-8/SC11 (g)+(h): em-workflow's own control-code-point rejection
    for `detail`/`resume_conditions`, plus the three shape defenses, all
    stated under a label identifying them as em-workflow's own rules
    rather than carried-over consumer behaviour (FR14's five numbered
    constraints, unchanged). Anchored on OWN_RULES_LABEL so the matcher
    cannot be satisfied by the carried-over list alone (non-vacuity proof:
    TestOwnHardeningRulesMatcherNegativeProof)."""
    _carried_over, own_rules = _split_consumer_constraints_own_rules(section_text)
    test.assertTrue(own_rules, f"label {OWN_RULES_LABEL!r} not found")
    normalized = _normalize(own_rules)
    # (g) control code points for detail/resume_conditions
    test.assertIn("`detail`", own_rules)
    test.assertIn("`resume_conditions`", own_rules)
    test.assertIn("line terminator", normalized)
    test.assertIn("terminal-control", normalized)
    test.assertIn("does not help here either", normalized)
    # (h)(1) exact eight keys in order
    test.assertIn("exactly the eight keys", normalized)
    test.assertIn("in that order", normalized)
    test.assertIn("missing, extra or reordered", normalized)
    # (h)(2) duplicate key / eight physical lines
    test.assertIn("more than once", normalized)
    test.assertIn("last-wins", normalized)
    test.assertIn("exactly eight physical lines", normalized)
    # (h)(3) closed domain check for state/step/reason
    test.assertIn("`state`", own_rules)
    test.assertIn("`step`", own_rules)
    test.assertIn("`reason`", own_rules)
    test.assertIn("documented domain", normalized)
    # labelled as em-workflow's own, not carried-over
    test.assertIn("carried-over consumer behaviour", normalized)


def _assert_own_rules_preamble_stated(test, section_text):
    """task0001 AC-1 (FR4): the OWN-rules block's introductory sentence
    states the own-hardening framing and the carried-over-consumer-
    behaviour labelling, and drops both the blanket "cannot fire" claim
    and any count word for the number of OWN rules (assumption A8).
    Anchored on OWN_RULES_LABEL like every other matcher over this block,
    so it cannot be satisfied by the carried-over list alone (non-vacuity
    proof: TestOwnRulesPreambleMatcherNegativeProof)."""
    _carried_over, own_rules = _split_consumer_constraints_own_rules(section_text)
    test.assertTrue(own_rules, f"label {OWN_RULES_LABEL!r} not found")
    lowered = _normalize(own_rules).lower()
    test.assertIn("own hardening obligations", lowered)
    test.assertIn("defense in depth", lowered)
    test.assertIn("carried-over consumer behaviour", lowered)
    test.assertNotIn("cannot fire", lowered)
    test.assertNotIn("the four", lowered)


def _assert_resume_conditions_exemption_stated(test, section_text):
    """task0001 AC-3 (FR1, FR2, FR9): the OWN-rules block states, as its
    own bullet, that `resume_conditions` exempts a decoded CR, LF or TAB
    from its terminal-control rejection -- naming the three exempted code
    points by their literals and the "other than" restriction on what is
    still rejected. Anchored on OWN_RULES_LABEL so it cannot be satisfied
    by the pre-change shared bullet or by the carried-over list alone
    (non-vacuity proof: TestResumeConditionsExemptionMatcherNegativeProof)."""
    _carried_over, own_rules = _split_consumer_constraints_own_rules(section_text)
    test.assertTrue(own_rules, f"label {OWN_RULES_LABEL!r} not found")
    normalized = _normalize(own_rules)
    test.assertIn("`resume_conditions`", own_rules)
    test.assertIn("CR (U+000D)", normalized)
    test.assertIn("LF (U+000A)", normalized)
    test.assertIn("TAB (U+0009)", normalized)
    test.assertIn("other than", normalized)
    test.assertIn("NOT a violation", normalized)


def _iter_em_workflow_files(plugin_root):
    for dirpath, _dirnames, filenames in os.walk(plugin_root):
        for filename in filenames:
            yield Path(dirpath) / filename


class TestContractDocumentStructure(unittest.TestCase):
    """AC-1."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.sections = _sections(cls.text)

    def test_document_exists(self):
        self.assertTrue(CONTRACT_PATH.is_file())

    def test_nine_level_2_headings_in_order(self):
        self.assertEqual(list(self.sections.keys()), CONTRACT_HEADINGS)

    def test_no_sentence_cites_a_removed_heading(self):
        """emit-batch-result-script/task0002 AC-5: no sentence of the
        document cites `## Escaping`, `## Stop reason codes` or
        `## Consumer constraints`, wrapped over a line break or not."""
        flat = _normalize(self.text)
        for heading in REMOVED_HEADINGS:
            with self.subTest(heading=heading):
                self.assertNotIn(f"## {heading}", flat)
                self.assertNotIn(f"`## {heading}`", flat)

    def test_slicing_headings_first_occur_as_heading_lines(self):
        """Other test modules slice the document from the first occurrence of
        `## Result format`, `## Field values` and `## Stop point coverage`
        (`text.find` / `text.index`), so a backticked mention of one of those
        headings in the prose before its own heading line would cut the slice
        short. Each of the three first occurs as its heading line. (Added by
        emit-batch-result-script/task0002, whose `## Result format` points at
        the coverage table without repeating the heading literal.)"""
        for heading in ("Result format", "Field values", "Stop point coverage"):
            with self.subTest(heading=heading):
                first = self.text.index(f"## {heading}")
                self.assertTrue(
                    self.text[:first].endswith("\n\n") or first == 0,
                    f"`## {heading}` is first mentioned in prose",
                )
                self.assertTrue(self.text[first:].startswith(f"## {heading}\n"))

    def test_stop_reason_codes_immediately_followed_by_stop_point_coverage(self):
        """SC2, retargeted by emit-batch-result-script/task0002 (D2):
        `## Stop reason codes` is removed together with `## Escaping` and
        `## Consumer constraints`, and `## Stop point coverage` now follows
        `## Field values` directly. The method name is kept because records
        cite it."""
        for heading in REMOVED_HEADINGS:
            with self.subTest(heading=heading):
                self.assertNotIn(heading, self.sections)
                self.assertNotIn(heading, CONTRACT_HEADINGS)
        idx = CONTRACT_HEADINGS.index("Field values")
        self.assertEqual(CONTRACT_HEADINGS[idx + 1], "Stop point coverage")

    # -- `## Result format` (retargeted by emit-batch-result-script/task0002,
    # FR1, FR7): the section states the single emission rule and delegates
    # the layout, the quoting and the escaping to the script. The method
    # names are kept because records cite them. --

    def test_result_format_states_bare_mapping_rule(self):
        section = _normalize(self.sections["Result format"])
        self.assertIn(
            "is exactly the standard output of this command, with no code "
            "fence and nothing else",
            section,
        )
        self.assertIn(
            "Everything else the turn has to say comes in earlier messages",
            section,
        )
        self.assertNotIn("no surrounding prose", section)
        self.assertNotIn("no document separator", section)

    def test_result_format_example_matches_sc1_key_order(self):
        section = self.sections["Result format"]
        # No hand-assembled example remains: the one fenced block is the
        # invocation, and the YAML example extractor finds nothing.
        self.assertEqual(_extract_result_format_example(section), ([], 0))
        self.assertIn(f"```\n{SCRIPT_INVOCATION}\n```", section)

    def test_result_format_states_double_quoted_scalar_rule_including_empty(self):
        section = _normalize(self.sections["Result format"])
        self.assertNotIn("double-quoted scalar", section)
        self.assertNotIn("empty pair of double quotes", section)
        self.assertIn(
            "one JSON object with exactly these seven keys, every value a string",
            section,
        )
        for key in (
            "stop_point", "step", "detail", "resume_conditions",
            "feature", "branch", "pr_url",
        ):
            with self.subTest(key=key):
                self.assertIn(f"`{key}`", section)

    def test_result_format_states_eight_physical_line_invariant_and_reason(self):
        section = _normalize(self.sections["Result format"])
        self.assertNotIn("exactly eight physical lines", section)
        self.assertNotIn("start of its own physical line", section)
        # The format is the script's: the opening paragraph names it as owner.
        self.assertIn(
            "script `scripts/emit-batch-result.py` owns the format, the "
            "escaping, the normalization, the checks and the derivation of "
            "`state` and `reason`",
            _normalize(self.text),
        )

    def test_result_format_states_the_input_document_rules(self):
        """emit-batch-result-script/task0002 AC-2 (TM-4): the input document
        is written with the file-writing tool to a `/tmp` path with the fixed
        file-name prefix, only that path is on the command line, and the
        input is never assembled in a shell."""
        section = _normalize(self.sections["Result format"])
        self.assertIn("The model writes it with the file-writing tool", section)
        self.assertIn(
            "to a path under `/tmp` whose file name begins with "
            "`em-workflow-batch-result-` and ends with `.json`, outside the "
            "integration worktree",
            section,
        )
        self.assertIn("Only that path appears on the command line", section)
        self.assertIn("the input document is never assembled in a shell", section)
        self.assertIn(
            "The model does not pass `state` or `reason`: the script derives "
            "both from `stop_point`",
            section,
        )

    def test_result_format_gives_the_nineteen_stop_point_values(self):
        """emit-batch-result-script/task0002 AC-2: the vocabulary is the 14
        stop points of the coverage table, in table order, plus `completed`,
        `once-boundary`, `wait`, `launch` and `wake`. git-binding-change-stop/
        task0003 raises it to 15 coverage stop points and 20 values (the
        method name is kept because other records cite it by ID)."""
        section = self.sections["Result format"]
        normalized = _normalize(section)
        self.assertIn("`stop_point` is one of these 20 values:", normalized)
        coverage_keys = [
            key
            for key, _code in _extract_coverage_table(
                self.sections["Stop point coverage"]
            )
        ]
        self.assertEqual(len(coverage_keys), 15)
        listing_start = section.index("- the 15 stop points of")
        listing_end = section.index("- `completed` — ", listing_start)
        listed = re.findall(r"`([a-z0-9-]+)`", section[listing_start:listing_end])
        self.assertEqual(listed, coverage_keys)
        declared, names = _documented_stop_points(section)
        self.assertEqual(declared, 20)
        self.assertEqual(
            names,
            coverage_keys + ["completed", "once-boundary", "wait", "launch", "wake"],
        )
        for extra in ("completed", "once-boundary"):
            with self.subTest(extra=extra):
                self.assertIn(f"- `{extra}` — ", section)
        self.assertIn("- `wait`, `launch` and `wake` — ", section)

    def test_result_format_states_the_exit_1_line_and_the_other_rule_reaction(self):
        """emit-batch-result-script/task0002 AC-3: the stderr line form, and
        the reaction to any rule other than `rule (l)`: correct the input
        document as the line says and run the script again."""
        section = self.sections["Result format"]
        normalized = _normalize(section)
        self.assertIn(
            "```\nemit-batch-result: rule (<letter>) <field>: <description>\n```",
            section,
        )
        self.assertIn("When the script exits 1", normalized)
        self.assertIn(
            "any other rule — correct the input document as the line says, "
            "and run the script again",
            normalized,
        )

    def test_result_format_states_no_external_tool_needed(self):
        section = _normalize(self.sections["Result format"])
        self.assertNotIn("no external tool", section)
        self.assertIn(
            "The model never writes or edits the lines of the result itself",
            section,
        )

    def test_result_format_states_batch_only_emission(self):
        self.assertIn(
            "only in a batch-mode run", _normalize(self.sections["Result format"])
        )

    def test_no_description_of_removed_shape_remains(self):
        """AC-6: no description of a prefixed four-field line, a dual
        emission, or a compatibility period remains anywhere in the
        document."""
        lowered = self.text.lower()
        for forbidden in (
            "four-field", "four fields", "key=value", "dual emission",
            "compatibility period", "terminal line",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, lowered)

    # -- state/step domain wording (A4/A5): substance unchanged from the
    # pre-rewrite module; only the retired `key=value` citation shape is
    # updated to this document's `` `key` `value` `` shape. --

    def test_field_values_state_domain_includes_all_three_values(self):
        section = self.sections["Field values"]
        for value in ("completed", "stopped", "phase_done"):
            with self.subTest(value=value):
                self.assertIn(f"`{value}`", section)

    def test_field_values_phase_done_conditions_stated(self):
        """Retargeted by emit-batch-result-script/task0002: the `state`
        bullet no longer states `reason` `none` or the eight-key result --
        the script derives `state` from `stop_point`. Since
        review-cap-same-feature-rework/task0005 the bullet names three turn
        ends, the third being the review rework-pending stop."""
        section = _normalize(self.sections["Field values"])
        self.assertIn(
            "derived by the script from `stop_point`, never passed", section
        )
        self.assertIn("`phase_done` marks one of three turn ends", section)
        self.assertNotIn("`phase_done` marks one of two turn ends", section)
        self.assertNotIn("eight-key structured result", section)

    def test_field_values_phase_done_consumer_relaunches_same_feature(self):
        section = _normalize(self.sections["Field values"])
        self.assertIn("`state` as `phase_done`", section)
        self.assertIn("re-launches the same feature", section)

    def test_field_values_step_names_the_executed_step(self):
        section = _normalize(self.sections["Field values"])
        self.assertIn("names the step EXECUTED in that turn", section)
        self.assertIn("never the step the next", section)
        self.assertIn("launch resumes at", section)

    def test_field_values_step_at_verify_fail_rework_is_verify(self):
        section = _normalize(self.sections["Field values"])
        self.assertIn(
            "verify-fail rework boundary the value is `verify`", section
        )
        self.assertIn("next launch resumes at `implement`", section)

    def test_field_values_reason_bullet_reserved_for_non_stop_states(self):
        """Retargeted by emit-batch-result-script/task0002: `## Field values`
        has no `reason` bullet; `## Result format` gives `reason` `none` to
        the non-stop `stop_point` values only (`completed`, `once-boundary`,
        and `wait` / `launch` / `wake`)."""
        field_values = self.sections["Field values"]
        self.assertNotIn("reason", _extract_field_values_bullet_order(field_values))
        self.assertNotIn(NONE_RESERVED_OLD_PHRASE_FIELD_VALUES, field_values)
        result_format = _normalize(self.sections["Result format"])
        # batch-result-doc-test-drift/task0002: the document states none of
        # the four derivation sentences; the pair each value gives is the
        # script's.
        self.assertEqual(
            _derivation_sentence_problems(self.sections["Result format"]), []
        )
        self.assertEqual(result_format.count("`reason` `none`"), 0)
        _, names = _documented_stop_points(self.text)
        coverage = _extract_coverage_table(self.sections["Stop point coverage"])
        self.assertEqual(_outcome_problems(coverage, names, _probed_outcomes()), [])

    def test_field_values_step_precedence_stated(self):
        _assert_step_precedence_stated(self, self.sections["Field values"])

    def test_field_values_step_c_asymmetry_stated(self):
        _assert_step_c_asymmetry_stated(self, self.sections["Field values"])

    def test_field_values_step_domain_declared(self):
        _assert_step_value_domain_declared(
            self, self.sections["Field values"], STEP_VALUE_DOMAIN
        )

    def test_field_values_no_step_condition_based_wording_stated(self):
        """task0002/TS-7 (FR6, AC-1, AC-2)."""
        _assert_no_step_condition_based_wording_stated(
            self, self.sections["Field values"]
        )

    def test_step_domain_declaration_precedes_no_step_anchor(self):
        section = self.sections["Field values"]
        declaration_index = section.index("a closed value domain:")
        anchor_index = section.index("`no-step` applies whenever")
        self.assertLess(declaration_index, anchor_index)


# -- batch-result-doc-test-drift/task0002: `## Result format` states no
# `state` and no `reason`; the script gives them --------------------------

# The `stop_point` list of `## Result format` as it stood before this change,
# verbatim: the negative sample of the absence matcher and of the vocabulary
# reader. It differs from the live list only by the four derivation
# sentences.
PRE_CHANGE_STOP_POINT_LIST = (
    "`stop_point` is one of these 20 values:\n"
    "\n"
    "- the 15 stop points of the Stop point coverage table below:\n"
    "  `stop-condition-2`, `stop-condition-3`, `stop-condition-4`,\n"
    "  `stop-condition-6`, `fail-closed-abort`, `policy-option-unavailable`,\n"
    "  `command-refusal`, `implement-second-failure`, `verify-rework-cap`,\n"
    "  `step-c-abort`, `step-a-abort`, `docs-commit-conflict`,\n"
    "  `no-work-required`, `git-binding-changed` and\n"
    "  `unmapped-terminating-stop`. Each gives `state`\n"
    "  `stopped` and the reason code of its row in that table;\n"
    "- `completed` — Step C's normal completion. It gives `state` `completed` and\n"
    "  `reason` `none`;\n"
    "- `once-boundary` — a `--once`-flagged launch that ended its turn at a\n"
    "  single phase boundary. It gives `state` `phase_done` and `reason` `none`;\n"
    "- `wait`, `launch` and `wake` — the end of a non-terminal turn, chosen by the\n"
    "  first-match rule of `## Result on a non-terminal turn`. Each gives `state`\n"
    "  `phase_done` and `reason` `none`.\n"
    "\n"
    "When the script exits 1, the input document broke one of its rules.\n"
)

# The five values outside the coverage table, as the `stop_point` list names
# them.
NON_STOP_POINT_NAMES = ["completed", "once-boundary", "wait", "launch", "wake"]


class TestResultFormatDerivationSentencesAbsent(unittest.TestCase):
    """AC-1, AC-2: the `stop_point` list of `## Result format` keeps the count
    line, the 15 coverage stop points in table order and the scene of each
    other value, and none of the four derivation sentences. Each forged
    section restores one sentence at its real place."""

    # (label, text before the closing punctuation, that punctuation, the
    # sentence restored between them)
    RESTORED = (
        (
            "stopped-state",
            "`unmapped-terminating-stop`",
            ";",
            RESULT_FORMAT_DERIVATION_SENTENCES[0],
        ),
        (
            "completed",
            "Step C's normal completion",
            ";",
            RESULT_FORMAT_DERIVATION_SENTENCES[1],
        ),
        (
            "once-boundary",
            "at a single phase boundary",
            ";",
            RESULT_FORMAT_DERIVATION_SENTENCES[2],
        ),
        (
            "non-terminal",
            "`## Result on a non-terminal turn`",
            ".",
            RESULT_FORMAT_DERIVATION_SENTENCES[3],
        ),
    )

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.section = _sections(cls.text)["Result format"]
        cls.normalized = _normalize(cls.section)

    def _forged(self, before, punctuation, sentence):
        anchor = before + punctuation
        self.assertEqual(self.normalized.count(anchor), 1, anchor)
        return self.normalized.replace(anchor, f"{before}. {sentence}{punctuation}")

    def test_the_live_section_states_none_of_the_four_sentences(self):
        self.assertEqual(_derivation_sentence_problems(self.section), [])
        self.assertEqual(len(RESULT_FORMAT_DERIVATION_SENTENCES), 4)

    def test_the_live_section_keeps_the_count_line_and_the_scenes(self):
        for kept in (
            "`stop_point` is one of these 20 values:",
            "- the 15 stop points of the Stop point coverage table below:",
            "- `completed` — Step C's normal completion;",
            "- `once-boundary` — a `--once`-flagged launch that ended its turn "
            "at a single phase boundary;",
            "- `wait`, `launch` and `wake` — the end of a non-terminal turn, "
            "chosen by the first-match rule of `## Result on a non-terminal "
            "turn`.",
            "The model does not pass `state` or `reason`: the script derives "
            "both from `stop_point`.",
        ):
            with self.subTest(kept=kept):
                self.assertEqual(self.normalized.count(kept), 1)

    def test_the_opening_paragraph_names_the_script_as_the_owner_of_the_derivation(self):
        head = _normalize(self.text[: self.text.index("## Purpose")])
        self.assertIn(
            "The script `scripts/emit-batch-result.py` owns the format, the "
            "escaping, the normalization, the checks and the derivation of "
            "`state` and `reason`.",
            head,
        )

    def test_the_pre_change_list_is_rejected_with_all_four_sentences(self):
        self.assertEqual(
            _derivation_sentence_problems(PRE_CHANGE_STOP_POINT_LIST),
            list(RESULT_FORMAT_DERIVATION_SENTENCES),
        )

    def test_the_pre_change_list_differs_from_the_live_list_only_by_the_sentences(self):
        # Non-vacuity for the proof above: removing the four sentences (and
        # the full stop before each) from the pre-change list leaves the live
        # list.
        stripped = _normalize(PRE_CHANGE_STOP_POINT_LIST)
        for sentence in RESULT_FORMAT_DERIVATION_SENTENCES:
            self.assertEqual(stripped.count(". " + sentence), 1)
            stripped = stripped.replace(". " + sentence, "")
        live_list = self.normalized[
            self.normalized.index("`stop_point` is one of these 20 values:") :
            self.normalized.index("When the script exits 1")
        ]
        self.assertEqual(
            stripped[: stripped.index("When the script exits 1")], live_list
        )

    def test_each_forged_section_is_rejected(self):
        for label, before, punctuation, sentence in self.RESTORED:
            with self.subTest(restored=label):
                forged = self._forged(before, punctuation, sentence)
                self.assertEqual(_derivation_sentence_problems(forged), [sentence])

    def test_each_forged_section_differs_from_the_live_section_only_by_that_sentence(self):
        # Non-vacuity: the forged section is the live section plus the one
        # sentence, so the rejection above comes from that sentence.
        for label, before, punctuation, sentence in self.RESTORED:
            with self.subTest(restored=label):
                forged = self._forged(before, punctuation, sentence)
                self.assertNotEqual(forged, self.normalized)
                self.assertEqual(forged.count(sentence), 1)
                self.assertEqual(forged.replace(". " + sentence, "", 1), self.normalized)
                self.assertEqual(_derivation_sentence_problems(self.normalized), [])

    def test_the_vocabulary_reader_ignores_the_derivation_sentences(self):
        # The reader returns the same names with or without the sentences, so
        # no state or reason is read through it.
        coverage_keys = [
            key
            for key, _code in _extract_coverage_table(
                _sections(self.text)["Stop point coverage"]
            )
        ]
        expected = (20, coverage_keys + NON_STOP_POINT_NAMES)
        self.assertEqual(_documented_stop_points(self.text), expected)
        self.assertEqual(_documented_stop_points(PRE_CHANGE_STOP_POINT_LIST), expected)


class TestScriptOutcomesOfTheVocabulary(unittest.TestCase):
    """AC-3, AC-4: the `state` and the `reason` of each listed value are the
    script's. Each outcome check has a negative proof over a forged outcome
    table."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.coverage = _extract_coverage_table(
            _sections(cls.text)["Stop point coverage"]
        )
        _, cls.names = _documented_stop_points(cls.text)
        cls.outcomes = _probed_outcomes()

    def test_every_listed_value_has_an_outcome(self):
        self.assertEqual(len(self.names), 20)
        self.assertEqual(sorted(self.outcomes), sorted(self.names))

    def test_the_coverage_stop_points_give_stopped_with_the_code_of_their_row(self):
        self.assertEqual(len(self.coverage), 15)
        for stop_point, code in self.coverage:
            with self.subTest(stop_point=stop_point):
                self.assertEqual(self.outcomes[stop_point], ("stopped", code))

    def test_the_other_five_values_give_their_state_and_none(self):
        self.assertEqual(
            {name: self.outcomes[name] for name in NON_STOP_POINT_NAMES},
            {
                "completed": ("completed", "none"),
                "once-boundary": ("phase_done", "none"),
                "wait": ("phase_done", "none"),
                "launch": ("phase_done", "none"),
                "wake": ("phase_done", "none"),
            },
        )

    def test_the_outcomes_follow_the_rule(self):
        self.assertEqual(_outcome_problems(self.coverage, self.names, self.outcomes), [])

    def test_a_forged_outcome_table_is_rejected(self):
        forged_outcomes = {
            "coverage-state": ("stop-condition-2", ("phase_done", "step_stuck")),
            "coverage-code": ("stop-condition-3", ("stopped", "step_stuck")),
            "coverage-none": ("verify-rework-cap", ("stopped", "none")),
            "non-stop-stopped": ("wait", ("stopped", "none")),
            "non-stop-reason": ("completed", ("completed", "step_stuck")),
        }
        for label, (name, forged_outcome) in forged_outcomes.items():
            with self.subTest(forged=label):
                forged = dict(self.outcomes)
                forged[name] = forged_outcome
                # Non-vacuity: the forged table differs from the probed one in
                # that value only.
                self.assertEqual(
                    [k for k in forged if forged[k] != self.outcomes[k]], [name]
                )
                self.assertNotEqual(
                    _outcome_problems(self.coverage, self.names, forged), []
                )


# -- AC-9 (task0008): `## Escaping` and `## Result format` stay byte-identical
# to their pre-change text -- task0009 binds its executable escaping copies
# to `## Escaping` and depends on that invariance (IMPLEMENTATION.md SC12).
# A pure regression guard over deliberately retained wording (NFR4): exempt
# from a negative proof. The two literals below are these same sections'
# exact text captured from the implement-base commit (`git show HEAD:...`
# before this task's edit); this task's diff never touches either section.

RESULT_FORMAT_TEXT = '\nThe final assistant message of a terminal batch turn is exactly one bare\nYAML mapping and nothing else: no code fence, no surrounding prose, no\ndocument separator (`---`), no comments, and no key beyond the eight\nbelow. The mapping carries exactly these eight keys, each written once,\nin this fixed order:\n\n```yaml\nstate: "stopped"\nstep: "implement"\nreason: "step_stuck"\ndetail: "implementer task0004 stuck after 3 conflict cycles"\nfeature: "batch-structured-result-output"\nbranch: "em-workflow/batch-structured-result-output/integration"\npr_url: ""\nresume_conditions: "AI がやれる: task0004 の worktree でコンフリクトしたファイルを一覧にし、両側の変更を比較する。\\n人の判断が要る（理由: 価値判断）: どちらの変更を残すかを決める。判断の後、AI が task0004 の implement を実行する。"\n```\n\nEvery value is a double-quoted scalar; an empty value is written as an\nempty pair of double quotes (`""`), never omitted and never left\nunquoted. Each key sits at the start of its own physical line, so the\nresult is always exactly eight physical lines: no value may contain a\nliteral, unescaped newline (see `## Escaping`). Emitting the result needs\nno external tool: it is eight lines of text written as the final\nassistant message. The result is emitted only in a batch-mode run — an\ninteractive run emits nothing here.\n\n'

ESCAPING_TEXT = '\nThe rule below is applied to every one of the eight values, character by\ncharacter, left to right, and never re-processes a character the rule has\njust generated.\n\n| Source character | Emitted |\n|---|---|\n| `\\` | `\\\\` |\n| `"` | `\\"` |\n| CR (U+000D) | `\\r` |\n| LF (U+000A) | `\\n` |\n| TAB (U+0009) | `\\t` |\n\nAny character not covered above that falls in U+0000-U+001F,\nU+007F-U+009F, U+2028, U+2029, U+FFFE or U+FFFF becomes a backslash, `u`,\nand exactly four lower-case hex digits. Every other valid Unicode\ncharacter, including non-BMP characters, is emitted unchanged.\n\n'


class TestEscapingAndResultFormatByteIdentical(unittest.TestCase):
    """AC-9."""

    """AC-9, retargeted by emit-batch-result-script/task0002 (FR7): the
    pre-change texts above are kept as the base-commit literals. The two
    sections no longer stay byte-identical on purpose -- `## Result format`
    is rewritten to the emission rule and `## Escaping` is removed -- so the
    tests assert exactly that. The method names are kept because records
    cite them."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.sections = _sections(cls.text)

    def test_result_format_section_unchanged(self):
        self.assertNotEqual(self.sections["Result format"], RESULT_FORMAT_TEXT)
        self.assertIn(SCRIPT_INVOCATION, self.sections["Result format"])
        self.assertNotIn("```yaml", self.sections["Result format"])

    def test_escaping_section_unchanged(self):
        self.assertNotIn("Escaping", self.sections)
        self.assertNotIn(ESCAPING_TEXT.strip(), self.text)


# -- AC-3: Field values bullet order + detail/resume_conditions/derivation --


class TestFieldValuesBulletOrderAndDerivations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(CONTRACT_PATH))["Field values"]

    def test_bullet_order_matches_sc1(self):
        _assert_field_values_bullet_order_matches_sc1(self, self.section)

    def test_detail_bullet_states_normalization_before_escaping(self):
        """Retargeted by emit-batch-result-script/task0002: the `detail`
        bullet no longer states the normalization mechanics (the script owns
        them); it only says the script normalizes the whitespace inside a
        carried command string."""
        bullet = _normalize(_field_values_bullet(self.section, "detail"))
        self.assertTrue(bullet)
        self.assertIn(
            "the script normalizes the whitespace inside a carried command string",
            bullet,
        )
        for gone in (
            "Before escaping", "collapsed to one", "non-empty guarantee",
            "placeholder", "`## Escaping`",
        ):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, bullet)

    def test_resume_conditions_bullet_states_normalization_not_applied(self):
        """Retargeted by emit-batch-result-script/task0002: the bullet says
        the script does not normalize `resume_conditions` as it does
        `detail`, and keeps its line breaks, indentation and trailing
        spaces."""
        bullet = _normalize(_field_values_bullet(self.section, "resume_conditions"))
        self.assertIn("The script does not normalize it as it does `detail`", bullet)
        self.assertIn("are kept, never collapsed", bullet)
        self.assertIn("the script keeps the line break as an escape", bullet)
        self.assertNotIn("NOT put through", bullet)
        self.assertNotIn("`## Escaping`", bullet)

    def test_resume_conditions_bullet_states_per_state_rule(self):
        """AC-7/SC11 (f): non-whitespace wording, replacing the old
        non-empty pin (FR22)."""
        _assert_resume_conditions_presence_rule_stated(self, self.section)

    def test_feature_bullet_states_derivation_and_empty_case(self):
        normalized = _normalize(self.section)
        self.assertIn("the feature slug", normalized)
        self.assertIn("empty before resolution", normalized)
        self.assertIn("slug pattern", normalized)
        self.assertIn("no value is ever guessed from a task description", normalized)

    def test_feature_bullet_states_slug_pattern_literal(self):
        """AC-6/SC11 (e)."""
        _assert_feature_bullet_states_slug_pattern_literal(self, self.section)

    def test_branch_bullet_states_derivation_and_empty_case(self):
        normalized = _normalize(self.section)
        self.assertIn("the integration branch name", normalized)
        self.assertIn(
            "empty until this run has created or confirmed an integration branch",
            normalized,
        )

    def test_pr_url_bullet_states_derivation_and_empty_case(self):
        normalized = _normalize(self.section)
        self.assertIn("the created pull request's bare URL", normalized)
        self.assertIn("empty otherwise", normalized)

    def test_detail_bullet_states_delimiter_and_byte_verbatim_disclosure(self):
        """AC-3/SC11 (c)."""
        _assert_detail_delimiter_and_byte_verbatim_disclosure_stated(
            self, self.section
        )

    def test_in_full_loading_rule_and_redaction_exception_stated(self):
        """AC-2/SC11 (b)."""
        _assert_in_full_loading_rule_stated(self, self.section)


# -- Negative proofs for the NEW matchers ------------------------------------


FORGED_RESULT_FORMAT_MISSING_KEY = (
    "```yaml\n"
    'state: "stopped"\n'
    'step: "implement"\n'
    'reason: "step_stuck"\n'
    'detail: "x"\n'
    'feature: "f"\n'
    'branch: "b"\n'
    'pr_url: ""\n'
    "```\n"
)

FORGED_RESULT_FORMAT_WRONG_ORDER = (
    "```yaml\n"
    'step: "implement"\n'
    'state: "stopped"\n'
    'reason: "step_stuck"\n'
    'detail: "x"\n'
    'feature: "f"\n'
    'branch: "b"\n'
    'pr_url: ""\n'
    'resume_conditions: ""\n'
    "```\n"
)


class TestResultFormatExampleMatcherNegativeProof(unittest.TestCase):
    def test_missing_key_example_is_otherwise_well_formed(self):
        keys, count = _extract_result_format_example(FORGED_RESULT_FORMAT_MISSING_KEY)
        self.assertEqual(keys, SC1_KEYS[:-1])
        self.assertEqual(count, 7)

    def test_missing_key_example_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_result_format_example_matches_sc1(
                self, FORGED_RESULT_FORMAT_MISSING_KEY
            )

    def test_wrong_order_example_is_otherwise_well_formed(self):
        keys, count = _extract_result_format_example(FORGED_RESULT_FORMAT_WRONG_ORDER)
        self.assertEqual(set(keys), set(SC1_KEYS))
        self.assertEqual(count, 8)

    def test_wrong_order_example_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_result_format_example_matches_sc1(
                self, FORGED_RESULT_FORMAT_WRONG_ORDER
            )


FORGED_ESCAPING_TABLE_ALTERED = (
    "| Source character | Emitted |\n"
    "|---|---|\n"
    "| `\\` | `\\\\` |\n"
    '| `"` | `\\"` |\n'
    "| CR (U+000D) | `\\r` |\n"
    "| LF (U+000A) | `\\q` |\n"  # altered: should be `\n`
    "| TAB (U+0009) | `\\t` |\n"
)


class TestEscapingTableMatcherNegativeProof(unittest.TestCase):
    def test_altered_table_is_otherwise_well_formed(self):
        pairs = _extract_escaping_table(FORGED_ESCAPING_TABLE_ALTERED)
        self.assertEqual(len(pairs), 5)
        self.assertEqual(pairs[0], SC3_ESCAPING_PAIRS[0])

    def test_altered_mapping_is_rejected(self):
        pairs = _extract_escaping_table(FORGED_ESCAPING_TABLE_ALTERED)
        with self.assertRaises(AssertionError):
            _assert_escaping_table_matches_sc3(self, pairs)


FORGED_FIELD_VALUES_MISSING_BULLET = (
    "- `state` — the run's terminal outcome.\n"
    "- `step` — a closed value domain.\n"
    "- `detail` — a human-facing description.\n"
    "- `feature` — the feature slug.\n"
    "- `branch` — the integration branch name.\n"
    "- `pr_url` — the created pull request's bare URL.\n"
)

FORGED_FIELD_VALUES_WRONG_ORDER = (
    "- `step` — a closed value domain.\n"
    "- `state` — the run's terminal outcome.\n"
    "- `detail` — a human-facing description.\n"
    "- `feature` — the feature slug.\n"
    "- `branch` — the integration branch name.\n"
    "- `pr_url` — the created pull request's bare URL.\n"
    "- `resume_conditions` — the stop-recovery guidance.\n"
)


# The pre-change bullet set (retargeted by emit-batch-result-script/task0002):
# the same seven bullets plus the removed `reason` bullet.
FORGED_FIELD_VALUES_WITH_REASON_BULLET = (
    "- `state` — the run's terminal outcome.\n"
    "- `step` — a closed value domain.\n"
    "- `reason` — one of fourteen documented values.\n"
    "- `detail` — a human-facing description.\n"
    "- `feature` — the feature slug.\n"
    "- `branch` — the integration branch name.\n"
    "- `pr_url` — the created pull request's bare URL.\n"
    "- `resume_conditions` — the stop-recovery guidance.\n"
)


class TestFieldValuesBulletOrderMatcherNegativeProof(unittest.TestCase):
    def test_pre_change_bullet_set_with_a_reason_bullet_is_otherwise_well_formed(self):
        order = _extract_field_values_bullet_order(
            FORGED_FIELD_VALUES_WITH_REASON_BULLET
        )
        self.assertEqual(order, SC1_KEYS)

    def test_pre_change_bullet_set_with_a_reason_bullet_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_field_values_bullet_order_matches_sc1(
                self, FORGED_FIELD_VALUES_WITH_REASON_BULLET
            )

    def test_missing_bullet_sample_is_otherwise_well_formed(self):
        order = _extract_field_values_bullet_order(FORGED_FIELD_VALUES_MISSING_BULLET)
        self.assertEqual(order, FIELD_VALUES_KEYS[:-1])

    def test_missing_bullet_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_field_values_bullet_order_matches_sc1(
                self, FORGED_FIELD_VALUES_MISSING_BULLET
            )

    def test_wrong_order_sample_is_otherwise_well_formed(self):
        order = _extract_field_values_bullet_order(FORGED_FIELD_VALUES_WRONG_ORDER)
        self.assertEqual(set(order), set(FIELD_VALUES_KEYS))

    def test_wrong_order_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_field_values_bullet_order_matches_sc1(
                self, FORGED_FIELD_VALUES_WRONG_ORDER
            )


# -- AC-2 (task0008): in-full loading rule matcher negative proof ----------

FORGED_FIELD_VALUES_MISSING_REDACTION_EXCEPTION = (
    "- Every audit item `batch-mode.md`'s `## Reporting` enumerates is "
    "carried in full inside `detail`; the stop-recovery guidance above is "
    "carried in full inside `resume_conditions`. A count alone, or a "
    "pointer alone, satisfies neither. The item list stays "
    "`batch-mode.md`'s `## Reporting` to own and is not reproduced here."
)


class TestInFullLoadingRuleMatcherNegativeProof(unittest.TestCase):
    def test_forged_missing_redaction_exception_is_otherwise_well_formed(self):
        normalized = _normalize(FORGED_FIELD_VALUES_MISSING_REDACTION_EXCEPTION)
        self.assertIn("carried in full inside `detail`", normalized)
        self.assertIn("carried in full inside `resume_conditions`", normalized)
        self.assertIn("batch-mode.md`'s `## Reporting`", normalized)
        self.assertIn("not reproduced here", normalized)

    def test_missing_redaction_exception_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_in_full_loading_rule_stated(
                self, FORGED_FIELD_VALUES_MISSING_REDACTION_EXCEPTION
            )


# -- AC-3 (task0008): detail delimiter / byte-verbatim matcher negative proof

FORGED_DETAIL_BULLET_OLD_WORDING = (
    "- `detail` — a human-facing, non-empty description. Before escaping, "
    "its value is normalized: every CR, LF and TAB in it is replaced with "
    "a single space, runs of spaces are then collapsed to one, and the "
    "result is trimmed; if the normalized value would be empty, a fixed "
    "non-empty placeholder is substituted instead, so the non-empty "
    "guarantee always holds. `## Escaping`'s rule is then applied to "
    "whatever remains."
)


class TestDetailDelimiterMatcherNegativeProof(unittest.TestCase):
    """The forged sample is the real pre-change `detail` bullet,
    verbatim -- it already states the normalization rule, but neither the
    item delimiter nor the byte-verbatim disclosure."""

    def test_forged_old_bullet_is_otherwise_well_formed(self):
        normalized = _normalize(FORGED_DETAIL_BULLET_OLD_WORDING)
        self.assertIn("Before escaping", normalized)
        self.assertIn("collapsed to one", normalized)
        self.assertIn("non-empty guarantee", normalized)

    def test_missing_delimiter_and_disclosure_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_detail_delimiter_and_byte_verbatim_disclosure_stated(
                self, FORGED_DETAIL_BULLET_OLD_WORDING
            )


# -- AC-6 (task0008): feature slug pattern literal matcher negative proof --

FORGED_FEATURE_BULLET_WITHOUT_PATTERN_LITERAL = (
    "- `feature` — the feature slug: the confirmed slug once the feature "
    "is resolved; empty before resolution, except at Step 0's git-setup "
    "abort when a supplied name matches the slug pattern, in which case "
    "`feature` carries that supplied name. A supplied name that fails the "
    "slug pattern is never used, and no value is ever guessed from a task "
    "description or from an existing branch — those cases, and Step A's "
    "feature-resolution abort, leave `feature` empty."
)


class TestFeatureBulletSlugPatternMatcherNegativeProof(unittest.TestCase):
    """The forged sample is the real pre-change `feature` bullet,
    verbatim -- it already names "the slug pattern" twice, but never the
    pattern literal."""

    def test_forged_old_bullet_is_otherwise_well_formed(self):
        self.assertIn("slug pattern", FORGED_FEATURE_BULLET_WITHOUT_PATTERN_LITERAL)
        self.assertIn(
            "the feature slug", FORGED_FEATURE_BULLET_WITHOUT_PATTERN_LITERAL
        )

    def test_missing_pattern_literal_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_feature_bullet_states_slug_pattern_literal(
                self, FORGED_FEATURE_BULLET_WITHOUT_PATTERN_LITERAL
            )


# -- AC-7 (task0008): resume_conditions presence rule matcher negative proof

FORGED_RESUME_CONDITIONS_OLD_WORDING = (
    "- `resume_conditions` — the stop-recovery guidance: non-empty "
    "whenever `state` is `stopped`, empty for every other `state`. Its "
    "value is NOT put through `detail`'s normalization: any Markdown "
    "newlines, indentation and trailing spaces it carries survive as "
    "`## Escaping`'s escapes rather than being collapsed."
)


class TestResumeConditionsPresenceRuleMatcherNegativeProof(unittest.TestCase):
    """The forged sample is the real pre-change `resume_conditions`
    bullet, verbatim -- it states presence and the normalization
    exemption, but with the old `non-empty whenever` wording FR22 retires."""

    def test_forged_old_wording_is_otherwise_well_formed(self):
        normalized = _normalize(FORGED_RESUME_CONDITIONS_OLD_WORDING)
        self.assertIn("stop-recovery guidance", normalized)
        self.assertIn("empty for every other `state`", normalized)
        self.assertIn("NOT put through `detail`'s normalization", normalized)

    def test_old_wording_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_resume_conditions_presence_rule_stated(
                self, FORGED_RESUME_CONDITIONS_OLD_WORDING
            )


class TestSc5LiteralGuardMatcher(unittest.TestCase):
    """NFR4: negative proof + non-vacuity guard for `_assert_no_sc5_literals`,
    plus a false-positive proof over ordinary English prose that legitimately
    contains "detail:" / "feature:" substrings (`batch-mode.md`'s own "Full
    detail:" / "a feature:" wording)."""

    def test_key_colon_citation_is_rejected(self):
        forged = "See the SSOT; the `detail`: field carries the summary."
        with self.assertRaises(AssertionError):
            _assert_no_sc5_literals(self, forged)

    def test_key_equals_citation_is_rejected(self):
        forged = "The result line reads state=stopped step=implement."
        with self.assertRaises(AssertionError):
            _assert_no_sc5_literals(self, forged)

    def test_state_value_shape_is_rejected(self):
        forged = 'The mapping carries state: "phase_done" at the boundary.'
        with self.assertRaises(AssertionError):
            _assert_no_sc5_literals(self, forged)

    def test_reason_code_bare_mention_is_rejected(self):
        forged = "A step_stuck condition ends the run."
        with self.assertRaises(AssertionError):
            _assert_no_sc5_literals(self, forged)

    def test_ordinary_prose_with_key_shaped_english_colons_is_not_flagged(self):
        """Non-vacuity / false-positive proof: `batch-mode.md`'s real,
        pre-existing "Full detail:" and "a feature:" phrasing must not trip
        the guard -- these are ordinary English punctuation, not a
        restated citation."""
        real_text = _read(BATCH_MODE_PATH)
        self.assertIn("Full detail:", real_text)
        _assert_no_sc5_literals(self, real_text)


class TestBatchModePointerSc5Compliance(unittest.TestCase):
    """SC5: `task0001 pins the set in tests/test_batch_stop_contract.py for
    batch-mode.md`. `batch-mode.md` is not edited by this task; this only
    asserts its current content already complies."""

    def test_names_the_contract_document(self):
        text = _read(BATCH_MODE_PATH)
        self.assertIn("references/batch-terminal-line.md", text)

    def test_restates_no_sc5_literal(self):
        _assert_no_sc5_literals(self, _read(BATCH_MODE_PATH))

    def test_names_the_emitting_script_alongside_the_contract_document(self):
        # emit-batch-result-script/task0004 (FR1, FR7): `batch-mode.md` runs
        # `scripts/emit-batch-result.py` and still cites the contract
        # document for the input values. Text-only: the script is never run,
        # imported or stat'ed here.
        text = _read(BATCH_MODE_PATH)
        self.assertIn(
            "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py "
            "INPUT_JSON_PATH",
            text,
        )
        self.assertIn("references/batch-terminal-line.md", text)

    def test_holds_no_result_line_shaped_line(self):
        # emit-batch-result-script/task0004 (AC-1): naming the script adds no
        # `key: "value"` result line to the pointer document.
        text = _read(BATCH_MODE_PATH)
        for key in SC1_KEYS:
            with self.subTest(key=key):
                self.assertIsNone(
                    re.search(rf'^\s*{key}: "', text, re.MULTILINE),
                    f"a result line for {key!r} was found",
                )


class TestStopReasonCodes(unittest.TestCase):
    """AC-4, retargeted by emit-batch-result-script/task0002 (D2):
    `## Stop reason codes` is removed. The reason-code set is the Reason code
    column of the `## Stop point coverage` table plus the reserved
    `context_budget_reached`, which that section explains. The class and
    method names are kept because records cite them."""

    @classmethod
    def setUpClass(cls):
        cls.sections = _sections(_read(CONTRACT_PATH))
        cls.section = cls.sections["Stop point coverage"]
        cls.codes = _distinct_coverage_codes(cls.section)

    def test_table_has_rows(self):
        self.assertTrue(self.codes)

    def test_codes_are_well_formed(self):
        _assert_well_formed_code_list(self, self.codes)

    def test_extracted_set_equals_the_thirteen_fixed_codes(self):
        # stop-reason-coverage/task0001 adds `unmapped_stop`, making
        # REASON_CODES thirteen members (was twelve). git-binding-change-stop/
        # task0003 adds `git_binding_changed`, making it fourteen (the method
        # name is kept because other records cite it by ID).
        self.assertEqual(set(self.codes), REASON_CODES)

    def test_section_stated_count_equals_table_row_count(self):
        """The removed section stated the count; now the fourteen distinct
        codes sit in the fifteen rows of the coverage table."""
        self.assertNotIn("Stop reason codes", self.sections)
        self.assertEqual(len(self.codes), 14)
        self.assertEqual(len(self.codes), len(REASON_CODES))
        self.assertEqual(len(_extract_coverage_table(self.section)), 15)

    def test_context_budget_reached_documented_as_fourteenth_never_emitted(self):
        """AC-4: the reserved `context_budget_reached` is explained by the
        coverage section: it is a member of the closed reason-code set that
        em-workflow never emits."""
        normalized = _normalize(self.section)
        self.assertIn(f"`{CONTEXT_BUDGET_REACHED}`", self.section)
        self.assertIn("closed reason-code set", normalized)
        self.assertIn("never emits it", normalized)
        # AC-4: absent from the coverage table (checked structurally in
        # TestStopPointCoverage.test_context_budget_reached_absent_from_coverage_table).

    def test_context_budget_reached_absent_as_table_row(self):
        """The coverage table never binds `context_budget_reached` to a stop
        point (the fourteen codes above are the only bound ones)."""
        self.assertNotIn(CONTEXT_BUDGET_REACHED, self.codes)

    def test_none_documented_as_reserved_for_non_stop_states(self):
        """Retargeted: `none` is not a coverage code, and the script gives it
        to the five non-stop `stop_point` values only
        (batch-result-doc-test-drift/task0002: `## Result format` states no
        `reason` any more, so the pair is the script's)."""
        text = _read(CONTRACT_PATH)
        self.assertNotIn("none", self.codes)
        result_format = _normalize(self.sections["Result format"])
        self.assertEqual(result_format.count("`reason` `none`"), 0)
        _, names = _documented_stop_points(text)
        coverage = dict(_extract_coverage_table(self.section))
        non_stop = [name for name in names if name not in coverage]
        self.assertEqual(len(non_stop), 5)
        outcomes = _probed_outcomes()
        self.assertEqual([outcomes[name][1] for name in non_stop], ["none"] * 5)
        self.assertEqual(
            sorted(name for name in names if outcomes[name][1] == "none"),
            sorted(non_stop),
        )
        self.assertNotIn(NONE_RESERVED_OLD_PHRASE_STOP_REASON_CODES, text)

    def test_states_step_and_detail_fields_also_carried(self):
        """Retargeted: `## Result format` names `step` and `detail` among the
        seven input keys."""
        result_format = self.sections["Result format"]
        self.assertIn("`step`", result_format)
        self.assertIn("`detail`", result_format)

    def test_extractor_ignores_reason_codes_mentioned_only_in_prose(self):
        sample = (
            "| Code | Meaning | Applies to `state` |\n"
            "|---|---|---|\n"
            "| `step_stuck` | a stuck step | `stopped` |\n"
            "\n"
            "The code `git_setup_aborted` is mentioned here in prose only, "
            "never as a table row.\n"
        )
        self.assertEqual(_extract_reason_code_table(sample), ["step_stuck"])


FORGED_GATE_FAIL_CLOSED_REENUMERATION = (
    "A gate was classified fail-closed: `category: security`, `category: "
    "license`, and `reversible: false` abort in interactive; in both modes "
    "per references/question-resolution.md."
)


class TestGateFailClosedCoverageWording(unittest.TestCase):
    """Retargeted by emit-batch-result-script/task0002 (D2): the reason-code
    table's `gate_fail_closed` meaning cell is removed with the table. The
    live document keeps the two coverage rows bound to `gate_fail_closed`,
    each naming its source document and re-enumerating no abort."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.section = _sections(cls.text)["Stop point coverage"]
        cls.rows = [
            row
            for row in _table_rows(cls.section)
            if _first_column_code(row[1]) == "gate_fail_closed"
        ]

    def test_meaning_cell_found(self):
        self.assertEqual(
            sorted(_first_column_code(row[0]) for row in self.rows),
            ["command-refusal", "fail-closed-abort"],
            "the two coverage rows bound to `gate_fail_closed` are missing",
        )

    def test_coverage_wording_stated(self):
        sources = {
            _first_column_code(row[0]): _first_column_code(row[2])
            for row in self.rows
        }
        self.assertEqual(
            sources,
            {
                "fail-closed-abort": "references/question-resolution.md",
                "command-refusal": "references/batch-policies.yaml",
            },
        )
        for leaked_term in (
            "category: security",
            "category: license",
            "reversible: false",
        ):
            self.assertNotIn(leaked_term, self.section)

    def test_old_flat_wording_is_gone(self):
        self.assertNotIn(
            "A gate was classified fail-closed and the phase aborted",
            self.text,
        )


class TestGateFailClosedCoverageWordingMatcherNegativeProof(unittest.TestCase):
    def test_forged_reenumeration_is_otherwise_well_formed(self):
        self.assertIn("both modes", FORGED_GATE_FAIL_CLOSED_REENUMERATION)
        self.assertIn("interactive", FORGED_GATE_FAIL_CLOSED_REENUMERATION)
        self.assertIn(
            "references/question-resolution.md",
            FORGED_GATE_FAIL_CLOSED_REENUMERATION,
        )

    def test_forged_reenumeration_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_gate_fail_closed_coverage_wording_stated(
                self, FORGED_GATE_FAIL_CLOSED_REENUMERATION
            )


FORGED_DUPLICATE_CODE_TABLE = (
    "| Code | Meaning | Applies to `state` |\n"
    "|---|---|---|\n"
    "| `step_stuck` | first occurrence | `stopped` |\n"
    "| `step_stuck` | second occurrence | `stopped` |\n"
)

FORGED_EMPTY_CELL_TABLE = (
    "| Code | Meaning | Applies to `state` |\n"
    "|---|---|---|\n"
    "| `step_stuck` | well formed row | `stopped` |\n"
    "|  | missing code | `stopped` |\n"
)


class TestReasonCodeExtractorNegativeProofs(unittest.TestCase):
    def test_duplicate_table_is_otherwise_well_formed(self):
        codes = _extract_reason_code_table(FORGED_DUPLICATE_CODE_TABLE)
        self.assertEqual(codes, ["step_stuck", "step_stuck"])

    def test_duplicate_code_is_rejected(self):
        codes = _extract_reason_code_table(FORGED_DUPLICATE_CODE_TABLE)
        with self.assertRaises(AssertionError):
            _assert_well_formed_code_list(self, codes)

    def test_empty_cell_table_is_otherwise_well_formed(self):
        codes = _extract_reason_code_table(FORGED_EMPTY_CELL_TABLE)
        self.assertEqual(len(codes), 2)
        self.assertEqual(codes[0], "step_stuck")

    def test_empty_first_cell_is_rejected(self):
        codes = _extract_reason_code_table(FORGED_EMPTY_CELL_TABLE)
        with self.assertRaises(AssertionError):
            _assert_well_formed_code_list(self, codes)


FORGED_FIELD_VALUES_REASON_BULLET_OLD_RESTRICTIVE = (
    "- `reason` — one of the eleven stop reason codes listed below, or the "
    "reserved value `none` (used only when `state=completed`)."
)

FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE = (
    "The value `none` is reserved for `state=completed`; it is not itself a "
    "stop reason code and is never used together with `state=stopped`. Every "
    "stop line also carries a `step` field alongside `reason`, and always "
    "carries a `detail` field."
)


def _assert_none_reserved_for_non_stop_states_stated(test, section_text, old_phrase):
    """`none` is reserved for the non-stop terminal states -- `state`
    `completed` and `state` `phase_done` -- named together in the same
    passage, with the old `state=completed`-only restrictive phrasing
    (`old_phrase`, verbatim from before this feature's earlier rework
    round) gone."""
    normalized = _normalize(section_text)
    test.assertIn("`none`", section_text)
    test.assertIn("reserved", normalized)
    # Normalized rather than raw: the two-token phrase can legitimately be
    # split across a hard line-wrap in the source document, unlike the
    # single, unsplittable `` `state=completed` `` token this replaces.
    test.assertIn("`state` `completed`", normalized)
    test.assertIn("`state` `phase_done`", normalized)
    test.assertIn("non-stop terminal state", normalized)
    test.assertNotIn(old_phrase, section_text)


class TestNoneReservedRangeMatcherNegativeProofs(unittest.TestCase):
    def test_field_values_forged_bullet_is_otherwise_well_formed(self):
        self.assertIn("`none`", FORGED_FIELD_VALUES_REASON_BULLET_OLD_RESTRICTIVE)
        self.assertIn("reserved", FORGED_FIELD_VALUES_REASON_BULLET_OLD_RESTRICTIVE)
        self.assertIn(
            "`state=completed`", FORGED_FIELD_VALUES_REASON_BULLET_OLD_RESTRICTIVE
        )

    def test_field_values_old_restrictive_phrasing_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_none_reserved_for_non_stop_states_stated(
                self,
                FORGED_FIELD_VALUES_REASON_BULLET_OLD_RESTRICTIVE,
                NONE_RESERVED_OLD_PHRASE_FIELD_VALUES,
            )

    def test_stop_reason_codes_forged_prose_is_otherwise_well_formed(self):
        self.assertIn("`none`", FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE)
        self.assertIn("reserved", FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE)
        self.assertIn(
            "`state=completed`", FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE
        )
        self.assertIn("`step`", FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE)
        self.assertIn("`detail`", FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE)

    def test_stop_reason_codes_old_restrictive_phrasing_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_none_reserved_for_non_stop_states_stated(
                self,
                FORGED_STOP_REASON_CODES_PROSE_OLD_RESTRICTIVE,
                NONE_RESERVED_OLD_PHRASE_STOP_REASON_CODES,
            )


def _assert_step_precedence_stated(test, field_values_section_text):
    """The general executed-step rule, and the two rules that take
    precedence over it (the `no-step` sentinel; the rule for `state`
    `completed`), stated with a readable priority relation."""
    normalized = _normalize(field_values_section_text)
    test.assertIn("names the step EXECUTED in that turn", normalized)
    test.assertIn("take precedence over the general rule", normalized)
    test.assertIn("`no-step`", field_values_section_text)
    # Normalized: the two-token phrase can be split across a hard line-wrap.
    test.assertIn("`state` `completed`", normalized)
    test.assertIn("`retrospect`", field_values_section_text)


def _assert_step_c_asymmetry_stated(test, field_values_section_text):
    """A Step C turn's value differs by outcome -- `retrospect` on normal
    completion, `no-step` on `step-c-abort`."""
    normalized = _normalize(field_values_section_text)
    test.assertIn("Step C is not a `workflow.yaml` step", normalized)
    test.assertIn("normal completion is `retrospect`", normalized)
    test.assertIn("`step-c-abort` is `no-step`", normalized)


def _extract_step_value_domain(field_values_section_text):
    """Extracts the closed `step` value domain declared at the FRONT of the
    `## Field values` `step` bullet -- the backticked `workflow.yaml` step
    ids inside the declaration's own parenthesized list, plus the
    backticked sentinel that closes it. Structural, matched against
    normalized text, not a prose substring search over the whole bullet."""
    match = STEP_DOMAIN_DECLARATION_RE.search(_normalize(field_values_section_text))
    if match is None:
        return set()
    step_ids = set(_BACKTICK_WORD_TOKEN_RE.findall(match.group(1)))
    return step_ids | {match.group(2)}


STEP_DOMAIN_DECLARATION_RE = re.compile(
    r"`step` — a closed value domain: one of the seven "
    r"`workflow\.yaml` step ids \(([^)]*)\), or the single sentinel "
    r"`([a-z-]+)`\."
)
_BACKTICK_WORD_TOKEN_RE = re.compile(r"`([a-z][a-z0-9-]*)`")


def _assert_step_value_domain_declared(test, field_values_section_text, expected_domain):
    domain = _extract_step_value_domain(field_values_section_text)
    test.assertTrue(
        domain,
        "no `step` value-domain declaration found at the front of the "
        "`step` bullet",
    )
    test.assertEqual(domain, expected_domain)


FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE = (
    "`step` — a `workflow.yaml` step id (`create-spec`, `design`, "
    "`create-plan`, `implement`, `review`, `verify`, `retrospect`), or the "
    "single sentinel `no-step`. `no-step` applies whenever no "
    "`workflow.yaml` step is in effect at the stop point: "
    "`stop-condition-6` (Step 0's git-setup abort), `step-a-abort` (Step "
    "A's feature-resolution failure), and `step-c-abort` (Step C's abort "
    "— every workflow step has already completed by then, and the stop "
    "happens outside any of them). `step` always names the step EXECUTED "
    "in that turn, never the step the next launch resumes at; at the "
    "verify-fail rework boundary the value is `verify`, even though the "
    "next launch resumes at `implement`. When `state` is `completed` the "
    "value is always `retrospect` — the final workflow step, which a "
    "completed run has always reached."
)


class TestStepPrecedenceMatcherNegativeProof(unittest.TestCase):
    def test_forged_old_bullet_is_otherwise_well_formed(self):
        self.assertIn(
            "names the step EXECUTED in that turn",
            _normalize(FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE),
        )
        self.assertIn("`no-step`", FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE)
        self.assertIn("`retrospect`", FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE)

    def test_missing_precedence_wording_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_step_precedence_stated(
                self, FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE
            )


class TestStepCAsymmetryMatcherNegativeProof(unittest.TestCase):
    def test_forged_old_bullet_is_otherwise_well_formed(self):
        self.assertIn("`step-c-abort`", FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE)
        self.assertIn("`retrospect`", FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE)

    def test_missing_asymmetry_wording_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_step_c_asymmetry_stated(
                self, FORGED_OLD_STEP_BULLET_WITHOUT_PRECEDENCE
            )


FORGED_STEP_BULLET_WITHOUT_DOMAIN_DECLARATION = (
    "`step` — the general rule: `step` names the step EXECUTED in that "
    "turn, never the step the next launch resumes at; at the "
    "verify-fail rework boundary the value is `verify`, even though "
    "the next launch resumes at `implement`. Two rules take precedence "
    "over the general rule: the single sentinel `no-step`, and the rule "
    "for `state` `completed`. `no-step` applies whenever no "
    "`workflow.yaml` step is in effect at the stop point: "
    "`stop-condition-6` (Step 0's git-setup abort), `step-a-abort` "
    "(Step A's feature-resolution failure), and `step-c-abort` (Step "
    "C's abort — every workflow step has already completed by then, "
    "and the stop happens outside any of them). When `state` is "
    "`completed` the value is always `retrospect` — the final workflow "
    "step, which a completed run has always reached. Because Step C is "
    "not a `workflow.yaml` step, a turn that executes Step C takes its "
    "value from whichever precedence rule applies rather than from the "
    "general rule: normal completion is `retrospect` (the `state` "
    "`completed` rule), while `step-c-abort` is `no-step` (the "
    "sentinel rule) — this asymmetry is intentional, not an omission."
)


class TestStepValueDomainMatcherNegativeProof(unittest.TestCase):
    def test_forged_bullet_is_otherwise_well_formed(self):
        normalized = _normalize(FORGED_STEP_BULLET_WITHOUT_DOMAIN_DECLARATION)
        self.assertIn("names the step EXECUTED in that turn", normalized)
        self.assertIn("take precedence over the general rule", normalized)
        self.assertIn("Step C is not a `workflow.yaml` step", normalized)

    def test_missing_domain_declaration_is_rejected(self):
        self.assertEqual(
            _extract_step_value_domain(FORGED_STEP_BULLET_WITHOUT_DOMAIN_DECLARATION),
            set(),
        )
        with self.assertRaises(AssertionError):
            _assert_step_value_domain_declared(
                self,
                FORGED_STEP_BULLET_WITHOUT_DOMAIN_DECLARATION,
                STEP_VALUE_DOMAIN,
            )


class TestNoStepAnchorUnaffectedByDomainDeclaration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(CONTRACT_PATH))["Field values"]

    def test_anchor_matches_on_one_physical_line(self):
        match = NO_STEP_BULLET_RE.search(self.section)
        self.assertIsNotNone(
            match,
            "the `` `no-step` applies whenever `` anchor did not match -- "
            "likely a hard wrap inside the anchor phrase, which silently "
            "empties the extraction",
        )

    def test_extracted_stop_points_still_match_the_coverage_table(self):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        coverage_keys = {
            key for key, _code in _extract_coverage_table(coverage_section)
        }
        extracted = _extract_no_step_stop_points(self.section)
        self.assertEqual(extracted, NO_STEP_STOP_POINTS)
        self.assertTrue(extracted <= coverage_keys)

    def test_create_spec_and_create_plan_are_excluded(self):
        extracted = _extract_no_step_stop_points(self.section)
        self.assertNotIn("create-spec", extracted)
        self.assertNotIn("create-plan", extracted)


# -- task0002 (FR6/TS-7): condition-based `no-step` wording -----------------


def _assert_no_step_condition_based_wording_stated(test, field_values_section_text):
    """TS-7 (FR6): the `no-step` bullet states the executed-step /
    outside-Step-B condition (which governs, with the named stop points as
    non-exhaustive examples), the stop-condition-4 case with its fallback
    to the general rule, and the Step A.5 case naming the refusal-pattern
    hard fail in prose only (never by a backticked coverage key, D4)."""
    normalized = _normalize(field_values_section_text)
    test.assertIn(
        "no `workflow.yaml` step was executed in that turn, or the stop "
        "occurs outside Step B",
        normalized,
    )
    test.assertIn("examples, not an exhaustive list", normalized)
    test.assertIn(
        "`stop-condition-4` stop takes `no-step` when no step was "
        "executed in that turn",
        normalized,
    )
    test.assertIn("otherwise the general rule applies", normalized)
    test.assertIn("raised in Step A.5", normalized)
    test.assertIn("command-approval refusal-pattern hard fail", normalized)


# Real pre-change `step` bullet, verbatim (captured from the base commit
# before this task's edit) -- the forged sample for TS-7's negative proof.
# It already carries the domain declaration, the general rule, the
# precedence sentence and the Step C asymmetry (all untouched by this
# task), but its `no-step` clause is the retired, condition-less
# enumeration: no executed-step/outside-Step-B condition, no example
# framing, no stop-condition-4 case and no Step A.5 case.
PRE_CHANGE_STEP_BULLET = (
    "- `step` — a closed value domain: one of the seven `workflow.yaml` step\n"
    "  ids (`create-spec`, `design`, `create-plan`, `implement`, `review`,\n"
    "  `verify`, `retrospect`), or the single sentinel `no-step`. The general\n"
    "  rule: `step` names the step EXECUTED in that turn, never the step the\n"
    "  next launch resumes at; at the verify-fail rework boundary the value is\n"
    "  `verify`, even though the next launch resumes at `implement`. Two rules\n"
    "  take precedence over the general rule: the single sentinel `no-step`,\n"
    "  and the rule for `state` `completed`. `no-step` applies whenever no\n"
    "  `workflow.yaml` step is in effect at the stop point: `stop-condition-6`\n"
    "  (Step 0's git-setup abort), `step-a-abort` (Step A's feature-resolution\n"
    "  failure), and `step-c-abort` (Step C's abort — every workflow step has\n"
    "  already completed by then, and the stop happens outside any of them).\n"
    "  When `state` is `completed` the value is always `retrospect` — the\n"
    "  final workflow step, which a completed run has always reached. Because\n"
    "  Step C is not a `workflow.yaml` step, a turn that executes Step C takes\n"
    "  its value from whichever precedence rule applies rather than from the\n"
    "  general rule: normal completion is `retrospect` (the `state` `completed`\n"
    "  rule), while `step-c-abort` is `no-step` (the sentinel rule) — this\n"
    "  asymmetry is intentional, not an omission.\n"
)


class TestNoStepConditionBasedWordingMatcherNegativeProof(unittest.TestCase):
    """TS-7 (FR6): the forged sample is the real pre-change `step` bullet,
    verbatim -- it still matches the `no-step` anchor and still yields its
    (pre-change, three-member) key set, but states none of the new
    condition-based wording."""

    def test_pre_change_bullet_is_otherwise_well_formed(self):
        match = NO_STEP_BULLET_RE.search(PRE_CHANGE_STEP_BULLET)
        self.assertIsNotNone(
            match, "the pre-change bullet must still match the `no-step` anchor"
        )
        extracted = _extract_no_step_stop_points(PRE_CHANGE_STEP_BULLET)
        self.assertEqual(extracted, PRE_CHANGE_NO_STEP_STOP_POINTS)

    def test_pre_change_bullet_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_no_step_condition_based_wording_stated(
                self, PRE_CHANGE_STEP_BULLET
            )


class TestStopPointCoverage(unittest.TestCase):
    """AC-4."""

    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        cls.pairs = _extract_coverage_table(cls.section)

    def test_table_has_rows(self):
        self.assertTrue(self.pairs)

    def test_bidirectional_coverage(self):
        _assert_bidirectional_coverage(self, self.pairs, STOP_POINT_KEYS, REASON_CODES)

    def test_pairing_matches_expected_key_code_mapping(self):
        self.assertEqual(dict(self.pairs), dict(_KEY_CODE_PAIRS_IN_ORDER))

    def test_each_row_names_a_source_document(self):
        rows = _table_rows(self.section)
        for row in rows:
            with self.subTest(row=row):
                self.assertTrue(row[2].strip())

    def test_source_paths_resolve_to_existing_files(self):
        cells = _extract_coverage_source_cells(self.section)
        _assert_source_paths_resolve(self, cells)

    def test_source_column_intro_claims_only_naming(self):
        self.assertNotIn("owns (defines)", self.section)
        self.assertIn("names the document", _normalize(self.section))

    def test_precedence_rule_stated(self):
        _assert_precedence_rule_stated(self, self.section)

    def test_docs_commit_conflict_no_status_stated(self):
        """task0002/TS-9 (FR7)."""
        _assert_docs_commit_conflict_no_status_stated(self, self.section)

    def test_context_budget_reached_exception_stated(self):
        _assert_context_budget_reached_exception_stated(self, self.section)

    def test_context_budget_reached_absent_from_coverage_table(self):
        """AC-4: a forged domain that adds the reserved code as a coverage
        row is rejected by the bidirectional-coverage matcher (its code-set
        would then exceed REASON_CODES, the fourteen-member set the matcher
        checks against)."""
        codes_seen = {code for _key, code in self.pairs}
        self.assertNotIn(CONTEXT_BUDGET_REACHED, codes_seen)


class TestCoverageMatcherRejectsTwelfthCodeAsRow(unittest.TestCase):
    """AC-4 negative proof: a forged coverage table that adds
    `context_budget_reached` as an extra row is rejected -- the matcher's
    `expected_codes` set (REASON_CODES, thirteen members as of stop-reason-
    coverage/task0001, fourteen as of git-binding-change-stop/task0003) does not contain it, so the "every bound code is a
    member of expected_codes" check fires."""

    def test_forged_table_with_reserved_code_row_is_otherwise_well_formed(self):
        forged = _forged_coverage_table(
            _KEY_CODE_PAIRS_IN_ORDER + [("docs-commit-conflict", CONTEXT_BUDGET_REACHED)]
        )
        pairs = _extract_coverage_table(forged)
        self.assertEqual(len(pairs), len(_KEY_CODE_PAIRS_IN_ORDER) + 1)

    def test_coverage_row_added_for_reserved_code_is_rejected(self):
        forged = _forged_coverage_table(
            _KEY_CODE_PAIRS_IN_ORDER + [("docs-commit-conflict", CONTEXT_BUDGET_REACHED)]
        )
        pairs = _extract_coverage_table(forged)
        with self.assertRaises(AssertionError):
            _assert_bidirectional_coverage(self, pairs, STOP_POINT_KEYS, REASON_CODES)


FORGED_MISSING_KEY_TABLE = _forged_coverage_table(_KEY_CODE_PAIRS_IN_ORDER[:-1])
FORGED_CODE_OUTSIDE_SET_TABLE = _forged_coverage_table(
    [pair for pair in _KEY_CODE_PAIRS_IN_ORDER if pair[0] != "step-c-abort"]
    + [("step-c-abort", "bogus_code")]
)
FORGED_DUPLICATE_KEY_TABLE = _forged_coverage_table(
    _KEY_CODE_PAIRS_IN_ORDER[:-1] + [("stop-condition-2", "completion_aborted")]
)


class TestCoverageMatcherNegativeProofs(unittest.TestCase):
    def test_missing_key_table_parses_into_a_non_empty_pair_of_sets(self):
        pairs = _extract_coverage_table(FORGED_MISSING_KEY_TABLE)
        self.assertEqual(len(pairs), len(_KEY_CODE_PAIRS_IN_ORDER) - 1)
        self.assertTrue({key for key, _code in pairs})
        self.assertTrue({code for _key, code in pairs})

    def test_missing_key_is_rejected(self):
        pairs = _extract_coverage_table(FORGED_MISSING_KEY_TABLE)
        with self.assertRaises(AssertionError):
            _assert_bidirectional_coverage(self, pairs, STOP_POINT_KEYS, REASON_CODES)

    def test_code_outside_set_table_parses_into_a_non_empty_pair_of_sets(self):
        pairs = _extract_coverage_table(FORGED_CODE_OUTSIDE_SET_TABLE)
        self.assertEqual(len(pairs), len(_KEY_CODE_PAIRS_IN_ORDER))
        self.assertTrue({key for key, _code in pairs})
        self.assertTrue({code for _key, code in pairs})

    def test_code_outside_set_is_rejected(self):
        pairs = _extract_coverage_table(FORGED_CODE_OUTSIDE_SET_TABLE)
        with self.assertRaises(AssertionError):
            _assert_bidirectional_coverage(self, pairs, STOP_POINT_KEYS, REASON_CODES)

    def test_duplicate_stop_point_key_table_parses_into_a_non_empty_pair_of_sets(self):
        pairs = _extract_coverage_table(FORGED_DUPLICATE_KEY_TABLE)
        self.assertEqual(len(pairs), len(_KEY_CODE_PAIRS_IN_ORDER))
        self.assertTrue({key for key, _code in pairs})
        self.assertTrue({code for _key, code in pairs})

    def test_duplicate_stop_point_key_is_rejected(self):
        pairs = _extract_coverage_table(FORGED_DUPLICATE_KEY_TABLE)
        with self.assertRaises(AssertionError):
            _assert_bidirectional_coverage(self, pairs, STOP_POINT_KEYS, REASON_CODES)


FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE = _forged_coverage_table(
    _KEY_CODE_PAIRS_IN_ORDER
)


class TestPrecedenceMatcherNegativeProof(unittest.TestCase):
    def test_forged_section_still_parses_into_a_complete_well_formed_table(self):
        pairs = _extract_coverage_table(FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE)
        _assert_bidirectional_coverage(self, pairs, STOP_POINT_KEYS, REASON_CODES)

    def test_missing_precedence_rule_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_precedence_rule_stated(
                self, FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE
            )

    def test_missing_context_budget_reached_exception_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_context_budget_reached_exception_stated(
                self, FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE
            )


# -- task0002 (TS-8/TS-9, FR7/FR8): route-based precedence + no-status ------
# statement matcher negative proofs. The forged sample is the real
# pre-change "Precedence rule:" paragraph, verbatim (captured from the base
# commit before this task's edit) -- it already carries the
# phase-specific-over-generic principle, the three colliding keys and the
# `failed_kind` restriction, but states the retired state-based restriction
# ("no phase-specific row covers") and the retired, inaccurate collective
# status claim ("all three leave a step's status `failed`") rather than the
# new route-based wording and the per-stop-point status claims.

PRE_CHANGE_PRECEDENCE_PARAGRAPH = (
    "Precedence rule: when a stop matches more than one row above, the\n"
    "phase-specific stop point takes precedence over the generic\n"
    "`stop-condition-N` rows, so exactly one code applies.\n"
    "`implement-second-failure`, `verify-rework-cap` and `docs-commit-conflict`\n"
    "are the stop points that can also match `stop-condition-3` — all three\n"
    "leave a step's status `failed`, which is `stop-condition-3`'s own trigger —\n"
    "and in each case the phase-specific row wins. Correspondingly, the\n"
    "`stop-condition-3` row's meaning is restricted to `failed` / `needs_update`\n"
    "states that no phase-specific row covers, and, for the `implement` step's\n"
    "`failed`, further restricted to the cases where `failed_kind` reads\n"
    "`decision`, or where the automatic-resume attempt count has reached its cap\n"
    "per `skills/develop/SKILL.md` (see the `step_needs_intervention` row above)."
)


class TestPrecedenceRuleRouteBasedMatcherNegativeProof(unittest.TestCase):
    """TS-8 (FR7, FR8)."""

    def test_pre_change_paragraph_is_otherwise_well_formed(self):
        extracted = _extract_precedence_rule_paragraph(PRE_CHANGE_PRECEDENCE_PARAGRAPH)
        self.assertTrue(extracted)
        normalized = _normalize(extracted)
        self.assertIn(
            "phase-specific stop point takes precedence over the generic",
            normalized,
        )
        for key in ("implement-second-failure", "verify-rework-cap", "docs-commit-conflict"):
            self.assertIn(f"`{key}`", extracted)
        self.assertIn("`stop-condition-3`", extracted)
        self.assertIn("`failed`", extracted)
        self.assertIn("`needs_update`", extracted)

    def test_pre_change_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_precedence_rule_stated(self, PRE_CHANGE_PRECEDENCE_PARAGRAPH)


class TestDocsCommitConflictNoStatusMatcherNegativeProof(unittest.TestCase):
    """TS-9 (FR7): same forged pre-change paragraph -- it names all three
    stop points, but as a single collective claim that all three leave a
    step's status `failed`, never the per-stop-point write/no-write split
    this task states."""

    def test_pre_change_paragraph_is_otherwise_well_formed(self):
        extracted = _extract_precedence_rule_paragraph(PRE_CHANGE_PRECEDENCE_PARAGRAPH)
        self.assertTrue(extracted)
        self.assertIn("`implement-second-failure`", extracted)
        self.assertIn("`verify-rework-cap`", extracted)
        self.assertIn("`docs-commit-conflict`", extracted)
        self.assertIn(
            PRECEDENCE_RULE_OLD_ALL_THREE_PHRASE, _normalize(extracted)
        )

    def test_pre_change_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_docs_commit_conflict_no_status_stated(
                self, PRE_CHANGE_PRECEDENCE_PARAGRAPH
            )


class TestSameRunFailedStopMapping(unittest.TestCase):
    """TS-1, TS-2, TS-5 (FR1, FR2, FR4): the live document binds both a
    status no route of the current run produced and a status the current
    run wrote as a non-`implement` step's ordinary failure to the
    `stop-condition-3` row, in the one restriction sentence."""

    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]

    def test_current_run_half_passes_on_the_live_document(self):
        _assert_current_run_failed_binding_stated(self, self.section)

    def test_earlier_run_half_passes_on_the_live_document(self):
        _assert_earlier_run_failed_binding_stated(self, self.section)

    def test_whole_matcher_passes_on_the_live_document(self):
        _assert_same_run_failed_stop_mapping_stated(self, self.section)

    def test_the_sentence_keeps_the_implement_failed_kind_restriction(self):
        sentence = _extract_precedence_restriction_sentence(self.section)
        self.assertIn("for the `implement` step's `failed`", sentence)
        self.assertIn("`failed_kind` reads `decision`", sentence)
        self.assertIn("automatic-resume attempt count has reached its cap", sentence)

    def test_the_sentence_cites_next_action_for_the_cap(self):
        _assert_cap_cited_at_next_action(self, self.section)

    def test_the_sentence_names_the_missing_value_case_not_the_removed_row(self):
        """emit-batch-result-script/task0002 (D2): the pointer to the removed
        `step_needs_intervention` table row is replaced by the missing-value
        case of `failed_kind` per `references/workflow-schema.md`."""
        sentence = _extract_precedence_restriction_sentence(self.section)
        self.assertIn(
            "`failed_kind` reads `decision` (including the missing-value case "
            "per `references/workflow-schema.md`)",
            sentence,
        )
        self.assertNotIn("step_needs_intervention", sentence)
        self.assertNotIn(
            "(see the `step_needs_intervention` row above)",
            _normalize(self.section),
        )


# The real pre-change "Precedence rule:" paragraph, verbatim (captured from
# the base commit with `git show HEAD:em-workflow/references/batch-terminal-line.md`
# before same-run-failed-stop-mapping/task0001's edit, line breaks kept,
# never paraphrased). It already binds the earlier-run case in the
# `stop-condition-3` restriction sentence, but binds nothing the current run
# wrote as a non-`implement` step's ordinary failure. Distinct from
# PRE_CHANGE_PRECEDENCE_PARAGRAPH above, which holds older base wording on
# purpose.
PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH = (
    "Precedence rule: when a stop matches more than one row above, the\n"
    "phase-specific stop point takes precedence over the generic\n"
    "`stop-condition-N` rows, so exactly one code applies.\n"
    "`implement-second-failure` and `verify-rework-cap` write a step's status\n"
    "`failed`, which is `stop-condition-3`'s own trigger; `docs-commit-conflict`\n"
    "aborts without writing any status, because the failed status write is\n"
    "itself its stop cause. A phase-specific row wins when the current run\n"
    "reaches the stop through that phase's own abort route. This includes\n"
    "`implement-second-failure`, which the same run realizes through its next\n"
    "Step B evaluation when that evaluation reads the `failed` the run wrote.\n"
    "When the develop skill's automatic resume (`skills/develop/SKILL.md`)\n"
    "admits that `failed` below its cap, the evaluation resumes the phase and\n"
    "reaches no stop, so no row applies; at the cap, the stop binds as this\n"
    "rule already states: `implement-second-failure` for the run that wrote\n"
    "the `failed`, `stop-condition-3` for a later run that reads it.\n"
    "Correspondingly, the `stop-condition-3` row's meaning binds a stop at Step\n"
    "B's entry evaluation that reads a `failed` / `needs_update` status no\n"
    "route of the current run produced — for example, a `failed` left by an\n"
    "earlier run's `implement-second-failure` — and, for the `implement`\n"
    "step's `failed`, further restricted to the cases where `failed_kind`\n"
    "reads `decision`, or where the automatic-resume attempt count has reached\n"
    "its cap per `skills/develop/SKILL.md` (see the `step_needs_intervention`\n"
    "row above). The one such collision: the batch second-failure abort's\n"
    "terminal status commit (Step I.2.c abort-phase terminal status commit)\n"
    "returns exit 4 on its first attempt and exit 4 again on its single\n"
    "exit-4 retry. That stop matches both `implement-second-failure` and\n"
    "`docs-commit-conflict`. The row whose commit failure directly caused the\n"
    "stop wins, and this stop binds to `docs_commit_conflict_aborted`, not to\n"
    "`implement_task_failed`. This stop ends the run: the run never reaches a\n"
    "Step B entry evaluation that reads the uncommitted `implement: failed`,\n"
    "so neither `implement-second-failure` nor `stop-condition-3` applies to\n"
    "that run. A first exit 4 followed by a successful retry instead commits\n"
    "the terminal status write, and that stop keeps `implement_task_failed`.\n"
    "In this collision's case, the terminal status write — `implement: failed`\n"
    "together with the `failed_kind` value the abort's classification chose\n"
    "(`references/implement-phase.md` Step I.2.c) — exists in the\n"
    "integration worktree but stays uncommitted and never reaches the\n"
    "branch; this is distinct from \"no status written\". How that leftover is\n"
    "disposed of and handled by the next run is defined by the abort\n"
    "terminal-commit exception in implement-phase.md's Branch & Worktree\n"
    "Model. This resolution is confined to that one collision: the Step I.1\n"
    "baseline, Step I.2.a launch, Step I.2.b wake and Step I.3 completion\n"
    "exit-4 stops keep their binding to `docs_commit_conflict_aborted` alone.\n"
    "The batch stop raised by the Control-character check of Step I.2.a in\n"
    "`references/implement-phase.md` is a named exception to the `stop-condition-3`\n"
    "row's current-run exclusion above. In the current run, that check writes\n"
    "`implement: failed` / `failed_kind: decision`, the stop has no\n"
    "phase-specific row of its own, and control returns through develop's stop\n"
    "condition 3. This stop binds to the `stop-condition-3` row,\n"
    "`step_needs_intervention`, and not to `unmapped_stop`. The exception covers\n"
    "this one stop only; it is not a general rule for other current-run routes\n"
    "that write `implement: failed` / `failed_kind: decision`."
)


class TestSameRunFailedStopMappingMatcherNegativeProof(unittest.TestCase):
    """TS-3 (FR4): the new matcher rejects the real pre-change paragraph --
    its earlier-run half passes (the pre-change sentence already binds a
    `failed` left by an earlier run), its current-run half does not."""

    def test_pre_change_paragraph_is_otherwise_well_formed(self):
        extracted = _extract_precedence_rule_paragraph(
            PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
        )
        self.assertTrue(extracted)
        self.assertTrue(
            _extract_precedence_restriction_sentence(
                PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
            )
        )
        _assert_precedence_rule_stated(self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH)
        _assert_docs_commit_conflict_no_status_stated(
            self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
        )

    def test_whole_matcher_rejects_the_pre_change_paragraph(self):
        with self.assertRaises(AssertionError):
            _assert_same_run_failed_stop_mapping_stated(
                self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
            )

    def test_earlier_run_half_passes_on_the_pre_change_paragraph(self):
        _assert_earlier_run_failed_binding_stated(
            self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
        )

    def test_current_run_half_rejects_the_pre_change_paragraph(self):
        with self.assertRaises(AssertionError):
            _assert_current_run_failed_binding_stated(
                self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
            )

    def test_earlier_run_half_rejects_a_paragraph_without_the_earlier_run_clause(self):
        """The earlier-run half detects its own regression: the pre-change
        paragraph with either anchor of the earlier-run clause removed is
        rejected."""
        for old, new in (
            (
                "status no\nroute of the current run produced",
                "status a\nroute of the current run produced",
            ),
            (
                "a `failed` left by an\nearlier run's",
                "a note left by an\nearlier run's",
            ),
        ):
            with self.subTest(removed=old):
                forged = PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH.replace(old, new, 1)
                self.assertNotEqual(forged, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH)
                with self.assertRaises(AssertionError):
                    _assert_earlier_run_failed_binding_stated(self, forged)

    def test_missing_paragraph_is_rejected_by_both_halves(self):
        with self.assertRaises(AssertionError):
            _assert_earlier_run_failed_binding_stated(
                self, FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE
            )
        with self.assertRaises(AssertionError):
            _assert_current_run_failed_binding_stated(
                self, FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE
            )


class TestSameRunFailedPreChangeConstantNonVacuity(unittest.TestCase):
    """TS-4 (FR4): the pre-change constant is the real pre-change paragraph:
    it begins with the label, carries the earlier-run clause, and lacks the
    current-run clause, and it is not the older
    PRE_CHANGE_PRECEDENCE_PARAGRAPH."""

    def test_begins_with_the_precedence_rule_label(self):
        self.assertTrue(
            PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH.startswith("Precedence rule:")
        )

    def test_carries_the_earlier_run_clause(self):
        normalized = _normalize(PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH)
        self.assertIn("no route of the current run produced", normalized)
        self.assertIn("a `failed` left by an earlier run's", normalized)

    def test_lacks_the_current_run_clause(self):
        normalized = _normalize(PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH)
        self.assertNotIn("other than `implement`", normalized)
        self.assertNotIn("`review`'s `failed`", normalized)
        self.assertNotIn("a route that has a row of its own", normalized)

    def test_is_distinct_from_the_older_pre_change_constant(self):
        self.assertNotEqual(
            PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH, PRE_CHANGE_PRECEDENCE_PARAGRAPH
        )
        self.assertIn(
            "the same run realizes",
            _normalize(PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH),
        )
        self.assertNotIn(
            "the same run realizes", _normalize(PRE_CHANGE_PRECEDENCE_PARAGRAPH)
        )


class TestCapCitationMatcherNegativeProof(unittest.TestCase):
    """develop-next-action-script/task0003 (FR13): the cap-citation matcher
    rejects the real pre-change paragraph, whose restriction sentence cites
    `skills/develop/SKILL.md`, and accepts a copy with only that citation
    moved to `scripts/next-action.py`."""

    def test_the_pre_change_sentence_cites_the_retired_place(self):
        sentence = _extract_precedence_restriction_sentence(
            PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
        )
        self.assertTrue(sentence)
        self.assertIn(RETIRED_DECISION_CITATION, sentence)

    def test_the_pre_change_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_cap_cited_at_next_action(
                self, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH
            )

    def test_a_copy_with_only_the_cap_citation_moved_is_accepted(self):
        moved = PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH.replace(
            "its cap per `skills/develop/SKILL.md` (see the `step_needs_intervention`",
            "its cap per `scripts/next-action.py` (see the `step_needs_intervention`",
            1,
        )
        self.assertNotEqual(moved, PRE_SAME_RUN_FAILED_PRECEDENCE_PARAGRAPH)
        _assert_cap_cited_at_next_action(self, moved)

    def test_a_missing_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_cap_cited_at_next_action(
                self, FORGED_COVERAGE_SECTION_WITHOUT_PRECEDENCE
            )


SPEC_CHANGE_ROW_START = "| `spec_change` |"
SPEC_CHANGE_STOP_RULE_SENTENCE = (
    "Which `needs_update` `consumed`'s suppression grounds, and when it "
    "triggers a stop, is `scripts/next-action.py`'s rule, not restated here."
)
SPEC_CHANGE_KEPT_CITATION = (
    "**or `skills/develop/SKILL.md`'s tier-upgrade procedure** records"
)


def _spec_change_row(text):
    """The `spec_change` row of phase-state.md's field table, found by its
    anchor; "" unless exactly one line matches."""
    rows = [line for line in text.split("\n") if line.startswith(SPEC_CHANGE_ROW_START)]
    return rows[0] if len(rows) == 1 else ""


def _spec_change_row_problems(text):
    """Problems with the `spec_change` row's stop-decision citation. [] means
    the row's last sentence names `scripts/next-action.py` as the place of the
    rule, the row no longer names `skills/develop/SKILL.md` as that place, and
    the one other citation (the tier-upgrade procedure) stays."""
    row = _spec_change_row(text)
    if not row:
        return ["no spec_change row"]
    flat = _normalize(row).strip()
    problems = []
    if not flat.endswith(SPEC_CHANGE_STOP_RULE_SENTENCE + " |"):
        problems.append("the row's last sentence does not name scripts/next-action.py")
    if "Step B's rule" in flat:
        problems.append("the row still names Step B's rule")
    if flat.count("`skills/develop/SKILL.md`") != 1:
        problems.append("the row's SKILL.md citations are not exactly the kept one")
    if SPEC_CHANGE_KEPT_CITATION not in flat:
        problems.append("the row lost the tier-upgrade procedure citation")
    return problems


class TestSpecChangeStopDecisionCitation(unittest.TestCase):
    """develop-next-action-script/task0003 (FR13): the `spec_change` row of
    phase-state.md names `scripts/next-action.py` as the place of the
    suppression / stop rule, and keeps its other citation."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        cls.row = _spec_change_row(cls.text)

    def test_the_row_is_found_by_its_anchor_as_one_line(self):
        self.assertTrue(self.row)
        self.assertNotIn("\n", self.row)
        self.assertTrue(self.row.endswith("|"))

    def test_the_live_row_names_next_action_as_the_place_of_the_rule(self):
        self.assertEqual(_spec_change_row_problems(self.text), [])

    def test_negative_the_retired_sentence_is_flagged(self):
        forged = self.text.replace(
            SPEC_CHANGE_STOP_RULE_SENTENCE,
            "Which `needs_update` `consumed`'s suppression grounds, and when it "
            "triggers a stop, is `skills/develop/SKILL.md` Step B's rule, not "
            "restated here.",
            1,
        )
        self.assertNotEqual(forged, self.text)
        problems = _spec_change_row_problems(forged)
        self.assertIn("the row's last sentence does not name scripts/next-action.py", problems)
        self.assertIn("the row still names Step B's rule", problems)

    def test_negative_a_lost_tier_upgrade_citation_is_flagged(self):
        forged = self.text.replace(SPEC_CHANGE_KEPT_CITATION, "**or the tier-upgrade procedure** records", 1)
        self.assertNotEqual(forged, self.text)
        self.assertIn(
            "the row lost the tier-upgrade procedure citation",
            _spec_change_row_problems(forged),
        )

    def test_negative_a_document_without_the_row_is_flagged(self):
        self.assertEqual(_spec_change_row_problems("| `other` | x |\n"), ["no spec_change row"])


FORGED_NONEXISTENT_SOURCE_ROW_TABLE = (
    "| Stop point | Reason code | Source |\n"
    "|---|---|---|\n"
    "| `stop-condition-2` | `step_stuck` | `references/does-not-exist.md` |\n"
)


class TestSourcePathMatcherNegativeProof(unittest.TestCase):
    def test_forged_row_is_otherwise_well_formed_and_extracted(self):
        pairs = _extract_coverage_table(FORGED_NONEXISTENT_SOURCE_ROW_TABLE)
        self.assertEqual(pairs, [("stop-condition-2", "step_stuck")])
        cells = _extract_coverage_source_cells(FORGED_NONEXISTENT_SOURCE_ROW_TABLE)
        self.assertEqual(cells, ["`references/does-not-exist.md`"])

    def test_nonexistent_source_path_is_rejected(self):
        cells = _extract_coverage_source_cells(FORGED_NONEXISTENT_SOURCE_ROW_TABLE)
        with self.assertRaises(AssertionError):
            _assert_source_paths_resolve(self, cells)


# batch-nonterminal-turn-result/task0001: the pre-change wait-turn section
# body and `state` bullet, verbatim from the base commit. They exist only to
# forge an SSOT that still carries the old wording.
NONTERMINAL_HEADING = "Result on a non-terminal turn"

PRE_CHANGE_WAIT_TURN_SECTION = (
    "\n"
    "A turn that has not reached any of the contract's terminal states emits\n"
    "no result. Develop's stop condition 5 (waiting for an implementer\n"
    "notification) is one instance: that wait is in-flight, not a stop, and\n"
    "the run resumes when the notification arrives — a result at that point\n"
    "would be misread as a stop by a consumer parsing the output. Implement's\n"
    "launch turn and wake turn (`references/implement-phase.md`) are further\n"
    "instances: both end the turn mid-run, without the batch run itself having\n"
    "reached a terminal state. What such a turn emits instead is owned by\n"
    "`references/batch-mode.md`, not by this document.\n"
    "\n"
)

PRE_CHANGE_PHASE_DONE_SENTENCE = (
    "`phase_done` marks a `--once`-flagged launch that ended\n"
    "  its turn at a single phase boundary, with `reason` `none` and a\n"
    "  non-empty `detail`, using the same eight-key structured result as every\n"
    "  other terminal outcome."
)

# review-cap-same-feature-rework/task0005: the `phase_done` sentence of the
# base commit, naming two turn ends, verbatim. It exists only to forge an
# SSOT that has not gained the review rework-pending stop yet.
BASE_COMMIT_TWO_TURN_ENDS_SENTENCE = (
    "`phase_done` marks one of two turn ends: a\n"
    "  `--once`-flagged launch that ended its turn at a single phase boundary,\n"
    "  or the end of a non-terminal turn (`## Result on a non-terminal turn`).\n"
    "  Either way it carries `reason` `none` and a non-empty `detail`, using\n"
    "  the same eight-key structured result as every other outcome."
)


def _assert_nonterminal_section_stated(test, section_text):
    """batch-nonterminal-turn-result/task0001 AC-1: the section names the
    three points and stop condition 5, states that the final assistant
    message is the eight-key result and nothing else, names the Step I.3
    exclusion, and says neither that such a turn emits no result nor that
    `batch-mode.md` owns what it emits."""
    normalized = _normalize(section_text)
    test.assertIn("has not reached any terminal state", normalized)
    test.assertIn("final assistant message", normalized)
    # Retargeted by emit-batch-result-script/task0002: the message is the
    # script's output for the turn's point, not an eight-key result the model
    # assembles.
    test.assertIn(
        "is the script's output for the turn's point (`## Result format`)",
        normalized,
    )
    test.assertIn("and nothing else", normalized)
    for point in ("wait", "launch", "wake"):
        test.assertIn(f"`{point}`", section_text)
    test.assertIn("stop condition 5", normalized)
    test.assertIn("Step I.3", normalized)
    test.assertNotIn("emits no result", normalized)
    test.assertNotIn("batch-mode.md", normalized)


def _assert_phase_done_two_turn_ends_stated(test, field_values_text):
    """batch-nonterminal-turn-result/task0001 AC-2: `phase_done` marks a
    `--once` phase boundary or the end of a non-terminal turn, citing the
    new heading.

    Refreshed by review-cap-same-feature-rework/task0005 (FR2): `phase_done`
    marks one of three turn ends, the third being the review rework-pending
    stop, which cites `references/review-phase.md` Phase R5, Rework-pending
    stop. The helper name is kept for the notes that cite it."""
    normalized = _normalize(field_values_text)
    test.assertIn("`phase_done` marks one of three turn ends", normalized)
    test.assertIn("a `--once`-flagged launch", normalized)
    test.assertIn("the end of a non-terminal turn", normalized)
    test.assertIn(f"`## {NONTERMINAL_HEADING}`", normalized)
    test.assertIn("the review rework-pending stop", normalized)
    test.assertIn(
        "`references/review-phase.md` Phase R5, Rework-pending stop", normalized
    )


class TestNoResultOnWaitTurnAndSentinel(unittest.TestCase):
    """AC-7. Class name kept: other features' test records cite it by ID.
    batch-nonterminal-turn-result/task0001 retargets the wait-turn
    assertions to `## Result on a non-terminal turn`."""

    @classmethod
    def setUpClass(cls):
        cls.sections = _sections(_read(CONTRACT_PATH))

    def test_states_stop_condition_5_emits_no_result(self):
        """Retargeted (batch-nonterminal-turn-result/task0001): stop
        condition 5 is one of the non-terminal turn ends, and the section no
        longer says that such a turn emits no result. The method name is
        kept for the records that cite it."""
        section = _normalize(self.sections[NONTERMINAL_HEADING])
        self.assertIn("stop condition 5", section)
        self.assertNotIn("emits no result", section)
        # Retargeted by emit-batch-result-script/task0002: the message is the
        # script's output for the turn's point.
        self.assertIn("the script's output for the turn's point", section)

    def test_states_general_no_result_rule(self):
        """Retargeted (batch-nonterminal-turn-result/task0001): the general
        rule is now that a turn that ends without a terminal state still
        ends with the result; launch, wake and implement stay named."""
        section = _normalize(self.sections[NONTERMINAL_HEADING])
        self.assertIn("has not reached any terminal state", section)
        self.assertIn("launch", section)
        self.assertIn("wake", section)
        self.assertIn("implement", section)

    def test_non_terminal_section_is_stated(self):
        _assert_nonterminal_section_stated(self, self.sections[NONTERMINAL_HEADING])

    def test_old_wait_turn_heading_is_gone(self):
        self.assertNotIn("No result on a wait turn", self.sections)

    def test_phase_done_marks_one_of_two_turn_ends(self):
        _assert_phase_done_two_turn_ends_stated(self, self.sections["Field values"])

    def test_field_values_defines_the_sentinel_and_its_condition(self):
        """task0002/FR6: the sentinel-condition assertion moved to the new,
        condition-based phrase (executed-step / outside-Step-B), replacing
        the retired "no `workflow.yaml` step is in effect" phrasing."""
        section = self.sections["Field values"]
        self.assertIn(f"`{SENTINEL}`", section)
        self.assertIn(
            "no `workflow.yaml` step was executed in that turn, or the "
            "stop occurs outside Step B",
            _normalize(section),
        )

    def test_no_step_bullet_names_the_stop_points_as_a_set(self):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        coverage_keys = {key for key, _code in _extract_coverage_table(coverage_section)}
        extracted = _extract_no_step_stop_points(self.sections["Field values"])
        self.assertEqual(extracted, NO_STEP_STOP_POINTS)
        self.assertTrue(
            extracted <= coverage_keys,
            "every no-step stop point must be a key of the coverage table",
        )


class TestNonTerminalSectionMatcherNegativeProof(unittest.TestCase):
    """batch-nonterminal-turn-result/task0001 AC-6: the matcher rejects a
    forged SSOT that still carries the pre-change wait-turn section."""

    def test_pre_change_section_is_otherwise_well_formed(self):
        # Non-vacuity: the pre-change body satisfies the assertions the
        # retargeted tests used before this task, so a rejection below comes
        # from the new wording being absent, not from a malformed sample.
        normalized = _normalize(PRE_CHANGE_WAIT_TURN_SECTION)
        self.assertIn("stop condition 5", normalized)
        self.assertIn("no result", normalized)
        self.assertIn("has not reached any", normalized)
        self.assertIn("terminal state", normalized)
        for word in ("launch", "wake", "implement"):
            self.assertIn(word, normalized)

    def test_pre_change_section_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_nonterminal_section_stated(self, PRE_CHANGE_WAIT_TURN_SECTION)

    def test_real_section_passes_and_a_forged_ownership_sentence_is_rejected(self):
        real = _sections(_read(CONTRACT_PATH))[NONTERMINAL_HEADING]
        _assert_nonterminal_section_stated(self, real)
        forged = real + "What such a turn emits is owned by `references/batch-mode.md`.\n"
        with self.assertRaises(AssertionError):
            _assert_nonterminal_section_stated(self, forged)

    def test_real_section_with_the_no_result_sentence_is_rejected(self):
        real = _sections(_read(CONTRACT_PATH))[NONTERMINAL_HEADING]
        forged = real + "Such a turn emits no result.\n"
        with self.assertRaises(AssertionError):
            _assert_nonterminal_section_stated(self, forged)


class TestPhaseDoneTwoTurnEndsMatcherNegativeProof(unittest.TestCase):
    """batch-nonterminal-turn-result/task0001 AC-6: the matcher rejects a
    `## Field values` that still carries the pre-change `phase_done`
    sentence."""

    def _field_values(self):
        return _sections(_read(CONTRACT_PATH))["Field values"]

    def test_real_field_values_pass(self):
        _assert_phase_done_two_turn_ends_stated(self, self._field_values())

    def test_pre_change_sentence_is_a_real_substring_of_the_pre_change_bullet(self):
        # Non-vacuity: the forged sample below is the real pre-change wording
        # of the sentence, still holding the unchanged phrases.
        normalized = _normalize(PRE_CHANGE_PHASE_DONE_SENTENCE)
        self.assertIn("`reason` `none`", normalized)
        self.assertIn("non-empty `detail`", normalized)
        self.assertIn("eight-key structured result", normalized)

    def test_forged_field_values_with_the_pre_change_sentence_are_rejected(self):
        real = self._field_values()
        start = real.index("`phase_done` marks")
        end = real.index("A consumer", start)
        forged = real[:start] + PRE_CHANGE_PHASE_DONE_SENTENCE + " " + real[end:]
        self.assertNotEqual(forged, real)
        with self.assertRaises(AssertionError):
            _assert_phase_done_two_turn_ends_stated(self, forged)

    def test_base_commit_sentence_is_otherwise_well_formed(self):
        # Non-vacuity (review-cap-same-feature-rework/task0005): the base
        # commit sentence carries the phrases the matcher kept, so the
        # rejection below comes from the third turn end being absent.
        normalized = _normalize(BASE_COMMIT_TWO_TURN_ENDS_SENTENCE)
        self.assertIn("`reason` `none`", normalized)
        self.assertIn("non-empty `detail`", normalized)
        self.assertIn("eight-key structured result", normalized)
        self.assertIn("a `--once`-flagged launch", normalized)
        self.assertIn("the end of a non-terminal turn", normalized)
        self.assertIn(f"`## {NONTERMINAL_HEADING}`", normalized)

    def test_forged_field_values_with_the_base_commit_sentence_are_rejected(self):
        real = self._field_values()
        start = real.index("`phase_done` marks")
        end = real.index("A consumer", start)
        forged = real[:start] + BASE_COMMIT_TWO_TURN_ENDS_SENTENCE + " " + real[end:]
        self.assertNotEqual(forged, real)
        with self.assertRaises(AssertionError):
            _assert_phase_done_two_turn_ends_stated(self, forged)

    def test_each_removed_turn_end_phrase_is_rejected(self):
        normalized = _normalize(self._field_values())
        for phrase in (
            "`phase_done` marks one of three turn ends",
            "a `--once`-flagged launch",
            "the end of a non-terminal turn",
            f"`## {NONTERMINAL_HEADING}`",
            "the review rework-pending stop",
            "`references/review-phase.md` Phase R5, Rework-pending stop",
        ):
            with self.subTest(phrase=phrase):
                forged = normalized.replace(phrase, "")
                self.assertNotEqual(forged, normalized)
                with self.assertRaises(AssertionError):
                    _assert_phase_done_two_turn_ends_stated(self, forged)


class TestConsumerConstraints(unittest.TestCase):
    """AC-5, retargeted by emit-batch-result-script/task0002 (D1, D3):
    `## Consumer constraints` is removed. The script derives `state` and
    `reason` from `stop_point` and checks the values it emits, so the
    document no longer lists the consumer's rejected combinations; the
    64 KiB outcome is stated once, as the exit-1 handling of
    `## Result format`. The method names are kept because records cite
    them."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.sections = _sections(cls.text)
        cls.section = cls.sections["Result format"]

    def test_stopped_with_none_rejected(self):
        self.assertNotIn("Consumer constraints", self.sections)
        self.assertIn(
            "the script derives both from `stop_point`",
            _normalize(self.section),
        )

    def test_phase_done_requires_none_and_empty_resume_conditions(self):
        normalized = _normalize(self.sections["Result on a non-terminal turn"])
        self.assertIn("`pr_url` and `resume_conditions` are empty", normalized)
        # batch-result-doc-test-drift/task0002: the pair is the script's.
        for point in ("wait", "launch", "wake"):
            with self.subTest(point=point):
                self.assertEqual(script_outcome(point), ("phase_done", "none"))

    def test_branch_and_pr_url_control_character_constraint_stated(self):
        normalized = _normalize(self.text)
        self.assertNotIn("terminal-control", normalized)
        self.assertNotIn("line terminator", normalized)

    def test_escaping_does_not_help_note_stated(self):
        normalized = _normalize(self.text)
        self.assertNotIn("does not help", normalized)
        self.assertNotIn("rejects the value after parsing", normalized)

    def test_64_kib_bound_stated(self):
        normalized = _normalize(self.section)
        self.assertIn("64 KiB", normalized)
        self.assertIn("UTF-8", normalized)

    def test_nothing_may_be_dropped_summarized_counted_or_pointed_at(self):
        normalized = _normalize(self.section)
        self.assertIn("dropped", normalized)
        self.assertIn("summarized", normalized)
        self.assertIn("replaced by a count", normalized)
        self.assertIn("replaced by a pointer", normalized)
        self.assertIn("truncated to fit", normalized)

    def test_size_collision_outcome_stated(self):
        """AC-4/SC11 (d): the single defined outcome is the exit-1 handling
        of `rule (l)`."""
        _assert_size_collision_outcome_stated(self, self.section)
        self.assertIn("`rule (l)`", _normalize(self.section))

    def test_own_hardening_rules_stated(self):
        """AC-8/SC11 (g)+(h): the rules moved to the script."""
        self.assertNotIn(OWN_RULES_LABEL, self.text)

    def test_own_rules_preamble_stated(self):
        """task0001 AC-1 (FR4): the preamble moved with the rules."""
        self.assertNotIn("defense in depth", _normalize(self.text).lower())

    def test_detail_own_rule_states_line_terminator_and_normalization_reason(self):
        """task0001 AC-2 (FR1, FR3): the `detail` rejection moved to the
        script."""
        normalized = _normalize(self.text)
        self.assertNotIn("`detail` rejects a line terminator", normalized)
        self.assertNotIn("normalization was skipped", normalized)

    def test_resume_conditions_exemption_stated(self):
        """task0001 AC-3 (FR1, FR2, FR9): the `resume_conditions` exemption
        moved to the script."""
        self.assertNotIn("NOT a violation", _normalize(self.text))

    def test_five_carried_over_constraints_still_present_and_still_five(self):
        """FR14's five numbered constraints are no longer listed: the
        section and its lead sentence are gone."""
        self.assertNotIn("Consumer constraints", self.sections)
        self.assertNotIn(
            "The consumer rejects a result that violates", _normalize(self.text)
        )


FORGED_CONSUMER_CONSTRAINTS_MISSING_ONE = (
    "1. `state` `stopped` together with `reason` `none`.\n"
    "2. `state` `phase_done` without `reason` `none` and an empty "
    "`resume_conditions`.\n"
    "3. A `branch` value containing a line terminator or a "
    "terminal-control code point.\n"
    "4. A `pr_url` value containing a line terminator or a "
    "terminal-control code point.\n"
)


def _assert_consumer_constraints_stated(test, section_text):
    normalized = _normalize(section_text)
    test.assertIn("`state` `stopped` together with `reason` `none`", normalized)
    test.assertIn("`state` `phase_done` without `reason` `none`", normalized)
    test.assertIn("`branch`", normalized)
    test.assertIn("`pr_url`", normalized)
    test.assertIn("64 KiB", normalized)


class TestConsumerConstraintsMatcherNegativeProof(unittest.TestCase):
    def test_forged_missing_bound_is_otherwise_well_formed(self):
        self.assertIn(
            "`state` `stopped` together with `reason` `none`",
            FORGED_CONSUMER_CONSTRAINTS_MISSING_ONE,
        )
        self.assertIn("`branch`", FORGED_CONSUMER_CONSTRAINTS_MISSING_ONE)

    def test_missing_constraint_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_consumer_constraints_stated(
                self, FORGED_CONSUMER_CONSTRAINTS_MISSING_ONE
            )


# -- AC-4 (task0008): size-collision-outcome matcher negative proof --------

FORGED_SIZE_COLLISION_NO_OUTCOME = (
    "Nothing may be dropped, summarized, replaced by a count, or replaced "
    "by a pointer in order to satisfy the 64 KiB bound. An emitter that "
    "cannot satisfy both this bound and `batch-mode.md`'s `## Reporting` "
    '"in full" requirement has a reportable condition for the run — never '
    "a license to truncate."
)


class TestSizeCollisionOutcomeMatcherNegativeProof(unittest.TestCase):
    """The forged sample is the real pre-change wording, verbatim -- it
    already carries the bound, the no-truncation sentence and the in-full
    reference, but never names an outcome."""

    def test_forged_old_wording_is_otherwise_well_formed(self):
        normalized = _normalize(FORGED_SIZE_COLLISION_NO_OUTCOME)
        lowered = normalized.lower()
        self.assertIn("64 KiB", normalized)
        self.assertIn("dropped", lowered)
        self.assertIn("summarized", lowered)
        self.assertIn("replaced by a count", lowered)
        self.assertIn("replaced by a pointer", lowered)

    def test_missing_outcome_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_size_collision_outcome_stated(
                self, FORGED_SIZE_COLLISION_NO_OUTCOME
            )


# -- AC-8 (task0008): own-hardening-rules matcher negative proof -----------
# Updated in place by task0001 (AC-5/FR8): the forged sample now carries
# the new-style introductory sentence and both per-field bullets, but
# still omits the duplicate-key and documented-domain shape defenses, so
# it stays "otherwise well-formed but partial" under the new wording.

FORGED_OWN_RULES_PARTIAL = (
    OWN_RULES_LABEL + ". The rules below are em-workflow's own hardening "
    "obligations, stated here as defense in depth alongside the five "
    "carried-over constraints above — they are NOT carried-over consumer "
    "behaviour.\n\n"
    "- `detail` rejects a line terminator or a terminal-control code "
    "point after decoding. `## Escaping` does not help here either: an "
    "escaped control character inside `detail` is rejected exactly like "
    "a bare one.\n"
    "- `resume_conditions` rejects only a terminal-control code point "
    "other than CR (U+000D), LF (U+000A) or TAB (U+0009) after decoding "
    "— a decoded CR, LF or TAB inside `resume_conditions` is NOT a "
    "violation.\n"
    "- The top-level mapping's key sequence is exactly the eight keys of "
    "`## Result format`, in that order: a result with a missing, extra or "
    "reordered key is rejected.\n"
)


class TestOwnHardeningRulesMatcherNegativeProof(unittest.TestCase):
    def test_carried_over_text_alone_does_not_satisfy_the_matcher(self):
        """Non-vacuity: FR14's five carried-over constraints legitimately
        use the words 'reject' and 'constraint', so the matcher must not
        be satisfiable by that text alone -- it must anchor on the
        OWN_RULES_LABEL separator."""
        section = PRE_CHANGE_CONSUMER_CONSTRAINTS_SECTION
        carried_over, _own = _split_consumer_constraints_own_rules(section)
        self.assertIn("reject", carried_over.lower())
        self.assertIn("constraint", carried_over.lower())
        self.assertNotIn(OWN_RULES_LABEL, carried_over)
        with self.assertRaises(AssertionError):
            _assert_own_hardening_rules_stated(self, carried_over)

    def test_forged_partial_rules_is_otherwise_well_formed(self):
        self.assertIn(OWN_RULES_LABEL, FORGED_OWN_RULES_PARTIAL)
        self.assertIn("`detail`", FORGED_OWN_RULES_PARTIAL)
        self.assertIn("`resume_conditions`", FORGED_OWN_RULES_PARTIAL)
        self.assertIn("line terminator", FORGED_OWN_RULES_PARTIAL)
        self.assertIn("does not help here either", FORGED_OWN_RULES_PARTIAL)

    def test_forged_partial_rules_missing_shape_checks_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_own_hardening_rules_stated(self, FORGED_OWN_RULES_PARTIAL)


# -- task0001 AC-1: own-rules preamble matcher negative proof --------------

FORGED_PRE_CHANGE_PREAMBLE = (
    OWN_RULES_LABEL + ". The rules below are em-workflow's own hardening "
    "obligations, stated here as defense in depth alongside the five "
    "carried-over constraints above — they are NOT carried-over consumer "
    "behaviour, and this repository can verify nothing about how (or "
    "whether) the external consumer enforces them. Each of the four "
    "cannot fire while `## Escaping` is honoured: they are defense in "
    "depth for the case an unescaped newline inside a value is followed "
    "by a line that looks like another key.\n\n"
    "- `detail` and `resume_conditions` each reject a line terminator or "
    "a terminal-control code point after decoding, in the same form as "
    "constraints 3 and 4 above.\n"
)


class TestOwnRulesPreambleMatcherNegativeProof(unittest.TestCase):
    """FORGED_PRE_CHANGE_PREAMBLE is the real pre-change introductory
    sentence, verbatim -- it already carries the own-hardening framing and
    the carried-over-consumer-behaviour labelling, but still makes the
    blanket "cannot fire" claim with its rule-count word."""

    def test_forged_pre_change_preamble_is_otherwise_well_formed(self):
        self.assertIn(OWN_RULES_LABEL, FORGED_PRE_CHANGE_PREAMBLE)
        self.assertIn("own hardening obligations", FORGED_PRE_CHANGE_PREAMBLE)
        self.assertIn(
            "carried-over consumer behaviour", FORGED_PRE_CHANGE_PREAMBLE
        )

    def test_forged_pre_change_preamble_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_own_rules_preamble_stated(self, FORGED_PRE_CHANGE_PREAMBLE)


# -- task0001 AC-3: resume_conditions exemption matcher negative proof -----

FORGED_PRE_CHANGE_SHARED_BULLET = (
    OWN_RULES_LABEL + ".\n\n"
    "- `detail` and `resume_conditions` each reject a line terminator or "
    "a terminal-control code point after decoding, in the same form as "
    "constraints 3 and 4 above. `## Escaping` does not help here either: "
    "an escaped control character inside either value is rejected "
    "exactly like a bare one.\n"
)


class TestResumeConditionsExemptionMatcherNegativeProof(unittest.TestCase):
    """FORGED_PRE_CHANGE_SHARED_BULLET is the real pre-change shared
    bullet, verbatim, preceded by OWN_RULES_LABEL so the rejection is
    attributable to the contradictory wording rather than to a missing
    anchor (IMPLEMENTATION.md D5)."""

    def test_carried_over_text_alone_does_not_satisfy_the_matcher(self):
        """Non-vacuity: the carried-over numbered constraints legitimately
        mention `resume_conditions` (constraint 2), so the matcher must
        not be satisfiable by that text alone -- it must anchor on the
        OWN_RULES_LABEL separator."""
        section = PRE_CHANGE_CONSUMER_CONSTRAINTS_SECTION
        carried_over, _own = _split_consumer_constraints_own_rules(section)
        self.assertIn("`resume_conditions`", carried_over)
        self.assertNotIn(OWN_RULES_LABEL, carried_over)
        with self.assertRaises(AssertionError):
            _assert_resume_conditions_exemption_stated(self, carried_over)

    def test_forged_pre_change_bullet_is_otherwise_well_formed(self):
        self.assertIn(OWN_RULES_LABEL, FORGED_PRE_CHANGE_SHARED_BULLET)
        self.assertIn("`detail`", FORGED_PRE_CHANGE_SHARED_BULLET)
        self.assertIn("`resume_conditions`", FORGED_PRE_CHANGE_SHARED_BULLET)

    def test_forged_pre_change_bullet_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_resume_conditions_exemption_stated(
                self, FORGED_PRE_CHANGE_SHARED_BULLET
            )


class TestResponsibilityBoundary(unittest.TestCase):
    """AC-7."""

    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(CONTRACT_PATH))["Responsibility boundary"]

    def test_states_no_status_operation_against_external_service(self):
        section = _normalize(self.section)
        self.assertIn("no status operation", section)
        self.assertIn("external task-management service", section)

    def test_states_confidentiality_rule_extended_to_all_four_fields(self):
        normalized = _normalize(self.section)
        for field in ("`detail`", "`resume_conditions`", "`branch`", "`pr_url`"):
            with self.subTest(field=field):
                self.assertIn(field, self.section)
        self.assertIn("carry no confidential", normalized)

    def test_confidentiality_rule_states_beyond_paths(self):
        """AC-1/SC11 (a)."""
        _assert_confidentiality_beyond_paths_stated(self, self.section)


FORGED_RESPONSIBILITY_BOUNDARY_MISSING_BEYOND_PATHS = (
    "`detail`, `resume_conditions`, `branch` and `pr_url` carry no "
    "confidential information: once emitted, the result's content is "
    "relayed outside of em-workflow's own process boundary."
)


class TestConfidentialityBeyondPathsMatcherNegativeProof(unittest.TestCase):
    def test_forged_old_wording_is_otherwise_well_formed(self):
        self.assertIn(
            "carry no confidential",
            _normalize(FORGED_RESPONSIBILITY_BOUNDARY_MISSING_BEYOND_PATHS),
        )

    def test_missing_beyond_paths_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_confidentiality_beyond_paths_stated(
                self, FORGED_RESPONSIBILITY_BOUNDARY_MISSING_BEYOND_PATHS
            )


class TestEscapingSection(unittest.TestCase):
    """AC-2, retargeted by emit-batch-result-script/task0002 (D1, D3):
    `## Escaping` is removed and the script owns the escaping rule (its own
    tests pin it against the 14 adversarial values). The document holds no
    escaping table and no residual-range sentence, and names the script as
    the owner. The method names are kept because records cite them."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.sections = _sections(cls.text)

    def test_table_matches_sc3_canonical_mapping(self):
        self.assertNotIn("Escaping", self.sections)
        for source, emitted in SC3_ESCAPING_PAIRS:
            with self.subTest(source=source):
                self.assertNotIn(f"| {source} | {emitted} |", self.text)

    def test_states_residual_ranges(self):
        normalized = _normalize(self.text)
        for token in (
            "U+0000-U+001F", "U+007F-U+009F", "U+2028", "U+2029", "U+FFFE", "U+FFFF",
        ):
            with self.subTest(token=token):
                self.assertNotIn(token, normalized)
        self.assertNotIn("four lower-case hex digits", normalized)

    def test_states_character_by_character_never_reprocess_rule(self):
        normalized = _normalize(self.text)
        self.assertNotIn("character by character", normalized)
        self.assertNotIn("never re-processes", normalized)

    def test_escaping_table_distinguishes_named_tokens_from_literal_characters(self):
        """Retargeted: instead of an escaping table the document names the
        script as the owner of the escaping."""
        self.assertIn(
            "owns the format, the escaping, the normalization, the checks and "
            "the derivation of `state` and `reason`",
            _normalize(self.text),
        )


class TestPrefixUniqueness(unittest.TestCase):
    """AC-6 (SC6, inverted sweep): the removed prefix literal must be
    absent from EVERY file under `em-workflow/`, including this document
    itself now -- no "only inside this file" carve-out and no fenced-block
    scope exemption remain."""

    def test_prefix_absent_from_every_file_under_em_workflow(self):
        offenders = []
        files_read = 0
        for path in _iter_em_workflow_files(PLUGIN_ROOT):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            files_read += 1
            if PREFIX in text:
                offenders.append(str(path.relative_to(REPO_ROOT)))
        self.assertGreater(
            files_read, 20,
            "the sweep read a suspiciously small number of files -- "
            "likely walking the wrong root",
        )
        self.assertEqual(offenders, [], f"prefix leaked into: {offenders}")

    def test_prefix_constant_is_non_empty(self):
        """Non-vacuity: the sweep is only meaningful if PREFIX itself is a
        real, non-empty string that could plausibly be found."""
        self.assertTrue(PREFIX)
        self.assertGreater(len(PREFIX), 5)

    def test_negative_proof_sweep_would_detect_a_reintroduced_prefix(self):
        """Negative proof for the sweep logic itself: a synthetic file
        content containing PREFIX is detected by the same substring check
        the sweep uses."""
        synthetic = "some prose\n" + PREFIX + " state=stopped\n"
        self.assertIn(PREFIX, synthetic)


if __name__ == "__main__":
    unittest.main()
