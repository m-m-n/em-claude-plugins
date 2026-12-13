"""Tests for task0003 (workflow-transition-script): the named sites of
`em-workflow/references/implement-phase.md` invoke `workflow-transition.py`
instead of spelling out the capture, refresh, write and commit by hand.

Covers task0003 Acceptance Criteria
(feature-docs/workflow-transition-script/tasks/task0003.md):

- AC-1 (TS-21): each named site instructs the `python3 {transition_script}`
  invocation of its op with the op arguments of IMPLEMENTATION.md C1, and
  keeps no tip-capture command substitution, no `reset --hard` and no direct
  `commit-docs.sh` invocation.
- AC-2 (TS-21, NFR1): the "Idiom split is transitional" paragraph is gone,
  no text orders a refresh before a capture (the batch-abort paragraph
  included), and the stated meaning of the replaced procedures is kept.
- AC-3 (TS-21, FR5, FR6): the Branch & Worktree Model names the script as
  the performer of the bounded exit-4 recovery, route-back passes
  `--on-exit4 stop` with the unreachability proof kept, the abort exception
  describes the uncommitted leftover after `second_exit4`, and every site
  maps a non-null `stop_reason` to its stop-and-report terminal.
- AC-4 (TS-21, TM-8, NFR3): the wake and route-back sites direct the
  orchestrator to write the input document with the Write tool outside the
  integration worktree and to pass only its path; no invocation line carries
  report-derived text.
- AC-5 (TS-24, NFR4): every invocation line of the document uses the
  `python3 {transition_script}` form and, expanded with shell-escaped sample
  values, gets neither `ask` nor `deny` from `destructive-guard.py` and
  `interpreter-mismatch-guard.py`, with `CLAUDE_BATCH` removed and set.
- AC-7 (TS-28, FR6, NFR1): the abort terminal-commit exception bullet states
  the actual stop behavior and none of the removed statements.

Rework round 1 (task0008, TS-38; IMPLEMENTATION.md C1, C2, C3, C5, C8, D3, D4):

- AC-1: Step I.2.b step 3 names `liveness_resolved` among the five entry keys
  with its true / false / null rule, and the Resume paragraph states that a
  report-less task is written `merged` only when `merge_verified` and
  `liveness_resolved` are both true.
- AC-2: the launch site passes `--retried` and `--retry-round` on its call
  line; I.2.c defines the literal `retry-consumed: round R`, its reading rule
  (marker first) and says the orchestrator writes no `notes` for it.
- AC-3: Step I.3 maps `complete_not_admissible` to a stop and report, and
  every `stop_reason` token the `complete` call can return.
- AC-4: the abort terminal-commit exception bullet keeps its name and states
  that the op removes the audit file a stopped wake created while it is
  unchanged, and that Step A's refresh discards the tracked leftover.
- AC-5: the wake-phase refresh is a `python3 {refresh_script} --feature
  {feature} --project-root {project_root}` invocation; no `git -C
  {integration_worktree} reset --hard` line and no sentence forbidding the
  `refs/heads/` name remain; the invocation passes both guards.

This module reads `em-workflow/references/implement-phase.md` and runs the
repository copies of the two guards as child processes. It does not import
from, and is not imported by, any other test module, and it writes no files.

Content assertions compare against a whitespace-normalized copy of the
relevant section (line-wrap choices never make a prose assertion brittle);
invocation-line assertions compare the raw fenced-block line or the
whitespace-normalized inline code span, never both in one assertion.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
DESTRUCTIVE_GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"
INTERPRETER_GUARD_PATH = PLUGIN_ROOT / "hooks" / "interpreter-mismatch-guard.py"
GUARD_PATHS = {
    "destructive-guard.py": DESTRUCTIVE_GUARD_PATH,
    "interpreter-mismatch-guard.py": INTERPRETER_GUARD_PATH,
}


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse every whitespace run (line-wrap newlines included) to one
    space, so a prose assertion never depends on where a line wraps."""
    return re.sub(r"\s+", " ", text)


def _slice(text, start_anchor, end_anchor):
    start = text.index(start_anchor)
    end = text.index(end_anchor, start)
    return text[start:end]


# --- Section slicers (anchors present before and after the edit) -----------

BWM_HEADING = "## Branch & Worktree Model (READ FIRST)"
STEP_I0_HEADING = "## Step I.0: Preconditions"
STEP_I1_HEADING = (
    "## Step I.1: Confirm the integration worktree, record the implement baseline"
)
STEP_I2_HEADING = "## Step I.2: Task loop"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
STEP_I3_HEADING = "## Step I.3: Phase completion"
FAILURE_CONTAINMENT_HEADING = "## Failure containment"
EXIT4_BULLET = "- **exit-4 recovery**"
ABORT_EXCEPTION_BULLET = "- **abort terminal-commit exception**"
ARTIFACT_BULLET = "- Every workflow artifact —"
REJECTED_MARKER = "When `routeback.admissible` is false, this automatic"
ABORT_PHASE_MARKER = "- **abort phase**"
SKIP_OPTION_MARKER = "There is NO skip option"
BATCH_MODE_MARKER = "Batch mode (`references/batch-mode.md`'s Non-packet gates table"
SAME_CAUSE_MARKER = "**Same-cause write rejection**"
CONTROL_CHAR_MARKER = "**Control-character check**"
PLAN_PATH_MARKER = "**Plan-path check**"
BEFORE_LAUNCHING_MARKER = "Before launching, verify every `project_commands` string"
LAUNCH_STATE_MARKER = "**Journal re-read and write set**"
END_THE_TURN_MARKER = "**End the turn**"


def _bwm(text):
    return _slice(text, BWM_HEADING, STEP_I0_HEADING)


def _exit4_bullet(text):
    return _slice(_bwm(text), EXIT4_BULLET, ABORT_EXCEPTION_BULLET)


def _abort_exception_bullet(text):
    return _slice(_bwm(text), ABORT_EXCEPTION_BULLET, ARTIFACT_BULLET)


def _step_i1(text):
    return _slice(text, STEP_I1_HEADING, STEP_I2_HEADING)


def _launch_state(text):
    return _slice(text, LAUNCH_STATE_MARKER, END_THE_TURN_MARKER)


def _control_char(text):
    return _slice(text, CONTROL_CHAR_MARKER, PLAN_PATH_MARKER)


def _plan_path(text):
    return _slice(text, PLAN_PATH_MARKER, BEFORE_LAUNCHING_MARKER)


def _wake(text):
    return _slice(text, I2B_HEADING, I2C_HEADING)


def _wake_step(text, number):
    wake = _wake(text)
    start = re.search(rf"^{number}\. ", wake, re.MULTILINE)
    end = re.search(rf"^{number + 1}\. ", wake, re.MULTILINE)
    if start is None or end is None:
        raise AssertionError(f"wake step {number} not found")
    return wake[start.start() : end.start()]


def _routeback(text):
    return _slice(text, I2C_HEADING, REJECTED_MARKER)


def _rejected(text):
    return _slice(text, REJECTED_MARKER, ABORT_PHASE_MARKER)


