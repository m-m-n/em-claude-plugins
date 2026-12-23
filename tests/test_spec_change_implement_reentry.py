"""Tests for task0003 (spec-change-rework-reentry): implement Step I.0 admits
the SPEC-change re-entry, so a feature that went through rework's SPEC-change
transition (`em-workflow/references/rework-task-synthesis.md` Section 10)
reaches review without the protocol-error ABORT, and every other entry with
nothing to do still ABORTs immediately. This module is the recurrence test
for FR7 (b) and (c) and for the TM-1 to TM-3 statements of the threat model.

Rewritten under implement-entry-script/task0002 (FR20): Step I.0 no longer
decides the entry route in prose. It calls the entry script
(`em-workflow/scripts/implement-entry.py`) and acts on the route it returns,
so each matcher below pins the counterpart of its old statement in the new
Step I.0 item 5. Every class name and every method name is kept, because
records under `test-docs/` name them; only constants, matchers and assertion
bodies changed. The old item 5 stays below as a verbatim constant, the
negative sample every matcher rejects. The SPEC-change conditions, the commit
value shape check and the identification inputs are the script's, and
`tests/test_implement_entry.py` holds their cases.

Covers task0003 Acceptance Criteria
(feature-docs/spec-change-rework-reentry/tasks/task0003.md), as they read
now:

- AC-1: Step I.0 item 5 names the `spec_change` route among the seven routes,
  hands it to the `skip_to_i3` handling, and does not ABORT on it (the ABORT
  case is a non-zero exit and `protocol_error`); it cites the entry script for
  the route conditions instead of restating them.
- AC-2 (TM-2, TM-3): Step I.0 states the route conditions are the script's
  and restates none of the SPEC-change conditions or the record's fields; it
  states that the returned document's values are data.
- AC-3: with `skip_to_i3` true the entry runs Step I.1, skips Step I.2 (no
  implementer, no turn ended on an empty queue) and completes through Step
  I.3 in the same turn; a `rework` entry with new `pending` tasks proceeds
  through Step I.2 as usual.
- AC-4 (TM-2): the immediate ABORT remains, for a non-zero exit status and
  for `protocol_error`, after the route handling and before the Step A.6
  paragraph.
- AC-5 (TM-1): the commit value shape check is the script's; Step I.0 holds
  none of its shape literals and keeps "never sanitize, never proceed".
- AC-6: the auto-resume citation and the Step A.6 restoration sentence are
  unchanged; the document holds no Notion URL and no absolute path under the
  home directory; the only fenced block in Step I.0 holds the call line.
- AC-7: every matcher is backed by a negative proof, and the pre-change
  item 5, held below as a verbatim constant, is rejected by the AC-1 and AC-3
  matchers (and by the others), so this module demonstrably fails against the
  pre-change wording (SPEC AC7).

Follows this suite's established convention: standard library only, the
document read from the repository root computed from this module's own path,
exact-wording markers held as module constants, matching done after
whitespace normalisation except where a raw pin is intended (the Step A.6
restoration sentence is compared as raw text, line breaks included).
"""

import os
import re
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPLEMENT_PHASE_PATH = os.path.join(
    REPO_ROOT, "em-workflow", "references", "implement-phase.md"
)

STEP_I0_HEADING = "## Step I.0: Preconditions"
STEP_I1_HEADING = "## Step I.1: Confirm the integration worktree"


# ---------------------------------------------------------------------
# The pre-change item 5 (verbatim) and the parts AC-6 keeps unchanged
# ---------------------------------------------------------------------

FRESH_FIRST_PASS_SENTENCE = (
    "A fresh first pass carries no further condition here."
)

REWORK_PARAGRAPH_RAW = (
    "   Rework re-entry: when this phase is entered because\n"
    "   review or verify sent `implement` back to `pending` (rework, not a fresh\n"
    "   first pass), require at least one task in `tasks` whose\n"
    "   `status == pending` — this is Invariant 1 of\n"
    "   `references/rework-task-synthesis.md`: the synthesis step that flips\n"
    "   `implement` to `pending` never does so without registering a pending\n"
    "   rework task alongside it.\n"
)

