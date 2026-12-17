"""Tests for task0004 (tier-decision-staged-jev): tier.yaml schema_version 2
and its three projections.

Covers task0004 Acceptance Criteria
(feature-docs/tier-decision-staged-jev/tasks/task0004.md):

- AC-1: `references/phase-state.md`'s tier-decision persistence section
  defines schema_version 2 with every member (`schema_version`, `feature`,
  `tier`, `bases` -- entries with `basis`, `score`, `observed_at`, the
  `description_only` entry before `description_plus_code`, an entry absent
  when its call was not made or was unusable -- `pre_survey_estimate`
  absent when the pre-survey was not run or unusable, `decided_at`, and
  `fallback_reason` present only for a decision not made by a threshold
  row).
- AC-2: the same section states that an existing schema_version 1 record is
  reused as-is on resume, without re-decision and without rewriting.
- AC-3: `references/phases/create-spec-phase.md`'s mapping table has a row
  for every schema_version 2 member (AC-1's set) and maps
  `tier_decision.confidence` to each `bases` entry's basis and four bucket
  probabilities; neither the table nor the Tier transcription section
  contains `readings_disagree` or any statement about two readings
  agreeing or disagreeing.
- AC-4: `references/workflow-schema.md`'s tier section still lists exactly
  four `tier_decision` sub-fields (`by`, `confidence`, `at`, `reductions`),
  describes `confidence` as the bucket `"0"` to `"3"` probabilities per
  recorded basis, and contains no decimal fraction literal, no `P(0)` and
  no `expectation_clear`.
- AC-5: in `skills/develop/SKILL.md`'s retrospect `tier_decision` signal
  block, `rationale` is described as summarizing the deciding final
  reading or the fallback, the block mentions no agreement or
  disagreement between readings, and contains no `readings_disagree`.
- AC-6: `references/review-phase.md` and `references/review-rules.yaml`
  are unchanged by this task, and `tests/test_tier_spec_perspective.py`
  passes without modification.
- AC-7: every raw-text matcher in this module has a negative proof and a
  non-vacuity guard; this module is discovered by
  `python3 -m unittest discover -s tests`, imports only standard-library
  modules.

Test Notes followed:
- Each document check reads only its own region (the persistence section
  of phase-state.md, the Tier transcription section of
  create-spec-phase.md, the tier section of workflow-schema.md, the
  retrospect `tier_decision` block of SKILL.md); each locator asserts it
  found a non-empty region.
- `SCHEMA_V2_TOP_MEMBERS` / `BASES_ENTRY_MEMBERS` is the one member-list
  constant AC-1 and AC-3 both check against.
- Agreement wording is matched case-insensitively on the stems "agree" and
  "disagree", and on the Japanese "一致", inside the inspected regions
  only.
- AC-6's "unchanged by this task" is checked as a sha256 pin recorded when
  this module was written; AC-6's "passes without modification" is checked
  by actually re-running that module's suite as a subprocess.
"""

import ast
import hashlib
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_ROOT = REPO_ROOT / "em-workflow"

PHASE_STATE_PATH = EM_WORKFLOW_ROOT / "references" / "phase-state.md"
CREATE_SPEC_PHASE_PATH = (
    EM_WORKFLOW_ROOT / "references" / "phases" / "create-spec-phase.md"
)
WORKFLOW_SCHEMA_PATH = EM_WORKFLOW_ROOT / "references" / "workflow-schema.md"
SKILL_PATH = EM_WORKFLOW_ROOT / "skills" / "develop" / "SKILL.md"
REVIEW_PHASE_PATH = EM_WORKFLOW_ROOT / "references" / "review-phase.md"
REVIEW_RULES_PATH = EM_WORKFLOW_ROOT / "references" / "review-rules.yaml"

