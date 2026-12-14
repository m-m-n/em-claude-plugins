"""Tests for task0001 (orphaned-infra-resume): the batch second-failure abort
in `em-workflow/references/implement-phase.md` writes the `implement` step's
kind field by the abort-phase option's existing rule, applied to every task
reconciled `failed` at abort time, and the Branch & Worktree Model's abort
terminal-commit exception no longer names a fixed value.

Covers task0001 Acceptance Criteria
(feature-docs/orphaned-infra-resume/tasks/task0001.md):

- AC-1 (FR1): the Step I.2.c `Batch mode` paragraph writes the external-cause
  value only when every task reconciled `failed` at abort time has a journal
  `failed` event whose reason is `orphaned` or `stale-launched` (both names
  appear), and no longer contains the unconditional / override / unaffected
  wording.
- AC-2 (FR1): every other case writes the decision value (another reason, a
  last event other than `failed`, no journal event, or a `notes` value
  beginning with the write-rejection marker); no other signal is read, and
  none is named.
- AC-3 (FR1, FR6): the paragraph routes each value (stop condition 3 with the
  existing `implement-second-failure` precedence; the develop skill's
  automatic resume), keeps its retained clauses, and is still followed by
  exactly one blank line and the Same-cause label.
- AC-4 (FR6): the abort terminal-commit exception no longer says "valued
  `decision`", says the kind field carries the batch classification's value,
  keeps its retained phrases and names the automatic resume for the
  below-cap case; the Branch & Worktree Model and Step I.0 spell no
  `failed_kind`, and the file carries no stop reason code literal.
- AC-5 (FR5): the interactive abort-phase option bullet and the retry / route
  back / abort menu introduction are byte-identical to the base revision
  (verbatim constants below). Since implement-queue-state-script/task0004 the
  bullet pins the text that writes the queue state script's
  `failure_policy.abort_failed_kind` in place of the per-task rule.
- AC-6 (FR7, NFR3): this module covers AC-1 to AC-5, imports only the
  standard library, matches whitespace-normalized exact-wording constants,
  gives each matcher a negative proof against a verbatim pre-change sample
  (captured from the base revision) or a synthetic variant, and guards
  against vacuity.
- AC-7 (NFR1, NFR4): the two edited regions add no `gate_id`, no stop reason
  code and no `workflow.yaml` key.

This module reads only `em-workflow/references/implement-phase.md`: the two
regions this task owns (the Step I.2.c `Batch mode` paragraph and the Branch
& Worktree Model's abort terminal-commit exception bullet) and the regions
this feature leaves byte-identical (the interactive abort-phase option, the
menu introduction). It pins nothing after the Same-cause label, which
another task owns.

orphaned-infra-resume/task0005 (review round 1 rework, finding
`fbd52fff49fc6da2`) widens the classified set of the `Batch mode`
paragraph from the tasks reconciled `failed` to the union of those tasks and
the tasks workflow.yaml reports as `status: failed`: BATCH_SCOPE_PHRASE below
pins the new scope clause, and `TestBatchParagraphClassifiedSetIsTheUnion`
detects the union and the divergence sentence, with negative proofs against
the verbatim task0005 base-revision paragraph and one-member variants.
"""

import ast
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

BRANCH_WORKTREE_MODEL_HEADING = "## Branch & Worktree Model (READ FIRST)"
STEP_I0_HEADING = "## Step I.0: Preconditions"
STEP_I1_HEADING = (
    "## Step I.1: Confirm the integration worktree, record the implement baseline"
)
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast"
BATCH_PARAGRAPH_MARKER = "Batch mode (`references/batch-mode.md`"
SAME_CAUSE_LABEL = "**Same-cause write rejection**"
EXCEPTION_BULLET_START = "- **abort terminal-commit exception**"
EXCEPTION_BULLET_END = "- Every workflow artifact"
ABORT_OPTION_START = "- **abort phase**"
NO_SKIP_MARKER = "There is NO skip option"
MENU_INTRO_START = "The moment any task's reconciled status is `failed`:"
MENU_INTRO_END = "via AskUserQuestion:"

# --- Verbatim base-revision samples (generated from the file at this task's
# base revision by script, never reconstructed). ---

# The Step I.2.c `Batch mode` paragraph, from its marker up to the
# Same-cause label (so it ends with the one blank line).
PRE_CHANGE_BATCH_PARAGRAPH = (
    "Batch mode (`references/batch-mode.md`'s Non-packet gates table,\n"
    '`implement.failed-task`): no AskUserQuestion —\n'
    'after the drain, auto-select **retry** ONCE per task (kept worktree, I.2.a\n'
    'resume guard). A task that fails a second time → **abort phase**: refresh\n'
    'the integration worktree, capture the tip, then set and commit the\n'
    "`implement` step's `status` to `failed`, together with `failed_kind`\n"
    'valued `decision` unconditionally — including when the failure\n'
    'originates from a journal `failed` event whose reason is `orphaned`,\n'
    "overriding the abort-phase option's rule above for this entrance — via\n"
    '`commit-docs.sh` (no `create-plan` `needs_update`, no task status or\n'
    'notes write set, no worktree or branch cleanup — the terminal status\n'
    'write and its own commit are the ONLY side effect), then report and\n'
    "stop; control returns via develop's stop condition 3, firing on the next\n"
    'Step B iteration reading `implement: failed` — unaffected by this\n'
    'override, since `references/batch-terminal-line.md` already gives\n'
    '`implement-second-failure` precedence over `stop-condition-3`. The\n'
    'external service cuts a follow-up task. Route-back-to-planning is never\n'
    'taken automatically. Track the retry-consumed state per task in\n'
    '`tasks.{T}.notes`.\n'
    '\n'
)

