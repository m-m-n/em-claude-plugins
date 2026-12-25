"""Tests for task0010 (goal-vs-spec-divergence): the conditional
auto-addition rule for an implement-phase deviation, pinned in
`em-workflow/references/implement-phase.md` (the only file this task edits;
C4 -- assertions cover only that document, never the sibling create-plan
derivation task0009 owns).

Covers task0010 Acceptance Criteria
(feature-docs/goal-vs-spec-divergence/tasks/task0010.md):

- AC-1 (FR19): the document states that an implement deviation is
  auto-added to the declaration only when accompanied by evidence that an
  existing acceptance criterion would otherwise be dropped.
- AC-2 (FR19): a deviation without that evidence is not auto-added,
  implementer convenience named as an example that does not qualify.
- AC-3 (FR19): the containment check remains and unjustified scope
  expansion is still stopped.
- AC-4 (FR19, NFR3): an auto-addition leaves an audit record carrying what
  was added and the evidence; a rejected one leaves its reason.
- AC-5 (D7): no new phase-state field is introduced; the audit trail reuses
  the completion-report `deviations` channel already defined in this
  document.
- AC-6 (NFR1, C6c/C6d): the declared set is referenced by path to the
  create-plan derivation, the two workflow-artifact root globs are never
  enumerated together, and no exclusion of workflow-generated artefacts from
  the observed change set is stated.
- AC-7 (NFR8): the repository-wide exclusion-rule guard
  (test_declared_change_set_invariants.py) still reports no offender for
  this document -- exercised by running the full suite, not re-asserted
  here (C4: that module's ownership is a different task).

Matcher -> negative-proof inventory (every matcher this module adds):

- `_states_evidence_gated_auto_addition` ->
  `TestMatchersFlagSyntheticSamples.
  test_conditional_auto_addition_matcher_requires_evidence_and_addition_together`
  and its unconditional-auto-addition counter-sample (Test Notes' named
  edge case).
- `_states_convenience_is_not_auto_added` ->
  `TestMatchersFlagSyntheticSamples.
  test_not_auto_added_matcher_requires_convenience_example_too`.
- `_states_containment_check_retained` ->
  `TestMatchersFlagSyntheticSamples.
  test_containment_retained_matcher_requires_both_clauses`.
- `_states_audit_record_rule` ->
  `TestMatchersFlagSyntheticSamples.
  test_audit_record_matcher_requires_all_three_clauses`.
- `_states_no_new_phase_state_field` ->
  `TestMatchersFlagSyntheticSamples.
  test_no_new_field_matcher_requires_channel_reference_too`.
- `_carries_default_membership_enumeration` (Contract MK shape; follows the
  same paragraph rule as the guard in
  `tests/test_declared_change_set_invariants.py`: both root literals in one
  paragraph, paragraphs being separated by blank lines only) ->
  `TestMatchersFlagSyntheticSamples.
  test_carrier_matcher_requires_both_literals_not_just_one`, and
  `TestCopiedMatchersJudgeBySentenceAndParagraph.
  test_carrier_matcher_ignores_roots_in_separate_paragraphs` /
  `test_carrier_matcher_accepts_roots_in_one_paragraph`.
- `_has_verify_side_exclusion_rule` (follows the same sentence rule as the
  guard in `tests/test_declared_change_set_invariants.py`: all three kinds in
  one sentence; a rule written across two sentences is not detected) ->
  `TestMatchersFlagSyntheticSamples.
  test_exclusion_matcher_requires_artifact_root_and_change_set_tokens_too`,
  and `TestCopiedMatchersJudgeBySentenceAndParagraph.
  test_exclusion_matcher_does_not_join_two_sentences` /
  `test_exclusion_matcher_detects_a_one_sentence_violation`.

Every absence assertion's non-vacuity guard: the deviation-handling region
is asserted located and non-empty (`TestDeviationRegionIsLocated`); the
whole-document exclusion scan asserts the document was read and is
non-empty (`TestNoExclusionRuleStated.test_document_was_read`).

Round-1 rework (task0015, source_ids `45cc2053b58d2a24`) extends this
module with create-plan-phase.md-side assertions only (C4: task0015 owns
`references/phases/create-plan-phase.md`, never `implement-phase.md`,
which stays task0013's this round) -- pinning that §12's derivation cites
this document's auto-addition rule by path, without restating its evidence
condition, so the rule and its derivation target stay pinned together:

- `TestCreatePlanPhaseCitesAutoAdditionRule` -> task0015 AC-1 (FR19).
- `TestCreatePlanPhaseCitationMatchersFlagSyntheticSamples` -> negative
  proof for the two matchers this extension adds.

Round-2 rework (task0020, review round 2, source_ids `c6b1737a7d7e82f1`,
`c64996c1c4a836d2`, `ad9b77c0c67b93f7`) names the writer, the operation and
the evidence form the auto-addition rule left undefined: nobody wrote
`tasks.{T}.files`, the evidence had no checkable form, and the audit trail
pointed at the completion report (an input channel, not a resting place).
This extension edits `implement-phase.md` only (C4; the sibling
create-plan-phase.md assertions live in test_change_set_derivation.py):

- `TestTask0020AC1FilesAppendSameCommitNeverRewritten` -> AC-1 (FR19): step
  3 names `tasks.{T}.files` among what it updates, as an append performed
  by the orchestrator in the same commit as the status update; an
  existing entry is never removed or rewritten, and re-admitting an
  already listed path is a no-op.
- `TestTask0020AC2EvidenceFormThreeParts` -> AC-2 (FR19): the evidence form
  is three named parts (the path, the identifier, the observable
  failure), and the identifier must resolve to something that exists.
- AC-3 (FR19, EC-5) is unchanged by this rework and re-verified by the
  pre-existing `TestAC2ConvenienceDoesNotQualify` /
  `TestAC3ContainmentCheckRetained` classes above, run again against the
  updated document.
- `TestTask0020AC4RestingPlacesNamedNotCompletionReport` -> AC-4 (NFR3):
  the admission/decline resting places are named, and the completion
  report is disclaimed as the record's resting place (an anti-regression
  check confirms the old completion-report-as-resting-place framing is
  gone).
- AC-6 (FR19, retention) and AC-8 (NFR5, NFR8) are exercised by the
  pre-existing `TestAC3ContainmentCheckRetained` /
  `TestNoExclusionRuleStated` classes plus the full-suite run recorded in
  this task's test record, not re-tested here (C4/Test Notes).

Matcher -> negative-proof inventory (task0020 additions):

- `_states_files_append_in_same_commit` ->
  `TestTask0020MatchersFlagSyntheticSamples.
  test_files_append_matcher_requires_orchestrator_and_same_commit_together`.
- `_states_evidence_form_three_parts` ->
  `TestTask0020MatchersFlagSyntheticSamples.
  test_evidence_form_matcher_requires_all_three_parts_and_resolution`.
- `_states_resting_places_not_completion_report` ->
  `TestTask0020MatchersFlagSyntheticSamples.
  test_resting_place_matcher_requires_admission_decline_and_disclaimer`.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
IMPLEMENT_PHASE_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "implement-phase.md"
)

# --- Region extraction: the deviation-handling paragraph this task adds,
# inside Step I.2.b point 3 (where implementer deviations are already
# collected), bounded by its own start marker and the next step's start.

REGION_START_ANCHOR = "**Deviation auto-addition rule**"
REGION_END_ANCHOR = "4. **Clean up**"

CREATE_PLAN_PHASE_PATH_LITERAL = "references/phases/create-plan-phase.md"

ROOT_LITERAL_FEATURE_DOCS = "feature-docs/{feature}/**"
ROOT_LITERAL_TEST_DOCS = "test-docs/{feature}/**"

# --- task0015 rework: create-plan-phase.md-side assertions only (C4). The
# file this task owns, read by literal path -- never implement-phase.md
# again (that stays this module's pre-existing, unmodified assertions).
CREATE_PLAN_PHASE_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "phases" / "create-plan-phase.md"
)
DERIVATION_SECTION_HEADING = "## 12. Declared change set derivation"
IMPLEMENT_PHASE_PATH_LITERAL = "references/implement-phase.md"


def _derivation_section_of_create_plan_phase(text):
    start = text.index(DERIVATION_SECTION_HEADING)
    return text[start:]

# --- Copies of the G1 and G3 matchers of
# tests/test_declared_change_set_invariants.py. They follow the same rules as
# the guard there (G1: by sentence; G3: by paragraph), so this module fails
# for the same reason the shared guard would. Kept as an independent copy
# rather than an import: a test module never imports another test module.
EXCLUSION_WORD_RE = re.compile(r"exclud\w*|subtract\w*|ignor\w*|除外", re.IGNORECASE)
ARTIFACT_ROOT_RE = re.compile(r"feature-docs/|test-docs/")
CHANGE_SET_TOKEN_RE = re.compile(
    r"change set|変更集合|containment|verification", re.IGNORECASE
)
BLANK_LINE_RE = re.compile(r"\n[^\S\n]*\n")
LIST_ITEM_START_RE = re.compile(r"[ \t]*(?:[-*+]|\d+[.)])\s")
# `。`, or an ASCII period followed by optional closing characters and then
# whitespace or the end of the block.
SENTENCE_END_RE = re.compile(r"。|\.(?=[*_`)\]\"'”’]*(?:\s|\Z))")


def _normalize_ws(text):
    """Collapse all whitespace runs (including line-wrap newlines) to a
    single space, so a phrase assertion survives this document's hard
    line-wrap column instead of depending on exactly where a wrap falls."""
    return re.sub(r"\s+", " ", text)


def _sentences(text):
    """Split into blocks at blank lines and list item starts, then each block
    into sentences. A line break inside a block is ordinary whitespace."""
    for paragraph in BLANK_LINE_RE.split(text):
        blocks = [[]]
        for line in paragraph.split("\n"):
            if LIST_ITEM_START_RE.match(line):
                blocks.append([])
            blocks[-1].append(line)
        for block in blocks:
            yield from SENTENCE_END_RE.split(_normalize_ws("\n".join(block)))


def _has_verify_side_exclusion_rule(text):
    """True when one sentence holds an exclusion word, an artifact root and a
    change set token. A sentence ends at `。`, at an ASCII period followed by
    whitespace (closing characters may come between) or by the end of its
    block, and at the end of a block (blank line, list item start).

    Known limit: a rule written across two sentences is not detected."""
    return any(
        EXCLUSION_WORD_RE.search(sentence)
        and ARTIFACT_ROOT_RE.search(sentence)
        and CHANGE_SET_TOKEN_RE.search(sentence)
        for sentence in _sentences(text)
    )


def _carries_default_membership_enumeration(text):
    """Contract MK shape (C6c): a document is a carrier only when BOTH root
    literals appear in the same paragraph -- a single literal alone must not
    trip this. Only blank lines end a paragraph; a list item does not."""
    return any(
        ROOT_LITERAL_FEATURE_DOCS in paragraph
        and ROOT_LITERAL_TEST_DOCS in paragraph
        for paragraph in BLANK_LINE_RE.split(text)
    )


def _slice_region(text):
    start = text.index(REGION_START_ANCHOR)
    end = text.index(REGION_END_ANCHOR, start)
    return text[start:end]


# --- AC-1: evidence-gated auto-addition, stated as a named condition.

AUTO_ADD_WORD_RE = re.compile(r"auto-add\w*", re.IGNORECASE)
EVIDENCE_RE = re.compile(r"evidence", re.IGNORECASE)
CRITERION_DROPPED_RE = re.compile(
    r"acceptance criterion\w* would otherwise be dropped", re.IGNORECASE
)
GATING_RE = re.compile(r"only when", re.IGNORECASE)


def _states_evidence_gated_auto_addition(text):
    text = _normalize_ws(text)
    return bool(
        AUTO_ADD_WORD_RE.search(text)
        and EVIDENCE_RE.search(text)
        and CRITERION_DROPPED_RE.search(text)
        and GATING_RE.search(text)
    )


# --- AC-2: absent that evidence, not auto-added; convenience named.

NOT_AUTO_ADDED_RE = re.compile(r"not\s+auto-add\w*", re.IGNORECASE)
CONVENIENCE_RE = re.compile(r"implementer convenience", re.IGNORECASE)


def _states_convenience_is_not_auto_added(text):
    text = _normalize_ws(text)
    return bool(NOT_AUTO_ADDED_RE.search(text) and CONVENIENCE_RE.search(text))


# --- AC-3: containment check retained, scope expansion still stopped.

CONTAINMENT_RE = re.compile(r"containment check", re.IGNORECASE)
SCOPE_EXPANSION_RE = re.compile(
    r"unjustified scope expansion is still stopped", re.IGNORECASE
)


def _states_containment_check_retained(text):
    text = _normalize_ws(text)
    return bool(CONTAINMENT_RE.search(text) and SCOPE_EXPANSION_RE.search(text))


# --- AC-4: audit record carries what was added + evidence; rejection
# carries its reason.

AUDIT_RECORD_RE = re.compile(r"audit record", re.IGNORECASE)
REASON_RE = re.compile(r"reason", re.IGNORECASE)


def _states_audit_record_rule(text):
    text = _normalize_ws(text)
    return bool(
        AUDIT_RECORD_RE.search(text)
        and EVIDENCE_RE.search(text)
        and REASON_RE.search(text)
    )


# --- AC-5: no new phase-state field; reuses the completion-report channel.

NO_NEW_FIELD_RE = re.compile(r"no new phase-state field", re.IGNORECASE)
DEVIATIONS_CHANNEL_RE = re.compile(r"`deviations`\s+channel", re.IGNORECASE)


def _states_no_new_phase_state_field(text):
    text = _normalize_ws(text)
    return bool(NO_NEW_FIELD_RE.search(text) and DEVIATIONS_CHANNEL_RE.search(text))


class TestDeviationRegionIsLocated(unittest.TestCase):
    """Non-vacuity guard: the region every other test in this module scopes
    to actually exists and is non-empty."""

    @classmethod
    def setUpClass(cls):
        cls.full_text = IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        cls.region = _slice_region(cls.full_text)

    def test_document_exists_and_was_read(self):
        self.assertTrue(IMPLEMENT_PHASE_PATH.is_file())
        self.assertGreater(len(self.full_text), 0)

    def test_region_was_located_and_is_non_empty(self):
        self.assertGreater(len(self.region), 0)

    def test_region_is_inside_step_i_2_b_where_deviations_are_collected(self):
        # The deviations field this rule governs is already collected in
        # this same numbered step -- confirm the anchor really sits after
        # that collection point, not somewhere unrelated.
        collect_point = self.full_text.index('"deviations": [...]')
        region_start = self.full_text.index(REGION_START_ANCHOR)
        self.assertLess(collect_point, region_start)


class TestAC1EvidenceGatedAutoAddition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_states_evidence_gated_auto_addition(self):
        self.assertTrue(_states_evidence_gated_auto_addition(self.region))


class TestAC2ConvenienceDoesNotQualify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_states_convenience_is_not_auto_added(self):
        self.assertTrue(_states_convenience_is_not_auto_added(self.region))


class TestAC3ContainmentCheckRetained(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_states_containment_check_retained(self):
        self.assertTrue(_states_containment_check_retained(self.region))


class TestAC4AuditRecordRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_states_audit_record_rule(self):
        self.assertTrue(_states_audit_record_rule(self.region))


class TestAC5NoNewPhaseStateField(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_states_no_new_phase_state_field(self):
        self.assertTrue(_states_no_new_phase_state_field(self.region))


class TestAC6DerivationCitationAndNoGlobEnumeration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full_text = IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        cls.region = _slice_region(cls.full_text)

    def test_region_cites_the_create_plan_derivation_by_path(self):
        self.assertIn(CREATE_PLAN_PHASE_PATH_LITERAL, self.region)

    def test_derivation_is_not_restated_only_cited(self):
        # C2/C6c: the derivation's own enumeration (the two root globs)
        # must not be copied into this document.
        self.assertFalse(
            _carries_default_membership_enumeration(self.full_text)
        )

    def test_whole_document_never_enumerates_both_root_globs_together(self):
        self.assertFalse(
            _carries_default_membership_enumeration(self.full_text)
        )


class TestNoExclusionRuleStated(unittest.TestCase):
    """AC-6 / C6d: no statement that workflow-generated artefacts are
    excluded, ignored or subtracted from the observed change set at
    verification time. Scanned over the WHOLE document (not just the new
    region), matching the repository-wide guard's own scope."""

    @classmethod
    def setUpClass(cls):
        cls.full_text = IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")

    def test_document_was_read(self):
        self.assertGreater(len(self.full_text), 0)

    def test_no_verify_side_exclusion_rule_found(self):
        self.assertFalse(_has_verify_side_exclusion_rule(self.full_text))


