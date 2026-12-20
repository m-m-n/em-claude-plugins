"""Tests for task0001 (batch-quiet-output): the output-suppression
discipline SSOT section in `batch-mode.md`, and the one non-normative
cross-reference sentence added to `batch-terminal-line.md`.

Covers task0001 Acceptance Criteria
(feature-docs/batch-quiet-output/tasks/task0001.md):

- AC-1 (FR12, NFR4): `batch-mode.md` carries exactly one new level-2
  section defining the discipline, positioned after `## Reporting` as the
  document's last level-2 section; `## Terminal line` and `## Reporting`
  keep their headings and relative order; the Non-packet gates table still
  has exactly ten data rows with its catch-all wording intact.
- AC-2 (FR1, NFR1): the section states the discipline is active exactly
  when the current invocation's arguments contain `--batch`, that the
  workflow.yaml `batch` block never activates it, and that an interactive
  launch's output is unchanged.
- AC-3 (FR4, FR9, FR10): the section names all eight suppressed output
  kinds, each individually assertable, and states suppression targets
  main-context assistant text only.
- AC-4 (FR2, FR3, NFR2): the section defines the marker line exactly as
  IMPLEMENTATION.md D1 fixes it, names the three non-terminal turns in
  scope, and states the non-collision property by naming
  `references/batch-terminal-line.md` -- with that document's prefix
  literal, its eleven reason codes, its `no-step` sentinel, its four field
  names as a group, any `state={value}` shape and the bare `phase_done`
  literal all still absent from the whole file.
- AC-5 (FR5, FR6, FR8, NFR3): the section states the three exceptions; the
  stop/abort exception is a set-level rule referring to the terminal-line
  contract's stop-point coverage table (so all eleven of its stop points
  are covered) rather than an enumeration.
- AC-6 (FR11): the section carries the audit-item source map with one row
  per audit item `## Reporting` requires, and `## Reporting` carries a
  pointer sentence to it while its own item list is unchanged.
- AC-7 (FR7): `batch-terminal-line.md` differs only by the one
  cross-reference sentence inside `## No line on a wait turn`; its seven
  level-2 headings and their order are unchanged, and the marker prefix
  literal does not appear in it.

Test authoring follows `tests/test_batch_stop_contract.py`'s form: standard
library only, no import from another test module, constants re-declared
locally. Both documents are read so the module may hold BOTH prefix
literals -- that is how AC-4's non-collision check is realized (TS-3)
while the documents themselves stay literal-free of each other's prefix.

Matcher -> negative-proof inventory (Test Notes: every NEW matcher carries
a negative proof over a forged sample plus a non-vacuity guard; pure
regression guards over retained pre-change wording are exempt):

- `_assert_new_section_positioned_last` (section slicer / placement):
  negative proof `test_missing_new_section_is_rejected`; non-vacuity guard
  `test_forged_sections_without_new_heading_otherwise_well_formed`.
- `_assert_marker_line_format_stated` (marker-format matcher): negative
  proof `test_incomplete_marker_section_is_rejected`; non-vacuity guard
  `test_forged_marker_section_otherwise_well_formed`.
- `_assert_message_shape_disjointness_stated` (message-shape disjointness
  matcher; task0002/batch-structured-result-output replaces the original
  `_assert_non_collision_stated` here -- see the "Extended for task0002"
  note below): negative proof `test_missing_absence_signal_is_rejected`;
  non-vacuity guard `test_forged_disjointness_text_otherwise_well_formed`.
- `_assert_stop_abort_exception_is_set_level` (exception set-level-rule
  matcher): negative proofs `test_enumerated_stop_point_is_rejected` and
  `test_missing_table_reference_is_rejected`; non-vacuity guards
  `test_forged_enumeration_text_otherwise_well_formed` and
  `test_forged_no_table_reference_text_otherwise_well_formed`.
- `_assert_source_map_row_present` (source-map matcher): negative proof
  `test_missing_source_row_is_rejected`; non-vacuity guard
  `test_forged_source_map_missing_one_row_otherwise_well_formed`.

Regression guards over retained pre-change wording -- the ten-row
Non-packet gates table with its catch-all wording, the `## Reporting` item
list, and `batch-terminal-line.md`'s seven headings in order -- carry no
negative proof, per IMPLEMENTATION.md's Test authoring note.

TDD-awkward (Test Notes): there is no runtime behaviour to exercise here,
so "red" means the assertion fails against the current document text before
either document is edited.

Extended for task0002 (batch-codex-autonomous-decisions; see
feature-docs/batch-codex-autonomous-decisions/tasks/task0002.md AC-3, AC-4,
AC-5): `## Reporting`'s item list and the audit-item source map both gain
one item -- the autonomous fail-closed-route resolutions -- moving
`REPORTING_ITEM_LIST_SENTENCE` and `SOURCE_MAP_EXPECTATIONS` from six
entries to seven. `test_source_map_has_one_row_per_audit_item` and
`test_source_map_row_count_matches_reporting_item_count` are unmodified:
both are already generic over `SOURCE_MAP_EXPECTATIONS`'s length, so they
exercise the new item without any test-code change, exactly as task0005's
docstring (`tests/test_batch_quiet_output_audit_persistence.py`) already
relied on for its own new row.

Extended for task0003 (sca-file-tasks-robustness; see
feature-docs/sca-file-tasks-robustness/tasks/task0003.md AC-7, AC-8):
`## Reporting`'s item list and the audit-item source map both gain one
more item -- the incomplete triage filing -- moving
`REPORTING_ITEM_LIST_SENTENCE` and `SOURCE_MAP_EXPECTATIONS` from seven
entries to eight, in place. `test_source_map_has_one_row_per_audit_item`
and `test_source_map_row_count_matches_reporting_item_count` are unmodified
and exercise the new item through `SOURCE_MAP_EXPECTATIONS`' length.

Extended for task0002 (batch-structured-result-output; see
feature-docs/batch-structured-result-output/tasks/task0002.md AC-1..AC-7):
`## Terminal line` is renamed to `## Structured result` and now names
`references/batch-terminal-line.md` as the sole owner of the new eight-key
structured result, stating only WHEN it is emitted. The whole-file absence
set is retargeted to IMPLEMENTATION.md SC5: the eight-key field-name token
set (checked as `key=` / backtick-wrapped `key:` or `key=` / literal
`key: "`-shaped citations -- never a bare `key:` form, since several key
names, e.g. `detail`, `feature`, `branch`, `step`, are also ordinary
vocabulary already followed by a colon elsewhere in this document's
prose), the `state` and
`step` value domains (checked as `state=value` / `step=value`-shaped
citations, since several of those values -- `completed`, `stopped`,
`implement`, `review`, `verify` -- are likewise ordinary vocabulary here),
the `no-step` sentinel and the eleven-plus-one reason codes (checked bare,
since these are unambiguous), the reserved `none` value (checked as a
`reason=none`-shaped citation, since "none" alone is an ordinary word), and
the removed prefix literal `EM_WORKFLOW_TERMINAL:` (checked bare, unchanged
from before). `_assert_non_collision_stated` is replaced by
`_assert_message_shape_disjointness_stated`, matching the rewritten
"## Batch quiet output" paragraph that compares whole-message SHAPES now
that there is no terminal prefix left to compare against. `## Reporting`
gains the SC7 value-assignment paragraph; its own guard lives in
`tests/test_batch_quiet_output_audit_persistence.py`, not here (D3).

Extended by batch-structured-result-output/task0007 (review round 1 rework;
finding d48f305d463a7feb): `test_step_c_exception_stated` was RED at HEAD --
it pinned the literal `result following it`, wording that review round 1's
auto-fix never actually wrote into `batch-mode.md`. The assertion is
repaired to match the real text (`message preceding the final one` /
`final assistant message is the result alone`); the literal
`result following it` no longer occurs anywhere in this module. See
feature-docs/batch-structured-result-output/tasks/task0007.md AC-4.

Extended by batch-nonterminal-turn-result task0001 (IMPLEMENTATION.md D5:
task0001 owns the heading-list constant and the class that reads
`batch-terminal-line.md`; task0002 owns everything that reads
`batch-mode.md`): `CONTRACT_HEADINGS` names `## Result on a non-terminal
turn` in place of `## No result on a wait turn`, and the two wait-turn
tests of `TestContractDocumentUnchangedExceptOneSentence` are retargeted to
the new section (names kept for the records that cite them), with a negative
proof built from the pre-change section. `MARKER_PREFIX` stays defined,
because the `batch-mode.md` region still uses it.

Extended for task0002 (batch-nonterminal-turn-result; see
feature-docs/batch-nonterminal-turn-result/tasks/task0002.md AC-2, AC-3,
IMPLEMENTATION.md D5, D7): the marker line is retired. The regions that read
`batch-mode.md` are retargeted in place -- this task owns them; the
heading-list constant and the class that reads `batch-terminal-line.md`
(`CONTRACT_HEADINGS`, `TestContractDocumentUnchangedExceptOneSentence`)
belong to task0001 and are not edited here.

- `_assert_marker_line_format_stated` becomes
  `_assert_marker_line_definition_absent` (no prefix literal, no field list
  naming `phase` and `point`, no point-value set, no "marker line" wording).
  `TestMarkerFormatMatcherNegativeProof` keeps its class and method names
  (records of earlier features cite them) and now forges the real pre-change
  marker paragraph.
- `_assert_message_shape_disjointness_stated` becomes
  `_assert_disjointness_claim_absent_and_absence_signal_kept` (no
  "disjoint" claim, the "no result ... abnormal outcome" signal stays).
  `TestMessageShapeDisjointnessMatcherNegativeProof` keeps its names and now
  forges the real pre-change disjoint paragraph.
- `test_marker_line_format_stated` and `test_message_shape_disjointness_stated`
  keep their names and assert the retargeted matchers over `batch-mode.md`.
  `test_non_terminal_turns_paragraph_cites_the_ssot_result_section` is new.
- `MARKER_PREFIX`, `MARKER_FIELDS` and `POINT_VALUES` stay defined (D5): the
  absence matchers and the whole-file checks use them.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
CONTRACT_PATH = PLUGIN_ROOT / "references" / "batch-terminal-line.md"

# IMPLEMENTATION.md D1: this task's own new marker literal.
MARKER_PREFIX = "EM_WORKFLOW_PROGRESS:"
MARKER_FIELDS = ("phase", "point")
POINT_VALUES = ("wait", "launch", "wake")

# batch-terminal-line.md's own literals (D2, D6): used for absence checks
# in batch-mode.md, and for regression checks that batch-terminal-line.md
# itself still defines them unchanged. Re-declared locally rather than
# imported from tests/test_batch_stop_contract.py, per the cross-module
# isolation convention.
TERMINAL_PREFIX = "EM_WORKFLOW_TERMINAL:"
TERMINAL_REASON_CODES = (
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
    # Added by task-tier-reduction/task0004: the pre-run no-work stop.
    "no_work_required",
    # Added for task0002 (batch-structured-result-output): IMPLEMENTATION.md
    # SC5's reason-code member of the forbidden-literal set is now thirteen
    # values -- the twelve above plus this reserved, never-emitted one.
    "context_budget_reached",
)
TERMINAL_SENTINEL = "no-step"
TERMINAL_STATE_VALUES = ("completed", "stopped", "phase_done")
ONCE_BOUNDARY_STATE_VALUE = "phase_done"

# Added for task0002 (batch-structured-result-output), retargeting the old
# four-name TERMINAL_FIELD_NAME_TOKENS group check to IMPLEMENTATION.md SC5's
# full eight-key set. SC5 defines the forbidden shape as each key appearing
# as a `key:` or `key=`-shaped citation, never as a bare ordinary word --
# several of these key names (`feature`, `branch`, `step`, `detail`,
# `reason`) are themselves ordinary vocabulary used throughout batch-mode.md.
RESULT_KEY_TOKENS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

# batch-terminal-line.md's `step` value domain (`## Field values`): the seven
# workflow.yaml step ids. Checked only in `step=value`-shaped form (never
# bare), since most of these words -- `implement`, `review`, `verify` in
# particular -- are ordinary phase-name vocabulary used throughout
# batch-mode.md's own prose.
RESULT_STEP_VALUES = (
    "create-spec",
    "design",
    "create-plan",
    "implement",
    "review",
    "verify",
    "retrospect",
)

# batch-terminal-line.md's reserved `reason` value for the two non-stop
# terminal states. Checked only in `reason=none`-shaped form, since "none"
# alone is an ordinary word.
RESERVED_REASON_VALUE = "none"

# Retargeted by batch-structured-result-output task0001 (deviation, outside
# that task's own expected_files): that task rewrites
# batch-terminal-line.md's section layout from these seven headings to
# SC2's nine (renaming and splitting some, notably "Line format" -> "Result
# format" / "Escaping" and "No line on a wait turn" -> "No result on a wait
# turn"), and removes the `EM_WORKFLOW_TERMINAL:` prefix literal (SC6).
# This module's own AC-7 concern -- that batch-terminal-line.md changes by
# no more than this feature's one cross-reference sentence -- is unaffected
# by that unrelated, later rewrite; only the pinned shape below and the
# prefix-presence check just below track the rename/removal mechanically.
# Retargeted by emit-batch-result-script task0002: the script
# `scripts/emit-batch-result.py` now owns the escaping, the reason-code
# derivation and the consumer-constraint checks, so `## Escaping`,
# `## Stop reason codes` and `## Consumer constraints` are removed and six
# headings remain (the method name `test_seven_headings_unchanged_and_in_order`
# stays because records cite it).
CONTRACT_HEADINGS = [
    "Purpose",
    "Result format",
    "Field values",
    "Stop point coverage",
    # Retargeted by batch-nonterminal-turn-result task0001: "No result on a
    # wait turn" -> "Result on a non-terminal turn".
    "Result on a non-terminal turn",
    "Responsibility boundary",
]

# batch-mode.md's pre-existing level-2 headings, in order, BEFORE this
# task's new section is appended.
PRE_EXISTING_BATCH_MODE_HEADINGS = [
    "Purpose & activation",
    "Non-packet gates",
    "workflow.yaml `batch` block",
    # Renamed by task0002 (batch-structured-result-output), A2/IMPLEMENTATION.md
    # Naming: "Terminal line" -> "Structured result".
    "Structured result",
    "Reporting",
]

# Design item 2's eight suppressed output kinds, verbatim from the task
# plan -- each individually assertable.
SUPPRESSED_ITEMS = (
    "phase start/completion narration",
    "forwarding of sub-agent reports (implementer / reviewer / each worker)",
    "per-step interim summaries",
    "the review phase's Phase R6 report body",
    "the reconcile results the implement wake turn enumerates",
    "the verify result-summary body",
    "design-step progress",
    "the running presentation of Step A.5's command-approval results",
)

# The eight audit items `## Reporting` requires (its existing wording,
# verbatim), used both as a regression pin on that paragraph and as the key
# set for the audit-item source map (AC-6).
#
# Extended for task0002 (batch-codex-autonomous-decisions; see
# feature-docs/batch-codex-autonomous-decisions/tasks/task0002.md AC-3,
# AC-5): the relaxed route's autonomous fail-closed-route resolutions join
# the list as a seventh item, moving this pin from six items to seven --
# updated in place per IMPLEMENTATION.md C5, not deleted.
#
# Extended for task0003 (sca-file-tasks-robustness; see
# feature-docs/sca-file-tasks-robustness/tasks/task0003.md AC-7, AC-8): the
# incomplete triage filing joins the list as an eighth item, placed
# immediately before the kept integration branch name -- the pin moves from
# seven items to eight in place, no assertion deleted.
#
# Extended for large-diff-review-coverage task0006 (feature-docs/
# large-diff-review-coverage/tasks/task0006.md AC-4, AC-5): the review
# rounds' `unreviewed_perspectives` and `partially_reviewed_perspectives`
# join the list as a ninth item, placed after the autonomous
# fail-closed-route item and immediately before the incomplete triage
# filing item -- the pin moves from eight items to nine in place, no
# assertion deleted.
REPORTING_ITEM_LIST_SENTENCE = (
    "every auto-approved command string, every assumption recorded during "
    "create-spec/planning, auto-rework rounds consumed (review / verify), "
    "any deferred findings with their stable_ids, every unlisted-gate "
    "fallback resolution (gate / options / choice / Codex consulted or "
    "not), every autonomous fail-closed-route resolution (gate / option "
    "chosen / options not chosen / the discussion's key points / whether "
    "Codex was consulted / whether the Opus escalation ran, with its "
    "reasoning), every review round's `unreviewed_perspectives` and "
    "`partially_reviewed_perspectives`, each partial entry with its reason "
    "and its unreviewed files, every review round whose triage filing was "
    "incomplete (reported as \"triage filing incomplete\" with that "
    "round's unattempted packages), and the kept integration branch name"
)

# IMPLEMENTATION.md D4: audit item -> the phrase its source-map row must
# name. Nine items, matching `## Reporting`'s nine-item list above.
SOURCE_MAP_EXPECTATIONS = (
    ("auto-approved command string", "create-spec.command-approval"),
    ("assumption recorded during create-spec/planning", "phase-state"),
    ("Auto-rework rounds consumed", "batch` block"),
    ("deferred findings", "stable_id"),
    ("unlisted-gate fallback resolution", "phase-state"),
    ("autonomous fail-closed-route resolution", "phase-state"),
    ("unreviewed_perspectives", "partially_reviewed_perspectives"),
    ("triage filing incomplete", "unattempted_packages"),
    ("kept integration branch name", "parent_branch"),
)

HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses all whitespace runs (including line wraps) to a single
    space, matching tests/test_batch_stop_contract.py's convention, so a
    multi-word prose phrase check does not depend on exactly where the
    source file happens to wrap a line."""
    return re.sub(r"\s+", " ", text)


