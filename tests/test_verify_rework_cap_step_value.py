"""verify-cap-terminal-step / task0001: the `step` value of a cap-reached run.

`em-workflow/references/batch-terminal-line.md` (the contract) owns the value
rules of the batch structured result. Its `step` bullet of `## Field values`
must state that a stop bound to the `verify-rework-cap` stop point takes
`verify`, that this exception takes precedence over the `no-step` sentinel
rule, and that the cap-reached run is the third outcome of its Step C
statement. `em-workflow/skills/develop/SKILL.md` states, in its
"## バッチ構造化結果" section, the step the cap-reached run executed. This
module checks that the two documents give the same value.

Every matcher below has a negative proof built from the REAL pre-change
wording (`PRE_CHANGE_STEP_BULLET`, the whole `step` bullet captured verbatim
from the base commit) or from a forged SKILL.md section, and a non-vacuity
check that the fixture is otherwise well formed -- so a matcher that rejects
for the wrong reason (or accepts everything) is caught.

Matchers (all read raw document text; no other test module is imported):

- `slice_step_bullet`: the `step` bullet of `## Field values`.
- `extract_cap_value` (TS-1): the value the single sentence naming
  `verify-rework-cap` assigns with "takes".
- `matches_precedence` (TS-2): that same sentence states that it takes
  precedence over the `no-step` sentinel rule.
- `matches_step_c_outcomes` (TS-6): the Step C statement holds the three
  outcomes, the cap-reached run's `verify` tied to the cap-reached exception.
- `extract_skill_cap_value` (TS-3): the X of 「cap 到達走行の実行した step は X
  である」 in SKILL.md's "## バッチ構造化結果" section.
- `values_are_consistent` (TS-3): both extractors return a value, and equal.
- `cap_sentence_follows_emission_rule` (emit-batch-result-script/task0003,
  AC-1, AC-3): the "## バッチ構造化結果" section states the emission rule (the
  final message is the standard output of the result script) before the
  paragraph that holds the cap-reached run's step statement, which stays in
  that section unchanged.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "develop" / "SKILL.md"
RECORD_PATH = (
    REPO_ROOT
    / "test-docs"
    / "verify-cap-terminal-step"
    / "task0001.tests.yaml"
)

STOP_POINT = "`verify-rework-cap`"
NO_STEP_ANCHOR = "`no-step` applies whenever"
SKILL_SECTION_HEADING = "バッチ構造化結果"

# The only backtick-quoted hyphenated tokens the text from the `no-step`
# anchor to the end of the `step` bullet may hold (FR4: the existing no-step
# stop-point extraction must keep returning exactly the four stop points).
ALLOWED_TOKENS_AFTER_ANCHOR = frozenset(
    {
        "stop-condition-6",
        "step-a-abort",
        "step-c-abort",
        "stop-condition-4",
        "no-step",
    }
)
_HYPHENATED_BACKTICK_TOKEN_RE = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")

# Phrases the existing tests pin on the contract (SPEC NFR1). Each is checked
# against the whitespace-normalized `## Field values` section; the one
# physical-line requirement of the `no-step` anchor is checked separately.
NFR1_PHRASES = (
    "names the step EXECUTED in that turn",
    "take precedence over the general rule",
    "the seven `workflow.yaml` step ids (",
    "single sentinel `no-step`",
    "When `state` is `completed` the value is always `retrospect`",
    NO_STEP_ANCHOR,
    "no `workflow.yaml` step was executed in that turn, or the stop occurs "
    "outside Step B",
    "examples, not an exhaustive list",
    "`stop-condition-4` stop takes `no-step` when no step was executed in "
    "that turn",
    "otherwise the general rule applies",
    "raised in Step A.5",
    "command-approval refusal-pattern hard fail",
    "Step C is not a `workflow.yaml` step",
    "normal completion is `retrospect`",
    "`step-c-abort` is `no-step`",
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses every whitespace run (line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _strip_all_whitespace(text):
    """SKILL.md hard-wraps Japanese without spaces, so its sentence is
    compared with all whitespace removed."""
    return re.sub(r"\s+", "", text)


def _level2_section(text, heading):
    """Body of the level-2 section `## <heading>`, up to the next level-2
    heading or the end of the text; None when the heading is absent."""
    matches = list(re.finditer(r"^## (.+?)\s*$", text, re.MULTILINE))
    for i, match in enumerate(matches):
        if match.group(1) == heading:
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            return text[match.end() : end]
    return None


def slice_step_bullet(contract_text):
    """The `step` bullet of `## Field values`, from its opening line to the
    next top-level bullet (or the end of the section). Fails loudly when the
    section or the bullet is absent."""
    section = _level2_section(contract_text, "Field values")
    if section is None:
        raise AssertionError("no `## Field values` section in the contract")
    start = re.search(r"^- `step` — ", section, re.MULTILINE)
    if start is None:
        raise AssertionError("no `step` bullet in `## Field values`")
    rest = section[start.start() :]
    following = re.search(r"\n- ", rest)
    return rest if following is None else rest[: following.start() + 1]


def _sentences(bullet):
    """The bullet's sentences, over whitespace-normalized text."""
    return [s for s in re.split(r"(?<=\.)\s+", _normalize(bullet)) if s]