class TestAC7FullSuiteOwnershipNote(unittest.TestCase):
    """AC-7's repository-wide guard is owned by a different, already-merged
    feature (tests/test_declared_change_set_invariants.py); C4 forbids this
    task's module from asserting over a file it does not own. This test
    only confirms that guard module exists and already scans
    implement-phase.md, so AC-7's claim is exercisable by the full suite
    run rather than silently unverifiable."""

    def test_shared_guard_module_exists_and_scans_this_document(self):
        guard_path = REPO_ROOT / "tests" / "test_declared_change_set_invariants.py"
        self.assertTrue(guard_path.is_file())
        guard_source = guard_path.read_text(encoding="utf-8")
        self.assertIn('"implement-phase.md"', guard_source)


class TestCreatePlanPhaseCitesAutoAdditionRule(unittest.TestCase):
    """task0015 AC-1 (FR19): create-plan-phase.md's §12 derivation section
    (task0009's/task0015's file) cites this document's auto-addition rule
    by path, without restating its evidence condition -- so the rule and
    its derivation target stay pinned together. C4: this class asserts only
    over create-plan-phase.md, the file task0015 owns; it does not touch
    this module's other, pre-existing implement-phase.md assertions."""

    @classmethod
    def setUpClass(cls):
        cls.full_text = CREATE_PLAN_PHASE_PATH.read_text(encoding="utf-8")
        cls.section = _derivation_section_of_create_plan_phase(cls.full_text)

    def test_document_exists_and_section_is_located_and_non_empty(self):
        self.assertTrue(CREATE_PLAN_PHASE_PATH.is_file())
        self.assertIn(DERIVATION_SECTION_HEADING, self.full_text)
        self.assertGreater(len(self.section), 0)

    def test_derivation_section_cites_this_document_by_path(self):
        self.assertIn(IMPLEMENT_PHASE_PATH_LITERAL, self.section)

    def test_derivation_section_does_not_restate_the_evidence_condition(self):
        self.assertFalse(CRITERION_DROPPED_RE.search(self.section))


