"""Document tests for worker-scope-verify-script/task0020 (TS-33): a result of a
worker dispatch that is not adopted leaves the integration worktree at the
pinned state.

The orchestrator procedure undoes the `violations` and the `rollback` entries
of a result that is `stale`, `scope_violation` or carries a non-null failure
field, through the one removal step of the create-spec "Scope verification"
section. That step defines `unstage`, checks every parent segment before it
touches the working tree, and ends the phase at a `retain` or `unstage`. A
failure-field result moves its run to `failed`; a `stale` result follows the
Artifact-commit exit-4 recovery of `references/phase-state.md`, which records
`discarded_stale` before any re-dispatch.

Covers task0020's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0020.md):

- AC-1: the removal step defines `unstage`; a `retain` or `unstage` ends the
  phase without stale handling.
- AC-2 (TM-2): the parent check precedes any working-tree removal; a failed
  check removes and restores nothing and leaves the index unchanged.
- AC-3: create-spec, create-plan section 8 and design step 5 remove both the
  violations and the `rollback` entries for `stale`, `scope_violation` and a
  non-null failure field.
- AC-4: section 8 and design step 5 (and create-spec step 4) move the run to
  `failed` for a failure field; `references/phase-state.md` names the trigger.
- AC-5: the Stale handling step cites the Artifact-commit exit-4 recovery order
  with `integration-refresh.py` and records `discarded_stale` before any
  re-dispatch; `references/phase-state.md` names the return-time stale trigger.
- AC-6: the kept anchors and citations are present and the dispatch-site wiring
  check passes. The guard check of every git command the edited steps name is
  `tests/test_protocol_git_ops_pass_destructive_guard.py`.

Method: slice the documents by heading, list item or bullet; pin the presence
and the relative position of anchor tokens in the slice (whitespace removed and
lowercased, so a line wrap never matters), never a whole sentence or a
line-break position. The module reads the four documents and the invariant
checker; it never reads a script's judgment. Every absence or order matcher has
a forged-text case showing that it fires. Standard library only.
"""

import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

CREATE_SPEC_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
CHECKER_PATH = PLUGIN_ROOT / "scripts" / "check-plugin-invariants.py"

STEP_3_START = "3. **Remove any violation**"
STEP_4_START = "4. **Evaluate whether HEAD moved**"
STEP_5_START = "5. **Stale handling**:"
CLOSING_START = "Running step 1 before evaluating"

CREATE_SPEC_CITATION = "references/phases/create-spec-phase.md"
RECOVERY_NAME = "Artifact-commit exit-4 recovery"
FAILURE_FIELDS = ("`validator_failure`", "`artifact_validation_failure`")
REMOVAL_KINDS = ["none", "retain", "staged", "tracked", "unstage", "untracked"]

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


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


def _between(text, start_anchor, end_anchor):
    """The text from `start_anchor` up to (not including) `end_anchor`; both
    must occur, in that order."""
    start = text.find(start_anchor)
    if start == -1:
        raise AssertionError(f"anchor not found: {start_anchor!r}")
    end = text.find(end_anchor, start + len(start_anchor))
    if end == -1:
        raise AssertionError(f"anchor not found after {start_anchor!r}: {end_anchor!r}")
    return text[start:end]


def _sentences(text):
    """Sentences of the whitespace-normalized text."""
    return [s for s in re.split(r"。|(?<=[.!?])\s+", _norm(text)) if s.strip()]


def _sentence_with(text, *tokens):
    """The first sentence that contains every one of `tokens`."""
    for sentence in _sentences(text):
        if all(_has(sentence, t) for t in tokens):
            return sentence
    raise AssertionError(f"no sentence contains all of {tokens!r}")


def _has_sentence_with(text, *tokens):
    try:
        _sentence_with(text, *tokens)
    except AssertionError:
        return False
    return True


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


def _paragraph_starting(text, start):
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    hits = [p for p in paragraphs if _norm(p).startswith(_norm(start))]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one paragraph starting {start!r}, found {len(hits)}"
        )
    return hits[0]


