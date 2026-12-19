"""Tests for task0001: the review-evaluation-contract.md SSOT document.

Covers task0001 Acceptance Criteria
(feature-docs/llm-led-review/tasks/task0001.md):

- AC-1: `em-workflow/references/review-evaluation-contract.md` exists and
  states the fail-closed resolution order for itself, including the
  explicit prohibition on resolving from the current working directory.
- AC-2: the document names every input field of IMPLEMENTATION.md's
  "Evaluator input block" row verbatim, and names the per-entry keys of
  `perspectives_dispatched` and `reviewer_outputs`.
- AC-3: the document names every root field and every finding field of the
  "Evaluator output object" row verbatim, and defines `recommended_action`
  as the closed set `auto_fix` / `another_round` / `rework` / `complete`.
- AC-4: `stable_id`, `sources` and `category` are orchestrator-owned, and
  the evaluation is advisory with respect to the next action.
- AC-5: reviewer output is untrusted data, an injection attempt becomes a
  finding under a dispatched perspective, and the evaluator's own output
  is untrusted to the orchestrator.
- AC-6: the read-only constraint, the <= 10-file verification read budget,
  and the degradation statement.
- AC-7: this module and check-plugin-invariants.py both exit 0 (verified by
  running them, not asserted inside this module).

Field-name vocabularies are derived directly from
feature-docs/llm-led-review/IMPLEMENTATION.md's Shared Components table
rather than hand-copied (task0001.md Test Notes: "that table, not this
plan, is the source when the two ever disagree"). Each hardcoded candidate
tuple below is confirmed present in its owning row by a self-check test, so
a future edit to IMPLEMENTATION.md that drops or renames a field is caught
here instead of silently drifting from the shipped document.

Also covers task0006 (rework round 1) Acceptance Criteria
(feature-docs/llm-led-review/tasks/task0006.md) over this same document,
in classes prefixed `TestTask0006`:

- AC-2: `dismissed_sites` is an always-present root field with a defined
  entry shape (`file`, `line`, `run_id`, `reason`).
- AC-4: the Independent Inspection Duty and the per-perspective coverage
  statement, plus the unchanged fixed 10-file Read-Only Constraint budget.
- AC-5: `source_run_ids` has zero occurrences in this document; `sources`
  is the finding field name and the orchestrator-overwrite /
  `claude:evaluator` fallback rule is still stated.
- AC-6: the Ownership Boundary's `category` rule reads as equality with
  the dispatched perspective of the finding's source run(s), not
  membership in the round's perspective set, and still says "drop
  unconditionally" / "never relabel".
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
IMPLEMENTATION_PATH = (
    REPO_ROOT / "feature-docs" / "llm-led-review" / "IMPLEMENTATION.md"
)
CONTRACT_DOC_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapses runs of whitespace (including the hard line-wraps this
    repository's Markdown prose uses) to a single space, so a literal
    multi-word phrase check does not spuriously fail merely because the
    source wrapped a line between two of its words."""
    return re.sub(r"\s+", " ", text)


def _has_exact_token(text, token):
    """True iff `token` occurs as an exact inline-code span, not merely as a
    substring of a longer identifier or of surrounding prose.

    Edge case (task0001.md Test Notes, matching the precedent in
    tests/test_worker_contract_docs.py): a field present in the document but
    spelled differently, or only appearing inside unrelated prose, must NOT
    satisfy this check.
    """
    pattern = r"`" + re.escape(token) + r"`"
    return re.search(pattern, text) is not None


def _shared_components_contract_cell(text, row_label):
    """Returns the 'Contract' cell (the 3rd data column) of the Shared
    Components table row whose first cell is exactly `row_label`, verbatim
    from IMPLEMENTATION.md. Row is | Component | Responsibility | Contract |
    Used by tasks |."""
    pattern = re.compile(
        r"^\|\s*" + re.escape(row_label) + r"\s*\|(.*?)\|(.*?)\|(.*?)\|\s*$",
        re.MULTILINE,
    )
    match = pattern.search(text)
    assert match, f"expected a Shared Components row for {row_label!r}"
    return match.group(2)