def _abort_phase(text):
    return _slice(text, ABORT_PHASE_MARKER, SKIP_OPTION_MARKER)


def _batch_abort(text):
    return _slice(text, BATCH_MODE_MARKER, SAME_CAUSE_MARKER)


def _step_i3(text):
    return _slice(text, STEP_I3_HEADING, FAILURE_CONTAINMENT_HEADING)


# --- Fenced blocks, code spans, invocation lines ------------------------------

_FENCE_RE = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)
_CODE_SPAN_RE = re.compile(r"`([^`]+)`", re.DOTALL)

INVOCATION_PREFIX = "python3 {transition_script} "


def _fenced_lines(region):
    """Every non-blank fenced-block line of REGION, layout indentation
    removed and the rest of the line kept as written."""
    return [
        line.strip()
        for m in _FENCE_RE.finditer(region)
        for line in m.group(1).split("\n")
        if line.strip()
    ]


def _inline_code_spans(region):
    """Inline code spans outside fenced blocks, whitespace-normalized."""
    masked = _FENCE_RE.sub(lambda m: " " * len(m.group(0)), region)
    return [_normalize_ws(m.group(1)).strip() for m in _CODE_SPAN_RE.finditer(masked)]


def _invocations(region):
    """Fenced-block lines and inline code spans of REGION that start with the
    `python3 {transition_script}` form."""
    items = [line for line in _fenced_lines(region) if line.startswith(INVOCATION_PREFIX)]
    items += [s for s in _inline_code_spans(region) if s.startswith(INVOCATION_PREFIX)]
    return items


def _invocation_for_op(region, op):
    """The invocations of REGION whose `--op` is OP."""
    return [i for i in _invocations(region) if f" --op {op} " in i + " "]


def _command_shaped_items(region):
    """Fenced-block lines and inline code spans of REGION, as written."""
    return _fenced_lines(region) + _inline_code_spans(region)


# --- The sites ------------------------------------------------------------------

COMMON_ARGS = " --feature {feature} --project-root {project_root}"


def _call(op, extra=""):
    return f"python3 {{transition_script}} --op {op}{COMMON_ARGS}{extra}"


LAUNCH_EXTRA = (
    " --tasks {tasks} --selection-extent {selection_extent}"
    " --set-aside-failed {set_aside_failed}"
)

# (label, slicer, op, the exact call line the site shows or None when the
# site only has to hold the op's call line among its invocations)
SITES = (
    ("Step I.1 start", _step_i1, "start", _call("start")),
    ("I.2.a launch-state", _launch_state, "launch", _call("launch", LAUNCH_EXTRA)),
    (
        "I.2.b step 2 wake",
        lambda t: _wake_step(t, 2),
        "wake",
        _call("wake", " --input {input_file}"),
    ),
    (
        "I.2.c route-back",
        _routeback,
        "routeback",
        _call("routeback", " --input {input_file} --on-exit4 stop"),
    ),
    ("I.2.c rejected path", _rejected, "gate-rejected", _call("gate-rejected")),
    ("I.2.c abort phase", _abort_phase, "abort", _call("abort")),
    ("I.2.c batch abort", _batch_abort, "abort", _call("abort")),
    (
        "I.2.a control-character terminal",
        _control_char,
        "abort",
        _call("abort", " --failed-kind decision"),
    ),
    (
        "I.2.a plan-path terminal",
        _plan_path,
        "abort",
        _call("abort", " --failed-kind decision"),
    ),
    ("Step I.3 complete", _step_i3, "complete", _call("complete")),
)

TIP_CAPTURE_RE = re.compile(
    r"=\$\(git[^)]*rev-parse|_TIP\b|\bBASE_COMMIT\b|rev-parse HEAD"
)


def _first_word(item):
    words = item.split()
    return words[0] if words else ""