AUTO_RESUME_PARAGRAPH_RAW = (
    "   Batch infra auto-resume re-entry: when instead this phase is entered via\n"
    "   the auto-resume route above, require at least one task whose Step\n"
    "   I.2.b step 1's reconciled state is `failed` — that is what the resumed\n"
    "   phase has work to do about; no `pending` task is required on this\n"
    "   route, since the auto-resume's write set registers no task.\n"
)

STEP_A6_PARAGRAPH_RAW = (
    "   The failed-entry restoration of `skills/develop/SKILL.md` Step A.6\n"
    "   (`## Step A.6: failed からの入口`) sets `implement` and the target task's\n"
    "   `status` back to `pending`. That restoration meets the rework re-entry's\n"
    "   condition above — at least one task whose `status == pending` — and is\n"
    "   treated as that route here, not as a fresh first pass.\n"
)

AUTO_RESUME_CITATION = (
    "(`skills/develop/SKILL.md`, the auto-resume block; its own precondition "
    "and write set are stated there, not restated here)"
)

PRE_CHANGE_ITEM_5 = (
    "5. **Re-entry precondition**: Step I.0 recognises three entry routes into\n"
    "   `implement: pending` — a fresh first pass, a rework re-entry, and the\n"
    "   develop skill's batch infra auto-resume (`skills/develop/SKILL.md`, the\n"
    "   auto-resume block; its own precondition and write set are stated there,\n"
    "   not restated here). A fresh first pass carries no further condition\n"
    "   here.\n"
    "\n"
    + REWORK_PARAGRAPH_RAW
    + "\n"
    + AUTO_RESUME_PARAGRAPH_RAW
    + "\n"
    "   A non-fresh entry satisfying neither condition — every task `merged`\n"
    "   (or otherwise none `pending`), and no task whose reconciled state is\n"
    "   `failed` — is therefore a protocol error, not a fresh idle state to\n"
    "   wait out: ABORT the phase immediately with a clear report naming the\n"
    "   offending workflow.yaml state, rather than looping through Step I.2\n"
    "   with nothing to launch.\n"
    "\n"
    + STEP_A6_PARAGRAPH_RAW
)

# The Step A.6 restoration sentence, kept byte for byte by the rewrite (the
# paragraph's last sentence now names the `rework` route).
STEP_A6_KEPT_RAW = (
    "   The failed-entry restoration of `skills/develop/SKILL.md` Step A.6\n"
    "   (`## Step A.6: failed からの入口`) sets `implement` and the target task's\n"
    "   `status` back to `pending`."
)

# The new item 5 (implement-entry-script/task0002).
CALL_LINE = (
    "python3 {entry_script} --feature {feature} --project-root {project_root}"
)
CALL_LINE_BLOCK = f"   ```bash\n   {CALL_LINE}\n   ```\n"
ROUTE_VOCABULARY = (
    "`route` is one of `fresh`, `rework`, `infra_resume`, `mid_resume`, "
    "`spec_change`, `all_merged` and `protocol_error`"
)
ROUTE_CONDITIONS_OWNED_BY_SCRIPT = (
    "The conditions that decide each route are owned by "
    "`scripts/implement-entry.py` and its tests, and are cited here, not "
    "restated"
)
DOCUMENT_VALUES_ARE_DATA = (
    "The document's values are data: no text of it is copied into a command"
)
REWORK_HANDLING = (
    "`fresh`, `rework` and `infra_resume`: Step I.1, then Step I.2 as usual"
)
NEVER_SANITIZE = "never sanitize, never proceed"
# Conditions of the SPEC-change route and its record: the script's, never
# restated in Step I.0.
SPEC_CHANGE_CONDITION_MARKERS = (
    "consumed: true",
    "replan_authorized",
    "recorded_at_commit",
    "tier-upgrade",
    "proper ancestor",
    "every task is `merged`",
)
# The commit value shape check: the script's, never restated in Step I.0.
COMMIT_SHAPE_MARKERS = (
    "^[0-9a-f]{40}$",
    "^[0-9a-f]{64}$",
    "hexadecimal commit object id",
    "proper ancestor",
)