def _sections(text):
    """Splits `text` into a dict keyed by level-2 heading text (without the
    leading `## `), each value the body up to the next level-2 heading (or
    end of text). Dict insertion order matches document order."""
    matches = list(HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[start:end]
    return sections


def _table_rows(section_text):
    """Yields each data row of a Markdown table in `section_text` as a list
    of cell strings, skipping the header row and the `---` separator row,
    matching tests/test_batch_stop_contract.py's convention."""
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


def _extract_stop_point_keys(contract_text):
    """Extracts the set of backticked stop-point keys (first column) from
    the contract document's `## Stop point coverage` table."""
    section = _sections(contract_text)["Stop point coverage"]
    rows = _table_rows(section)
    keys = set()
    for row in rows:
        match = re.match(r"^`([^`]+)`$", row[0])
        if match:
            keys.add(match.group(1))
    return keys


# ---------------------------------------------------------------------------
# Matcher: new-section placement (section slicer)
# ---------------------------------------------------------------------------


def _assert_new_section_positioned_last(test, sections, heading, prior_headings):
    """Validates that `heading` is present in `sections`, is the LAST key,
    and every heading before it matches `prior_headings` exactly, in
    order (AC-1)."""
    test.assertIn(heading, sections, f"expected new section {heading!r} to exist")
    keys = list(sections.keys())
    test.assertEqual(keys[-1], heading, f"expected {heading!r} to be the last section")
    test.assertEqual(keys[:-1], prior_headings)


class TestNewSectionPlacementMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for `_assert_new_section_positioned_last`."""

    def test_forged_sections_without_new_heading_otherwise_well_formed(self):
        forged = {h: "" for h in PRE_EXISTING_BATCH_MODE_HEADINGS}
        self.assertEqual(list(forged.keys()), PRE_EXISTING_BATCH_MODE_HEADINGS)

    def test_missing_new_section_is_rejected(self):
        forged = {h: "" for h in PRE_EXISTING_BATCH_MODE_HEADINGS}
        with self.assertRaises(AssertionError):
            _assert_new_section_positioned_last(
                self, forged, "Batch quiet output", PRE_EXISTING_BATCH_MODE_HEADINGS
            )


# ---------------------------------------------------------------------------
# Matcher: marker-line format
# ---------------------------------------------------------------------------


def _assert_marker_line_definition_absent(test, text):
    """Validates that `text` carries no marker-line definition (AC-3 of
    batch-nonterminal-turn-result/task0002; retargeted from the former
    `_assert_marker_line_format_stated`, which pinned the definition as
    IMPLEMENTATION.md D1 of batch-quiet-output fixed it): no prefix
    literal, no two-field list naming `phase` and `point`, no point-value
    set, no one-physical-line guarantee, no "marker line" wording."""
    normalized = _normalize(text)
    test.assertNotIn(MARKER_PREFIX, text)
    test.assertFalse(
        all(f"`{field}`" in text for field in MARKER_FIELDS),
        "a field list naming both marker fields remains",
    )
    # Retargeted by emit-batch-result-script/task0004 (FR6): the stop points
    # `wait`, `launch` and `wake` are legitimately named, as the input of
    # `scripts/emit-batch-result.py`. What stays forbidden is the marker's
    # `point` field with its value set.
    test.assertFalse(
        "`point`" in text and all(f"`{value}`" in text for value in POINT_VALUES),
        "the marker's point-value set remains",
    )
    test.assertNotIn("one physical line", normalized)
    test.assertNotIn("marker line", normalized)


class TestMarkerFormatMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for
    `_assert_marker_line_definition_absent`. The class and method names are
    kept from batch-quiet-output/task0001 so the records that cite them keep
    resolving; the matcher they exercise now proves the definition is gone
    (batch-nonterminal-turn-result/task0002)."""

    # The real pre-change marker paragraph and its two field bullets.
    FORGED_PRE_CHANGE_MARKER_PARAGRAPH = (
        "**The marker line.** Prefix literal `EM_WORKFLOW_PROGRESS:` followed by\n"
        "one ASCII space, then exactly two `key=value` fields in fixed order:\n"
        "`phase`, then `point`. No space appears around `=`; a single ASCII space\n"
        "separates the two fields; the line is always exactly one physical line\n"
        "and the message consists of this line and nothing else.\n"
        "\n"
        "- `phase` — the `workflow.yaml` step id in effect for that turn (domain\n"
        "  owned by `references/workflow-schema.md`).\n"
        "- `point` — one of the closed set `wait`, `launch`, `wake`.\n"
    )
    FORGED_PREFIX_ONLY = (
        "Prefix literal `EM_WORKFLOW_PROGRESS:` is used for a non-terminal "
        "turn. It carries the `phase` field."
    )
    WELL_FORMED_NON_TERMINAL_TEXT = (
        "**Non-terminal turns.** A turn that ends without the run reaching "
        "any terminal state `references/batch-terminal-line.md` defines "
        "emits, as its final assistant message, ONLY the result that "
        "document defines under `## Result on a non-terminal turn`, and "
        "nothing else."
    )

    def test_forged_marker_section_otherwise_well_formed(self):
        # Non-vacuity: the forged paragraphs carry the real pre-change
        # fragments the rejections below are about, and a well-formed
        # sample without a marker definition is accepted.
        self.assertIn(MARKER_PREFIX, self.FORGED_PRE_CHANGE_MARKER_PARAGRAPH)
        self.assertIn("`phase`", self.FORGED_PRE_CHANGE_MARKER_PARAGRAPH)
        self.assertIn("`point`", self.FORGED_PRE_CHANGE_MARKER_PARAGRAPH)
        self.assertIn("one physical line", self.FORGED_PRE_CHANGE_MARKER_PARAGRAPH)
        self.assertIn(MARKER_PREFIX, self.FORGED_PREFIX_ONLY)
        self.assertIn("`phase`", self.FORGED_PREFIX_ONLY)
        _assert_marker_line_definition_absent(self, self.WELL_FORMED_NON_TERMINAL_TEXT)

    def test_point_value_set_alone_is_rejected(self):
        # emit-batch-result-script/task0004: the `point` field with its
        # closed value set is rejected even without the prefix literal and
        # without the `phase` field.
        forged = (
            "Each such turn carries a `point` field, one of the closed set "
            "`wait`, `launch`, `wake`."
        )
        self.assertNotIn(MARKER_PREFIX, forged)
        self.assertNotIn("`phase`", forged)
        with self.assertRaises(AssertionError):
            _assert_marker_line_definition_absent(self, forged)

    def test_stop_point_names_without_a_point_field_are_accepted(self):
        # emit-batch-result-script/task0004: naming the three stop points as
        # the script's input is not a marker-line definition.
        accepted = (
            "The stop point is `wait`, `launch` or `wake`, chosen by the "
            "first-match rule of the SSOT."
        )
        _assert_marker_line_definition_absent(self, accepted)

    def test_incomplete_marker_section_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_marker_line_definition_absent(
                self, self.FORGED_PRE_CHANGE_MARKER_PARAGRAPH
            )
        with self.assertRaises(AssertionError):
            _assert_marker_line_definition_absent(self, self.FORGED_PREFIX_ONLY)


# ---------------------------------------------------------------------------
# Matcher: message-shape disjointness statement
# ---------------------------------------------------------------------------
#
# Replaces task0001's `_assert_non_collision_stated` (task0002,
# batch-structured-result-output): the old matcher compared two PREFIXES
# (the marker's and the terminal line's). There is no terminal prefix left
# to compare against -- the structured result has no prefix at all -- so the
# rewritten paragraph instead compares whole-message SHAPES. See task0002.md
# AC-2, Design point 2.


def _assert_disjointness_claim_absent_and_absence_signal_kept(test, section_text):
    """Validates the discipline makes no claim that the two message shapes
    are disjoint, and keeps the "no result = abnormal outcome" signal
    (NFR6) (AC-3 of batch-nonterminal-turn-result/task0002; retargeted from
    the former `_assert_message_shape_disjointness_stated`, which required
    the disjointness statement). A non-terminal turn now emits a result, so
    the disjointness claim is retired; the absence signal stays. The
    removed terminal prefix literal is still never reproduced."""
    normalized = _normalize(section_text)
    test.assertNotIn("disjoint", normalized)
    test.assertNotIn("two message shapes", normalized)
    test.assertIn("no result", normalized)
    test.assertIn("abnormal outcome", normalized)
    test.assertNotIn(TERMINAL_PREFIX, section_text)


class TestMessageShapeDisjointnessMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for
    `_assert_disjointness_claim_absent_and_absence_signal_kept`. The class
    and method names are kept from batch-structured-result-output/task0002
    so the records that cite them keep resolving
    (batch-nonterminal-turn-result/task0002)."""

    FORGED_DISJOINT_NO_ABSENCE_SIGNAL = (
        f"A non-terminal turn's whole message begins with `{MARKER_PREFIX}`; "
        "a terminal turn's whole message is instead the structured result "
        "references/batch-terminal-line.md defines. The two message shapes "
        "are disjoint."
    )
    # The real pre-change disjoint paragraph: it keeps the absence signal
    # and carries the disjointness claim.
    FORGED_PRE_CHANGE_DISJOINT_PARAGRAPH = (
        "A non-terminal turn's whole message is one line beginning with the "
        "prefix literal `EM_WORKFLOW_PROGRESS:`; a terminal turn's whole "
        "message is instead the structured result "
        "`references/batch-terminal-line.md` defines. The two message shapes "
        "are disjoint, so a consumer that applies that document's parse to a "
        "non-terminal turn's output does not obtain a result. A turn that "
        "reaches no terminal state therefore produces no result, and a "
        "consumer that sees no result at the end of a RUN reads that absence "
        "as an abnormal outcome."
    )
    FORGED_NO_ABSENCE_SIGNAL_NO_DISJOINTNESS = (
        "A terminal turn's whole message is the structured result "
        "`references/batch-terminal-line.md` defines."
    )
    WELL_FORMED_ABSENCE_SIGNAL = (
        "A consumer that sees no result at the end of a run reads that "
        "absence as an abnormal outcome."
    )

    def test_forged_disjointness_text_otherwise_well_formed(self):
        # Non-vacuity: the forged pre-change paragraph genuinely carries the
        # absence signal (so its rejection below comes from the disjointness
        # claim alone), and a well-formed sample is accepted.
        self.assertIn(MARKER_PREFIX, self.FORGED_DISJOINT_NO_ABSENCE_SIGNAL)
        self.assertIn(
            "references/batch-terminal-line.md",
            self.FORGED_DISJOINT_NO_ABSENCE_SIGNAL,
        )
        self.assertIn("disjoint", self.FORGED_DISJOINT_NO_ABSENCE_SIGNAL)
        self.assertNotIn(TERMINAL_PREFIX, self.FORGED_DISJOINT_NO_ABSENCE_SIGNAL)
        self.assertIn("no result", self.FORGED_PRE_CHANGE_DISJOINT_PARAGRAPH)
        self.assertIn("abnormal outcome", self.FORGED_PRE_CHANGE_DISJOINT_PARAGRAPH)
        self.assertIn("disjoint", self.FORGED_PRE_CHANGE_DISJOINT_PARAGRAPH)
        _assert_disjointness_claim_absent_and_absence_signal_kept(
            self, self.WELL_FORMED_ABSENCE_SIGNAL
        )

    def test_missing_absence_signal_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_disjointness_claim_absent_and_absence_signal_kept(
                self, self.FORGED_NO_ABSENCE_SIGNAL_NO_DISJOINTNESS
            )
        with self.assertRaises(AssertionError):
            _assert_disjointness_claim_absent_and_absence_signal_kept(
                self, self.FORGED_DISJOINT_NO_ABSENCE_SIGNAL
            )

    def test_pre_change_disjoint_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_disjointness_claim_absent_and_absence_signal_kept(
                self, self.FORGED_PRE_CHANGE_DISJOINT_PARAGRAPH
            )


# ---------------------------------------------------------------------------
# Matcher: stop/abort exception as a set-level rule
# ---------------------------------------------------------------------------


def _assert_stop_abort_exception_is_set_level(test, exceptions_text, stop_point_keys):
    """Validates the stop/abort exception is stated as a SET-LEVEL rule
    over the terminal-line contract's stop-point coverage table, rather
    than an enumeration of individual stop points (AC-5, D7): the text
    must reference "stop-point coverage table" AND must not contain any
    individual stop-point key as a backticked literal."""
    normalized = _normalize(exceptions_text)
    test.assertIn("stop-point coverage table", normalized)
    for key in stop_point_keys:
        test.assertNotIn(
            f"`{key}`",
            exceptions_text,
            f"exception text enumerates stop point {key!r} instead of "
            "referring to the table as a set",
        )


class TestStopAbortExceptionMatcherNegativeProof(unittest.TestCase):
    """Negative proofs + non-vacuity guards for
    `_assert_stop_abort_exception_is_set_level`."""

    FORGED_ENUMERATION = (
        "A turn that reaches `stop-condition-2` or `stop-condition-3` keeps "
        "its full output, per the stop-point coverage table."
    )
    FORGED_NO_TABLE_REFERENCE = (
        "A turn that stops or aborts keeps its full output -- cause, "
        "affected paths, recovery hints."
    )

    def test_forged_enumeration_text_otherwise_well_formed(self):
        self.assertIn("stop-point coverage table", self.FORGED_ENUMERATION)

    def test_enumerated_stop_point_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_stop_abort_exception_is_set_level(
                self, self.FORGED_ENUMERATION, {"stop-condition-2", "stop-condition-3"}
            )

    def test_forged_no_table_reference_text_otherwise_well_formed(self):
        self.assertIn("stops or aborts", self.FORGED_NO_TABLE_REFERENCE)
        self.assertIn("full output", self.FORGED_NO_TABLE_REFERENCE)

    def test_missing_table_reference_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_stop_abort_exception_is_set_level(
                self, self.FORGED_NO_TABLE_REFERENCE, {"stop-condition-2"}
            )


# ---------------------------------------------------------------------------
# Matcher: audit-item source map
# ---------------------------------------------------------------------------


def _assert_source_map_row_present(test, table_text, item_phrase, source_phrase):
    """Validates that the source-map table contains a row naming
    `item_phrase` whose Persisted-source cell contains `source_phrase`
    (AC-6)."""
    rows = _table_rows(table_text)
    for row in rows:
        if item_phrase in row[0]:
            test.assertIn(
                source_phrase,
                row[1],
                f"row for {item_phrase!r} does not name source {source_phrase!r}",
            )
            return
    test.fail(f"no source-map row found for audit item {item_phrase!r}")


FORGED_SOURCE_MAP_MISSING_ONE_ROW = (
    "| Audit item | Persisted source |\n"
    "|---|---|\n"
    "| Every assumption recorded during create-spec/planning | "
    "`feature-docs/{feature}/phase-state/*.yaml` `answers` |\n"
    "| Auto-rework rounds consumed (review / verify) | "
    "`workflow.yaml`'s `batch` block |\n"
)


class TestSourceMapMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for `_assert_source_map_row_present`."""

    def test_forged_source_map_missing_one_row_otherwise_well_formed(self):
        rows = _table_rows(FORGED_SOURCE_MAP_MISSING_ONE_ROW)
        self.assertEqual(len(rows), 2)
        _assert_source_map_row_present(
            self,
            FORGED_SOURCE_MAP_MISSING_ONE_ROW,
            "assumption recorded during create-spec/planning",
            "phase-state",
        )

    def test_missing_source_row_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_source_map_row_present(
                self,
                FORGED_SOURCE_MAP_MISSING_ONE_ROW,
                "auto-approved command string",
                "create-spec.command-approval",
            )


# ---------------------------------------------------------------------------
# AC-1: new section exists, positioned last; pre-existing structure intact
# ---------------------------------------------------------------------------


class TestBatchModeSectionStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(BATCH_MODE_PATH)
        cls.sections = _sections(cls.text)

    def test_document_exists(self):
        self.assertTrue(BATCH_MODE_PATH.is_file())

    def test_new_section_positioned_last(self):
        _assert_new_section_positioned_last(
            self, self.sections, "Batch quiet output", PRE_EXISTING_BATCH_MODE_HEADINGS
        )

    def test_exactly_one_new_level_2_section(self):
        """AC-1: the pre-existing five headings plus exactly one new one --
        no additional level-2 heading was introduced."""
        self.assertEqual(len(self.sections), len(PRE_EXISTING_BATCH_MODE_HEADINGS) + 1)

    def test_structured_result_and_reporting_headings_present(self):
        # Renamed by task0002 (batch-structured-result-output): "Terminal
        # line" -> "Structured result" (A2). "Reporting" is unchanged.
        self.assertIn("Structured result", self.sections)
        self.assertIn("Reporting", self.sections)

    def test_non_packet_gates_table_still_has_ten_data_rows(self):
        rows = _table_rows(self.sections["Non-packet gates"])
        self.assertEqual(len(rows), 10)

    def test_non_packet_gates_catch_all_wording_intact(self):
        normalized = _normalize(self.sections["Non-packet gates"])
        self.assertIn(
            "Any other non-packet `AskUserQuestion` site not listed above",
            normalized,
        )


# ---------------------------------------------------------------------------
# AC-2: activation
# ---------------------------------------------------------------------------


class TestActivation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(BATCH_MODE_PATH))["Batch quiet output"]
        cls.normalized = _normalize(cls.section)

    def test_active_exactly_when_batch_flag_present(self):
        self.assertIn(
            "Active exactly when the current invocation's arguments "
            "contain `--batch`",
            self.normalized,
        )

    def test_batch_block_never_activates_it(self):
        self.assertIn("`batch` block", self.section)
        self.assertIn("never activates it", self.normalized)

    def test_interactive_launch_unaffected(self):
        self.assertIn("interactive launch", self.normalized)
        self.assertIn("unaffected", self.normalized)