class TestAC1SitesInvokeTheScript(unittest.TestCase):
    """AC-1 (TS-21): every named site instructs its op's invocation."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_every_site_shows_its_op_invocation_with_the_c1_arguments(self):
        for label, slicer, op, call in SITES:
            with self.subTest(site=label):
                invocations = _invocations(slicer(self.text))
                self.assertIn(call, invocations)

    def test_every_site_instructs_exactly_one_op(self):
        for label, slicer, op, _call_line in SITES:
            with self.subTest(site=label):
                ops = {
                    m.group(1)
                    for i in _invocations(slicer(self.text))
                    for m in [re.search(r" --op (\S+)", i)]
                    if m
                }
                self.assertEqual(ops, {op})

    def test_no_site_keeps_a_tip_capture_substitution(self):
        for label, slicer, _op, _call_line in SITES:
            with self.subTest(site=label):
                region = _normalize_ws(slicer(self.text))
                self.assertIsNone(TIP_CAPTURE_RE.search(region), region[:200])

    def test_no_site_keeps_a_reset_hard_command(self):
        for label, slicer, _op, _call_line in SITES:
            with self.subTest(site=label):
                self.assertNotIn("reset --hard", _normalize_ws(slicer(self.text)))

    def test_no_site_keeps_a_direct_commit_docs_invocation(self):
        for label, slicer, _op, _call_line in SITES:
            with self.subTest(site=label):
                for item in _command_shaped_items(slicer(self.text)):
                    if len(item.split()) > 1:
                        self.assertNotEqual(_first_word(item), "commit-docs.sh", item)
                self.assertIsNone(
                    re.search(r"commit-docs\.sh [\"${]", _normalize_ws(slicer(self.text)))
                )

    def test_abort_phase_option_passes_no_failed_kind(self):
        # The abort phase takes `failed_kind` from the policy, not from an
        # argument; only the two decision terminals pass it.
        for label, slicer in (
            ("abort phase", _abort_phase),
            ("batch abort", _batch_abort),
        ):
            with self.subTest(site=label):
                items = _invocation_for_op(slicer(self.text), "abort")
                self.assertTrue(items)
                for item in items:
                    self.assertNotIn("--failed-kind", item)

    def test_decision_terminals_pass_failed_kind_decision(self):
        for label, slicer in (
            ("control-character", _control_char),
            ("plan-path", _plan_path),
        ):
            with self.subTest(site=label):
                items = _invocation_for_op(slicer(self.text), "abort")
                self.assertTrue(items)
                for item in items:
                    self.assertTrue(item.endswith(" --failed-kind decision"), item)

    def test_launch_op_passes_all_three_arguments_and_route_back_stops_on_exit4(self):
        launch = _invocation_for_op(_launch_state(self.text), "launch")
        self.assertTrue(launch)
        for item in launch:
            for argument in ("--tasks", "--selection-extent", "--set-aside-failed"):
                self.assertIn(f" {argument} ", item + " ")
        routeback = _invocation_for_op(_routeback(self.text), "routeback")
        self.assertTrue(routeback)
        for item in routeback:
            self.assertIn(" --on-exit4 stop", item)

    def test_only_the_route_back_invocation_passes_on_exit4(self):
        for item in _invocations(self.text):
            if " --on-exit4" in item:
                self.assertIn(" --op routeback ", item)
                self.assertTrue(item.endswith(" --on-exit4 stop"), item)

    def test_no_site_slicer_picks_up_a_neighbouring_sites_invocation(self):
        # Each op's call line is shown in the one site that owns it (the
        # `abort` op is shared by four sites and is excluded here).
        for op in ("start", "launch", "wake", "routeback", "gate-rejected", "complete"):
            owners = [
                label
                for label, slicer, site_op, _c in SITES
                if _invocation_for_op(slicer(self.text), op)
            ]
            with self.subTest(op=op):
                self.assertEqual(len(owners), 1, owners)


class TestAC2OldIdiomIsGoneAndMeaningStays(unittest.TestCase):
    """AC-2 (TS-21, NFR1)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.norm = _normalize_ws(cls.text)

    def test_idiom_split_paragraph_is_absent(self):
        self.assertNotIn("Idiom split is transitional", self.norm)
        self.assertNotIn("the two shapes coexist by design", self.norm)

    def test_no_phrase_orders_a_refresh_before_a_capture(self):
        patterns = (
            r"[Rr]efresh(?:es)? the integration worktree FIRST",
            r"refresh(?:es)? the integration worktree, (?:and )?capture",
            r"refresh(?:es)? first and capture",
            r"refresh(?:es)? the integration worktree first",
            r"capture(?:s)? with `rev-parse HEAD`",
            r"rev-parse HEAD",
        )
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.norm))

    def test_no_text_orders_a_refresh_then_a_capture(self):
        # Each pattern is one way to write "refresh, then capture": an
        # explicit "then", a comma-joined list, or "capture after refresh".
        patterns = (
            r"\brefresh\w*\b[^.;:]{0,100}\bthen\b[^.;:]{0,40}\bcapture",
            r"\brefresh\w*\b[^.;:]{0,60}, (?:and )?(?:re-)?capture",
            r"\bcapture\w* (?:is made |is taken |happens )?after(?:wards)? (?:the )?refresh",
        )
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.norm, re.IGNORECASE))

    def test_batch_abort_paragraph_has_no_refresh_before_capture_wording(self):
        region = _normalize_ws(_batch_abort(self.text))
        self.assertNotIn("refresh the integration worktree, capture the tip", region)
        self.assertIn("`abort` op", region)

    def test_step_i1_keeps_the_base_commit_first_entry_rule(self):
        region = _normalize_ws(_step_i1(self.text))
        for phrase in (
            "`base_commit` は初回のみ記録する",
            "only when `workflow[implement].base_commit` is absent/unset",
            "preserved unchanged",
            "`references/rework-task-synthesis.md` Section 10 point 3",
            "IMPLEMENTATION.md C1, C5",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)

    def test_step_i1_keeps_the_failed_kind_clear(self):
        region = _normalize_ws(_step_i1(self.text))
        for phrase in (
            "prior status `failed`",
            "`failed_kind`",
            "`references/workflow-schema.md`",
            "back to null",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)

    def test_launch_state_keeps_the_three_part_write_set_and_empty_set_rule(self):
        region = _normalize_ws(_launch_state(self.text))
        for phrase in (
            "**in_progress part**",
            "**failed part**",
            "**set-aside-failed part**",
            "**Empty write set**",
            "only when all three parts are empty",
            "Capture precedes refresh, and refresh always targets the branch NAME",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)

    def test_launch_state_exit4_paragraph_keeps_its_stop_report_content(self):
        region = _normalize_ws(_launch_state(self.text))
        for phrase in (
            "**exit 4**",
            "(Step I.2.a's launch-state commit)",
            "the tasks in the write set",
            "nothing is deleted or rolled back",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)

    def test_wake_keeps_the_one_commit_rule_and_the_input_building_rules(self):
        step3 = _normalize_ws(_wake_step(self.text, 3))
        for phrase in (
            "**Deviation auto-addition rule**",
            "**Write-rejection marker**",
            "**Honoring `write_rejection`**",
            "never a second write, never a second commit",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, step3 + _normalize_ws(_wake(self.text)))

    def test_route_back_keeps_the_unquoted_decimal_and_schema_citations(self):
        region = _normalize_ws(_routeback(self.text))
        for phrase in (
            "an unquoted decimal integer",
            "`references/workflow-schema.md`",
            "BEFORE any cleanup",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)

    def test_terminal_writes_are_the_only_side_effect(self):
        for label, slicer in (
            ("rejected path", _rejected),
            ("abort phase", _abort_phase),
            ("batch abort", _batch_abort),
        ):
            with self.subTest(site=label):
                self.assertIn("ONLY side effect", _normalize_ws(slicer(self.text)))

    def test_step_i3_states_the_completed_at_commit_rule_as_a_property_of_the_op(self):
        region = _normalize_ws(_step_i3(self.text))
        for phrase in (
            "`completed_at_commit`",
            "rule R2",
            "the same commit",
            "on every attempt",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, region)