# The Branch & Worktree Model's abort terminal-commit exception bullet.
PRE_CHANGE_EXCEPTION_BULLET = (
    '- **abort terminal-commit exception**: when the batch second-failure\n'
    "  abort's Step I.2.c abort-phase terminal status commit hits a second exit\n"
    '  4, the re-applied terminal status write (`implement: failed`, with its\n'
    '  accompanying kind field valued `decision`) stays uncommitted in the\n'
    '  integration worktree and is not on the branch. This is the one\n'
    '  exception to the claim above that the integration worktree never\n'
    '  carries uncommitted state across turns — it covers exactly this stop;\n'
    '  no other exit-4 call site leaves uncommitted state. The leftover is\n'
    '  discarded by the resume-entry refresh in `skills/develop/SKILL.md`\n'
    '  Step A — cited here, not restated. After that discard, the resumed\n'
    '  implement phase re-derives the abort only from committed facts: the\n'
    '  committed task status, the retry-consumed marker in `tasks.{T}.notes`,\n'
    '  and the journal (named above). It grants no additional automatic retry.\n'
    '  It re-applies and commits the terminal status write; when that commit\n'
    '  succeeds, the stop follows the existing `implement-second-failure`\n'
    "  binding (`references/batch-terminal-line.md`'s Precedence rule — cited\n"
    '  here, not restated). For this stop: `detail` names the Step I.2.c\n'
    '  abort-phase terminal status commit, the failing task(s), and that the\n'
    '  terminal status write is uncommitted; `resume_conditions` states that\n'
    "  the next run discards the leftover write at develop's resume entry and\n"
    '  re-derives the abort from committed facts.\n'
)

# The interactive abort-phase option bullet, from its marker up to "There is
# NO skip option". AC-5 pins it byte-for-byte.
# implement-queue-state-script/task0004: the bullet no longer states the
# per-task rule that derived the kind from an `orphaned` or `stale-launched`
# reason; it writes `failure_policy.abort_failed_kind` of a script run made at
# the moment the abort runs. The pinned bytes are the bullet after that edit
# (the constant and test names keep their earlier wording, since test IDs are
# recorded elsewhere); everything else in the bullet is the base text.
# workflow-transition-script/task0003 rewrote the bullet to run the `abort`
# op (the op captures the tip, refreshes, writes and commits), so the pinned
# bytes below are the bullet after that edit; the bullet as
# implement-queue-state-script/task0004 left it stays as
# PRE_SCRIPT_ABORT_OPTION_BULLET, the verbatim sample the negative proof
# runs against.
BASE_ABORT_OPTION_BULLET = (
    '- **abort phase** — run the `abort` op:\n'
    '\n'
    '  ```bash\n'
    '  python3 {transition_script} --op abort --feature {feature} --project-root {project_root}\n'
    '  ```\n'
    '\n'
    "  The op sets the `implement` step's `status` to `failed` in workflow.yaml,\n"
    '  together with `failed_kind` in that same single write, valued\n'
    '  `failure_policy.abort_failed_kind` of the queue state script run it makes\n'
    '  at the moment the abort runs — the single write this path makes — and\n'
    '  commits exactly that write as `docs({feature}): implement phase aborted`\n'
    '  (no `create-plan` `needs_update`, no task status or notes write set, no\n'
    '  worktree or branch cleanup — the terminal status write and its own commit\n'
    '  are the ONLY side effect). A non-null `stop_reason` stops the phase with a\n'
    '  report naming this terminal; after `second_exit4` the write stays\n'
    "  uncommitted, as the Branch & Worktree Model's abort terminal-commit\n"
    '  exception states. The phase then reports and returns control to the\n'
    "  user via develop's stop condition 3, which fires on the next Step B\n"
    '  iteration reading `implement: failed`.\n'
    '\n'
)

PRE_SCRIPT_ABORT_OPTION_BULLET = (
    '- **abort phase** — capture `ABORT_TIP=$(git -C "$WT_ROOT/integration"\n'
    '  rev-parse em-workflow/{feature}/integration)`, refresh the integration\n'
    '  worktree (the same `reset --hard em-workflow/{feature}/integration` the\n'
    "  rejected path above uses), set the `implement` step's `status` to\n"
    '  `failed` in workflow.yaml, together with `failed_kind` in that same\n'
    '  single write, valued `failure_policy.abort_failed_kind` of a script run\n'
    '  made at the moment the abort runs — the single write this path makes —\n'
    '  and commit exactly\n'
    '  that write: `commit-docs.sh "$WT_ROOT/integration" "docs({feature}):\n'
    '  implement phase aborted" "$ABORT_TIP"` (no `create-plan`\n'
    '  `needs_update`, no task status or notes write set, no worktree or\n'
    '  branch cleanup — the terminal status write and its own commit are the\n'
    '  ONLY side effect). The phase then reports and returns control to the\n'
    "  user via develop's stop condition 3, which fires on the next Step B\n"
    '  iteration reading `implement: failed`.\n'
    '\n'
)

# The retry / route back / abort menu introduction, from "The moment any
# task's reconciled status is `failed`:" through "via AskUserQuestion:".
BASE_MENU_INTRODUCTION = (
    "The moment any task's reconciled status is `failed`: stop launching new\n"
    'tasks (do not refill), let already in-flight tasks drain (their wake\n'
    'notifications still arrive and are reconciled normally — a failure never\n'
    'rolls back or cancels siblings already running), then surface the failure\n'
    "to the user with the implementer's notes and offer, via AskUserQuestion:"
)