class ImplementationFixtures:
    """Parses IMPLEMENTATION.md's Shared Components table once."""

    _text = None

    @classmethod
    def text(cls):
        if cls._text is None:
            cls._text = _read(IMPLEMENTATION_PATH)
        return cls._text

    @classmethod
    def input_block_cell(cls):
        return _shared_components_contract_cell(cls.text(), "Evaluator input block")

    @classmethod
    def output_object_cell(cls):
        return _shared_components_contract_cell(cls.text(), "Evaluator output object")

    @classmethod
    def recommended_action_cell(cls):
        return _shared_components_contract_cell(
            cls.text(), "`recommended_action` vocabulary"
        )

    @classmethod
    def accountability_field_cell(cls):
        return _shared_components_contract_cell(
            cls.text(), "Evaluator accountability field (rework round 1)"
        )

    @classmethod
    def finding_source_field_cell(cls):
        return _shared_components_contract_cell(
            cls.text(), "Evaluator finding source field (rework round 1)"
        )

    @classmethod
    def degradation_marker_cell(cls):
        return _shared_components_contract_cell(
            cls.text(), "Evaluator run degradation marker (rework round 1)"
        )


# Candidate vocabularies, each confirmed present in its owning
# IMPLEMENTATION.md Shared Components row by
# TestImplementationFixturesSelfCheck below -- this is the mechanism that
# keeps these tuples from drifting out of sync with IMPLEMENTATION.md.
INPUT_BLOCK_TOP_LEVEL_FIELDS = (
    "evaluation_contract_path",
    "project_root",
    "review_mode",
    "changed_files",
    "round",
    "cross_validation",
    "perspectives_dispatched",
    "reviewer_outputs",
    "round_context",
    "spec_path",
)

PERSPECTIVES_DISPATCHED_ENTRY_FIELDS = (
    "run_id",
    "perspective",
    "role",
    "status",
    "skip_reason",
    "model",
)

REVIEWER_OUTPUTS_ENTRY_FIELDS = ("run_id",)

OUTPUT_ROOT_FIELDS = (
    "findings",
    "round_summary",
    "recommended_action",
    "action_rationale",
)

FINDING_FIELDS = (
    "stable_id",
    "severity",
    "category",
    "file",
    "line",
    "title",
    "description",
    "suggestion",
    "sources",
    "confidence",
)

RECOMMENDED_ACTION_VOCAB = ("auto_fix", "another_round", "rework", "complete")

# Fields review-output-schema.json / review-protocol.md own that must NOT be
# restated by this task's document as if they belonged to the evaluator's
# own object (Test Notes edge case: the SSOT split must not silently rot).
REVIEWER_ONLY_ROOT_FIELDS = ("skipped",)
REVIEWER_ONLY_FINDING_FIELDS = ("line_end",)
RETRYABLE_SKIP_VOCAB = ("rate_limited", "budget_exhausted", "harness_unavailable")

# task0006 (rework round 1) candidate vocabularies, each confirmed present
# in its owning IMPLEMENTATION.md Shared Components row (a NEW row added
# this rework round, separate from the original "Evaluator output object"
# row above) by TestTask0006ImplementationFixturesSelfCheck below.
DISMISSED_SITES_ROOT_FIELD = "dismissed_sites"
DISMISSED_SITE_ENTRY_FIELDS = ("file", "line", "run_id", "reason")
RETIRED_FINDING_SOURCE_FIELD = "source_run_ids"
DEGRADATION_MARKER_LITERALS = ("status: completed", "degraded: true", "status: failed")


class TestImplementationFixturesSelfCheck(unittest.TestCase):
    """Non-vacuity guard: proves the hardcoded vocabularies above are
    actually present in IMPLEMENTATION.md's own Shared Components rows, not
    merely asserted against the shipped document below."""

    def test_input_block_cell_contains_every_top_level_field(self):
        cell = ImplementationFixtures.input_block_cell()
        for field in INPUT_BLOCK_TOP_LEVEL_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_input_block_cell_contains_perspectives_dispatched_entry_fields(self):
        cell = ImplementationFixtures.input_block_cell()
        for field in PERSPECTIVES_DISPATCHED_ENTRY_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_input_block_cell_contains_reviewer_outputs_entry_fields(self):
        cell = ImplementationFixtures.input_block_cell()
        for field in REVIEWER_OUTPUTS_ENTRY_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_output_object_cell_contains_every_root_field(self):
        cell = ImplementationFixtures.output_object_cell()
        for field in OUTPUT_ROOT_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_output_object_cell_contains_every_finding_field(self):
        # `sources` supersedes the original row's `source_run_ids` as of
        # the rework-round rename (task0006 D-F / AC-5); the current truth
        # is the UNION of the original row and the rename's own row, not
        # either row alone.
        cell = (
            ImplementationFixtures.output_object_cell()
            + " "
            + ImplementationFixtures.finding_source_field_cell()
        )
        for field in FINDING_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_recommended_action_cell_contains_every_vocabulary_value(self):
        cell = ImplementationFixtures.recommended_action_cell()
        for value in RECOMMENDED_ACTION_VOCAB:
            self.assertTrue(_has_exact_token(cell, value), value)


