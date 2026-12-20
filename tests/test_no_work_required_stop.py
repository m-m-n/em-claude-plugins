"""Tests for task0004 (task-tier-reduction): the `no_work_required` stop
reason code -- its row in the closed stop reason-code set, its stop-point
coverage row, and a structured result carrying it.

Covers task0004 Acceptance Criteria
(feature-docs/task-tier-reduction/tasks/task0004.md):

- AC-1: the reason-code table carries exactly one new row for the no-work
  condition, with the stopped state in its applicability column, and every
  pre-existing row keeps its name, meaning and state value unchanged.
- AC-2: every sentence in the contract that states the size of the closed
  set, or the size of the reason value domain including the reserved
  consumer value, is consistent with the new count; no such sentence
  retains the previous number, in either word or digit form.
- AC-3: the stop-point coverage table carries exactly one new row mapping
  the hyphenated stop point to the new code with the develop skill as its
  source, and the precedence paragraph still names the same colliding stop
  points it named before.
- AC-4: a result carrying the stopped state, the new code, the no-step
  sentinel and non-empty resume guidance satisfies every consumer
  constraint and every emitter obligation in the contract; the same result
  with empty resume guidance is rejected (TS-4).
- AC-5: the responsibility-boundary section is byte-identical to its
  pre-change text (TS-14), captured from the base commit before this
  task's edit.
- AC-7 (this module's own half): the code literal `no_work_required`
  appears in neither `references/batch-mode.md` nor
  `skills/develop/SKILL.md`; this module is discovered by
  `python3 -m unittest discover -s tests`, imports only the standard
  library, and pairs each matcher with a negative proof and a non-vacuity
  guard.

emit-batch-result-script/task0002 retargets this module to the shrunken
document: `## Stop reason codes` and `## Consumer constraints` are gone, so
the closed set of reason codes is the Reason code column of the coverage
table (each code once, with the state the script gives the stop point of its
row), the set-size prose lives in no sentence, the uncovered-code computation
reads that column plus the reserved `context_budget_reached`, and the domain
reader takes the `state` domain, and the `none` it adds to the reason domain,
from the script's output for the documented `stop_point` values. Test names
are kept because records cite them.

Per NFR7 (task-tier-reduction), this module imports the Python standard
library only -- unlike the batch-structured-result-output feature's D6,
this feature names no third-party exception, so PyYAML is never imported
here. The consumer-constraint checker below therefore works directly on
source values (never a real parser's round trip): the general escaping/
round-trip fidelity (SC1/SC3) is already proven, as a regression, by
`test_structured_result_conformance.py` and
`test_structured_result_consumer_constraints.py` (task0004's own AC-7
names both for regression confirmation, unedited); this module's job is
narrower -- proving the ONE new code's result satisfies the contract, not
re-proving the general round trip.

Following this repository's cross-module-isolation convention (see e.g.
tests/test_failed_kind_batch_docs.py, tests/test_batch_quiet_output_discipline.py):
no import from another test module; every constant needed here is
re-declared locally.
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
CONTRACT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"
BATCH_MODE_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-mode.md"
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "develop" / "SKILL.md"

NEW_REASON_CODE = "no_work_required"
NEW_STOP_POINT = "no-work-required"
NEW_STOP_POINT_SOURCE = "skills/develop/SKILL.md"
NEW_STEP_SENTINEL = "no-step"

# The eleven pre-existing (code, state) pairs, unchanged by this task,
# in their pre-existing document order.
PRE_EXISTING_REASON_CODE_STATE_PAIRS = (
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
)

EXPECTED_REASON_CODE_STATE_PAIRS = PRE_EXISTING_REASON_CODE_STATE_PAIRS + (
    (NEW_REASON_CODE, "stopped"),
    # Added by git-binding-change-stop/task0003: the stop after a dispatch
    # that changed the content of a git configuration file.
    ("git_binding_changed", "stopped"),
    # Added by stop-reason-coverage/task0001: the catch-all code.
    ("unmapped_stop", "stopped"),
)

PRE_EXISTING_COVERAGE_ROWS = (
    "| `stop-condition-2` | `step_stuck` | `skills/develop/SKILL.md` |",
    "| `stop-condition-3` | `step_needs_intervention` | `skills/develop/SKILL.md` |",
    "| `stop-condition-4` | `workflow_yaml_unparseable` | `skills/develop/SKILL.md` |",
    "| `stop-condition-6` | `git_setup_aborted` | `skills/develop/SKILL.md` |",
    "| `fail-closed-abort` | `gate_fail_closed` | `references/question-resolution.md` |",
    "| `policy-option-unavailable` | `gate_option_unavailable` | `references/batch-policies.yaml` |",
    "| `implement-second-failure` | `implement_task_failed` | `references/implement-phase.md` |",
    "| `verify-rework-cap` | `verify_rework_cap_reached` | `skills/develop/SKILL.md` |",
    "| `step-c-abort` | `completion_aborted` | `skills/develop/SKILL.md` |",
    "| `step-a-abort` | `feature_resolution_aborted` | `skills/develop/SKILL.md` |",
    "| `docs-commit-conflict` | `docs_commit_conflict_aborted` | `references/phase-state.md` |",
)

EXPECTED_NEW_COVERAGE_ROW = (
    f"| `{NEW_STOP_POINT}` | `{NEW_REASON_CODE}` | `{NEW_STOP_POINT_SOURCE}` |"
)

# Added by stop-reason-coverage/task0001: a second coverage row for
# `gate_fail_closed` (the command-approval refusal-pattern hard fail),
# inserted directly after the `policy-option-unavailable` row, plus the
# catch-all's own row, appended last.
COMMAND_REFUSAL_COVERAGE_ROW = (
    "| `command-refusal` | `gate_fail_closed` | `references/batch-policies.yaml` |"
)
# Added by git-binding-change-stop/task0003: the row of the stop after a
# dispatch that changed the content of a git configuration file, directly
# before the catch-all's row.
GIT_BINDING_CHANGED_COVERAGE_ROW = (
    "| `git-binding-changed` | `git_binding_changed` | "
    "`references/phases/create-spec-phase.md` |"
)
UNMAPPED_TERMINATING_STOP_COVERAGE_ROW = (
    "| `unmapped-terminating-stop` | `unmapped_stop` | "
    "`references/batch-terminal-line.md` |"
)

PRECEDENCE_COLLIDING_STOP_POINTS = (
    "`implement-second-failure`",
    "`verify-rework-cap`",
    "`docs-commit-conflict`",
)

# Captured from the base commit (git show HEAD), before this task's edit --
# used only for AC-5's byte-identical check (TS-14).
RESPONSIBILITY_BOUNDARY_PRE_CHANGE_TEXT = (
    "## Responsibility boundary\n"
    "\n"
    "em-workflow declares the stop in its own output only. It performs no\n"
    "status operation against the external task-management service — it does\n"
    "not edit that service's task page body or status property. The relay\n"
    "from this structured result to a human reviewer happens through that\n"
    "external service, in one direction only (outbound). This is also why\n"
    "`detail`, `resume_conditions`, `branch` and `pr_url` carry no confidential\n"
    "information beyond paths: once emitted, the result's content is relayed\n"
    "outside of em-workflow's own process boundary.\n"
)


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


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _table_rows(section_text):
    """Yields each data row of a Markdown table in `section_text` as a list
    of cell strings, skipping the header row and the `---` separator row."""
    raw_rows = []
    for line in section_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(c and set(c) <= {"-", " ", ":"} for c in cells):
            continue  # separator row
        raw_rows.append(cells)
    return raw_rows[1:] if raw_rows else []


def _table_row(text, anchor):
    """Locates a table row by its anchor (leading cell text) rather than by
    row index -- row order is not a contract for a single-row lookup."""
    idx = text.index(anchor)
    end = text.index("\n", idx)
    return text[idx:end]


def _coverage_stop_point_codes(text):
    """(stop point, reason code) of each row of the coverage table, in table
    order."""
    rows = _table_rows(_section(text, "## Stop point coverage", "Precedence rule:"))
    pairs = []
    for row in rows:
        stop_point_match = re.match(r"^`([a-z0-9-]+)`$", row[0])
        code_match = re.match(r"^`([a-z_]+)`$", row[1])
        if stop_point_match and code_match:
            pairs.append((stop_point_match.group(1), code_match.group(1)))
    return pairs


def _probed_outcomes():
    """The script's (state, reason) for each of the stop points the live
    document's `stop_point` list names."""
    _, names = _documented_stop_points(_read(CONTRACT_PATH))
    return {name: script_outcome(name) for name in names}