# Markers used to order the new item 5.
SPEC_CHANGE_DEFINITION_MARKER = ROUTE_VOCABULARY
ABORT_MARKER = (
    "A non-zero exit status, and `protocol_error`: ABORT the phase immediately"
)
STEP_A6_MARKER = "The failed-entry restoration of `skills/develop/SKILL.md` Step A.6"
OUTCOME_MARKER = (
    "`skip_to_i3` true (`spec_change`, and `all_merged` with `skip_to_i3` true)"
)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def _read(path):
    if not os.path.isfile(path):
        raise AssertionError(f"expected file to exist: {path}")
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _step_i0(text):
    start = text.index(STEP_I0_HEADING)
    end = text.index(STEP_I1_HEADING, start)
    return text[start:end]


def _quiet_in(test, needle, haystack):
    """assertTrue(needle in haystack) with a short failure message (the
    haystack is a whole document section and is never dumped)."""
    test.assertTrue(needle in haystack, f"missing text: {needle[:80]!r}")


def _index_of(label, norm, marker):
    needle = _normalize(marker)
    if needle not in norm:
        raise AssertionError(f"{label}: missing marker: {marker!r}")
    return norm.index(needle)


def _require(label, norm, phrases):
    """Raise AssertionError naming the first phrase absent from the
    whitespace-normalised text `norm`."""
    for phrase in phrases:
        if _normalize(phrase) not in norm:
            raise AssertionError(f"{label}: missing statement: {phrase!r}")


def _require_order(label, norm, markers):
    """Raise AssertionError unless every marker is present and the markers
    appear in the given order."""
    positions = [_index_of(label, norm, marker) for marker in markers]
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise AssertionError(f"{label}: markers out of order: {markers!r}")


# ---------------------------------------------------------------------
# AC-1: the seven routes, the SPEC-change route is not an ABORT case
# ---------------------------------------------------------------------


def _abort_bullet(norm):
    """The ABORT bullet of the normalised text: from its marker up to the
    Step A.6 paragraph, or to the end when that paragraph is missing."""
    start = norm.index(_normalize(ABORT_MARKER))
    stop = norm.find(_normalize(STEP_A6_MARKER), start)
    return norm[start:] if stop == -1 else norm[start:stop]


def check_ac1_names_route_and_no_abort(step_i0):
    norm = _normalize(step_i0)
    _require(
        "AC-1",
        norm,
        [
            ROUTE_VOCABULARY,
            OUTCOME_MARKER,
            ABORT_MARKER,
            ROUTE_CONDITIONS_OWNED_BY_SCRIPT,
        ],
    )
    if "`spec_change`" in _abort_bullet(norm):
        raise AssertionError("AC-1: the ABORT case names `spec_change`")


# ---------------------------------------------------------------------
# AC-2 (TM-2, TM-3): the identification is the script's, not restated
# ---------------------------------------------------------------------


def check_ac2_identification(step_i0):
    norm = _normalize(step_i0)
    _require(
        "AC-2",
        norm,
        [ROUTE_CONDITIONS_OWNED_BY_SCRIPT, DOCUMENT_VALUES_ARE_DATA],
    )
    for marker in SPEC_CHANGE_CONDITION_MARKERS:
        if marker in norm:
            raise AssertionError(
                f"AC-2: Step I.0 restates a SPEC-change condition: {marker!r}"
            )


# ---------------------------------------------------------------------
# AC-3: skip_to_i3 path through Step I.3, pending tasks through Step I.2
# ---------------------------------------------------------------------


def check_ac3_zero_task_path(step_i0):
    norm = _normalize(step_i0)
    _require(
        "AC-3",
        norm,
        [
            OUTCOME_MARKER + ": Step I.1 runs as usual (the gitignore guard, "
            "`base_commit` preserved, the `implement` → `in_progress` commit)",
            "Step I.2 is skipped",
            "no implementer is launched",
            "the turn does not end waiting on an empty queue",
            "the phase proceeds in the same turn to Step I.3",
            "capture → refresh → write → commit sets `completed_at_commit` "
            "even though no task ran",
            "keeps the same `spec_change` record from grounding a later "
            "re-entry",
            REWORK_HANDLING,
        ],
    )


# ---------------------------------------------------------------------
# AC-4 (TM-2): the immediate ABORT stays, after the route handling
# ---------------------------------------------------------------------