class TestAC3BranchAndWorktreeModelAndStops(unittest.TestCase):
    """AC-3 (TS-21, FR5, FR6)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.bwm = _normalize_ws(_bwm(cls.text))
        cls.exit4 = _normalize_ws(_exit4_bullet(cls.text))

    def test_model_names_the_script_as_the_performer_of_the_recovery(self):
        self.assertIn("`workflow-transition.py`", self.bwm)
        self.assertIn("performed by the transition script", self.exit4)
        self.assertIn("`second_exit4`", self.exit4)
        self.assertIn("RE-CAPTURE the tip from the branch ref", self.exit4)

    def test_model_states_the_invocation_resolution_and_escaping(self):
        for phrase in (
            "resolved per Step I.0 step 4",
            "escaped for the shell as one whole argument",
            "When the script cannot be resolved, nothing is invoked",
            "no other location",
            "IMPLEMENTATION.md C1",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bwm)

    def test_route_back_passes_on_exit4_stop_and_the_unreachability_proof_stays(self):
        self.assertIn("`--on-exit4 stop`", self.exit4)
        self.assertIn("IMPLEMENTATION.md D5", self.exit4)
        self.assertIn("The unreachability proof enumerates the paths able to advance", self.exit4)
        self.assertIn("no concurrent ref advance can occur between the route-back call site's refresh and its commit attempt", self.exit4)
        self.assertIn("`unexpected_commit_exit`", self.exit4)

    def test_abort_exception_describes_the_leftover_after_second_exit4_with_no_reset(self):
        bullet = _normalize_ws(_abort_exception_bullet(self.text))
        self.assertIn("`second_exit4`", bullet)
        self.assertIn("no reset", bullet)
        self.assertIn("`skills/develop/SKILL.md` Step A", bullet)

    def test_every_site_maps_a_non_null_stop_reason_to_a_stop_and_report(self):
        for label, slicer, _op, _call_line in SITES:
            with self.subTest(site=label):
                region = _normalize_ws(slicer(self.text))
                self.assertIn("`stop_reason`", region)

    def test_the_model_states_the_result_handling_once_for_every_site(self):
        for phrase in (
            "reads the document, not only the exit status",
            "A null `stop_reason` lets the phase continue",
            "Every non-null `stop_reason` stops the phase",
            "Exit 2",
            "exit 1",
            "no text of it is copied into a command",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bwm)

    def test_route_back_cleanup_runs_only_after_committed_is_true(self):
        region = _normalize_ws(_routeback(self.text))
        self.assertIn("`committed` is true", region)
        self.assertIn("`routeback_not_admissible`", region)

    def test_the_launch_empty_write_set_continues(self):
        region = _normalize_ws(_launch_state(self.text))
        self.assertIn("`committed` is false", region)
        self.assertIn("the turn still ends", region)


class TestAC4InputFilesCarryTheUntrustedText(unittest.TestCase):
    """AC-4 (TS-21, TM-8, NFR3)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()

    def test_wake_and_route_back_write_the_input_with_the_write_tool_outside_the_worktree(self):
        for label, region in (
            ("wake step 3", _wake_step(self.text, 3)),
            ("route-back", _routeback(self.text)),
        ):
            norm = _normalize_ws(region)
            for phrase in (
                "with the Write tool",
                "outside the integration worktree",
                "passes only that path",
            ):
                with self.subTest(site=label, phrase=phrase):
                    self.assertIn(phrase, norm)

    def test_wake_step_3_builds_the_c3_document_from_its_sources(self):
        norm = _normalize_ws(_wake_step(self.text, 3))
        for phrase in (
            "IMPLEMENTATION.md C3",
            "`report`",
            "`merge_verified`",
            "`admitted_paths`",
            "`write_rejection`",
            "`audit_records`",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, norm)

    def test_route_back_builds_the_c4_document_from_the_report_notes(self):
        norm = _normalize_ws(_routeback(self.text))
        for phrase in ("IMPLEMENTATION.md C4", "`notes`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, norm)

    def test_no_invocation_line_carries_report_derived_text(self):
        allowed = {
            "transition_script",
            "feature",
            "project_root",
            "op",
            "tasks",
            "selection_extent",
            "set_aside_failed",
            "retried",
            "retry_round",
            "input_file",
        }
        invocations = _invocations(self.text)
        self.assertTrue(invocations)
        for item in invocations:
            with self.subTest(line=item):
                self.assertLessEqual(set(re.findall(r"\{(\w+)\}", item)), allowed)
                for word in ("notes", "deviation", "rejection", "report", "audit"):
                    self.assertNotIn(word, item)


# --- AC-5: expansion and guard runs -------------------------------------------

_PLACEHOLDER_RE = re.compile(
    r"\{(transition_script|feature|project_root|op|tasks|selection_extent|"
    r"set_aside_failed|retried|retry_round|input_file)\}"
)

SAMPLE_ROOT = "/home/user"
SAMPLE_FEATURE = "some-feature"
SAMPLE_PROJECT_ROOT = f"{SAMPLE_ROOT}/project"
SAMPLE_SCRIPT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
    "/scripts/workflow-transition.py"
)
REPO_SCRIPT = str(PLUGIN_ROOT / "scripts" / "workflow-transition.py")
SAMPLE_INPUT = "/tmp/wake-input.json"


def _shell_escape(value):
    """The form the document states: the value single-quoted as one whole
    argument, an embedded single quote written as close-quote, escaped
    quote, open-quote."""
    return "'" + value.replace("'", "'\\''") + "'"


def _expand(line, script=SAMPLE_SCRIPT, project_root=SAMPLE_PROJECT_ROOT):
    """Replace every placeholder with its escaped sample value, in one pass
    over the line. `{tasks}` is two task ids and `{set_aside_failed}` and
    `{retried}` one, each its own escaped word; `{retry_round}` is a decimal
    integer; `{op}` is `start`."""
    values = {
        "transition_script": _shell_escape(script),
        "feature": _shell_escape(SAMPLE_FEATURE),
        "project_root": _shell_escape(project_root),
        "op": "start",
        "tasks": " ".join(_shell_escape(t) for t in ("task0001", "task0002")),
        "selection_extent": "7",
        "set_aside_failed": _shell_escape("task0002"),
        "retried": _shell_escape("task0002"),
        "retry_round": "1",
        "input_file": _shell_escape(SAMPLE_INPUT),
    }
    return _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], line)