def _reason_code_state_pairs(text, outcomes=None):
    """The distinct codes of the coverage table's Reason code column, in table
    order, each paired with the state the script gives the stop point of its
    row (`outcomes` maps a stop point to the script's (state, reason); the
    probed outcomes of the live document when omitted). The state is empty
    when a row's stop point has no outcome, when the script gives it a reason
    other than the row's code, or when the rows of one code disagree."""
    if outcomes is None:
        outcomes = _probed_outcomes()
    states = {}
    for stop_point, code in _coverage_stop_point_codes(text):
        state, reason = outcomes.get(stop_point, ("", None))
        states.setdefault(code, []).append(state if reason == code else "")
    return [
        (code, found[0] if len(set(found)) == 1 else "")
        for code, found in states.items()
    ]


def _coverage_data_rows(text):
    section = _section(text, "## Stop point coverage", "Precedence rule:")
    return [
        line.strip()
        for line in section.splitlines()
        if line.strip().startswith("| `")
    ]


def _responsibility_boundary_section(text):
    marker = "\n## Responsibility boundary\n"
    idx = text.rindex(marker)
    return text[idx + 1 :]


# ---------------------------------------------------------------------------
# AC-1: the reason-code table's new row
# ---------------------------------------------------------------------------


class TestReasonCodeTableRow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def test_new_row_present_with_stopped_state(self):
        self.assertIn((NEW_REASON_CODE, "stopped"), _reason_code_state_pairs(self.text))
        self.assertNotIn("Stop reason codes", self.text)

    def test_new_row_meaning_mentions_no_work_remains(self):
        """Retargeted: the Meaning cell is removed with the reason-code
        table; the code is bound by exactly one coverage row, whose stop
        point is the hyphenated `no-work-required`."""
        rows = [
            row for row in _coverage_data_rows(self.text)
            if f"`{NEW_REASON_CODE}`" in row
        ]
        self.assertEqual(rows, [EXPECTED_NEW_COVERAGE_ROW])

    def test_exactly_one_new_row_and_pre_existing_rows_unchanged(self):
        self.assertEqual(
            _reason_code_state_pairs(self.text), list(EXPECTED_REASON_CODE_STATE_PAIRS)
        )

    def test_negative_proof_an_added_extra_row_is_detected(self):
        synthetic = self.text.replace(
            UNMAPPED_TERMINATING_STOP_COVERAGE_ROW + "\n",
            UNMAPPED_TERMINATING_STOP_COVERAGE_ROW
            + "\n| `extra-stop` | `extra_code` | `references/x.md` |\n",
        )
        self.assertNotEqual(synthetic, self.text)
        self.assertNotEqual(
            _reason_code_state_pairs(synthetic), list(EXPECTED_REASON_CODE_STATE_PAIRS)
        )

    def test_negative_proof_the_new_row_removed_is_detected(self):
        # Non-vacuity: the row genuinely sits in the real text.
        self.assertIn(EXPECTED_NEW_COVERAGE_ROW + "\n", self.text)
        synthetic = self.text.replace(EXPECTED_NEW_COVERAGE_ROW + "\n", "")
        self.assertNotEqual(
            _reason_code_state_pairs(synthetic), list(EXPECTED_REASON_CODE_STATE_PAIRS)
        )

    def test_each_row_takes_its_state_and_code_from_the_script(self):
        outcomes = _probed_outcomes()
        rows = _coverage_stop_point_codes(self.text)
        self.assertEqual(len(rows), 15)
        for stop_point, code in rows:
            with self.subTest(stop_point=stop_point):
                self.assertEqual(outcomes[stop_point], ("stopped", code))

    def test_negative_proof_a_forged_outcome_is_detected(self):
        probed = _probed_outcomes()
        forged_outcomes = {
            # a state other than `stopped`
            "no-work-required": ("phase_done", "no_work_required"),
            # a reason other than the row's code
            "stop-condition-3": ("stopped", "step_stuck"),
            # one of the two rows of a shared code
            "command-refusal": ("completed", "gate_fail_closed"),
        }
        for stop_point, forged_outcome in forged_outcomes.items():
            with self.subTest(stop_point=stop_point):
                forged = dict(probed)
                forged[stop_point] = forged_outcome
                # Non-vacuity: the forged table differs from the probed one in
                # that stop point only, and still yields fourteen pairs.
                self.assertEqual(
                    [k for k in forged if forged[k] != probed[k]], [stop_point]
                )
                pairs = _reason_code_state_pairs(self.text, forged)
                self.assertEqual(len(pairs), 14)
                self.assertNotEqual(pairs, list(EXPECTED_REASON_CODE_STATE_PAIRS))

    def test_a_row_without_a_probed_outcome_pairs_with_an_empty_state(self):
        probed = _probed_outcomes()
        without = {k: v for k, v in probed.items() if k != NEW_STOP_POINT}
        self.assertEqual(len(without), len(probed) - 1)
        pairs = _reason_code_state_pairs(self.text, without)
        self.assertEqual(len(pairs), 14)
        self.assertIn((NEW_REASON_CODE, ""), pairs)
        self.assertNotEqual(pairs, list(EXPECTED_REASON_CODE_STATE_PAIRS))

    def test_negative_proof_a_pre_existing_row_changed_is_detected(self):
        original_row = PRE_EXISTING_COVERAGE_ROWS[0]
        self.assertIn(original_row, self.text)
        altered_row = original_row.replace("`step_stuck`", "`unmapped_stop`")
        synthetic = self.text.replace(original_row, altered_row)
        self.assertNotEqual(
            _reason_code_state_pairs(synthetic), list(EXPECTED_REASON_CODE_STATE_PAIRS)
        )