# ---------------------------------------------------------------------------
# AC-3: suppressed scope + what is NOT touched
# ---------------------------------------------------------------------------


class TestSuppressedScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(BATCH_MODE_PATH))["Batch quiet output"]
        cls.normalized = _normalize(cls.section)

    def test_all_eight_suppressed_items_named(self):
        for item in SUPPRESSED_ITEMS:
            with self.subTest(item=item):
                self.assertIn(item, self.normalized)

    def test_suppression_targets_main_context_assistant_text_only(self):
        self.assertIn("main-context assistant text only", self.normalized)

    def test_file_writes_and_commits_unchanged(self):
        self.assertIn("file writes and commits", self.normalized)

    def test_gate_resolution_unchanged(self):
        self.assertIn("gate resolution", self.normalized)

    def test_auto_rework_caps_unchanged(self):
        self.assertIn("auto-rework caps", self.normalized)

    def test_counters_and_status_transitions_unchanged(self):
        self.assertIn("counters", self.normalized)
        self.assertIn("status transitions", self.normalized)
        self.assertIn("same path as before", self.normalized)


# ---------------------------------------------------------------------------
# AC-4: non-terminal turns, marker line, non-collision, whole-file absence
# ---------------------------------------------------------------------------


class TestNonTerminalTurnsAndMarkerLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(BATCH_MODE_PATH)
        cls.section = _sections(cls.text)["Batch quiet output"]
        cls.normalized = _normalize(cls.section)

    def test_three_non_terminal_turns_named(self):
        self.assertIn("stop condition 5's wait turn", self.normalized)
        self.assertIn("implement phase's launch turn", self.normalized)
        self.assertIn("its wake turn", self.normalized)

    def test_marker_line_format_stated(self):
        # Name kept from batch-quiet-output/task0001 (records cite it).
        # Retargeted by batch-nonterminal-turn-result/task0002: the marker
        # line is retired, so this now proves its definition is absent.
        _assert_marker_line_definition_absent(self, self.text)

    def test_message_shape_disjointness_stated(self):
        # Name kept from batch-structured-result-output/task0002 (records
        # cite it). Retargeted by batch-nonterminal-turn-result/task0002:
        # the disjointness claim is retired, the absence signal stays.
        _assert_disjointness_claim_absent_and_absence_signal_kept(self, self.section)

    def test_non_terminal_turns_paragraph_cites_the_ssot_result_section(self):
        # Added by batch-nonterminal-turn-result/task0002 (IMPLEMENTATION.md
        # SC2): the paragraph that named the marker line now cites the SSOT
        # path together with the section heading. The full matcher and its
        # negative proofs live in tests/test_nonterminal_result_batch_mode.py.
        paragraph = self.section[self.section.index("**Non-terminal turns.**"):]
        paragraph = _normalize(paragraph.split("\n\n", 1)[0])
        self.assertIn("references/batch-terminal-line.md", paragraph)
        self.assertIn("## Result on a non-terminal turn", paragraph)
        self.assertIn("final assistant message", paragraph)
        self.assertIn("and nothing else", paragraph)

    def test_non_terminal_turns_paragraph_names_the_script_output(self):
        # Added by emit-batch-result-script/task0004 (FR6, FR7): the
        # paragraph names the output of `scripts/emit-batch-result.py` with
        # the stop point `wait`, `launch` or `wake`, chosen by the
        # first-match rule of `## Result on a non-terminal turn`, and no
        # longer says that the SSOT owns the result's format.
        paragraph = self.section[self.section.index("**Non-terminal turns.**"):]
        paragraph = _normalize(paragraph.split("\n\n", 1)[0])
        self.assertIn("ONLY the output of `scripts/emit-batch-result.py`", paragraph)
        for stop_point in ("`wait`", "`launch`", "`wake`"):
            with self.subTest(stop_point=stop_point):
                self.assertIn(stop_point, paragraph)
        self.assertTrue(
            any(
                "first-match rule" in sentence
                and "references/batch-terminal-line.md" in sentence
                and "## Result on a non-terminal turn" in sentence
                for sentence in re.split(r"(?<=[.!?])\s+", paragraph)
            ),
            "no sentence names the first-match rule of the SSOT's section",
        )
        self.assertNotIn("owns the result's format and values", paragraph)

    def test_whole_file_absence_of_terminal_prefix(self):
        self.assertNotIn(TERMINAL_PREFIX, self.text)

    def test_whole_file_absence_of_reason_codes(self):
        for code in TERMINAL_REASON_CODES:
            with self.subTest(code=code):
                self.assertNotIn(code, self.text)

    def test_whole_file_absence_of_no_step_sentinel(self):
        self.assertNotIn(TERMINAL_SENTINEL, self.text)

    def test_whole_file_absence_of_key_shaped_citations(self):
        # Retargeted by task0002 (batch-structured-result-output) from the
        # old four-name group-presence heuristic to IMPLEMENTATION.md SC5's
        # full eight-key set, checked in shaped-citation forms only -- never
        # a bare `key:` form, since several key names are also ordinary
        # English words followed by a colon in unrelated prose already
        # present in this document (e.g. "Full detail:", "reason ..." --
        # see the docstring's Edge case note). `key=` alone is safe to check
        # bare: unlike a trailing colon, "=" does not occur in this
        # document's ordinary prose. `key: "` (colon, space, opening quote)
        # is checked as the literal shape of the SSOT's own YAML citation
        # (e.g. `state: "stopped"`), which IS unambiguous.
        for key in RESULT_KEY_TOKENS:
            for shape in (f"{key}=", f"`{key}:`", f"`{key}=`", f'{key}: "'):
                with self.subTest(shape=shape):
                    self.assertNotIn(shape, self.text)

    def test_whole_file_absence_of_state_value_shape(self):
        for value in TERMINAL_STATE_VALUES:
            for spelling in (f"state={value}", f"`state={value}`", f'"state={value}"'):
                with self.subTest(spelling=spelling):
                    self.assertNotIn(spelling, self.text)

    def test_whole_file_absence_of_bare_phase_done_literal(self):
        self.assertNotIn(ONCE_BOUNDARY_STATE_VALUE, self.text)

    def test_whole_file_absence_of_step_value_shape(self):
        # Added by task0002 (batch-structured-result-output): the `step`
        # value domain, checked shaped -- several of these words (`implement`,
        # `review`, `verify`) are ordinary phase-name vocabulary used
        # throughout batch-mode.md's own prose, so only the shaped citation
        # is forbidden.
        for value in RESULT_STEP_VALUES:
            for spelling in (f"step={value}", f"`step={value}`", f'"step={value}"'):
                with self.subTest(spelling=spelling):
                    self.assertNotIn(spelling, self.text)

    def test_whole_file_absence_of_reserved_reason_value_shape(self):
        # Added by task0002 (batch-structured-result-output): the reserved
        # `none` reason value, checked shaped since "none" alone is an
        # ordinary word.
        value = RESERVED_REASON_VALUE
        for spelling in (
            f"reason={value}",
            f"`reason={value}`",
            f'"reason={value}"',
        ):
            with self.subTest(spelling=spelling):
                self.assertNotIn(spelling, self.text)