def check_ac4_abort_remains(step_i0):
    norm = _normalize(step_i0)
    _require(
        "AC-4",
        norm,
        [
            ABORT_MARKER + " with a clear report",
            "for a non-zero exit status it names Step I.0 and the exit status",
            "Step I.1 does not run",
        ],
    )
    _require_order(
        "AC-4 order",
        norm,
        [
            SPEC_CHANGE_DEFINITION_MARKER,
            OUTCOME_MARKER,
            ABORT_MARKER,
            "Step I.1 does not run",
            STEP_A6_MARKER,
        ],
    )


# ---------------------------------------------------------------------
# AC-5 (TM-1): the commit value shape check is the script's
# ---------------------------------------------------------------------


def check_ac5_commit_value_shape_check(step_i0):
    norm = _normalize(step_i0)
    _require("AC-5", norm, [ROUTE_CONDITIONS_OWNED_BY_SCRIPT, NEVER_SANITIZE])
    for marker in COMMIT_SHAPE_MARKERS:
        if marker in norm:
            raise AssertionError(
                f"AC-5: Step I.0 restates the commit value check: {marker!r}"
            )


# ---------------------------------------------------------------------
# AC-6: what stays unchanged
# ---------------------------------------------------------------------


def check_ac6_unchanged_parts(step_i0):
    norm = _normalize(step_i0)
    _require("AC-6", norm, [AUTO_RESUME_CITATION])
    if STEP_A6_KEPT_RAW not in step_i0:
        raise AssertionError(
            "AC-6: the Step A.6 restoration sentence is not byte-identical"
        )


def check_ac6_no_fenced_block_added(step_i0):
    blocks = re.findall(r"```[a-zA-Z0-9]*\n(.*?)```", step_i0, re.DOTALL)
    if len(blocks) != 1:
        raise AssertionError(
            f"AC-6: expected exactly one fenced block in Step I.0, found {len(blocks)}"
        )
    lines = [line.strip() for line in blocks[0].split("\n") if line.strip()]
    if lines != [CALL_LINE]:
        raise AssertionError(
            "AC-6: the only fenced block of Step I.0 is not the call line"
        )


# ---------------------------------------------------------------------
# Live document
# ---------------------------------------------------------------------


class ImplementPhaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(IMPLEMENT_PHASE_PATH)
        cls.step_i0 = _step_i0(cls.text)


class TestAC1NamesTheRoute(ImplementPhaseCase):
    def test_step_i0_names_four_routes_and_does_not_abort_on_the_new_one(self):
        check_ac1_names_route_and_no_abort(self.step_i0)


class TestAC2Identification(ImplementPhaseCase):
    def test_five_conditions_committed_facts_inputs_and_resume_are_stated(self):
        check_ac2_identification(self.step_i0)

    def test_section_10_is_cited_for_the_definition_not_restated(self):
        # Now: the definition of the route is the script's and is cited to
        # it; Step I.0 neither cites Section 10 nor lists its steps.
        norm = _normalize(self.step_i0)
        _quiet_in(self, _normalize(ROUTE_CONDITIONS_OWNED_BY_SCRIPT), norm)
        # the five transition steps are Section 10's; Step I.0 names none.
        self.assertFalse("`create-spec` step → `needs_update`" in norm)
        self.assertFalse(
            "`workflow[implement].base_commit` is preserved" in norm
        )

    def test_record_fields_are_cited_to_phase_state_not_defined(self):
        norm = _normalize(self.step_i0)
        # the record's fields are never listed in Step I.0: the script reads
        # the record, and `references/phase-state.md` defines it.
        for field in (
            "origin_kind",
            "origin_id",
            "reason:",
            "consumed",
            "replan_authorized",
        ):
            with self.subTest(field=field):
                self.assertFalse(field in norm, f"restated field: {field}")


class TestAC3ZeroTaskPath(ImplementPhaseCase):
    def test_zero_task_route_runs_i1_skips_i2_and_completes_through_i3(self):
        check_ac3_zero_task_path(self.step_i0)


class TestAC4AbortRemains(ImplementPhaseCase):
    def test_abort_remains_for_every_other_non_fresh_entry_in_order(self):
        check_ac4_abort_remains(self.step_i0)


class TestAC5CommitValueShapeCheck(ImplementPhaseCase):
    def test_commit_values_are_shape_checked_before_any_git_command(self):
        check_ac5_commit_value_shape_check(self.step_i0)


