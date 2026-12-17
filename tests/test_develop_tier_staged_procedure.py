"""Tests for task0003 (tier-decision-staged-jev): the staged tier-decision
procedure in `skills/develop/SKILL.md`'s Step A tier-decision section (first
Jev call on the task description alone, a read-only Codex pre-survey, then a
final Jev call that sees the description plus both JSON results), the single
final-score evaluator payload, and the schema_version 2 persisted record.

Covers this task's Acceptance Criteria
(feature-docs/tier-decision-staged-jev/tasks/task0003.md):

- AC-1 (FR1; TS-9): the section describes the three calls in the order first
  Jev call (description only), Codex read-only pre-survey, final Jev call;
  asserted by the relative positions of the three call descriptions.
- AC-2 (FR2, FR6; TS-9): the final Jev call's input is the task description,
  the first Jev call's full JSON result including its confidence, and the
  Codex pre-survey JSON; both Jev calls receive the `question_set` bucket
  descriptions by citation of the rule table.
- AC-3 (FR8, FR9; TS-9): a pre-survey with a non-zero exit, unparseable JSON
  output or a missing required field skips the final Jev call and yields
  tier full; a non-zero exit of either Jev call yields tier full; an
  unusable first Jev call still lets the pre-survey run.
- AC-4 (FR12; TS-9): a pre-survey reporting no remaining work ends the run
  through the no-work-required stop before the final Jev call and before
  any workflow step.
- AC-5 (FR5, FR10; TS-9): the evaluator receives one final score object plus
  `codex_available` and `jev_available` (no two-reading payload); the
  result is recorded as tier.yaml schema_version 2 with the SC-4 presence
  rules; the resume reuse of an existing record is stated; the section
  contains neither `readings_disagree` nor any rule comparing two readings.
- AC-6 (NFR2, NFR4; TS-9): no decimal fraction literal, no `P(0)`, no
  `expectation_clear`, no gate_id value definition and no AskUserQuestion.
- AC-7 (NFR3): each matcher passes on the real section and fails on a forged
  sample that violates it; the section locator asserts a non-empty section
  bounded by its own heading and the next heading of the same or higher
  level; `python3 -m unittest discover -s tests` passes.

Updated by tier-verify-retrospect-scripts task0004 (FR5, FR6): the procedure
now calls `scripts/tier.py` (decide / record), so the AC-3 consequences
(usability, fail-safe to `full`) and the AC-5 evaluator payload and record
field rules are no longer stated in the section. AC-3 now pins that the final
call runs only on `need_final_call`, that step 6 re-runs decide with the final
output and adopts the `decided` tier, and that the usability rules are not
restated; AC-5 now pins decide's single final output and that step 8 records
through `tier.py record` without field rules. The script-call checks proper
live in tests/test_develop_tier_script_calls.py.

Test Notes: locates the section generically (own heading to the next heading
of level <= 3, not a hardcoded sibling heading) so the retrospect block
(owned elsewhere, IMPLEMENTATION.md SC-6) can never affect these tests.
Follows the pattern established by tests/test_tier_decision_step_a.py:
helper matcher functions, `_strip_ws` normalization for hard-wrapped
Japanese prose, and a `Test*MatchersCanFail` class per matcher proving a
negative proof, plus non-vacuity guards.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

TIER_SECTION_HEADING = "### tier 決定"


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _strip_ws(text):
    # Strip ALL whitespace (not collapse to one space): Japanese prose in
    # this document is hard-wrapped without a space at the break point, so a
    # phrase spanning a wrap needs every whitespace character removed to
    # match reliably (same convention as tests/test_tier_decision_step_a.py).
    return re.sub(r"\s+", "", text)


def _contains(text, phrase):
    """True iff `phrase` occurs in `text` once both are whitespace-stripped
    -- safe against hard-wrapping and against a code span split across a
    line break."""
    return _strip_ws(phrase) in _strip_ws(text)


def _locate_section(text, heading):
    """AC-7: locate `heading`'s own line, then slice up to the next heading
    of the same or higher level (fewer or equal leading `#`s) -- never a
    hardcoded sibling heading string, so this genuinely exercises "bounded
    by its own heading and the next heading of the same or higher level"
    rather than assuming where that next heading is. Raises if the heading
    is missing or the resulting section is empty."""
    heading_match = re.search(r"(?m)^" + re.escape(heading), text)
    if heading_match is None:
        raise AssertionError(f"heading not found as its own line: {heading!r}")
    own_level = len(heading) - len(heading.lstrip("#"))
    start = heading_match.start()
    search_from = heading_match.end()
    next_heading_re = re.compile(r"(?m)^(#{1,%d})\s" % own_level)
    next_match = next_heading_re.search(text, search_from)
    end = next_match.start() if next_match is not None else len(text)
    section = text[start:end]
    body_after_heading = section[len(heading) :]
    if not body_after_heading.strip():
        raise AssertionError("located section is empty")
    return section


SKILL_TEXT = _read(SKILL_PATH)
TIER_SECTION = _locate_section(SKILL_TEXT, TIER_SECTION_HEADING)


# ---------------------------------------------------------------------------
# AC-7 (part 1): the generic locator itself -- non-vacuity and failure modes.
# ---------------------------------------------------------------------------


class TestSectionLocator(unittest.TestCase):
    def test_locates_a_nonempty_section(self):
        self.assertGreater(len(TIER_SECTION.strip()), 500)

    def test_section_starts_with_its_own_heading(self):
        self.assertTrue(TIER_SECTION.startswith(TIER_SECTION_HEADING))

    def test_section_stops_before_the_next_heading_of_same_or_higher_level(self):
        # The next heading after "### tier 決定" bounded at level <= 3 is
        # "## Step A.5" (level 2, higher than ###) in the real document;
        # this proves the generic locator actually stopped there rather than
        # running to end-of-file or into a deeper (####) heading.
        self.assertNotIn("## Step A.5", TIER_SECTION)
        self.assertIn("## Step A.5", SKILL_TEXT)

    def test_locator_raises_on_missing_heading(self):
        with self.assertRaises(AssertionError):
            _locate_section("何も見出しが無い文書。", TIER_SECTION_HEADING)

    def test_locator_raises_on_empty_section(self):
        forged = TIER_SECTION_HEADING + "\n## 次の見出し\n本文\n"
        with self.assertRaises(AssertionError):
            _locate_section(forged, TIER_SECTION_HEADING)


# ---------------------------------------------------------------------------
# AC-1: the three calls appear, in order: first Jev call (description only),
# Codex read-only pre-survey, final Jev call.
# ---------------------------------------------------------------------------

FIRST_JEV_CALL_MARKER = (
    "2. **1 回目の判定呼び出し（decision-basis `description_only`）**"
)
CODEX_PRESURVEY_MARKER = "3. **Codex 事前調査**"
FINAL_JEV_CALL_MARKER = (
    "5. **2 回目（最終）の判定呼び出し（decision-basis "
    "`description_plus_code`）**"
)


def _call_marker_offsets(text):
    """Byte offsets (in whitespace-stripped text) of the three call
    markers, or None if any is missing -- absence must never be silently
    treated as "order satisfied"."""
    stripped = _strip_ws(text)
    offsets = []
    for marker in (
        FIRST_JEV_CALL_MARKER,
        CODEX_PRESURVEY_MARKER,
        FINAL_JEV_CALL_MARKER,
    ):
        idx = stripped.find(_strip_ws(marker))
        if idx == -1:
            return None
        offsets.append(idx)
    return tuple(offsets)


def _calls_described_in_order(text):
    offsets = _call_marker_offsets(text)
    if offsets is None:
        return False
    first_idx, codex_idx, final_idx = offsets
    return first_idx < codex_idx < final_idx


class TestAC1CallOrder(unittest.TestCase):
    def test_all_three_call_markers_present(self):
        self.assertIsNotNone(_call_marker_offsets(TIER_SECTION))

    def test_calls_described_in_order(self):
        self.assertTrue(_calls_described_in_order(TIER_SECTION))


class TestAC1MatchersCanFail(unittest.TestCase):
    def test_fails_when_reordered(self):
        # Splice the final-call block before the first-call block: a forged
        # reordering built from the real content, not hand-written text.
        first_idx = TIER_SECTION.index(FIRST_JEV_CALL_MARKER)
        codex_idx = TIER_SECTION.index(CODEX_PRESURVEY_MARKER)
        final_idx = TIER_SECTION.index(FINAL_JEV_CALL_MARKER)
        no_work_idx = TIER_SECTION.index("4. **no-work 停止**")
        before_first = TIER_SECTION[:first_idx]
        first_block = TIER_SECTION[first_idx:codex_idx]
        codex_block = TIER_SECTION[codex_idx:no_work_idx]
        no_work_and_rest = TIER_SECTION[no_work_idx:final_idx]
        final_and_rest = TIER_SECTION[final_idx:]
        forged = (
            before_first
            + final_and_rest
            + first_block
            + codex_block
            + no_work_and_rest
        )
        self.assertFalse(_calls_described_in_order(forged))

    def test_fails_when_final_call_missing(self):
        forged = TIER_SECTION.replace(FINAL_JEV_CALL_MARKER, "")
        self.assertFalse(_calls_described_in_order(forged))

    def test_fails_when_codex_call_missing(self):
        forged = TIER_SECTION.replace(CODEX_PRESURVEY_MARKER, "")
        self.assertFalse(_calls_described_in_order(forged))

    def test_fails_when_first_call_missing(self):
        forged = TIER_SECTION.replace(FIRST_JEV_CALL_MARKER, "")
        self.assertFalse(_calls_described_in_order(forged))

    def test_non_vacuity_real_section_passes(self):
        self.assertTrue(_calls_described_in_order(TIER_SECTION))


# ---------------------------------------------------------------------------
# AC-2: final call's input and the question_set citation on both calls.
# ---------------------------------------------------------------------------


def _states_final_call_input_components(text):
    return (
        _contains(text, "入力はタスク記述")
        and _contains(text, "`confidence` を含む")
        and _contains(text, "Codex の JSON")
    )


def _both_calls_cite_question_set_by_name(text):
    return text.count("`question_set`") >= 2


class TestAC2FinalCallInput(unittest.TestCase):
    def test_states_final_call_input_components(self):
        self.assertTrue(_states_final_call_input_components(TIER_SECTION))

    def test_both_jev_calls_cite_question_set(self):
        self.assertTrue(_both_calls_cite_question_set_by_name(TIER_SECTION))

    def test_no_threshold_or_decision_basis_value_restated_outside_citation(self):
        # `question_set` and `codex_output_schema` are cited by name; their
        # content (bucket wording, field list) is never copied here.
        self.assertNotIn("files_expected", TIER_SECTION)
        self.assertNotIn("changed_lines_approx", TIER_SECTION)


class TestAC2MatchersCanFail(unittest.TestCase):
    def test_final_call_input_matcher_fails_on_forged_copy(self):
        self.assertFalse(_states_final_call_input_components("何も書いていない"))

    def test_question_set_matcher_fails_when_cited_only_once(self):
        forged = TIER_SECTION.replace("`question_set`", "`question_set`", 1)
        # Remove every citation but the first to prove the >=2 count matters.
        first_idx = forged.index("`question_set`")
        after_first = first_idx + len("`question_set`")
        forged = forged[:after_first] + forged[after_first:].replace(
            "`question_set`", "question set"
        )
        self.assertFalse(_both_calls_cite_question_set_by_name(forged))

    def test_non_vacuity_real_section_cites_question_set_at_least_twice(self):
        self.assertGreaterEqual(TIER_SECTION.count("`question_set`"), 2)


# ---------------------------------------------------------------------------
# AC-3: usability consequences. Rewritten by tier-verify-retrospect-scripts
# task0004 (FR5, FR6): `scripts/tier.py decide` now judges usability and the
# fail-safe to `full`, so SKILL.md no longer states those rules. What stays
# checkable in the document: the final call is made only when decide returned
# `need_final_call` (an unusable pre-survey or judgement call never yields
# it), step 6 re-runs decide with the final output and adopts the `decided`
# tier, the rules are attributed to `scripts/tier.py` and `tier-rules.yaml`
# instead of restated, and an unusable first call still lets the pre-survey
# run.
# ---------------------------------------------------------------------------

STEP6_MARKER = "6. **可用性の解決と評価器への委譲**"

# The prose the document carried before decide took the rules over: the
# usability definitions and the availability flags handed to the evaluator.
RESTATED_USABILITY_PHRASES = (
    "終了ステータスが非 0 の場合",
    "JSON オブジェクトとして解釈できない",
    "必須フィールドが欠けている",
    "いずれかが使用不可のときは",
    "何も引かない tier",
)


def _step6_section(text):
    start = text.index(STEP6_MARKER)
    end = text.index("7. **統合 branch/worktree の確保**", start)
    return text[start:end]


def _final_call_runs_only_on_need_final_call(text):
    return _contains(
        text, "4. の decide が `need_final_call` を返した場合に限り"
    ) and _contains(
        text, "`need_final_call` 以外（`decided`）が返ったときは、この呼び出し自体を行わない"
    )


def _step6_reruns_decide_with_final_output_and_adopts_tier(step6):
    return (
        _contains(step6, "`--final-status {5. の終了ステータス}`")
        and _contains(step6, "`--final-output {5. の出力ファイル}`")
        and _contains(step6, "decide をもう一度実行し")
        and _contains(step6, "返った `decided` の結果の `tier` を採用する")
    )


def _step6_attributes_the_rules_to_the_script(step6):
    return _contains(
        step6, "`scripts/tier.py` と `tier-rules.yaml` が持ち、ここでは書き写さない"
    )


def _restates_usability_rules(text):
    return [p for p in RESTATED_USABILITY_PHRASES if _contains(text, p)]


# The sentence step 6 used to repeat; the rule is now stated once, in step 3.
OLD_STEP6_PRESURVEY_RULE = (
    "2. が使用不可であっても、3. の Codex 事前調査はそのまま実行する"
)


def _unusable_first_call_still_lets_presurvey_run(text):
    return _contains(
        text,
        "2. の判定呼び出しが使用可能かどうかにかかわらず必ず実行する",
    ) and not _contains(text, OLD_STEP6_PRESURVEY_RULE)


class TestAC3UsabilityConsequences(unittest.TestCase):
    def test_step6_exists_and_nonempty(self):
        section = _step6_section(TIER_SECTION)
        self.assertGreater(len(section.strip()), 100)

    def test_final_call_runs_only_on_need_final_call(self):
        self.assertTrue(_final_call_runs_only_on_need_final_call(TIER_SECTION))

    def test_step6_reruns_decide_with_final_output_and_adopts_tier(self):
        self.assertTrue(
            _step6_reruns_decide_with_final_output_and_adopts_tier(
                _step6_section(TIER_SECTION)
            )
        )

    def test_step6_attributes_usability_and_fallback_rules_to_the_script(self):
        self.assertTrue(
            _step6_attributes_the_rules_to_the_script(_step6_section(TIER_SECTION))
        )

    def test_unusable_first_call_still_lets_presurvey_run(self):
        self.assertTrue(
            _unusable_first_call_still_lets_presurvey_run(TIER_SECTION)
        )

    def test_usability_rules_are_not_restated_in_the_section(self):
        self.assertEqual(_restates_usability_rules(TIER_SECTION), [])


class TestAC3MatchersCanFail(unittest.TestCase):
    def test_final_call_matcher_fails_on_forged_copy(self):
        self.assertFalse(_final_call_runs_only_on_need_final_call("何も書いていない"))

    def test_final_call_matcher_fails_when_the_condition_is_dropped(self):
        forged = TIER_SECTION.replace("`need_final_call` を返した場合に限り", "を返したとき")
        self.assertNotEqual(forged, TIER_SECTION)
        self.assertFalse(_final_call_runs_only_on_need_final_call(forged))

    def test_step6_rerun_matcher_fails_on_forged_copy(self):
        self.assertFalse(
            _step6_reruns_decide_with_final_output_and_adopts_tier("何も書いていない")
        )

    def test_step6_rerun_matcher_fails_without_the_final_output_arguments(self):
        forged = _step6_section(TIER_SECTION).replace("--final-output", "--other")
        self.assertFalse(
            _step6_reruns_decide_with_final_output_and_adopts_tier(forged)
        )

    def test_attribution_matcher_fails_on_forged_copy(self):
        self.assertFalse(_step6_attributes_the_rules_to_the_script("何も書いていない"))

    def test_first_call_unusable_matcher_fails_on_forged_copy(self):
        self.assertFalse(
            _unusable_first_call_still_lets_presurvey_run("何も書いていない")
        )

    def test_first_call_unusable_matcher_fails_when_step6_repeats_the_rule(self):
        forged = TIER_SECTION + "\n" + OLD_STEP6_PRESURVEY_RULE + "。\n"
        self.assertFalse(_unusable_first_call_still_lets_presurvey_run(forged))

    def test_restatement_detector_fires_on_each_old_phrase(self):
        # Forged sample: a step 6 that states the usability rules again.
        for phrase in RESTATED_USABILITY_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _step6_section(TIER_SECTION) + "\n" + phrase + "\n"
                self.assertEqual(_restates_usability_rules(forged), [phrase])

    def test_non_vacuity_real_step6_passes_every_matcher(self):
        section = _step6_section(TIER_SECTION)
        self.assertTrue(_step6_reruns_decide_with_final_output_and_adopts_tier(section))
        self.assertTrue(_step6_attributes_the_rules_to_the_script(section))
        self.assertTrue(_final_call_runs_only_on_need_final_call(TIER_SECTION))
        self.assertEqual(_restates_usability_rules(section), [])


# ---------------------------------------------------------------------------
# AC-4: no-work-required stop ends the run before the final Jev call and
# before any workflow step.
# ---------------------------------------------------------------------------


def _no_work_stop_precedes_final_call_and_any_workflow_step(text):
    stripped = _strip_ws(text)
    no_work_idx = stripped.find(_strip_ws("4. **no-work 停止**"))
    final_call_idx = stripped.find(_strip_ws(FINAL_JEV_CALL_MARKER))
    ends_before_workflow_step = _strip_ws(
        "いかなる workflow step も実行せずにここで走行を終える"
    ) in stripped
    if no_work_idx == -1 or final_call_idx == -1:
        return False
    return no_work_idx < final_call_idx and ends_before_workflow_step


class TestAC4NoWorkStop(unittest.TestCase):
    def test_no_work_stop_precedes_final_call_and_any_workflow_step(self):
        self.assertTrue(
            _no_work_stop_precedes_final_call_and_any_workflow_step(TIER_SECTION)
        )

    def test_hyphenated_stop_point_name_present(self):
        self.assertIn("no-work-required", TIER_SECTION)


class TestAC4MatchersCanFail(unittest.TestCase):
    def test_fails_on_forged_copy(self):
        self.assertFalse(
            _no_work_stop_precedes_final_call_and_any_workflow_step("何も書いていない")
        )

    def test_fails_when_final_call_precedes_no_work_stop(self):
        no_work_idx = TIER_SECTION.index("4. **no-work 停止**")
        final_idx = TIER_SECTION.index(FINAL_JEV_CALL_MARKER)
        step6_idx = TIER_SECTION.index(STEP6_MARKER)
        forged = (
            TIER_SECTION[:no_work_idx]
            + TIER_SECTION[final_idx:step6_idx]
            + TIER_SECTION[no_work_idx:final_idx]
            + TIER_SECTION[step6_idx:]
        )
        self.assertFalse(_no_work_stop_precedes_final_call_and_any_workflow_step(forged))


# ---------------------------------------------------------------------------
# AC-5: single final-score evaluator payload, schema_version 2 presence
# rules, resume reuse, no two-reading residue.
# ---------------------------------------------------------------------------


def _decide_receives_single_final_output(text):
    # Rewritten by tier-verify-retrospect-scripts task0004: the evaluator
    # payload (`final_score` plus the two availability flags) is gone from the
    # document; decide takes the one final call's status and output file.
    return (
        _contains(text, "--final-status")
        and _contains(text, "--final-output")
        and "readings" not in text
        and "final_score" not in text
    )


STEP8_START_PATTERN = r"(?m)^8\. \*\*永続化\*\*"

# The field rules step 8 stated before `tier.py record` took them over.
OLD_STEP8_FIELD_RULE_PHRASES = (
    "`schema_version` は常に `2`",
    "使用可能だった判定呼び出しの分だけ",
    "使用可能だったときのみ書く",
    "`threshold_rows:` から始まらないときのみ書く",
)


def _step8_item(text):
    match = re.search(STEP8_START_PATTERN, text)
    if match is None:
        raise ValueError("step 8 list item not found")
    start = match.start()
    lines = text[start:].splitlines(keepends=True)
    consumed = len(lines[0])
    for line in lines[1:]:
        if line.strip() and not line[0].isspace():
            break
        consumed += len(line)
    return text[start : start + consumed]


def _step8_records_through_the_script_and_keeps_no_field_rule(text):
    item = _step8_item(text)
    return (
        _contains(item, 'scripts/tier.py" record')
        and _contains(item, "--decision")
        and _contains(item, "記録するフィールドの規則は `scripts/tier.py` が持ち")
        and not any(_contains(item, p) for p in OLD_STEP8_FIELD_RULE_PHRASES)
    )


def _states_resume_reuse(text):
    return _contains(text, "永続化済み判定の再利用") and _contains(
        text, "判定をやり直さず"
    )


class TestAC5EvaluatorPayloadAndRecord(unittest.TestCase):
    def test_decide_receives_single_final_output(self):
        self.assertTrue(_decide_receives_single_final_output(TIER_SECTION))

    def test_step8_records_through_the_script_and_keeps_no_field_rule(self):
        self.assertTrue(
            _step8_records_through_the_script_and_keeps_no_field_rule(TIER_SECTION)
        )

    def test_states_resume_reuse(self):
        self.assertTrue(_states_resume_reuse(TIER_SECTION))

    def test_no_readings_disagree_string(self):
        self.assertNotIn("readings_disagree", TIER_SECTION)

    def test_no_rule_comparing_two_readings(self):
        self.assertNotIn("評価器は各読みがそれぞれ決定する tier を比較し", TIER_SECTION)


class TestAC5MatchersCanFail(unittest.TestCase):
    def test_decide_payload_matcher_fails_on_forged_two_reading_copy(self):
        forged = TIER_SECTION + "\nreadings: [...]\n"
        self.assertFalse(_decide_receives_single_final_output(forged))

    def test_decide_payload_matcher_fails_on_forged_final_score_copy(self):
        forged = TIER_SECTION + "\n評価器には `final_score` を渡す。\n"
        self.assertFalse(_decide_receives_single_final_output(forged))

    def test_decide_payload_matcher_fails_on_forged_blank_copy(self):
        self.assertFalse(_decide_receives_single_final_output("何も書いていない"))

    def test_record_matcher_fails_on_forged_copy(self):
        self.assertFalse(
            _step8_records_through_the_script_and_keeps_no_field_rule(
                "8. **永続化**: 何も書いていない\n"
            )
        )

    def test_record_matcher_fails_when_a_field_rule_returns_to_step8(self):
        for phrase in OLD_STEP8_FIELD_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = TIER_SECTION.replace(
                    "   `tier_decision.confidence` への転記",
                    "   - " + phrase + "\n   `tier_decision.confidence` への転記",
                    1,
                )
                self.assertNotEqual(forged, TIER_SECTION)
                self.assertFalse(
                    _step8_records_through_the_script_and_keeps_no_field_rule(forged)
                )

    def test_resume_matcher_fails_on_forged_copy(self):
        self.assertFalse(_states_resume_reuse("何も書いていない"))

    def test_readings_disagree_absence_matcher_fires_on_forged_copy(self):
        forged = TIER_SECTION + "\nfallback_matrix:readings_disagree\n"
        self.assertIn("readings_disagree", forged)

    def test_two_reading_comparison_absence_matcher_fires_on_forged_copy(self):
        forged = TIER_SECTION + "\n評価器は各読みがそれぞれ決定する tier を比較し\n"
        self.assertIn("評価器は各読みがそれぞれ決定する tier を比較し", forged)


# ---------------------------------------------------------------------------
# AC-6: no decimal fraction literal, no P(0), no expectation_clear, no
# gate_id value definition, no AskUserQuestion.
# ---------------------------------------------------------------------------

DECIMAL_LITERAL_RE = re.compile(r"\d+\.\d+")


def _find_ac6_violations(text):
    violations = []
    if DECIMAL_LITERAL_RE.search(text):
        violations.append("decimal_literal")
    if "P(0)" in text:
        violations.append("P(0)")
    if "expectation_clear" in text:
        violations.append("expectation_clear")
    if re.search(r"gate_id:\s*\S", text):
        violations.append("gate_id_value")
    if "AskUserQuestion" in text:
        violations.append("AskUserQuestion")
    return violations


class TestAC6ForbiddenTokens(unittest.TestCase):
    def test_no_violations_in_real_section(self):
        self.assertEqual(_find_ac6_violations(TIER_SECTION), [])

    def test_gate_id_word_in_disclaimer_is_not_a_value_definition(self):
        # The section's own disclaimer sentence legitimately contains the
        # bare word "gate_id" (never a "gate_id: value" definition) -- this
        # proves the real section's clean AC-6 pass is not a fluke of the
        # word being absent altogether.
        self.assertIn("gate_id", TIER_SECTION)
        self.assertIsNone(re.search(r"gate_id:\s*\S", TIER_SECTION))


class TestAC6MatchersCanFail(unittest.TestCase):
    def test_decimal_literal_detected(self):
        self.assertIn("decimal_literal", _find_ac6_violations(TIER_SECTION + "\n0.85\n"))

    def test_p0_detected(self):
        self.assertIn("P(0)", _find_ac6_violations(TIER_SECTION + "\nP(0) が高い\n"))

    def test_expectation_clear_detected(self):
        self.assertIn(
            "expectation_clear",
            _find_ac6_violations(TIER_SECTION + "\nexpectation_clear を見る\n"),
        )

    def test_gate_id_value_detected(self):
        self.assertIn(
            "gate_id_value",
            _find_ac6_violations(TIER_SECTION + "\ngate_id: tier.no-work\n"),
        )

    def test_ask_user_question_detected(self):
        self.assertIn(
            "AskUserQuestion",
            _find_ac6_violations(TIER_SECTION + "\nAskUserQuestion で確認する。\n"),
        )


# ---------------------------------------------------------------------------
# codex-consult-output-scratchpad task0001 (AC-4, AC-5, AC-6): step 3 (Codex
# pre-survey) cites -- and never restates -- the saved-output placement rule
# that `references/question-resolution.md` defines in step 2 ("Wrapper
# invocation") of the Codex consultation procedure.
# ---------------------------------------------------------------------------

QUESTION_RESOLUTION_PATH = PLUGIN_ROOT / "references" / "question-resolution.md"
STEP3_START_MARKER = CODEX_PRESURVEY_MARKER
STEP3_END_MARKER = "4. **no-work 停止**"

# The English rule sentences defined in question-resolution.md step 2. They
# are held here only so the citation can be shown to NOT repeat them;
# `test_rule_sentences_are_the_ones_question_resolution_defines` ties each to
# the defining document, so a stale copy fails instead of silently passing.
RULE_SENTENCES = (
    "When the output of a `run_agy_exec.py` or `run_codex_exec.sh` call "
    "(stdout or stderr) is saved to a file, that file is placed in the session scratchpad "
    "directory: the per-session scratchpad directory the harness provides.",
    "This holds on every turn, on any harness entry, including the turns "
    "after a mid-consultation move to a later entry.",
    "The file is never written under `{project_root}`, and the redirect "
    "target is never a path relative to the current directory.",
    "Saving the output stays optional: when nothing is saved, this rule "
    "imposes nothing.",
)

# Terms that belong to the rule itself; the citation carries none of them,
# in English or Japanese. Matched case-insensitively on whitespace-stripped
# text, so a Japanese restatement is caught as well as an English one.
PLACEMENT_TERMS = (
    "scratchpad",
    "スクラッチパッド",
    "project root",
    "プロジェクトルート",
    "project_root",
)

# Pre-fix step 3 text, copied from the base revision (before the citation
# existed), including the head of step 4 so the region slicer sees both
# markers. Deliberately NOT read from the edited document, so the negative
# twin keeps representing the pre-fix wording after the fix.
PRE_FIX_STEP3_TEXT = """\
3. **Codex 事前調査**: `${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh
   readonly` による読み取り専用の事前調査を 1 回行う。2. の判定呼び出し
   が使用可能かどうかにかかわらず必ず実行する — 使用不可であっても次の
   no-work 停止に到達できるようにするため。求める事実の定義は
   `tier-rules.yaml` の `codex_output_schema` を参照する（ここでは書き
   写さない）。