# ---------------------------------------------------------------------------
# AC-5: exceptions
# ---------------------------------------------------------------------------


class TestExceptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(BATCH_MODE_PATH))["Batch quiet output"]
        cls.normalized = _normalize(cls.section)
        cls.stop_point_keys = _extract_stop_point_keys(_read(CONTRACT_PATH))

    def test_stop_point_coverage_table_has_twelve_keys(self):
        """Non-vacuity for the coverage read: the contract's stop-point
        coverage table extracts to fourteen keys (task-tier-reduction/
        task0004 adds `no-work-required`; stop-reason-coverage/task0001
        adds `command-refusal` and `unmapped-terminating-stop` -- a
        surprise pin outside that task's own expected_files, minimally
        synced per IMPLEMENTATION.md's Risk Assessment), matching the real
        document -- proves the set-level rule below actually ranges over
        all fourteen, per Test Notes. git-binding-change-stop/task0003 adds
        `git-binding-changed`, so the table extracts to fifteen keys (the
        method name is kept because other records cite it by ID)."""
        self.assertEqual(len(self.stop_point_keys), 15)

    def test_stop_abort_exception_is_set_level_rule(self):
        _assert_stop_abort_exception_is_set_level(
            self, self.section, self.stop_point_keys
        )

    def test_stop_abort_exception_keeps_full_output(self):
        self.assertIn("keeps its full output", self.normalized)

    def test_step_c_exception_stated(self):
        self.assertIn(
            "Step C's completion processing emits its final report in full",
            self.normalized,
        )
        # Repaired by task0007 (review round 1 rework, finding
        # d48f305d463a7feb): the pre-round-1 wording this assertion used to
        # pin -- "the terminal line appended after it" / "the result
        # following it" -- never landed in `batch-mode.md`'s actual text.
        # The real wording states WHICH message carries Step C's report
        # (preceding the final one) and that the final assistant message is
        # the result alone; this assertion is retargeted to that text
        # instead of the never-shipped literal.
        self.assertIn("message preceding the final one", self.normalized)
        self.assertIn("final assistant message is the result alone", self.normalized)

    def test_once_boundary_exception_stated(self):
        self.assertIn("`--once` phase-boundary turn", self.section)
        self.assertIn("withholds all other narration", self.normalized)