def _guard_verdict(path, command, batch):
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    proc = subprocess.run(
        [sys.executable, str(path)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
    )
    if proc.returncode != 0:
        return "(exit %d)" % proc.returncode
    if not proc.stdout.strip():
        return "(silent)"
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


def _passes(verdict):
    return verdict not in ("ask", "deny") and not verdict.startswith("(exit")


class TestAC5EveryInvocationUsesTheFormAndPassesTheGuards(unittest.TestCase):
    """AC-5 (TS-24, NFR4)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.invocations = _invocations(cls.text)

    def test_the_document_has_an_invocation_for_every_op(self):
        ops = {
            m.group(1)
            for i in self.invocations
            for m in [re.search(r" --op (\S+)", i)]
            if m
        }
        self.assertEqual(
            ops,
            {"start", "launch", "wake", "routeback", "gate-rejected", "abort", "complete", "{op}"},
        )

    def test_no_command_shaped_item_names_the_script_outside_the_form(self):
        for item in _command_shaped_items(self.text):
            if "{transition_script}" in item or "workflow-transition.py" in item:
                if item in ("workflow-transition.py", "{transition_script}") or (
                    item.startswith("scripts/workflow-transition.py")
                ):
                    continue
                with self.subTest(item=item):
                    self.assertTrue(item.startswith(INVOCATION_PREFIX), item)

    def test_every_expanded_line_splits_into_the_expected_words(self):
        self.assertTrue(self.invocations)
        for line in self.invocations:
            expanded = _expand(line)
            with self.subTest(line=line):
                words = shlex.split(expanded)
                self.assertEqual(words[:2], ["python3", SAMPLE_SCRIPT])
                self.assertEqual(words[2], "--op")
                self.assertIn("--feature", words)
                self.assertEqual(words[words.index("--feature") + 1], SAMPLE_FEATURE)
                self.assertEqual(
                    words[words.index("--project-root") + 1], SAMPLE_PROJECT_ROOT
                )
                for residue in ("$", "{", "}"):
                    self.assertNotIn(residue, expanded.replace(_shell_escape(SAMPLE_SCRIPT), ""))

    def test_every_expanded_line_passes_each_guard_without_and_with_claude_batch(self):
        self.assertTrue(self.invocations)
        for line in self.invocations:
            for script in (SAMPLE_SCRIPT, REPO_SCRIPT):
                expanded = _expand(line, script)
                for name, path in GUARD_PATHS.items():
                    for batch in (False, True):
                        with self.subTest(line=line, guard=name, claude_batch=batch):
                            verdict = _guard_verdict(path, expanded, batch)
                            self.assertTrue(
                                _passes(verdict),
                                f"{name} (CLAUDE_BATCH {'set' if batch else 'removed'}) "
                                f"judged {expanded!r}: {verdict}",
                            )

    def test_passing_means_a_clean_exit_and_neither_ask_nor_deny(self):
        for verdict in ("allow", "(silent)"):
            self.assertTrue(_passes(verdict))
        for verdict in ("ask", "deny", "(exit 1)"):
            self.assertFalse(_passes(verdict))

    def test_negative_proof_a_bash_run_of_the_script_does_not_pass_the_interpreter_guard(self):
        command = f"bash {PLUGIN_ROOT / 'scripts' / 'merge-git.py'}"
        for batch in (False, True):
            with self.subTest(claude_batch=batch):
                verdict = _guard_verdict(INTERPRETER_GUARD_PATH, command, batch)
                self.assertFalse(_passes(verdict), verdict)

    def test_negative_proof_a_guard_that_exits_non_zero_is_not_a_pass(self):
        missing = PLUGIN_ROOT / "hooks" / "no-such-guard.py"
        self.assertTrue(_guard_verdict(missing, "python3 x", False).startswith("(exit"))


# --- AC-7: the abort terminal-commit exception bullet ---------------------------

REQUIRED_ABORT_EXCEPTION_PHRASES = (
    "An op that stops at its second exit 4 leaves its re-applied write "
    "uncommitted in the integration worktree and not on the branch",
    "A stop on another non-zero `commit-docs.sh` exit after the write leaves "
    "its write the same way",
    # task0008 (D3 rework): Step A's refresh discards the tracked leftover; the
    # op removes the untracked audit file a stopped wake created.
    "The tracked leftover of any of these stops (workflow.yaml, and an audit "
    "file that existed before the run) is discarded by the resume-entry "
    "refresh in `skills/develop/SKILL.md` Step A",
    "never carries uncommitted state across turns",
    "re-derives the abort only from committed facts",
    "`implement-second-failure` binding",
    "`detail`",
    "`resume_conditions`",
    "performs no reset or discard of tracked state after the write",
)

REMOVED_ABORT_EXCEPTION_PHRASES = (
    "no other exit-4 call site leaves uncommitted state",
    "it covers exactly this stop",
    "exactly this stop",
)


class TestAC7AbortTerminalCommitExceptionStatesTheActualBehavior(unittest.TestCase):
    """AC-7 (TS-28, FR6, NFR1)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.raw = _abort_exception_bullet(cls.text)
        cls.bullet = _normalize_ws(cls.raw)

    def test_the_bullet_keeps_its_name(self):
        self.assertTrue(self.raw.startswith(ABORT_EXCEPTION_BULLET))

    def test_the_bullet_states_every_required_phrase(self):
        for phrase in REQUIRED_ABORT_EXCEPTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bullet)

    def test_the_bullet_states_none_of_the_removed_phrases(self):
        for phrase in REMOVED_ABORT_EXCEPTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.bullet)

    def test_the_abort_stop_remains_the_one_whose_resumed_handling_is_defined(self):
        for phrase in (
            "the abort stop",
            "grants no additional automatic retry",
            "the next run discards the leftover write at develop's resume entry",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bullet)

    def test_the_claim_it_qualifies_stays_in_the_general_refresh_description(self):
        bwm = _normalize_ws(_bwm(self.text))
        self.assertIn("never carries uncommitted state across turns", bwm)
        refresh = _slice(
            _bwm(self.text),
            "- `merge-task.sh` advances `refs/heads/em-workflow/{feature}/integration`",
            EXIT4_BULLET,
        )
        self.assertIn("never carries uncommitted state across turns", _normalize_ws(refresh))


# --- Verbatim pre-change samples (negative proofs) ---------------------------------
# Captured with `git show HEAD:em-workflow/references/implement-phase.md` at
# this task's base revision, before the edit landed; never reconstructed.

PRE_CHANGE_ABORT_EXCEPTION_SENTENCES = (
    "  exception to the claim above that the integration worktree never\n"
    "  carries uncommitted state across turns — it covers exactly this stop;\n"
    "  no other exit-4 call site leaves uncommitted state. The leftover is\n"
)

PRE_CHANGE_BATCH_ABORT = (
    "the abort phase runs: refresh the integration worktree, capture the tip, then\n"
    "set and commit the `implement` step's `status` to `failed`, together with\n"
)

PRE_CHANGE_IDIOM_SPLIT = (
    "**Idiom split is transitional (NFR1)**: the four call sites that already\n"
    "pass a tip — Step I.1's baseline capture, Step I.2.b step 2's wake-phase\n"
)

PRE_CHANGE_ABORT_PHASE = (
    '- **abort phase** — capture `ABORT_TIP=$(git -C "$WT_ROOT/integration"\n'
    "  rev-parse em-workflow/{feature}/integration)`, refresh the integration\n"
    '  that write: `commit-docs.sh "$WT_ROOT/integration" "docs({feature}):\n'
)


class TestNegativeProofsAgainstPreChangeSamples(unittest.TestCase):
    """Each matcher above fails meaningfully against the pre-change text,
    paired with a non-vacuity guard (the sample really holds the old wording)."""

    def test_removed_abort_exception_phrases_are_found_in_the_pre_change_bullet(self):
        sample = _normalize_ws(PRE_CHANGE_ABORT_EXCEPTION_SENTENCES)
        for phrase in REMOVED_ABORT_EXCEPTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, sample)
        self.assertNotIn(REQUIRED_ABORT_EXCEPTION_PHRASES[0], sample)

    def test_batch_abort_matcher_flags_the_pre_change_sentence(self):
        sample = _normalize_ws(PRE_CHANGE_BATCH_ABORT)
        self.assertIn("refresh the integration worktree, capture the tip", sample)
        self.assertNotIn("`abort` op", sample)

    def test_idiom_split_matcher_flags_the_pre_change_paragraph(self):
        self.assertIn("Idiom split is transitional", _normalize_ws(PRE_CHANGE_IDIOM_SPLIT))

    def test_tip_capture_and_direct_commit_matchers_flag_the_pre_change_abort_phase(self):
        sample = _normalize_ws(PRE_CHANGE_ABORT_PHASE)
        self.assertIsNotNone(TIP_CAPTURE_RE.search(sample))
        self.assertIsNotNone(re.search(r"commit-docs\.sh [\"${]", sample))
        self.assertEqual(_invocations(PRE_CHANGE_ABORT_PHASE), [])


# --- Rework round 1 (task0008, TS-38) ---------------------------------------------

SUPPORTING_CAST_HEADING = "### Supporting cast: journal, hooks, resume"
RESUME_MARKER = "**Resume**: a `/em-workflow:develop` re-entry mid-implement"
RETRY_AFTER_INFRA_MARKER = "**Retry after an infra auto-resume**"
SET_ASIDE_RETRY_MARKER = "**Retry of a set-aside failure**"
REFRESH_BULLET_START = "- `merge-task.sh` advances `refs/heads/em-workflow/{feature}/integration`"
REFRESH_INVOCATION = (
    "python3 {refresh_script} --feature {feature} --project-root {project_root}"
)
RETRY_LAUNCH_CALL = (
    "python3 {transition_script} --op launch --feature {feature} "
    "--project-root {project_root} --tasks {tasks} --selection-extent "
    "{selection_extent} --set-aside-failed {set_aside_failed} --retried "
    "{retried} --retry-round {retry_round}"
)
ORCHESTRATOR_NO_NOTES_SENTENCE = (
    "The orchestrator writes no `tasks.{T}.notes` itself for this record."
)
SAMPLE_REFRESH_SCRIPT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
    "/scripts/integration-refresh.py"
)