# Raw pieces of the pre-change paragraph and bullet that stay byte-identical.
# implement-queue-state-script/task0002: the paragraph now reads the queue
# state script's output from its second clause on, so the kept prefix ends at
# the first clause (the classification rule moved into the script).
KEPT_BATCH_PREFIX = PRE_CHANGE_BATCH_PARAGRAPH[
    : PRE_CHANGE_BATCH_PARAGRAPH.index("no AskUserQuestion —")
    + len("no AskUserQuestion —")
]
PRE_CHANGE_BATCH_TAIL = PRE_CHANGE_BATCH_PARAGRAPH[
    PRE_CHANGE_BATCH_PARAGRAPH.index("Route-back-to-planning") :
]
# workflow-transition-script/task0008 (rework round 1): the retry-consumed
# record is written by the launch op, so the last sentence ("Track the
# retry-consumed state per task in `tasks.{T}.notes`.") became the tail below.
# The raw bytes of the live tail are pinned as the kept tail.
KEPT_BATCH_TAIL = (
    'Route-back-to-planning is never\n'
    'taken automatically. The retry-consumed state is tracked per task in\n'
    '`tasks.{T}.notes`, and the launch op writes it: the launch of a batch\n'
    "automatic retry (Step I.2.a's Batch retry record) passes `--retried` with the\n"
    'retried tasks and `--retry-round` with the performed count read when the retry\n'
    'is dispatched, and the op writes the retry-consumed record\n'
    "`retry-consumed: round R` into each retried task's `notes` in the launch\n"
    'commit. The orchestrator writes no `tasks.{T}.notes` itself for this record.\n'
    'The Retry after an infra auto-resume paragraph below defines the record and\n'
    'how it is read.\n'
    '\n'
)
KEPT_BATCH_END = "how it is read.\n\n"
PRE_CHANGE_BATCH_END = "`tasks.{T}.notes`.\n\n"
KEPT_EXCEPTION_DETAIL_TAIL = PRE_CHANGE_EXCEPTION_BULLET[
    PRE_CHANGE_EXCEPTION_BULLET.index(
        "  abort-phase terminal status commit, the failing task(s)"
    ) :
]

# --- AC-1: the classification (whitespace-normalized exact wording). ---

# orphaned-infra-resume/task0005: the scope clause now names the union of the
# reconciled `failed` tasks and the tasks workflow.yaml reports as
# `status: failed`, so the pinned phrase moved with it.
BATCH_SCOPE_PHRASE = (
    "together with `failed_kind` following the abort-phase option's rule "
    "above, applied to the union of every task whose Step I.2.b step 1 "
    "reconciled state is `failed` and every task that workflow.yaml reports "
    "as `status: failed`, at the moment the abort runs"
)
BATCH_INFRA_CONDITION_PHRASE = (
    "The value is `infra` only when each such task's failure originates "
    "from a journal `failed` event whose reason is `orphaned` or "
    "`stale-launched`"
)
BATCH_MARKER_EXCLUSION_PHRASE = (
    "and no such task's `notes` begins with `report-name-write-rejected:`"
)
BATCH_AC1_PHRASES = (
    BATCH_SCOPE_PHRASE,
    BATCH_INFRA_CONDITION_PHRASE,
    BATCH_MARKER_EXCLUSION_PHRASE,
)
BATCH_REASON_NAMES = ("`orphaned`", "`stale-launched`")

# Wording the new paragraph must no longer contain (AC-1).
BATCH_REMOVED_PHRASES = (
    "unconditionally",
    "valued `decision`",
    "including when the failure originates from a journal `failed` event "
    "whose reason is `orphaned`,",
    "overriding the abort-phase option's rule above for this entrance",
    "unaffected by this override",
)

# --- orphaned-infra-resume/task0005: the classified set is the union. ---

# The Step I.2.c `Batch mode` paragraph at task0005's base revision (the text
# task0001 left), captured verbatim from the file by script, never
# paraphrased. It is used only as a negative sample for the union matchers.
TASK0005_BASE_BATCH_PARAGRAPH = (
    "Batch mode (`references/batch-mode.md`'s Non-packet gates table,\n"
    '`implement.failed-task`): no AskUserQuestion —\n'
    'after the drain, auto-select **retry** ONCE per task (kept worktree, I.2.a\n'
    'resume guard). A task that fails a second time → **abort phase**: refresh\n'
    'the integration worktree, capture the tip, then set and commit the\n'
    "`implement` step's `status` to `failed`, together with `failed_kind`\n"
    "following the abort-phase option's rule above, applied to every task\n"
    'whose reconciled state is `failed` when the abort runs — via\n'
    '`commit-docs.sh` (no `create-plan` `needs_update`, no task status or\n'
    'notes write set, no worktree or branch cleanup — the terminal status\n'
    'write and its own commit are the ONLY side effect), then report and\n'
    "stop. The value is `infra` only when each such task's failure\n"
    'originates from a journal `failed` event whose reason is `orphaned` or\n'
    "`stale-launched` and no such task's `notes` begins with\n"
    '`report-name-write-rejected:`. Every other case writes `decision`: at\n'
    'least one such task with another reason, a last event other than\n'
    '`failed`, or no journal event, or with `notes` beginning with\n'
    '`report-name-write-rejected:`. No other signal is read. A `decision`\n'
    "value returns control via develop's stop condition 3, firing on the\n"
    "next Step B iteration reading `implement: failed`; the run's stop is\n"
    'bound as before, since `references/batch-terminal-line.md` already gives\n'
    '`implement-second-failure` precedence over `stop-condition-3`. An\n'
    "`infra` value is handled at that same iteration by the develop skill's\n"
    'automatic resume (`skills/develop/SKILL.md`, the auto-resume block),\n'
    'which resumes the phase below its cap and stops at the cap. The external\n'
    'service cuts a follow-up task only when the run stops.\n'
    'Route-back-to-planning is never\n'
    'taken automatically. Track the retry-consumed state per task in\n'
    '`tasks.{T}.notes`.\n'
    '\n'
)

UNION_RECONCILED_MEMBER_PHRASE = (
    "every task whose Step I.2.b step 1 reconciled state is `failed`"
)
UNION_WORKFLOW_YAML_MEMBER_PHRASE = (
    "every task that workflow.yaml reports as `status: failed`"
)
UNION_PHRASE = (
    "the union of every task whose Step I.2.b step 1 reconciled state is "
    "`failed` and every task that workflow.yaml reports as `status: failed`"
)
OLD_SCOPE_CLAUSE = (
    "applied to every task whose reconciled state is `failed` when the "
    "abort runs"
)
NEW_SCOPE_CLAUSE = (
    "applied to the union of every task whose Step I.2.b step 1 reconciled "
    "state is `failed` and every task that workflow.yaml reports as "
    "`status: failed`, at the moment the abort runs"
)
DIVERGENCE_OPENING = "The two members can diverge"
DIVERGENCE_STEP_CITATION = "Step I.2.b step 3"
DIVERGENCE_OWNER_PHRASE = "owns workflow.yaml's own `failed` write"
DIVERGENCE_SENTENCE = (
    "The two members can diverge — Step I.2.b step 3 owns workflow.yaml's "
    "own `failed` write, cited here not restated — as the route-back write "
    "set above already uses the same union."
)