class TestTask0006ImplementationFixturesSelfCheck(unittest.TestCase):
    """Non-vacuity guard for task0006's own candidate vocabularies (rework
    round 1), proving each is present in its owning NEW IMPLEMENTATION.md
    Shared Components row."""

    def test_accountability_field_cell_contains_dismissed_sites_and_entry_shape(self):
        cell = ImplementationFixtures.accountability_field_cell()
        self.assertTrue(_has_exact_token(cell, DISMISSED_SITES_ROOT_FIELD))
        for field in DISMISSED_SITE_ENTRY_FIELDS:
            self.assertTrue(_has_exact_token(cell, field), field)

    def test_finding_source_field_cell_documents_the_rename(self):
        cell = ImplementationFixtures.finding_source_field_cell()
        self.assertTrue(_has_exact_token(cell, "sources"))
        self.assertTrue(_has_exact_token(cell, RETIRED_FINDING_SOURCE_FIELD))

    def test_degradation_marker_cell_documents_the_recorded_values(self):
        cell = ImplementationFixtures.degradation_marker_cell()
        for literal in DEGRADATION_MARKER_LITERALS:
            self.assertIn(literal, cell)


class TestContractDocExists(unittest.TestCase):
    def test_file_exists(self):
        self.assertTrue(
            CONTRACT_DOC_PATH.is_file(),
            f"expected {CONTRACT_DOC_PATH} to exist (AC-1)",
        )


class TestFailClosedResolution(unittest.TestCase):
    """AC-1."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_states_orchestrator_supplied_path_is_preferred(self):
        lowered = self.text.lower()
        self.assertIn("evaluation_contract_path", self.text)
        self.assertIn("fail-closed", lowered)

    def test_states_missing_file_fails_closed_with_no_silent_fallback(self):
        normalized = _normalize_ws(self.text).lower()
        self.assertIn("no silent fallback", normalized)

    def test_states_plugin_root_fallback(self):
        self.assertIn("CLAUDE_PLUGIN_ROOT", self.text)

    def test_states_trusted_plugin_install_locations_fallback(self):
        lowered = self.text.lower()
        self.assertIn("trusted plugin install locations", lowered)
        self.assertIn("em-workflow", self.text)

    def test_explicitly_prohibits_resolving_from_cwd(self):
        normalized = _normalize_ws(self.text).lower()
        self.assertIn("current working directory", normalized)
        idx = normalized.index("current working directory")
        window = normalized[max(0, idx - 60) : idx]
        self.assertIn("never", window)

    def test_states_same_order_reviewers_resolve_protocol_path(self):
        self.assertIn("protocol_path", self.text)
        self.assertIn("review-protocol.md", self.text)


class TestInputBlockFields(unittest.TestCase):
    """AC-2."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_documents_every_top_level_input_field(self):
        for field in INPUT_BLOCK_TOP_LEVEL_FIELDS:
            self.assertTrue(
                _has_exact_token(self.text, field), f"missing input field {field!r}"
            )

    def test_documents_perspectives_dispatched_entry_keys(self):
        found = False
        for m in re.finditer(re.escape("perspectives_dispatched"), self.text):
            window = self.text[m.start() : m.start() + 600]
            if all(
                _has_exact_token(window, f) for f in PERSPECTIVES_DISPATCHED_ENTRY_FIELDS
            ):
                found = True
                break
        self.assertTrue(
            found, "expected one window naming every perspectives_dispatched entry key"
        )

    def test_documents_reviewer_outputs_entry_keys(self):
        found = False
        for m in re.finditer(re.escape("reviewer_outputs"), self.text):
            window = self.text[m.start() : m.start() + 400]
            if all(_has_exact_token(window, f) for f in REVIEWER_OUTPUTS_ENTRY_FIELDS):
                found = True
                break
        self.assertTrue(
            found, "expected a window naming reviewer_outputs entry key run_id"
        )

    def test_marks_spec_path_as_conditional_on_spec_perspective(self):
        idx = self.text.index("`spec_path`")
        window = self.text[idx : idx + 200].lower()
        self.assertIn("only when", window)
        self.assertIn("spec", window)

    def test_lessons_input_is_retired(self):
        self.assertNotIn("`lessons`", self.text)