def _resume_paragraph(text):
    return _slice(text, RESUME_MARKER, STEP_I3_HEADING)


def _retry_after_infra(text):
    return _slice(text, RETRY_AFTER_INFRA_MARKER, SUPPORTING_CAST_HEADING)


def _i2c(text):
    return _slice(text, I2C_HEADING, SUPPORTING_CAST_HEADING)


def _same_cause(text):
    return _slice(text, SAME_CAUSE_MARKER, SET_ASIDE_RETRY_MARKER)


def _refresh_bullet(text):
    return _slice(_bwm(text), REFRESH_BULLET_START, EXIT4_BULLET)


def _sentences(text):
    """The whitespace-normalized TEXT split after each full stop followed by a
    space (a full stop inside a code span such as `tasks.{T}.notes` is never
    followed by a space)."""
    return [x for x in re.split(r"(?<=\.)\s+", _normalize_ws(text)) if x]


# A sentence whose subject is the orchestrator and whose verb writes, tracks
# or records something reaching `notes`; the negated "writes no" is not it.
_ORCHESTRATOR_WRITES_NOTES_RE = re.compile(
    r"\borchestrator (?:writes|sets|records|appends|updates|tracks)\b(?! no\b)"
    r"(?:[^.]|\.(?!\s|$))*\bnotes\b",
    re.IGNORECASE,
)


class TestTS38WakeInputLivenessResolved(unittest.TestCase):
    """AC-1 (TS-38, NFR1): the wake input document and the Resume paragraph."""

    @classmethod
    def setUpClass(cls):
        text = _read()
        cls.step3 = _normalize_ws(_wake_step(text, 3))
        cls.resume = _normalize_ws(_resume_paragraph(text))

    def test_step_3_lists_five_keys_with_liveness_resolved_among_them(self):
        self.assertIn("with five keys: `report`", self.step3)
        self.assertNotIn("with four keys", self.step3)
        for key in (
            "`report`",
            "`merge_verified`",
            "`liveness_resolved`",
            "`admitted_paths`",
            "`write_rejection`",
        ):
            with self.subTest(key=key):
                self.assertIn(key, self.step3)

    def test_step_3_states_the_true_false_null_rule(self):
        for phrase in (
            "`liveness_resolved` is a boolean or null",
            "For an entry whose `report` is `none`",
            "it is true only when both conditions of that paragraph hold",
            "the task branch tip carries at least one commit beyond its "
            "creation point on integration",
            "a positive end signal for that launch of the original "
            "implementer was observed",
            "It is false otherwise, and null when the ancestor check did not "
            "run for the task",
            "For every entry that has a report (`report` is not `none`) it is "
            "null",
            "`merge_verified` keeps its meaning: it stays the ancestor-check "
            "result",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step3)

    def test_step_3_states_the_op_writes_merged_only_with_both_true(self):
        self.assertIn(
            "The op writes `merged` for a report-less task only when "
            "`merge_verified` and `liveness_resolved` are both true",
            self.step3,
        )
        self.assertIn(
            "stays unrecorded and keeps reaching the gate-rejected terminal "
            "through `--unresolved-liveness`",
            self.step3,
        )
        self.assertIn(
            "(a report-less task only with `merge_verified` and "
            "`liveness_resolved` both true, as above)",
            self.step3,
        )

    def test_the_resume_paragraph_states_a_report_less_task_needs_both_true(self):
        self.assertIn(
            "such a task's entry has `report` `none`, and the wake op writes it "
            "`merged` only when `merge_verified` and `liveness_resolved` are "
            "both true",
            self.resume,
        )

    def test_the_resume_paragraph_leaves_an_unresolved_liveness_task_unrecorded(self):
        self.assertIn(
            "its entry in the wake input has `liveness_resolved` false, so the "
            "wake op writes no status for it and it stays unrecorded",
            self.resume,
        )


