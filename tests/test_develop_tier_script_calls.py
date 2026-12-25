"""Tests for task0004 (tier-verify-retrospect-scripts): the tier decision
procedure of `skills/develop/SKILL.md` calls `scripts/tier.py` for the reuse
check, the usability / no-work / tier decision and the persistence, and the
persistence section of `references/phase-state.md` names `tier.py record` as
the writer of `tier.yaml`.

Covers task0004 Acceptance Criteria
(feature-docs/tier-verify-retrospect-scripts/tasks/task0004.md), TS-10:

- AC-1: step 1 runs `tier.py record` without a decision and adopts a returned
  v1 or v2 record with no call and no rewrite; step 6 adopts the tier of
  decide's `decided` result; the procedure no longer states the usability
  rules and no longer names decide-tier.py.
- AC-2: step 4 runs `tier.py decide` on the outputs of steps 2 and 3 and stops
  on `no_work`, keeping its stop-state, sentinel, guidance, stop-point-name and
  no-branch-no-worktree statements; step 5 runs only on `need_final_call`;
  step 6 re-runs decide with the final output.
- AC-3 (TM-1): step 8 runs `tier.py record` with the integration worktree's
  absolute feature directory and the saved decide result, then `commit-docs.sh`;
  the field rules are gone from SKILL.md; on `forbidden-content` the step
  applies the doc-redaction replacements to the decide result file and runs
  record again.
- AC-4: steps 2, 3 and 5 keep their judgement-skill and pre-survey invocation
  text; the heading, the numbered bold labels of steps 1 to 8 and the closing
  statement that no gate or question is added are present.
- AC-5: phase-state.md's tier decision persistence section names
  `scripts/tier.py record` as the writer; its example, field table and
  schema_version 1 compatibility statement are unchanged.

Test Notes followed: SKILL.md hard-wraps Japanese prose without spaces, so
every phrase is matched after removing all whitespace. The module reads
documents only and imports only the standard library. Each matcher is paired
with a negative proof on a forged sample and a non-vacuity guard, as the
neighbouring modules (tests/test_develop_tier_staged_procedure.py) do.

pre-survey-raw-output task0001 (AC-5): the step 3 phrase list no longer pins
the extraction of the JSON object part of the pre-survey output; it pins the
new wording instead (only the known diagnostic lines are removed, the rest is
kept and handed to decide, and an output that cannot be read as a JSON object
is an unusable pre-survey whose definition `scripts/tier.py` owns).
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"

PROCEDURE_HEADING = "### tier 決定"
NEXT_STEP_HEADING_RE = re.compile(r"(?m)^## (?:Step |direct )")

PERSISTENCE_START = "## tier decision persistence"
PERSISTENCE_END = "## tier upgrade completion record"


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _squash(text):
    # Strip ALL whitespace: Japanese prose in SKILL.md is hard-wrapped without
    # a space at the break, so a phrase spanning a wrap only matches once every
    # whitespace character is gone (same convention as
    # tests/test_develop_tier_staged_procedure.py).
    return re.sub(r"\s+", "", text)


def _contains(text, phrase):
    return _squash(phrase) in _squash(text)


def _all_present(text, phrases):
    return all(_contains(text, phrase) for phrase in phrases)


def _any_present(text, phrases):
    return any(_contains(text, phrase) for phrase in phrases)


def _locate_procedure(text):
    """The procedure text: the heading's own line up to the next Step heading.
    Raises (never returns an empty string) when the heading is missing, when
    no Step heading follows it, or when the located body is empty."""
    heading = re.search(r"(?m)^" + re.escape(PROCEDURE_HEADING) + r"$", text)
    if heading is None:
        raise AssertionError(f"heading not found as its own line: {PROCEDURE_HEADING!r}")
    following = NEXT_STEP_HEADING_RE.search(text, heading.end())
    if following is None:
        raise AssertionError("no Step heading follows the procedure heading")
    section = text[heading.start() : following.start()]
    if not section[len(PROCEDURE_HEADING) :].strip():
        raise AssertionError("located procedure is empty")
    return section


def _step_item(text, number):
    """The list item of step `number`: from the line that starts with
    "<number>. **" up to (not including) the first later non-blank line that
    starts at column 0. Raises unless the item exists exactly once."""
    pattern = re.compile(r"(?m)^%d\. \*\*" % number)
    matches = pattern.findall(text)
    if len(matches) != 1:
        raise AssertionError(f"expected step {number} exactly once, found {len(matches)}")
    start = pattern.search(text).start()
    lines = text[start:].splitlines(keepends=True)
    consumed = len(lines[0])
    for line in lines[1:]:
        if line.strip() and not line[0].isspace():
            break
        consumed += len(line)
    return text[start : start + consumed]


def _after_step_items(text):
    """Everything after the step 8 item (the closing paragraphs)."""
    item = _step_item(text, 8)
    return text[text.index(item) + len(item) :]


SKILL_TEXT = _read(SKILL_PATH)
PHASE_STATE_TEXT = _read(PHASE_STATE_PATH)
PROCEDURE = _locate_procedure(SKILL_TEXT)
PERSISTENCE_SECTION = PHASE_STATE_TEXT[
    PHASE_STATE_TEXT.index(PERSISTENCE_START) : PHASE_STATE_TEXT.index(PERSISTENCE_END)
]


# ---------------------------------------------------------------------------
# Locator and slicer: non-vacuity and failure modes.
# ---------------------------------------------------------------------------


class TestLocators(unittest.TestCase):
    def test_procedure_is_located_and_nonempty(self):
        self.assertTrue(PROCEDURE.startswith(PROCEDURE_HEADING))
        self.assertGreater(len(_squash(PROCEDURE)), 1500)

    def test_procedure_stops_before_the_next_step_heading(self):
        self.assertNotIn("## Step A.5", PROCEDURE)
        self.assertIn("## Step A.5", SKILL_TEXT)

    def test_every_step_item_is_located_and_nonempty(self):
        for number in range(1, 9):
            with self.subTest(step=number):
                self.assertGreater(len(_squash(_step_item(PROCEDURE, number))), 60)

    def test_locator_raises_on_missing_heading(self):
        with self.assertRaises(AssertionError):
            _locate_procedure("## Step A.5\n本文\n")

    def test_locator_raises_on_empty_procedure(self):
        with self.assertRaises(AssertionError):
            _locate_procedure(PROCEDURE_HEADING + "\n## Step A.5\n本文\n")

    def test_locator_raises_when_no_step_heading_follows(self):
        with self.assertRaises(AssertionError):
            _locate_procedure(PROCEDURE_HEADING + "\n\n本文\n")

    def test_step_slicer_raises_on_missing_step(self):
        forged = PROCEDURE.replace("6. **可用性の解決と評価器への委譲**", "6 可用性")
        with self.assertRaises(AssertionError):
            _step_item(forged, 6)

    def test_step_slicer_raises_on_duplicate_step(self):
        with self.assertRaises(AssertionError):
            _step_item(PROCEDURE + "\n" + _step_item(PROCEDURE, 4), 4)

    def test_step_slicer_stops_at_the_next_column_0_line(self):
        item = _step_item("1. **a**: x\n   - y\n\n   - z\n2. **b**: w\n", 1)
        self.assertEqual(item, "1. **a**: x\n   - y\n\n   - z\n")


# ---------------------------------------------------------------------------
# Presence checks: each check is a region plus the phrases that region must
# carry. The negative proof removes each phrase in turn from the real region
# and requires the check to fail.
# ---------------------------------------------------------------------------

STEP1_PHRASES = (
    '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" record --feature-dir {feature_dir}`',
    "`--decision` を付けずに実行する",
    "記録の schema_version が 1 でも 2 でも",
    "判定をやり直さず",
    "その `record` と `tier` をそのまま採用する",
    "判定の呼び出しは一切行わず、ファイルも書き直さない",
    "`record` が null なら次へ進む",
)

STEP4_PHRASES = (
    '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" decide',
    "--description-status",
    "--pre-survey-status",
    "`outcome` が `no_work` のときは",
    "判定を先へ進めず、5. の判定呼び出しもいかなる workflow step も実行せずにここで走行を終える",
    "結果は停止状態を持ち",
    "センチネル値を持ち",
    "`references/batch-terminal-line.md`",
    "再開ガイダンスは空にせず",
    "「再開は不要」である旨を明文で述べる",
    "Codex 事前調査の根拠は同ガイダンスに含める",
    "`no-work-required`（ハイフン区切り）",
    "no-work 停止はブランチも worktree も作らずに走行を終える",
)

STEP5_PHRASES = (
    "4. の decide が `need_final_call` を返した場合に限り",
    "`need_final_call` 以外（`decided`）が返ったときは、この呼び出し自体を行わない",
    "~/.claude/skills/jev",
    "--json-input",
    "--json-output",
    "入力はタスク記述",
    "2. が返した JSON 結果全体（`confidence` を含む）",
    "3. が返した Codex の JSON",
    "2. と同じ `question_set` のバケット記述",
)

STEP6_PHRASES = (
    "`--final-status {5. の終了ステータス}`",
    "`--final-output {5. の出力ファイル}`",
    "decide をもう一度実行し",
    "返った `decided` の結果の `tier` を採用する",
    "5. を行わなかったときは、4. が返した `decided` の結果の `tier` を採用する",
    "`scripts/tier.py` と `tier-rules.yaml` が持ち、ここでは書き写さない",
)

STEP2_PHRASES = (
    "`~/.claude/skills/jev` の判定スキルを `--json-input` / `--json-output`",
    "タスク記述のみを入力として 1 回呼ぶ",
    "`tier-rules.yaml` の `question_set` を参照する",
    "`decision_basis` 値であり、ここで新しい識別子を作らない",
    "この呼び出しの終了ステータスと出力ファイルは 4. の decide に渡すために控える",
)

STEP3_PHRASES = (
    "読み取り専用の事前調査を 1 回行う",
    "ハーネスは agy → codex → agy の sonnet → Claude の sonnet の順に試し",
    "`invocation.routes` に従う",
    "Codex consultation procedure の step 1（Availability probe）と step 2（Wrapper invocation）に従う",
    'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py"',
    "`--output-schema` に同じプラグインの `references/pre-survey-output-schema.json` を渡す",
    "呼び出しが非ゼロで終わったら次のエントリへ進む",
    "すべてのエントリが使えないか非ゼロで終わったら、事前調査は使用不可として扱う",
    "`run_in_background: true` で起動する",
    "完了通知が来るまでターンを終えて待ち",
    "ラッパーは返答の後ろに診断出力（複数行になることがある）を連結し",
    "ハーネスが末尾に `[exited with code N]` の行を付ける",
    "出力ファイルから除くのは、この診断出力のまとまり全体（複数行なら全行）と、`[exited with code N]` の行だけにする",
    "それ以外の行は、コード枠や返答の前後の文も含め、削らず書き換えずにそのまま残す",
    "コミットしない一時ファイルに保存する",
    "この保存したファイルを `--pre-survey-output` として渡す",
    "診断行を除いた後の出力が JSON オブジェクトとして読めないとき",
    "その事前調査は使用不可として扱う",
    "この判定の定義は `scripts/tier.py` が持ち、ここでは書き写さない",
    "2. の判定呼び出しが使用可能かどうかにかかわらず必ず実行する",
    "`codex_output_schema` を参照する",
)

STEP8_PHRASES = (
    "決定した直後、他の何よりも先に",
    "`$PROJECT_ROOT/.claude/worktrees/em-workflow/{feature}/integration/feature-docs/{feature}/phase-state/tier.yaml`",
    '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" record --feature-dir {feature_dir} --decision {その一時ファイル}`',
    "`$PROJECT_ROOT/.claude/worktrees/em-workflow/{feature}/integration/feature-docs/{feature}`",
    "decide の標準出力",
    "integration worktree の外に置き、コミットしない",
    "同じ worktree の絶対パスを対象にした既存の `commit-docs.sh` でコミットする",
)

FORBIDDEN_CONTENT_PHRASES = (
    "`tier.py record` が `forbidden-content` で失敗したとき",
    "`references/doc-redaction.md` の置換を一時ファイルに適用し",
    "同じ引数でもう一度 `tier.py record` を実行する",
)

CLOSING_PHRASES = (
    "`references/phases/create-spec-phase.md` の Tier transcription 節が持つ写像表を唯一の定義元とし、ここでは繰り返さない",
    "この決定経路にも no-work 停止にも、新しい `gate_id` もユーザーへの質問も一切導入しない",
)

INTRO_PHRASES = (
    "feature 名が fail-closed 識別子ゲートを通過した直後、`workflow.yaml` が構築される前に",
    "「ブートストラップ状態の判定」の「存在しない」分岐（create-spec への再突入直前）の両方からここに合流する",
    "サービスの有無で分岐する条件はどこにもない",
)

# (label, region extractor, required phrases)
PRESENCE_CHECKS = (
    ("step1_record_without_decision", lambda t: _step_item(t, 1), STEP1_PHRASES),
    ("step2_judgement_invocation", lambda t: _step_item(t, 2), STEP2_PHRASES),
    ("step3_pre_survey_invocation", lambda t: _step_item(t, 3), STEP3_PHRASES),
    ("step4_decide_and_no_work_stop", lambda t: _step_item(t, 4), STEP4_PHRASES),
    ("step5_final_call_on_need_final_call", lambda t: _step_item(t, 5), STEP5_PHRASES),
    ("step6_decide_rerun_and_adoption", lambda t: _step_item(t, 6), STEP6_PHRASES),
    ("step8_record_and_commit", lambda t: _step_item(t, 8), STEP8_PHRASES),
    ("step8_forbidden_content_reaction", lambda t: _step_item(t, 8), FORBIDDEN_CONTENT_PHRASES),
    ("closing_paragraphs", _after_step_items, CLOSING_PHRASES),
    ("introduction", lambda t: t, INTRO_PHRASES),
)


class TestPresenceChecks(unittest.TestCase):
    def test_every_region_carries_its_phrases(self):
        for label, region_of, phrases in PRESENCE_CHECKS:
            region = region_of(PROCEDURE)
            for phrase in phrases:
                with self.subTest(check=label, phrase=phrase[:60]):
                    self.assertTrue(
                        _contains(region, phrase),
                        f"{label}: phrase missing from its region: {phrase!r}",
                    )

    def test_phrase_lists_are_nonempty(self):
        for label, _region_of, phrases in PRESENCE_CHECKS:
            with self.subTest(check=label):
                self.assertGreaterEqual(len(phrases), 2)


class TestPresenceChecksCanFail(unittest.TestCase):
    """Negative proof: removing any one required phrase from the real region
    makes its check fail, so no check passes vacuously."""

    def test_removing_any_phrase_fails_the_check(self):
        for label, region_of, phrases in PRESENCE_CHECKS:
            squashed = _squash(region_of(PROCEDURE))
            for phrase in phrases:
                with self.subTest(check=label, phrase=phrase[:60]):
                    forged = squashed.replace(_squash(phrase), "")
                    self.assertNotEqual(forged, squashed)
                    self.assertFalse(_all_present(forged, phrases))

    def test_a_blank_region_fails_every_check(self):
        for label, _region_of, phrases in PRESENCE_CHECKS:
            with self.subTest(check=label):
                self.assertFalse(_all_present("何も書いていない", phrases))

    def test_the_pre_change_procedure_fails_the_script_call_checks(self):
        # Frozen base text of steps 1 and 4 (before the script calls).
        pre_change_step1 = (
            "1. **永続化済み判定の再利用**: worktree の\n"
            "   `feature-docs/{feature}/phase-state/tier.yaml` が既に存在するなら\n"
            "   （記録の schema_version が 1 でも 2 でも）判定をやり直さず、その内容を\n"
            "   そのまま採用する — 呼び出しは一切行わず、ファイルも書き直さない\n"
        )
        pre_change_step4 = (
            "4. **no-work 停止**: 3. の Codex 事前調査が使用可能で、かつ「作業が残って\n"
            "   いない」旨を報告した場合、判定を先へ進めず、5. の判定呼び出しも\n"
            "   いかなる workflow step も実行せずにここで走行を終える。\n"
        )
        self.assertFalse(_all_present(pre_change_step1, STEP1_PHRASES))
        self.assertFalse(_all_present(pre_change_step4, STEP4_PHRASES))


# ---------------------------------------------------------------------------
# AC-1 / AC-3: absence checks. Each detector returns the offending phrases.
# ---------------------------------------------------------------------------

DECIDE_TIER_NAME = "decide-tier"

USABILITY_RULE_PHRASES = (
    "終了ステータスが非 0 の場合",
    "JSON オブジェクトとして解釈できない",
    "必須フィールドが欠けている",
    "いずれかが使用不可のときは",
    "何も引かない tier",
    "`codex_available`",
    "`jev_available`",
    "`final_score`",
)

STEP8_FIELD_RULE_PHRASES = (
    "`schema_version` は常に `2`",
    "使用可能だった判定呼び出しの分だけ",
    "使用可能だったときのみ書く",
    "`threshold_rows:` から始まらないときのみ書く",
    "`pre_survey_estimate`",
    "`fallback_reason`",
    "`decided_at`",
    "`bases`",
    "`schema_version`",
)


def _found_phrases(text, phrases):
    return [phrase for phrase in phrases if _contains(text, phrase)]


def _names_decide_tier(text):
    return DECIDE_TIER_NAME in text


class TestAbsentText(unittest.TestCase):
    def test_procedure_no_longer_names_decide_tier_py(self):
        self.assertFalse(_names_decide_tier(PROCEDURE))

    def test_procedure_no_longer_states_the_usability_rules(self):
        self.assertEqual(_found_phrases(PROCEDURE, USABILITY_RULE_PHRASES), [])

    def test_step8_no_longer_carries_the_field_rules(self):
        self.assertEqual(_found_phrases(_step_item(PROCEDURE, 8), STEP8_FIELD_RULE_PHRASES), [])


class TestAbsenceDetectorsCanFire(unittest.TestCase):
    def test_decide_tier_name_is_detected_on_a_forged_copy(self):
        forged = PROCEDURE + "\n（IMPLEMENTATION.md `scripts/decide-tier.py` 参照）\n"
        self.assertTrue(_names_decide_tier(forged))

    def test_each_usability_rule_phrase_is_detected_on_a_forged_copy(self):
        for phrase in USABILITY_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = PROCEDURE + "\n" + phrase + "\n"
                self.assertIn(phrase, _found_phrases(forged, USABILITY_RULE_PHRASES))

    def test_each_field_rule_phrase_is_detected_on_a_forged_step8(self):
        for phrase in STEP8_FIELD_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _step_item(PROCEDURE, 8) + "   - " + phrase + "\n"
                self.assertIn(phrase, _found_phrases(forged, STEP8_FIELD_RULE_PHRASES))

    def test_non_vacuity_the_detectors_see_the_pre_change_text(self):
        # The base text of old step 6 and old step 8 carried these phrases.
        pre_change_step6 = (
            "6. **可用性の解決と評価器への委譲**: 判定スキルの呼び出しは、終了ステータスが非 0 の場合、\n"
            "   何も引かない tier（`full`）を採用する。評価器（IMPLEMENTATION.md Shared\n"
            "   Components `scripts/decide-tier.py` 参照）には `final_score`、\n"
            "   `codex_available`、`jev_available` を渡す。\n"
        )
        pre_change_step8 = (
            "8. **永続化**: 次の規則で記録する:\n"
            "   - `schema_version` は常に `2`。\n"
            "   - `fallback_reason` は、`threshold_rows:` から始まらないときのみ書く。\n"
        )
        self.assertTrue(_names_decide_tier(pre_change_step6))
        self.assertNotEqual(_found_phrases(pre_change_step6, USABILITY_RULE_PHRASES), [])
        self.assertNotEqual(_found_phrases(pre_change_step8, STEP8_FIELD_RULE_PHRASES), [])


# ---------------------------------------------------------------------------
# Ordering: the script calls and steps appear in the stated order.
# ---------------------------------------------------------------------------

STEP_LABELS = (
    "1. **永続化済み判定の再利用**",
    "2. **1 回目の判定呼び出し（decision-basis `description_only`）**",
    "3. **Codex 事前調査**",
    "4. **no-work 停止**",
    "5. **2 回目（最終）の判定呼び出し（decision-basis `description_plus_code`）**",
    "6. **可用性の解決と評価器への委譲**",
    "7. **統合 branch/worktree の確保**",
    "8. **永続化**",
)


def _offsets(text, markers):
    squashed = _squash(text)
    offsets = []
    for marker in markers:
        idx = squashed.find(_squash(marker))
        if idx == -1:
            return None
        offsets.append(idx)
    return offsets


def _in_order(text, markers):
    offsets = _offsets(text, markers)
    return offsets is not None and offsets == sorted(set(offsets))


def _record_call_precedes_commit(step8):
    return _in_order(step8, ('scripts/tier.py" record', "同じ worktree の絶対パスを対象にした既存の"))


def _forbidden_reaction_between_record_and_commit(step8):
    return _in_order(
        step8,
        (
            '--feature-dir {feature_dir} --decision',
            "`tier.py record` が `forbidden-content` で失敗したとき",
            "同じ worktree の絶対パスを対象にした既存の",
        ),
    )


def _calls_in_procedure_order(text):
    """record (step 1) < decide (step 4) < decide again (step 6) < record
    (step 8), by the position of each step's script call."""
    markers = (
        '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" record --feature-dir {feature_dir}`',
        '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" decide',
        "decide をもう一度実行し",
        '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" record --feature-dir {feature_dir} --decision',
    )
    return _in_order(text, markers)