class TestOutputObjectFields(unittest.TestCase):
    """AC-3."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_documents_every_root_field(self):
        for field in OUTPUT_ROOT_FIELDS:
            self.assertTrue(
                _has_exact_token(self.text, field), f"missing root field {field!r}"
            )

    def test_documents_every_finding_field(self):
        for field in FINDING_FIELDS:
            self.assertTrue(
                _has_exact_token(self.text, field), f"missing finding field {field!r}"
            )

    def test_documents_recommended_action_closed_vocabulary(self):
        for value in RECOMMENDED_ACTION_VOCAB:
            self.assertTrue(
                _has_exact_token(self.text, value),
                f"missing recommended_action value {value!r}",
            )

    def test_states_object_returned_alone_no_prose(self):
        lowered = self.text.lower()
        self.assertIn("no prose", lowered)

    def test_states_every_field_always_present_unknown_line_null(self):
        lowered = self.text.lower()
        self.assertIn("always present", lowered)
        self.assertIn("null", lowered)


class TestOwnershipBoundary(unittest.TestCase):
    """AC-4."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_states_stable_id_orchestrator_owned_and_recomputed(self):
        # Scoped to the Ownership Boundary section's own `stable_id` bullet
        # (not merely the first `stable_id` mention in the document, which
        # is now the Output Object's finding-field list -- task0006 added
        # the `dismissed_sites` entry-shape paragraph between that list and
        # this section).
        section_idx = self.text.index("## Ownership Boundary")
        section = self.text[section_idx:]
        idx = section.index("`stable_id`")
        window = section[idx : idx + 400].lower()
        self.assertIn("recomputed", window)

    def test_states_sources_derived_from_evaluator_supplied_run_ids(self):
        # task0006 D-F / AC-5: the finding field is `sources` (the old name
        # `source_run_ids` is retired -- see
        # TestTask0006AC5SourcesRename.test_source_run_ids_has_zero_occurrences
        # for the corresponding negative assertion). The ownership-boundary
        # rule's own occurrence of `sources` must be near language about the
        # orchestrator mapping raw ids onto the run identities it assigned.
        found = False
        for m in re.finditer(re.escape("`sources`"), self.text):
            window = self.text[max(0, m.start() - 100) : m.start() + 400].lower()
            if "orchestrator" in window and "run identities" in window:
                found = True
                break
        self.assertTrue(
            found,
            "expected a `sources` mention near the orchestrator-rebuild rule",
        )

    def test_states_unmatched_category_dropped_never_relabelled(self):
        lowered = self.text.lower()
        self.assertIn("dropped", lowered)
        self.assertIn("never relabel", lowered)  # matches relabel/relabelled

    def test_states_evaluation_is_advisory(self):
        lowered = self.text.lower()
        self.assertIn("advice", lowered)
        self.assertIn("orchestrator", lowered)

    def test_states_recommended_action_never_overrides_gates(self):
        lowered = self.text.lower()
        self.assertIn("completion gate", lowered)
        self.assertIn("auto-fix cap", lowered)
        self.assertIn("batch rework cap", lowered)
        self.assertIn("fixed rework ordering", lowered)