class TestTS38RetryRecord(unittest.TestCase):
    """AC-2 (TS-38, NFR1, NFR3): the batch retry's launch passes `--retried`
    and `--retry-round`; the record is defined and read; the orchestrator
    writes no `notes` for it."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.launch_raw = _launch_state(cls.text)
        cls.launch = _normalize_ws(cls.launch_raw)
        cls.batch = _normalize_ws(_batch_abort(cls.text))
        cls.retry = _normalize_ws(_retry_after_infra(cls.text))
        cls.i2c = _normalize_ws(_i2c(cls.text))
        cls.same_cause = _normalize_ws(_same_cause(cls.text))

    def test_the_launch_site_shows_the_retry_call_line_with_both_arguments(self):
        invocations = _invocation_for_op(self.launch_raw, "launch")
        self.assertIn(RETRY_LAUNCH_CALL, invocations)
        # the call line of the three arguments stays, and the two retry
        # arguments only ever appear together
        self.assertIn(_call("launch", LAUNCH_EXTRA), invocations)
        for item in invocations:
            with self.subTest(line=item):
                self.assertEqual(" --retried " in item, " --retry-round " in item)

    def test_the_launch_site_describes_the_two_arguments_and_the_record(self):
        for phrase in (
            "`--retried` carries the tasks of `--tasks` that this launch "
            "dispatches as the batch automatic retry",
            "`--retry-round` carries the performed count of the infra "
            "auto-resume record, a decimal integer read when the retry is "
            "dispatched",
            "A launch that dispatches no batch retry passes neither",
            "the op sets `tasks.{T}.notes` to the retry-consumed record "
            "`retry-consumed: round R`",
            "a retried task in none of the three parts gets no record",
            "in the same write and the same launch-state commit as the "
            "part's write",
            "is never overwritten: the op writes nothing and stops with "
            "`input_invalid`",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.launch)

    def test_the_batch_paragraph_passes_both_arguments_at_the_retry_launch(self):
        for phrase in (
            "passes `--retried` with the retried tasks and `--retry-round` with "
            "the performed count read when the retry is dispatched",
            "the op writes the retry-consumed record `retry-consumed: round R` "
            "into each retried task's `notes` in the launch commit",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.batch)

    def test_the_retry_paragraph_defines_the_literal_as_the_record(self):
        self.assertIn(
            "The retry-consumed record is the literal `retry-consumed: round R` "
            "in `tasks.{T}.notes`, `R` being the round in decimal",
            self.retry,
        )
        self.assertIn(
            "The launch op writes it, from the `--retried` and `--retry-round` "
            "arguments of the launch of the batch retry",
            self.retry,
        )
        self.assertIn("passed as `--retry-round`", self.retry)

    def test_the_retry_paragraph_states_the_marker_first_reading_rule(self):
        self.assertIn(
            "a value beginning with `report-name-write-rejected:` is checked "
            "first and is never a record, whatever follows it; a value "
            "beginning with `retry-consumed:` is a record whose round is the "
            "decimal after `round `",
            self.retry,
        )
        self.assertIn("any other value is no record", self.retry)
        checked_first = self.retry.index("is checked first and is never a record")
        record = self.retry.index("is a record whose round is the decimal")
        self.assertLess(checked_first, record)
        self.assertIn(
            "The marker check comes first (the Reading the record bullet above)",
            self.retry,
        )

    def test_the_round_rule_and_the_counting_text_keep_their_meaning(self):
        for phrase in (
            "the automatic retry counts as consumed only when the task's record "
            "names the current performed count",
            "A record naming an earlier count, or a record written before this "
            "rule that names no round (read as count zero), is not counted",
            "For any other failed task, a record of any round counts, as before",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.retry)

    def test_the_same_cause_block_never_passes_a_marker_task_in_retried(self):
        self.assertIn("no launch passes it in `--retried`", self.same_cause)
        self.assertIn("the marker kept", self.same_cause)

    def test_the_orchestrator_writes_no_notes_itself_for_the_record(self):
        for label, region in (
            ("launch site", self.launch),
            ("I.2.c batch paragraph", self.batch),
            ("Retry after an infra auto-resume", self.retry),
        ):
            with self.subTest(region=label):
                self.assertIn(
                    ORCHESTRATOR_NO_NOTES_SENTENCE.lower(), region.lower()
                )

    def test_no_sentence_tells_the_orchestrator_to_write_notes_for_the_record(self):
        self.assertNotIn(
            "Track the retry-consumed state per task in `tasks.{T}.notes`",
            _normalize_ws(self.text),
        )
        for label, region in (
            ("launch site", self.launch_raw),
            ("I.2.c", _i2c(self.text)),
        ):
            for sentence in _sentences(region):
                if "retry-consumed" not in sentence:
                    continue
                with self.subTest(region=label, sentence=sentence[:60]):
                    self.assertIsNone(
                        _ORCHESTRATOR_WRITES_NOTES_RE.search(sentence), sentence
                    )


class TestTS38CompleteStop(unittest.TestCase):
    """AC-3 (TS-38): Step I.3 maps the stops of the `complete` call."""

    # The `stop_reason` tokens of IMPLEMENTATION.md C2 that the Step I.3 call
    # can return. It passes no `--on-exit4` and no input file, so
    # `unexpected_commit_exit`, `routeback_not_admissible` and `input_invalid`
    # are not among them.
    RETURNABLE = (
        "second_exit4",
        "commit_failed",
        "queue_state_failed",
        "git_failed",
        "write_failed",
        "complete_not_admissible",
    )
    NOT_RETURNABLE = (
        "unexpected_commit_exit",
        "routeback_not_admissible",
        "input_invalid",
    )

    @classmethod
    def setUpClass(cls):
        cls.raw = _step_i3(_read())
        cls.step_i3 = _normalize_ws(cls.raw)

    def test_complete_not_admissible_stops_the_phase_with_a_report(self):
        for phrase in (
            "`complete_not_admissible` means a registered task's status in the "
            "refreshed workflow.yaml is not `merged`",
            "the op wrote nothing, the phase is not completed",
            "the report names Step I.3's implement-completed commit and that a "
            "registered task is not `merged`",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step_i3)

    def test_every_returnable_stop_reason_token_is_mapped_in_step_i3(self):
        for token in self.RETURNABLE:
            with self.subTest(token=token):
                self.assertIn(f"`{token}`", self.step_i3)
        self.assertIn("each of them stops the phase with that report", self.step_i3)

    def test_the_tokens_the_call_cannot_return_are_not_mapped(self):
        for token in self.NOT_RETURNABLE:
            with self.subTest(token=token):
                self.assertNotIn(f"`{token}`", self.step_i3)

    def test_the_call_passes_no_on_exit4(self):
        self.assertIn("The call passes no `--on-exit4`", self.step_i3)
        invocations = _invocation_for_op(self.raw, "complete")
        self.assertTrue(invocations)
        for item in invocations:
            self.assertNotIn("--on-exit4", item)


class TestTS38AuditLeftoverAndRefresh(unittest.TestCase):
    """AC-4 and AC-5 (TS-38, FR9): the abort terminal-commit exception bullet
    and the wake-phase refresh."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.norm = _normalize_ws(cls.text)
        cls.bullet_raw = _abort_exception_bullet(cls.text)
        cls.bullet = _normalize_ws(cls.bullet_raw)
        cls.bwm = _normalize_ws(_bwm(cls.text))
        cls.refresh_raw = _refresh_bullet(cls.text)
        cls.refresh = _normalize_ws(cls.refresh_raw)
        cls.exit4 = _normalize_ws(_exit4_bullet(cls.text))

    # AC-4

    def test_the_bullet_keeps_its_name_and_its_abort_re_derivation_text(self):
        self.assertTrue(self.bullet_raw.startswith(ABORT_EXCEPTION_BULLET))
        for phrase in (
            "re-derives the abort only from committed facts",
            "grants no additional automatic retry",
            "the abort stop is the one whose resumed handling this bullet "
            "defines",
            "the next run discards the leftover write at develop's resume entry",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bullet)

    def test_the_bullet_states_the_op_removes_the_audit_file_it_created(self):
        for phrase in (
            "`feature-docs/{feature}/phase-state/batch-audit.yaml` that a "
            "stopped wake created in its own run is untracked",
            "The wake op therefore removes that file before it returns",
            "only while the file is still byte-identical to what the op wrote "
            "and without following a symbolic link",
            "so no stale audit record of a stopped wake reaches a later commit",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.bullet)

    def test_the_bullet_states_step_a_discards_the_tracked_leftover_only(self):
        self.assertIn(
            "The tracked leftover of any of these stops (workflow.yaml, and an "
            "audit file that existed before the run) is discarded by the "
            "resume-entry refresh in `skills/develop/SKILL.md` Step A",
            self.bullet,
        )
        # the universal claim is no longer made
        self.assertNotIn(
            "The leftover of any of these stops is discarded by the "
            "resume-entry refresh",
            self.bullet,
        )
        self.assertIn(
            "the script performs no reset or discard of tracked state after the "
            "write",
            self.bullet,
        )

    # AC-5

    def test_the_wake_phase_refresh_is_the_refresh_script_invocation(self):
        self.assertIn(REFRESH_INVOCATION, _inline_code_spans(self.refresh_raw))
        self.assertIn(
            "captures the tip from the full ref "
            "`refs/heads/em-workflow/{feature}/integration` and resets the "
            "integration worktree to that ref while it holds the shared merge "
            "lock",
            self.refresh,
        )
        self.assertIn(
            "the orchestrator itself runs no `reset` on the integration worktree",
            self.refresh,
        )

    def test_the_refresh_invocation_is_stated_once_with_its_resolution_and_stops(self):
        self.assertEqual(self.norm.count(f"`{REFRESH_INVOCATION}`"), 1)
        for phrase in (
            "`{refresh_script}` is the whole path of `integration-refresh.py`, "
            "resolved per Step I.0 step 4 the way `{transition_script}` is",
            "escaped for the shell as one whole argument",
            "When the script cannot be resolved, nothing is invoked",
            "no other location",
            "the orchestrator reads the document, not only the exit status",
            "a non-null `stop_reason`, and exit 1 or 2 (which print no "
            "document), stop the phase with a report naming the call site",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.refresh)

    def test_no_direct_reset_procedure_line_remains(self):
        self.assertNotIn(
            "git -C {integration_worktree} reset --hard", self.norm
        )
        self.assertNotIn("reset --hard", self.bwm)
        self.assertNotIn("the `reset --hard` above", self.norm)

    def test_no_sentence_forbids_the_refs_heads_name(self):
        self.assertNotIn("`refs/heads/`-prefixed name", self.norm)
        self.assertNotIn("The reset target of every such refresh", self.norm)
        for sentence in _sentences(_bwm(self.text)):
            with self.subTest(sentence=sentence[:60]):
                self.assertIsNone(
                    re.search(r"\b(?:never|not)\b[^.]{0,200}`refs/heads/`", sentence),
                    sentence,
                )

    def test_the_exit_4_bullet_names_the_full_ref(self):
        self.assertIn(
            "RE-CAPTURE the tip from the branch ref (the full ref "
            "`refs/heads/em-workflow/{feature}/integration`), refresh the "
            "integration worktree again (against that same full ref)",
            self.exit4,
        )
        self.assertNotIn("git -C {integration_worktree} rev-parse", self.exit4)

    def test_the_refresh_invocation_passes_both_guards_without_and_with_claude_batch(
        self,
    ):
        expanded = REFRESH_INVOCATION
        for placeholder, value in (
            ("{refresh_script}", SAMPLE_REFRESH_SCRIPT),
            ("{feature}", SAMPLE_FEATURE),
            ("{project_root}", SAMPLE_PROJECT_ROOT),
        ):
            expanded = expanded.replace(placeholder, _shell_escape(value))
        self.assertEqual(
            shlex.split(expanded),
            [
                "python3",
                SAMPLE_REFRESH_SCRIPT,
                "--feature",
                SAMPLE_FEATURE,
                "--project-root",
                SAMPLE_PROJECT_ROOT,
            ],
        )
        for name, path in GUARD_PATHS.items():
            for batch in (False, True):
                with self.subTest(guard=name, claude_batch=batch):
                    verdict = _guard_verdict(path, expanded, batch)
                    self.assertTrue(
                        _passes(verdict),
                        f"{name} (CLAUDE_BATCH {'set' if batch else 'removed'}) "
                        f"judged {expanded!r}: {verdict}",
                    )