# --- AC-2: the decision side. ---

BATCH_DECISION_OTHERWISE_PHRASE = "Every other case writes `decision`:"
BATCH_DECISION_CASES_PHRASE = (
    "another reason, a last event other than `failed`, or no journal event"
)
BATCH_DECISION_MARKER_PHRASE = (
    "or with `notes` beginning with `report-name-write-rejected:`"
)
BATCH_NO_OTHER_SIGNAL_PHRASE = "No other signal is read."
BATCH_AC2_PHRASES = (
    BATCH_DECISION_OTHERWISE_PHRASE,
    BATCH_DECISION_CASES_PHRASE,
    BATCH_DECISION_MARKER_PHRASE,
    BATCH_NO_OTHER_SIGNAL_PHRASE,
)
# No such signal is named anywhere in the paragraph (AC-2).
BATCH_NAMED_SIGNAL_WORDS = ("exit code", "exit status", "129", "137", "rate_limit")

# --- AC-3: routing and retained clauses. ---

BATCH_DECISION_ROUTE_PHRASE = (
    "A `decision` value returns control via develop's stop condition 3, "
    "firing on the next Step B iteration reading `implement: failed`"
)
BATCH_PRECEDENCE_PHRASE = (
    "the run's stop is bound as before, since "
    "`references/batch-terminal-line.md` already gives "
    "`implement-second-failure` precedence over `stop-condition-3`"
)
BATCH_INFRA_ROUTE_PHRASE = (
    "An `infra` value is handled at that same iteration by the develop "
    "skill's automatic resume (`skills/develop/SKILL.md`, the auto-resume "
    "block)"
)
BATCH_FOLLOW_UP_PHRASE = (
    "The external service cuts a follow-up task only when the run stops."
)
BATCH_AC3_ROUTING_PHRASES = (
    BATCH_DECISION_ROUTE_PHRASE,
    BATCH_PRECEDENCE_PHRASE,
    BATCH_INFRA_ROUTE_PHRASE,
    BATCH_FOLLOW_UP_PHRASE,
)
BATCH_RETAINED_PHRASES = (
    "auto-select **retry** for a task only when its "
    "`failure_policy.tasks.{T}.retry_allowed` is true",
    # workflow-transition-script/task0003: the refresh, the write and the
    # commit are the `abort` op's; the paragraph names the op and the write.
    "the `abort` op of the abort phase option above",
    "sets and commits the `implement` step's `status` to `failed`",
    "with no `--failed-kind`",
    "(no `create-plan` `needs_update`, no task status or notes write set, "
    "no worktree or branch cleanup",
    "the terminal status write and its own commit are the ONLY side effect",
    "report and stop",
    "Non-packet gates table",
    "`implement.failed-task`",
    "Route-back-to-planning is never taken automatically",
    # workflow-transition-script/task0008: the launch op writes the record.
    "passes `--retried` with the retried tasks and `--retry-round` with the "
    "performed count read when the retry is dispatched",
    "The orchestrator writes no `tasks.{T}.notes` itself for this record.",
)

# --- AC-4: the abort terminal-commit exception. ---

EXCEPTION_KIND_PHRASE = (
    "with its accompanying kind field carrying the value Step I.2.c's "
    "batch classification chose"
)
EXCEPTION_REDERIVE_PHRASE = (
    "and the journal (named above), and so re-derives the same value. It "
    "grants no additional automatic retry."
)
EXCEPTION_STOP_PHRASE = (
    "the run stops if the re-derived value is `decision` or the develop "
    "skill's automatic resume has reached its cap, and that stop follows "
    "the existing `implement-second-failure` binding "
    "(`references/batch-terminal-line.md`'s Precedence rule — cited here, "
    "not restated)"
)
EXCEPTION_INFRA_BELOW_CAP_PHRASE = (
    "With an `infra` value below the cap, the develop skill's automatic "
    "resume applies instead (`skills/develop/SKILL.md`, the auto-resume "
    "block — cited here, not restated)."
)
# workflow-transition-script/task0003 (AC-7, D3): the exception covers every
# stop that leaves an uncommitted write, not "exactly this stop", and no
# longer says no other exit-4 call site leaves uncommitted state. The two
# claims are pinned absent (the pre-change bullet, a verbatim sample, still
# trips them) and the corrected statement of the stops is pinned present.
EXCEPTION_STOPS_PHRASES = (
    "An op that stops at its second exit 4 leaves its re-applied write "
    "uncommitted in the integration worktree and not on the branch "
    "(`stop_reason` `second_exit4`)",
    "A stop on another non-zero `commit-docs.sh` exit after the write leaves "
    "its write the same way (`unexpected_commit_exit`, `commit_failed`)",
    # workflow-transition-script/task0008 (D3 rework): Step A's refresh
    # discards the tracked leftover only; the op removes the untracked audit
    # file a stopped wake created.
    "The tracked leftover of any of these stops (workflow.yaml, and an audit "
    "file that existed before the run) is discarded by the resume-entry "
    "refresh in `skills/develop/SKILL.md` Step A",
    "the script performs no reset or discard of tracked state after the write",
)
EXCEPTION_NEW_PHRASES = (
    *EXCEPTION_STOPS_PHRASES,
    EXCEPTION_KIND_PHRASE,
    EXCEPTION_REDERIVE_PHRASE,
    EXCEPTION_STOP_PHRASE,
    EXCEPTION_INFRA_BELOW_CAP_PHRASE,
)
EXCEPTION_REMOVED_PHRASES = (
    "valued `decision`",
    "exactly this stop",
    "no other exit-4 call site leaves uncommitted state",
)
EXCEPTION_RETAINED_PHRASES = (
    "abort terminal-commit exception",
    "committed task status",
    "retry-consumed marker in `tasks.{T}.notes`",
    "and the journal",
    "grants no additional automatic retry",
    "existing `implement-second-failure`",
    "binding",
    "`references/batch-terminal-line.md`'s Precedence rule",
    "`implement: failed`",
    "never carries uncommitted state across turns",
    "`skills/develop/SKILL.md` Step A",
    "For this stop: `detail` names the Step I.2.c abort-phase terminal "
    "status commit, the failing task(s), and that the terminal status "
    "write is uncommitted; `resume_conditions` states that the next run "
    "discards the leftover write at develop's resume entry and re-derives "
    "the abort from committed facts.",
)