class TestCreatePlanPhaseCitationMatchersFlagSyntheticSamples(unittest.TestCase):
    """Negative proof for the two matchers
    `TestCreatePlanPhaseCitesAutoAdditionRule` adds."""

    def test_citation_matcher_flags_absence_of_the_path_literal(self):
        sample = "## 12. Declared change set derivation\n\nNo citation here."
        self.assertNotIn(IMPLEMENT_PHASE_PATH_LITERAL, sample)

    def test_evidence_restatement_matcher_flags_a_synthetic_violation(self):
        bad_sample = (
            "## 12. Declared change set derivation\n\n"
            "admitted only when accompanied by evidence that an existing "
            "acceptance criterion would otherwise be dropped."
        )
        self.assertTrue(CRITERION_DROPPED_RE.search(bad_sample))


class TestMatchersFlagSyntheticSamples(unittest.TestCase):
    """Negative-proof tests, one per new matcher this module adds (module
    docstring inventory), each against a synthetic sample rather than the
    repository."""

    def test_conditional_auto_addition_matcher_requires_evidence_and_addition_together(
        self,
    ):
        gated_sample = (
            "a deviation is auto-added to the declaration only when it is "
            "accompanied by evidence that an existing acceptance criterion "
            "would otherwise be dropped."
        )
        self.assertTrue(_states_evidence_gated_auto_addition(gated_sample))

        # Test Notes' named edge case: unconditional auto-addition (the
        # addition word, with no evidence/gating clause) must NOT pass.
        unconditional_sample = (
            "every reported deviation is auto-added to the declared change "
            "set."
        )
        self.assertFalse(
            _states_evidence_gated_auto_addition(unconditional_sample)
        )

    def test_not_auto_added_matcher_requires_convenience_example_too(self):
        full_sample = (
            "a deviation lacking that evidence -- implementer convenience, "
            "a nicer structure -- is not auto-added."
        )
        self.assertTrue(_states_convenience_is_not_auto_added(full_sample))

        # "not auto-added" alone, no convenience example named, must fail.
        partial_sample = "some deviations are not auto-added to the set."
        self.assertFalse(
            _states_convenience_is_not_auto_added(partial_sample)
        )

    def test_containment_retained_matcher_requires_both_clauses(self):
        full_sample = (
            "the containment check is unchanged; unjustified scope "
            "expansion is still stopped exactly as before."
        )
        self.assertTrue(_states_containment_check_retained(full_sample))

        partial_sample = "the containment check still applies to every task."
        self.assertFalse(_states_containment_check_retained(partial_sample))

    def test_audit_record_matcher_requires_all_three_clauses(self):
        full_sample = (
            "an auto-addition leaves an audit record carrying the evidence "
            "that justified it; a rejected one leaves its reason."
        )
        self.assertTrue(_states_audit_record_rule(full_sample))

        partial_sample = "an audit record is kept for every deviation."
        self.assertFalse(_states_audit_record_rule(partial_sample))

    def test_no_new_field_matcher_requires_channel_reference_too(self):
        full_sample = (
            "no new phase-state field is introduced; the record reuses the "
            "completion-report `deviations` channel already defined above."
        )
        self.assertTrue(_states_no_new_phase_state_field(full_sample))

        partial_sample = "no new phase-state field is ever needed here."
        self.assertFalse(_states_no_new_phase_state_field(partial_sample))

    def test_carrier_matcher_requires_both_literals_not_just_one(self):
        both = (
            "default membership includes `feature-docs/{feature}/**` and "
            "`test-docs/{feature}/**`."
        )
        self.assertTrue(_carries_default_membership_enumeration(both))

        one_only = "see `feature-docs/{feature}/**` for the scope."
        self.assertFalse(_carries_default_membership_enumeration(one_only))

    def test_exclusion_matcher_requires_artifact_root_and_change_set_tokens_too(
        self,
    ):
        violating_sample = (
            "every workflow-generated artifact under `feature-docs/{feature}/**` "
            "is excluded from the observed change set at verification time."
        )
        self.assertTrue(_has_verify_side_exclusion_rule(violating_sample))

        bare_exclusion_word = (
            "unrelated data is ignored elsewhere in this paragraph, for a "
            "reason that has nothing to do with any artifact root."
        )
        self.assertFalse(_has_verify_side_exclusion_rule(bare_exclusion_word))