def _stop_point_sentence(bullet):
    """The one sentence naming the stop point; None when no sentence, or more
    than one sentence, names it."""
    naming = [s for s in _sentences(bullet) if STOP_POINT in s]
    return naming[0] if len(naming) == 1 else None


def extract_cap_value(bullet):
    """TS-1: the backtick-quoted value the single sentence naming
    `verify-rework-cap` assigns with "takes"; None when absent."""
    sentence = _stop_point_sentence(bullet)
    if sentence is None:
        return None
    values = re.findall(r"\btakes\s+`([^`]+)`", sentence)
    return values[0] if len(values) == 1 else None


def matches_precedence(bullet):
    """TS-2: the sentence naming `verify-rework-cap` states that it takes
    precedence over the `no-step` sentinel rule. Reads that sentence only."""
    sentence = _stop_point_sentence(bullet)
    if sentence is None:
        return False
    return "takes precedence over the `no-step` sentinel rule" in sentence


def _step_c_statement(bullet):
    normalized = _normalize(bullet)
    marker = "Step C is not a `workflow.yaml` step"
    index = normalized.find(marker)
    return None if index < 0 else normalized[index:]


def matches_step_c_outcomes(bullet):
    """TS-6: the Step C statement (from "Step C is not a `workflow.yaml`
    step" to the end of the bullet) holds the three outcomes, the
    cap-reached run's `verify` tied to the cap-reached exception. Reads that
    statement only."""
    statement = _step_c_statement(bullet)
    if statement is None:
        return False
    return all(
        (
            re.search(
                r"normal completion is `retrospect` \([^)]*`state` `completed`"
                r"[^)]*\)",
                statement,
            ),
            re.search(
                r"the cap-reached run is `verify` \([^)]*cap-reached exception"
                r"[^)]*\)",
                statement,
            ),
            re.search(
                r"`step-c-abort` is `no-step` \([^)]*sentinel rule[^)]*\)",
                statement,
            ),
        )
    )


def extract_skill_cap_value(skill_text):
    """TS-3: the X of 「cap 到達走行の実行した step は X である」 inside the
    「## バッチ構造化結果」 section of SKILL.md (all whitespace removed);
    None when the section or the sentence is absent."""
    section = _level2_section(skill_text, SKILL_SECTION_HEADING)
    if section is None:
        return None
    flat = _strip_all_whitespace(section)
    values = re.findall(r"cap到達走行の実行したstepは([a-z][a-z0-9-]*)である", flat)
    return values[0] if len(values) == 1 else None