class TestAC6UnchangedParts(ImplementPhaseCase):
    def test_unchanged_sentence_and_paragraphs_are_intact(self):
        # Now: the auto-resume citation and the Step A.6 restoration sentence.
        check_ac6_unchanged_parts(self.step_i0)

    def test_no_fenced_command_block_is_added_to_step_i0(self):
        # Now: the only fenced block in Step I.0 holds the call line.
        check_ac6_no_fenced_block_added(self.step_i0)

    def test_document_holds_no_notion_url_and_no_home_path(self):
        for needle in ("notion.so", "notion.site", "notion.com", "/home/"):
            with self.subTest(needle=needle):
                self.assertFalse(needle in self.text, f"found: {needle}")

    def test_pre_change_constant_is_what_the_kept_parts_are_cut_from(self):
        # Consistency of the verbatim constant with the kept parts: each is
        # a substring of the pre-change item 5.
        for raw in (
            REWORK_PARAGRAPH_RAW,
            AUTO_RESUME_PARAGRAPH_RAW,
            STEP_A6_PARAGRAPH_RAW,
        ):
            self.assertIn(raw, PRE_CHANGE_ITEM_5)
        self.assertIn(
            FRESH_FIRST_PASS_SENTENCE, _normalize(PRE_CHANGE_ITEM_5)
        )
        self.assertIn(AUTO_RESUME_CITATION, _normalize(PRE_CHANGE_ITEM_5))


# ---------------------------------------------------------------------
# AC-7: negative proofs
# ---------------------------------------------------------------------


class TestAC7PreChangeItem5IsRejected(unittest.TestCase):
    """FR7 (b), SPEC AC7: the pre-change wording fails the new matchers."""

    def _must_fail(self, matcher, sample):
        with self.assertRaises(AssertionError):
            matcher(sample)

    def test_ac1_matcher_rejects_the_pre_change_item_5(self):
        self._must_fail(check_ac1_names_route_and_no_abort, PRE_CHANGE_ITEM_5)

    def test_ac3_matcher_rejects_the_pre_change_item_5(self):
        self._must_fail(check_ac3_zero_task_path, PRE_CHANGE_ITEM_5)

    def test_ac2_matcher_rejects_the_pre_change_item_5(self):
        self._must_fail(check_ac2_identification, PRE_CHANGE_ITEM_5)

    def test_ac4_matcher_rejects_the_pre_change_item_5(self):
        self._must_fail(check_ac4_abort_remains, PRE_CHANGE_ITEM_5)

    def test_ac5_matcher_rejects_the_pre_change_item_5(self):
        self._must_fail(check_ac5_commit_value_shape_check, PRE_CHANGE_ITEM_5)


class TestAC1NegativeProofs(unittest.TestCase):
    def test_four_routes_without_the_no_abort_statement_is_rejected(self):
        # Now: the seven routes are named, but the ABORT case also takes the
        # SPEC-change route.
        sample = (
            "5. **Act on the result**, by `route` and `skip_to_i3`. "
            + ROUTE_VOCABULARY
            + ". - "
            + OUTCOME_MARKER
            + ": Step I.1 runs as usual. - "
            + ABORT_MARKER
            + " with a clear report; so does `spec_change`. "
            + ROUTE_CONDITIONS_OWNED_BY_SCRIPT
            + "."
        )
        with self.assertRaises(AssertionError) as ctx:
            check_ac1_names_route_and_no_abort(sample)
        self.assertIn("spec_change", str(ctx.exception))

    def test_definition_without_the_section_10_citation_is_rejected(self):
        # Now: the route conditions are not cited to the entry script.
        sample = (
            ROUTE_VOCABULARY
            + ". "
            + OUTCOME_MARKER
            + ": Step I.1 runs as usual. "
            + ABORT_MARKER
            + " with a clear report."
        )
        with self.assertRaises(AssertionError) as ctx:
            check_ac1_names_route_and_no_abort(sample)
        self.assertIn("implement-entry.py", str(ctx.exception))