# ---------------------------------------------------------------------------
# AC-2: set-size prose, in both word and digit form
# ---------------------------------------------------------------------------


class TestSetSizeProseConsistent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def test_old_word_form_size_prose_is_gone(self):
        # stop-reason-coverage/task0001 raises the counts one more step:
        # what was the "new" wording (task-tier-reduction/task0004) is now
        # the OLD wording this test rejects.
        self.assertNotIn("twelve stop reason codes", self.text)
        self.assertNotIn("one of thirteen documented values", self.text)
        self.assertNotIn("The thirteen are the twelve", self.text)
        self.assertNotIn("a thirteenth, reserved value", self.text)

    def test_old_digit_form_size_prose_is_gone(self):
        self.assertNotIn("12 stop reason", self.text)
        self.assertNotIn("13 documented values", self.text)

    def test_new_word_form_size_prose_present(self):
        """Retargeted by emit-batch-result-script/task0002: no sentence states
        the set size any more -- the closed set is the coverage table's
        Reason code column (fourteen codes) plus the reserved
        `context_budget_reached`, so the sizes are computed here instead."""
        self.assertNotIn("Closed set of", self.text)
        self.assertNotIn("documented values", self.text)
        self.assertNotIn("reserved value", self.text)
        self.assertEqual(len(_reason_code_state_pairs(self.text)), 14)
        self.assertIn(
            "The Reason code column below, with the reserved "
            "`context_budget_reached`, is the closed set of stop reason codes",
            _normalize(self.text),
        )

    def test_negative_proof_old_prose_would_have_matched_the_absence_checks(self):
        # Non-vacuity for test_old_word_form_size_prose_is_gone: the OLD
        # wording these absence checks reject genuinely contains the
        # flagged substrings.
        old_sample = (
            "Closed set of twelve stop reason codes:\n\n"
            "one of thirteen documented values, or the reserved value "
            "`none`. The thirteen are the twelve stop reason codes listed "
            "below.\n"
            "`context_budget_reached` is a thirteenth, reserved value"
        )
        self.assertIn("twelve stop reason codes", old_sample)
        self.assertIn("one of thirteen documented values", old_sample)
        self.assertIn("The thirteen are the twelve", old_sample)
        self.assertIn("a thirteenth, reserved value", old_sample)