def values_are_consistent(bullet, skill_text):
    """TS-3: both extractors return a value and the two values are equal."""
    contract_value = extract_cap_value(bullet)
    skill_value = extract_skill_cap_value(skill_text)
    return (
        contract_value is not None
        and skill_value is not None
        and contract_value == skill_value
    )


SKILL_EMISSION_COMMAND = (
    "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH"
)
SKILL_CAP_SENTENCE_START = "cap到達走行の実行したstepは"


def cap_sentence_follows_emission_rule(skill_text):
    """emit-batch-result-script/task0003 (AC-1, AC-3): inside the
    「## バッチ構造化結果」 section of SKILL.md (all whitespace removed) the
    invocation of the result script appears, and it appears before the
    sentence that gives the cap-reached run's step; False when the section,
    the invocation or the sentence is absent."""
    section = _level2_section(skill_text, SKILL_SECTION_HEADING)
    if section is None:
        return False
    flat = _strip_all_whitespace(section)
    rule_at = flat.find(_strip_all_whitespace(SKILL_EMISSION_COMMAND))
    cap_at = flat.find(SKILL_CAP_SENTENCE_START)
    return 0 <= rule_at < cap_at


def _tokens_after_anchor(bullet):
    """Backtick-quoted hyphenated tokens in the text from the `no-step`
    anchor to the end of the bullet; None when the anchor is absent."""
    index = bullet.find(NO_STEP_ANCHOR)
    if index < 0:
        return None
    return set(_HYPHENATED_BACKTICK_TOKEN_RE.findall(bullet[index:]))


# The whole `step` bullet as it stood at the base commit, line breaks kept.
PRE_CHANGE_STEP_BULLET = """\
- `step` — a closed value domain: one of the seven `workflow.yaml` step
  ids (`create-spec`, `design`, `create-plan`, `implement`, `review`,
  `verify`, `retrospect`), or the single sentinel `no-step`. The general
  rule: `step` names the step EXECUTED in that turn, never the step the
  next launch resumes at; at the verify-fail rework boundary the value is
  `verify`, even though the next launch resumes at `implement`. Two rules
  take precedence over the general rule: the single sentinel `no-step`,
  and the rule for `state` `completed`. `no-step` applies whenever no
  `workflow.yaml` step was executed in that turn, or the stop occurs
  outside Step B; this condition governs, and the stop points named below
  are examples, not an exhaustive list: `stop-condition-6` (Step 0's
  git-setup abort), `step-a-abort` (Step A's feature-resolution failure),
  and `step-c-abort` (Step C's abort; every workflow step has already
  completed). A `stop-condition-4` stop takes `no-step` when no step was
  executed in that turn; otherwise the general rule applies. A stop
  raised in Step A.5, including the command-approval refusal-pattern hard
  fail, also takes `no-step`.
  When `state` is `completed` the value is always `retrospect` — the
  final workflow step, which a completed run has always reached. Because
  Step C is not a `workflow.yaml` step, a turn that executes Step C takes
  its value from whichever precedence rule applies rather than from the
  general rule: normal completion is `retrospect` (the `state` `completed`
  rule), while `step-c-abort` is `no-step` (the sentinel rule) — this
  asymmetry is intentional, not an omission.
"""

# A SKILL.md "## バッチ構造化結果" section in its real shape (the sentence
# hard-wrapped inside Japanese text), except that the cap-reached run's step
# is a value other than `verify`.
FORGED_SKILL_WITH_WRONG_CAP_STEP = """\
## 停止時の報告（停止条件 2-4 のみ）

直前の節。ここに「cap 到達走行の実行した step は verify である」と書いても
対象の節の外なので読まれない。

## バッチ構造化結果

`--batch` 実行では、そのターンでランが終端状態に達した場合、最後の
assistant メッセージの全体を構造化結果とする。

cap 到達走行（stop point `verify-rework-cap`）は、Step C の完了処理まで
到達したうえで、通常完了ではなく停止として構造化結果を出す。
cap 到達走行の実行した step は implement である。`detail` には
「Step C まで到達し、worktree 掃除と終了報告は完了した」旨を含める。

$ARGUMENTS
"""