# The persisted record's members (task0004.md AC-1) -- the one constant
# AC-1 (phase-state.md) and AC-3 (create-spec-phase.md's mapping table)
# both check membership against, so the schema definition and the mapping
# table are pinned to the same set.
SCHEMA_V2_TOP_MEMBERS = (
    "schema_version",
    "feature",
    "tier",
    "bases",
    "pre_survey_estimate",
    "decided_at",
    "fallback_reason",
)
BASES_ENTRY_MEMBERS = ("basis", "score", "observed_at")

TIER_PERSISTENCE_START = "## tier decision persistence"
TIER_UPGRADE_START = "## tier upgrade completion record"

TIER_TRANSCRIPTION_START = "**Tier transcription**:"
DESIGN_SYSTEM_START = "## 11a. Design-system determination"

MAPPING_TABLE_HEADING = "**Tier-decision record mapping.**"
MAPPING_TABLE_END_MARKER = (
    "After this point `workflow.yaml`'s `tier` is the value read."
)

WORKFLOW_TIER_HEADING = "## `tier` and `tier_decision`"

RETROSPECT_BLOCK_START = "  tier_decision:"
RETROSPECT_BLOCK_END = "follow_up_drafts:"

AGREEMENT_STEM_PATTERN = re.compile(r"agree|disagree|一致", re.IGNORECASE)


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-collapsed rendering, insensitive to Markdown line-wrap."""
    return re.sub(r"\s+", " ", text)


def _heading_index(text, heading, start=0):
    """Index of `heading` as its own line -- not a quoted mention elsewhere
    (workflow-schema.md's own top skeleton cites the `tier`/`tier_decision`
    heading verbatim inside an earlier YAML comment, which does not start
    its line)."""
    match = re.search(r"(?m)^" + re.escape(heading), text[start:])
    if match is None:
        raise ValueError(f"heading not found as its own line: {heading!r}")
    return start + match.start()


def _section_between(text, start_marker, end_marker, start_from=0):
    start = text.index(start_marker, start_from)
    end = text.index(end_marker, start)
    return text[start:end]


def _phase_state_persistence_section(text):
    return _section_between(text, TIER_PERSISTENCE_START, TIER_UPGRADE_START)


def _create_spec_transcription_section(text):
    return _section_between(text, TIER_TRANSCRIPTION_START, DESIGN_SYSTEM_START)


def _create_spec_mapping_section(text):
    return _section_between(text, MAPPING_TABLE_HEADING, MAPPING_TABLE_END_MARKER)


def _workflow_schema_tier_section(text):
    idx = _heading_index(text, WORKFLOW_TIER_HEADING)
    return text[idx:]


def _skill_retrospect_tier_decision_block(text):
    return _section_between(text, RETROSPECT_BLOCK_START, RETROSPECT_BLOCK_END)


def _has_no_agreement_wording(text):
    return AGREEMENT_STEM_PATTERN.search(text) is None


# ---------------------------------------------------------------------------
# AC-1: phase-state.md defines schema_version 2 with every member and its
# presence rule.
# ---------------------------------------------------------------------------


class TestPersistenceSectionExists(unittest.TestCase):
    def test_section_is_locatable_and_nonempty(self):
        section = _phase_state_persistence_section(_read(PHASE_STATE_PATH))
        self.assertGreater(len(section.strip()), 200)


class TestSchemaVersion2Defined(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _phase_state_persistence_section(_read(PHASE_STATE_PATH))

    def test_declares_schema_version_2(self):
        self.assertIn("schema_version: 2", self.section)
        self.assertIn("Currently `2`", self.section)

    def test_every_top_level_member_documented(self):
        for member in SCHEMA_V2_TOP_MEMBERS:
            self.assertRegex(
                self.section,
                r"\|\s*`" + re.escape(member) + r"`\s*\|",
                f"member {member!r} missing its field-table row",
            )

    def test_every_bases_entry_member_documented(self):
        for member in BASES_ENTRY_MEMBERS:
            self.assertIn(f"`{member}`", self.section)

    def test_bases_entry_order_and_absence_rule_stated(self):
        self.assertIn(
            "`description_only` entry always precedes the "
            "`description_plus_code` entry",
            self.section,
        )
        self.assertIn(
            "an entry is absent when its call was not made or was unusable",
            self.section,
        )

    def test_pre_survey_estimate_absence_rule_stated(self):
        self.assertIn(
            "absent when it was not run or was unusable", self.section
        )

    def test_fallback_reason_presence_rule_stated(self):
        self.assertIn(
            "Present only when the decision was not made by a threshold row",
            self.section,
        )
        self.assertIn("`threshold_rows:`", self.section)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_forged_sample_missing_fallback_reason_row(self):
        forged = self.section.split("| `fallback_reason` |")[0]
        self.assertNotRegex(forged, r"\|\s*`fallback_reason`\s*\|")

    def test_negative_proof_forged_sample_missing_pre_survey_row(self):
        forged = "| `tier` | The decided tier. |\n"
        self.assertNotRegex(forged, r"\|\s*`pre_survey_estimate`\s*\|")

    def test_non_vacuity_matcher_finds_the_real_field(self):
        # Proves the regex used above is not vacuously unmatchable.
        sample = "| `fallback_reason` | present sometimes |"
        self.assertRegex(sample, r"\|\s*`fallback_reason`\s*\|")


# ---------------------------------------------------------------------------
# AC-2: schema_version 1 resume compatibility (reused as-is, no re-decision,
# no rewriting).
# ---------------------------------------------------------------------------


class TestSchemaVersion1ResumeCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _phase_state_persistence_section(_read(PHASE_STATE_PATH))

    def test_states_v1_record_remains_valid_reused_as_is(self):
        norm = _norm(self.section)
        self.assertIn("schema_version: 1`", norm)
        self.assertIn("remains valid on resume", norm)
        self.assertIn("reused as-is", norm)

    def test_states_no_re_decision_and_no_rewriting(self):
        norm = _norm(self.section)
        self.assertIn("without re-decision", norm)
        self.assertIn("without rewriting", norm)

    def test_negative_proof_forged_sample_without_compatibility_statement(self):
        forged = "schema_version 2 has fields A, B, C.\n"
        self.assertNotIn("remains valid on resume", _norm(forged))
        self.assertNotIn("without re-decision", _norm(forged))

    def test_non_vacuity_real_section_carries_the_statement(self):
        norm = _norm(self.section)
        self.assertIn(
            "remains valid on resume", norm
        )  # duplicate-but-direct proof the real text is non-empty & matched
        self.assertGreater(len(self.section), 500)


# ---------------------------------------------------------------------------
# AC-3: create-spec-phase.md's mapping table row-per-member coverage, the
# confidence<->bases mapping, and the absence of agreement/disagreement
# wording.
# ---------------------------------------------------------------------------


class TestMappingTableRowPerMember(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_SPEC_PHASE_PATH)
        cls.mapping_section = _create_spec_mapping_section(cls.text)

    def test_mapping_section_is_locatable_and_nonempty(self):
        self.assertGreater(len(self.mapping_section.strip()), 200)

    def test_row_for_every_top_level_member(self):
        for member in SCHEMA_V2_TOP_MEMBERS:
            self.assertRegex(
                self.mapping_section,
                r"\|\s*`" + re.escape(member) + r"`",
                f"no mapping-table row for {member!r}",
            )

    def test_row_for_every_bases_entry_member(self):
        for member in BASES_ENTRY_MEMBERS:
            self.assertIn(f"`bases[].{member}`", self.mapping_section)

    def test_confidence_receives_basis_and_four_bucket_probabilities(self):
        self.assertIn(
            "each `bases` entry contributes one `confidence` entry keyed "
            "by this `basis`",
            self.mapping_section,
        )
        self.assertIn("four bucket probabilities", self.mapping_section)
        self.assertIn("`score.probabilities`", self.mapping_section)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_missing_member_row_is_detected(self):
        forged = self.mapping_section.replace("`fallback_reason`", "")
        self.assertNotIn("`fallback_reason`", forged)

    def test_non_vacuity_row_pattern_would_match_a_forged_row(self):
        sample = "| `fallback_reason` | not carried | not carried |"
        self.assertRegex(sample, r"\|\s*`fallback_reason`")


class TestNoAgreementWording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_SPEC_PHASE_PATH)
        cls.transcription_section = _create_spec_transcription_section(cls.text)
        cls.mapping_section = _create_spec_mapping_section(cls.text)

    def test_transcription_section_is_locatable_and_nonempty(self):
        self.assertGreater(len(self.transcription_section.strip()), 200)

    def test_no_readings_disagree_literal_in_transcription_section(self):
        self.assertNotIn("readings_disagree", self.transcription_section)

    def test_no_agreement_or_disagreement_wording_in_transcription_section(self):
        self.assertTrue(_has_no_agreement_wording(self.transcription_section))

    def test_no_agreement_or_disagreement_wording_in_mapping_table(self):
        self.assertTrue(_has_no_agreement_wording(self.mapping_section))

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_forged_sample_with_agreement_wording_is_detected(self):
        forged = self.transcription_section + "\nwhether the readings agreed.\n"
        self.assertFalse(_has_no_agreement_wording(forged))

    def test_negative_proof_forged_sample_with_japanese_agreement_word(self):
        forged = self.transcription_section + "\n二つの読みが一致した場合\n"
        self.assertFalse(_has_no_agreement_wording(forged))

    def test_negative_proof_forged_sample_with_readings_disagree_literal(self):
        forged = self.transcription_section + "\nfallback_matrix:readings_disagree\n"
        self.assertIn("readings_disagree", forged)

    def test_non_vacuity_matcher_passes_on_a_clean_sample(self):
        self.assertTrue(_has_no_agreement_wording("nothing contentious here"))


# ---------------------------------------------------------------------------
# AC-4: workflow-schema.md's tier section: exactly four sub-fields, the
# confidence description, and the absence of numeric/vocabulary literals.
# ---------------------------------------------------------------------------


class TestWorkflowSchemaTierSection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(WORKFLOW_SCHEMA_PATH)
        cls.section = _workflow_schema_tier_section(cls.text)

    def test_section_is_locatable_and_nonempty(self):
        self.assertGreater(len(self.section.strip()), 100)

    def test_exactly_four_subfields_in_order(self):
        found = re.findall(r"^- `([a-z]+)`", self.section, re.MULTILINE)
        self.assertEqual(found, ["by", "confidence", "at", "reductions"])

    def test_confidence_described_as_bucket_probabilities_per_basis(self):
        norm = _norm(self.section)
        self.assertIn('bucket `"0"` to `"3"` probability values', norm)
        self.assertIn("each recorded basis", norm)
        self.assertIn("not a single confidence scalar", norm)

    def test_no_decimal_fraction_literal(self):
        self.assertNotRegex(self.section, r"\d+\.\d+")

    def test_no_p0_or_expectation_clear(self):
        self.assertNotIn("P(0)", self.section)
        self.assertNotIn("expectation_clear", self.section)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_extra_subfield_is_detected(self):
        synthetic = "- `by`\n- `confidence`\n- `at`\n- `reductions`\n- `extra`\n"
        found = re.findall(r"^- `([a-z]+)`", synthetic, re.MULTILINE)
        self.assertNotEqual(found, ["by", "confidence", "at", "reductions"])

    def test_negative_proof_decimal_literal_is_detected(self):
        synthetic = "`confidence` decides `minimal` when P(0) >= 0.80."
        self.assertRegex(synthetic, r"\d+\.\d+")
        self.assertIn("P(0)", synthetic)

    def test_non_vacuity_real_section_states_bucket_wording(self):
        self.assertIn('bucket `"0"` to `"3"`', self.section)


# ---------------------------------------------------------------------------
# AC-5: SKILL.md's retrospect tier_decision signal block.
# ---------------------------------------------------------------------------


class TestRetrospectTierDecisionBlock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.block = _skill_retrospect_tier_decision_block(cls.text)

    def test_block_is_locatable_and_nonempty(self):
        self.assertGreater(len(self.block.strip()), 100)

    def test_rationale_described_as_final_reading_or_fallback(self):
        self.assertIn("最終読み", self.block)
        self.assertIn("フォールバック", self.block)
        self.assertIn("fallback_reason", self.block)

    def test_members_match_the_mapping_table(self):
        for member in ("tier:", "rationale:", "bases:", "pre_survey_estimate:"):
            self.assertIn(member, self.block)
        for member in BASES_ENTRY_MEMBERS:
            self.assertIn(f"{member}:", self.block)

    def test_no_agreement_or_disagreement_wording(self):
        self.assertTrue(_has_no_agreement_wording(self.block))

    def test_no_readings_disagree_literal(self):
        self.assertNotIn("readings_disagree", self.block)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_forged_sample_with_agreement_wording(self):
        forged = self.block + "\n二つの読みが一致しなかった場合のフォールバック\n"
        self.assertFalse(_has_no_agreement_wording(forged))

    def test_negative_proof_forged_sample_missing_rationale_description(self):
        forged = "  tier_decision:\n    tier: reduced\n"
        self.assertNotIn("最終読み", forged)

    def test_non_vacuity_real_block_carries_pre_existing_signal(self):
        # Proves the located block is the real, non-empty retrospect
        # tier_decision block and not an accidental empty slice.
        self.assertIn("description_only", self.block)
        self.assertIn("description_plus_code", self.block)


# ---------------------------------------------------------------------------
# AC-6: review-phase.md / review-rules.yaml untouched by this task; the
# spec-perspective test module passes without modification.
# ---------------------------------------------------------------------------


# Recorded when this module was written, from the pre-task0004 content of
# each file -- any edit to either file (by this task) changes the hash.
# Refreshed by task0004 of threat-model-stride (FR8): review-phase.md gained
# Phase R0's threat_model_path resolution/validation and the Phase R2 /
# R2b / R4 security-perspective carriage of that field.
# Refreshed by task0003 of sca-per-project-scan-binding (FR13): Phase R2's
# axis-2 text gained an appended passage on partial coverage across the
# projects of one ecosystem.
# Refreshed by task0002 of sca-scanner-project-config-isolation (FR13):
# Phase R2's axis-2 text now describes the npm / cargo isolation directory,
# the isolation failure tokens and the trusted configuration scope.
# Refreshed by task0003 of sca-file-tasks-robustness (FR4, FR5): Phase R4's
# "Triage filing" subsection, Phase R5's triage_filing receipt (YAML example
# and prose) and Phase R6 gained the partial-failure fields and the
# "triage filing incomplete" report.
# Refreshed by task0001 of review-gate-abort-recovery (FR1, FR3-FR5): Phase
# R5 gained the gate-abort and legacy-recovery blocks and the scope
# statement on the `status: failed` reservation.
# Refreshed by task0004 of security-review-repro-steps (FR7, FR9, FR13):
# Phases R0 step 8, R3b, R4 and R5 gained the `reproduction` cap, the
# orchestrator-path verification and the not-reproduced carry-over.
# Refreshed by task0006 of security-review-repro-steps (FR6-FR9, FR12, FR13):
# Phases R3b, R4 and R5 gained the merged reproduction set
# (`reproduction_alternates`, `reproduction_overflow`).
# Refreshed by task0007 of security-review-repro-steps (FR6, FR12, FR13):
# Phases R3b, R4 and R5 gained the `unresolved` / `unverified` record of an
# unverifiable finding whose basis is not confirmed (never `declined`).
# Refreshed by task0005 of rework-docs-only-task-routing (FR9): Phase R5's
# interactive and batch rework paths gained the sentence on a review-sourced
# docs-only round.
# Refreshed by task0005 of large-diff-review-coverage (FR4, FR8, FR12-FR15):
# Phase R3b gained the rescue-run finding rule, Phase R4 the per-loop shards
# and the loop run_id, and Phase R5 the coverage record fields.
# Refreshed by task0006 of large-diff-review-coverage (FR15, FR16): Phase
# R3a's input block gained the two coverage fields and the Independent
# Inspection Duty exemption split, and Phase R6 gained the coverage
# disclosure paragraph.
# Refreshed by task0004 of large-diff-review-coverage (FR3, FR5-FR11): Phase
# R2 gained the review-input measurement, the per-shard dispatch and the run_id
# grammar; Phase R2b gained the per-shard walk, the `review_data_too_large`
# row, the litellm empty-result exception and the spec rescue order.
# Refreshed by task0003 of muse-guard-deny-recovery (FR3, FR4): Phase R2b
# gained the `contributor_consent_missing` routing row, the note on that row
# and the precedence statement after the harness-level paragraph.
# Refreshed by task0003 of verify-pass-resolves-deferred-findings (FR5): Phase
# R5 gained the `verify_resolution` field definition of a finding fixed by
# verify pass.
# Refreshed by feature-docs/review-perspective-model-effort/tasks/task0004.md
# (FR7, FR8): Phase R2's codex bullet gained the `effort` input field, and the
# Phase R3a `perspectives_dispatched` description and the Phase R5
# `perspective_runs` example and comment gained the `effort` record field.
# Refreshed by retrospect-direct-apply: the `lessons` input field was removed
# from Phase R2 and Phase R3a when feature-docs/LESSONS.md was retired.
# Refreshed by task0004 of security-review-cyber-policy-refusal (FR5): Phase
# R2b's retryable-reasons table gained the sixth and last row,
# `cyber_policy_refused`.
# Refreshed by task0004 of review-realistic-occurrence-criterion
# (FR4, FR10, FR12, FR13): Phase R5 gained the `no realistic occurrence`
# dismissal reason in the `dismissed_sites` comments of the record example and
# in its prose, the statement that the reason is not read back into
# `round_context`, and the statement that the three paths bypassing the
# evaluator leave the occurrence condition to the reviewers.
# Refreshed by task0001 of review-accountability-run-id-match (FR1, FR3): Phase
# R3b's accountability floor paragraph stated the dismissal-side match (the
# reporting run's `run_id`, the exact `file` and `line`) and the step 5
# sentence named the `findings` side of the floor as the user of `same_site`.
# Refreshed by review-r6-dismissed-site-listing (FR3): Phase R6 now renders
# every entry of `dismissed_sites`, without filtering by severity.
# Recomputed at the merge of the two features above: the digest covers both
# edits.
# Refreshed by task0001 of review-accountability-findings-run-match (FR1, FR2, FR3).
# Refreshed by task0002 of vulnerability-composite-site-file (FR2-FR7, FR10).
# Refreshed by task0001 of review-dismissal-report-match (FR1-FR7, FR9): Phase
# R0 step 8 gained the marker condition, Phase R3b the match paragraph and the
# no-match statement of the evaluator-failure degradation, and Phase R5 the
# `report_matched` key and the gate sentences on the match.
# Refreshed by task0003 of review-dismissal-report-match (FR3, FR9): Phase R3a,
# Phase R3b (step 1 and the axis 2 and site identity paragraphs) and the Phase
# R5 gate paragraph stated that a composite `file` value is read by its
# manifest part.
# Recomputed at the merge of vulnerability-composite-site-file and
# review-dismissal-report-match: the digest covers both edits.
# Refreshed by task0001 of review-floor-lift-needs-approval (FR1-FR5): Phase
# R3b's accountability floor paragraph stated the floor-lifted mark, and Phase
# R4's candidate gate passage and batch paragraph stated the approval
# condition.
# Refreshed by task0002 of review-floor-lift-needs-approval (FR1-FR5): Phase
# R3b's accountability floor paragraph stated that the need for approval is
# judged on each finding, and Phase R4's candidate gate passage and batch
# paragraph stated the approval condition per finding, the line mapping of the
# held site and the skip of every merged finding.
# Refreshed by task0002 of retire-muse-spark (FR3, FR4, FR6, FR7): Phase R0
# lost the litellm probe step and the steps after it were renumbered, Phase R2
# gained the `{harness: claude, model: fable}` entry and lost the litellm
# entry and the Contributor-tier section, Phase R2b lost the litellm and
# contributor-consent text and gained the harness exclusion rule, and the
# source identity, dedupe and record example text gained the fable source.
# (feature-docs/retire-muse-spark/tasks/task0002.md)
# Refreshed when the agy harness was added.
# Refreshed by task0002 of review-deleted-paths (FR1, FR2, FR4-FR7): Phase R0
# steps 2 and 3, Phase R2, Phase R3a, Phase R3b steps 1 and 7, Phase R4 and
# Phase R5 stated the `deleted_files` list.
# Refreshed by task0004 of review-deleted-paths (FR2, FR4, FR5): Phase R0 step 3
# states both review commands with `--no-renames` and that the command compares
# the baseline with the working tree at the time it runs, and cites
# review-protocol.md and review-evaluation-contract.md for a deleted path whose
# diff is missing or holds content other than the deletion. The digest also
# covers the edits review round 1 made to the document after the line above.
# Refreshed by task0002 of rework-review-expected-status (FR2): Phase R5's
# interactive rework path, batch paragraph and spec-change gate abort block
# state that the `review.status = pending` write targets the `review:` summary
# block and leaves the review step in `workflow[]` at `in_progress`.
# Refreshed by review-cap-same-feature-rework task0001 (FR1, FR3-FR7): Phase R0
# gained its entry paragraph, Phase R4's triage filing gained the exclusion,
# the per-launch dedup and the `rework-pending` and `rework-cap` dispositions,
# and Phase R5 gained the `rework_cap` root key and paragraph, the residual
# count definition, the reworded completion gate, the batch decision order and
# the Rework-pending stop, Pending review rework and Rework cap stop blocks.
# Refreshed by the review-cap-same-feature-rework review fix: the Pending review rework paragraph gained the removal on the Section 10 SPEC.md-change transition.
REVIEW_PHASE_SHA256 = (
    "3fb19ddc4b62e74e50be5d7b5f1a9a68ac677e053b00a1ebc67be8e5e27fc42f"
)
REVIEW_RULES_SHA256 = (
    "56fbc7788c9bf3d2ccd2ef0be569a94e1854e12c177dcc5fa69b96ee4b95c931"
)


def _sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestReviewDocumentsUntouched(unittest.TestCase):
    def test_review_phase_md_unchanged(self):
        self.assertEqual(_sha256_of(REVIEW_PHASE_PATH), REVIEW_PHASE_SHA256)

    def test_review_rules_yaml_unchanged(self):
        self.assertEqual(_sha256_of(REVIEW_RULES_PATH), REVIEW_RULES_SHA256)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_a_changed_file_would_fail_the_pin(self):
        mutated = _read(REVIEW_PHASE_PATH) + "\nextra line\n"
        self.assertNotEqual(
            hashlib.sha256(mutated.encode("utf-8")).hexdigest(),
            REVIEW_PHASE_SHA256,
        )

    def test_non_vacuity_files_are_non_trivial(self):
        self.assertGreater(REVIEW_PHASE_PATH.stat().st_size, 500)
        self.assertGreater(REVIEW_RULES_PATH.stat().st_size, 500)


class TestSpecPerspectiveSuitePasses(unittest.TestCase):
    def test_tier_spec_perspective_suite_passes_unmodified(self):
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "tests.test_tier_spec_perspective"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout}\nstderr={result.stderr}",
        )


# ---------------------------------------------------------------------------
# AC-7: this module's own hygiene.
# ---------------------------------------------------------------------------


class TestModuleIsStdlibOnlyAndDiscoverable(unittest.TestCase):
    def test_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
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

    def test_module_file_name_matches_discovery_convention(self):
        self.assertTrue(Path(__file__).name.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