# ---------------------------------------------------------------------------
# AC-3: the stop-point coverage table's new row + the precedence paragraph
# ---------------------------------------------------------------------------


class TestCoverageTableRow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def test_new_coverage_row_present_and_exact(self):
        section = _section(self.text, "## Stop point coverage", "Precedence rule:")
        row = _table_row(section, f"| `{NEW_STOP_POINT}` |")
        self.assertEqual(row, EXPECTED_NEW_COVERAGE_ROW)

    def test_exactly_one_new_coverage_row_and_pre_existing_rows_unchanged(self):
        # stop-reason-coverage/task0001 inserts `command-refusal` directly
        # after `policy-option-unavailable` (index 5 of the pre-existing
        # rows) and appends `unmapped-terminating-stop` as the last row.
        # git-binding-change-stop/task0003 inserts `git-binding-changed`
        # directly before that last row.
        self.assertEqual(
            _coverage_data_rows(self.text),
            list(PRE_EXISTING_COVERAGE_ROWS[:6])
            + [COMMAND_REFUSAL_COVERAGE_ROW]
            + list(PRE_EXISTING_COVERAGE_ROWS[6:])
            + [
                EXPECTED_NEW_COVERAGE_ROW,
                GIT_BINDING_CHANGED_COVERAGE_ROW,
                UNMAPPED_TERMINATING_STOP_COVERAGE_ROW,
            ],
        )

    def test_negative_proof_removed_coverage_row_is_detected(self):
        synthetic = self.text.replace(EXPECTED_NEW_COVERAGE_ROW + "\n", "")
        self.assertNotEqual(
            _coverage_data_rows(synthetic),
            list(PRE_EXISTING_COVERAGE_ROWS) + [EXPECTED_NEW_COVERAGE_ROW],
        )

    def test_negative_proof_changed_mapping_is_detected(self):
        altered_row = f"| `{NEW_STOP_POINT}` | `step_stuck` | `{NEW_STOP_POINT_SOURCE}` |"
        synthetic = self.text.replace(EXPECTED_NEW_COVERAGE_ROW, altered_row)
        self.assertNotEqual(
            _coverage_data_rows(synthetic),
            list(PRE_EXISTING_COVERAGE_ROWS) + [EXPECTED_NEW_COVERAGE_ROW],
        )