_SKILL_SENTENCE_SHAPE_RE = re.compile(
    r"cap到達走行の実行したstepは[a-z][a-z0-9-]*である"
)


class _LiveDocuments(unittest.TestCase):
    """Reads the live contract and SKILL.md once per class."""

    @classmethod
    def setUpClass(cls):
        cls.contract_text = _read(CONTRACT_PATH)
        cls.skill_text = _read(SKILL_PATH)
        cls.bullet = slice_step_bullet(cls.contract_text)


class TestCapReachedExceptionInContract(_LiveDocuments):
    """AC-1 / AC-2 / AC-3 against the live contract."""

    def test_live_bullet_with_one_sentence_naming_the_stop_point_yields_verify(self):
        # AC-1
        self.assertIsNotNone(
            _stop_point_sentence(self.bullet),
            "exactly one sentence of the `step` bullet must name "
            f"{STOP_POINT}",
        )
        self.assertEqual(extract_cap_value(self.bullet), "verify")

    def test_live_exception_sentence_states_result_emitted_after_step_c_outside_step_b(
        self,
    ):
        # AC-1: the value holds although the run emits after Step C.
        sentence = _stop_point_sentence(self.bullet)
        self.assertIsNotNone(sentence)
        self.assertIn("Step C", sentence)
        self.assertIn("outside Step B", sentence)
        self.assertIn("cap-reached run", sentence)

    def test_live_exception_sentence_precedes_the_no_step_anchor(self):
        # FR4 placement: the stop-point key sits before the anchor.
        normalized = _normalize(self.bullet)
        self.assertLess(
            normalized.index(STOP_POINT), normalized.index(NO_STEP_ANCHOR)
        )

    def test_live_exception_sentence_takes_precedence_over_the_no_step_sentinel_rule(
        self,
    ):
        # AC-2
        self.assertTrue(matches_precedence(self.bullet))

    def test_live_bullet_states_every_other_stop_keeps_the_no_step_condition(self):
        # AC-2
        self.assertIn(
            "Every other stop keeps the `no-step` condition",
            _normalize(self.bullet),
        )

    def test_live_step_c_statement_names_the_three_outcomes(self):
        # AC-3
        self.assertTrue(matches_step_c_outcomes(self.bullet))


class TestCapReachedValueMatchesSkill(_LiveDocuments):
    """AC-4: the SKILL.md sentence and the contract give the same value."""

    def test_live_skill_section_with_the_cap_sentence_yields_verify(self):
        self.assertEqual(extract_skill_cap_value(self.skill_text), "verify")

    def test_live_contract_and_skill_values_are_consistent(self):
        self.assertTrue(values_are_consistent(self.bullet, self.skill_text))


class TestMatchersRejectThePreChangeBullet(unittest.TestCase):
    """AC-5: each matcher rejects the real pre-change `step` bullet."""

    @classmethod
    def setUpClass(cls):
        cls.skill_text = _read(SKILL_PATH)

    def test_pre_change_bullet_cap_value_extractor_returns_nothing(self):
        self.assertIsNone(extract_cap_value(PRE_CHANGE_STEP_BULLET))

    def test_pre_change_bullet_precedence_matcher_rejects(self):
        self.assertFalse(matches_precedence(PRE_CHANGE_STEP_BULLET))

    def test_pre_change_bullet_step_c_outcome_matcher_rejects(self):
        self.assertFalse(matches_step_c_outcomes(PRE_CHANGE_STEP_BULLET))

    def test_pre_change_bullet_consistency_check_rejects_with_live_skill_value(self):
        self.assertEqual(extract_skill_cap_value(self.skill_text), "verify")
        self.assertFalse(values_are_consistent(PRE_CHANGE_STEP_BULLET, self.skill_text))