def _table_rows(text):
    """The cells of every table row of `text`."""
    rows = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def _load_checker():
    spec = importlib.util.spec_from_file_location(
        "_check_plugin_invariants_for_scope_verify_rollback", CHECKER_PATH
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

SCOPE_SECTION = _section(_CREATE_SPEC, "Scope verification", 2)
POST_DISPATCH = _section(SCOPE_SECTION, "Post-dispatch comparison", 3)
STEP_3 = _between(POST_DISPATCH, STEP_3_START, STEP_4_START)
STEP_4 = _between(POST_DISPATCH, STEP_4_START, STEP_5_START)
STEP_5 = _between(POST_DISPATCH, STEP_5_START, CLOSING_START)
BULLETS = _removal_bullets(STEP_3)

CP_SECTION_8 = _section(_CREATE_PLAN, "8. Validation", 2)
DESIGN_BRANCH = _section(_DEVELOP, "design ステップ分岐", 3)
DESIGN_STEP_5 = _numbered_item(DESIGN_BRANCH, 5)

TRANSITIONS = _section(_PHASE_STATE, "worker_runs[].status transitions", 3)
LIFECYCLE = _section(_PHASE_STATE, "active_request_id lifecycle", 3)


# ---------------------------------------------------------------------------
# Matcher self-tests (each order or absence matcher has a forged-text case)
# ---------------------------------------------------------------------------


class TestMatchersFireOnForgedText(unittest.TestCase):
    def test_in_order_rejects_a_swapped_pair_and_ignores_a_line_wrap(self):
        self.assertTrue(_in_order("al\npha then be\nta", ("alpha", "beta")))
        self.assertFalse(_in_order("beta then alpha", ("alpha", "beta")))
        self.assertFalse(_in_order("alpha only", ("alpha", "beta")))

    def test_between_requires_both_anchors_in_order(self):
        self.assertEqual(_between("a START b END c", "START", "END"), "START b ")
        with self.assertRaises(AssertionError):
            _between("a END b START c", "START", "END")

    def test_removal_bullet_parser_splits_values_and_stops_at_a_blank_line(self):
        step = (
            "3. **Remove**\n"
            "   - `tracked`: restore\n"
            "     it.\n"
            "   - `unstage`: remove the entry.\n"
            "\n"
            "   A `retain` or `unstage`, later.\n"
        )
        bullets = _removal_bullets(step)
        self.assertEqual(sorted(bullets), ["tracked", "unstage"])
        self.assertIn("it.", bullets["tracked"])
        self.assertNotIn("later", bullets["unstage"])

    def test_sentence_finder_does_not_match_across_sentences(self):
        text = "The `stale` result is removed. Then the `rollback` entries go."
        self.assertFalse(_has_sentence_with(text, "`stale`", "`rollback`"))
        self.assertTrue(_has_sentence_with(text, "`rollback`", "entries"))

    def test_table_rows_reads_the_cells(self):
        rows = _table_rows("| a | b |\n|---|---|\n| `x` | `y` |\n")
        self.assertEqual(rows[-1], ["`x`", "`y`"])

    def test_paragraph_finder_requires_exactly_one_paragraph(self):
        text = "**Alpha.** one\n\n**Beta.** two\n"
        self.assertIn("one", _paragraph_starting(text, "**Alpha.**"))
        with self.assertRaises(AssertionError):
            _paragraph_starting(text, "**Gamma.**")


# ---------------------------------------------------------------------------
# AC-1: the removal step defines `unstage`
# ---------------------------------------------------------------------------


class TestAC1UnstageAndTheEndOfThePhase(unittest.TestCase):
    """AC-1 (FR5, FR6; TS-33)."""

    def test_the_removal_step_defines_every_removal_kind_once(self):
        self.assertEqual(sorted(BULLETS), REMOVAL_KINDS)

    def test_unstage_removes_only_the_index_entry(self):
        bullet = _norm(BULLETS["unstage"])
        for token in (
            "absent from the pinned tree",
            "index entry",
            "matches the pinned tree for that path",
        ):
            self.assertIn(token, bullet)
        self.assertIn("only", bullet)

    def test_unstage_moves_removes_and_restores_nothing_in_the_working_tree(self):
        bullet = _norm(BULLETS["unstage"])
        self.assertIn("nothing in the working tree is moved, removed or restored", bullet)

    def test_unstage_is_listed_in_the_abort_report(self):
        self.assertIn("abort report", _norm(BULLETS["unstage"]))

    def test_unstage_names_both_causes_an_index_entry_is_left_in_place(self):
        bullet = _norm(BULLETS["unstage"])
        self.assertIn("ignored", bullet)
        self.assertIn("symlink", bullet)

    def test_a_retain_or_unstage_ends_the_phase_after_the_step_without_stale_handling(self):
        sentence = _sentence_with(STEP_3, "`retain`", "`unstage`", "ends the phase")
        self.assertTrue(_in_order(sentence, ("ends the phase", "stale handling")), sentence)
        self.assertTrue(_has(sentence, "after this step"), sentence)
        self.assertTrue(_has(sentence, "no stale handling"), sentence)

    def test_the_end_of_the_phase_holds_even_when_head_moved(self):
        sentence = _sentence_with(STEP_3, "`retain`", "`unstage`", "ends the phase")
        self.assertTrue(_has(sentence, "even when HEAD moved"), sentence)

    def test_the_paths_of_a_retain_or_unstage_item_are_reported(self):
        self.assertTrue(
            _has_sentence_with(STEP_3, "`retain`", "`unstage`", "reported"),
            "no sentence reports the paths of a `retain` or `unstage` item",
        )

    def test_the_existing_kinds_and_the_quoting_rule_stay(self):
        step = _norm(STEP_3)
        self.assertIn("**Path quoting rule (mandatory).**", step)
        self.assertRegex(step, r"`tracked`: restore both the index and the working tree")
        self.assertRegex(step, r"`untracked`: move \S+ aside with `gio trash --`")
        self.assertIn("`gio` is unavailable", step)
        self.assertRegex(step, r"`none`: nothing in the worktree to undo")

    def test_the_unstage_matchers_fire_on_a_step_without_the_kind(self):
        forged = (
            "3. **Remove any violation** — x.\n"
            "   - `tracked`: restore.\n"
            "   - `retain`: nothing is moved.\n"
        )
        self.assertNotIn("unstage", _removal_bullets(forged))
        self.assertFalse(_has_sentence_with(forged, "`retain`", "`unstage`", "ends the phase"))


# ---------------------------------------------------------------------------
# AC-2 (TM-2): the parent check
# ---------------------------------------------------------------------------


class TestAC2ParentCheck(unittest.TestCase):
    """AC-2 (TM-2, FR5; TS-33)."""

    @classmethod
    def setUpClass(cls):
        cls.paragraph = _paragraph_starting(STEP_3, "**Parent check")

    def test_the_check_reads_every_directory_segment_without_following_links(self):
        for token in (
            "every directory segment",
            "verified integration worktree root",
            "without following links",
            "real directory",
        ):
            self.assertTrue(_has(self.paragraph, token), f"{token!r} missing")

    def test_the_check_runs_before_any_removal_that_touches_the_working_tree(self):
        self.assertTrue(
            _has(self.paragraph, "before any removal that touches the working tree"),
            self.paragraph,
        )
        for kind in ("`tracked`", "`untracked`", "`staged`"):
            self.assertTrue(_has(self.paragraph, kind), kind)

    def test_the_check_stands_before_the_first_removal_kind_of_the_step(self):
        step = _norm(STEP_3)
        check = step.index("**Parent check")
        for kind in ("`tracked`: restore", "`untracked`: move", "`staged`: the path"):
            self.assertLess(check, step.index(kind), kind)

    def test_a_failed_check_removes_and_restores_nothing_for_any_path(self):
        self.assertTrue(
            _has(self.paragraph, "nothing is removed or restored for any path"),
            self.paragraph,
        )

    def test_a_failed_check_leaves_the_index_unchanged_lists_the_paths_and_stops(self):
        self.assertTrue(_has(self.paragraph, "the index is not changed"), self.paragraph)
        self.assertTrue(_has(self.paragraph, "listed"), self.paragraph)
        self.assertTrue(_has(self.paragraph, "the phase stops"), self.paragraph)

    def test_the_failed_check_effects_come_after_the_condition(self):
        self.assertTrue(
            _in_order(
                self.paragraph,
                ("If any path fails", "nothing is removed or restored", "the index is not changed"),
            ),
            self.paragraph,
        )

    def test_the_parent_check_matchers_fire_on_a_paragraph_without_the_rule(self):
        forged = "**Parent check.** Each path is looked at once; the phase stops."
        self.assertFalse(_has(forged, "without following links"))
        self.assertFalse(_has(forged, "nothing is removed or restored for any path"))
        self.assertFalse(_has(forged, "the index is not changed"))


# ---------------------------------------------------------------------------
# AC-3: both lists are undone for every result that is not adopted
# ---------------------------------------------------------------------------


class TestAC3ViolationsAndRollbackAreUndone(unittest.TestCase):
    """AC-3 (FR5, FR6; TS-33)."""

    def test_create_spec_step_3_takes_the_violations_and_the_rollback_entries(self):
        sentence = _sentence_with(STEP_3, "`{path, removal}`", "`violations`", "`rollback`")
        self.assertTrue(_has(sentence, "not adopted"), sentence)

    def test_create_spec_step_3_handles_a_rollback_entry_like_a_violation(self):
        sentence = _sentence_with(STEP_3, "`rollback`", "like", "violation")
        self.assertTrue(sentence)

    def test_create_spec_step_3_removes_nothing_of_an_adopted_result(self):
        self.assertTrue(
            _has_sentence_with(STEP_3, "adopted", "no violation", "`head_moved`", "failure field"),
            "step 3 does not say which result is adopted",
        )

    def test_create_spec_step_3_removes_both_lists_before_stale_handling_when_head_moved(self):
        sentence = _sentence_with(STEP_3, "HEAD moved", "removed here", "stale handling")
        self.assertTrue(_has(sentence, "`rollback`"), sentence)
        self.assertTrue(_in_order(sentence, ("`rollback`", "removed here", "stale handling")), sentence)

    def test_create_spec_step_4_names_the_three_outcomes_and_both_lists(self):
        for outcome in ("`scope_violation`", "`stale`", FAILURE_FIELDS[0]):
            sentence = _sentence_with(STEP_4, outcome, "`rollback`")
            self.assertTrue(_has(sentence, "violations"), f"{outcome}: {sentence}")

    def test_create_spec_step_4_keeps_the_abort_after_the_removal(self):
        self.assertIn("aborts after step 3's removal", _norm(STEP_4))

    def test_section_8_stale_removes_violations_and_rollback_then_runs_stale_handling(self):
        sentence = _sentence_with(CP_SECTION_8, "`stale`", "violations", "stale handling")
        self.assertTrue(_has(sentence, "`rollback`"), sentence)
        self.assertTrue(_in_order(sentence, ("removes", "`rollback`", "stale handling")), sentence)
        self.assertTrue(_has(sentence, CREATE_SPEC_CITATION), sentence)

    def test_section_8_scope_violation_removes_violations_and_rollback_then_aborts(self):
        sentence = _sentence_with(CP_SECTION_8, "`scope_violation`", "violations", "abort")
        self.assertTrue(_in_order(sentence, ("removes", "`rollback`", "abort")), sentence)

    def test_section_8_a_failure_field_removes_violations_and_rollback(self):
        sentence = _sentence_with(CP_SECTION_8, *FAILURE_FIELDS, "violations")
        self.assertTrue(_in_order(sentence, ("removes", "`rollback`", "`failed`")), sentence)

    def test_section_8_names_the_removal_step_that_does_the_removal(self):
        self.assertTrue(
            _has_sentence_with(CP_SECTION_8, "removal step", CREATE_SPEC_CITATION),
            "section 8 does not name the shared removal step",
        )

    def test_section_8_states_that_a_retain_or_unstage_ends_the_phase_without_stale_handling(self):
        sentence = _sentence_with(CP_SECTION_8, "`retain`", "`unstage`", "ends the phase")
        self.assertTrue(_in_order(sentence, ("ends the phase", "stale handling")), sentence)

    def test_design_step_5_stale_removes_violations_and_rollback_then_runs_stale_handling(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`stale`", "除去", "stale handling")
        self.assertTrue(_has(sentence, "`rollback`"), sentence)
        self.assertTrue(_in_order(sentence, ("`rollback`", "除去", "stale handling")), sentence)
        self.assertTrue(_has(sentence, CREATE_SPEC_CITATION), sentence)

    def test_design_step_5_scope_violation_removes_violations_and_rollback_then_aborts(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`scope_violation`", "除去", "中止")
        self.assertTrue(_in_order(sentence, ("`rollback`", "除去", "中止")), sentence)

    def test_design_step_5_a_failure_field_removes_violations_and_rollback(self):
        sentence = _sentence_with(DESIGN_STEP_5, *FAILURE_FIELDS, "除去")
        self.assertTrue(_in_order(sentence, ("`rollback`", "除去", "`failed`")), sentence)

    def test_design_step_5_ends_the_phase_at_a_retain_or_unstage(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`retain`", "`unstage`", "stale handling", "中止")
        self.assertTrue(sentence)

    def test_the_rollback_matchers_fire_on_the_text_before_this_task(self):
        before_section_8 = (
            "- `stale`: the orchestrator removes any returned violations, each by its "
            "`removal` value, then runs the stale handling of "
            "`references/phases/create-spec-phase.md` (\"Scope verification\")."
        )
        sentence = _sentence_with(before_section_8, "`stale`", "violations", "stale handling")
        self.assertFalse(_has(sentence, "`rollback`"))
        before_design = (
            "`stale` なら、返された violations を、それぞれの `removal` に従って除去してから、"
            "scope verification が定める stale handling に従う。"
        )
        self.assertFalse(_has(before_design, "`rollback`"))


# ---------------------------------------------------------------------------
# AC-4: a failure field moves the run to `failed`
# ---------------------------------------------------------------------------


class TestAC4FailureFieldMovesTheRunToFailed(unittest.TestCase):
    """AC-4 (FR6, FR7; TS-33)."""

    def test_section_8_moves_the_run_to_failed_resets_the_id_and_commits(self):
        sentence = _sentence_with(
            CP_SECTION_8, *FAILURE_FIELDS, "`failed`", "`active_request_id`", "`commit-docs.sh`"
        )
        self.assertTrue(_in_order(sentence, ("`failed`", "`active_request_id`", "`commit-docs.sh`")), sentence)
        self.assertTrue(_has(sentence, "`worker_runs`"), sentence)

    def test_section_8_then_handles_the_result_like_any_failed_planner_result(self):
        sentence = _sentence_with(CP_SECTION_8, *FAILURE_FIELDS, "failed planner result")
        self.assertTrue(_in_order(sentence, ("`commit-docs.sh`", "failed planner result")), sentence)

    def test_design_step_5_moves_the_run_to_failed_resets_the_id_and_commits(self):
        sentence = _sentence_with(
            DESIGN_STEP_5, *FAILURE_FIELDS, "`failed`", "`active_request_id`", "`commit-docs.sh`"
        )
        self.assertTrue(_in_order(sentence, ("`failed`", "`active_request_id`", "`commit-docs.sh`")), sentence)
        self.assertTrue(_has(sentence, "`worker_runs`"), sentence)

    def test_design_step_5_then_handles_the_result_like_section_8(self):
        sentence = _sentence_with(DESIGN_STEP_5, *FAILURE_FIELDS, "section 8")
        self.assertTrue(_in_order(sentence, ("`commit-docs.sh`", "section 8")), sentence)

    def test_create_spec_step_4_states_the_same_transition(self):
        sentence = _sentence_with(
            STEP_4, FAILURE_FIELDS[0], "`failed`", "`active_request_id`", "`commit-docs.sh`"
        )
        self.assertTrue(_in_order(sentence, ("`rollback`", "`failed`", "`commit-docs.sh`")), sentence)

    def test_the_removal_comes_before_the_commit_at_every_site(self):
        for name, text in (("section 8", CP_SECTION_8), ("step 4", STEP_4)):
            sentence = _sentence_with(text, FAILURE_FIELDS[0], "`commit-docs.sh`")
            self.assertTrue(_in_order(sentence, ("`rollback`", "`commit-docs.sh`")), f"{name}: {sentence}")

    def test_the_transition_table_names_the_failure_field_trigger(self):
        rows = [r for r in _table_rows(TRANSITIONS) if len(r) == 3]
        hits = [
            r for r in rows
            if r[0] == "`dispatched`" and r[1] == "`failed`" and all(_has(r[2], t) for t in FAILURE_FIELDS)
        ]
        self.assertEqual(len(hits), 1, rows)
        self.assertTrue(_has(hits[0][2], "not null"), hits[0])

    def test_the_lifecycle_names_the_failure_field_trigger(self):
        sentence = _sentence_with(
            LIFECYCLE, *FAILURE_FIELDS, "`failed`", "`active_request_id`", "`null`", "`commit-docs.sh`"
        )
        self.assertTrue(sentence)

    def test_the_failed_transition_matchers_fire_on_the_lifecycle_before_this_task(self):
        before = (
            "A run abandoned after that commit, because `snapshot` exits `1` or `2` "
            "moves to `failed` and resets `active_request_id` to `null` in one "
            "`commit-docs.sh` commit."
        )
        self.assertFalse(_has_sentence_with(before, *FAILURE_FIELDS))


# ---------------------------------------------------------------------------
# AC-5: the Stale handling step follows the Artifact-commit exit-4 recovery
# ---------------------------------------------------------------------------


class TestAC5StaleHandling(unittest.TestCase):
    """AC-5 (FR6, FR7; TS-33)."""

    def test_the_step_cites_the_recovery_of_phase_state(self):
        self.assertEqual(
            _missing(STEP_5, (RECOVERY_NAME, "references/phase-state.md", "fixed order")), []
        )

    def test_the_step_takes_the_return_time_stale_verdict_as_the_trigger(self):
        sentence = _sentence_with(STEP_5, RECOVERY_NAME, "return-time", "`stale`", "trigger")
        self.assertTrue(sentence)

    def test_the_step_syncs_through_the_refresh_script(self):
        self.assertTrue(_has(STEP_5, "scripts/integration-refresh.py"))
        self.assertTrue(
            _has(STEP_5, "`python3 {refresh_script} --feature {feature} --project-root {project_root}`"),
            STEP_5,
        )

    def test_the_step_records_discarded_stale_and_the_counter_in_one_commit_before_re_dispatch(self):
        sentence = _sentence_with(STEP_5, "`discarded_stale`", "counter", "one", "before any re-dispatch")
        self.assertTrue(_has(sentence, "`commit-docs.sh`"), sentence)

    def test_the_order_is_sync_then_record_then_recompute_then_re_dispatch(self):
        self.assertTrue(
            _in_order(
                STEP_5,
                (
                    "scripts/integration-refresh.py",
                    "`discarded_stale`",
                    "Recompute `input_digest` and `write_policy`",
                    "Re-dispatch under a new `request_id`",
                ),
            ),
            STEP_5,
        )

    def test_the_step_discards_the_output_and_keeps_the_new_request_id_wording(self):
        step = _norm(STEP_5)
        self.assertIn("Discard the worker's output even if it was not in violation", step)
        self.assertIn("Re-dispatch under a new `request_id`", step)
        self.assertIn("Recompute `input_digest` and `write_policy`", step)

    def test_the_step_holds_no_reset_literal_and_names_no_integration_branch_target(self):
        self.assertNotIn("reset --hard", _norm(STEP_5))
        self.assertNotIn("em-workflow/{feature}/integration", _norm(STEP_5))

    def test_the_step_does_not_restate_the_recovery_counter_or_cap(self):
        flat = _norm(STEP_5)
        self.assertNotIn("stale_redispatch_count", flat)
        self.assertNotIn("Consecutive retry limit", flat)

    def test_the_stale_matchers_fire_on_the_reset_literal_text_before_this_task(self):
        before = (
            "5. **Stale handling**:\n"
            "   - Discard the worker's output even if it was not in violation.\n"
            "   - `git -C {integration worktree} reset --hard\n"
            "     em-workflow/{feature}/integration` to resync to the latest tip.\n"
            "   - Recompute `input_digest` and `write_policy`.\n"
            "   - Re-dispatch under a new `request_id`.\n"
        )
        self.assertIn("reset --hard", _norm(before))
        self.assertFalse(_has(before, "scripts/integration-refresh.py"))
        self.assertFalse(_has(before, "`discarded_stale`"))

    def test_the_transition_table_names_the_return_time_stale_trigger(self):
        rows = [r for r in _table_rows(TRANSITIONS) if len(r) == 3]
        hits = [r for r in rows if "`discarded_stale`" in r[1]]
        self.assertEqual(len(hits), 1, rows)
        trigger = hits[0][2]
        for token in ("Artifact-commit exit 4", "return-time", "`stale`", "verdict"):
            self.assertTrue(_has(trigger, token), f"{token!r} missing: {trigger}")

    def test_the_lifecycle_exception_covers_the_return_time_stale_trigger(self):
        paragraph = _paragraph_starting(LIFECYCLE, "**Exception**")
        for token in ("`discarded_stale`", "keeps", "`active_request_id`", "return-time", "`stale`"):
            self.assertTrue(_has(paragraph, token), f"{token!r} missing: {paragraph}")

    def test_the_recovery_itself_is_kept(self):
        recovery = _section(_PHASE_STATE, RECOVERY_NAME, 3)
        self.assertTrue(
            _in_order(
                recovery,
                (
                    "Sync to the latest tip",
                    "Update the discarded `request_id`'s",
                    "Recompute `input_digest`",
                    "Update `active_request_id` to a new `request_id` and re-dispatch",
                ),
            )
        )

    def test_section_8_and_design_step_5_send_a_stale_result_to_the_create_spec_stale_handling(self):
        self.assertTrue(
            _has_sentence_with(CP_SECTION_8, "`stale`", "stale handling", CREATE_SPEC_CITATION)
        )
        self.assertTrue(
            _has_sentence_with(DESIGN_STEP_5, "`stale`", "stale handling", CREATE_SPEC_CITATION)
        )


# ---------------------------------------------------------------------------
# AC-6: the anchors and citations the plan keeps
# ---------------------------------------------------------------------------


class TestAC6KeptAnchors(unittest.TestCase):
    """AC-6 (NFR5; TS-16, TS-25)."""

    def test_the_five_post_dispatch_steps_keep_their_labels_and_order(self):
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

    def test_the_closing_paragraph_and_the_exclusivity_subsection_stay(self):
        self.assertIn(CLOSING_START, POST_DISPATCH)
        titles = [t for _i, lvl, t in _headings(SCOPE_SECTION) if lvl == 3]
        self.assertTrue(any(t.startswith("Exclusivity assumption (normative)") for t in titles))

    def test_compare_output_names_the_rollback_member(self):
        step_1 = _between(POST_DISPATCH, "1. **Compute the worker's change set**", "2. **Judge permitted scope.**")
        self.assertTrue(_has(step_1, "`rollback`"), step_1)

    def test_every_dispatch_site_keeps_its_digest_owner_citations(self):
        self.assertEqual(
            _missing(
                _section(_CREATE_PLAN, "4. Planner dispatch", 2),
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
        self.assertEqual(
            _missing(
                DESIGN_STEP_5,
                ("references/contracts/worker-envelope.md", "Rule R1", "Recomputation and comparison timing"),
            ),
            [],
        )

    def test_dispatch_digest_wiring_passes_on_the_real_repository(self):
        result = _load_checker().check_dispatch_digest_wiring(str(REPO_ROOT))
        self.assertTrue(result.passed, result.offenders)


if __name__ == "__main__":
    unittest.main()