class TestUntrustedInputHandling(unittest.TestCase):
    """AC-5."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_states_reviewer_output_is_untrusted_data(self):
        lowered = self.text.lower()
        self.assertIn("untrusted", lowered)
        self.assertIn("reviewer_outputs", self.text)

    def test_states_injection_becomes_finding_under_dispatched_perspective(self):
        lowered = self.text.lower()
        self.assertIn("injection", lowered)
        self.assertIn("security", lowered)
        self.assertIn("comprehensive", lowered)
        self.assertIn("round_summary", self.text)

    def test_states_evaluators_own_output_is_untrusted_to_orchestrator(self):
        lowered = self.text.lower()
        idx = lowered.rfind("evaluator's own output")
        self.assertNotEqual(idx, -1)
        window = lowered[idx : idx + 200]
        self.assertIn("untrusted", window)


class TestReadOnlyConstraintAndDegradation(unittest.TestCase):
    """AC-6."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_states_no_write_commit_branch_switch_formatter(self):
        lowered = self.text.lower()
        for token in ("commit", "branch", "formatter"):
            self.assertIn(token, lowered)
        self.assertIn("Write", self.text)
        self.assertIn("Edit", self.text)

    def test_states_ten_file_verification_budget(self):
        self.assertRegex(self.text, r"\b10\b")
        self.assertIn("project_root", self.text)

    def test_states_unusable_evaluation_degrades_round_not_abort(self):
        lowered = self.text.lower()
        self.assertIn("degrad", lowered)  # degrade/degrades/degradation
        self.assertIn("aborting", lowered)

    def test_does_not_define_the_orchestrator_procedure_itself(self):
        normalized = _normalize_ws(self.text).lower()
        self.assertIn("review-phase.md", self.text)
        self.assertIn("does not define", normalized)


class TestDoesNotRestateReviewerOutputSchema(unittest.TestCase):
    """Test Notes edge case: the document does not redefine the reviewer's
    own output schema, so the SSOT split cannot silently rot."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_does_not_use_reviewer_only_root_field_skipped(self):
        for field in REVIEWER_ONLY_ROOT_FIELDS:
            self.assertFalse(
                _has_exact_token(self.text, field),
                f"must not restate reviewer-only root field {field!r}",
            )

    def test_does_not_use_reviewer_only_finding_field_line_end(self):
        for field in REVIEWER_ONLY_FINDING_FIELDS:
            self.assertFalse(
                _has_exact_token(self.text, field),
                f"must not restate reviewer-only finding field {field!r}",
            )

    def test_does_not_restate_retryable_skip_vocabulary(self):
        # skip_reason as a *dispatch-status field name* is this task's own
        # AC-2 requirement; the specific retryable skip STRINGS
        # (rate_limited/budget_exhausted/harness_unavailable) are owned by
        # review-protocol.md's Skip Semantics and must not be restated here.
        for skip_value in RETRYABLE_SKIP_VOCAB:
            self.assertNotIn(skip_value, self.text)

    def test_does_not_restate_confidence_correction_arithmetic(self):
        # The +15/cap 100/hard cap 50/default 60 numbers are owned by
        # IMPLEMENTATION.md's Shared Components / review-phase.md.
        self.assertNotIn("+15", self.text)


# ---------------------------------------------------------------------------
# task0006 (rework round 1) Acceptance Criteria over this same document.
# ---------------------------------------------------------------------------


class TestTask0006AC2DismissedSites(unittest.TestCase):
    """AC-2: `dismissed_sites` is an always-present root field with a
    defined entry shape."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_dismissed_sites_listed_among_root_fields(self):
        self.assertTrue(_has_exact_token(self.text, DISMISSED_SITES_ROOT_FIELD))
        root_fields_idx = self.text.index("Root fields:")
        ownership_idx = self.text.index("## Ownership Boundary")
        section = self.text[root_fields_idx:ownership_idx]
        self.assertTrue(_has_exact_token(section, DISMISSED_SITES_ROOT_FIELD))

    def test_dismissed_sites_entry_shape_defined(self):
        idx = self.text.index("Each entry of `dismissed_sites` carries")
        window = self.text[idx : idx + 300]
        for field in DISMISSED_SITE_ENTRY_FIELDS:
            self.assertTrue(_has_exact_token(window, field), field)

    def test_dismissed_sites_reason_vocabulary_stated(self):
        idx = self.text.index("Each entry of `dismissed_sites` carries")
        window = self.text[idx : idx + 400].lower()
        self.assertIn("false positive", window)
        self.assertIn("demoted", window)
        self.assertIn("round_context", window)
        self.assertIn("duplicate", window)