# Verbatim excerpts of the document at task0008's base revision (taken from
# `git show HEAD:em-workflow/references/implement-phase.md`, never
# reconstructed): the text each TS-38 matcher above is written against.

PRE_TS38_WAKE_KEYS = (
    "   with four keys: `report` (`merged`, `failed`, `malformed` for a missing or\n"
    "   malformed report, or `none` for a task listed only for its step-1\n"
    "   result), `merge_verified` (step 1's ancestor-check result for a task\n"
)

PRE_TS38_BATCH_TAIL = (
    "Route-back-to-planning is never\n"
    "taken automatically. Track the retry-consumed state per task in\n"
    "`tasks.{T}.notes`.\n"
)

PRE_TS38_STEP_I3_STOPS = (
    "A null `stop_reason` completes the phase. A non-null `stop_reason`, and exit\n"
    "1 or 2, stop the phase with a report naming Step I.3's implement-completed\n"
    "commit; nothing is retried or rolled back by the orchestrator.\n"
)

PRE_TS38_ABORT_EXCEPTION_LEFTOVER = (
    "  uncommitted state across turns. The leftover of any of these stops is\n"
    "  discarded by the resume-entry refresh in `skills/develop/SKILL.md` Step A\n"
    "  — cited here, not restated. Of these stops, the abort stop is the one whose\n"
)

PRE_TS38_REFRESH_BULLET = (
    "  tasks, refresh the integration worktree**:\n"
    "  `git -C {integration_worktree} reset --hard em-workflow/{feature}/integration`\n"
    "  (safe: the integration worktree never carries uncommitted state across\n"
    "  turns — every workflow.yaml / document write, in every phase, is followed\n"
    "  by a `commit-docs.sh` commit in the same step; NFR2). The reset target of\n"
    "  every such refresh is always written as the literal branch name\n"
    "  `em-workflow/{feature}/integration` — never a shell variable, a captured\n"
    "  SHA, `HEAD`, a `refs/heads/`-prefixed name, or an omitted target.\n"
)


class TestTS38NegativeProofsAgainstBaseSamples(unittest.TestCase):
    """Each TS-38 matcher fails against the base-revision text it replaces,
    and each sample really holds the old wording (non-vacuity)."""

    def test_the_wake_keys_sample_names_four_keys_and_no_liveness_resolved(self):
        sample = _normalize_ws(PRE_TS38_WAKE_KEYS)
        self.assertIn("with four keys", sample)
        self.assertNotIn("liveness_resolved", sample)
        self.assertNotIn("with five keys: `report`", sample)

    def test_the_batch_tail_sample_tells_the_orchestrator_to_track_the_state(self):
        sample = _normalize_ws(PRE_TS38_BATCH_TAIL)
        self.assertIn(
            "Track the retry-consumed state per task in `tasks.{T}.notes`", sample
        )
        self.assertNotIn("--retried", sample)
        self.assertNotIn(ORCHESTRATOR_NO_NOTES_SENTENCE, sample)

    def test_the_step_i3_sample_maps_no_token(self):
        sample = _normalize_ws(PRE_TS38_STEP_I3_STOPS)
        for token in TestTS38CompleteStop.RETURNABLE:
            with self.subTest(token=token):
                self.assertNotIn(f"`{token}`", sample)

    def test_the_abort_exception_sample_claims_step_a_discards_every_leftover(self):
        sample = _normalize_ws(PRE_TS38_ABORT_EXCEPTION_LEFTOVER)
        self.assertIn(
            "The leftover of any of these stops is discarded by the resume-entry "
            "refresh",
            sample,
        )
        self.assertNotIn("batch-audit.yaml", sample)
        self.assertNotIn("removes that file", sample)

    def test_the_refresh_bullet_sample_holds_the_reset_line_and_the_forbidding_sentence(
        self,
    ):
        sample = _normalize_ws(PRE_TS38_REFRESH_BULLET)
        self.assertIn("git -C {integration_worktree} reset --hard", sample)
        self.assertIn("`refs/heads/`-prefixed name", sample)
        self.assertNotIn(REFRESH_INVOCATION, sample)
        self.assertIsNotNone(
            re.search(r"\b(?:never|not)\b[^.]{0,200}`refs/heads/`", sample)
        )

    def test_the_orchestrator_write_matcher_flags_a_synthetic_instruction(self):
        flagged = (
            "The orchestrator writes `retry-consumed: round R` into "
            "`tasks.{T}.notes` before the launch."
        )
        self.assertIsNotNone(_ORCHESTRATOR_WRITES_NOTES_RE.search(flagged))
        self.assertIsNone(
            _ORCHESTRATOR_WRITES_NOTES_RE.search(ORCHESTRATOR_NO_NOTES_SENTENCE)
        )


if __name__ == "__main__":
    unittest.main()
