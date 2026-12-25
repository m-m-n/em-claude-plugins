"""Document tests for git-binding-change-stop/task0004 (TS-8, create-spec part):
the owner rule of the git binding change stop, and the phase-state records of
its transition.

`em-workflow/references/phases/create-spec-phase.md` holds, inside "Scope
verification", one subsection titled `Git binding change stop`. It states what
every site that reads `compare` does with a `binding_changed` result: adopt
nothing, remove the unadopted output, record the run as `failed`, stop at the
stop point `git-binding-changed`, report, and resume on a re-run. The five
steps of "Post-dispatch comparison" name `binding_changed` where they read the
result, and `em-workflow/references/phase-state.md` lists the new transition
trigger and the `active_request_id` reset.

Covers task0004's Acceptance Criteria
(feature-docs/git-binding-change-stop/tasks/task0004.md):

- AC-1 (TS-8): the new H3 stands after the post-dispatch comparison; the H2
  list, the existing H3 order, the five step labels and numbers, the closing
  paragraph and the Exclusivity subsection digest are unchanged; the section
  names none of the banned command strings.
- AC-2 (TM-2, TS-8): trigger, precedence, nothing recorded, the ordered
  removal then the `failed` and `null` record then the stop, and what stays
  unchanged.
- AC-3 (TM-3, TS-8): the removal is step 3's removal, each of its abort
  conditions keeps its existing abort, and a `commit-docs.sh` exit 4 follows
  the existing recovery.
- AC-4 (TS-8): the report for interactive and batch runs, the batch `detail`
  and `resume_conditions`, and the re-run path.
- AC-5 (TS-8): step 1 names `binding_changed`, step 3 requires it false for
  adoption, step 4 routes a true result to the subsection before `head_moved`.
- AC-6 (TS-8): the transitions table row, the lifecycle sentence, the unique
  worker-return and abandoned-dispatch rows, and the `discarded_stale`
  exception window.
- AC-7: every matcher below has a forged-text case that fails it.

Method: slice the documents by heading, list item or bullet; pin the presence
and the relative position of anchor tokens in the slice (whitespace removed and
lowercased, so a line wrap never matters), never a whole sentence or a
line-break position. The module reads only the two documents. Standard library
only.
"""

import hashlib
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

CREATE_SPEC_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"

OWNER_TITLE = "Git binding change stop"
POST_DISPATCH_TITLE = "Post-dispatch comparison (in this order)"
CREATE_SPEC_CITATION = "references/phases/create-spec-phase.md"

# The H3 titles of "Scope verification" before this task, in order.
EXISTING_H3_TITLES = [
    "Dispatch order",
    "Precondition: the worktree must be clean before dispatch",
    "Separating the worker's change set from external changes",
    "Exclusivity assumption (normative)",
    "Pre-dispatch containment validation",
    "Pre-dispatch snapshot",
    "Abandoned dispatch",
    POST_DISPATCH_TITLE,
]

STEP_LABELS = [
    "Compute the worker's change set",
    "Judge permitted scope",
    "Remove any violation",
    "Evaluate whether HEAD moved",
    "Stale handling",
]

OWNER_LABELS = [
    "Trigger",
    "Precedence",
    "Nothing adopted",
    "Order",
    "Exceptions",
    "Unchanged",
    "Report",
    "Re-run",
]

# sha256 of the Exclusivity subsection at the base revision, from its heading
# through the line before the next H3 (the same pin as
# tests/test_scope_verify_create_spec_docs.py).
EXCLUSIVITY_SUBSECTION_SHA256 = (
    "6895df7a3a4792bc237121a316c6a92cb194af5283a6c04f04bef79ec96f03aa"
)

# The command strings the scripts own; none may appear in the section.
BANNED_STRINGS = (
    "git status",
    "git rev-parse",
    "git hash-object",
    "git ls-files",
    "diff-index",
)

