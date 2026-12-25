"""Document tests for worker-scope-verify-script/task0019 (TS-32, TS-25,
TS-16): the dispatch order runs a read-only `snapshot` precheck before the
orchestrator writes or commits anything, so the dispatch-time phase-state
commit can never sweep uncommitted leftovers into the pinned baseline, and a
refusal leaves the worktree and the phase-state exactly as they were.

Covers task0019's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0019.md):

- AC-1: the create-spec dispatch order states, in this order, the read-only
  `snapshot` precheck, the committed dispatch-time phase-state write, the
  pinned `snapshot`, `Pre-dispatch verification` and the dispatch.
- AC-2: a precheck exit 1 or 2 aborts with nothing written or committed and no
  run entry, and the dispatch-time write follows a passing precheck with
  nothing written in between.
- AC-3: "Abandoned dispatch" and `references/phase-state.md` name only the
  pinned `snapshot` exit 1 or 2 and the `Pre-dispatch verification` mismatch
  as its triggers, and the lifecycle states that the dispatch-time write is
  committed after the precheck and before the pinned snapshot.
- AC-4: design step 4 and create-plan section 4 cite that order; no text of
  either states the dispatch-time commit before the clean check.
- AC-5: the no-write interval starts at the pinned snapshot.
- AC-6: the kept anchors and citations are present and the plugin invariants
  dispatch-site wiring check passes.

Method: slice the documents by heading or numbered item; pin order by the
relative position of anchor tokens in the slice (whitespace removed and
lowercased, so a line wrap never matters), never by a whole sentence or a
line-break position. The module reads the create-spec, create-plan, develop
skill and phase-state documents and the invariant checker, and never reads
`scope-verify.py`. Every absence or order matcher has a forged-text case
showing that it fires. Standard library only.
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

# The six labels of the dispatch order, in order.
ORDER_LABELS = (
    "Precheck.",
    "Dispatch-time phase-state write.",
    "Pinned snapshot.",
    "Pre-dispatch verification.",
    "Dispatch.",
    "No writes in the worktree.",
)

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


def _h3_or_empty(section, title_start):
    """The level-3 slice, or an empty string when the heading is absent, so
    that each test fails on its own rather than the import."""
    try:
        return _section(section, title_start, 3)
    except AssertionError:
        return ""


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
    unindented non-blank line; an empty string when there is none."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^{number}\.\s", line):
            start = i
            break
    if start is None:
        return ""
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line[0].isspace():
            end = j
            break
    return "\n".join(lines[start:end])


def _item_labels(text):
    """The bold labels of the column-0 numbered items of `text`, in order."""
    return re.findall(r"^\d+\. \*\*(.+?)\*\*", text, re.MULTILINE)


def _commit_before_first_check(text, commit_markers, check_marker):
    """True when any of `commit_markers` occurs before the first occurrence of
    `check_marker`, or the check never occurs. This is the shape AC-4 forbids:
    a site that states the dispatch-time commit ahead of the clean check."""
    check = _pos(text, check_marker)
    if check == -1:
        return True
    return any(0 <= _pos(text, m) < check for m in commit_markers)


def _load_checker():
    spec = importlib.util.spec_from_file_location(
        "_check_plugin_invariants_for_scope_verify_precheck_order", CHECKER_PATH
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

ORDER_H3 = _h3_or_empty(SCOPE_SECTION, DISPATCH_ORDER_H3)
ABANDONED = _h3_or_empty(SCOPE_SECTION, ABANDONED_H3)
PRECONDITION = _h3_or_empty(SCOPE_SECTION, PRECONDITION_H3_PREFIX)
EXCLUSIVITY = _h3_or_empty(SCOPE_SECTION, EXCLUSIVITY_H3)
SNAPSHOT = _h3_or_empty(SCOPE_SECTION, SNAPSHOT_H3)
POST_DISPATCH = _h3_or_empty(SCOPE_SECTION, POST_DISPATCH_H3)

STEP_PRECHECK = _numbered_item(ORDER_H3, 1)
STEP_WRITE = _numbered_item(ORDER_H3, 2)
STEP_PINNED = _numbered_item(ORDER_H3, 3)
STEP_VERIFY = _numbered_item(ORDER_H3, 4)
STEP_DISPATCH = _numbered_item(ORDER_H3, 5)
STEP_NO_WRITE = _numbered_item(ORDER_H3, 6)

LIFECYCLE = _h3_or_empty(_PHASE_STATE, "active_request_id lifecycle")
TRANSITIONS = _h3_or_empty(_PHASE_STATE, "worker_runs[].status transitions")


def _abandoned_row(transitions):
    # worker-scope-verify-script/task0020: the table holds a second
    # `dispatched` -> `failed` row, for a result that is not adopted because a
    # failure field is not null; it names `validator_failure`, so the
    # abandoned-dispatch row is the one that does not.
    # git-binding-change-stop/task0004: a third `dispatched` -> `failed` row
    # names `binding_changed`, so the abandoned-dispatch row is not that one
    # either.
    # interrupted-planner-plan-repair/task0003: a fourth such row, for the
    # adoption of an interrupted planner's plan, is left out too.
    rows = [
        r for r in transitions.splitlines()
        if r.startswith("| `dispatched` |")
        and "Worker returns" not in r
        and "`validator_failure`" not in r
        and "`binding_changed`" not in r
        and "Adoption of an interrupted planner's plan" not in r
    ]
    return rows[0] if len(rows) == 1 else ""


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

    def test_numbered_item_stops_at_the_next_unindented_line(self):
        text = "3. three\n   more\n4. four\n"
        self.assertEqual(_numbered_item(text, 3), "3. three\n   more")

    def test_numbered_item_is_empty_when_the_number_is_absent(self):
        self.assertEqual(_numbered_item("1. one\n", 2), "")

    def test_item_labels_lists_the_bold_labels_in_order(self):
        text = "1. **A.** x\n2. **B.** y\n   3. **C.** not column 0\n"
        self.assertEqual(_item_labels(text), ["A.", "B."])

    def test_commit_before_check_fires_on_a_commit_ahead_of_the_check(self):
        forged = "`active_request_id` を commit-docs.sh でコミットし、次に `snapshot` を実行する。"
        self.assertTrue(
            _commit_before_first_check(forged, ("`active_request_id`", "commit-docs.sh"), "`snapshot`")
        )

    def test_commit_before_check_fires_when_the_check_is_absent(self):
        self.assertTrue(
            _commit_before_first_check("commit-docs.sh only", ("commit-docs.sh",), "`snapshot`")
        )

    def test_commit_before_check_is_quiet_on_a_check_ahead_of_the_commit(self):
        text = "`snapshot` を precheck として実行し、その後 commit-docs.sh でコミットする。"
        self.assertFalse(_commit_before_first_check(text, ("commit-docs.sh",), "`snapshot`"))

    def test_abandoned_row_finder_returns_the_one_non_return_row(self):
        table = (
            "| `dispatched` | `failed` | Worker returns |\n"
            "| `dispatched` | `failed` | Dispatch abandoned |\n"
        )
        self.assertIn("Dispatch abandoned", _abandoned_row(table))
        self.assertEqual(_abandoned_row("| `dispatched` | `failed` | Worker returns |\n"), "")


# ---------------------------------------------------------------------------
# AC-1: the dispatch order (create-spec)
# ---------------------------------------------------------------------------


class TestAC1PrecheckThenWriteThenPinnedSnapshot(unittest.TestCase):
    """AC-1 (FR1, FR6; TS-32)."""

    def test_the_section_has_a_dispatch_order_subsection(self):
        self.assertNotEqual(ORDER_H3, "")

    def test_the_six_items_carry_the_labels_in_order(self):
        self.assertEqual(_item_labels(ORDER_H3), list(ORDER_LABELS))

    def test_the_labels_appear_in_ascending_position(self):
        self.assertTrue(
            _in_order(ORDER_H3, tuple("**" + label + "**" for label in ORDER_LABELS)),
            ORDER_H3,
        )

    def test_the_precheck_item_runs_snapshot_over_the_write_policy_document(self):
        self.assertEqual(
            _missing(STEP_PRECHECK, ("write-policy document", "`snapshot`", "outside the integration worktree")),
            [],
            STEP_PRECHECK,
        )

    def test_the_precheck_item_says_the_call_only_reads_the_worktree(self):
        self.assertTrue(_has(STEP_PRECHECK, "only reads the worktree"), STEP_PRECHECK)

    def test_the_write_item_is_the_committed_dispatch_time_phase_state_write(self):
        self.assertEqual(
            _missing(
                STEP_WRITE,
                (
                    "dispatch-time phase-state write",
                    "`active_request_id`",
                    "`worker_runs`",
                    "`status: dispatched`",
                    "`dispatch_digest_inputs`",
                    "`commit-docs.sh`",
                ),
            ),
            [],
            STEP_WRITE,
        )

    def test_the_pinned_snapshot_item_runs_snapshot_again_and_takes_its_output(self):
        self.assertEqual(
            _missing(STEP_PINNED, ("`snapshot`", "again", "snapshot document", "`snapshot_digest`")),
            [],
            STEP_PINNED,
        )

    def test_the_pinned_snapshot_head_includes_the_commit_of_the_write(self):
        sentence = _sentence_with(STEP_PINNED, "HEAD")
        self.assertTrue(_in_order(sentence, ("HEAD", "commit", "step 2")), sentence)

    def test_the_verification_item_names_pre_dispatch_verification(self):
        self.assertTrue(_has(STEP_VERIFY, "`Pre-dispatch verification`"), STEP_VERIFY)

    def test_the_verification_item_cites_the_digest_owner(self):
        self.assertTrue(_has(STEP_VERIFY, "references/artifact-digest.md"), STEP_VERIFY)

    def test_the_dispatch_item_dispatches_the_worker(self):
        self.assertTrue(_has(STEP_DISPATCH, "The worker is dispatched"), STEP_DISPATCH)

    def test_the_first_snapshot_comes_before_the_first_commit_docs_call(self):
        self.assertTrue(_in_order(ORDER_H3, ("`snapshot`", "`commit-docs.sh`")), ORDER_H3)

    def test_the_first_commit_docs_call_comes_before_the_pinned_snapshot_item(self):
        self.assertTrue(_in_order(ORDER_H3, ("`commit-docs.sh`", "**Pinned snapshot.**")), ORDER_H3)

    def test_the_no_write_statement_is_the_last_item_of_the_order(self):
        self.assertTrue(_has(STEP_NO_WRITE, NO_WRITE_PHRASE), STEP_NO_WRITE)
        self.assertTrue(_in_order(ORDER_H3, ("The worker is dispatched", NO_WRITE_PHRASE)))

    def test_the_orchestrators_json_documents_go_outside_the_worktree(self):
        sentence = _sentence_with(STEP_NO_WRITE, "JSON document")
        self.assertTrue(_has(sentence, "outside the worktree"), sentence)

    def test_the_order_subsection_comes_before_the_precondition(self):
        self.assertLess(
            SCOPE_SECTION.index("### " + DISPATCH_ORDER_H3),
            SCOPE_SECTION.index("### " + PRECONDITION_H3_PREFIX),
        )

    def test_probe_fires_on_the_commit_before_the_snapshot_order(self):
        forged = (
            "1. **Dispatch-time phase-state write.** Commit with `commit-docs.sh`.\n"
            "2. **Snapshot.** Run `snapshot`.\n"
        )
        self.assertFalse(_in_order(forged, ("`snapshot`", "`commit-docs.sh`")))
        self.assertNotEqual(_item_labels(forged), list(ORDER_LABELS))


# ---------------------------------------------------------------------------
# AC-2: a precheck refusal writes nothing; the write follows a passing precheck
# ---------------------------------------------------------------------------


class TestAC2PrecheckAbortsWithoutWrites(unittest.TestCase):
    """AC-2 (FR1, FR6, FR7; TS-32)."""

    def test_the_precheck_item_aborts_on_exit_1_or_2_without_dispatching(self):
        self.assertEqual(
            _missing(STEP_PRECHECK, ("exit `1` or `2`", "abort without dispatching", "report")),
            [],
            STEP_PRECHECK,
        )

    def test_the_precheck_item_says_nothing_was_written_or_committed(self):
        sentence = _sentence_with(STEP_PRECHECK, "nothing has been written or committed")
        self.assertTrue(_has(sentence, "no run entry exists"), sentence)

    def test_the_precheck_item_says_abandoned_dispatch_does_not_apply(self):
        sentence = _sentence_with(STEP_PRECHECK, "Abandoned dispatch")
        self.assertTrue(_has(sentence, "does not apply"), sentence)

    def test_the_precheck_item_points_at_the_precondition_bullets(self):
        self.assertTrue(_has(STEP_PRECHECK, "precondition"), STEP_PRECHECK)

    def test_the_write_item_follows_only_a_passing_precheck(self):
        self.assertTrue(_has(STEP_WRITE, "Only after an exit `0`"), STEP_WRITE)

    def test_the_write_item_has_nothing_written_in_between(self):
        sentence = _sentence_with(STEP_WRITE, "Only after an exit `0`")
        self.assertTrue(_has(sentence, "nothing written in the integration worktree in between"), sentence)

    def test_the_write_commit_carries_the_phase_state_file_alone(self):
        sentence = _sentence_with(STEP_WRITE, "phase-state file alone")
        self.assertTrue(_has(sentence, "precheck"), sentence)

    def test_the_precondition_exit_bullets_say_nothing_was_written_or_committed(self):
        for bullet_start in ("- Exit `1`", "- Exit `2`"):
            with self.subTest(bullet=bullet_start):
                start = PRECONDITION.index(bullet_start)
                rest = PRECONDITION[start + 1:]
                nxt = re.search(r"\n- |\n\n", rest)
                bullet = PRECONDITION[start:start + 1 + (nxt.start() if nxt else len(rest))]
                self.assertTrue(_has(bullet, "nothing has been written or committed"), bullet)
                self.assertTrue(_has(bullet, "Abort without dispatching"), bullet)

    def test_the_precondition_exit_0_continues_with_the_dispatch_time_write(self):
        start = PRECONDITION.index("- Exit `0`")
        end = PRECONDITION.index("- Exit `1`")
        bullet = PRECONDITION[start:end]
        self.assertTrue(
            _in_order(bullet, ("dispatch-time phase-state write", "pinned `snapshot`")), bullet
        )

    def test_the_precondition_no_longer_calls_the_commit_already_done(self):
        self.assertNotIn("already committed", _norm(PRECONDITION))

    def test_the_precondition_says_a_precheck_exit_is_not_an_abandoned_dispatch(self):
        sentence = _sentence_with(PRECONDITION, "Abandoned dispatch")
        self.assertTrue(_has(sentence, "does not apply"), sentence)
        self.assertTrue(_has(sentence, "exit `1` or `2`"), sentence)

    def test_the_precondition_says_the_commit_sweeps_no_leftovers(self):
        sentence = _sentence_with(PRECONDITION, "leftovers", "precheck")
        self.assertTrue(_has(sentence, "phase-state file alone"), sentence)

    def test_the_precondition_names_the_roots_the_commit_stages(self):
        flat = _norm(PRECONDITION)
        for token in ("`feature-docs/`", "`test/README.md`", "`design-system/`"):
            self.assertIn(token, flat)

    def test_probe_fires_on_a_precondition_that_abandons_after_the_commit(self):
        forged = (
            "The dispatch-time phase-state write of the dispatch order above is "
            "already committed when `snapshot` runs, so an exit `1` or `2` "
            "abandons that dispatch."
        )
        self.assertIn("already committed", _norm(forged))
        self.assertFalse(_has(forged, "nothing has been written or committed"))


# ---------------------------------------------------------------------------
# AC-3: the abandoned dispatch and the phase-state document
# ---------------------------------------------------------------------------


class TestAC3AbandonedDispatchTriggersCreateSpec(unittest.TestCase):
    """AC-3 (FR6, FR7; TS-32): the create-spec section."""

    def test_the_section_has_an_abandoned_dispatch_subsection(self):
        self.assertNotEqual(ABANDONED, "")

    def test_the_triggers_are_the_pinned_snapshot_exit_and_the_verification_mismatch(self):
        sentence = _sentence_with(ABANDONED, "pinned `snapshot`", "exits `1` or `2`", "`Pre-dispatch verification`", "mismatch")
        self.assertTrue(_has(sentence, "no worker runs"), sentence)

    def test_the_subsection_does_not_name_the_precheck_as_a_trigger(self):
        self.assertNotIn("precheck", _squash(ABANDONED))

    def test_the_subsection_keeps_the_failed_and_null_reset_and_the_commit(self):
        sentence = _sentence_with(ABANDONED, "`worker_runs`", "`dispatched`", "`failed`")
        self.assertTrue(_in_order(sentence, ("`dispatched`", "`failed`")), sentence)
        reset = _sentence_with(ABANDONED, "`failed`", "`active_request_id`", "`null`")
        self.assertTrue(_has(reset, "`commit-docs.sh`"), reset)

    def test_the_subsection_keeps_the_existing_handling_unchanged(self):
        sentence = _sentence_with(ABANDONED, "applies unchanged")
        self.assertEqual(_missing(sentence, ("abort", "action decision", "new `request_id`")), [], sentence)

    def test_the_snapshot_subsection_sends_a_pinned_exit_to_the_abandoned_dispatch(self):
        sentence = _sentence_with(SNAPSHOT, "pinned `snapshot`", "Abandoned dispatch")
        self.assertTrue(_has(sentence, "exits `1` or `2`"), sentence)

    def test_the_snapshot_subsection_sends_a_mismatch_to_the_abandoned_dispatch(self):
        sentence = _sentence_with(SNAPSHOT, "mismatch", "Abandoned dispatch")
        self.assertTrue(_has(sentence, "no dispatch"), sentence)

    def test_probe_fires_on_a_subsection_that_names_the_precheck(self):
        forged = "When the precheck `snapshot` exits `1` or `2`, the run is abandoned."
        self.assertIn("precheck", _squash(forged))


class TestAC3AbandonedDispatchTriggersPhaseState(unittest.TestCase):
    """AC-3 (TS-32): `references/phase-state.md`."""

    def test_the_transition_row_names_the_pinned_snapshot_and_the_mismatch(self):
        row = _abandoned_row(TRANSITIONS)
        self.assertNotEqual(row, "")
        self.assertEqual(
            _missing(
                row,
                (
                    "| `dispatched` | `failed` |",
                    "pinned `snapshot`",
                    "exits `1` or `2`",
                    "`Pre-dispatch verification`",
                    "mismatch",
                    "Abandoned dispatch",
                    CREATE_SPEC_CITATION,
                ),
            ),
            [],
            row,
        )

    def test_the_transition_row_does_not_name_the_precheck(self):
        self.assertNotIn("precheck", _squash(_abandoned_row(TRANSITIONS)))

    def test_the_lifecycle_commits_the_write_after_the_precheck_and_before_the_pinned_snapshot(self):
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

    def test_the_lifecycle_names_the_two_abandoned_dispatch_triggers_only(self):
        sentence = _sentence_with(LIFECYCLE, "abandoned", "`failed`", "`null`")
        self.assertEqual(
            _missing(sentence, ("pinned `snapshot`", "`Pre-dispatch verification`", "`commit-docs.sh`")),
            [],
            sentence,
        )
        self.assertNotIn("precheck", _squash(sentence))

    def test_the_lifecycle_no_longer_says_the_commit_precedes_the_scope_snapshot(self):
        self.assertNotIn("before the scope `snapshot`", _norm(LIFECYCLE))

    def test_the_lifecycle_keeps_the_discarded_stale_exception(self):
        self.assertTrue(_has(LIFECYCLE, "discarded_stale"))
        self.assertTrue(_has(LIFECYCLE, "**keeps**"))

    def test_probe_fires_on_a_lifecycle_that_commits_before_the_check(self):
        forged = (
            "`active_request_id` is set in the dispatch-time phase-state write, "
            "which is committed before the scope `snapshot`."
        )
        self.assertFalse(
            _in_order(forged, ("dispatch-time phase-state write", "after the precheck", "before the pinned `snapshot`"))
        )


# ---------------------------------------------------------------------------
# AC-4: the other sites cite the order and never state the commit first
# ---------------------------------------------------------------------------

DESIGN_COMMIT_MARKERS = ("`active_request_id`", "commit-docs.sh", "`status: dispatched`")


class TestAC4DesignStepCitesTheOrder(unittest.TestCase):
    """AC-4 (FR6; TS-32): design step 4 of the develop skill."""

    def test_the_design_step_is_found(self):
        self.assertNotEqual(DESIGN_STEP_4, "")

    def test_the_design_step_cites_the_create_spec_dispatch_order(self):
        sentence = _sentence_with(DESIGN_STEP_4, "Dispatch order")
        self.assertEqual(
            _missing(sentence, (CREATE_SPEC_CITATION, "「Scope verification」", "「Dispatch order」")),
            [],
            sentence,
        )

    def test_the_design_step_runs_the_precheck_before_the_dispatch_time_write(self):
        self.assertTrue(
            _in_order(
                DESIGN_STEP_4,
                (
                    "scripts/scope-verify.py",
                    "`snapshot`",
                    "precheck",
                    "`active_request_id`",
                    "commit-docs.sh",
                    "pinned snapshot",
                    "Pre-dispatch verification",
                    'Task(subagent_type="em-workflow:designer")',
                ),
            ),
            DESIGN_STEP_4,
        )

    def test_the_design_step_states_no_commit_before_the_clean_check(self):
        self.assertFalse(
            _commit_before_first_check(DESIGN_STEP_4, DESIGN_COMMIT_MARKERS, "`snapshot`"),
            DESIGN_STEP_4,
        )

    def test_the_design_step_writes_the_dispatched_entry_before_the_pinned_snapshot(self):
        self.assertTrue(
            _in_order(DESIGN_STEP_4, ("`status: dispatched`", "dispatch_digest_inputs", "pinned snapshot")),
            DESIGN_STEP_4,
        )

    def test_the_design_step_precheck_refusal_writes_and_commits_nothing(self):
        sentence = _sentence_with(DESIGN_STEP_4, "拒否", "何も書かず")
        self.assertEqual(_missing(sentence, ("何もコミットせず", "dispatch せず", "中止")), [], sentence)
        self.assertNotIn(_squash("「Abandoned dispatch」"), _squash(sentence))

    def test_the_design_step_precheck_refusal_comes_before_the_write(self):
        self.assertTrue(
            _in_order(DESIGN_STEP_4, ("何もコミットせず", "`active_request_id`")), DESIGN_STEP_4
        )

    def test_the_design_step_names_the_abandoned_dispatch_for_a_pinned_refusal_and_a_mismatch(self):
        refused = _sentence_with(DESIGN_STEP_4, "pinned snapshot", "拒否", "dispatch せず")
        self.assertTrue(_has(refused, "中止"), refused)
        refused_abandon = _sentence_with(DESIGN_STEP_4, "中止の前に", "「Abandoned dispatch」", "`failed`")
        self.assertTrue(_has(refused_abandon, "`active_request_id`"), refused_abandon)
        self.assertTrue(_in_order(DESIGN_STEP_4, ("pinned snapshot が拒否", "中止の前に", "「Abandoned dispatch」")))
        mismatch = _sentence_with(DESIGN_STEP_4, "この戻りの前にも", "「Abandoned dispatch」", "`failed`")
        self.assertTrue(_has(mismatch, "`active_request_id`"), mismatch)
        self.assertTrue(_in_order(DESIGN_STEP_4, ("不一致なら dispatch しない", "この戻りの前にも")))
        self.assertEqual(_squash(DESIGN_STEP_4).count(_squash("「Abandoned dispatch」")), 2)

    def test_the_design_step_does_not_restate_the_order_as_a_numbered_list(self):
        for label in ORDER_LABELS + ("Snapshot.",):
            self.assertNotIn("**" + label + "**", DESIGN_STEP_4)

    def test_probe_fires_on_the_pre_change_design_step(self):
        forged = (
            "4. dispatch の直前に、オーケストレーターはまず dispatch 時の phase-state "
            "書き込みとして、`active_request_id` を設定し、commit-docs.sh でコミットする。"
            "次に `scripts/scope-verify.py` の `snapshot` を実行する。"
        )
        self.assertTrue(_commit_before_first_check(forged, DESIGN_COMMIT_MARKERS, "`snapshot`"))


class TestAC4CreatePlanSection4CitesTheOrder(unittest.TestCase):
    """AC-4 (FR6; TS-32): create-plan section 4 and its top citation."""

    def test_section_4_is_found(self):
        self.assertNotEqual(CP_SECTION_4, "")

    def test_section_4_cites_the_create_spec_order_and_the_abandoned_dispatch(self):
        sentence = _sentence_with(CP_SECTION_4, "Dispatch order")
        self.assertEqual(
            _missing(sentence, (CREATE_SPEC_CITATION, "Scope verification", "Abandoned dispatch")),
            [],
            sentence,
        )

    def test_section_4_names_the_precheck_before_the_dispatch_time_write(self):
        sentence = _sentence_with(CP_SECTION_4, "Dispatch order")
        self.assertTrue(
            _in_order(
                sentence,
                (
                    "precheck",
                    "dispatch-time phase-state write",
                    "pinned `snapshot`",
                    "`Pre-dispatch verification`",
                    "`Task`",
                ),
            ),
            sentence,
        )

    def test_section_4_states_no_commit_before_the_clean_check(self):
        self.assertFalse(
            _commit_before_first_check(
                CP_SECTION_4, ("dispatch-time phase-state write", "`commit-docs.sh`"), "precheck"
            ),
            CP_SECTION_4,
        )

    def test_section_4_does_not_restate_the_order_as_a_numbered_list(self):
        for label in ORDER_LABELS + ("Snapshot.",):
            self.assertNotIn("**" + label + "**", CP_SECTION_4)

    def test_the_top_citation_takes_the_snapshot_document_from_the_pinned_snapshot(self):
        top = _CREATE_PLAN.split("## 1. Purpose and ownership", 1)[0]
        sentence = _sentence_with(top, "snapshot document", "`snapshot_digest`")
        self.assertTrue(_has(sentence, "pinned"), sentence)

    def test_the_top_citation_states_no_commit_before_the_clean_check(self):
        top = _CREATE_PLAN.split("## 1. Purpose and ownership", 1)[0]
        self.assertFalse(
            _commit_before_first_check(top, ("dispatch-time", "`commit-docs.sh`"), "`snapshot`"),
            top,
        )

    def test_the_interval_statement_is_made_once_and_only_in_create_spec(self):
        self.assertEqual(_squash(_CREATE_SPEC).count(_squash(NO_WRITE_PHRASE)), 1)
        self.assertEqual(_squash(_CREATE_PLAN).count(_squash(NO_WRITE_PHRASE)), 0)
        self.assertEqual(_squash(_DEVELOP).count(_squash(NO_WRITE_PHRASE)), 0)

    def test_probe_fires_on_the_pre_change_section_4_sentence(self):
        forged = (
            "The order of the dispatch-time phase-state write, the `snapshot`, "
            "`Pre-dispatch verification` and the `Task` call are those of create-spec."
        )
        self.assertFalse(
            _in_order(
                forged,
                ("precheck", "dispatch-time phase-state write", "pinned `snapshot`", "`Task`"),
            )
        )


# ---------------------------------------------------------------------------
# AC-5: the no-write interval starts at the pinned snapshot
# ---------------------------------------------------------------------------


class TestAC5NoWriteIntervalStartsAtThePinnedSnapshot(unittest.TestCase):
    """AC-5 (FR6; TS-32, TS-25)."""

    def test_the_interval_runs_from_the_pinned_snapshot_step(self):
        sentence = _sentence_with(STEP_NO_WRITE, NO_WRITE_PHRASE)
        self.assertTrue(
            _in_order(sentence, ("From step 3", "post-dispatch comparison has run", NO_WRITE_PHRASE)),
            sentence,
        )

    def test_step_3_is_the_pinned_snapshot(self):
        self.assertTrue(STEP_PINNED.startswith("3. **Pinned snapshot.**"), STEP_PINNED)

    def test_the_interval_does_not_start_at_the_precheck_or_the_write(self):
        sentence = _sentence_with(STEP_NO_WRITE, NO_WRITE_PHRASE)
        for earlier in ("From step 1", "From step 2"):
            self.assertFalse(_has(sentence, earlier), sentence)

    def test_the_interval_names_both_ways_the_comparison_runs(self):
        sentence = _sentence_with(STEP_NO_WRITE, NO_WRITE_PHRASE)
        self.assertEqual(_missing(sentence, ("`compare`", "`worker-return.py`")), [], sentence)

    def test_the_pinned_snapshot_is_the_scope_snapshot_the_exclusivity_interval_starts_at(self):
        self.assertTrue(_has(STEP_PINNED, "this output is the scope snapshot"), STEP_PINNED)
        self.assertTrue(_has(EXCLUSIVITY, "from taking the scope snapshot"), EXCLUSIVITY)
        self.assertFalse(_has(STEP_PRECHECK, "scope snapshot"), STEP_PRECHECK)

    def test_the_abandonment_commit_is_allowed_because_the_interval_ends_with_it(self):
        sentence = _sentence_with(ABANDONED, "no-write interval")
        self.assertTrue(_has(sentence, "ends with the abandonment"), sentence)

    def test_probe_fires_on_an_interval_that_starts_at_the_precheck(self):
        forged = "From step 1 until the post-dispatch comparison has run, the orchestrator writes and commits nothing."
        self.assertTrue(_has(forged, "From step 1"))
        self.assertFalse(_in_order(forged, ("From step 3", "post-dispatch comparison has run")))


# ---------------------------------------------------------------------------
# AC-6: the anchors and citations that D5 keeps
# ---------------------------------------------------------------------------


class TestAC6KeptAnchorsAndCitations(unittest.TestCase):
    """AC-6 (NFR5; TS-16, TS-25)."""

    def test_the_scope_verification_subsections_stay(self):
        titles = [t for _i, lvl, t in _headings(SCOPE_SECTION) if lvl == 3]
        for expected in (
            DISPATCH_ORDER_H3,
            PRECONDITION_H3_PREFIX,
            EXCLUSIVITY_H3,
            CONTAINMENT_H3,
            SNAPSHOT_H3,
            ABANDONED_H3,
            POST_DISPATCH_H3,
        ):
            self.assertTrue(any(t.startswith(expected) for t in titles), expected)

    def test_the_five_post_dispatch_steps_and_the_stale_handling_step_stay(self):
        labels = [label.rstrip(".:") for label in _item_labels(POST_DISPATCH)]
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

    def test_the_digest_owner_citations_stay_at_every_dispatch_site(self):
        for label, text in (("create-plan section 4", CP_SECTION_4), ("design branch", DESIGN_BRANCH)):
            with self.subTest(site=label):
                self.assertEqual(
                    _missing(text, ("references/artifact-digest.md", "Pre-dispatch verification")), []
                )
        self.assertTrue(_has(DESIGN_BRANCH, "Layer 5 recording"))
        self.assertTrue(_has(SNAPSHOT, "references/artifact-digest.md"))
        self.assertTrue(_has(SNAPSHOT, "`Pre-dispatch verification`"))

    def test_the_dispatch_digest_wiring_check_passes_on_the_real_repository(self):
        result = _load_checker().check_dispatch_digest_wiring(str(REPO_ROOT))
        self.assertEqual(result.name, "dispatch_digest_wiring")
        self.assertTrue(result.passed, result.offenders)

    def test_the_removal_step_and_the_reset_literal_stay(self):
        # worker-scope-verify-script/task0020 (D6): the Stale handling step
        # syncs through `scripts/integration-refresh.py` instead of its reset
        # literal; the removal step stays.
        self.assertTrue(_has(POST_DISPATCH, "3. **Remove any violation**"))
        self.assertTrue(_has(POST_DISPATCH, "scripts/integration-refresh.py"))
        self.assertFalse(_has(POST_DISPATCH, "reset --hard em-workflow/{feature}/integration"))


if __name__ == "__main__":
    unittest.main()