# --- task0020 (round-2 rework): the writer, the operation, and the
# evidence form for deviation auto-addition.

TASK0020_APPEND_PHRASE = "an append to that same task's `files`"
TASK0020_SAME_COMMIT_PHRASE = "in the same commit as the status update"
# workflow-transition-script/task0003: the append is made by the `wake` op,
# not by hand-written orchestrator edits; the constant keeps its name.
TASK0020_PERFORMED_BY_ORCH_PHRASE = "all performed by the op"
TASK0020_NEVER_REMOVED_PHRASE = (
    "an existing entry is never removed or rewritten by this rule"
)
TASK0020_NOOP_PHRASE = "re-admitting an already listed path is a no-op"

TASK0020_PATH_BEING_ADDED_PHRASE = "the path being added"
TASK0020_IDENTIFIER_PHRASE = (
    "the identifier of the acceptance criterion or requirement that would "
    "otherwise be dropped"
)
TASK0020_OBSERVABLE_OUTCOME_PHRASE = "stated as an observable outcome"
TASK0020_RESOLVE_EXISTS_PHRASE = "must resolve to something that exists"

TASK0020_FILES_ENTRY_RESTING_PHRASE = "the `files` entry this step just appended"
TASK0020_WAKE_COMMIT_RESTING_PHRASE = "wake commit that added it"
TASK0020_WAKE_REPORT_RESTING_PHRASE = "wake phase's own report for that task"
TASK0020_NOT_RESTING_PLACE_PHRASE = "never itself the record's resting place"