class TestPrecedenceParagraphUnchanged(unittest.TestCase):
    """AC-3: the new stop point occurs before any workflow step exists, so
    it collides with none of the generic `stop-condition-N` rows -- the
    precedence paragraph's list of colliding stop points is unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.paragraph = _section(
            cls.text, "Precedence rule:", "\n\n## Result on a non-terminal turn"
        )

    def test_colliding_stop_points_unchanged(self):
        for point in PRECEDENCE_COLLIDING_STOP_POINTS:
            self.assertIn(point, self.paragraph)

    def test_new_stop_point_not_named_as_colliding(self):
        self.assertNotIn(f"`{NEW_STOP_POINT}`", self.paragraph)

    def test_negative_proof_an_added_colliding_point_is_detected(self):
        forged = self.paragraph + f" `{NEW_STOP_POINT}` also collides."
        self.assertIn(f"`{NEW_STOP_POINT}`", forged)
        self.assertNotIn(f"`{NEW_STOP_POINT}`", self.paragraph)


class TestExactlyOneCodeHasNoStopPoint(unittest.TestCase):
    """Test Notes edge case: the contract says exactly one documented
    `reason` code has no stop point. Adding a stop point for the new code
    (unlike `context_budget_reached`, which keeps none) must not change
    that statement's truth -- checked both as a retained sentence and as a
    direct computation over the document's own two tables."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def test_statement_sentence_still_present(self):
        self.assertIn(
            "Exactly one code of the closed reason-code set, "
            "`context_budget_reached`, has no stop point in the table above",
            _normalize(self.text),
        )

    # `context_budget_reached` belongs to the closed reason-code set but
    # deliberately carries no row in the coverage table -- it is
    # consumer-reserved and never emitted by em-workflow, so
    # `_reason_code_state_pairs` (which reads that table's Reason code
    # column) never yields it. It must be added explicitly to reconstruct
    # the full closed set this edge case is about. `declared_extra` lets a
    # negative proof declare a code in the closed set without giving it a
    # row.
    RESERVED_CONSUMER_REASON_VALUE = "context_budget_reached"

    def _uncovered_codes(self, text, declared_extra=()):
        reason_codes = {code for code, _ in _reason_code_state_pairs(text)}
        reason_codes.add(self.RESERVED_CONSUMER_REASON_VALUE)
        reason_codes.update(declared_extra)
        coverage_section = _section(text, "## Stop point coverage", "Precedence rule:")
        covered_codes = set()
        for row in _table_rows(coverage_section):
            match = re.match(r"^`([a-z_]+)`$", row[1])
            if match:
                covered_codes.add(match.group(1))
        return reason_codes - covered_codes

    def test_uncovered_reason_codes_is_exactly_context_budget_reached(self):
        self.assertEqual(self._uncovered_codes(self.text), {"context_budget_reached"})

    def test_negative_proof_missing_new_coverage_row_is_detected(self):
        # The code stays declared in the closed set while its coverage row
        # is gone: it is then uncovered, besides the reserved value.
        synthetic = self.text.replace(EXPECTED_NEW_COVERAGE_ROW + "\n", "")
        self.assertNotEqual(synthetic, self.text)
        self.assertEqual(
            self._uncovered_codes(synthetic, declared_extra={NEW_REASON_CODE}),
            {"context_budget_reached", NEW_REASON_CODE},
        )