class TestOrdering(unittest.TestCase):
    def test_numbered_bold_labels_of_steps_1_to_8_are_present_in_order(self):
        self.assertTrue(_in_order(PROCEDURE, STEP_LABELS))

    def test_each_label_appears_exactly_once(self):
        squashed = _squash(PROCEDURE)
        for label in STEP_LABELS:
            with self.subTest(label=label):
                self.assertEqual(squashed.count(_squash(label)), 1)

    def test_script_calls_follow_the_procedure_order(self):
        self.assertTrue(_calls_in_procedure_order(PROCEDURE))

    def test_step8_runs_record_before_the_commit(self):
        self.assertTrue(_record_call_precedes_commit(_step_item(PROCEDURE, 8)))

    def test_step8_forbidden_content_reaction_sits_between_record_and_commit(self):
        self.assertTrue(_forbidden_reaction_between_record_and_commit(_step_item(PROCEDURE, 8)))

    def test_step4_runs_before_the_final_call_step(self):
        self.assertTrue(
            _in_order(PROCEDURE, (STEP_LABELS[3], STEP_LABELS[4], STEP_LABELS[5]))
        )


class TestOrderingCanFail(unittest.TestCase):
    def test_a_missing_label_fails(self):
        for label in STEP_LABELS:
            with self.subTest(label=label):
                forged = _squash(PROCEDURE).replace(_squash(label), "")
                self.assertFalse(_in_order(forged, STEP_LABELS))

    def test_swapped_labels_fail(self):
        a, b = _squash(STEP_LABELS[3]), _squash(STEP_LABELS[5])
        forged = _squash(PROCEDURE).replace(a, "@@A@@").replace(b, a).replace("@@A@@", b)
        self.assertFalse(_in_order(forged, STEP_LABELS))

    def test_commit_before_record_fails(self):
        step8 = _step_item(PROCEDURE, 8)
        commit_at = step8.index("   - 同じ worktree の絶対パスを対象にした既存の")
        end = step8.index("   `tier_decision.confidence`")
        record_at = step8.index("   - `python3")
        forged = step8[:record_at] + step8[commit_at:end] + step8[record_at:commit_at] + step8[end:]
        self.assertNotEqual(forged, step8)
        self.assertFalse(_record_call_precedes_commit(forged))
        self.assertFalse(_forbidden_reaction_between_record_and_commit(forged))

    def test_a_procedure_without_the_calls_fails(self):
        self.assertFalse(_calls_in_procedure_order("何も書いていない"))
        self.assertFalse(_record_call_precedes_commit("何も書いていない"))

    def test_decide_call_after_the_second_decide_fails(self):
        first = '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tier.py" decide'
        second = "decide をもう一度実行し"
        squashed = _squash(PROCEDURE)
        forged = squashed.replace(_squash(first), "@@F@@").replace(_squash(second), _squash(first))
        forged = forged.replace("@@F@@", _squash(second))
        self.assertFalse(_calls_in_procedure_order(forged))