# Anti-regression: the pre-rework framing that pointed the completion
# report itself out as the record's resting place must be gone.
OLD_RESTING_PLACE_PHRASE_REMOVED = (
    "leaves its audit record through this same completion-report"
)


def _states_files_append_in_same_commit(text):
    text = _normalize_ws(text)
    return bool(
        TASK0020_APPEND_PHRASE in text
        and TASK0020_PERFORMED_BY_ORCH_PHRASE in text
        and TASK0020_SAME_COMMIT_PHRASE in text
    )


def _states_evidence_form_three_parts(text):
    text = _normalize_ws(text)
    return bool(
        TASK0020_PATH_BEING_ADDED_PHRASE in text
        and TASK0020_IDENTIFIER_PHRASE in text
        and TASK0020_OBSERVABLE_OUTCOME_PHRASE in text
        and TASK0020_RESOLVE_EXISTS_PHRASE in text
    )


def _states_resting_places_not_completion_report(text):
    text = _normalize_ws(text)
    return bool(
        TASK0020_FILES_ENTRY_RESTING_PHRASE in text
        and TASK0020_WAKE_COMMIT_RESTING_PHRASE in text
        and TASK0020_WAKE_REPORT_RESTING_PHRASE in text
        and TASK0020_NOT_RESTING_PLACE_PHRASE in text
    )