class TestTask0006AC4IndependentInspectionDuty(unittest.TestCase):
    """AC-4: the per-perspective independent-inspection duty, a required
    per-perspective coverage statement (including the empty-findings case),
    the fixed 10-file Read-Only Constraint budget, and NFR5 (no-write)
    unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_independent_inspection_duty_section_present(self):
        self.assertIn("## Independent Inspection Duty", self.text)

    def test_duty_covers_every_dispatched_perspective(self):
        idx = self.text.index("## Independent Inspection Duty")
        window = self.text[idx : idx + 700]
        self.assertIn("`perspectives_dispatched`", window)
        self.assertIn("changed_files", window)

    def test_empty_reviewer_result_is_not_sufficient_evidence(self):
        idx = self.text.index("## Independent Inspection Duty")
        window = self.text[idx : idx + 700].lower()
        self.assertIn("not, by itself, evidence", window)
        self.assertIn("empty findings set", window)

    def test_per_perspective_coverage_statement_required_in_output(self):
        idx = self.text.index("`round_summary`")
        window = self.text[idx : idx + 500].lower()
        self.assertIn("per-perspective coverage statement", window)
        self.assertIn("empty findings set", window)

    def test_no_second_reviewer_dispatched_fr3_untouched(self):
        idx = self.text.index("## Independent Inspection Duty")
        window = self.text[idx : idx + 700]
        self.assertIn("No second reviewer is dispatched", window)
        self.assertIn("FR3", window)

    def test_read_budget_stays_a_fixed_number_and_is_not_raised(self):
        idx = self.text.index("## Read-Only Constraint")
        window = self.text[idx : idx + 600]
        self.assertRegex(window, r"\bat most 10 files\b")
        self.assertIn("not raised", window.lower())

    def test_nfr5_no_write_constraint_unchanged(self):
        idx = self.text.index("## Read-Only Constraint (NFR5)")
        window = self.text[idx : idx + 300]
        self.assertIn("never writes", window)
        self.assertIn("Write", window)
        self.assertIn("Edit", window)


class TestTask0006AC5SourcesRename(unittest.TestCase):
    """AC-5: `source_run_ids` has zero occurrences in this document;
    `sources` is the finding field, and the orchestrator overwrites it /
    attributes an unmatched finding to `claude:evaluator`."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_source_run_ids_has_zero_occurrences(self):
        self.assertNotIn(RETIRED_FINDING_SOURCE_FIELD, self.text)

    def test_sources_is_the_finding_field_name(self):
        idx = self.text.index("Each entry of `findings` carries")
        window = self.text[idx : idx + 200]
        self.assertTrue(_has_exact_token(window, "sources"))

    def test_orchestrator_overwrites_with_its_own_run_identities(self):
        normalized = _normalize_ws(self.text).lower()
        self.assertIn("run identities it itself assigned", normalized)

    def test_unmatched_finding_attributed_to_claude_evaluator(self):
        self.assertIn("claude:evaluator", self.text)