# ---------------------------------------------------------------------------
# The procedure leaves untouched what the other documents own: it carries
# neither a decimal literal, a gate identifier value nor a user question.
# ---------------------------------------------------------------------------


def _carries_forbidden_decision_text(text):
    found = []
    if re.search(r"\d+\.\d+", text):
        found.append("decimal_literal")
    if re.search(r"gate_id:\s*\S", text):
        found.append("gate_id_value")
    if "AskUserQuestion" in text:
        found.append("AskUserQuestion")
    if "no_work_required" in text:
        found.append("reason_code_literal")
    return found


class TestForbiddenText(unittest.TestCase):
    def test_procedure_is_clean(self):
        self.assertEqual(_carries_forbidden_decision_text(PROCEDURE), [])

    def test_each_forbidden_form_is_detected_on_a_forged_copy(self):
        for token, expected in (
            ("0.85", "decimal_literal"),
            ("gate_id: tier.no-work", "gate_id_value"),
            ("AskUserQuestion で確認する。", "AskUserQuestion"),
            ("no_work_required", "reason_code_literal"),
        ):
            with self.subTest(token=token):
                self.assertIn(expected, _carries_forbidden_decision_text(PROCEDURE + "\n" + token))


# ---------------------------------------------------------------------------
# AC-5: phase-state.md's tier decision persistence section.
# ---------------------------------------------------------------------------