# --- AC-4 / AC-7: literal discipline. ---

FAILED_KIND_LITERAL = "failed_kind"
REASON_CODE_LITERALS = (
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
    "context_budget_reached",
    "phase_done",
)
NEW_KEY_AND_ID_LITERALS = ("gate_id", "infra_resume")

_BOTH_VALUES_TOGETHER_RE = re.compile(
    r"`infra`\s*(?:/|,|\bor\b|\band\b)\s*`decision`"
    r"|`decision`\s*(?:/|,|\bor\b|\band\b)\s*`infra`"
)
_MEANINGS_GLOSS_MARKERS = (
    ("infrastructure-caused", "decision-caused"),
    ("external-cause", "implementation-failure"),
)
_MISSING_VALUE_RULE_MARKERS = (
    "absent `failed_kind`",
    "missing `failed_kind`",
    "`failed_kind` is absent",
    "`failed_kind` is missing",
)


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text)


def _slice(text, start_marker, end_marker, include_end=False):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    if include_end:
        end += len(end_marker)
    return text[start:end]


def _i2c_section(text):
    return _slice(text, I2C_HEADING, SUPPORTING_CAST_HEADING)


def _batch_paragraph(text):
    """The raw `Batch mode` paragraph, from its marker up to the Same-cause
    label (so it ends with the blank line before the label)."""
    i2c = _i2c_section(text)
    start = i2c.index(BATCH_PARAGRAPH_MARKER)
    return i2c[start : i2c.index(SAME_CAUSE_LABEL, start)]


def _branch_worktree_model(text):
    return _slice(text, BRANCH_WORKTREE_MODEL_HEADING, STEP_I0_HEADING)


def _step_i0(text):
    return _slice(text, STEP_I0_HEADING, STEP_I1_HEADING)


def _exception_bullet(text):
    return _slice(
        _branch_worktree_model(text), EXCEPTION_BULLET_START, EXCEPTION_BULLET_END
    )


def _interactive_abort_bullet(text):
    return _slice(_i2c_section(text), ABORT_OPTION_START, NO_SKIP_MARKER)


def _menu_introduction(text):
    return _slice(
        _i2c_section(text), MENU_INTRO_START, MENU_INTRO_END, include_end=True
    )


def _missing(text, phrases):
    return [phrase for phrase in phrases if phrase not in text]


def _present(text, phrases):
    return [phrase for phrase in phrases if phrase in text]


def _restates_definition(text):
    if _BOTH_VALUES_TOGETHER_RE.search(text):
        return True
    for pair in _MEANINGS_GLOSS_MARKERS:
        if all(marker in text for marker in pair):
            return True
    return any(marker in text for marker in _MISSING_VALUE_RULE_MARKERS)


def _raw_layout_problems(
    raw_paragraph,
    following_text,
    tail=KEPT_BATCH_TAIL,
    ending=KEPT_BATCH_END,
):
    """Problems with the raw paragraph's layout: the kept prefix and tail,
    exactly one trailing blank line, and the Same-cause label right after.
    TAIL and ENDING default to the live paragraph's; the pre-change ones are
    passed to show that the matcher accepts the pre-change layout too."""
    problems = []
    if not raw_paragraph.startswith(KEPT_BATCH_PREFIX):
        problems.append("prefix before the first failed_kind changed")
    if not raw_paragraph.endswith(tail):
        problems.append("last two sentences changed")
    if not raw_paragraph.endswith(ending):
        problems.append("does not end with the notes sentence and one blank line")
    if raw_paragraph.endswith("\n\n\n"):
        problems.append("more than one trailing blank line")
    if not following_text.startswith(SAME_CAUSE_LABEL):
        problems.append("Same-cause label does not follow")
    return problems


def _union_scope_problems(paragraph):
    """task0005: problems with the classified-set clause of the whitespace-
    normalized `Batch mode` paragraph. [] means the clause names the union of
    both members and no longer carries the reconciled-only scope."""
    problems = []
    if UNION_PHRASE not in paragraph:
        problems.append("the paragraph lacks the union of both members")
    if UNION_RECONCILED_MEMBER_PHRASE not in paragraph:
        problems.append("the paragraph lacks the reconciled member")
    if UNION_WORKFLOW_YAML_MEMBER_PHRASE not in paragraph:
        problems.append("the paragraph lacks the workflow.yaml member")
    if OLD_SCOPE_CLAUSE in paragraph:
        problems.append("the paragraph still has the reconciled-only scope clause")
    return problems


def _divergence_sentence(paragraph):
    """The sentence of the whitespace-normalized paragraph that opens with the
    divergence wording, up to its closing full stop; "" when absent."""
    start = paragraph.find(DIVERGENCE_OPENING)
    if start == -1:
        return ""
    end = paragraph.find(". ", start)
    return paragraph[start:] if end == -1 else paragraph[start : end + 1]


def _divergence_problems(paragraph):
    """task0005: problems with the divergence sentence of the whitespace-
    normalized paragraph. [] means one sentence says the two members can
    diverge, cites Step I.2.b step 3 as the owner of workflow.yaml's own
    `failed` write, and stands before the infra condition sentence (so "each
    such task" there refers to the union)."""
    sentence = _divergence_sentence(paragraph)
    if not sentence:
        return ["the paragraph has no divergence sentence"]
    problems = []
    if DIVERGENCE_STEP_CITATION not in sentence:
        problems.append("the divergence sentence does not cite Step I.2.b step 3")
    if DIVERGENCE_OWNER_PHRASE not in sentence:
        problems.append("the divergence sentence does not name the owner write")
    infra_at = paragraph.find(BATCH_INFRA_CONDITION_PHRASE)
    if infra_at == -1 or paragraph.find(sentence) > infra_at:
        problems.append("the divergence sentence does not stand before the infra condition")
    return problems


class LiveDocumentTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.i2c_raw = _i2c_section(cls.text)
        cls.batch_raw = _batch_paragraph(cls.text)
        cls.batch = _normalize_ws(cls.batch_raw)
        cls.exception_raw = _exception_bullet(cls.text)
        cls.exception = _normalize_ws(cls.exception_raw)
        cls.model_raw = _branch_worktree_model(cls.text)
        cls.step_i0_raw = _step_i0(cls.text)
        cls.pre_batch = _normalize_ws(PRE_CHANGE_BATCH_PARAGRAPH)
        cls.pre_exception = _normalize_ws(PRE_CHANGE_EXCEPTION_BULLET)


# --- AC-1 (FR1): the infra condition ---------------------------------------



# --- AC-2 (FR1): the decision side ------------------------------------------



# --- AC-3 (FR1, FR6): routing, retained clauses, layout ---------------------


class TestBatchParagraphRoutingAndRetention(LiveDocumentTestCase):
    def test_ac3_decision_value_routes_to_stop_condition_3(self):
        self.assertIn(BATCH_DECISION_ROUTE_PHRASE, self.batch)

    def test_ac3_stop_keeps_the_existing_precedence_cited_from_batch_terminal_line(
        self,
    ):
        self.assertIn(BATCH_PRECEDENCE_PHRASE, self.batch)

    def test_ac3_infra_value_routes_to_the_develop_automatic_resume(self):
        self.assertIn(BATCH_INFRA_ROUTE_PHRASE, self.batch)

    def test_ac3_follow_up_task_applies_only_when_the_run_stops(self):
        self.assertIn(BATCH_FOLLOW_UP_PHRASE, self.batch)

    def test_ac3_retained_clauses_survive(self):
        self.assertEqual(_missing(self.batch, BATCH_RETAINED_PHRASES), [])

    def test_ac3_raw_layout_prefix_tail_and_single_blank_line(self):
        following = self.i2c_raw[
            self.i2c_raw.index(BATCH_PARAGRAPH_MARKER) + len(self.batch_raw) :
        ]
        self.assertEqual(_raw_layout_problems(self.batch_raw, following), [])

    def test_ac3_negative_proof_pre_change_paragraph_fails_the_routing_phrases(
        self,
    ):
        for phrase in BATCH_AC3_ROUTING_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.pre_batch)

    def test_ac3_negative_proof_retained_matcher_fires_when_a_clause_is_removed(
        self,
    ):
        for phrase in BATCH_RETAINED_PHRASES:
            with self.subTest(phrase=phrase):
                variant = self.batch.replace(phrase, "")
                self.assertEqual(_missing(variant, BATCH_RETAINED_PHRASES), [phrase])

    def test_ac3_negative_proof_variant_without_the_resume_citation_is_rejected(
        self,
    ):
        variant = self.batch.replace("(`skills/develop/SKILL.md`, the auto-resume block)", "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_INFRA_ROUTE_PHRASE, variant)

    def test_ac3_negative_proof_layout_matcher_flags_a_missing_blank_line(self):
        problems = _raw_layout_problems(
            self.batch_raw.rstrip("\n") + "\n", SAME_CAUSE_LABEL
        )
        self.assertIn(
            "does not end with the notes sentence and one blank line", problems
        )

    def test_ac3_negative_proof_layout_matcher_flags_an_extra_blank_line(self):
        problems = _raw_layout_problems(self.batch_raw + "\n", SAME_CAUSE_LABEL)
        self.assertIn("more than one trailing blank line", problems)

    def test_ac3_negative_proof_layout_matcher_flags_a_changed_prefix_and_tail(
        self,
    ):
        changed = self.batch_raw.replace(
            "`implement.failed-task`): no AskUserQuestion",
            "`implement.failed-task`):\nno AskUserQuestion",
        ).replace("taken automatically.", "taken automatically!")
        problems = _raw_layout_problems(changed, SAME_CAUSE_LABEL)
        self.assertIn("prefix before the first failed_kind changed", problems)
        self.assertIn("last two sentences changed", problems)

    def test_ac3_negative_proof_layout_matcher_flags_a_missing_label(self):
        problems = _raw_layout_problems(self.batch_raw, "Another paragraph.")
        self.assertIn("Same-cause label does not follow", problems)

    def test_ac3_layout_matcher_accepts_the_pre_change_layout(self):
        # The pre-change sample passes the layout matcher too: the kept
        # prefix, tail and single blank line are exactly what this task
        # leaves byte-identical.
        self.assertEqual(
            _raw_layout_problems(
                PRE_CHANGE_BATCH_PARAGRAPH,
                SAME_CAUSE_LABEL,
                tail=PRE_CHANGE_BATCH_TAIL,
                ending=PRE_CHANGE_BATCH_END,
            ),
            [],
        )
        # With the live tail and ending the pre-change paragraph is rejected.
        self.assertIn(
            "last two sentences changed",
            _raw_layout_problems(PRE_CHANGE_BATCH_PARAGRAPH, SAME_CAUSE_LABEL),
        )


# --- AC-4 (FR6): the abort terminal-commit exception ------------------------


class TestAbortTerminalCommitException(LiveDocumentTestCase):
    def test_ac4_names_a_kind_field_carrying_the_batch_classification_value(self):
        self.assertIn(EXCEPTION_KIND_PHRASE, self.exception)

    def test_ac4_no_longer_names_a_fixed_decision_value(self):
        self.assertEqual(_present(self.exception, EXCEPTION_REMOVED_PHRASES), [])

    def test_ac4_re_derives_the_same_value_from_committed_facts(self):
        self.assertIn(EXCEPTION_REDERIVE_PHRASE, self.exception)

    def test_ac4_stop_follows_the_binding_only_for_decision_or_the_cap(self):
        self.assertIn(EXCEPTION_STOP_PHRASE, self.exception)

    def test_ac4_names_the_automatic_resume_for_infra_below_the_cap(self):
        self.assertIn(EXCEPTION_INFRA_BELOW_CAP_PHRASE, self.exception)

    def test_ac4_retained_phrases_survive(self):
        self.assertEqual(_missing(self.exception, EXCEPTION_RETAINED_PHRASES), [])

    def test_ac4_detail_and_resume_conditions_lines_are_byte_identical(self):
        self.assertTrue(self.exception_raw.endswith(KEPT_EXCEPTION_DETAIL_TAIL))

    def test_ac4_negative_proof_pre_change_bullet_fails_every_new_phrase(self):
        for phrase in EXCEPTION_NEW_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.pre_exception)

    def test_ac4_negative_proof_pre_change_bullet_trips_the_removed_phrase(self):
        self.assertEqual(
            _present(self.pre_exception, EXCEPTION_REMOVED_PHRASES),
            list(EXCEPTION_REMOVED_PHRASES),
        )

    def test_ac4_negative_proof_pre_change_bullet_keeps_the_retained_phrases(self):
        # The retained-phrase matcher is not vacuous: it also accepts the
        # pre-change bullet, so a removal in the live bullet is the only way
        # it fires.
        self.assertEqual(_missing(self.pre_exception, EXCEPTION_RETAINED_PHRASES), [])

    def test_ac4_negative_proof_retained_matcher_fires_when_a_phrase_is_removed(
        self,
    ):
        for phrase in EXCEPTION_RETAINED_PHRASES:
            with self.subTest(phrase=phrase):
                variant = self.exception.replace(phrase, "")
                self.assertIn(phrase, _missing(variant, EXCEPTION_RETAINED_PHRASES))

    def test_ac4_negative_proof_variant_without_the_resume_citation_is_rejected(
        self,
    ):
        variant = self.exception.replace(EXCEPTION_INFRA_BELOW_CAP_PHRASE, "")
        self.assertNotEqual(variant, self.exception)
        self.assertNotIn(EXCEPTION_INFRA_BELOW_CAP_PHRASE, variant)

    def test_ac4_negative_proof_variant_with_a_fixed_value_is_rejected(self):
        variant = self.exception.replace(
            "carrying the value Step I.2.c's batch classification chose",
            "valued `decision`",
        )
        self.assertNotEqual(variant, self.exception)
        self.assertNotIn(EXCEPTION_KIND_PHRASE, variant)
        self.assertEqual(
            _present(variant, ("valued `decision`",)), ["valued `decision`"]
        )

    def test_ac7_exactly_this_stop_claim_is_absent_and_the_stops_are_stated(self):
        for phrase in EXCEPTION_REMOVED_PHRASES[1:]:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.exception)
                # Negative proof: the pre-change bullet carries the claim,
                # so the absence above is not vacuous.
                self.assertIn(phrase, self.pre_exception)
        for phrase in EXCEPTION_STOPS_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.exception)
                self.assertNotIn(phrase, self.pre_exception)