class TestTask0006AC6CategoryGateEquality(unittest.TestCase):
    """AC-6: the Ownership Boundary's `category` rule is equality with the
    dispatched perspective of the finding's source run(s), not membership
    in the round's dispatched-perspective set; still "drop unconditionally"
    / "never relabel"."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_category_rule_is_equality_with_source_run_dispatched_perspective(self):
        idx = self.text.index("- `category` — a finding's `category`")
        window = _normalize_ws(self.text[idx : idx + 400])
        self.assertIn(
            "must equal the dispatched perspective of the finding's source "
            "run(s)",
            window,
        )

    def test_no_valid_run_case_still_requires_a_dispatched_category(self):
        idx = self.text.index("- `category` — a finding's `category`")
        window = _normalize_ws(self.text[idx : idx + 400])
        self.assertIn(
            "a finding left with no valid run (attributed to "
            "`claude:evaluator`) must instead carry a category that was "
            "dispatched this round",
            window,
        )

    def test_old_set_membership_wording_is_gone(self):
        normalized = _normalize_ws(self.text)
        self.assertNotIn(
            "not one of THIS round's dispatched perspectives", normalized
        )

    def test_still_dropped_unconditionally_never_relabelled(self):
        idx = self.text.index("- `category` — a finding's `category`")
        window = self.text[idx : idx + 400].lower()
        self.assertIn("dropped unconditionally", window)
        self.assertIn("never relabelled", window)



# ---------------------------------------------------------------------------
# retire-muse-spark task0003 (FR6, C7, AC-4): the `model` entry key of
# `perspectives_dispatched` is attached to agy runs, to codex runs that were
# given a model, and to claude fable runs, never to Claude(opus) runs; the
# litellm harness no longer exists.
# (feature-docs/retire-muse-spark/tasks/task0003.md)
# ---------------------------------------------------------------------------

DISPATCHED_BULLET_START = "- `perspectives_dispatched`"
DISPATCHED_BULLET_END = "- `reviewer_outputs`"


def perspectives_dispatched_bullet(text):
    """The Input Block bullet for `perspectives_dispatched`, whitespace-normalized."""
    if DISPATCHED_BULLET_START not in text:
        raise AssertionError("the Input Block has no `perspectives_dispatched` bullet")
    start = text.index(DISPATCHED_BULLET_START)
    if DISPATCHED_BULLET_END not in text[start:]:
        raise AssertionError("the `perspectives_dispatched` bullet has no end marker")
    end = text.index(DISPATCHED_BULLET_END, start)
    return _normalize_ws(text[start:end])


def assert_model_key_attachment(text):
    """The `model` key is described for agy runs, codex runs given a model and
    claude fable runs, with Claude(opus) runs excluded; no litellm anywhere."""
    if "litellm" in text.lower():
        raise AssertionError("the contract still names litellm")
    bullet = perspectives_dispatched_bullet(text)
    if "`model`" not in bullet:
        raise AssertionError("the bullet does not name the `model` key")
    after = bullet[bullet.index("`model`") :]
    for phrase in ("agy", "codex", "fable"):
        if phrase not in after:
            raise AssertionError(f"the `model` description does not name {phrase!r}")
    if "given a model" not in after:
        raise AssertionError(
            "the `model` description does not say codex runs carry it only "
            "when they were given a model"
        )
    if "Claude(opus)" not in after or "never" not in after:
        raise AssertionError(
            "the `model` description does not exclude Claude(opus) runs"
        )


class TestModelKeyOfPerspectivesDispatched(unittest.TestCase):
    """AC-4: `model` is carried by agy runs, codex runs given a model and
    claude fable runs; litellm is not named."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_DOC_PATH)

    def test_model_key_is_described_for_agy_codex_and_fable_runs(self):
        assert_model_key_attachment(self.text)

    def test_the_document_does_not_name_litellm(self):
        self.assertNotIn("litellm", self.text.lower())

    def test_the_document_names_no_retired_vocabulary(self):
        for term in ("muse", "vertex", "contributor_consent_missing", "review_data_too_large"):
            with self.subTest(term=term):
                self.assertNotIn(term, self.text.lower())

    def test_the_model_key_is_still_one_of_the_documented_entry_keys(self):
        bullet = perspectives_dispatched_bullet(self.text)
        for field in PERSPECTIVES_DISPATCHED_ENTRY_FIELDS:
            with self.subTest(field=field):
                self.assertTrue(_has_exact_token(bullet, field))


class TestModelKeyMatcherCanFail(unittest.TestCase):
    """The AC-4 matcher rejects the forged texts it guards against."""

    @classmethod
    def setUpClass(cls):
        cls.real = _read(CONTRACT_DOC_PATH)

    def _forge(self, old_pattern, replacement):
        forged = re.sub(old_pattern, replacement, self.real, count=1, flags=re.S)
        self.assertNotEqual(self.real, forged, "the forgery must change the text")
        return forged

    def test_the_old_litellm_only_wording_is_rejected(self):
        assert_model_key_attachment(self.real)
        forged = self._forge(
            r"`model`\s+\(.*?\)\.", "`model` (litellm runs only)."
        )
        with self.assertRaises(AssertionError):
            assert_model_key_attachment(forged)

    def test_a_model_description_without_fable_is_rejected(self):
        forged = self._forge(r"claude\s+fable\s+runs", "claude runs")
        with self.assertRaises(AssertionError):
            assert_model_key_attachment(forged)

    def test_a_model_description_without_the_given_a_model_condition_is_rejected(self):
        forged = self._forge(r"given\s+a\s+model", "run")
        with self.assertRaises(AssertionError):
            assert_model_key_attachment(forged)

    def test_a_model_description_that_gives_opus_runs_a_model_is_rejected(self):
        forged = self._forge(r"never\s+on\s+Claude\(opus\)\s+runs", "also on Claude(opus) runs")
        with self.assertRaises(AssertionError):
            assert_model_key_attachment(forged)

    def test_a_bullet_that_is_missing_is_rejected(self):
        forged = self.real.replace("- `perspectives_dispatched`", "- `dispatched`")
        self.assertNotEqual(self.real, forged)
        with self.assertRaises(AssertionError):
            assert_model_key_attachment(forged)


if __name__ == "__main__":
    unittest.main()