# ---------------------------------------------------------------------------
# AC-6: audit-item source map + Reporting pointer sentence
# ---------------------------------------------------------------------------


class TestAuditItemSourceMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sections = _sections(_read(BATCH_MODE_PATH))
        cls.quiet_section = cls.sections["Batch quiet output"]
        cls.reporting_section = cls.sections["Reporting"]

    def test_reporting_item_list_unchanged(self):
        self.assertIn(
            REPORTING_ITEM_LIST_SENTENCE, _normalize(self.reporting_section)
        )

    def test_reporting_carries_pointer_sentence(self):
        self.assertIn(
            "Batch quiet output", self.reporting_section,
            "## Reporting does not point at the new section by name",
        )

    def test_source_map_has_one_row_per_audit_item(self):
        for item_phrase, source_phrase in SOURCE_MAP_EXPECTATIONS:
            with self.subTest(item=item_phrase):
                _assert_source_map_row_present(
                    self, self.quiet_section, item_phrase, source_phrase
                )

    def test_source_map_row_count_matches_reporting_item_count(self):
        # The source-map table lives inside the "Batch quiet output"
        # section; locate its rows directly (the section may also contain
        # the marker-format bullets, which are not table rows).
        rows = _table_rows(self.quiet_section)
        self.assertEqual(len(rows), len(SOURCE_MAP_EXPECTATIONS))