class TestConsistencyCheckRejectsForgedSkillSection(_LiveDocuments):
    """AC-5: a SKILL.md section stating another value is rejected against the
    live contract."""

    def test_forged_skill_section_yields_the_other_value(self):
        self.assertEqual(
            extract_skill_cap_value(FORGED_SKILL_WITH_WRONG_CAP_STEP), "implement"
        )

    def test_forged_skill_section_consistency_check_rejects_with_live_contract(self):
        self.assertEqual(extract_cap_value(self.bullet), "verify")
        self.assertFalse(
            values_are_consistent(self.bullet, FORGED_SKILL_WITH_WRONG_CAP_STEP)
        )


# A SKILL.md "## バッチ構造化結果" section in the shape emit-batch-result-
# script/task0003 gives it: the emission rule, the occasion list, then the
# cap-reached paragraph, whose step statement is `verify`.
FORGED_SKILL_IN_EMISSION_SHAPE = """\
## 停止時の報告（停止条件 2-4 のみ）

直前の節。

## バッチ構造化結果

`--batch` 実行では、次のターンの最後の assistant メッセージの全体を、
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH`
の標準出力そのもの（構造化結果）とし、それ以外の内容を一切含まない。

- ランが終端状態に達したターン: Step C の完了処理（通常完了）
- ランが終端状態に達しないままターンを終える場合: 停止条件 5 の待機ターン

cap 到達走行（stop point `verify-rework-cap`）は、Step C の完了処理まで
到達したうえで、通常完了ではなく停止として構造化結果を出す。
cap 到達走行の実行した step は verify である。

$ARGUMENTS
"""

# The same section with the cap-reached paragraph before the emission rule.
FORGED_SKILL_CAP_BEFORE_RULE = """\
## バッチ構造化結果

cap 到達走行の実行した step は verify である。

`--batch` 実行では、次のターンの最後の assistant メッセージの全体を、
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH`
の標準出力そのものとする。

$ARGUMENTS
"""


class TestSkillCapSentenceFollowsEmissionRule(_LiveDocuments):
    """emit-batch-result-script/task0003 (AC-1, AC-3): the live SKILL.md
    section states the emission rule first and keeps the cap-reached run's
    step statement (`verify`) after it; the matcher rejects a section that
    lacks the rule (the section as it stood at the base commit, and the
    forged section with the wrong cap step) and a section that puts the cap
    sentence first."""

    def test_live_section_states_the_rule_before_the_cap_sentence(self):
        self.assertTrue(cap_sentence_follows_emission_rule(self.skill_text))
        self.assertEqual(extract_skill_cap_value(self.skill_text), "verify")

    def test_the_value_still_extracts_from_a_section_in_the_emission_shape(self):
        # Non-vacuity of the shape: bullets and the command line do not
        # disturb the extraction of the cap sentence.
        self.assertEqual(
            extract_skill_cap_value(FORGED_SKILL_IN_EMISSION_SHAPE), "verify"
        )
        self.assertTrue(cap_sentence_follows_emission_rule(FORGED_SKILL_IN_EMISSION_SHAPE))

    def test_matcher_rejects_the_section_without_the_rule(self):
        # The base-commit shape (and this module's older forged section) has
        # the cap sentence but never the invocation of the script.
        self.assertEqual(
            extract_skill_cap_value(FORGED_SKILL_WITH_WRONG_CAP_STEP), "implement"
        )
        self.assertFalse(cap_sentence_follows_emission_rule(FORGED_SKILL_WITH_WRONG_CAP_STEP))

    def test_matcher_rejects_the_cap_sentence_before_the_rule(self):
        self.assertEqual(extract_skill_cap_value(FORGED_SKILL_CAP_BEFORE_RULE), "verify")
        self.assertFalse(cap_sentence_follows_emission_rule(FORGED_SKILL_CAP_BEFORE_RULE))

    def test_matcher_rejects_text_without_the_section(self):
        self.assertFalse(cap_sentence_follows_emission_rule("# no such section\n"))