class TestEditedRegionsKeepTheLiteralDiscipline(LiveDocumentTestCase):
    def test_ac4_branch_worktree_model_spells_no_failed_kind(self):
        self.assertNotIn(FAILED_KIND_LITERAL, self.model_raw)

    def test_ac4_step_i0_spells_no_failed_kind(self):
        self.assertNotIn(FAILED_KIND_LITERAL, self.step_i0_raw)

    def test_ac4_first_failed_kind_mention_is_still_after_step_i1_heading(self):
        self.assertGreater(
            self.text.index(FAILED_KIND_LITERAL), self.text.index(STEP_I1_HEADING)
        )

    def test_ac4_document_contains_no_stop_reason_code_literal(self):
        self.assertEqual(_present(self.text, REASON_CODE_LITERALS), [])

    def test_ac7_edited_regions_add_no_gate_id_or_workflow_key_literal(self):
        for name, region in (
            ("batch paragraph", self.batch_raw),
            ("exception bullet", self.exception_raw),
        ):
            with self.subTest(region=name):
                self.assertEqual(_present(region, NEW_KEY_AND_ID_LITERALS), [])

    def test_ac7_step_i2c_has_no_definition_shaped_restatement(self):
        self.assertFalse(_restates_definition(self.i2c_raw))

    def test_ac4_negative_proof_reason_code_detector_fires_on_a_synthetic_literal(
        self,
    ):
        for code in REASON_CODE_LITERALS:
            with self.subTest(code=code):
                variant = self.exception_raw + f" It stops with {code}."
                self.assertEqual(_present(variant, REASON_CODE_LITERALS), [code])

    def test_ac4_negative_proof_failed_kind_detector_fires_on_a_synthetic_literal(
        self,
    ):
        variant = self.exception.replace("kind field", "`failed_kind`", 1)
        self.assertIn(FAILED_KIND_LITERAL, variant)
        self.assertNotIn(FAILED_KIND_LITERAL, self.exception)

    def test_ac7_negative_proof_gate_id_and_key_detectors_fire(self):
        for literal in NEW_KEY_AND_ID_LITERALS:
            with self.subTest(literal=literal):
                variant = self.batch_raw + f" Sets `{literal}`."
                self.assertEqual(_present(variant, NEW_KEY_AND_ID_LITERALS), [literal])

    def test_ac7_negative_proof_definition_detector_fires_on_both_values(self):
        for separator in ("/", ",", " or", " and"):
            with self.subTest(separator=separator):
                variant = self.i2c_raw + f"\nValues: `infra`{separator} `decision`.\n"
                self.assertTrue(_restates_definition(variant))
                variant = self.i2c_raw + f"\nValues: `decision`{separator} `infra`.\n"
                self.assertTrue(_restates_definition(variant))

    def test_ac7_negative_proof_definition_detector_fires_on_a_gloss_pair(self):
        for first, second in _MEANINGS_GLOSS_MARKERS:
            with self.subTest(pair=(first, second)):
                variant = self.i2c_raw + f"\nA {first} failure, not a {second} one.\n"
                self.assertTrue(_restates_definition(variant))

    def test_ac7_negative_proof_definition_detector_fires_on_a_missing_value_phrase(
        self,
    ):
        for marker in _MISSING_VALUE_RULE_MARKERS:
            with self.subTest(marker=marker):
                self.assertTrue(
                    _restates_definition(self.i2c_raw + f"\nWhen {marker}, read it.\n")
                )