class TestTask0020AC1FilesAppendSameCommitNeverRewritten(unittest.TestCase):
    """AC-1 (FR19): step 3 names `tasks.{T}.files` among what it updates,
    as an append performed by the wake op in the same commit as the
    status update; an existing entry is never removed or rewritten, and
    re-admitting an already listed path is a no-op."""

    @classmethod
    def setUpClass(cls):
        cls.full_text = IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        cls.normalized = _normalize_ws(cls.full_text)

    def test_step_3_names_files_append_in_same_commit_by_the_orchestrator(
        self,
    ):
        self.assertTrue(_states_files_append_in_same_commit(self.normalized))

    def test_existing_entry_never_removed_or_rewritten(self):
        self.assertIn(TASK0020_NEVER_REMOVED_PHRASE, self.normalized)

    def test_readmission_of_an_already_listed_path_is_a_no_op(self):
        self.assertIn(TASK0020_NOOP_PHRASE, self.normalized)

    def test_files_append_statement_is_inside_step_3_not_free_floating(self):
        # Test Notes: pin the enumeration inside step 3's own sentence, so
        # a statement that landed in the wrong step fails.
        step_3_start = self.full_text.index(
            "3. **Update workflow.yaml, then commit**"
        )
        step_3_end = self.full_text.index(REGION_START_ANCHOR)
        step_3_text = _normalize_ws(self.full_text[step_3_start:step_3_end])
        self.assertIn(TASK0020_APPEND_PHRASE, step_3_text)
        self.assertIn(TASK0020_NEVER_REMOVED_PHRASE, step_3_text)