# ---------------------------------------------------------------------------
# AC-7: batch-terminal-line.md regression + one new sentence
# ---------------------------------------------------------------------------


NONTERMINAL_SECTION_HEADING = "Result on a non-terminal turn"

# The pre-change wait-turn section body (it carried this feature's one
# cross-reference sentence), verbatim from the base commit of
# batch-nonterminal-turn-result task0001.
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


def _assert_nonterminal_section_names_turns_without_batch_mode(test, section):
    """The section names stop condition 5 and implement's launch and wake
    turns, and neither points at `references/batch-mode.md` nor says that
    such a turn emits no result."""
    normalized = _normalize(section)
    test.assertIn("stop condition 5", normalized)
    test.assertIn("`launch`", section)
    test.assertIn("`wake`", section)
    test.assertIn("`wait`", section)
    test.assertNotIn("references/batch-mode.md", section)
    test.assertNotIn("emits no result", normalized)


class TestContractDocumentUnchangedExceptOneSentence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        cls.sections = _sections(cls.text)

    def test_document_exists(self):
        self.assertTrue(CONTRACT_PATH.is_file())

    def test_seven_headings_unchanged_and_in_order(self):
        self.assertEqual(list(self.sections.keys()), CONTRACT_HEADINGS)

    def test_prefix_literal_unchanged(self):
        # Retargeted by batch-structured-result-output task0001 (deviation):
        # SC6 removes this literal from batch-terminal-line.md entirely, so
        # "unchanged" now means "still absent", not "still present".
        self.assertNotIn(TERMINAL_PREFIX, self.text)

    def test_reason_codes_unchanged(self):
        for code in TERMINAL_REASON_CODES:
            with self.subTest(code=code):
                self.assertIn(code, self.text)

    def test_stop_point_table_row_count_unchanged(self):
        # task-tier-reduction/task0004 adds one row (`no-work-required`).
        # stop-reason-coverage/task0001 adds two more (`command-refusal`,
        # `unmapped-terminating-stop`) -- a surprise pin outside that
        # task's own expected_files, minimally synced per
        # IMPLEMENTATION.md's Risk Assessment.
        # git-binding-change-stop/task0003 adds one more row
        # (`git-binding-changed`).
        rows = _table_rows(self.sections["Stop point coverage"])
        self.assertEqual(len(rows), 15)

    def test_marker_prefix_literal_absent(self):
        self.assertNotIn(MARKER_PREFIX, self.text)

    def test_no_line_on_wait_turn_section_gains_cross_reference(self):
        # Retargeted by batch-nonterminal-turn-result task0001 (method name
        # kept: other features' records cite it by ID). The section is now
        # `## Result on a non-terminal turn`, which names the turns it
        # covers and no longer points at `references/batch-mode.md` for what
        # such a turn emits: the cross-reference sentence this test used to
        # pin is gone on purpose.
        section = self.sections[NONTERMINAL_SECTION_HEADING]
        _assert_nonterminal_section_names_turns_without_batch_mode(self, section)

    def test_new_sentence_does_not_restate_marker_prefix(self):
        section = self.sections[NONTERMINAL_SECTION_HEADING]
        self.assertNotIn(MARKER_PREFIX, section)

    def test_pre_change_wait_turn_section_is_rejected(self):
        # Negative proof (batch-nonterminal-turn-result task0001): the
        # pre-change section still cites `references/batch-mode.md` and
        # names the same turns, but says that such a turn emits no result.
        normalized = _normalize(PRE_CHANGE_WAIT_TURN_SECTION)
        self.assertIn("references/batch-mode.md", PRE_CHANGE_WAIT_TURN_SECTION)
        self.assertIn("Develop's stop condition 5", normalized)
        self.assertIn("Implement's launch turn and wake turn", normalized)
        with self.assertRaises(AssertionError):
            _assert_nonterminal_section_names_turns_without_batch_mode(
                self, PRE_CHANGE_WAIT_TURN_SECTION
            )

    def test_real_section_with_a_batch_mode_pointer_is_rejected(self):
        real = self.sections[NONTERMINAL_SECTION_HEADING]
        forged = real + "What such a turn emits is defined in `references/batch-mode.md`.\n"
        with self.assertRaises(AssertionError):
            _assert_nonterminal_section_names_turns_without_batch_mode(self, forged)


if __name__ == "__main__":
    unittest.main()