# --- AC-5 (FR5): the interactive option stays byte-identical ----------------


class TestInteractiveOptionIsByteIdentical(LiveDocumentTestCase):
    def test_ac5_interactive_abort_phase_bullet_is_byte_identical_to_base(self):
        self.assertEqual(_interactive_abort_bullet(self.text), BASE_ABORT_OPTION_BULLET)

    def test_ac5_menu_introduction_is_byte_identical_to_base(self):
        self.assertEqual(_menu_introduction(self.text), BASE_MENU_INTRODUCTION)

    def test_ac5_negative_proof_a_changed_bullet_is_rejected(self):
        live = _interactive_abort_bullet(self.text)
        for old, new in (
            ("of the queue state script run it makes\n  at the moment the abort runs",
             "of the queue state script run it makes\n  at the start of the phase"),
            ("`failure_policy.abort_failed_kind`", "`decision`"),
            ("with `failed_kind` in that", "with the kind in that"),
        ):
            with self.subTest(old=old):
                variant = live.replace(old, new)
                self.assertNotEqual(variant, live)
                self.assertNotEqual(variant, BASE_ABORT_OPTION_BULLET)

    def test_ac5_negative_proof_the_pre_script_bullet_is_rejected(self):
        # The bullet as it read before the `abort` op took over the capture,
        # the refresh and the commit (verbatim sample) is not the pinned one.
        self.assertNotEqual(PRE_SCRIPT_ABORT_OPTION_BULLET, BASE_ABORT_OPTION_BULLET)
        self.assertTrue(PRE_SCRIPT_ABORT_OPTION_BULLET.startswith(ABORT_OPTION_START))
        self.assertIn("ABORT_TIP", PRE_SCRIPT_ABORT_OPTION_BULLET)
        self.assertNotIn("ABORT_TIP", _interactive_abort_bullet(self.text))

    def test_ac5_negative_proof_a_changed_introduction_is_rejected(self):
        live = _menu_introduction(self.text)
        variant = live.replace("do not refill", "refill")
        self.assertNotEqual(variant, live)
        self.assertNotEqual(variant, BASE_MENU_INTRODUCTION)

    def test_ac5_negative_proof_the_interactive_bullet_has_no_batch_classification(
        self,
    ):
        # The batch classification wording lives only in the Batch mode
        # paragraph; the interactive option keeps its single-task wording.
        live = _normalize_ws(_interactive_abort_bullet(self.text))
        self.assertNotIn(BATCH_SCOPE_PHRASE, live)
        self.assertNotIn("every task whose reconciled state", live)


# --- orphaned-infra-resume/task0005: the classified set is the union --------



# --- AC-6 (FR7, NFR3): non-vacuity and the standard-library-only guard ------


class TestNonVacuityGuards(LiveDocumentTestCase):
    def test_every_slice_is_non_empty_and_its_anchor_exists(self):
        slices = (
            ("batch paragraph", self.batch_raw, BATCH_PARAGRAPH_MARKER),
            ("exception bullet", self.exception_raw, EXCEPTION_BULLET_START),
            ("branch & worktree model", self.model_raw, BRANCH_WORKTREE_MODEL_HEADING),
            ("step I.0", self.step_i0_raw, STEP_I0_HEADING),
            ("I.2.c", self.i2c_raw, I2C_HEADING),
            (
                "interactive abort bullet",
                _interactive_abort_bullet(self.text),
                ABORT_OPTION_START,
            ),
            ("menu introduction", _menu_introduction(self.text), MENU_INTRO_START),
        )
        for name, piece, anchor in slices:
            with self.subTest(slice=name):
                self.assertGreater(len(piece), 100)
                self.assertTrue(piece.startswith(anchor))

    def test_batch_slice_is_the_paragraph_before_the_same_cause_label(self):
        self.assertNotIn(SAME_CAUSE_LABEL, self.batch_raw)
        self.assertIn("`implement.failed-task`", self.batch_raw)
        self.assertTrue(self.batch_raw.endswith(KEPT_BATCH_END))

    def test_verbatim_samples_are_the_base_revision_slices(self):
        self.assertTrue(PRE_CHANGE_BATCH_PARAGRAPH.startswith(BATCH_PARAGRAPH_MARKER))
        self.assertIn("unconditionally", PRE_CHANGE_BATCH_PARAGRAPH)
        self.assertIn("valued `decision`", PRE_CHANGE_EXCEPTION_BULLET)
        self.assertTrue(BASE_ABORT_OPTION_BULLET.startswith(ABORT_OPTION_START))
        self.assertTrue(BASE_MENU_INTRODUCTION.startswith(MENU_INTRO_START))
        self.assertTrue(BASE_MENU_INTRODUCTION.endswith(MENU_INTRO_END))

    def test_kept_raw_pieces_are_non_empty(self):
        self.assertGreater(len(KEPT_BATCH_PREFIX), 100)
        self.assertGreater(len(KEPT_BATCH_TAIL), 50)
        self.assertGreater(len(KEPT_EXCEPTION_DETAIL_TAIL), 100)

    def test_phrase_matchers_flag_absence_on_empty_text(self):
        for phrases in (
            BATCH_AC1_PHRASES,
            BATCH_AC2_PHRASES,
            BATCH_AC3_ROUTING_PHRASES,
            BATCH_RETAINED_PHRASES,
            EXCEPTION_NEW_PHRASES,
            EXCEPTION_RETAINED_PHRASES,
        ):
            self.assertEqual(_missing("", phrases), list(phrases))
        self.assertFalse(_restates_definition(""))
        self.assertEqual(_present("", REASON_CODE_LITERALS), [])


class TestModuleImportsStdlibOnly(unittest.TestCase):
    def test_module_uses_only_standard_library_imports(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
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