# ---------------------------------------------------------------------------
# AC-5: the responsibility-boundary section is byte-identical
# ---------------------------------------------------------------------------


class TestResponsibilityBoundaryByteIdentical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def test_section_byte_identical_to_pre_change_text(self):
        actual = _responsibility_boundary_section(self.text)
        self.assertEqual(actual, RESPONSIBILITY_BOUNDARY_PRE_CHANGE_TEXT)

    def test_negative_proof_a_modified_copy_is_detected(self):
        forged = RESPONSIBILITY_BOUNDARY_PRE_CHANGE_TEXT.replace(
            "declares the stop", "declares the halt"
        )
        self.assertNotEqual(forged, RESPONSIBILITY_BOUNDARY_PRE_CHANGE_TEXT)


# ---------------------------------------------------------------------------
# AC-4 / TS-4: a result carrying the new code
# ---------------------------------------------------------------------------

RESULT_KEYS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

_DIRECT_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\r": "\\r",
    "\n": "\\n",
    "\t": "\\t",
}


def escape_value(source):
    """SC3's escaping rule, applied character by character, left to right --
    a module-local copy (NFR7 forbids importing PyYAML for this feature;
    this module never round-trips through a real parser, it only needs the
    ENCODED BYTE LENGTH for the size-boundary check below)."""
    out = []
    for char in source:
        direct = _DIRECT_ESCAPES.get(char)
        if direct is not None:
            out.append(direct)
        else:
            out.append(char)
    return "".join(out)


def assemble(values):
    lines = [f'{key}: "{escape_value(values[key])}"' for key in RESULT_KEYS]
    return "\n".join(lines) + "\n"