class TestTask0020AC2EvidenceFormThreeParts(unittest.TestCase):
    """AC-2 (FR19): the evidence form is three named parts -- the path,
    the identifier, the observable failure -- and the identifier must
    resolve to something that exists."""

    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_evidence_form_states_three_parts_and_resolution_requirement(
        self,
    ):
        self.assertTrue(_states_evidence_form_three_parts(self.region))


class TestTask0020AC4RestingPlacesNamedNotCompletionReport(unittest.TestCase):
    """AC-4 (NFR3): the rule states where the admission decision persists
    -- for an admission, the `files` entry and the wake commit that added
    it; for a decline, the wake report's record of the reason -- and does
    not point at the completion report as the record's resting place."""

    @classmethod
    def setUpClass(cls):
        cls.region = _slice_region(
            IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")
        )

    def test_resting_places_named_and_completion_report_disclaimed(self):
        self.assertTrue(
            _states_resting_places_not_completion_report(self.region)
        )

    def test_old_completion_report_resting_place_framing_is_gone(self):
        self.assertNotIn(OLD_RESTING_PLACE_PHRASE_REMOVED, self.region)


class TestTask0020MatchersFlagSyntheticSamples(unittest.TestCase):
    """Negative-proof tests, one per new matcher this task0020 extension
    adds, each against a synthetic sample rather than the repository."""

    def test_files_append_matcher_requires_orchestrator_and_same_commit_together(
        self,
    ):
        full_sample = (
            "for each admitted deviation, an append to that same task's "
            "`files`, all performed by the op in the same commit as "
            "the status update."
        )
        self.assertTrue(_states_files_append_in_same_commit(full_sample))

        partial_sample = (
            "for each admitted deviation, an append to that same task's "
            "`files`."
        )
        self.assertFalse(_states_files_append_in_same_commit(partial_sample))

    def test_evidence_form_matcher_requires_all_three_parts_and_resolution(
        self,
    ):
        full_sample = (
            "it carries the path being added; the identifier of the "
            "acceptance criterion or requirement that would otherwise be "
            "dropped; and how it fails, stated as an observable outcome. "
            "The named identifier must resolve to something that exists."
        )
        self.assertTrue(_states_evidence_form_three_parts(full_sample))

        partial_sample = (
            "it carries the path being added and an identifier that would "
            "otherwise be dropped."
        )
        self.assertFalse(_states_evidence_form_three_parts(partial_sample))

    def test_resting_place_matcher_requires_admission_decline_and_disclaimer(
        self,
    ):
        full_sample = (
            "an admission's audit record is the `files` entry this step "
            "just appended plus the wake commit that added it; a "
            "decline's reason is recorded in this wake phase's own report "
            "for that task. The completion report is never itself the "
            "record's resting place."
        )
        self.assertTrue(
            _states_resting_places_not_completion_report(full_sample)
        )

        partial_sample = (
            "the decision is recorded through the completion-report "
            "`deviations` channel."
        )
        self.assertFalse(
            _states_resting_places_not_completion_report(partial_sample)
        )