STEP_3_START = "3. **Remove any violation**"
STEP_4_START = "4. **Evaluate whether HEAD moved**"
STEP_5_START = "5. **Stale handling**:"
CLOSING_START = "Running step 1 before evaluating"

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_STEP_LINE_RE = re.compile(r"^(\d+)\. \*\*(.+?)\*\*")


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


def _titles(text, level):
    return [title for _idx, lvl, title in _headings(text) if lvl == level]


def _section(text, title_start, level):
    """The text of the one level-`level` heading whose title starts with
    `title_start`, up to the next heading of the same or a higher level.
    An empty string when no heading matches; more than one match is an
    error."""
    lines = text.splitlines()
    heads = _headings(text)
    hits = [
        i for i, (_idx, lvl, title) in enumerate(heads)
        if lvl == level and title.startswith(title_start)
    ]
    if not hits:
        return ""
    if len(hits) != 1:
        raise AssertionError(
            f"expected at most one level-{level} heading starting "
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


def _owner_items(subsection):
    """{label: text} of the column-0 `N. **Label.**` items of the owner
    subsection. An item runs while the following lines are blank or
    indented."""
    items = {}
    current = None
    for line in subsection.splitlines():
        match = _STEP_LINE_RE.match(line)
        if match:
            current = match.group(2).rstrip(".:")
            items[current] = [line]
        elif current is not None and (not line.strip() or line[:1].isspace()):
            items[current].append(line)
        else:
            current = None
    return {label: "\n".join(lines) for label, lines in items.items()}


def _item_labels(subsection):
    return [
        _STEP_LINE_RE.match(line).group(2).rstrip(".:")
        for line in subsection.splitlines()
        if _STEP_LINE_RE.match(line)
    ]


def _bullet_starting(text, start):
    """The `- ` bullet whose first words are `start`, with its continuation
    lines, up to the next bullet or the next line that is not indented."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^\s*- ", line) and _norm(line)[2:].startswith(start):
            collected = [line]
            for follower in lines[i + 1:]:
                if re.match(r"^\s*- ", follower) or not follower[:1].isspace():
                    break
                collected.append(follower)
            return "\n".join(collected)
    raise AssertionError(f"no bullet starts with {start!r}")


def _table_rows(text):
    rows = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def _dispatched_lines(transitions):
    return [r for r in transitions.splitlines() if r.startswith("| `dispatched` |")]


def _worker_return_rows(transitions):
    return [r for r in _dispatched_lines(transitions) if "Worker returns" in r]


def _abandoned_rows(transitions):
    """The abandoned-dispatch row: the `dispatched` row that is neither the
    worker-return row, nor the failure-field row, nor the binding-change row."""
    # interrupted-planner-plan-repair/task0003: the adoption row is left out too.
    return [
        r for r in _dispatched_lines(transitions)
        if "Worker returns" not in r
        and "`validator_failure`" not in r
        and "`binding_changed`" not in r
        and "Adoption of an interrupted planner's plan" not in r
    ]


def _binding_rows(transitions):
    rows = [r for r in _table_rows(transitions) if len(r) == 3]
    return [
        r for r in rows
        if r[0] == "`dispatched`" and r[1] == "`failed`" and _has(r[2], "`binding_changed`")
    ]


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _banned_in(text):
    return [s for s in BANNED_STRINGS if s in text]


def _adoption_requires_binding_changed_false(step_3):
    return _has_sentence_with(
        step_3,
        "adopted only when",
        "no violation",
        "`binding_changed` is false",
        "`head_moved` is false",
        "failure field",
    )


def _step_4_routes_to_the_owner_before_head_moved(step_4):
    try:
        sentence = _sentence_with(step_4, "`binding_changed`", OWNER_TITLE)
    except AssertionError:
        return False
    return _in_order(
        sentence, ("`binding_changed`", OWNER_TITLE, "before `head_moved` is evaluated")
    )


def _compare_bullet_names_binding_changed(step_1):
    bullet = _bullet_starting(step_1, "Exit `0`")
    match = re.search(r"\{([^}]*)\}", bullet)
    return bool(match) and "binding_changed" in match.group(1)


# ---------------------------------------------------------------------------
# Documents and slices (read once)
# ---------------------------------------------------------------------------

_CREATE_SPEC = _read(CREATE_SPEC_PATH)
_PHASE_STATE = _read(PHASE_STATE_PATH)

SCOPE_SECTION = _section(_CREATE_SPEC, "Scope verification", 2)
OWNER = _section(SCOPE_SECTION, OWNER_TITLE, 3)
POST_DISPATCH = _section(SCOPE_SECTION, "Post-dispatch comparison", 3)
EXCLUSIVITY = _section(SCOPE_SECTION, "Exclusivity assumption (normative)", 3)
ITEMS = _owner_items(OWNER)

STEP_1 = _between(POST_DISPATCH, "1. **Compute the worker's change set**", "2. **Judge permitted scope.**")
STEP_3 = _between(POST_DISPATCH, STEP_3_START, STEP_4_START)
STEP_4 = _between(POST_DISPATCH, STEP_4_START, STEP_5_START)

TRANSITIONS = _section(_PHASE_STATE, "worker_runs[].status transitions", 3)
LIFECYCLE = _section(_PHASE_STATE, "active_request_id lifecycle", 3)


def _item(label):
    return ITEMS.get(label, "")


# ---------------------------------------------------------------------------
# Matcher self-tests (each order or absence matcher has a forged-text case)
# ---------------------------------------------------------------------------


class TestMatchersFireOnForgedText(unittest.TestCase):
    def test_in_order_rejects_a_swapped_pair_and_ignores_a_line_wrap(self):
        self.assertTrue(_in_order("al\npha then be\nta", ("alpha", "beta")))
        self.assertFalse(_in_order("beta then alpha", ("alpha", "beta")))
        self.assertFalse(_in_order("alpha only", ("alpha", "beta")))

    def test_section_is_empty_when_the_heading_is_absent(self):
        self.assertEqual(_section("## A\n\ntext\n", "B", 2), "")
        self.assertIn("text", _section("## A\n\ntext\n\n## B\n", "A", 2))

    def test_section_stops_at_the_next_heading_of_the_same_or_a_higher_level(self):
        text = "## A\n### One\nx\n### Two\ny\n## B\nz\n"
        self.assertEqual(_titles(_section(text, "A", 2), 3), ["One", "Two"])
        self.assertNotIn("y", _section(text, "One", 3))

    def test_titles_ignores_headings_inside_a_fence(self):
        text = "### Real\n```\n### Fake\n```\n"
        self.assertEqual(_titles(text, 3), ["Real"])

    def test_owner_items_split_on_the_bold_label_and_keep_indented_lines(self):
        text = (
            "1. **Trigger.** one\n"
            "2. **Order.**\n"
            "   1. nested\n"
            "   2. nested\n"
            "3. **Report.** three\n"
        )
        items = _owner_items(text)
        self.assertEqual(list(items), ["Trigger", "Order", "Report"])
        self.assertIn("nested", items["Order"])
        self.assertNotIn("three", items["Order"])

    def test_sentence_finder_does_not_match_across_sentences(self):
        text = "The `stale` result is removed. Then the `rollback` entries go."
        self.assertFalse(_has_sentence_with(text, "`stale`", "`rollback`"))
        self.assertTrue(_has_sentence_with(text, "`rollback`", "entries"))

    def test_bullet_finder_reads_one_bullet_and_stops_at_the_next(self):
        text = "   - Exit `0` first\n     more\n   - Exit `2` second\n"
        self.assertIn("more", _bullet_starting(text, "Exit `0`"))
        self.assertNotIn("second", _bullet_starting(text, "Exit `0`"))
        with self.assertRaises(AssertionError):
            _bullet_starting(text, "Exit `9`")

    def test_banned_string_matcher_fires_on_each_command(self):
        for banned in BANNED_STRINGS:
            self.assertEqual(_banned_in(f"run `{banned} --porcelain` here"), [banned])
        self.assertEqual(_banned_in("run the script and read its result"), [])

    def test_hash_pin_changes_when_one_byte_changes(self):
        self.assertNotEqual(_sha256("abc\n"), _sha256("abd\n"))


# ---------------------------------------------------------------------------
# AC-1 (TS-8): the H3 and what stays unchanged
# ---------------------------------------------------------------------------


class TestAC1TheSubsectionAndTheUnchangedParts(unittest.TestCase):
    """AC-1 (FR3; TS-8)."""

    def test_scope_verification_holds_the_h3_exactly_once(self):
        self.assertNotEqual(OWNER, "")
        self.assertEqual(_titles(SCOPE_SECTION, 3).count(OWNER_TITLE), 1)

    def test_the_h3_stands_after_the_post_dispatch_comparison(self):
        titles = _titles(SCOPE_SECTION, 3)
        self.assertIn(OWNER_TITLE, titles)
        self.assertGreater(titles.index(OWNER_TITLE), titles.index(POST_DISPATCH_TITLE))

    def test_the_existing_h3s_keep_their_order_and_the_new_one_is_added(self):
        self.assertEqual(_titles(SCOPE_SECTION, 3), EXISTING_H3_TITLES + [OWNER_TITLE])

    def test_the_subsection_adds_no_h2_and_scope_verification_stays_one_section(self):
        self.assertEqual(
            [t for t in _titles(_CREATE_SPEC, 2) if t in ("Scope verification", "Gate option vocabulary")],
            ["Scope verification", "Gate option vocabulary"],
        )
        self.assertEqual(_titles(OWNER, 2), [])
        self.assertIn(OWNER_TITLE, _titles(SCOPE_SECTION, 3))

    def test_the_five_step_labels_keep_their_numbers_and_order(self):
        labels = [
            label.rstrip(".:")
            for label in re.findall(r"^\d+\. \*\*(.+?)\*\*", POST_DISPATCH, re.MULTILINE)
        ]
        self.assertEqual(labels, STEP_LABELS)
        numbers = [
            int(m.group(1))
            for m in (_STEP_LINE_RE.match(line) for line in POST_DISPATCH.splitlines())
            if m
        ]
        self.assertEqual(numbers, [1, 2, 3, 4, 5])

    def test_the_closing_paragraph_stays_in_the_post_dispatch_comparison(self):
        flat = _norm(POST_DISPATCH)
        self.assertIn(CLOSING_START, flat)
        self.assertIn("never folded into the baseline of the next snapshot", flat)
        self.assertIn("never misreported as the worker's violation", flat)

    def test_the_exclusivity_subsection_digest_is_unchanged(self):
        self.assertEqual(_sha256(EXCLUSIVITY), EXCLUSIVITY_SUBSECTION_SHA256)

    def test_the_section_names_none_of_the_banned_command_strings(self):
        self.assertEqual(_banned_in(SCOPE_SECTION), [])

    def test_the_subsection_matchers_fire_on_a_section_without_it(self):
        forged = "## Scope verification\n\n### Abandoned dispatch\n\ntext\n\n### Post-dispatch comparison (in this order)\n\ntext\n"
        self.assertEqual(_section(_section(forged, "Scope verification", 2), OWNER_TITLE, 3), "")
        self.assertNotEqual(_titles(forged, 3), EXISTING_H3_TITLES + [OWNER_TITLE])
        self.assertEqual(_banned_in("run `git status` here"), ["git status"])


# ---------------------------------------------------------------------------
# AC-2 (TM-2, TS-8): trigger, precedence, nothing recorded, order, unchanged
# ---------------------------------------------------------------------------


class TestAC2TheStopRule(unittest.TestCase):
    """AC-2 (TM-2, FR3, NFR2; TS-8)."""

    def test_the_subsection_has_its_eight_items_in_order(self):
        self.assertEqual(_item_labels(OWNER), OWNER_LABELS)

    def test_the_trigger_is_a_direct_compare_result_or_the_worker_return_verdict(self):
        item = _item("Trigger")
        self.assertEqual(
            _missing(
                item,
                (
                    "`compare`",
                    "`binding_changed`",
                    "`true`",
                    "directly",
                    "create-spec",
                    "rework",
                    "verdict",
                    "`scripts/worker-return.py`",
                ),
            ),
            [],
            item,
        )

    def test_the_precedence_is_before_head_moved_and_the_violations(self):
        item = _item("Precedence")
        self.assertTrue(
            _in_order(item, ("before", "`head_moved`", "violations")),
            item,
        )

    def test_the_stale_handling_and_the_scope_violation_abort_do_not_apply(self):
        item = _item("Precedence")
        sentence = _sentence_with(item, "stale handling", "do not apply")
        self.assertTrue(_has(sentence, "step 5"), sentence)
        self.assertTrue(_has(sentence, "scope-violation abort"), sentence)

    def test_nothing_is_recorded_from_the_result(self):
        item = _item("Nothing adopted")
        self.assertEqual(
            _missing(
                item,
                (
                    "Nothing is recorded",
                    "artifact record",
                    "`self_write_set`",
                    "`phase_state_write`",
                    "workflow patch",
                    "step status",
                ),
            ),
            [],
            item,
        )

    def test_the_order_is_removal_then_the_failed_record_then_the_stop(self):
        item = _item("Order")
        self.assertTrue(
            _in_order(
                item,
                (
                    "step 3",
                    "`violations`",
                    "`rollback`",
                    "`dispatched`",
                    "`failed`",
                    "`active_request_id`",
                    "`null`",
                    "`commit-docs.sh`",
                    "`git-binding-changed`",
                ),
            ),
            item,
        )

    def test_the_failed_record_and_the_reset_are_one_commit(self):
        item = _item("Order")
        sentence = _sentence_with(item, "`worker_runs`", "`failed`", "`active_request_id`", "`null`")
        self.assertTrue(_has(sentence, "one `commit-docs.sh` commit"), sentence)

    def test_the_run_stops_at_the_stop_point(self):
        item = _item("Order")
        self.assertTrue(_has_sentence_with(item, "stops", "stop point", "`git-binding-changed`"), item)

    def test_the_unchanged_item_names_workflow_status_counter_and_no_stale_handling(self):
        item = _item("Unchanged")
        self.assertEqual(
            _missing(
                item,
                (
                    "`workflow.yaml`",
                    "top-level `status`",
                    "`stale_redispatch_count`",
                    "no stale handling",
                    "no re-dispatch",
                ),
            ),
            [],
            item,
        )

    def test_the_stop_rule_matchers_fire_on_text_that_lacks_the_rule(self):
        forged = (
            "4. **Order.**\n"
            "   1. The run stops at the stop point `git-binding-changed`.\n"
            "   2. The run's `worker_runs` entry moves from `dispatched` to `failed`.\n"
        )
        self.assertFalse(
            _in_order(forged, ("step 3", "`dispatched`", "`failed`", "`git-binding-changed`"))
        )
        self.assertFalse(_has_sentence_with(forged, "`worker_runs`", "`failed`", "`active_request_id`", "`null`"))
        forged_precedence = "2. **Precedence.** The result is settled before `violations` and `head_moved`."
        self.assertFalse(_in_order(forged_precedence, ("before", "`head_moved`", "violations")))


# ---------------------------------------------------------------------------
# AC-3 (TM-3, TS-8): the removal, its abort conditions, the exit 4
# ---------------------------------------------------------------------------


class TestAC3TheRemovalAndItsExceptions(unittest.TestCase):
    """AC-3 (TM-3, FR4; TS-8)."""

    def test_the_removal_is_step_3s_removal_with_its_quoting_rule_and_parent_check(self):
        item = _item("Exceptions")
        self.assertEqual(
            _missing(item, ("step 3", "path quoting rule", "parent check")),
            [],
            item,
        )

    def test_each_abort_condition_of_step_3_is_named(self):
        item = _item("Exceptions")
        sentence = _sentence_with(item, "`retain`", "`unstage`")
        self.assertEqual(
            _missing(sentence, ("path quoting rule", "parent check", "`gio`")),
            [],
            sentence,
        )

    def test_those_conditions_keep_their_existing_abort_without_the_dedicated_stop(self):
        item = _item("Exceptions")
        sentence = _sentence_with(item, "`retain`", "`unstage`")
        self.assertTrue(
            _in_order(
                sentence,
                ("`retain`", "`unstage`", "path quoting rule", "parent check", "`gio`", "existing abort"),
            ),
            sentence,
        )
        self.assertTrue(_has(sentence, "dedicated stop is not used"), sentence)

    def test_the_conditions_are_the_ones_step_3_itself_states(self):
        for needle in (
            "**Path quoting rule (mandatory).**",
            "**Parent check (mandatory).**",
            "`gio` is unavailable",
            "A `retain` or `unstage` among the items ends the phase after this step",
        ):
            self.assertIn(needle, _norm(STEP_3))

    def test_a_commit_docs_exit_4_follows_the_existing_recovery_and_the_conflict_handling(self):
        item = _item("Exceptions")
        sentence = _sentence_with(item, "`commit-docs.sh`", "exit 4")
        self.assertEqual(
            _missing(
                sentence,
                ("exit-4 recovery", "`docs-commit-conflict`", "`references/phase-state.md`"),
            ),
            [],
            sentence,
        )

    def test_the_exception_matchers_fire_on_text_that_names_no_exception(self):
        forged = (
            "5. **Exceptions.** The removal ends the run.\n"
            "   - A `retain` item is reported.\n"
        )
        self.assertFalse(_has_sentence_with(forged, "`retain`", "`unstage`"))
        self.assertFalse(_has_sentence_with(forged, "`commit-docs.sh`", "exit 4"))
        self.assertFalse(_has(forged, "dedicated stop is not used"))


# ---------------------------------------------------------------------------
# AC-4 (TS-8): the report and the re-run path
# ---------------------------------------------------------------------------


class TestAC4TheReportAndTheRerun(unittest.TestCase):
    """AC-4 (FR6, FR7; TS-8)."""

    def test_the_report_applies_to_interactive_and_batch_runs_alike(self):
        item = _item("Report")
        self.assertEqual(_missing(item, ("interactive", "batch", "alike")), [], item)

    def test_the_report_names_the_phase_and_the_request_id(self):
        item = _item("Report")
        sentence = _sentence_with(item, "stop location")
        self.assertEqual(_missing(sentence, ("phase", "`request_id`")), [], sentence)

    def test_the_report_names_the_cause(self):
        item = _item("Report")
        sentence = _sentence_with(item, "cause")
        self.assertEqual(
            _missing(sentence, ("content of a git configuration file", "changed during the dispatch")),
            [],
            sentence,
        )

    def test_the_report_names_the_removal_and_the_failed_record(self):
        item = _item("Report")
        sentence = _sentence_with(item, "removed", "`failed`")
        self.assertTrue(_has(sentence, "unadopted output"), sentence)

    def test_the_batch_report_goes_into_detail(self):
        item = _item("Report")
        self.assertTrue(_has_sentence_with(item, "batch", "`detail`"), item)

    def test_resume_conditions_carries_one_ai_step_naming_the_rerun(self):
        item = _item("Report")
        sentence = _sentence_with(item, "`resume_conditions`")
        self.assertEqual(
            _missing(
                sentence,
                (
                    "one step",
                    "「AI がやれる」",
                    "`references/batch-terminal-line.md`",
                    "re-run develop",
                    "naming the feature",
                ),
            ),
            [],
            sentence,
        )

    def test_the_rerun_returns_run_step_for_the_unchanged_step(self):
        item = _item("Re-run")
        sentence = _sentence_with(item, "`scripts/next-action.py`")
        self.assertEqual(_missing(sentence, ("`run_step`", "unchanged step")), [], sentence)

    def test_the_rerun_picks_the_dispatching_row_by_whether_an_artifact_is_present(self):
        item = _item("Re-run")
        sentence = _sentence_with(item, "Reconcile on entry")
        self.assertEqual(
            _missing(
                sentence,
                ("Resume decision table", "`dispatching`", "row", "whether an artifact is present"),
            ),
            [],
            sentence,
        )

    def test_a_later_dispatch_uses_a_new_request_id_and_a_new_snapshot(self):
        item = _item("Re-run")
        sentence = _sentence_with(item, "later dispatch")
        self.assertEqual(
            _missing(sentence, ("new `request_id`", "new snapshot")), [], sentence
        )

    def test_the_report_and_rerun_matchers_fire_on_text_without_them(self):
        forged = (
            "7. **Report.** The run reports the failure.\n"
            "8. **Re-run.** The run is dispatched again.\n"
        )
        items = _owner_items(forged)
        self.assertEqual(_missing(items["Report"], ("interactive", "batch", "alike")), ["interactive", "batch", "alike"])
        self.assertFalse(_has_sentence_with(items["Report"], "`resume_conditions`"))
        self.assertFalse(_has_sentence_with(items["Re-run"], "`scripts/next-action.py`"))
        self.assertFalse(_has_sentence_with(items["Re-run"], "Reconcile on entry"))


# ---------------------------------------------------------------------------
# AC-5 (TS-8): the edits to the five steps
# ---------------------------------------------------------------------------


class TestAC5ThePostDispatchSteps(unittest.TestCase):
    """AC-5 (FR3; TS-8)."""

    def test_step_1_names_binding_changed_among_the_output_members(self):
        self.assertTrue(_compare_bullet_names_binding_changed(STEP_1), STEP_1)

    def test_step_1_keeps_the_other_output_members(self):
        bullet = _bullet_starting(STEP_1, "Exit `0`")
        braces = re.search(r"\{([^}]*)\}", bullet).group(1)
        for member in ("ok", "head_moved", "violations", "change_set", "rollback"):
            self.assertIn(member, braces)

    def test_step_3_requires_binding_changed_false_for_adoption(self):
        self.assertTrue(_adoption_requires_binding_changed_false(STEP_3), STEP_3)

    def test_step_3_keeps_its_existing_adoption_tokens(self):
        sentence = _sentence_with(STEP_3, "adopted only when")
        self.assertEqual(
            _missing(sentence, ("`compare` reports no violation", "`head_moved` is false", "failure field of the site is non-null")),
            [],
            sentence,
        )

    def test_step_4_routes_a_binding_changed_true_result_to_the_subsection_before_head_moved(self):
        self.assertTrue(_step_4_routes_to_the_owner_before_head_moved(STEP_4), STEP_4)

    def test_step_4_keeps_its_existing_outcome_sentences(self):
        step = _norm(STEP_4)
        for needle in (
            "If it did not move: no violations → success",
            "violations present (`scope_violation`) → the phase aborts after step 3's removal",
            "If it did move (`stale`): step 3 removes the violations and the `rollback` entries, then continue to step 5.",
        ):
            self.assertIn(needle, step)

    def test_the_step_matchers_fire_on_the_text_before_this_task(self):
        before_step_1 = (
            "   - Exit `0` (no violation) or `1` (violations): stdout is one JSON object\n"
            "     `{ok, head_moved, violations, change_set, rollback}`.\n"
        )
        self.assertFalse(_compare_bullet_names_binding_changed(before_step_1))
        before_step_3 = (
            "A result is adopted only when `compare` reports no violation, "
            "`head_moved` is false and no failure field of the site is non-null (step 4)."
        )
        self.assertFalse(_adoption_requires_binding_changed_false(before_step_3))
        before_step_4 = (
            "4. **Evaluate whether HEAD moved** (staleness), from the `head_moved` "
            "member of `compare`'s output, and settle the outcome of the result."
        )
        self.assertFalse(_step_4_routes_to_the_owner_before_head_moved(before_step_4))
        after_head_moved = (
            "A `binding_changed` true result goes to Git binding change stop, "
            "and `head_moved` is evaluated before it is evaluated."
        )
        self.assertFalse(_step_4_routes_to_the_owner_before_head_moved(after_head_moved))


# ---------------------------------------------------------------------------
# AC-6 (TS-8): references/phase-state.md
# ---------------------------------------------------------------------------


class TestAC6PhaseStateRecords(unittest.TestCase):
    """AC-6 (FR3; TS-8)."""

    def test_the_table_has_one_dispatched_to_failed_row_for_binding_changed(self):
        rows = _binding_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, TRANSITIONS)

    def test_the_binding_row_cites_the_subsection(self):
        rows = _binding_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, TRANSITIONS)
        trigger = rows[0][2]
        self.assertEqual(
            _missing(
                trigger,
                (CREATE_SPEC_CITATION, "Scope verification", OWNER_TITLE),
            ),
            [],
            trigger,
        )

    def test_the_binding_row_is_not_the_worker_return_row(self):
        rows = _binding_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, TRANSITIONS)
        trigger = rows[0][2]
        self.assertNotIn("Worker returns", trigger)

    def test_the_lifecycle_has_the_binding_changed_sentence(self):
        sentence = _sentence_with(
            LIFECYCLE,
            "`binding_changed`",
            "`failed`",
            "`active_request_id`",
            "`null`",
            "`commit-docs.sh`",
        )
        self.assertTrue(_in_order(sentence, ("`failed`", "`active_request_id`", "`null`", "`commit-docs.sh`")), sentence)

    def test_the_lifecycle_sentence_places_the_reset_after_the_removal(self):
        sentence = _sentence_with(LIFECYCLE, "`binding_changed`", "`commit-docs.sh`")
        self.assertTrue(_in_order(sentence, ("`commit-docs.sh`", "after the removal of")), sentence)
        self.assertEqual(_missing(sentence, ("violations", "`rollback`")), [], sentence)

    def test_the_worker_return_row_is_still_found_exactly_once(self):
        rows = _worker_return_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, TRANSITIONS)
        self.assertTrue(_has(rows[0], "`failed`"))

    def test_the_abandoned_dispatch_row_is_still_found_exactly_once(self):
        rows = _abandoned_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, rows)
        self.assertTrue(_has(rows[0], "Abandoned dispatch"), rows[0])
        self.assertNotIn("`binding_changed`", rows[0])

    def test_the_existing_failure_field_row_stays_unchanged(self):
        rows = [
            r for r in _dispatched_lines(TRANSITIONS)
            if "`validator_failure`" in r and "`artifact_validation_failure`" in r
        ]
        self.assertEqual(len(rows), 1, rows)
        self.assertNotIn("`binding_changed`", rows[0])

    def test_the_discarded_stale_exception_lies_within_the_first_1500_characters(self):
        start = _PHASE_STATE.index("### active_request_id lifecycle")
        window = _PHASE_STATE[start:start + 1500]
        self.assertIn("discarded_stale", window)
        self.assertIn("keeps", window.lower())
        self.assertIn("**Exception**", window)

    def test_the_phase_state_matchers_fire_on_forged_text(self):
        forged = (
            "| `dispatched` | `needs_user_input` / `failed` | Worker returns |\n"
            "| `dispatched` | `failed` | Dispatch abandoned (Abandoned dispatch) |\n"
            "| `dispatched` | `failed` | A `binding_changed` result that Worker returns |\n"
        )
        self.assertEqual(len(_worker_return_rows(forged)), 2)
        self.assertEqual(len(_abandoned_rows(forged)), 1)
        self.assertEqual(_binding_rows("| `dispatched` | `failed` | Worker returns |\n"), [])
        self.assertEqual(
            _binding_rows("| `dispatched` | `completed` | A `binding_changed` result |\n"), []
        )
        before = (
            "A run abandoned after that commit moves to `failed` and resets "
            "`active_request_id` to `null` in one `commit-docs.sh` commit."
        )
        self.assertFalse(
            _has_sentence_with(before, "`binding_changed`", "`failed`", "`active_request_id`")
        )
        far = "x" * 1600 + " discarded_stale keeps"
        self.assertNotIn("discarded_stale", far[:1500])


if __name__ == "__main__":
    unittest.main()