_STEP_IDS_RE = re.compile(r"the seven `workflow\.yaml` step ids \(([^)]*)\)")
_STEP_SENTINEL_RE = re.compile(r"single sentinel `([a-z-]+)`")
_BACKTICK_TOKEN_RE = re.compile(r"`([a-zA-Z0-9_-]+)`")


def _normalize(text):
    return re.sub(r"\s+", " ", text)


def _ssot_domains(text):
    """Reads the closed `state`/`step`/`reason` domains directly from the
    contract document -- never declared as fixed literals here, so a
    forgotten addition to the SSOT is caught the same way it would be by a
    consumer reading the live document."""
    field_values = _normalize(
        _section(text, "## Field values", "\n## Stop point coverage")
    )
    step_ids_match = _STEP_IDS_RE.search(field_values)
    step_sentinel_match = _STEP_SENTINEL_RE.search(field_values)
    step_domain = None
    if step_ids_match is not None and step_sentinel_match is not None:
        step_domain = _BACKTICK_TOKEN_RE.findall(step_ids_match.group(1)) + [
            step_sentinel_match.group(1)
        ]
    # The script derives `state` and `reason` from `stop_point`, so the `state`
    # domain, and the reasons that are not coverage codes (`none`), are the
    # script's output for the documented `stop_point` values.
    outcomes = _probed_outcomes()
    reason_domain = {code for code, _ in _reason_code_state_pairs(text)} | {
        reason for state, reason in outcomes.values() if state != "stopped"
    }
    state_domain = sorted({state for state, _ in outcomes.values()})
    return {
        "state_domain": state_domain or None,
        "step_domain": step_domain,
        "reason_domain": reason_domain,
    }


_TERMINAL_CONTROL_CHARS = ("\r", "\n")


def _is_terminal_control_code_point(code_point):
    return (0x00 <= code_point <= 0x1F) or (0x7F <= code_point <= 0x9F)


def _carries_line_terminator_or_terminal_control(value):
    if any(term in value for term in _TERMINAL_CONTROL_CHARS):
        return True
    return any(_is_terminal_control_code_point(ord(ch)) for ch in value)


MAX_DOCUMENT_BYTES = 64 * 1024