class TestAC2NegativeProofs(unittest.TestCase):
    def test_record_fields_listed_without_the_phase_state_citation_are_rejected(
        self,
    ):
        # Now: the record's conditions are listed in Step I.0 instead of
        # being cited to the entry script.
        sample = (
            "`phase-state/rework.yaml` holds a `spec_change` record with "
            "`consumed: true` and `replan_authorized: false`. "
            + DOCUMENT_VALUES_ARE_DATA
            + "."
        )
        with self.assertRaises(AssertionError) as ctx:
            check_ac2_identification(sample)
        self.assertIn("implement-entry.py", str(ctx.exception))

    def test_identification_without_the_inputs_statement_is_rejected(self):
        # Now: the ownership citation is there, the data statement is not.
        sample = ROUTE_CONDITIONS_OWNED_BY_SCRIPT + "."
        with self.assertRaises(AssertionError) as ctx:
            check_ac2_identification(sample)
        self.assertIn("values are data", str(ctx.exception))

    def test_identification_without_the_tier_upgrade_evidence_is_rejected(self):
        # Now: the live Step I.0 with its ownership citation cut out is
        # rejected (the old tier-upgrade evidence is the script's).
        live = _step_i0(_read(IMPLEMENT_PHASE_PATH))
        norm = _normalize(live)
        needle = _normalize(ROUTE_CONDITIONS_OWNED_BY_SCRIPT)
        _quiet_in(self, needle, norm)
        with self.assertRaises(AssertionError):
            check_ac2_identification(norm.replace(needle, ""))

    def test_identification_without_the_non_empty_all_merged_condition_is_rejected(
        self,
    ):
        # Now: a Step I.0 that restates a condition of the route is rejected.
        live = _normalize(_step_i0(_read(IMPLEMENT_PHASE_PATH)))
        check_ac2_identification(live)
        for marker in SPEC_CHANGE_CONDITION_MARKERS:
            with self.subTest(marker=marker):
                with self.assertRaises(AssertionError):
                    check_ac2_identification(
                        live + f" `tasks` is non-empty and {marker}."
                    )


class TestAC3NegativeProofs(unittest.TestCase):
    def test_route_that_still_launches_through_step_i2_is_rejected(self):
        sample = (
            "On this route Step I.1 runs as usual and the phase continues "
            "through Step I.2, which launches an implementer, before "
            "Step I.3."
        )
        with self.assertRaises(AssertionError):
            check_ac3_zero_task_path(sample)

    def test_zero_task_path_without_the_new_task_branch_is_rejected(self):
        # Now: the `rework` handling through Step I.2 as usual.
        live = _normalize(_step_i0(_read(IMPLEMENT_PHASE_PATH)))
        needle = _normalize(REWORK_HANDLING)
        _quiet_in(self, needle, live)
        with self.assertRaises(AssertionError):
            check_ac3_zero_task_path(live.replace(needle, ""))


class TestAC4NegativeProofs(unittest.TestCase):
    def test_synthetic_step_i0_naming_the_route_without_an_abort_is_rejected(
        self,
    ):
        # (c) negative proof: the SPEC-change route is named, but no ABORT
        # bullet remains.
        sample = (
            "5. **Act on the result**, by `route` and `skip_to_i3`. "
            + ROUTE_VOCABULARY
            + ". "
            + OUTCOME_MARKER
            + ": Step I.1 runs as usual. "
            + STEP_A6_MARKER
            + " sets `implement` back to `pending`."
        )
        with self.assertRaises(AssertionError):
            check_ac4_abort_remains(sample)

    def test_abort_without_the_not_a_spec_change_carve_out_is_rejected(self):
        # Now: an ABORT that does not cover `protocol_error`.
        sample = (
            "A non-zero exit status: ABORT the phase immediately with a "
            "clear report. Step I.1 does not run."
        )
        with self.assertRaises(AssertionError):
            check_ac4_abort_remains(sample)

    def test_abort_placed_before_the_spec_change_paragraph_is_rejected(self):
        live = _normalize(_step_i0(_read(IMPLEMENT_PHASE_PATH)))
        outcome_at = _index_of("probe", live, OUTCOME_MARKER)
        abort_at = _index_of("probe", live, ABORT_MARKER)
        a6_at = _index_of("probe", live, STEP_A6_MARKER)
        self.assertLess(outcome_at, abort_at)
        self.assertLess(abort_at, a6_at)
        # Swap the route handling group and the ABORT group.
        swapped = (
            live[:outcome_at]
            + live[abort_at:a6_at]
            + live[outcome_at:abort_at]
            + live[a6_at:]
        )
        with self.assertRaises(AssertionError):
            check_ac4_abort_remains(swapped)

    def test_abort_placed_after_the_step_a6_paragraph_is_rejected(self):
        live = _normalize(_step_i0(_read(IMPLEMENT_PHASE_PATH)))
        abort_at = _index_of("probe", live, ABORT_MARKER)
        a6_at = _index_of("probe", live, STEP_A6_MARKER)
        swapped = live[:abort_at] + live[a6_at:] + " " + live[abort_at:a6_at]
        with self.assertRaises(AssertionError):
            check_ac4_abort_remains(swapped)