class TestFixturesAreOtherwiseWellFormed(unittest.TestCase):
    """AC-5 non-vacuity: each fixture fails only on the point under test."""

    def test_pre_change_bullet_holds_the_no_step_anchor(self):
        self.assertIn(NO_STEP_ANCHOR, PRE_CHANGE_STEP_BULLET)

    def test_pre_change_bullet_holds_the_precedence_over_the_general_rule_phrase(self):
        self.assertIn(
            "take precedence over the general rule", _normalize(PRE_CHANGE_STEP_BULLET)
        )

    def test_pre_change_bullet_holds_the_step_c_statement_with_its_two_outcomes(self):
        statement = _step_c_statement(PRE_CHANGE_STEP_BULLET)
        self.assertIsNotNone(statement)
        self.assertIn("normal completion is `retrospect`", statement)
        self.assertIn("`step-c-abort` is `no-step`", statement)

    def test_pre_change_bullet_is_sliced_out_of_a_contract_as_the_step_bullet(self):
        contract = (
            "# Doc\n\n## Field values\n\n- `state` — the outcome.\n"
            + PRE_CHANGE_STEP_BULLET
            + "- `reason` — a code.\n\n## Stop reason codes\n"
        )
        self.assertEqual(slice_step_bullet(contract), PRE_CHANGE_STEP_BULLET)

    def test_forged_skill_section_holds_the_section_heading(self):
        self.assertIsNotNone(
            _level2_section(FORGED_SKILL_WITH_WRONG_CAP_STEP, SKILL_SECTION_HEADING)
        )

    def test_forged_skill_section_holds_the_cap_reached_sentence_shape(self):
        section = _level2_section(
            FORGED_SKILL_WITH_WRONG_CAP_STEP, SKILL_SECTION_HEADING
        )
        self.assertRegex(_strip_all_whitespace(section), _SKILL_SENTENCE_SHAPE_RE)

    def test_forged_skill_section_shape_matches_the_live_section(self):
        live_section = _level2_section(_read(SKILL_PATH), SKILL_SECTION_HEADING)
        self.assertIsNotNone(live_section)
        self.assertRegex(_strip_all_whitespace(live_section), _SKILL_SENTENCE_SHAPE_RE)