def rejection_reasons(values, ssot_text):
    """The checks `scripts/emit-batch-result.py` runs on its input (the old
    `## Consumer constraints` list, kept here as a module-local model) plus
    the `resume_conditions` field-value invariant (`## Field values`) and
    the domain-membership emitter obligation, evaluated directly on the
    SOURCE values (this module never runs a real parser -- see module
    docstring). Returns the set of violated-constraint names; an empty set
    means the result is accepted."""
    reasons = set()
    if values["state"] == "stopped" and values["reason"] == "none":
        reasons.add("stopped_with_none_reason")
    if values["state"] == "phase_done":
        if values["reason"] != "none":
            reasons.add("phase_done_without_none_reason")
        if values["resume_conditions"] != "":
            reasons.add("phase_done_with_nonempty_resume_conditions")
    if values["state"] == "stopped" and values["resume_conditions"].strip() == "":
        reasons.add("resume_conditions_empty_while_stopped")
    for key in ("branch", "pr_url"):
        if _carries_line_terminator_or_terminal_control(values[key]):
            reasons.add(f"{key}_carries_line_terminator_or_terminal_control")
    doc_text = assemble(values)
    if len(doc_text.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        reasons.add("document_exceeds_64kib")
    domains = _ssot_domains(ssot_text)
    if domains["state_domain"] is not None and values["state"] not in domains["state_domain"]:
        reasons.add("state_outside_domain")
    if domains["step_domain"] is not None and values["step"] not in domains["step_domain"]:
        reasons.add("step_outside_domain")
    if values["reason"] not in domains["reason_domain"]:
        reasons.add("reason_outside_domain")
    return reasons


def _no_work_required_values(resume_conditions):
    return {
        "state": "stopped",
        "step": NEW_STEP_SENTINEL,
        "reason": NEW_REASON_CODE,
        "detail": "The pre-run estimate reported that no work remains.",
        "feature": "sample-feature",
        "branch": "",
        "pr_url": "",
        "resume_conditions": resume_conditions,
    }


class TestNoWorkRequiredResultSatisfiesTheContract(unittest.TestCase):
    """AC-4 / TS-4: `state: stopped` / `reason: no_work_required` /
    `step: no-step` with non-empty `resume_conditions` satisfies every
    consumer constraint and every emitter obligation; the same result with
    empty `resume_conditions` is rejected."""

    @classmethod
    def setUpClass(cls):
        cls.ssot_text = _read(CONTRACT_PATH)

    def test_new_code_is_a_member_of_the_ssot_reason_domain(self):
        # Non-vacuity: proves the acceptance case below actually exercises
        # the new code's presence in the SSOT, not an accidental pass.
        domains = _ssot_domains(self.ssot_text)
        self.assertIn(NEW_REASON_CODE, domains["reason_domain"])

    def test_result_with_non_empty_resume_conditions_is_accepted(self):
        values = _no_work_required_values(
            "No action is needed; the estimate found no remaining work."
        )
        self.assertEqual(rejection_reasons(values, self.ssot_text), set())

    def test_result_with_empty_resume_conditions_is_rejected(self):
        values = _no_work_required_values("")
        self.assertIn(
            "resume_conditions_empty_while_stopped",
            rejection_reasons(values, self.ssot_text),
        )

    def test_result_with_whitespace_only_resume_conditions_is_rejected(self):
        values = _no_work_required_values("   ")
        self.assertIn(
            "resume_conditions_empty_while_stopped",
            rejection_reasons(values, self.ssot_text),
        )

    def test_negative_proof_an_out_of_domain_reason_is_rejected(self):
        values = _no_work_required_values("Some guidance.")
        values["reason"] = "made_up_reason_not_in_domain"
        self.assertIn("reason_outside_domain", rejection_reasons(values, self.ssot_text))

    def test_the_domains_come_from_the_script(self):
        domains = _ssot_domains(self.ssot_text)
        self.assertEqual(domains["state_domain"], ["completed", "phase_done", "stopped"])
        self.assertIn("none", domains["reason_domain"])
        self.assertEqual(len(domains["reason_domain"]), 15)

    def test_negative_proof_an_out_of_domain_state_is_rejected(self):
        accepted = _no_work_required_values("Some guidance.")
        # Non-vacuity: the baseline is accepted and the forged values differ
        # from it in `state` only.
        self.assertEqual(rejection_reasons(accepted, self.ssot_text), set())
        forged = dict(accepted)
        forged["state"] = "paused"
        self.assertEqual(
            [k for k in forged if forged[k] != accepted[k]], ["state"]
        )
        self.assertIn("state_outside_domain", rejection_reasons(forged, self.ssot_text))

    def test_negative_proof_the_no_step_sentinel_is_required_to_be_in_domain(self):
        # Non-vacuity: `no-step` genuinely belongs to the SSOT's step
        # domain, so the accepted case above is not passing by omission.
        domains = _ssot_domains(self.ssot_text)
        self.assertIn(NEW_STEP_SENTINEL, domains["step_domain"])


# ---------------------------------------------------------------------------
# AC-7: single-source discipline over the two pointer documents
# ---------------------------------------------------------------------------


class TestSingleSourceDiscipline(unittest.TestCase):
    def test_code_literal_absent_from_batch_mode_doc(self):
        self.assertNotIn(NEW_REASON_CODE, _read(BATCH_MODE_PATH))

    def test_code_literal_absent_from_develop_skill(self):
        self.assertNotIn(NEW_REASON_CODE, _read(SKILL_PATH))

    def test_negative_proof_the_literal_would_be_detected_if_present(self):
        forged = "The stop reason is `no_work_required` in this document."
        self.assertIn(NEW_REASON_CODE, forged)


# ---------------------------------------------------------------------------
# AC-7: this module imports only the standard library
# ---------------------------------------------------------------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        import ast
        import sys

        source = _read(Path(__file__).resolve())
        tree = ast.parse(source)
        stdlib = sys.stdlib_module_names
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in stdlib)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
