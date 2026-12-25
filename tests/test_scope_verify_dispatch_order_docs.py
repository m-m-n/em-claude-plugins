"""Document tests for worker-scope-verify-script/task0012 (TS-25, TS-16): the
orchestrator procedure commits the dispatch-time phase-state write before the
scope `snapshot` runs, writes nothing in the integration worktree from the
snapshot until the post-dispatch comparison, leaves a consistent record when a
dispatch is abandoned after that commit, and handles the removal kinds
`staged` and `retain`.

Covers task0012's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0012.md):

- AC-1: the create-spec "Scope verification" section states the dispatch order
  (the read-only `snapshot` precheck, the committed dispatch-time phase-state
  write, the pinned `snapshot`, `Pre-dispatch verification`, the dispatch) and
  the interval in which nothing is written or committed in the integration
  worktree. Task0019 moved the precheck ahead of the write; its own tests are
  in tests/test_scope_verify_precheck_order_docs.py.
- AC-2: the design step (step 4 of the design branch of the develop skill) and
  create-plan's dispatch section (section 4) cite that order from the
  create-spec section and restate none of its own.
- AC-3: the create-spec section and `references/phase-state.md` state that a
  run abandoned after the dispatch-time commit moves to `failed` with
  `active_request_id` reset to null and the change committed, and the
  transition table names the trigger.
- AC-4: the removal step defines `staged` and `retain`; every git command it
  names passes the destructive guard, and the one it names for `staged` does
  what the document says it does.
- AC-5: the anchors and citations that D5 keeps are still present and
  `dispatch_digest_wiring` passes on the real repository.

Later change (worker-scope-verify-script/task0020): the removal step also
defines `unstage` (six kinds), the transition table holds a second
`dispatched` -> `failed` row for a non-null failure field, and the Stale
handling step syncs through `scripts/integration-refresh.py` instead of its
reset literal; the tests that pinned those three facts follow, and
`tests/test_scope_verify_rollback_docs.py` pins the new wording.

Method: slice the documents by heading, list item or bullet; pin order by the
relative position of anchor tokens in the slice (whitespace removed and
lowercased, so a line wrap never matters), never by a whole sentence or a
line-break position. The module reads the three documents,
`references/phase-state.md` and the invariant checker, and runs
`hooks/destructive-guard.py` as a child process on commands taken from the
document; it never reads `scope-verify.py`. Every absence or order matcher has
a forged-text case showing that it fires. Standard library only; the
git-behavior test builds its own temporary repository.
"""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

CREATE_SPEC_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"
CHECKER_PATH = PLUGIN_ROOT / "scripts" / "check-plugin-invariants.py"

SCOPE_HEADING = "Scope verification"
DISPATCH_ORDER_H3 = "Dispatch order"
ABANDONED_H3 = "Abandoned dispatch"
PRECONDITION_H3_PREFIX = "Precondition"
EXCLUSIVITY_H3 = "Exclusivity assumption (normative)"
CONTAINMENT_H3 = "Pre-dispatch containment validation"
SNAPSHOT_H3 = "Pre-dispatch snapshot"
POST_DISPATCH_H3 = "Post-dispatch comparison (in this order)"

NO_WRITE_PHRASE = "writes and commits nothing in the integration worktree"
CREATE_SPEC_CITATION = "references/phases/create-spec-phase.md"

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _squash(text):
    """Remove all whitespace and lowercase, so a token comparison never
    depends on where a document wraps a line."""
    return "".join(text.split()).lower()


def _has(text, token):
    return _squash(token) in _squash(text)


def _pos(text, token):
    """First position of `token` in the squashed text, or -1."""
    return _squash(text).find(_squash(token))


def _in_order(text, tokens):
    """True when every token occurs and the first positions strictly ascend."""
    positions = [_pos(text, t) for t in tokens]
    return -1 not in positions and positions == sorted(set(positions))


def _missing(text, tokens):
    return [t for t in tokens if not _has(text, t)]


def _headings(text):
    found = []
    in_fence = False
    for idx, line in enumerate(text.splitlines()):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            found.append((idx, len(match.group(1)), match.group(2)))
    return found


def _section(text, title_start, level):
    """The text of the one level-`level` heading whose title starts with
    `title_start`, up to the next heading of the same or a higher level."""
    lines = text.splitlines()
    heads = _headings(text)
    hits = [
        i for i, (_idx, lvl, title) in enumerate(heads)
        if lvl == level and title.startswith(title_start)
    ]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one level-{level} heading starting "
            f"{title_start!r}, found {len(hits)}"
        )
    start = heads[hits[0]][0]
    end = len(lines)
    for next_line, next_level, _title in heads[hits[0] + 1:]:
        if next_level <= level:
            end = next_line
            break
    return "\n".join(lines[start:end]) + "\n"