4. **no-work 停止**: 3. の Codex 事前調査が使用可能で、かつ「作業が残って
"""


def _step3_region(text):
    """The step 3 region -- the text between the "3. **Codex 事前調査**" and
    "4. **no-work 停止**" markers, within whatever section text is passed
    (the real code passes `TIER_SECTION`). Fails (an AssertionError, never a
    silent empty string) when either marker is missing or ambiguous, when the
    markers are out of order, or when the region between them is empty."""
    for marker in (STEP3_START_MARKER, STEP3_END_MARKER):
        count = text.count(marker)
        if count != 1:
            raise AssertionError(
                f"expected marker exactly once, found {count}x: {marker!r}"
            )
    start = text.index(STEP3_START_MARKER)
    end = text.index(STEP3_END_MARKER)
    if end < start:
        raise AssertionError(
            "step 3 markers are out of order: "
            f"{STEP3_END_MARKER!r} precedes {STEP3_START_MARKER!r}"
        )
    region = text[start + len(STEP3_START_MARKER) : end]
    if not region.strip():
        raise AssertionError("step 3 region is empty")
    return region


def _cites_saved_output_placement_rule(region):
    """AC-4 matcher: the region names `references/question-resolution.md`,
    the "Codex consultation procedure" and its "Wrapper invocation" step 2 as
    governing where a saved pre-survey output goes."""
    return (
        _contains(region, "`references/question-resolution.md`")
        and _contains(region, "Codex consultation procedure")
        and _contains(region, "step 2（Wrapper invocation）")
        and _contains(region, "保存した出力の置き場所")
    )


def _restates_saved_output_rule(region):
    """AC-5 matcher (true = violation): the region repeats one of the rule
    sentences verbatim, or carries one of the rule's placement terms."""
    stripped = _strip_ws(region).lower()
    for sentence in RULE_SENTENCES:
        if _strip_ws(sentence).lower() in stripped:
            return True
    return any(_strip_ws(term).lower() in stripped for term in PLACEMENT_TERMS)


