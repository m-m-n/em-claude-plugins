"""Tests for orphaned-infra-resume/task0004: batch-mode.md and
batch-terminal-line.md stop saying that the batch second-failure abort always
writes `decision`.

Covers task0004 Acceptance Criteria
(feature-docs/orphaned-infra-resume/tasks/task0004.md):

- AC-1 (FR1, FR6): the `implement.failed-task` row of the Non-packet gates
  table says the abort's `failed_kind` follows the classification in
  `references/implement-phase.md` Step I.2.c. It is `decision` unless every
  failing task's failure originates from a journal `failed` event whose
  reason is `orphaned` or `stale-launched` and none carries the
  write-rejection marker. The unconditional "to `decision`; exactly that
  write is committed" clause is gone, "to `decision`", "also sets
  `failed_kind`" and the schema citation stay, and the row names no
  backticked `infra`.
- AC-2 (FR6): the row says the develop skill's automatic resume may resume
  the run below its cap, and that after such a resume each such failed task
  gets its automatic retry once more, with Step I.2.c cited. Every clause the
  plan keeps is still there, in order, and the row stays one line.
- AC-3 (FR6): in the "Precedence rule:" paragraph of batch-terminal-line.md
  the collision sentence names `implement: failed` with the `failed_kind`
  value the abort's classification chose, citing Step I.2.c, and no longer
  contains "`failed_kind: decision`". The Control-character exception
  sentences are byte-identical to the base revision.
- AC-4 (FR4): the paragraph says a `failed` the develop skill's automatic
  resume admits below its cap reaches no stop, and that at the cap the
  existing binding applies (same run -> `implement-second-failure`, earlier
  run -> `stop-condition-3`). The `step_needs_intervention` row's cap clause
  is byte-identical to the base revision.
- AC-5 (NFR1): the stop reason code table still has the same thirteen codes
  and states in the same order, the coverage table the same fourteen rows,
  neither document names a backticked `infra`, a gloss phrase or a
  missing-value restatement, both still cite
  `references/workflow-schema.md`, and the paragraph has no blank line inside,
  negates every `unmapped_stop` mention and does not name `no-work-required`.
- AC-6 (FR7, NFR3): standard library only; exact-wording constants are
  matched after whitespace normalization; every matcher has a negative proof
  against the verbatim base-revision row or paragraph, or against a synthetic
  variant, and the slices carry non-vacuity guards.

The base-revision samples below are captured verbatim with
`git show HEAD:<path>` before this task's edit and are never paraphrased.
They are used only as negative proofs.

orphaned-infra-resume/task0005 (review round 1 rework, finding
`fbd52fff49fc6da2`) widens the row's classified set from "every failing
task" to the tasks reconciled `failed` and the tasks workflow.yaml reports as
`status: failed`: ROW_CLASSIFICATION below pins the new clause, and
`TestRowClassifiedSetIsTheUnion` detects both members, with negative proofs
against the verbatim task0005 base-revision row and one-member variants.

develop-next-action-script/task0003 (FR13) refreshes the pins that named
`skills/develop/SKILL.md` as the place of the infra automatic-resume / cap
decision: ROW_RESUME, RESUME_CLARIFICATION, PARAGRAPH_CAP_CLAUSE_RAW and
STEP_NEEDS_INTERVENTION_ROW now cite `scripts/next-action.py` and differ from
the old constants only in that citation. The base-revision samples keep their
original text and are used only as negative proofs; the Stop point coverage
table and its Source column stay pinned as they were.

emit-batch-result-script/task0002 (D2) removes `## Stop reason codes`, and
with it the `step_needs_intervention` Meaning row, from
`batch-terminal-line.md`. The thirteen codes are now the distinct codes of the
coverage table's Reason code column (`_code_state_pairs`, each paired with
the state the script gives the stop point of its row; the document no longer
states that state);
the row's cap clause lives in the Precedence rule paragraph only, so
`PARAGRAPH_CAP_CLAUSE_RAW` is the paragraph's own sentence ending at its
final stop, and the paragraph now cites the missing-value case of
`failed_kind` itself (`PARAGRAPH_ANCHORS`). `_cap_row_problems` reports the
row if it comes back. Test names are kept because records cite them.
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
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
TERMINAL_LINE_PATH = PLUGIN_ROOT / "references" / "batch-terminal-line.md"

ROW_ANCHOR = "| `implement.failed-task`"
PRECEDENCE_LABEL = "Precedence rule:"
# emit-batch-result-script/task0002 (D2): the paragraph itself cites the
# missing-value case of `failed_kind`, where the removed
# `step_needs_intervention` row used to.
PARAGRAPH_MISSING_VALUE_CITATION = (
    "(including the missing-value case per `references/workflow-schema.md`)"
)
COVERAGE_HEADING = "## Stop point coverage"
SCHEMA_CITATION = "references/workflow-schema.md"
STEP_I2C_CITATION = "`references/implement-phase.md` Step I.2.c"

# --- AC-1 / AC-2: the row's exact wording (whitespace-normalized) ----------

# The classification clause that replaces the unconditional one.
# orphaned-infra-resume/task0005: the clause now names the tasks the abort
# classifies as both members (each task reconciled `failed` and each task
# workflow.yaml reports as `status: failed`) instead of "every failing task".
ROW_CLASSIFICATION = (
    "also sets `failed_kind` — defined in `references/workflow-schema.md` — "
    "following the abort's classification in "
    "`references/implement-phase.md` Step I.2.c: to `decision` unless every "
    "task the abort classifies — each task reconciled `failed` and each task "
    "that workflow.yaml reports as `status: failed` — has a failure that "
    "originates from a journal `failed` event whose reason is `orphaned` or "
    "`stale-launched` and none of them carries the write-rejection marker "
    "below; exactly that write is committed."
)
# The unconditional clause the row must no longer carry.
ROW_UNCONDITIONAL_CLAUSE = "to `decision`; exactly that write is committed"
ROW_RESUME = (
    "The develop skill's automatic resume (`scripts/next-action.py`) may "
    "then resume the run below its cap instead of stopping."
)
# develop-next-action-script/task0003: the place the decision is cited at, and
# the place it is no longer cited at.
DECISION_OWNER_CITATION = "`scripts/next-action.py`"
RETIRED_DECISION_OWNER_CITATION = "`skills/develop/SKILL.md`"
ROW_RETRY_AGAIN = (
    "After such a resume, each failed task whose failure originates from "
    "such an event gets its automatic retry once more "
    "(`references/implement-phase.md` Step I.2.c)."
)

# Clauses kept unchanged, in the order they stand in the row.
ROW_KEPT_IN_ORDER = (
    "| `implement.failed-task` — Step I.2.c task failure after the "
    "parent-side-adoption protocol is exhausted "
    "(`references/implement-phase.md` Step I.2.c: retry / "
    "route-back-to-planning / abort via AskUserQuestion) |",
    "Auto-select **retry** once per task (kept worktree, I.2.a resume guard).",
    "A second failure on the SAME task → **abort phase**: the `implement` "
    "step's `status` is written to `failed`, and that same write",
    ROW_CLASSIFICATION,
    ROW_RESUME,
    ROW_RETRY_AGAIN,
    "Route-back-to-planning is never taken automatically.",
    "A failed task whose `tasks.{T}.notes` begins with the write-rejection "
    "marker (`report-name-write-rejected:`) consumes no automatic retry: "
    "when no retry remains to dispatch and nothing is in flight, the same "
    "abort phase runs, with `failed_kind` valued `decision`, and the stop "
    "report carries the target path, the rejection text and the resume "
    "condition — complete the final-path correction by re-running develop "
    "naming the feature.",
    "Every failure without the marker is handled as above.",
    "Full detail: `references/implement-phase.md` Step I.2.c |",
)

# --- AC-3 / AC-4 / AC-5: the Precedence paragraph's exact wording ----------

COLLISION_START = "In this collision's case"
COLLISION_END = "this is distinct from"
COLLISION_NEW = (
    "In this collision's case, the terminal status write — `implement: "
    "failed` together with the `failed_kind` value the abort's "
    "classification chose (`references/implement-phase.md` Step I.2.c) — "
    "exists in the integration worktree but stays uncommitted and never "
    "reaches the branch; this is distinct from"
)
COLLISION_FORBIDDEN = "`failed_kind: decision`"

CONTROL_CHAR_START = (
    "The batch stop raised by the Control-character check of Step I.2.a in\n"
)

RESUME_ANCHOR = (
    "Step B evaluation when that evaluation reads the `failed` the run wrote."
)
RESUME_CLARIFICATION = (
    "When the develop skill's automatic resume (`scripts/next-action.py`) "
    "admits that `failed` below its cap, the evaluation resumes the phase "
    "and reaches no stop, so no row applies; at the cap, the stop binds as "
    "this rule already states: `implement-second-failure` for the run that "
    "wrote the `failed`, `stop-condition-3` for a later run that reads it."
)
RESUME_NEXT_WORD = "Correspondingly,"

# The cap clause the paragraph keeps, raw (line wraps included). Since
# emit-batch-result-script/task0002 it ends at the sentence's own full stop:
# the pointer to the removed `step_needs_intervention` row is gone.
PARAGRAPH_CAP_CLAUSE_RAW = (
    "or where the automatic-resume attempt\n"
    "count has reached its cap per `scripts/next-action.py`."
)
PARAGRAPH_LAST_SENTENCE = (
    "that write `implement: failed` / `failed_kind: decision`."
)
PARAGRAPH_ANCHORS = (
    "phase-specific stop point takes precedence over the generic",
    "through that phase's own abort route",
    "no route of the current run produced",
    "write a step's status",
    "aborts without writing any status",
    "the failed status write is itself its stop cause",
    "`failed_kind` reads `decision`",
    "`implement-second-failure`",
    "`verify-rework-cap`",
    "`docs-commit-conflict`",
    "exit 4 on its first attempt",
    "single exit-4 retry",
    "row whose commit failure directly caused the stop wins",
    "binds to `docs_commit_conflict_aborted`, not to `implement_task_failed`",
    "neither `implement-second-failure` nor `stop-condition-3` applies",
)

# --- AC-5: tables and discipline ------------------------------------------

EXPECTED_CODE_STATE_PAIRS = [
    ("step_stuck", "stopped"),
    ("step_needs_intervention", "stopped"),
    ("workflow_yaml_unparseable", "stopped"),
    ("git_setup_aborted", "stopped"),
    ("gate_fail_closed", "stopped"),
    ("gate_option_unavailable", "stopped"),
    ("implement_task_failed", "stopped"),
    ("verify_rework_cap_reached", "stopped"),
    ("completion_aborted", "stopped"),
    ("feature_resolution_aborted", "stopped"),
    ("docs_commit_conflict_aborted", "stopped"),
    ("no_work_required", "stopped"),
    # Added by git-binding-change-stop/task0003.
    ("git_binding_changed", "stopped"),
    ("unmapped_stop", "stopped"),
]
EXPECTED_COVERAGE_ROWS = [
    ("stop-condition-2", "step_stuck", "skills/develop/SKILL.md"),
    ("stop-condition-3", "step_needs_intervention", "skills/develop/SKILL.md"),
    ("stop-condition-4", "workflow_yaml_unparseable", "skills/develop/SKILL.md"),
    ("stop-condition-6", "git_setup_aborted", "skills/develop/SKILL.md"),
    ("fail-closed-abort", "gate_fail_closed", "references/question-resolution.md"),
    ("policy-option-unavailable", "gate_option_unavailable", "references/batch-policies.yaml"),
    ("command-refusal", "gate_fail_closed", "references/batch-policies.yaml"),
    ("implement-second-failure", "implement_task_failed", "references/implement-phase.md"),
    ("verify-rework-cap", "verify_rework_cap_reached", "skills/develop/SKILL.md"),
    ("step-c-abort", "completion_aborted", "skills/develop/SKILL.md"),
    ("step-a-abort", "feature_resolution_aborted", "skills/develop/SKILL.md"),
    ("docs-commit-conflict", "docs_commit_conflict_aborted", "references/phase-state.md"),
    ("no-work-required", "no_work_required", "skills/develop/SKILL.md"),
    # Added by git-binding-change-stop/task0003.
    ("git-binding-changed", "git_binding_changed", "references/phases/create-spec-phase.md"),
    ("unmapped-terminating-stop", "unmapped_stop", "references/batch-terminal-line.md"),
]
STEP_NEEDS_INTERVENTION_ROW_START = "| `step_needs_intervention` |"

# Phrases that would only appear if a consumer glossed the two `failed_kind`
# values or restated the missing-value read rule instead of citing the schema.
GLOSS_PHRASES = (
    "infrastructure-caused failure",
    "decision-caused failure",
    "external-cause value",
    "implementation-failure value",
)
MISSING_VALUE_RESTATEMENT_RE = re.compile(
    r"(absent|missing|unset)[^.]{0,80}reads as `decision`"
    r"|reads as `decision`[^.]{0,80}(absent|missing|unset)"
)

# The `implement.failed-task` row at the base revision (one line).
BASE_ROW = (
    "| `implement.failed-task` — Step I.2.c task failure after the "
    "parent-side-adoption protocol is exhausted "
    "(`references/implement-phase.md` Step I.2.c: retry / "
    "route-back-to-planning / abort via AskUserQuestion) | Auto-select "
    "**retry** once per task (kept worktree, I.2.a resume guard). A second "
    "failure on the SAME task → **abort phase**: the `implement` step's "
    "`status` is written to `failed`, and that same write also sets "
    "`failed_kind` — defined in `references/workflow-schema.md` — to "
    "`decision`; exactly that write is committed. Route-back-to-planning is "
    "never taken automatically. A failed task whose `tasks.{T}.notes` begins "
    "with the write-rejection marker (`report-name-write-rejected:`) "
    "consumes no automatic retry: when no retry remains to dispatch and "
    "nothing is in flight, the same abort phase runs, with `failed_kind` "
    "valued `decision`, and the stop report carries the target path, the "
    "rejection text and the resume condition — complete the final-path "
    "correction by re-running develop naming the feature. Every failure "
    "without the marker is handled as above. Full detail: "
    "`references/implement-phase.md` Step I.2.c |"
)

# The "Precedence rule:" paragraph at the base revision, line wraps kept.
BASE_PRECEDENCE_PARAGRAPH = (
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
    "In this collision's case, the terminal status write — the pair\n"
    "`implement: failed` / `failed_kind: decision` — exists in the\n"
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

# The `step_needs_intervention` row of the Stop reason codes table at the base
# revision (one line).
BASE_STEP_NEEDS_INTERVENTION_ROW = (
    "| `step_needs_intervention` | A workflow step reported `needs_update`, "
    "or reported `failed` — for the `implement` step, `failed` counts when "
    "`failed_kind` reads `decision` (including the missing-value case per "
    "`references/workflow-schema.md`), or when the automatic-resume attempt "
    "count has reached its cap per `skills/develop/SKILL.md`; other steps' "
    "`failed` is unchanged | `stopped` |"
)

# develop-next-action-script/task0003 (FR13): the same row as it reads now. It
# differs from BASE_STEP_NEEDS_INTERVENTION_ROW only in the citation of the
# place where the cap is decided.
STEP_NEEDS_INTERVENTION_ROW = (
    "| `step_needs_intervention` | A workflow step reported `needs_update`, "
    "or reported `failed` — for the `implement` step, `failed` counts when "
    "`failed_kind` reads `decision` (including the missing-value case per "
    "`references/workflow-schema.md`), or when the automatic-resume attempt "
    "count has reached its cap per `scripts/next-action.py`; other steps' "
    "`failed` is unchanged | `stopped` |"
)


# --- orphaned-infra-resume/task0005: the classified set is the union --------

# The `implement.failed-task` row at task0005's base revision (the text
# task0004 left), captured verbatim from the file by script, never
# paraphrased. It is used only as a negative sample for the union matcher.
TASK0005_BASE_ROW = (
    '| `implement.failed-task` — Step I.2.c task failure after the '
    'parent-side-adoption protocol is exhausted '
    '(`references/implement-phase.md` Step I.2.c: retry / '
    'route-back-to-planning / abort via AskUserQuestion) | Auto-select '
    '**retry** once per task (kept worktree, I.2.a resume guard). A '
    'second failure on the SAME task → **abort phase**: the `implement` '
    "step's `status` is written to `failed`, and that same write also "
    'sets `failed_kind` — defined in `references/workflow-schema.md` — '
    "following the abort's classification in "
    '`references/implement-phase.md` Step I.2.c: to `decision` unless '
    "every failing task's failure originates from a journal `failed` "
    'event whose reason is `orphaned` or `stale-launched` and none '
    'carries the write-rejection marker below; exactly that write is '
    "committed. The develop skill's automatic resume "
    '(`skills/develop/SKILL.md`) may then resume the run below its cap '
    'instead of stopping. After such a resume, each failed task whose '
    'failure originates from such an event gets its automatic retry '
    'once more (`references/implement-phase.md` Step I.2.c). '
    'Route-back-to-planning is never taken automatically. A failed task '
    'whose `tasks.{T}.notes` begins with the write-rejection marker '
    '(`report-name-write-rejected:`) consumes no automatic retry: when '
    'no retry remains to dispatch and nothing is in flight, the same '
    'abort phase runs, with `failed_kind` valued `decision`, and the '
    'stop report carries the target path, the rejection text and the '
    'resume condition — complete the final-path correction by '
    're-running develop naming the feature. Every failure without the '
    'marker is handled as above. Full detail: '
    '`references/implement-phase.md` Step I.2.c |'
)
ROW_CLAUSE_START = (
    "following the abort's classification in "
    "`references/implement-phase.md` Step I.2.c"
)
ROW_CLAUSE_END = "exactly that write is committed"
ROW_RECONCILED_MEMBER = "reconciled `failed`"
ROW_WORKFLOW_YAML_MEMBER = "workflow.yaml reports as `status: failed`"
ROW_CLAUSE_KEPT_NAMES = ("`orphaned`", "`stale-launched`", "write-rejection marker")
ROW_OLD_SCOPE = "every failing task's failure"
# The words the task0005 edit replaces, and the words that replace them.
ROW_OLD_REGION = (
    "unless every failing task's failure originates from a journal `failed` "
    "event whose reason is `orphaned` or `stale-launched` and none carries "
    "the write-rejection marker below"
)
ROW_NEW_REGION = (
    "unless every task the abort classifies — each task reconciled `failed` "
    "and each task that workflow.yaml reports as `status: failed` — has a "
    "failure that originates from a journal `failed` event whose reason is "
    "`orphaned` or `stale-launched` and none of them carries the "
    "write-rejection marker below"
)


# --- helpers ---------------------------------------------------------------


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


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapses whitespace runs (line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _h2_section(text, heading):
    """From `heading` to the next level-2 heading; "" when absent."""
    start = text.find(heading)
    if start == -1:
        return ""
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def _failed_task_row(text):
    """The Non-packet gates table line whose first cell is the
    `implement.failed-task` cell, found by its anchor and not by index.
    "" unless exactly one line matches, so a caller's assertion fails
    cleanly."""
    rows = [line for line in text.split("\n") if line.startswith(ROW_ANCHOR)]
    return rows[0] if len(rows) == 1 else ""


def _precedence_paragraph(text):
    """The "Precedence rule:" paragraph of Stop point coverage, from its label
    to the next blank line; "" when absent."""
    section = _h2_section(text, COVERAGE_HEADING)
    idx = section.find(PRECEDENCE_LABEL)
    if idx == -1:
        return ""
    end = section.find("\n\n", idx)
    return section[idx:] if end == -1 else section[idx:end]


def _unmapped_stop_bindings(paragraph):
    """Offsets of `unmapped_stop` mentions that are not negated ("not to ")."""
    flat = _norm(paragraph)
    return [
        m.start()
        for m in re.finditer(r"`unmapped_stop`", flat)
        if not flat[: m.start()].endswith("not to ")
    ]


def _probed_outcomes():
    """The script's (state, reason) for each stop point of the live coverage
    table."""
    live = TERMINAL_LINE_PATH.read_text(encoding="utf-8")
    return {row[0]: script_outcome(row[0]) for row in _coverage_rows(live)}


def _code_state_pairs(text, outcomes=None):
    """The distinct codes of the coverage table's Reason code column, in table
    order, each paired with the state the script gives the stop point of its
    row (`outcomes` maps a stop point to the script's (state, reason); the live
    table's probed outcomes when omitted). The state is empty when a row's stop
    point has no outcome, when the script gives it a reason other than the
    row's code, or when the rows of one code disagree."""
    if outcomes is None:
        outcomes = _probed_outcomes()
    states = {}
    for stop_point, code, _source in _coverage_rows(text):
        state, reason = outcomes.get(stop_point, ("", None))
        states.setdefault(code, []).append(state if reason == code else "")
    return [
        (code, found[0] if len(set(found)) == 1 else "")
        for code, found in states.items()
    ]


def _coverage_rows(text):
    section = _h2_section(text, COVERAGE_HEADING)
    rows = []
    for line in section.split("\n"):
        if not line.startswith("| `"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        rows.append(tuple(cells))
    return rows


def _step_needs_intervention_row(text):
    """The Meaning row of the removed reason-code table, found by its
    anchor anywhere in `text`; "" unless exactly one line matches."""
    rows = [
        line
        for line in text.split("\n")
        if line.startswith(STEP_NEEDS_INTERVENTION_ROW_START)
    ]
    return rows[0] if len(rows) == 1 else ""


def _in_order(flat, phrases):
    """Problems for `phrases` that are missing from `flat` or out of order."""
    problems = []
    cursor = -1
    for phrase in phrases:
        at = flat.find(phrase)
        if at == -1:
            problems.append("missing %r" % phrase)
        elif at < cursor:
            problems.append("out of order: %r" % phrase)
        else:
            cursor = at
    return problems


# --- matchers (each returns a list of problems; [] means the text is sound) -


def _row_classification_problems(row):
    """AC-1."""
    flat = _norm(row)
    if not flat:
        return ["no implement.failed-task row"]
    problems = []
    if ROW_CLASSIFICATION not in flat:
        problems.append("the row lacks the classification clause")
    if ROW_UNCONDITIONAL_CLAUSE in flat:
        problems.append("the row still sets the value unconditionally")
    for kept in ("to `decision`", "also sets `failed_kind`", SCHEMA_CITATION):
        if kept not in flat:
            problems.append("the row lost %r" % kept)
    if "`infra`" in flat:
        problems.append("the row names a backticked `infra`")
    return problems


def _row_union_problems(row):
    """task0005: problems with the row's classified set. [] means the
    classification clause (between the Step I.2.c citation and "exactly that
    write is committed") names both members, still names the two reasons and
    the write-rejection marker, and the row no longer says "every failing
    task's failure"."""
    flat = _norm(row)
    if not flat:
        return ["no implement.failed-task row"]
    start = flat.find(ROW_CLAUSE_START)
    end = flat.find(ROW_CLAUSE_END, start) if start != -1 else -1
    if start == -1 or end == -1:
        return ["the row lacks the classification clause anchors"]
    clause = flat[start:end]
    problems = []
    if ROW_RECONCILED_MEMBER not in clause:
        problems.append("the classification clause lacks the reconciled member")
    if ROW_WORKFLOW_YAML_MEMBER not in clause:
        problems.append("the classification clause lacks the workflow.yaml member")
    for name in ROW_CLAUSE_KEPT_NAMES:
        if name not in clause:
            problems.append("the classification clause lost %r" % name)
    if ROW_OLD_SCOPE in flat:
        problems.append("the row still says %r" % ROW_OLD_SCOPE)
    if "`infra`" in flat:
        problems.append("the row names a backticked `infra`")
    return problems


def _row_resume_problems(row):
    """AC-2."""
    if "\n" in row:
        return ["the row spans more than one line"]
    flat = _norm(row)
    if not flat:
        return ["no implement.failed-task row"]
    problems = _in_order(flat, ROW_KEPT_IN_ORDER)
    if not flat.endswith(ROW_KEPT_IN_ORDER[-1]):
        problems.append("the row no longer ends with the Full detail pointer")
    return problems


def _collision_problems(paragraph):
    """AC-3, collision sentence."""
    flat = _norm(paragraph)
    start = flat.find(COLLISION_START)
    end = flat.find(COLLISION_END, start)
    if start == -1 or end == -1:
        return ["the collision sentence is missing"]
    sentence = flat[start : end + len(COLLISION_END)]
    problems = []
    if COLLISION_FORBIDDEN in sentence:
        problems.append("the collision sentence still names %r" % COLLISION_FORBIDDEN)
    if COLLISION_NEW not in sentence:
        problems.append("the collision sentence lacks the classification wording")
    return problems


def _control_char_exception_problems(paragraph, base_paragraph):
    """AC-3, Control-character exception sentences byte-identical to base."""
    base_at = base_paragraph.find(CONTROL_CHAR_START)
    if base_at == -1:
        return ["the base sample lacks the Control-character exception"]
    at = paragraph.find(CONTROL_CHAR_START)
    if at == -1:
        return ["the Control-character exception is missing"]
    if paragraph[at:] != base_paragraph[base_at:]:
        return ["the Control-character exception sentences changed"]
    return []


def _resume_clarification_problems(paragraph):
    """AC-4, paragraph part."""
    flat = _norm(paragraph)
    placed = " ".join((RESUME_ANCHOR, RESUME_CLARIFICATION, RESUME_NEXT_WORD))
    problems = []
    if placed not in flat:
        problems.append(
            "the automatic-resume clarification is not directly after the "
            "next-Step-B-evaluation sentence"
        )
    if PARAGRAPH_CAP_CLAUSE_RAW not in paragraph:
        problems.append("the paragraph's cap clause changed")
    return problems


def _cap_row_problems(text, base_row):
    """AC-4, retargeted by emit-batch-result-script/task0002: the
    `step_needs_intervention` Meaning row left with the reason-code table, so
    a document is sound when it carries no such row. `base_row` is kept in
    the signature for the callers; a row that comes back is reported."""
    row = _step_needs_intervention_row(text)
    if row:
        return ["the step_needs_intervention row is back"]
    return []


def _paragraph_discipline_problems(paragraph):
    """AC-5, paragraph part."""
    if not paragraph:
        return ["no Precedence rule paragraph"]
    problems = []
    if "\n\n" in paragraph:
        problems.append("the paragraph has a blank line inside")
    if not paragraph.rstrip().endswith(PARAGRAPH_LAST_SENTENCE):
        problems.append("the paragraph does not end at the Control-character exception")
    if _unmapped_stop_bindings(paragraph):
        problems.append("the paragraph binds a stop to `unmapped_stop`")
    if "no-work-required" in paragraph:
        problems.append("the paragraph names no-work-required")
    flat = _norm(paragraph)
    for anchor in PARAGRAPH_ANCHORS:
        if anchor not in flat:
            problems.append("the paragraph lost %r" % anchor)
    return problems


def _code_table_problems(text, outcomes=None):
    """AC-5, fourteen codes with their states, in order."""
    pairs = _code_state_pairs(text, outcomes)
    if pairs != EXPECTED_CODE_STATE_PAIRS:
        return ["stop reason codes: %d, expected the pinned %d in order" % (
            len(pairs), len(EXPECTED_CODE_STATE_PAIRS))]
    return []


def _coverage_table_problems(text):
    """AC-5, fifteen coverage rows with the same mapping, in order."""
    rows = _coverage_rows(text)
    if rows != EXPECTED_COVERAGE_ROWS:
        return ["coverage rows: %d, expected the pinned %d in order" % (
            len(rows), len(EXPECTED_COVERAGE_ROWS))]
    return []


def _restatement_problems(text):
    """AC-5, a consumer document names no `infra`, gloss or restatement."""
    problems = []
    if "`infra`" in text:
        problems.append("the document names a backticked `infra`")
    problems += ["the document holds the gloss %r" % g for g in GLOSS_PHRASES if g in text]
    if MISSING_VALUE_RESTATEMENT_RE.search(text):
        problems.append("the document restates the missing-value read rule")
    if SCHEMA_CITATION not in text:
        problems.append("the document no longer cites %s" % SCHEMA_CITATION)
    return problems


def _live_row_problems(row):
    return (
        _row_classification_problems(row)
        + _row_resume_problems(row)
        + _row_union_problems(row)
    )


def _live_paragraph_problems(paragraph, base_paragraph):
    return (
        _collision_problems(paragraph)
        + _control_char_exception_problems(paragraph, base_paragraph)
        + _resume_clarification_problems(paragraph)
        + _paragraph_discipline_problems(paragraph)
    )


class _DocTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch_mode = _read(BATCH_MODE_PATH)
        cls.terminal_line = _read(TERMINAL_LINE_PATH)
        cls.row = _failed_task_row(cls.batch_mode)
        cls.paragraph = _precedence_paragraph(cls.terminal_line)


# --- non-vacuity guards ----------------------------------------------------


class TestSlicesAreNotVacuous(_DocTestCase):
    def test_the_row_is_found_by_its_anchor_as_one_line(self):
        self.assertTrue(self.row)
        self.assertTrue(self.row.startswith(ROW_ANCHOR))
        self.assertNotIn("\n", self.row)
        self.assertTrue(self.row.endswith("|"))

    def test_the_row_sits_in_the_non_packet_gates_table(self):
        self.assertEqual(
            len([l for l in self.batch_mode.split("\n") if l.startswith(ROW_ANCHOR)]), 1
        )

    def test_the_paragraph_is_found_from_its_label(self):
        self.assertTrue(self.paragraph)
        self.assertTrue(self.paragraph.startswith(PRECEDENCE_LABEL))
        self.assertIn("exactly one code applies", _norm(self.paragraph))

    def test_the_base_samples_are_the_pre_change_text(self):
        self.assertTrue(BASE_ROW.startswith(ROW_ANCHOR))
        self.assertIn(ROW_UNCONDITIONAL_CLAUSE, _norm(BASE_ROW))
        self.assertTrue(BASE_PRECEDENCE_PARAGRAPH.startswith(PRECEDENCE_LABEL))
        self.assertIn("`failed_kind: decision`", _norm(BASE_PRECEDENCE_PARAGRAPH))
        self.assertIn(CONTROL_CHAR_START, BASE_PRECEDENCE_PARAGRAPH)
        self.assertTrue(BASE_STEP_NEEDS_INTERVENTION_ROW.startswith(STEP_NEEDS_INTERVENTION_ROW_START))
        self.assertNotIn("\n\n", BASE_PRECEDENCE_PARAGRAPH)

    def test_the_new_wording_constants_are_not_in_the_base_samples(self):
        base_row = _norm(BASE_ROW)
        for phrase in (ROW_CLASSIFICATION, ROW_RESUME, ROW_RETRY_AGAIN):
            self.assertNotIn(phrase, base_row)
        base_paragraph = _norm(BASE_PRECEDENCE_PARAGRAPH)
        self.assertNotIn(COLLISION_NEW, base_paragraph)
        self.assertNotIn(RESUME_CLARIFICATION, base_paragraph)


# --- AC-1 ------------------------------------------------------------------


class TestRowStatesTheClassification(_DocTestCase):
    """AC-1 (FR1, FR6)."""

    def test_the_live_row_states_the_classification(self):
        self.assertEqual(_row_classification_problems(self.row), [])

    def test_negative_the_base_row_is_flagged(self):
        problems = _row_classification_problems(BASE_ROW)
        self.assertIn("the row lacks the classification clause", problems)
        self.assertIn("the row still sets the value unconditionally", problems)

    def test_negative_the_unconditional_clause_back_in_the_row_is_flagged(self):
        forged = _norm(self.row).replace(
            ROW_CLASSIFICATION,
            "also sets `failed_kind` — defined in `references/workflow-schema.md` "
            "— to `decision`; exactly that write is committed.",
        )
        self.assertNotEqual(forged, _norm(self.row))
        problems = _row_classification_problems(forged)
        self.assertIn("the row still sets the value unconditionally", problems)
        self.assertIn("the row lacks the classification clause", problems)

    def test_negative_a_backticked_infra_in_the_row_is_flagged(self):
        forged = self.row.replace("to `decision` unless", "to `infra` or `decision` unless", 1)
        self.assertNotEqual(forged, self.row)
        self.assertIn(
            "the row names a backticked `infra`", _row_classification_problems(forged)
        )

    def test_negative_a_row_without_the_step_citation_is_flagged(self):
        forged = _norm(self.row).replace(
            "following the abort's classification in `references/implement-phase.md` "
            "Step I.2.c:",
            "following the abort's classification:",
        )
        self.assertNotEqual(forged, _norm(self.row))
        self.assertIn(
            "the row lacks the classification clause",
            _row_classification_problems(forged),
        )

    def test_negative_a_row_that_lost_the_decision_value_is_flagged(self):
        forged = _norm(self.row).replace("to `decision` unless", "unless")
        self.assertNotEqual(forged, _norm(self.row))
        self.assertIn(
            "the row lost 'to `decision`'", _row_classification_problems(forged)
        )

    def test_negative_an_empty_row_is_flagged(self):
        self.assertEqual(
            _row_classification_problems(""), ["no implement.failed-task row"]
        )


# --- AC-2 ------------------------------------------------------------------


class TestRowStatesTheResumeAndKeepsItsClauses(_DocTestCase):
    """AC-2 (FR6)."""

    def test_the_live_row_states_the_resume_and_keeps_every_clause(self):
        self.assertEqual(_row_resume_problems(self.row), [])

    def test_the_resume_cites_the_develop_skill_and_the_retry_cites_the_step(self):
        # develop-next-action-script/task0003 (FR13): the resume's place is
        # `scripts/next-action.py`; the row no longer cites SKILL.md.
        flat = _norm(self.row)
        self.assertIn(DECISION_OWNER_CITATION, flat)
        self.assertNotIn(RETIRED_DECISION_OWNER_CITATION, flat)
        self.assertIn(ROW_RETRY_AGAIN, flat)

    def test_negative_a_row_citing_the_retired_place_is_flagged(self):
        forged = _norm(self.row).replace(
            "(`scripts/next-action.py`)", "(`skills/develop/SKILL.md`)", 1
        )
        self.assertNotEqual(forged, _norm(self.row))
        self.assertIn("missing %r" % ROW_RESUME, _row_resume_problems(forged))

    def test_negative_the_base_row_is_flagged(self):
        problems = _row_resume_problems(BASE_ROW)
        self.assertIn("missing %r" % ROW_RESUME, problems)
        self.assertIn("missing %r" % ROW_RETRY_AGAIN, problems)

    def test_negative_a_row_without_the_resume_statement_is_flagged(self):
        forged = _norm(self.row).replace(ROW_RESUME + " ", "")
        self.assertNotEqual(forged, _norm(self.row))
        self.assertIn("missing %r" % ROW_RESUME, _row_resume_problems(forged))

    def test_negative_a_row_without_the_one_more_retry_statement_is_flagged(self):
        forged = _norm(self.row).replace(ROW_RETRY_AGAIN + " ", "")
        self.assertNotEqual(forged, _norm(self.row))
        self.assertIn("missing %r" % ROW_RETRY_AGAIN, _row_resume_problems(forged))

    def test_negative_a_row_that_lost_a_kept_clause_is_flagged(self):
        for kept in ROW_KEPT_IN_ORDER:
            if kept in (ROW_CLASSIFICATION, ROW_RESUME, ROW_RETRY_AGAIN):
                continue
            with self.subTest(kept=kept[:40]):
                forged = _norm(self.row).replace(kept, "", 1)
                self.assertNotEqual(forged, _norm(self.row))
                self.assertNotEqual(_row_resume_problems(forged), [])

    def test_negative_a_row_with_the_statements_out_of_order_is_flagged(self):
        flat = _norm(self.row)
        forged = flat.replace(ROW_RESUME + " " + ROW_RETRY_AGAIN, ROW_RETRY_AGAIN + " " + ROW_RESUME)
        self.assertNotEqual(forged, flat)
        self.assertNotEqual(_row_resume_problems(forged), [])

    def test_negative_a_row_split_over_two_lines_is_flagged(self):
        forged = self.row.replace(" Route-back-to-planning", "\nRoute-back-to-planning", 1)
        self.assertNotEqual(forged, self.row)
        self.assertEqual(
            _row_resume_problems(forged), ["the row spans more than one line"]
        )

    def test_negative_a_row_with_an_added_trailing_clause_is_flagged(self):
        forged = self.row[: -len(" |")] + " Extra clause. |"
        self.assertIn(
            "the row no longer ends with the Full detail pointer",
            _row_resume_problems(forged),
        )


# --- AC-3 ------------------------------------------------------------------


class TestCollisionSentenceNamesTheClassifiedValue(_DocTestCase):
    """AC-3 (FR6)."""

    def test_the_live_collision_sentence_is_sound(self):
        self.assertEqual(_collision_problems(self.paragraph), [])

    def test_the_control_character_exception_is_byte_identical_to_base(self):
        self.assertEqual(
            _control_char_exception_problems(self.paragraph, BASE_PRECEDENCE_PARAGRAPH),
            [],
        )

    def test_the_exception_sentences_still_write_decision(self):
        flat = _norm(self.paragraph)
        self.assertIn(
            "In the current run, that check writes `implement: failed` / "
            "`failed_kind: decision`",
            flat,
        )

    def test_negative_the_base_paragraph_is_flagged(self):
        problems = _collision_problems(BASE_PRECEDENCE_PARAGRAPH)
        self.assertIn(
            "the collision sentence still names '`failed_kind: decision`'", problems
        )
        self.assertIn(
            "the collision sentence lacks the classification wording", problems
        )

    def test_negative_a_reverted_collision_sentence_is_flagged(self):
        base_sentence = BASE_PRECEDENCE_PARAGRAPH[
            BASE_PRECEDENCE_PARAGRAPH.index(COLLISION_START) : BASE_PRECEDENCE_PARAGRAPH.index(
                COLLISION_END
            )
            + len(COLLISION_END)
        ]
        live = self.paragraph
        new_sentence = live[
            live.index(COLLISION_START) : live.index(COLLISION_END) + len(COLLISION_END)
        ]
        forged = live.replace(new_sentence, base_sentence, 1)
        self.assertNotEqual(forged, live)
        self.assertNotEqual(_collision_problems(forged), [])

    def test_negative_a_sentence_without_the_step_citation_is_flagged(self):
        forged = _norm(self.paragraph).replace(
            " (`references/implement-phase.md` Step I.2.c) —", " —", 1
        )
        self.assertNotEqual(forged, _norm(self.paragraph))
        self.assertIn(
            "the collision sentence lacks the classification wording",
            _collision_problems(forged),
        )

    def test_negative_a_changed_exception_sentence_is_flagged(self):
        forged = self.paragraph.replace("this one stop only", "this one stop alone", 1)
        self.assertNotEqual(forged, self.paragraph)
        self.assertEqual(
            _control_char_exception_problems(forged, BASE_PRECEDENCE_PARAGRAPH),
            ["the Control-character exception sentences changed"],
        )

    def test_negative_the_exception_matcher_flags_a_paragraph_without_it(self):
        forged = self.paragraph[: self.paragraph.index(CONTROL_CHAR_START)]
        self.assertEqual(
            _control_char_exception_problems(forged, BASE_PRECEDENCE_PARAGRAPH),
            ["the Control-character exception is missing"],
        )

    def test_negative_a_missing_collision_sentence_is_flagged(self):
        self.assertEqual(
            _collision_problems("Precedence rule: nothing here."),
            ["the collision sentence is missing"],
        )


# --- AC-4 ------------------------------------------------------------------


class TestAutomaticResumeClarification(_DocTestCase):
    """AC-4 (FR4)."""

    def test_the_live_paragraph_states_the_clarification_after_the_anchor(self):
        self.assertEqual(_resume_clarification_problems(self.paragraph), [])

    def test_the_clarification_covers_below_cap_and_at_cap(self):
        flat = _norm(RESUME_CLARIFICATION)
        self.assertIn("below its cap", flat)
        self.assertIn("reaches no stop", flat)
        self.assertIn("at the cap", flat)
        self.assertIn("`implement-second-failure` for the run that wrote", flat)
        self.assertIn("`stop-condition-3` for a later run", flat)

    def test_the_step_needs_intervention_row_is_byte_identical_to_base(self):
        # develop-next-action-script/task0003 (FR13): "base" was the row
        # with only the cap citation moved to `scripts/next-action.py`.
        # emit-batch-result-script/task0002: the row is gone with the
        # reason-code table; the cap clause lives in the paragraph.
        self.assertEqual(
            _cap_row_problems(self.terminal_line, STEP_NEEDS_INTERVENTION_ROW), []
        )

    def test_the_refreshed_row_differs_from_the_base_row_only_in_the_citation(self):
        self.assertNotEqual(STEP_NEEDS_INTERVENTION_ROW, BASE_STEP_NEEDS_INTERVENTION_ROW)
        self.assertEqual(
            STEP_NEEDS_INTERVENTION_ROW,
            BASE_STEP_NEEDS_INTERVENTION_ROW.replace(
                RETIRED_DECISION_OWNER_CITATION, DECISION_OWNER_CITATION
            ),
        )
        self.assertEqual(
            BASE_STEP_NEEDS_INTERVENTION_ROW.count(RETIRED_DECISION_OWNER_CITATION), 1
        )

    def test_negative_the_base_row_is_flagged_against_the_refreshed_row(self):
        forged = self.terminal_line + BASE_STEP_NEEDS_INTERVENTION_ROW + "\n"
        self.assertNotEqual(forged, self.terminal_line)
        self.assertEqual(
            _cap_row_problems(forged, STEP_NEEDS_INTERVENTION_ROW),
            ["the step_needs_intervention row is back"],
        )

    def test_the_paragraph_cites_the_script_for_both_spans_and_not_the_skill(self):
        flat = _norm(self.paragraph)
        self.assertIn(
            "When the develop skill's automatic resume (`scripts/next-action.py`)", flat
        )
        self.assertIn("its cap per `scripts/next-action.py`.", flat)
        self.assertNotIn("(see the `step_needs_intervention` row above)", flat)
        self.assertNotIn(RETIRED_DECISION_OWNER_CITATION, flat)

    def test_the_paragraph_cites_the_missing_value_case_and_the_base_does_not(self):
        self.assertIn(PARAGRAPH_MISSING_VALUE_CITATION, _norm(self.paragraph))
        self.assertNotIn(
            PARAGRAPH_MISSING_VALUE_CITATION, _norm(BASE_PRECEDENCE_PARAGRAPH)
        )
        forged = _norm(self.paragraph).replace(PARAGRAPH_MISSING_VALUE_CITATION, "")
        self.assertNotIn(PARAGRAPH_MISSING_VALUE_CITATION, forged)

    def test_negative_a_paragraph_citing_the_retired_place_is_flagged(self):
        for old, new in (
            ("resume (`scripts/next-action.py`)", "resume (`skills/develop/SKILL.md`)"),
            ("its cap per `scripts/next-action.py`", "its cap per `skills/develop/SKILL.md`"),
        ):
            with self.subTest(span=old):
                forged = self.paragraph.replace(old, new, 1)
                self.assertNotEqual(forged, self.paragraph)
                self.assertIn(
                    RETIRED_DECISION_OWNER_CITATION, _norm(forged)
                )
                self.assertNotEqual(
                    _resume_clarification_problems(forged), []
                )

    def test_negative_the_base_paragraph_is_flagged(self):
        # develop-next-action-script/task0003 (FR13): the base paragraph lacks
        # the clarification AND still cites the retired place in its cap
        # clause, so both problems are reported.
        problems = _resume_clarification_problems(BASE_PRECEDENCE_PARAGRAPH)
        self.assertEqual(len(problems), 2)
        self.assertIn("automatic-resume clarification", problems[0])
        self.assertEqual(problems[1], "the paragraph's cap clause changed")

    def test_negative_a_paragraph_without_the_clarification_is_flagged(self):
        forged = _norm(self.paragraph).replace(RESUME_CLARIFICATION + " ", "")
        self.assertNotEqual(forged, _norm(self.paragraph))
        self.assertNotEqual(_resume_clarification_problems(forged), [])

    def test_negative_a_clarification_in_the_wrong_place_is_flagged(self):
        flat = _norm(self.paragraph)
        moved = flat.replace(RESUME_CLARIFICATION + " ", "")
        forged = moved.replace("exactly one code applies.", "exactly one code applies. " + RESUME_CLARIFICATION, 1)
        self.assertNotEqual(forged, flat)
        self.assertNotEqual(_resume_clarification_problems(forged), [])

    def test_negative_a_changed_paragraph_cap_clause_is_flagged(self):
        forged = self.paragraph.replace("its cap per", "the cap per", 1)
        self.assertNotEqual(forged, self.paragraph)
        self.assertIn(
            "the paragraph's cap clause changed", _resume_clarification_problems(forged)
        )

    def test_negative_a_changed_step_needs_intervention_row_is_flagged(self):
        # A row that comes back with a changed cap clause is flagged too.
        forged = self.terminal_line + STEP_NEEDS_INTERVENTION_ROW.replace(
            "has reached its cap per `scripts/next-action.py`",
            "has reached the cap per `scripts/next-action.py`",
            1,
        ) + "\n"
        self.assertNotEqual(forged, self.terminal_line)
        self.assertEqual(
            _cap_row_problems(forged, STEP_NEEDS_INTERVENTION_ROW),
            ["the step_needs_intervention row is back"],
        )

    def test_negative_a_document_without_the_row_is_flagged(self):
        # Retargeted: a document without the row is the sound shape.
        self.assertEqual(
            _cap_row_problems("## Stop point coverage\n", STEP_NEEDS_INTERVENTION_ROW),
            [],
        )


# --- AC-5 ------------------------------------------------------------------


class TestStopContractStaysClosed(_DocTestCase):
    """AC-5 (NFR1): the tables, the vocabulary discipline and the paragraph's
    form."""

    def test_the_code_table_keeps_its_thirteen_codes_in_order(self):
        # git-binding-change-stop/task0003 adds `git_binding_changed`: the
        # table holds fourteen codes (the method name is kept because other
        # records cite it by ID).
        self.assertEqual(len(EXPECTED_CODE_STATE_PAIRS), 14)
        self.assertEqual(_code_table_problems(self.terminal_line), [])

    def test_the_coverage_table_keeps_its_fourteen_rows_in_order(self):
        # git-binding-change-stop/task0003 adds the `git-binding-changed`
        # row: fifteen rows (the method name is kept because other records
        # cite it by ID).
        self.assertEqual(len(EXPECTED_COVERAGE_ROWS), 15)
        self.assertEqual(_coverage_table_problems(self.terminal_line), [])

    def test_neither_document_restates_the_vocabulary(self):
        self.assertEqual(_restatement_problems(self.batch_mode), [])
        self.assertEqual(_restatement_problems(self.terminal_line), [])

    def test_the_paragraph_keeps_its_form_and_anchors(self):
        self.assertEqual(_paragraph_discipline_problems(self.paragraph), [])

    def test_negative_an_added_code_row_is_flagged(self):
        forged = self.terminal_line.replace(
            "| `unmapped-terminating-stop` |",
            "| `extra-stop` | `extra_code` | `references/x.md` |\n"
            "| `unmapped-terminating-stop` |",
            1,
        )
        self.assertNotEqual(forged, self.terminal_line)
        self.assertEqual(len(_code_state_pairs(forged)), 15)
        self.assertNotEqual(_code_table_problems(forged), [])

    def test_each_code_takes_its_state_from_the_script(self):
        outcomes = _probed_outcomes()
        rows = _coverage_rows(self.terminal_line)
        self.assertEqual(len(rows), 15)
        for stop_point, code, _source in rows:
            with self.subTest(stop_point=stop_point):
                self.assertEqual(outcomes[stop_point], ("stopped", code))

    def test_negative_a_forged_outcome_is_flagged(self):
        probed = _probed_outcomes()
        forged_outcomes = {
            # a state other than `stopped`
            "stop-condition-2": ("phase_done", "step_stuck"),
            # a reason other than the row's code
            "stop-condition-3": ("stopped", "step_stuck"),
            # one of the two rows of a shared code
            "command-refusal": ("completed", "gate_fail_closed"),
        }
        self.assertEqual(_code_table_problems(self.terminal_line, probed), [])
        for stop_point, forged_outcome in forged_outcomes.items():
            with self.subTest(stop_point=stop_point):
                forged = dict(probed)
                forged[stop_point] = forged_outcome
                # Non-vacuity: the forged table differs from the probed one in
                # that stop point only, and still yields fourteen pairs.
                self.assertEqual(
                    [k for k in forged if forged[k] != probed[k]], [stop_point]
                )
                self.assertEqual(len(_code_state_pairs(self.terminal_line, forged)), 14)
                self.assertNotEqual(_code_table_problems(self.terminal_line, forged), [])

    def test_a_row_without_a_probed_outcome_pairs_with_an_empty_state(self):
        probed = _probed_outcomes()
        without = {k: v for k, v in probed.items() if k != "docs-commit-conflict"}
        self.assertEqual(len(without), len(probed) - 1)
        pairs = _code_state_pairs(self.terminal_line, without)
        self.assertEqual(len(pairs), 14)
        self.assertIn(("docs_commit_conflict_aborted", ""), pairs)
        self.assertNotEqual(_code_table_problems(self.terminal_line, without), [])

    def test_negative_a_removed_or_changed_code_is_flagged(self):
        lines = self.terminal_line.split("\n")
        at = next(i for i, l in enumerate(lines) if l.startswith("| `stop-condition-2` |"))
        removed = "\n".join(lines[:at] + lines[at + 1 :])
        self.assertNotEqual(_code_table_problems(removed), [])
        changed = self.terminal_line.replace("| `step_stuck` |", "| `step_stalled` |", 1)
        self.assertNotEqual(changed, self.terminal_line)
        self.assertNotEqual(_code_table_problems(changed), [])

    def test_negative_an_added_coverage_row_is_flagged(self):
        forged = self.terminal_line.replace(
            "| `unmapped-terminating-stop` |",
            "| `plan-path-check` | `step_needs_intervention` | `skills/develop/SKILL.md` |\n"
            "| `unmapped-terminating-stop` |",
            1,
        )
        self.assertNotEqual(forged, self.terminal_line)
        self.assertEqual(len(_coverage_rows(forged)), 16)
        self.assertNotEqual(_coverage_table_problems(forged), [])

    def test_negative_a_changed_coverage_mapping_is_flagged(self):
        forged = self.terminal_line.replace(
            "| `implement-second-failure` | `implement_task_failed` |",
            "| `implement-second-failure` | `step_needs_intervention` |",
            1,
        )
        self.assertNotEqual(forged, self.terminal_line)
        self.assertNotEqual(_coverage_table_problems(forged), [])

    def test_negative_a_backticked_infra_is_flagged_in_either_document(self):
        for name, text in (("batch-mode", self.batch_mode), ("terminal-line", self.terminal_line)):
            with self.subTest(document=name):
                self.assertIn(
                    "the document names a backticked `infra`",
                    _restatement_problems(text + "\nThe value is `infra`.\n"),
                )

    def test_negative_a_gloss_phrase_is_flagged(self):
        for gloss in GLOSS_PHRASES:
            with self.subTest(gloss=gloss):
                self.assertNotEqual(
                    _restatement_problems(self.batch_mode + "\n" + gloss + "\n"), []
                )

    def test_negative_a_missing_value_restatement_is_flagged(self):
        forged = self.terminal_line + "\nA missing value reads as `decision`.\n"
        self.assertIn(
            "the document restates the missing-value read rule",
            _restatement_problems(forged),
        )

    def test_negative_a_document_without_the_schema_citation_is_flagged(self):
        for name, text in (("batch-mode", self.batch_mode), ("terminal-line", self.terminal_line)):
            with self.subTest(document=name):
                forged = text.replace(SCHEMA_CITATION, "references/other.md")
                self.assertNotEqual(forged, text)
                self.assertIn(
                    "the document no longer cites " + SCHEMA_CITATION,
                    _restatement_problems(forged),
                )

    def test_negative_a_blank_line_inside_the_paragraph_is_flagged(self):
        forged = self.paragraph.replace(
            "so exactly one code applies.\n", "so exactly one code applies.\n\n", 1
        )
        self.assertNotEqual(forged, self.paragraph)
        self.assertIn(
            "the paragraph has a blank line inside", _paragraph_discipline_problems(forged)
        )

    def test_negative_a_blank_line_cuts_the_paragraph_short(self):
        forged_doc = self.terminal_line.replace(
            "so exactly one code applies.\n", "so exactly one code applies.\n\n", 1
        )
        self.assertNotEqual(forged_doc, self.terminal_line)
        self.assertIn(
            "the paragraph does not end at the Control-character exception",
            _paragraph_discipline_problems(_precedence_paragraph(forged_doc)),
        )

    def test_negative_an_unmapped_stop_binding_is_flagged(self):
        forged = self.paragraph.replace("and not to `unmapped_stop`", "and to `unmapped_stop`", 1)
        self.assertNotEqual(forged, self.paragraph)
        self.assertIn(
            "the paragraph binds a stop to `unmapped_stop`",
            _paragraph_discipline_problems(forged),
        )
        self.assertEqual(len(_unmapped_stop_bindings("This stop binds to `unmapped_stop`.")), 1)
        self.assertEqual(_unmapped_stop_bindings("and not to `unmapped_stop`."), [])

    def test_negative_naming_no_work_required_is_flagged(self):
        forged = self.paragraph + " See no-work-required."
        self.assertIn(
            "the paragraph names no-work-required",
            _paragraph_discipline_problems(forged),
        )

    def test_negative_a_lost_anchor_is_flagged(self):
        forged = self.paragraph.replace("through that phase's own abort route", "by another route", 1)
        self.assertNotEqual(forged, self.paragraph)
        self.assertIn(
            "the paragraph lost %r" % "through that phase's own abort route",
            _paragraph_discipline_problems(forged),
        )

    def test_negative_an_empty_paragraph_is_flagged(self):
        self.assertEqual(
            _paragraph_discipline_problems(""), ["no Precedence rule paragraph"]
        )

    def test_the_base_samples_pass_the_form_checks_they_must_not_loosen(self):
        # Pure regression guards: the base paragraph and row were already
        # sound on these points, so the matchers accept them. That proves the
        # matchers are not vacuous in the other direction.
        self.assertEqual(_paragraph_discipline_problems(BASE_PRECEDENCE_PARAGRAPH), [])
        self.assertEqual(_restatement_problems(_norm(BASE_ROW)), [])


class TestWholeLiveTextIsSound(_DocTestCase):
    """The live row and paragraph pass every matcher together."""

    def test_the_live_row_passes_every_row_matcher(self):
        self.assertEqual(_live_row_problems(self.row), [])

    def test_the_live_paragraph_passes_every_paragraph_matcher(self):
        self.assertEqual(
            _live_paragraph_problems(self.paragraph, BASE_PRECEDENCE_PARAGRAPH), []
        )

    def test_negative_the_base_row_and_paragraph_fail_the_whole_set(self):
        self.assertNotEqual(_live_row_problems(BASE_ROW), [])
        self.assertNotEqual(
            _live_paragraph_problems(BASE_PRECEDENCE_PARAGRAPH, BASE_PRECEDENCE_PARAGRAPH),
            [],
        )


# --- orphaned-infra-resume/task0005: the classified set is the union --------


class TestRowClassifiedSetIsTheUnion(_DocTestCase):
    """task0005 AC-3, AC-4, AC-5: the row's classification clause names the
    tasks reconciled `failed` and the tasks workflow.yaml reports as
    `status: failed`, and nothing else of the row moved."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.t5_base = _norm(TASK0005_BASE_ROW)

    # AC-3

    def test_task0005_ac3_the_live_row_names_both_members_in_its_clause(self):
        self.assertEqual(_row_union_problems(self.row), [])

    def test_task0005_ac3_both_members_stand_between_the_citation_and_the_commit(
        self,
    ):
        flat = _norm(self.row)
        start = flat.index(ROW_CLAUSE_START)
        end = flat.index(ROW_CLAUSE_END, start)
        clause = flat[start:end]
        self.assertIn(ROW_RECONCILED_MEMBER, clause)
        self.assertIn(ROW_WORKFLOW_YAML_MEMBER, clause)

    def test_task0005_ac3_the_row_no_longer_says_every_failing_task(self):
        self.assertNotIn(ROW_OLD_SCOPE, _norm(self.row))

    def test_task0005_ac3_the_row_keeps_the_reasons_and_the_marker_in_the_clause(
        self,
    ):
        flat = _norm(self.row)
        clause = flat[
            flat.index(ROW_CLAUSE_START) : flat.index(ROW_CLAUSE_END)
        ]
        for name in ROW_CLAUSE_KEPT_NAMES:
            with self.subTest(name=name):
                self.assertIn(name, clause)

    def test_task0005_ac3_the_row_has_no_backticked_infra(self):
        self.assertNotIn("`infra`", self.row)

    # AC-4

    def test_task0005_ac4_outside_the_clause_the_row_is_unchanged(self):
        # develop-next-action-script/task0003 (FR13): besides the clause, the
        # one citation FR13 moved (the resume's place) is put back before the
        # comparison with the task0005 base row.
        live = _norm(self.row)
        reverted = live.replace(ROW_NEW_REGION, ROW_OLD_REGION, 1).replace(
            DECISION_OWNER_CITATION, RETIRED_DECISION_OWNER_CITATION, 1
        )
        self.assertNotEqual(reverted, live)
        self.assertEqual(reverted, self.t5_base)

    def test_task0005_ac4_the_row_stays_one_line_and_keeps_its_anchors(self):
        self.assertNotIn("\n", self.row)
        self.assertEqual(_row_resume_problems(self.row), [])
        self.assertEqual(_restatement_problems(self.batch_mode), [])

    # AC-5: negative proofs against the verbatim base revision and variants

    def test_task0005_ac5_negative_proof_the_base_revision_row_is_flagged(self):
        problems = _row_union_problems(TASK0005_BASE_ROW)
        self.assertIn("the classification clause lacks the reconciled member", problems)
        self.assertIn(
            "the classification clause lacks the workflow.yaml member", problems
        )
        self.assertIn("the row still says %r" % ROW_OLD_SCOPE, problems)

    def test_task0005_ac5_negative_proof_a_row_without_the_workflow_yaml_member_is_flagged(
        self,
    ):
        forged = _norm(self.row).replace(
            " and each task that workflow.yaml reports as `status: failed`", "", 1
        )
        self.assertNotEqual(forged, _norm(self.row))
        problems = _row_union_problems(forged)
        self.assertEqual(
            problems, ["the classification clause lacks the workflow.yaml member"]
        )

    def test_task0005_ac5_negative_proof_a_row_without_the_reconciled_member_is_flagged(
        self,
    ):
        forged = _norm(self.row).replace(
            "each task reconciled `failed` and ", "", 1
        )
        self.assertNotEqual(forged, _norm(self.row))
        problems = _row_union_problems(forged)
        self.assertEqual(
            problems, ["the classification clause lacks the reconciled member"]
        )

    def test_task0005_ac5_negative_proof_a_row_with_the_old_scope_is_flagged(self):
        forged = _norm(self.row).replace(ROW_NEW_REGION, ROW_OLD_REGION, 1)
        self.assertNotEqual(forged, _norm(self.row))
        problems = _row_union_problems(forged)
        self.assertIn("the row still says %r" % ROW_OLD_SCOPE, problems)
        self.assertIn("the classification clause lacks the reconciled member", problems)

    def test_task0005_ac5_negative_proof_a_row_that_lost_a_reason_or_the_marker_is_flagged(
        self,
    ):
        for name in ROW_CLAUSE_KEPT_NAMES:
            with self.subTest(name=name):
                forged = _norm(self.row).replace(name, "x", 1)
                self.assertNotEqual(forged, _norm(self.row))
                self.assertIn(
                    "the classification clause lost %r" % name,
                    _row_union_problems(forged),
                )

    def test_task0005_ac5_negative_proof_a_row_with_a_backticked_infra_is_flagged(
        self,
    ):
        forged = self.row.replace("to `decision` unless", "to `infra` or `decision` unless", 1)
        self.assertNotEqual(forged, self.row)
        self.assertIn(
            "the row names a backticked `infra`", _row_union_problems(forged)
        )

    def test_task0005_ac5_negative_proof_a_row_without_the_clause_anchors_is_flagged(
        self,
    ):
        forged = _norm(self.row).replace(ROW_CLAUSE_END, "that write is committed", 1)
        self.assertNotEqual(forged, _norm(self.row))
        self.assertEqual(
            _row_union_problems(forged),
            ["the row lacks the classification clause anchors"],
        )

    def test_task0005_ac5_negative_proof_an_empty_row_is_flagged(self):
        self.assertEqual(_row_union_problems(""), ["no implement.failed-task row"])

    # AC-5: non-vacuity

    def test_task0005_ac5_non_vacuity_the_base_sample_is_the_old_row(self):
        self.assertTrue(TASK0005_BASE_ROW.startswith(ROW_ANCHOR))
        self.assertTrue(TASK0005_BASE_ROW.endswith("|"))
        self.assertNotIn("\n", TASK0005_BASE_ROW)
        self.assertIn(ROW_OLD_REGION, self.t5_base)
        self.assertNotIn(ROW_RECONCILED_MEMBER, self.t5_base)
        self.assertNotIn(ROW_WORKFLOW_YAML_MEMBER, self.t5_base)

    def test_task0005_ac5_non_vacuity_the_live_clause_slice_is_not_empty(self):
        flat = _norm(self.row)
        start = flat.index(ROW_CLAUSE_START)
        end = flat.index(ROW_CLAUSE_END, start)
        self.assertGreater(end - start, 200)
        self.assertIn(ROW_NEW_REGION, flat)


if __name__ == "__main__":
    unittest.main()