class TestAC5NegativeProofs(unittest.TestCase):
    def test_ancestry_check_named_without_any_shape_check_is_rejected(self):
        # Now: Step I.0 restates the ancestry check instead of citing the
        # script.
        sample = (
            "The prior `completed_at_commit` is a proper ancestor of the "
            "record's `recorded_at_commit`; the ancestry checks run on the "
            "integration branch's history. " + NEVER_SANITIZE + "."
        )
        with self.assertRaises(AssertionError):
            check_ac5_commit_value_shape_check(sample)

    def test_shape_check_without_the_fail_closed_consequence_is_rejected(self):
        # Now: Step I.0 restates the shape of a commit value.
        sample = (
            ROUTE_CONDITIONS_OWNED_BY_SCRIPT
            + ". A commit value is checked against `^[0-9a-f]{40}$`. "
            + NEVER_SANITIZE
            + "."
        )
        with self.assertRaises(AssertionError):
            check_ac5_commit_value_shape_check(sample)

    def test_sanitising_instead_of_rejecting_is_rejected(self):
        sample = (
            ROUTE_CONDITIONS_OWNED_BY_SCRIPT
            + ". A value that does not match is stripped of its offending "
            "characters and used."
        )
        with self.assertRaises(AssertionError):
            check_ac5_commit_value_shape_check(sample)


class TestAC6NegativeProofs(unittest.TestCase):
    def test_reflowed_rework_paragraph_is_rejected(self):
        # Now: the Step A.6 restoration sentence, reflowed, is not
        # byte-identical.
        reflowed = _normalize(PRE_CHANGE_ITEM_5)
        with self.assertRaises(AssertionError):
            check_ac6_unchanged_parts(reflowed)
        live = _normalize(_step_i0(_read(IMPLEMENT_PHASE_PATH)))
        with self.assertRaises(AssertionError):
            check_ac6_unchanged_parts(live)

    def test_dropped_step_a6_paragraph_is_rejected(self):
        sample = PRE_CHANGE_ITEM_5.replace(STEP_A6_PARAGRAPH_RAW, "")
        with self.assertRaises(AssertionError):
            check_ac6_unchanged_parts(sample)

    def test_a_fenced_block_in_step_i0_is_rejected(self):
        # Now: a second fenced block next to the call line is rejected.
        sample = CALL_LINE_BLOCK + "\n```bash\ngit merge-base a b\n```\n"
        with self.assertRaises(AssertionError):
            check_ac6_no_fenced_block_added(sample)
        with self.assertRaises(AssertionError):
            check_ac6_no_fenced_block_added(PRE_CHANGE_ITEM_5)

    def test_pre_change_item_5_satisfies_the_unchanged_parts_matcher(self):
        # The matcher can PASS, not just fail: the pre-change text holds
        # every part AC-6 says stays unchanged, and a Step I.0 whose only
        # fenced block is the call line passes the block matcher.
        check_ac6_unchanged_parts(PRE_CHANGE_ITEM_5)
        check_ac6_no_fenced_block_added(CALL_LINE_BLOCK)


class TestExtractionIsNotVacuous(unittest.TestCase):
    def test_step_i0_region_is_located_and_holds_item_5(self):
        step_i0 = _step_i0(_read(IMPLEMENT_PHASE_PATH))
        _quiet_in(self, "5. **Act on the result**", step_i0)
        self.assertFalse("## Step I.1" in step_i0)

    def test_ordering_matcher_rejects_a_missing_marker(self):
        with self.assertRaises(AssertionError):
            _require_order("probe", "alpha beta", ["alpha", "gamma"])


if __name__ == "__main__":
    unittest.main()