_BRACED_VARIABLE_RE = re.compile(r"\$\{[^}]*\}")
_BARE_VARIABLE_RE = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*")
_GUARDED_VARIABLE_RE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-[^}]*\}")


def _shell_variable_tokens(text):
    """Every shell-variable token in `text`, braced (`${NAME...}`) and bare
    (`$NAME`) alike. Braced tokens are taken first and blanked out, so a
    variable nested in a braced default is not counted twice."""
    tokens = _BRACED_VARIABLE_RE.findall(text)
    remainder = _BRACED_VARIABLE_RE.sub(" ", text)
    tokens += _BARE_VARIABLE_RE.findall(remainder)
    return tokens


def _unguarded_new_variables(region, pre_fix_region):
    """NFR1 check (AC-6): every shell-variable token in `region` is either
    already present in the pre-fix region or in the guarded default form
    `${VAR:-default}`. Returns the offending tokens."""
    allowed = set(_shell_variable_tokens(pre_fix_region))
    return [
        token
        for token in _shell_variable_tokens(region)
        if token not in allowed and not _GUARDED_VARIABLE_RE.fullmatch(token)
    ]


class TestStep3SavedOutputCitation(unittest.TestCase):
    def setUp(self):
        self.region = _step3_region(TIER_SECTION)

    def test_ac4_step3_region_is_located_inside_the_tier_section(self):
        # The slice comes from the module's existing TIER_SECTION locator,
        # and still contains the step's original, unchanged sentences.
        self.assertIn(STEP3_START_MARKER, TIER_SECTION)
        self.assertTrue(_contains(self.region, "読み取り専用の事前調査を 1 回行う"))
        self.assertTrue(_contains(self.region, "`codex_output_schema` を参照する"))

    def test_ac4_step3_cites_question_resolution_codex_procedure_step2(self):
        self.assertTrue(_contains(self.region, "`references/question-resolution.md`"))
        self.assertTrue(_contains(self.region, "Codex consultation procedure"))
        self.assertTrue(_contains(self.region, "Wrapper invocation"))
        self.assertTrue(_cites_saved_output_placement_rule(self.region))

    def test_ac4_citation_is_a_japanese_sentence_about_saved_pre_survey_output(self):
        self.assertTrue(_contains(self.region, "事前調査が返す JSON をファイルに保存する場合"))
        self.assertTrue(_contains(self.region, "保存した出力の置き場所"))
        self.assertTrue(_contains(self.region, "に従う"))

    def test_ac4_cited_target_exists_in_question_resolution(self):
        # The names the citation uses are real identifiers of the cited
        # document, not invented ones.
        norm = re.sub(r"\s+", " ", _read(QUESTION_RESOLUTION_PATH))
        self.assertIn("### Codex consultation procedure", norm)
        self.assertIn("2. **Wrapper invocation.**", norm)

    def test_ac5_rule_sentences_are_the_ones_question_resolution_defines(self):
        # Ties the RULE_SENTENCES copies to their defining document, so a
        # reworded rule makes this fail instead of leaving the
        # non-restatement check below comparing against stale text.
        defining = _read(QUESTION_RESOLUTION_PATH)
        for sentence in RULE_SENTENCES:
            with self.subTest(sentence=sentence[:50]):
                self.assertTrue(_contains(defining, sentence))

    def test_ac5_step3_does_not_restate_the_rule_sentences_verbatim(self):
        for sentence in RULE_SENTENCES:
            with self.subTest(sentence=sentence[:50]):
                self.assertFalse(_contains(self.region, sentence))

    def test_ac5_step3_carries_no_placement_term(self):
        stripped = _strip_ws(self.region).lower()
        for term in PLACEMENT_TERMS:
            with self.subTest(term=term):
                self.assertNotIn(_strip_ws(term).lower(), stripped)

    def test_ac5_step3_is_not_a_restatement_by_the_combined_matcher(self):
        self.assertFalse(_restates_saved_output_rule(self.region))

    def test_ac6_step3_introduces_no_unguarded_shell_variable(self):
        pre_fix_region = _step3_region(PRE_FIX_STEP3_TEXT)
        self.assertEqual(_unguarded_new_variables(self.region, pre_fix_region), [])

    def test_ac6_step3_variable_tokens_are_the_pre_fix_ones(self):
        # Non-vacuity of the check above: the pre-fix region does carry a
        # shell variable, and the fixed region carries exactly that set.
        pre_fix_region = _step3_region(PRE_FIX_STEP3_TEXT)
        self.assertEqual(
            _shell_variable_tokens(pre_fix_region), ["${CLAUDE_PLUGIN_ROOT}"]
        )
        self.assertEqual(
            sorted(_shell_variable_tokens(self.region)),
            sorted(_shell_variable_tokens(pre_fix_region)),
        )

    def test_step3_keeps_the_existing_markers_and_neighbouring_steps(self):
        # The step markers the rest of this module indexes are unchanged and
        # still appear in order.
        self.assertTrue(_calls_described_in_order(TIER_SECTION))
        self.assertLess(
            TIER_SECTION.index(STEP3_START_MARKER),
            TIER_SECTION.index(STEP3_END_MARKER),
        )


