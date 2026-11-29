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
  (verbatim constants below).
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
BASE_ABORT_OPTION_BULLET = (
    '- **abort phase** — capture `ABORT_TIP=$(git -C "$WT_ROOT/integration"\n'
    '  rev-parse em-workflow/{feature}/integration)`, refresh the integration\n'
    '  worktree (the same `reset --hard em-workflow/{feature}/integration` the\n'
    "  rejected path above uses), set the `implement` step's `status` to\n"
    '  `failed` in workflow.yaml, together with `failed_kind` in that same single write —\n'
    "  `infra` when the failing task's failure originates from a journal\n"
    '  `failed` event whose reason is `orphaned` or `stale-launched` (the\n'
    '  orphaned-`launched` convergence paragraph above already establishes\n'
    '  this), `decision`\n'
    '  otherwise — the single write this path makes — and commit exactly\n'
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
KEPT_BATCH_PREFIX = PRE_CHANGE_BATCH_PARAGRAPH[
    : PRE_CHANGE_BATCH_PARAGRAPH.index("`failed_kind`") + len("`failed_kind`")
]
KEPT_BATCH_TAIL = PRE_CHANGE_BATCH_PARAGRAPH[
    PRE_CHANGE_BATCH_PARAGRAPH.index("Route-back-to-planning") :
]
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
    "auto-select **retry** ONCE per task (kept worktree, I.2.a resume "
    "guard). A task that fails a second time",
    "refresh the integration worktree",
    "set and commit the `implement` step's `status` to `failed`",
    "via `commit-docs.sh`",
    "(no `create-plan` `needs_update`, no task status or notes write set, "
    "no worktree or branch cleanup",
    "the terminal status write and its own commit are the ONLY side effect",
    "report and stop",
    "Non-packet gates table",
    "`implement.failed-task`",
    "Route-back-to-planning is never taken automatically",
    "Track the retry-consumed state per task in `tasks.{T}.notes`.",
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
EXCEPTION_NEW_PHRASES = (
    EXCEPTION_KIND_PHRASE,
    EXCEPTION_REDERIVE_PHRASE,
    EXCEPTION_STOP_PHRASE,
    EXCEPTION_INFRA_BELOW_CAP_PHRASE,
)
EXCEPTION_REMOVED_PHRASES = ("valued `decision`",)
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
    "stays uncommitted in the integration worktree",
    "is not on the branch",
    "never carries uncommitted state across turns",
    "exactly this stop",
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


def _raw_layout_problems(raw_paragraph, following_text):
    """Problems with the raw paragraph's layout: the kept prefix and tail,
    exactly one trailing blank line, and the Same-cause label right after."""
    problems = []
    if not raw_paragraph.startswith(KEPT_BATCH_PREFIX):
        problems.append("prefix before the first failed_kind changed")
    if not raw_paragraph.endswith(KEPT_BATCH_TAIL):
        problems.append("last two sentences changed")
    if not raw_paragraph.endswith("`tasks.{T}.notes`.\n\n"):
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


class TestBatchParagraphInfraCondition(LiveDocumentTestCase):
    def test_ac1_paragraph_scopes_to_every_task_reconciled_failed(self):
        self.assertIn(BATCH_SCOPE_PHRASE, self.batch)

    def test_ac1_paragraph_writes_infra_only_for_orphaned_or_stale_launched(self):
        self.assertIn(BATCH_INFRA_CONDITION_PHRASE, self.batch)

    def test_ac1_paragraph_excludes_the_write_rejection_marker_from_infra(self):
        self.assertIn(BATCH_MARKER_EXCLUSION_PHRASE, self.batch)

    def test_ac1_both_reason_names_appear(self):
        self.assertEqual(_missing(self.batch, BATCH_REASON_NAMES), [])

    def test_ac1_removed_wording_is_gone(self):
        self.assertEqual(_present(self.batch, BATCH_REMOVED_PHRASES), [])

    def test_ac1_negative_proof_pre_change_paragraph_fails_every_new_phrase(self):
        for phrase in BATCH_AC1_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.pre_batch)

    def test_ac1_negative_proof_pre_change_paragraph_trips_every_removed_phrase(
        self,
    ):
        self.assertEqual(
            _present(self.pre_batch, BATCH_REMOVED_PHRASES),
            list(BATCH_REMOVED_PHRASES),
        )

    def test_ac1_negative_proof_variant_without_stale_launched_is_rejected(self):
        variant = self.batch.replace(" or `stale-launched`", "")
        self.assertNotEqual(variant, self.batch)
        self.assertIn(BATCH_INFRA_CONDITION_PHRASE, self.batch)
        self.assertNotIn(BATCH_INFRA_CONDITION_PHRASE, variant)
        self.assertEqual(_missing(variant, BATCH_REASON_NAMES), ["`stale-launched`"])

    def test_ac1_negative_proof_variant_without_orphaned_is_rejected(self):
        variant = self.batch.replace("`orphaned` or ", "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_INFRA_CONDITION_PHRASE, variant)
        self.assertEqual(_missing(variant, BATCH_REASON_NAMES), ["`orphaned`"])

    def test_ac1_negative_proof_variant_without_marker_exclusion_is_rejected(self):
        variant = self.batch.replace(BATCH_MARKER_EXCLUSION_PHRASE, "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_MARKER_EXCLUSION_PHRASE, variant)

    def test_ac1_negative_proof_removed_wording_detector_fires_on_variant(self):
        variant = self.batch + " Valued unconditionally."
        self.assertEqual(_present(variant, ("unconditionally",)), ["unconditionally"])


# --- AC-2 (FR1): the decision side ------------------------------------------


class TestBatchParagraphDecisionSide(LiveDocumentTestCase):
    def test_ac2_every_other_case_writes_decision(self):
        self.assertIn(BATCH_DECISION_OTHERWISE_PHRASE, self.batch)

    def test_ac2_names_the_decision_side_cases(self):
        self.assertIn(BATCH_DECISION_CASES_PHRASE, self.batch)

    def test_ac2_names_the_marker_case(self):
        self.assertIn(BATCH_DECISION_MARKER_PHRASE, self.batch)

    def test_ac2_says_no_other_signal_is_read(self):
        self.assertIn(BATCH_NO_OTHER_SIGNAL_PHRASE, self.batch)

    def test_ac2_names_no_such_signal(self):
        self.assertEqual(_present(self.batch, BATCH_NAMED_SIGNAL_WORDS), [])

    def test_ac2_negative_proof_pre_change_paragraph_fails_every_new_phrase(self):
        for phrase in BATCH_AC2_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.pre_batch)

    def test_ac2_negative_proof_variant_without_the_cases_is_rejected(self):
        variant = self.batch.replace(BATCH_DECISION_CASES_PHRASE, "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_DECISION_CASES_PHRASE, variant)

    def test_ac2_negative_proof_variant_without_the_marker_case_is_rejected(self):
        variant = self.batch.replace(BATCH_DECISION_MARKER_PHRASE, "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_DECISION_MARKER_PHRASE, variant)

    def test_ac2_negative_proof_variant_without_the_no_signal_sentence_is_rejected(
        self,
    ):
        variant = self.batch.replace(BATCH_NO_OTHER_SIGNAL_PHRASE, "")
        self.assertNotEqual(variant, self.batch)
        self.assertNotIn(BATCH_NO_OTHER_SIGNAL_PHRASE, variant)

    def test_ac2_negative_proof_named_signal_detector_fires_on_each_word(self):
        for word in BATCH_NAMED_SIGNAL_WORDS:
            with self.subTest(word=word):
                variant = self.batch + f" The {word} is read."
                self.assertEqual(_present(variant, BATCH_NAMED_SIGNAL_WORDS), [word])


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
            "refresh\nthe integration worktree", "refresh the\nintegration worktree"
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
            _raw_layout_problems(PRE_CHANGE_BATCH_PARAGRAPH, SAME_CAUSE_LABEL), []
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
            _present(variant, EXCEPTION_REMOVED_PHRASES),
            list(EXCEPTION_REMOVED_PHRASES),
        )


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
            ("`decision`\n  otherwise", "`decision`\n  always"),
            ("`orphaned` or `stale-launched`", "`orphaned`"),
            ("with `failed_kind` in that", "with the kind in that"),
        ):
            with self.subTest(old=old):
                variant = live.replace(old, new)
                self.assertNotEqual(variant, live)
                self.assertNotEqual(variant, BASE_ABORT_OPTION_BULLET)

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


class TestBatchParagraphClassifiedSetIsTheUnion(LiveDocumentTestCase):
    """task0005 AC-1, AC-2, AC-4, AC-5: the Step I.2.c `Batch mode`
    paragraph applies the abort-phase option's rule to the union of the
    reconciled `failed` tasks and the tasks workflow.yaml reports as
    `status: failed`, says the two members can diverge, and keeps everything
    else of the paragraph."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.t5_base = _normalize_ws(TASK0005_BASE_BATCH_PARAGRAPH)

    # AC-1

    def test_task0005_ac1_live_paragraph_names_the_union_of_both_members(self):
        self.assertEqual(_union_scope_problems(self.batch), [])
        self.assertIn(UNION_PHRASE, self.batch)

    def test_task0005_ac1_live_paragraph_carries_the_new_scope_clause(self):
        self.assertIn(NEW_SCOPE_CLAUSE, self.batch)

    def test_task0005_ac1_old_scope_clause_is_gone(self):
        self.assertNotIn(OLD_SCOPE_CLAUSE, self.batch)

    # AC-2

    def test_task0005_ac2_live_paragraph_says_the_two_members_can_diverge(self):
        self.assertEqual(_divergence_problems(self.batch), [])
        self.assertIn(DIVERGENCE_SENTENCE, self.batch)

    def test_task0005_ac2_divergence_sentence_cites_step_i2b_step_3(self):
        self.assertIn(DIVERGENCE_STEP_CITATION, _divergence_sentence(self.batch))

    def test_task0005_ac2_infra_condition_and_decision_side_survive(self):
        for phrase in (
            BATCH_INFRA_CONDITION_PHRASE,
            BATCH_MARKER_EXCLUSION_PHRASE,
            BATCH_DECISION_OTHERWISE_PHRASE,
            BATCH_DECISION_CASES_PHRASE,
            BATCH_NO_OTHER_SIGNAL_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.batch)

    def test_task0005_ac2_paragraph_names_no_exit_or_rate_limit_signal(self):
        self.assertEqual(_present(self.batch, BATCH_NAMED_SIGNAL_WORDS), [])

    # AC-4

    def test_task0005_ac4_outside_the_edit_regions_the_paragraph_is_unchanged(
        self,
    ):
        reverted = self.batch.replace(NEW_SCOPE_CLAUSE, OLD_SCOPE_CLAUSE, 1).replace(
            " " + DIVERGENCE_SENTENCE, "", 1
        )
        self.assertNotEqual(reverted, self.batch)
        self.assertEqual(reverted, self.t5_base)

    def test_task0005_ac4_edited_paragraph_adds_no_gate_id_or_workflow_key(self):
        self.assertEqual(_present(self.batch_raw, NEW_KEY_AND_ID_LITERALS), [])
        self.assertEqual(_present(self.batch_raw, REASON_CODE_LITERALS), [])

    def test_task0005_ac4_paragraph_has_no_backticked_value_pair(self):
        self.assertFalse(_restates_definition(self.batch_raw))

    # AC-5: negative proofs against the verbatim base revision and variants

    def test_task0005_ac5_negative_proof_base_revision_paragraph_fails_the_union_matcher(
        self,
    ):
        self.assertEqual(
            _union_scope_problems(self.t5_base),
            [
                "the paragraph lacks the union of both members",
                "the paragraph lacks the reconciled member",
                "the paragraph lacks the workflow.yaml member",
                "the paragraph still has the reconciled-only scope clause",
            ],
        )

    def test_task0005_ac5_negative_proof_variant_without_the_workflow_yaml_member_fails(
        self,
    ):
        variant = self.batch.replace(" and " + UNION_WORKFLOW_YAML_MEMBER_PHRASE, "")
        self.assertNotEqual(variant, self.batch)
        problems = _union_scope_problems(variant)
        self.assertIn("the paragraph lacks the union of both members", problems)
        self.assertIn("the paragraph lacks the workflow.yaml member", problems)
        self.assertNotIn("the paragraph lacks the reconciled member", problems)

    def test_task0005_ac5_negative_proof_variant_without_the_reconciled_member_fails(
        self,
    ):
        variant = self.batch.replace(UNION_RECONCILED_MEMBER_PHRASE + " and ", "")
        self.assertNotEqual(variant, self.batch)
        problems = _union_scope_problems(variant)
        self.assertIn("the paragraph lacks the union of both members", problems)
        self.assertIn("the paragraph lacks the reconciled member", problems)
        self.assertNotIn("the paragraph lacks the workflow.yaml member", problems)

    def test_task0005_ac5_negative_proof_variant_with_the_old_scope_clause_fails(
        self,
    ):
        variant = self.batch.replace(NEW_SCOPE_CLAUSE, OLD_SCOPE_CLAUSE, 1)
        self.assertNotEqual(variant, self.batch)
        self.assertIn(
            "the paragraph still has the reconciled-only scope clause",
            _union_scope_problems(variant),
        )

    def test_task0005_ac5_negative_proof_base_revision_paragraph_fails_the_divergence_matcher(
        self,
    ):
        self.assertEqual(
            _divergence_problems(self.t5_base),
            ["the paragraph has no divergence sentence"],
        )

    def test_task0005_ac5_negative_proof_variant_without_the_divergence_sentence_fails(
        self,
    ):
        variant = self.batch.replace(" " + DIVERGENCE_SENTENCE, "", 1)
        self.assertNotEqual(variant, self.batch)
        self.assertEqual(
            _divergence_problems(variant),
            ["the paragraph has no divergence sentence"],
        )

    def test_task0005_ac5_negative_proof_variant_without_the_step_citation_fails(
        self,
    ):
        variant = self.batch.replace(DIVERGENCE_STEP_CITATION, "Step I.2.b", 1)
        self.assertNotEqual(variant, self.batch)
        self.assertIn(
            "the divergence sentence does not cite Step I.2.b step 3",
            _divergence_problems(variant),
        )

    def test_task0005_ac5_negative_proof_variant_with_the_sentence_after_the_infra_condition_fails(
        self,
    ):
        moved = self.batch.replace(" " + DIVERGENCE_SENTENCE, "", 1).replace(
            BATCH_NO_OTHER_SIGNAL_PHRASE,
            BATCH_NO_OTHER_SIGNAL_PHRASE + " " + DIVERGENCE_SENTENCE,
            1,
        )
        self.assertNotEqual(moved, self.batch)
        self.assertIn(
            "the divergence sentence does not stand before the infra condition",
            _divergence_problems(moved),
        )

    # AC-5: non-vacuity

    def test_task0005_ac5_non_vacuity_base_sample_is_the_old_paragraph(self):
        self.assertTrue(TASK0005_BASE_BATCH_PARAGRAPH.startswith(BATCH_PARAGRAPH_MARKER))
        self.assertTrue(TASK0005_BASE_BATCH_PARAGRAPH.endswith("`tasks.{T}.notes`.\n\n"))
        self.assertGreater(len(TASK0005_BASE_BATCH_PARAGRAPH), 1000)
        self.assertIn(OLD_SCOPE_CLAUSE, self.t5_base)
        self.assertNotIn(UNION_PHRASE, self.t5_base)
        self.assertNotIn(DIVERGENCE_OPENING, self.t5_base)

    def test_task0005_ac5_non_vacuity_anchors_exist_in_the_live_paragraph(self):
        self.assertGreater(len(self.batch), 1000)
        for anchor in (
            UNION_PHRASE,
            NEW_SCOPE_CLAUSE,
            DIVERGENCE_OPENING,
            DIVERGENCE_STEP_CITATION,
            BATCH_INFRA_CONDITION_PHRASE,
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, self.batch)

    def test_task0005_ac5_non_vacuity_matchers_flag_empty_text(self):
        self.assertEqual(len(_union_scope_problems("")), 3)
        self.assertEqual(
            _divergence_problems(""), ["the paragraph has no divergence sentence"]
        )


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
        self.assertTrue(self.batch_raw.endswith("`tasks.{T}.notes`.\n\n"))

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