# --- The copied G1 and G3 matchers: sentence rule and paragraph rule.

# Each sample carries the three kinds (exclusion word, artifact root, change
# set token), split over two sentences.
SPLIT_ACROSS_SENTENCE_END_SAMPLES = {
    "japanese full stop": (
        "`feature-docs/` の生成物は除外。変更集合は別に扱う。"
    ),
    "period followed by an emphasis marker": (
        "**Files under `feature-docs/` are excluded.** The change set is "
        "read next."
    ),
    "period followed by a closing parenthesis": (
        "(Files under `feature-docs/` are excluded.) The change set is "
        "read next."
    ),
    "blank line": (
        "Files under `feature-docs/` are excluded\n\n"
        "from the observed change set"
    ),
    "bullet list item start": (
        "- files under `feature-docs/` are excluded\n"
        "- the observed change set is read next"
    ),
    "indented numbered list item start": (
        "Files under `feature-docs/` are excluded\n"
        "  2) the observed change set is read next"
    ),
}

ONE_SENTENCE_VIOLATION_SAMPLES = {
    "file names inside the sentence": (
        "Besides SPEC.md and .gitignore, files under `feature-docs/` are "
        "excluded from the observed change set."
    ),
    "wrapped over several lines": (
        "Files under `feature-docs/`\n"
        "are excluded from the observed\n"
        "change set."
    ),
    "wrapped onto a line that starts with an emphasis marker": (
        "Files under `feature-docs/` are excluded from the\n"
        "**observed** change set."
    ),
}

SEPARATE_PARAGRAPH_ROOTS_SAMPLES = {
    "one blank line": (
        "Membership includes `feature-docs/{feature}/**`.\n\n"
        "Membership includes `test-docs/{feature}/**`."
    ),
    "blank line holding only whitespace": (
        "- `feature-docs/{feature}/**`\n   \n- `test-docs/{feature}/**`"
    ),
}

ONE_PARAGRAPH_ROOTS_SAMPLES = {
    "two adjacent list items": (
        "- `feature-docs/{feature}/**`\n- `test-docs/{feature}/**`"
    ),
    "two sentences on two lines": (
        "Membership includes `feature-docs/{feature}/**`.\n"
        "It also includes `test-docs/{feature}/**`."
    ),
}


class TestCopiedMatchersJudgeBySentenceAndParagraph(unittest.TestCase):
    """Samples for the sentence rule of the G1 copy and the paragraph rule of
    the G3 copy."""

    def test_exclusion_matcher_does_not_join_two_sentences(self):
        for label, sample in SPLIT_ACROSS_SENTENCE_END_SAMPLES.items():
            with self.subTest(label):
                self.assertFalse(_has_verify_side_exclusion_rule(sample))

    def test_exclusion_matcher_detects_a_one_sentence_violation(self):
        for label, sample in ONE_SENTENCE_VIOLATION_SAMPLES.items():
            with self.subTest(label):
                self.assertTrue(_has_verify_side_exclusion_rule(sample))

    def test_carrier_matcher_ignores_roots_in_separate_paragraphs(self):
        for label, sample in SEPARATE_PARAGRAPH_ROOTS_SAMPLES.items():
            with self.subTest(label):
                self.assertFalse(
                    _carries_default_membership_enumeration(sample)
                )

    def test_carrier_matcher_accepts_roots_in_one_paragraph(self):
        for label, sample in ONE_PARAGRAPH_ROOTS_SAMPLES.items():
            with self.subTest(label):
                self.assertTrue(
                    _carries_default_membership_enumeration(sample)
                )


class TestModuleIsDiscoverableAndImportsStdlibOnly(unittest.TestCase):
    def test_module_filename(self):
        self.assertEqual(Path(__file__).name, "test_deviation_auto_addition.py")

    def test_this_module_only_imports_standard_library_modules(self):
        own_source = Path(__file__).read_text(encoding="utf-8")
        allowed_top_level_modules = {"re", "unittest", "pathlib"}
        imported = set(
            re.findall(
                r"^(?:import|from)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
                own_source,
                re.MULTILINE,
            )
        )
        offenders = imported - allowed_top_level_modules
        self.assertEqual(offenders, set(), f"non-stdlib import(s): {offenders}")


if __name__ == "__main__":
    unittest.main()