class TestStep3CitationMatchersCanFail(unittest.TestCase):
    """Negative twins and extractor failure modes for the step 3 citation.
    The twin is the pre-fix step 3 text, passed through the same slicer and
    the identical predicates the real-section assertions use."""

    def setUp(self):
        self.pre_fix_region = _step3_region(PRE_FIX_STEP3_TEXT)

    def test_pre_fix_literal_is_non_trivial(self):
        self.assertGreater(len(_strip_ws(self.pre_fix_region)), 100)
        self.assertTrue(_contains(self.pre_fix_region, "`tier-rules.yaml`"))

    def test_ac5_citation_matcher_does_not_match_pre_fix_step3(self):
        self.assertFalse(_cites_saved_output_placement_rule(self.pre_fix_region))

    def test_ac5_each_citation_name_is_absent_from_pre_fix_step3(self):
        for name in (
            "`references/question-resolution.md`",
            "Codex consultation procedure",
            "Wrapper invocation",
            "保存した出力の置き場所",
        ):
            with self.subTest(name=name):
                self.assertFalse(_contains(self.pre_fix_region, name))

    def test_ac5_citation_matcher_passes_on_a_region_that_carries_the_citation(self):
        # Non-vacuity: the matcher is not constant-False.
        cited = (
            "   事前調査が返す JSON をファイルに保存する場合、その保存した出力の\n"
            "   置き場所は `references/question-resolution.md` の Codex consultation\n"
            "   procedure、step 2（Wrapper invocation）に従う。\n"
        )
        forged = PRE_FIX_STEP3_TEXT.replace(
            "4. **no-work 停止**", cited + "4. **no-work 停止**"
        )
        self.assertTrue(_cites_saved_output_placement_rule(_step3_region(forged)))

    def test_ac5_citation_matcher_needs_every_name(self):
        cited = (
            "事前調査が返す JSON をファイルに保存する場合、その保存した出力の"
            "置き場所は `references/question-resolution.md` の Codex "
            "consultation procedure、step 2（Wrapper invocation）に従う。"
        )
        self.assertTrue(_cites_saved_output_placement_rule(cited))
        for dropped in (
            "`references/question-resolution.md`",
            "Codex consultation procedure",
            "Wrapper invocation",
        ):
            with self.subTest(dropped=dropped):
                self.assertFalse(
                    _cites_saved_output_placement_rule(cited.replace(dropped, "X"))
                )

    def test_ac5_restatement_matcher_is_clean_on_pre_fix_step3(self):
        self.assertFalse(_restates_saved_output_rule(self.pre_fix_region))

    def test_ac5_restatement_matcher_detects_a_verbatim_rule_sentence(self):
        for sentence in RULE_SENTENCES:
            with self.subTest(sentence=sentence[:50]):
                forged = self.pre_fix_region + "\n   " + sentence + "\n"
                self.assertTrue(_restates_saved_output_rule(forged))

    def test_ac5_restatement_matcher_detects_each_placement_term(self):
        # A Japanese restatement shares no verbatim English sentence with the
        # rule; the placement terms are what catch it.
        for term in PLACEMENT_TERMS:
            for variant in (term, term.upper(), term.replace(" ", "\n   ")):
                with self.subTest(term=term, variant=variant):
                    forged = self.pre_fix_region + "\n   " + variant + "に置く。\n"
                    self.assertTrue(_restates_saved_output_rule(forged))

    def test_ac5_restatement_matcher_detects_a_japanese_restatement(self):
        forged = (
            self.pre_fix_region
            + "\n   保存した出力はセッションのスクラッチパッドに置く。\n"
        )
        self.assertTrue(_restates_saved_output_rule(forged))

    def test_ac6_pre_fix_region_passes_the_variable_check(self):
        self.assertEqual(
            _unguarded_new_variables(self.pre_fix_region, self.pre_fix_region),
            [],
        )

    def test_ac6_bare_redirect_through_undefined_variable_fails_the_check(self):
        # The incident's form: the orchestrator-local `$S` used as the
        # redirect directory.
        forged = (
            self.pre_fix_region
            + "\n   出力は `> $S/presurvey.out 2> $S/presurvey.err` に保存する。\n"
        )
        self.assertEqual(
            _unguarded_new_variables(forged, self.pre_fix_region), ["$S", "$S"]
        )

    def test_ac6_braced_variable_without_default_fails_the_check(self):
        forged = self.pre_fix_region + "\n   `> ${S}/presurvey.out`\n"
        self.assertEqual(
            _unguarded_new_variables(forged, self.pre_fix_region), ["${S}"]
        )

    def test_ac6_guarded_default_form_is_accepted(self):
        forged = self.pre_fix_region + "\n   `> ${SCRATCH_DIR:-/tmp}/presurvey.out`\n"
        self.assertEqual(_unguarded_new_variables(forged, self.pre_fix_region), [])

    def test_ac6_variable_nested_in_a_guarded_default_is_not_double_counted(self):
        self.assertEqual(
            _shell_variable_tokens("${CODEX_HOME:-$HOME/.codex} と $PROMPT"),
            ["${CODEX_HOME:-$HOME/.codex}", "$PROMPT"],
        )

    # --- region slicer: fails loudly, never a silent empty string ----------

    def test_slicer_fails_when_start_marker_missing(self):
        forged = PRE_FIX_STEP3_TEXT.replace(STEP3_START_MARKER, "3. **調査**")
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_fails_when_end_marker_missing(self):
        forged = PRE_FIX_STEP3_TEXT.replace(STEP3_END_MARKER, "4. **停止**")
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_fails_when_markers_are_out_of_order(self):
        start = PRE_FIX_STEP3_TEXT.index(STEP3_START_MARKER)
        end = PRE_FIX_STEP3_TEXT.index(STEP3_END_MARKER)
        forged = PRE_FIX_STEP3_TEXT[end:] + PRE_FIX_STEP3_TEXT[start:end]
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_fails_when_a_marker_occurs_twice(self):
        with self.assertRaises(AssertionError):
            _step3_region(PRE_FIX_STEP3_TEXT + PRE_FIX_STEP3_TEXT)

    def test_slicer_fails_when_region_is_empty(self):
        forged = STEP3_START_MARKER + "\n" + STEP3_END_MARKER + ": text\n"
        with self.assertRaises(AssertionError):
            _step3_region(forged)


# ---------------------------------------------------------------------------
# AC-7 (part 2): this module's own hygiene (stdlib-only imports).
# ---------------------------------------------------------------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_own_imports_are_all_stdlib(self):
        with open(__file__, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=__file__)

        stdlib_names = set(sys.stdlib_module_names)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

        self.assertTrue(imported, "expected at least one import in this module")
        non_stdlib = imported - stdlib_names
        self.assertEqual(non_stdlib, set(), f"non-stdlib imports found: {non_stdlib}")


if __name__ == "__main__":
    unittest.main()