PERSISTENCE_WRITER_PHRASES = (
    "`scripts/tier.py record` is the writer",
    "it writes the record from the result of `scripts/tier.py decide`",
    "Written by `scripts/tier.py record` immediately after the decision",
)

PERSISTENCE_UNCHANGED_PHRASES = (
    "schema_version: 2",
    "pre_survey_estimate: {...}",
    'fallback_reason: "fallback_matrix:jev_unusable: ..."',
    "| `schema_version` | Format version. Currently `2`.",
    "| `bases` | Always present, may be empty.",
    "| `pre_survey_estimate` | Present only when the Codex pre-survey was usable",
    "| `decided_at` | When the tier itself was decided. |",
    "| `fallback_reason` | Present only when the decision was not made by a threshold row",
    "committed via `commit-docs.sh` (no script change needed",
    "A resume that finds this file present reads it and reuses the recorded decision "
    "rather than re-running the tier-decision procedure.",
    "**schema_version 1 compatibility**",
    "Such a record remains valid on resume: it is reused as-is, without re-decision "
    "and without rewriting.",
)


class TestPhaseStatePersistenceSection(unittest.TestCase):
    def test_section_is_located_and_nonempty(self):
        self.assertGreater(len(_squash(PERSISTENCE_SECTION)), 1500)

    def test_names_tier_py_record_as_the_writer(self):
        self.assertTrue(_all_present(PERSISTENCE_SECTION, PERSISTENCE_WRITER_PHRASES))

    def test_example_field_table_and_v1_compatibility_text_are_unchanged(self):
        for phrase in PERSISTENCE_UNCHANGED_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                self.assertTrue(_contains(PERSISTENCE_SECTION, phrase))

    def test_negative_proof_removing_a_writer_phrase_fails(self):
        squashed = _squash(PERSISTENCE_SECTION)
        for phrase in PERSISTENCE_WRITER_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                forged = squashed.replace(_squash(phrase), "")
                self.assertNotEqual(forged, squashed)
                self.assertFalse(_all_present(forged, PERSISTENCE_WRITER_PHRASES))

    def test_negative_proof_removing_an_unchanged_phrase_fails(self):
        squashed = _squash(PERSISTENCE_SECTION)
        for phrase in PERSISTENCE_UNCHANGED_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                forged = squashed.replace(_squash(phrase), "")
                self.assertNotEqual(forged, squashed)
                self.assertFalse(_all_present(forged, PERSISTENCE_UNCHANGED_PHRASES))

    def test_pre_change_opening_paragraph_does_not_name_the_writer(self):
        pre_change = (
            "`feature-docs/{feature}/phase-state/tier.yaml` holds the tier decision\n"
            "`skills/develop/SKILL.md` Step A's tier-decision procedure makes, following\n"
            "the same not-owned-by-one-phase exemption this document already grants\n"
            "`backfill.yaml` above (see \"## File layout\"). One file per feature.\n"
            "Written immediately after the decision, before anything else, and committed\n"
            "via `commit-docs.sh`.\n"
        )
        self.assertFalse(_any_present(pre_change, PERSISTENCE_WRITER_PHRASES))


# ---------------------------------------------------------------------------
# This module's own hygiene.
# ---------------------------------------------------------------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_own_imports_are_all_stdlib(self):
        with open(__file__, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=__file__)

        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

        self.assertTrue(imported, "expected at least one import in this module")
        non_stdlib = imported - set(sys.stdlib_module_names)
        self.assertEqual(non_stdlib, set(), f"non-stdlib imports found: {non_stdlib}")


if __name__ == "__main__":
    unittest.main()