def _sentences(text):
    """Sentences of the whitespace-normalized text."""
    return [s for s in re.split(r"。|(?<=[.!?])\s+", _norm(text)) if s.strip()]


def _sentence_with(text, *tokens):
    """The first sentence that contains every one of `tokens`."""
    for sentence in _sentences(text):
        if all(_has(sentence, t) for t in tokens):
            return sentence
    raise AssertionError(f"no sentence contains all of {tokens!r}")


def _numbered_item(text, number):
    """The list item that starts with `<number>. ` at column 0, up to the next
    unindented non-blank line."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^{number}\.\s", line):
            start = i
            break
    if start is None:
        raise AssertionError(f"no list item numbered {number}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line[0].isspace():
            end = j
            break
    return "\n".join(lines[start:end])


def _removal_bullets(step_text):
    """{removal value: bullet text} of the `- `value`:` bullets of the removal
    step. A bullet runs to the next bullet or the next blank line."""
    bullets = {}
    current = None
    for line in step_text.splitlines():
        match = re.match(r"^\s+- `([a-z]+)`:", line)
        if match:
            current = match.group(1)
            bullets[current] = [line]
        elif current is not None and line.strip():
            bullets[current].append(line)
        else:
            current = None
    return {key: "\n".join(lines) for key, lines in bullets.items()}


def _git_spans(text):
    """Every inline code span that begins with `git `, whitespace-joined."""
    spans = []
    for match in _CODE_SPAN_RE.finditer(text):
        raw = _norm(match.group(1))
        if raw.startswith("git "):
            spans.append(raw)
    return spans


def _load_checker():
    spec = importlib.util.spec_from_file_location(
        "_check_plugin_invariants_for_scope_verify_dispatch_order", CHECKER_PATH
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


# ---------------------------------------------------------------------------
# Documents and slices (read once)
# ---------------------------------------------------------------------------

_CREATE_SPEC = _read(CREATE_SPEC_PATH)
_CREATE_PLAN = _read(CREATE_PLAN_PATH)
_DEVELOP = _read(DEVELOP_SKILL_PATH)
_PHASE_STATE = _read(PHASE_STATE_PATH)

SCOPE_SECTION = _section(_CREATE_SPEC, SCOPE_HEADING, 2)
CP_SECTION_4 = _section(_CREATE_PLAN, "4. Planner dispatch", 2)
DESIGN_BRANCH = _section(_DEVELOP, "design ステップ分岐", 3)
DESIGN_STEP_4 = _numbered_item(DESIGN_BRANCH, 4)


def _h3_or_empty(section, title_start):
    """The level-3 slice, or an empty string when the heading is absent, so
    that each test fails on its own rather than the import."""
    try:
        return _section(section, title_start, 3)
    except AssertionError:
        return ""


ORDER_H3 = _h3_or_empty(SCOPE_SECTION, DISPATCH_ORDER_H3)
ABANDONED = _h3_or_empty(SCOPE_SECTION, ABANDONED_H3)
PRECONDITION = _h3_or_empty(SCOPE_SECTION, PRECONDITION_H3_PREFIX)
SNAPSHOT = _h3_or_empty(SCOPE_SECTION, SNAPSHOT_H3)
POST_DISPATCH = _h3_or_empty(SCOPE_SECTION, POST_DISPATCH_H3)


def _removal_step(post_dispatch):
    start = post_dispatch.find("3. **Remove any violation**")
    end = post_dispatch.find("4. **Evaluate whether HEAD moved**")
    if start == -1 or end <= start:
        return ""
    return post_dispatch[start:end]


REMOVAL_STEP = _removal_step(POST_DISPATCH)
REMOVAL_BULLETS = _removal_bullets(REMOVAL_STEP)

LIFECYCLE = _h3_or_empty(_PHASE_STATE, "active_request_id lifecycle")
TRANSITIONS = _h3_or_empty(_PHASE_STATE, "worker_runs[].status transitions")


# ---------------------------------------------------------------------------
# Matcher self-tests (each order or absence matcher has a forged-text case)
# ---------------------------------------------------------------------------


class TestMatchersFireOnForgedText(unittest.TestCase):
    def test_in_order_rejects_a_swapped_pair(self):
        self.assertTrue(_in_order("alpha then beta", ("alpha", "beta")))
        self.assertFalse(_in_order("beta then alpha", ("alpha", "beta")))

    def test_in_order_rejects_a_missing_token(self):
        self.assertFalse(_in_order("alpha only", ("alpha", "beta")))

    def test_in_order_ignores_a_line_wrap(self):
        self.assertTrue(_in_order("al\npha then be\nta", ("alpha", "beta")))

    def test_section_requires_exactly_one_heading(self):
        text = "## A\nbody\n### One\nx\n### Two\ny\n"
        self.assertEqual(_section(text, "One", 3), "### One\nx\n")
        with self.assertRaises(AssertionError):
            _section(text, "Three", 3)

    def test_section_slicer_is_fence_aware(self):
        text = "## A\n```\n### not a heading\n```\n### B\nz\n"
        self.assertEqual(_section(text, "B", 3), "### B\nz\n")

    def test_removal_bullet_parser_splits_values_and_stops_at_a_blank_line(self):
        step = (
            "3. **Remove**\n"
            "   - `tracked`: restore\n"
            "     it.\n"
            "   - `staged`: remove the entry.\n"
            "\n"
            "   When HEAD moved, later.\n"
        )
        bullets = _removal_bullets(step)
        self.assertEqual(sorted(bullets), ["staged", "tracked"])
        self.assertIn("it.", bullets["tracked"])
        self.assertNotIn("When HEAD moved", bullets["staged"])

    def test_git_span_extractor_keeps_only_git_commands(self):
        text = "run `git -C x update-index -- p` then `gio trash --` and `commit-docs.sh`"
        self.assertEqual(_git_spans(text), ["git -C x update-index -- p"])

    def test_numbered_item_stops_at_the_next_unindented_line(self):
        text = "3. three\n   more\n4. four\n"
        self.assertEqual(_numbered_item(text, 3), "3. three\n   more")


# ---------------------------------------------------------------------------
# AC-1: the dispatch order and the no-write interval (create-spec)
# ---------------------------------------------------------------------------


class TestAC1DispatchOrder(unittest.TestCase):
    """AC-1 (FR5, FR6, FR7; TS-25)."""

    def test_the_section_has_a_dispatch_order_subsection(self):
        self.assertNotEqual(ORDER_H3, "")

    def test_the_dispatch_order_subsection_comes_before_the_precondition(self):
        self.assertLess(
            SCOPE_SECTION.index("### " + DISPATCH_ORDER_H3),
            SCOPE_SECTION.index("### " + PRECONDITION_H3_PREFIX),
        )

    def test_the_order_runs_precheck_then_write_then_pinned_snapshot_then_verification_then_dispatch(self):
        self.assertTrue(
            _in_order(
                ORDER_H3,
                (
                    "write-policy document",
                    "`snapshot`",
                    "dispatch-time phase-state write",
                    "`commit-docs.sh`",
                    "snapshot document",
                    "`Pre-dispatch verification`",
                    "The worker is dispatched",
                ),
            ),
            ORDER_H3,
        )

    def test_the_dispatch_time_write_is_the_active_request_id_and_the_dispatched_entry(self):
        sentence = _sentence_with(ORDER_H3, "dispatch-time phase-state write", "`commit-docs.sh`")
        self.assertEqual(
            _missing(
                ORDER_H3,
                ("`active_request_id`", "`worker_runs`", "`status: dispatched`", "`dispatch_digest_inputs`"),
            ),
            [],
        )
        self.assertTrue(_has(sentence, "commit"), sentence)

    def test_the_snapshot_call_writes_the_write_policy_document_outside_the_worktree(self):
        sentence = _sentence_with(ORDER_H3, "write-policy document", "`snapshot`")
        self.assertTrue(_has(sentence, "outside the integration worktree"), sentence)

    def test_pre_dispatch_verification_follows_the_snapshot_in_the_order(self):
        self.assertTrue(
            _in_order(ORDER_H3, ("`snapshot`", "`Pre-dispatch verification`", "The worker is dispatched"))
        )

    def test_nothing_is_written_or_committed_from_the_snapshot_until_the_comparison_has_run(self):
        sentence = _sentence_with(ORDER_H3, NO_WRITE_PHRASE)
        self.assertTrue(
            _in_order(
                sentence,
                ("From step 3", "post-dispatch comparison has run", NO_WRITE_PHRASE),
            ),
            sentence,
        )
        # The step the interval starts at is the one that runs the pinned `snapshot`.
        self.assertTrue(_has(_numbered_item(ORDER_H3, 3), "`snapshot`"))

    def test_the_no_write_interval_names_both_ways_the_comparison_runs(self):
        sentence = _sentence_with(ORDER_H3, NO_WRITE_PHRASE)
        self.assertEqual(_missing(sentence, ("`compare`", "`worker-return.py`")), [], sentence)

    def test_the_orchestrators_json_documents_go_outside_the_worktree(self):
        sentence = _sentence_with(ORDER_H3, "JSON document")
        self.assertTrue(_has(sentence, "outside the worktree"), sentence)

    def test_the_no_write_statement_is_the_last_item_of_the_order(self):
        self.assertTrue(
            _in_order(ORDER_H3, ("The worker is dispatched", NO_WRITE_PHRASE)), ORDER_H3
        )

    def test_the_snapshot_call_and_the_post_dispatch_comparison_follow_the_order_subsection(self):
        positions = [
            SCOPE_SECTION.index("### " + title)
            for title in (DISPATCH_ORDER_H3, PRECONDITION_H3_PREFIX, SNAPSHOT_H3, POST_DISPATCH_H3)
        ]
        self.assertEqual(positions, sorted(positions))

    def test_the_lead_paragraph_numbers_its_steps_as_post_dispatch_steps(self):
        lead = _norm(SCOPE_SECTION.split("### ", 1)[0])
        self.assertIn("step 3 of the post-dispatch comparison", lead)
        self.assertIn("step 5 of the post-dispatch comparison", lead)

    def test_the_precondition_says_a_precheck_exit_is_not_an_abandoned_dispatch(self):
        flat = _norm(PRECONDITION)
        self.assertIn("Abandoned dispatch", flat)
        self.assertLess(flat.index("Exit `2`"), flat.index("Abandoned dispatch"))
        sentence = _sentence_with(PRECONDITION, "Abandoned dispatch")
        self.assertTrue(_has(sentence, "does not apply"), sentence)

    def test_probe_fires_on_the_commit_before_the_snapshot_order(self):
        forged = (
            "The dispatch-time phase-state write is committed with `commit-docs.sh`. "
            "The orchestrator writes the write-policy document and runs `snapshot`. "
            "`Pre-dispatch verification` runs. The worker is dispatched."
        )
        self.assertFalse(
            _in_order(
                forged,
                ("write-policy document", "`snapshot`", "dispatch-time phase-state write", "`commit-docs.sh`"),
            )
        )


# ---------------------------------------------------------------------------
# AC-2: the other sites cite the order and restate none
# ---------------------------------------------------------------------------


class TestAC2OtherSitesCiteTheOrder(unittest.TestCase):
    """AC-2 (FR6; TS-25)."""

    def test_the_design_step_cites_the_create_spec_dispatch_order(self):
        sentence = _sentence_with(DESIGN_STEP_4, "Dispatch order")
        self.assertEqual(
            _missing(sentence, (CREATE_SPEC_CITATION, "「Scope verification」", "「Dispatch order」")),
            [],
            sentence,
        )

    def test_the_design_step_commits_the_dispatch_time_write_after_the_precheck_and_before_the_pinned_snapshot(self):
        self.assertTrue(
            _in_order(
                DESIGN_STEP_4,
                (
                    "scripts/scope-verify.py",
                    "`snapshot`",
                    "`active_request_id`",
                    "commit-docs.sh",
                    "pinned snapshot",
                    "Pre-dispatch verification",
                    'Task(subagent_type="em-workflow:designer")',
                ),
            ),
            DESIGN_STEP_4,
        )

    def test_the_design_step_writes_the_dispatched_entry_before_the_pinned_snapshot(self):
        self.assertTrue(
            _in_order(
                DESIGN_STEP_4,
                ("`status: dispatched`", "dispatch_digest_inputs", "pinned snapshot"),
            ),
            DESIGN_STEP_4,
        )

    def test_the_design_step_names_the_abandoned_dispatch_for_a_refusal_and_a_mismatch(self):
        self.assertEqual(_missing(DESIGN_STEP_4, ("「Abandoned dispatch」",)), [])
        refused = _sentence_with(DESIGN_STEP_4, "「Abandoned dispatch」", "`failed`")
        self.assertTrue(_has(refused, "`active_request_id`"), refused)
        self.assertGreaterEqual(_squash(DESIGN_STEP_4).count(_squash("「Abandoned dispatch」")), 2)

    def test_create_plan_section_4_cites_the_create_spec_order(self):
        paragraph = _sentence_with(CP_SECTION_4, "Dispatch order")
        self.assertEqual(
            _missing(paragraph, (CREATE_SPEC_CITATION, "Scope verification", "Abandoned dispatch")),
            [],
            paragraph,
        )

    def test_create_plan_section_4_names_the_order_only_in_the_create_spec_order(self):
        sentence = _sentence_with(CP_SECTION_4, "Dispatch order")
        anchors = (
            "precheck",
            "dispatch-time phase-state write",
            "pinned `snapshot`",
            "`Pre-dispatch verification`",
            "`Task`",
        )
        present = [a for a in anchors if _has(sentence, a)]
        self.assertTrue(_in_order(sentence, present), sentence)

    def test_the_interval_statement_is_made_once_and_only_in_create_spec(self):
        self.assertEqual(_squash(_CREATE_SPEC).count(_squash(NO_WRITE_PHRASE)), 1)
        self.assertEqual(_squash(_CREATE_PLAN).count(_squash(NO_WRITE_PHRASE)), 0)
        self.assertEqual(_squash(_DEVELOP).count(_squash(NO_WRITE_PHRASE)), 0)

    def test_neither_site_restates_the_order_as_a_numbered_list(self):
        for label, text in (("design step 4", DESIGN_STEP_4), ("create-plan section 4", CP_SECTION_4)):
            with self.subTest(site=label):
                self.assertNotIn("**Dispatch-time phase-state write.**", text)
                self.assertNotIn("**Snapshot.**", text)

    def test_probe_fires_on_a_site_that_commits_before_the_snapshot(self):
        forged = (
            "`active_request_id` を commit-docs.sh でコミットしてから "
            "`scripts/scope-verify.py` の `snapshot` を実行する。"
        )
        self.assertFalse(
            _in_order(forged, ("scripts/scope-verify.py", "`snapshot`", "`active_request_id`", "commit-docs.sh"))
        )


# ---------------------------------------------------------------------------
# AC-3: the abandoned dispatch
# ---------------------------------------------------------------------------


class TestAC3AbandonedDispatchCreateSpec(unittest.TestCase):
    """AC-3 (FR6, FR7; TS-25): the create-spec section."""

    def test_the_section_has_an_abandoned_dispatch_subsection(self):
        self.assertNotEqual(ABANDONED, "")

    def test_the_subsection_sits_between_the_snapshot_and_the_post_dispatch_comparison(self):
        positions = [
            SCOPE_SECTION.index("### " + title)
            for title in (SNAPSHOT_H3, ABANDONED_H3, POST_DISPATCH_H3)
        ]
        self.assertEqual(positions, sorted(positions))

    def test_the_two_triggers_are_a_snapshot_exit_and_a_verification_mismatch(self):
        sentence = _sentence_with(ABANDONED, "`snapshot`", "`Pre-dispatch verification`", "mismatch")
        for token in ("exits `1` or `2`", "dispatch-time phase-state write was committed", "no worker runs"):
            self.assertTrue(_has(ABANDONED, token), token)
        self.assertTrue(_has(sentence, "`snapshot`"), sentence)

    def test_the_entry_moves_from_dispatched_to_failed(self):
        sentence = _sentence_with(ABANDONED, "`worker_runs`", "`dispatched`", "`failed`")
        self.assertTrue(_in_order(sentence, ("`dispatched`", "`failed`")), sentence)

    def test_active_request_id_is_reset_to_null_and_the_change_is_committed(self):
        sentence = _sentence_with(ABANDONED, "`failed`", "`active_request_id`", "`null`")
        self.assertTrue(_has(sentence, "`commit-docs.sh`"), sentence)

    def test_the_existing_handling_of_the_outcome_applies_unchanged(self):
        sentence = _sentence_with(ABANDONED, "applies unchanged")
        self.assertEqual(
            _missing(sentence, ("abort", "action decision", "new `request_id`")), [], sentence
        )

    def test_the_commit_is_allowed_because_no_comparison_will_run(self):
        sentence = _sentence_with(ABANDONED, "no-write interval")
        self.assertTrue(_has(sentence, "ends"), sentence)

    def test_the_phase_state_document_lists_the_trigger(self):
        self.assertTrue(_has(ABANDONED, "`references/phase-state.md`"))

    def test_the_snapshot_subsection_sends_a_mismatch_to_the_abandoned_dispatch(self):
        sentence = _sentence_with(SNAPSHOT, "mismatch", "Abandoned dispatch")
        flat = _norm(SNAPSHOT)
        self.assertGreater(flat.index(sentence), flat.index("`Pre-dispatch verification`"))

    def test_probe_fires_on_a_subsection_that_leaves_the_run_dispatched(self):
        forged = "When `snapshot` exits `1`, the phase aborts without dispatching."
        self.assertFalse(_has(forged, "`failed`"))


class TestAC3AbandonedDispatchPhaseState(unittest.TestCase):
    """AC-3 (TS-25): `references/phase-state.md`."""

    def test_the_transition_table_still_lists_the_worker_return_row(self):
        rows = [r for r in TRANSITIONS.splitlines() if r.startswith("| `dispatched` |")]
        returned = [r for r in rows if "Worker returns" in r]
        self.assertEqual(len(returned), 1, rows)
        self.assertTrue(_has(returned[0], "`failed`"))

    def test_the_transition_table_names_the_abandoned_dispatch_trigger(self):
        # worker-scope-verify-script/task0020: the table holds a second
        # `dispatched` -> `failed` row for a result that is not adopted
        # (a non-null failure field); this test reads the abandoned-dispatch
        # row, the one that is neither the worker-return row nor that row.
        # git-binding-change-stop/task0004: the table holds a third such row,
        # for a result whose `binding_changed` is true, so that row is left
        # out as well.
        # interrupted-planner-plan-repair/task0003: a fourth such row, for the
        # adoption of an interrupted planner's plan, is left out too.
        rows = [
            r for r in TRANSITIONS.splitlines()
            if r.startswith("| `dispatched` |")
            and "Worker returns" not in r
            and "`validator_failure`" not in r
            and "`binding_changed`" not in r
            and "Adoption of an interrupted planner's plan" not in r
        ]
        self.assertEqual(len(rows), 1, rows)
        row = rows[0]
        self.assertTrue(_has(row, "| `dispatched` | `failed` |"), row)
        self.assertEqual(
            _missing(row, ("`snapshot`", "exits `1` or `2`", "`Pre-dispatch verification`", "mismatch", "Abandoned dispatch")),
            [],
            row,
        )
        self.assertTrue(_has(row, CREATE_SPEC_CITATION), row)

    def test_the_lifecycle_sets_active_request_id_in_the_dispatch_time_write(self):
        self.assertNotEqual(LIFECYCLE, "")
        self.assertTrue(
            _in_order(
                LIFECYCLE,
                (
                    "dispatch-time phase-state write",
                    "after the precheck",
                    "before the pinned `snapshot`",
                    "reset to `null`",
                ),
            ),
            LIFECYCLE,
        )
        self.assertTrue(_has(LIFECYCLE, "Dispatch order"))

    def test_the_lifecycle_names_the_abandoned_dispatch_trigger(self):
        sentence = _sentence_with(LIFECYCLE, "abandoned", "`failed`", "`null`")
        self.assertEqual(
            _missing(sentence, ("`snapshot`", "`Pre-dispatch verification`", "`commit-docs.sh`")), [], sentence
        )

    def test_the_lifecycle_keeps_the_discarded_stale_exception(self):
        self.assertTrue(_has(LIFECYCLE, "discarded_stale"))
        self.assertTrue(_has(LIFECYCLE, "**keeps**"))

    def test_the_phase_state_script_already_permits_the_transition(self):
        # The transition is not new: `phase-state.py` allows `dispatched` to
        # every returned status, `failed` included; the upsert tests exercise
        # it (tests/test_phase_state_upsert.py, ALLOWED_TRANSITIONS). The
        # document only has to name the trigger, so this pins that the table
        # keeps listing `failed` as a target of `dispatched`.
        self.assertTrue(_has(TRANSITIONS, "| `dispatched` | `needs_user_input` / `completed` / `blocked` / `invalid_input` / `stale_input` / `failed` |"))

    def test_probe_fires_on_a_table_without_the_trigger(self):
        forged = "| `dispatched` | `needs_user_input` / `failed` | Worker returns |"
        rows = [r for r in forged.splitlines() if r.startswith("| `dispatched` |") and "Worker returns" not in r]
        self.assertEqual(rows, [])


# ---------------------------------------------------------------------------
# AC-4: the removal step
# ---------------------------------------------------------------------------


def _expand(command, worktree, path):
    return command.replace("{integration worktree}", worktree).replace("{path}", path)


def _guard_verdict(command, batch):
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    proc = subprocess.run(
        [sys.executable, str(GUARD_PATH)],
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


class TestAC4RemovalStep(unittest.TestCase):
    """AC-4 (FR5, FR6; TS-25): the removal kinds `staged` and `retain`."""

    def test_the_removal_step_is_found_with_its_five_kinds(self):
        # worker-scope-verify-script/task0020: the step also defines `unstage`
        # (six kinds); the five kinds this class pins stay as they were.
        self.assertNotEqual(REMOVAL_STEP, "")
        self.assertEqual(
            sorted(REMOVAL_BULLETS),
            ["none", "retain", "staged", "tracked", "unstage", "untracked"],
        )

    def test_staged_removes_the_index_entry_so_the_index_matches_the_pinned_tree(self):
        bullet = _norm(REMOVAL_BULLETS["staged"])
        for token in ("absent from the pinned tree", "index entry", "matches the pinned tree for that path"):
            self.assertIn(token, bullet)

    def test_staged_removes_the_index_entry_before_it_moves_the_file_aside(self):
        self.assertTrue(
            _in_order(REMOVAL_BULLETS["staged"], ("update-index", "`gio trash --`")),
            REMOVAL_BULLETS["staged"],
        )

    def test_staged_checks_the_trash_tool_first_and_removes_nothing_without_it(self):
        bullet = _norm(REMOVAL_BULLETS["staged"])
        self.assertIn("`gio` is unavailable", bullet)
        self.assertIn("do not remove or move anything", bullet)
        self.assertIn("abort the phase", bullet)
        self.assertIn("as for `untracked`", bullet)
        self.assertLess(bullet.index("`gio` is unavailable"), bullet.index("update-index"))

    def test_retain_moves_removes_and_restores_nothing(self):
        bullet = _norm(REMOVAL_BULLETS["retain"])
        for token in ("ignored", "may predate the dispatch", "nothing"):
            self.assertIn(token, bullet)
        for verb in ("moved", "removed", "restored"):
            self.assertIn(verb, bullet)

    def test_retain_is_listed_in_the_abort_report(self):
        bullet = _norm(REMOVAL_BULLETS["retain"])
        self.assertIn("abort report", bullet)
        self.assertIn("possibly predating the dispatch", bullet)

    def test_the_existing_kinds_keep_their_handling(self):
        step = _norm(REMOVAL_STEP)
        self.assertRegex(step, r"`tracked`: restore both the index and the working tree from the snapshot's blob")
        self.assertRegex(step, r"`untracked`: move \S+ aside with `gio trash --`")
        self.assertIn("do not delete or move anything", step)
        self.assertRegex(step, r"`none`: nothing in the worktree to undo")

    def test_the_step_names_at_least_the_one_git_command_of_the_staged_kind(self):
        spans = _git_spans(REMOVAL_STEP)
        self.assertEqual(
            [s for s in spans if " update-index " in s],
            ["git -C {integration worktree} update-index --force-remove -- {path}"],
            spans,
        )

    def test_every_git_command_of_the_step_passes_the_destructive_guard(self):
        spans = _git_spans(REMOVAL_STEP)
        self.assertGreaterEqual(len(spans), 1)
        worktree = "/home/user/.claude/worktrees/em-workflow/some-feature/integration"
        for raw in spans:
            expanded = _expand(raw, worktree, "feature-docs/some-feature/NEW.md")
            self.assertNotIn("{", expanded, raw)
            for batch in (False, True):
                with self.subTest(command=expanded, batch=batch):
                    self.assertNotIn(_guard_verdict(expanded, batch), ("deny", "ask"))
                    self.assertFalse(_guard_verdict(expanded, batch).startswith("(exit"))

    def test_no_command_of_the_step_carries_a_forced_flag(self):
        for raw in _git_spans(REMOVAL_STEP):
            words = shlex.split(raw)
            for forced in ("-f", "-ff", "--force", "-D", "-M"):
                self.assertNotIn(forced, words, raw)

    def test_the_step_names_no_recursive_delete(self):
        self.assertNotRegex(REMOVAL_STEP, r"\brm\s+-")

    def test_the_documented_staged_command_removes_only_the_index_entry(self):
        (raw,) = [s for s in _git_spans(REMOVAL_STEP) if " update-index " in s]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@example.invalid",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@example.invalid",
        )

        def git(worktree, *args):
            return subprocess.run(
                ["git", "-C", worktree, *args],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            ).stdout

        with tempfile.TemporaryDirectory() as tmp:
            worktree = os.path.join(tmp, "wt")
            os.makedirs(worktree)
            git(worktree, "init", "-q")
            Path(worktree, "kept.txt").write_text("kept\n", encoding="utf-8")
            git(worktree, "add", "--", "kept.txt")
            git(worktree, "commit", "-q", "-m", "init")
            rel = "feature-docs/f/NEW.md"
            target = Path(worktree, rel)
            target.parent.mkdir(parents=True)
            target.write_text("staged\n", encoding="utf-8")
            git(worktree, "add", "--", rel)
            target.write_text("staged then edited\n", encoding="utf-8")
            self.assertIn(rel, git(worktree, "ls-files").splitlines())

            # Check the document's command against the expected form before
            # running anything, then run a fixed argv built from the temporary
            # repository and the target file, never the document's own words.
            self.assertEqual(
                raw,
                "git -C {integration worktree} update-index --force-remove -- {path}",
            )
            words = ["git", "-C", worktree, "update-index", "--force-remove", "--", rel]
            subprocess.run(words, capture_output=True, text=True, env=env, check=True)

            self.assertNotIn(rel, git(worktree, "ls-files").splitlines())
            self.assertIn("kept.txt", git(worktree, "ls-files").splitlines())
            self.assertEqual(target.read_text(encoding="utf-8"), "staged then edited\n")
            self.assertEqual(git(worktree, "status", "--porcelain", "-uall").strip(), "?? " + rel)

    def test_probe_fires_on_a_step_without_the_new_kinds(self):
        forged = (
            "3. **Remove any violation**\n"
            "   - `tracked`: restore.\n"
            "   - `untracked`: move it aside with `gio trash --`.\n"
            "   - `none`: nothing.\n"
        )
        self.assertEqual(sorted(_removal_bullets(forged)), ["none", "tracked", "untracked"])

    def test_probe_fires_on_a_forced_flag(self):
        words = shlex.split("git -C x rm -f -- y")
        self.assertIn("-f", words)


# ---------------------------------------------------------------------------
# AC-5: the anchors and citations D5 keeps
# ---------------------------------------------------------------------------


class TestAC5KeptAnchors(unittest.TestCase):
    """AC-5 (NFR5; TS-16)."""

    def test_the_scope_verification_heading_and_its_subsections_stay(self):
        titles = [t for _i, lvl, t in _headings(SCOPE_SECTION) if lvl == 3]
        for expected in (
            PRECONDITION_H3_PREFIX,
            EXCLUSIVITY_H3,
            CONTAINMENT_H3,
            SNAPSHOT_H3,
            POST_DISPATCH_H3,
        ):
            self.assertTrue(any(t.startswith(expected) for t in titles), expected)

    def test_the_five_post_dispatch_steps_and_the_reset_literal_stay(self):
        # worker-scope-verify-script/task0020 (D6): the Stale handling step
        # keeps its place as step 5 but syncs through
        # `scripts/integration-refresh.py` instead of its reset literal.
        labels = [
            label.rstrip(".:")
            for label in re.findall(r"^\d+\. \*\*(.+?)\*\*", POST_DISPATCH, re.MULTILINE)
        ]
        self.assertEqual(
            labels,
            [
                "Compute the worker's change set",
                "Judge permitted scope",
                "Remove any violation",
                "Evaluate whether HEAD moved",
                "Stale handling",
            ],
        )
        self.assertTrue(_has(POST_DISPATCH, "scripts/integration-refresh.py"))
        self.assertFalse(_has(POST_DISPATCH, "reset --hard em-workflow/{feature}/integration"))

    def test_the_digest_owner_citations_stay_at_every_dispatch_site(self):
        self.assertEqual(
            _missing(
                CP_SECTION_4,
                ("references/artifact-digest.md", "Pre-dispatch verification"),
            ),
            [],
        )
        self.assertEqual(
            _missing(
                DESIGN_BRANCH,
                ("references/artifact-digest.md", "Pre-dispatch verification", "Layer 5 recording"),
            ),
            [],
        )
        self.assertTrue(_has(SNAPSHOT, "`Pre-dispatch verification`"))
        self.assertTrue(_has(SNAPSHOT, "`references/artifact-digest.md`"))

    def test_rule_r1_is_still_cited_at_the_return_sites(self):
        step5 = _numbered_item(DESIGN_BRANCH, 5)
        self.assertEqual(
            _missing(
                step5,
                ("references/contracts/worker-envelope.md", "Rule R1", "Recomputation and comparison timing"),
            ),
            [],
        )

    def test_dispatch_digest_wiring_passes_on_the_real_repository(self):
        result = _load_checker().check_dispatch_digest_wiring(str(REPO_ROOT))
        self.assertTrue(result.passed, result.offenders)


if __name__ == "__main__":
    unittest.main()