class TestMatcherBoundaries(unittest.TestCase):
    """The matchers' stated edges, over the real pre-change bullet plus one
    hand-written sentence."""

    ONE_SENTENCE = (
        "A stop bound to the `verify-rework-cap` stop point takes `verify`; "
        "this exception takes precedence over the `no-step` sentinel rule. "
    )

    def _bullet_with(self, *sentences):
        marker = "`no-step` applies whenever"
        head, tail = PRE_CHANGE_STEP_BULLET.split(marker, 1)
        return head + "".join(sentences) + marker + tail

    def test_one_sentence_naming_the_stop_point_yields_its_value_and_precedence(self):
        bullet = self._bullet_with(self.ONE_SENTENCE)
        self.assertEqual(extract_cap_value(bullet), "verify")
        self.assertTrue(matches_precedence(bullet))

    def test_two_sentences_naming_the_stop_point_yield_nothing(self):
        bullet = self._bullet_with(
            self.ONE_SENTENCE, "The `verify-rework-cap` stop is a stop. "
        )
        self.assertIsNone(extract_cap_value(bullet))
        self.assertFalse(matches_precedence(bullet))

    def test_sentence_without_precedence_statement_is_rejected_by_precedence_matcher(
        self,
    ):
        bullet = self._bullet_with(
            "A stop bound to the `verify-rework-cap` stop point takes `verify`. "
        )
        self.assertEqual(extract_cap_value(bullet), "verify")
        self.assertFalse(matches_precedence(bullet))

    def test_precedence_stated_in_another_sentence_is_not_read(self):
        bullet = self._bullet_with(
            "A stop bound to the `verify-rework-cap` stop point takes `verify`. ",
            "This exception takes precedence over the `no-step` sentinel rule. ",
        )
        self.assertFalse(matches_precedence(bullet))

    def test_sentence_assigning_another_value_yields_that_value(self):
        bullet = self._bullet_with(
            "A stop bound to the `verify-rework-cap` stop point takes `no-step`. "
        )
        self.assertEqual(extract_cap_value(bullet), "no-step")
        self.assertFalse(
            values_are_consistent(bullet, _read(SKILL_PATH)),
        )

    def test_step_c_outcome_matcher_ignores_a_cap_outcome_outside_the_statement(self):
        # The cap-reached outcome stated before the Step C statement does not
        # count: the matcher reads only the statement.
        bullet = self._bullet_with(
            "The cap-reached run is `verify` (the cap-reached exception). "
        )
        self.assertFalse(matches_step_c_outcomes(bullet))

    def test_step_c_outcome_matcher_rejects_a_cap_outcome_without_its_deciding_rule(
        self,
    ):
        bullet = PRE_CHANGE_STEP_BULLET.replace(
            "while `step-c-abort`",
            "the cap-reached run is `verify`, while `step-c-abort`",
        )
        self.assertFalse(matches_step_c_outcomes(bullet))

    def test_missing_field_values_section_fails_loudly(self):
        with self.assertRaises(AssertionError):
            slice_step_bullet("# Doc\n\n## Purpose\n\n- `step` — x\n")

    def test_missing_step_bullet_fails_loudly(self):
        with self.assertRaises(AssertionError):
            slice_step_bullet("# Doc\n\n## Field values\n\n- `state` — x\n")

    def test_skill_text_without_the_section_yields_nothing(self):
        self.assertIsNone(extract_skill_cap_value("## 別の節\n\ncap 到達走行の実行した step は verify である\n"))

    def test_skill_sentence_split_across_lines_is_read_with_whitespace_removed(self):
        skill = "## バッチ構造化結果\n\ncap 到達走行の\n実行した step は\nverify である。\n"
        self.assertEqual(extract_skill_cap_value(skill), "verify")


class TestExistingWordingAndPlacementHold(_LiveDocuments):
    """AC-6: the edit keeps every pinned phrase and the placement rule."""

    def test_live_field_values_holds_every_nfr1_phrase(self):
        section = _level2_section(self.contract_text, "Field values")
        normalized = _normalize(section)
        missing = [p for p in NFR1_PHRASES if p not in normalized]
        self.assertEqual(missing, [])

    def test_live_no_step_anchor_stays_on_one_physical_line(self):
        lines = [
            line for line in self.contract_text.splitlines() if NO_STEP_ANCHOR in line
        ]
        self.assertEqual(len(lines), 1)

    def test_live_text_after_the_anchor_holds_only_the_allowed_hyphenated_tokens(self):
        tokens = _tokens_after_anchor(self.bullet)
        self.assertIsNotNone(tokens)
        self.assertEqual(tokens - ALLOWED_TOKENS_AFTER_ANCHOR, set())

    def test_live_bullet_names_the_stop_point_only_before_the_anchor(self):
        index = self.bullet.index(NO_STEP_ANCHOR)
        self.assertNotIn(STOP_POINT, self.bullet[index:])

    def test_stop_point_key_after_the_anchor_is_rejected_by_the_placement_check(self):
        forged = PRE_CHANGE_STEP_BULLET.replace(
            "also takes `no-step`.", "also takes `no-step`; see `verify-rework-cap`."
        )
        tokens = _tokens_after_anchor(forged)
        self.assertEqual(tokens - ALLOWED_TOKENS_AFTER_ANCHOR, {"verify-rework-cap"})

    def test_pre_change_bullet_after_the_anchor_holds_only_the_allowed_tokens(self):
        # Non-vacuity of the placement check: the unedited bullet passes it.
        tokens = _tokens_after_anchor(PRE_CHANGE_STEP_BULLET)
        self.assertEqual(tokens, ALLOWED_TOKENS_AFTER_ANCHOR)

    def test_live_edit_adds_no_top_level_bullet_to_field_values(self):
        section = _level2_section(self.contract_text, "Field values")
        keys = re.findall(r"^- `([a-z_]+)` — ", section, re.MULTILINE)
        # emit-batch-result-script/task0002: the `reason` bullet is gone (the
        # script derives `reason` from `stop_point`), so the edit adds no
        # bullet to the remaining seven.
        self.assertEqual(
            keys,
            [
                "state",
                "step",
                "detail",
                "feature",
                "branch",
                "pr_url",
                "resume_conditions",
            ],
        )


# Matches an absolute path under a home directory, or a Notion URL. Built from
# parts so that this module's own source does not contain a match.
_HOME_PATH_RE = re.compile("/" + "(?:home|Users)" + "/[A-Za-z0-9._-]")
_NOTION_URL_RE = re.compile("notion" + r"\.(?:so|site)")


class TestModuleHygiene(unittest.TestCase):
    """AC-7: standard-library imports only, naming, and no machine-specific
    path or Notion URL in the module, the contract or the task's record."""

    @classmethod
    def setUpClass(cls):
        cls.source = _read(Path(__file__).resolve())
        cls.tree = ast.parse(cls.source)

    def test_module_imports_only_standard_library_modules(self):
        imported = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported - set(sys.stdlib_module_names), set())

    def test_module_imports_no_other_test_module(self):
        imported = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module.split(".")[0])
        self.assertFalse({m for m in imported if m == "tests" or m.startswith("test_")})

    def test_test_classes_and_methods_follow_the_naming_convention(self):
        for node in self.tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            if node.name.startswith("_"):
                continue  # shared setup base, holds no test methods
            self.assertTrue(node.name.startswith("Test"), node.name)
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and not item.name.startswith(
                    "_"
                ) and item.name not in {"setUpClass", "tearDownClass"}:
                    self.assertTrue(item.name.startswith("test_"), item.name)

    def test_paths_are_resolved_from_the_module_file_location(self):
        self.assertTrue(REPO_ROOT.samefile(Path(__file__).resolve().parent.parent))
        for path in (CONTRACT_PATH, SKILL_PATH, RECORD_PATH):
            self.assertTrue(path.is_relative_to(REPO_ROOT), path)

    def test_module_holds_no_home_directory_path_or_notion_url(self):
        self.assertIsNone(_HOME_PATH_RE.search(self.source))
        self.assertIsNone(_NOTION_URL_RE.search(self.source))

    def test_contract_holds_no_home_directory_path_or_notion_url(self):
        text = _read(CONTRACT_PATH)
        self.assertIsNone(_HOME_PATH_RE.search(text))
        self.assertIsNone(_NOTION_URL_RE.search(text))

    def test_task_record_holds_no_home_directory_path_or_notion_url(self):
        self.assertTrue(RECORD_PATH.is_file(), RECORD_PATH)
        text = _read(RECORD_PATH)
        self.assertIsNone(_HOME_PATH_RE.search(text))
        self.assertIsNone(_NOTION_URL_RE.search(text))

    def test_home_path_pattern_matches_a_forged_home_path(self):
        # Non-vacuity of the hygiene pattern.
        self.assertIsNotNone(_HOME_PATH_RE.search("see /" + "home/someone/x"))
        self.assertIsNotNone(_NOTION_URL_RE.search("https://www.notion" + ".so/page"))


if __name__ == "__main__":
    unittest.main()
