"""Procedure-level regression test for step 3 (Codex pre-survey) of the tier
decision in `em-workflow/skills/develop/SKILL.md`.

Covers pre-survey-raw-output task0001 Acceptance Criteria
(feature-docs/pre-survey-raw-output/tasks/task0001.md), TS-5 and TS-7:

- AC-1: step 3 no longer tells the orchestrator to extract the JSON object part
  of the output file ("JSON オブジェクトの部分だけ", "この JSON だけを保存した
  ファイルを渡す"). The same predicate fails on the frozen base-commit step 3
  and on the real step 3 with the old extraction sentence put back.
- AC-2: step 3 removes only the known diagnostic lines (the wrapper's banner and
  the harness's trailing `[exited with code N]` line), keeps every other line
  unchanged, and hands the saved, uncommitted result to decide as
  `--pre-survey-output` together with the answering entry's exit status.
  Removing any one required phrase makes the predicate fail.
- AC-3: step 3 states that an output that cannot be read as a JSON object (a
  code-fenced one included) makes the pre-survey unusable, and that the
  definition of that judgement belongs to `scripts/tier.py`. The usability-rule
  phrases that other checks keep out of the tier decision stay out of step 3.

Test Notes followed: SKILL.md hard-wraps Japanese prose without a space at the
break, so every phrase is matched after removing all whitespace. The step 3
slicer raises instead of returning an empty string. The module reads documents
only and imports only the standard library.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "develop" / "SKILL.md"

STEP3_START_MARKER = "3. **Codex 事前調査**"
STEP3_END_MARKER = "4. **no-work 停止**"


def _squash(text):
    # Strip ALL whitespace: SKILL.md hard-wraps Japanese prose without a space
    # at the break, so a phrase spanning a wrap only matches once every
    # whitespace character is gone.
    return re.sub(r"\s+", "", text)


def _contains(text, phrase):
    return _squash(phrase) in _squash(text)


def _step3_region(text):
    """The step 3 region: the text between the "3. **Codex 事前調査**" and
    "4. **no-work 停止**" markers. Raises (never returns an empty string) when
    a marker is missing or occurs more than once, when the markers are out of
    order, or when the region between them is empty."""
    for marker in (STEP3_START_MARKER, STEP3_END_MARKER):
        count = text.count(marker)
        if count != 1:
            raise AssertionError(f"expected marker exactly once, found {count}x: {marker!r}")
    start = text.index(STEP3_START_MARKER)
    end = text.index(STEP3_END_MARKER)
    if end < start:
        raise AssertionError(
            f"step 3 markers are out of order: {STEP3_END_MARKER!r} precedes {STEP3_START_MARKER!r}"
        )
    region = text[start + len(STEP3_START_MARKER) : end]
    if not region.strip():
        raise AssertionError("step 3 region is empty")
    return region


# ---------------------------------------------------------------------------
# The three predicates. Each takes the text of a step 3 region.
# ---------------------------------------------------------------------------

# The two phrases the old extraction instruction was recognised by.
EXTRACTION_PHRASES = (
    "JSON オブジェクトの部分だけ",
    "この JSON だけを保存したファイルを渡す",
)

# Items 1 to 3 of the task design: only the known diagnostic lines are removed,
# every other line is kept as it is, and the saved result goes to decide.
RAW_HANDOFF_PHRASES = (
    "ラッパーは返答の後ろに診断出力（複数行になることがある）を連結し",
    "ハーネスが末尾に `[exited with code N]` の行を付ける",
    "出力ファイルから除くのは、この診断出力のまとまり全体（複数行なら全行）と、`[exited with code N]` の行だけにする",
    "それ以外の行は、コード枠や返答の前後の文も含め、削らず書き換えずにそのまま残す",
    "コミットしない一時ファイルに保存する",
    "答えたエントリの終了ステータスと、この保存したファイルを `--pre-survey-output` として渡す",
)

# Item 4 of the task design: an output that cannot be read as a JSON object is
# an unusable pre-survey, and the definition of that judgement stays in tier.py.
UNUSABLE_PHRASES = (
    "診断行を除いた後の出力が JSON オブジェクトとして読めないとき",
    "コード枠で囲まれた出力を含む",
    "その事前調査は使用不可として扱う",
    "この判定の定義は `scripts/tier.py` が持ち、ここでは書き写さない",
)

# Step 3 rules that this feature leaves as they were (FR3) and that no other
# module pins.
KEPT_RULE_PHRASES = (
    "どのエントリも答えなかったときは、最後に試したエントリのものを渡す",
    "どのエントリも使えなかったときは、終了ステータス 1 だけを渡し、出力ファイルは付けない",
)

# The usability rules belong to scripts/tier.py; step 3 must not copy them
# (the same phrases tests/test_develop_tier_script_calls.py keeps out of the
# whole tier decision).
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


def _extraction_absent(region):
    return not any(_contains(region, phrase) for phrase in EXTRACTION_PHRASES)


def _raw_handoff_present(region):
    return all(_contains(region, phrase) for phrase in RAW_HANDOFF_PHRASES)


def _unusable_statement_present(region):
    return all(_contains(region, phrase) for phrase in UNUSABLE_PHRASES)


def _kept_rules_present(region):
    return all(_contains(region, phrase) for phrase in KEPT_RULE_PHRASES)


SKILL_TEXT = SKILL_PATH.read_text(encoding="utf-8")
REAL_REGION = _step3_region(SKILL_TEXT)


# Step 3 as it stood at the implement base commit, followed by the head of
# step 4 so the slicer sees both markers. Deliberately held as a literal and
# NOT read from the edited document, so the negative twin keeps representing the
# extraction wording after the fix.
BASE_COMMIT_STEP3_TEXT = """\
3. **Codex 事前調査**: 読み取り専用の事前調査を 1 回行う（「Codex 事前調査」は
   この調査の名前）。ハーネスは agy → codex の順に試し、各エントリの
   モデルと effort は `tier-rules.yaml` の `codex_output_schema` の
   `invocation.routes` に従う。各エントリの使用可否の判定と呼び出し形は、
   `references/question-resolution.md` の Codex consultation procedure の step 1（Availability probe）と step 2（Wrapper invocation）に従う。
   agy のエントリは `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py"`
   で呼ぶ。どのエントリでも `--output-schema` に同じプラグインの
   `references/pre-survey-output-schema.json` を渡す。
   呼び出しが非ゼロで終わったら次のエントリへ進む。
   すべてのエントリが使えないか非ゼロで終わったら、事前調査は使用不可として扱う。
   各 Bash 呼び出しは
   `run_in_background: true` で起動する。
   完了通知が来るまでターンを終えて待ち、通知の前に出力ファイルを読んだり
   待機ループを回したりしない。exit code は通知から取り、出力は通知が示す
   出力ファイルのパスを控える。ラッパーは JSON の後ろに診断バナーを連結し、
   ハーネスが末尾に `[exited with code N]` の行を付けるので、出力ファイルから
   JSON オブジェクトの部分だけを別の一時ファイル（`/tmp/` 配下。コミット
   しない）に保存し、バナーと `[exited with code N]` の行は含めない。JSON の
   中身は加工しない。4. の decide には、答えたエントリの終了ステータスと、
   この JSON だけを保存したファイルを渡す。どのエントリも答えなかった
   ときは、最後に試したエントリのものを渡す。どのエントリも使えなかった
   ときは、終了ステータス 1 だけを渡し、出力ファイルは付けない。2. の判定呼び出しが
   使用可能かどうかにかかわらず必ず実行する — 使用不可であっても次の
   no-work 停止に到達できるようにするため。求める事実の定義は
   `tier-rules.yaml` の `codex_output_schema` を参照する（ここでは書き
   写さない）。
   事前調査が返す JSON をファイルに保存する場合、その保存した出力の
   置き場所は `references/question-resolution.md` の Codex consultation
   procedure、step 2（Wrapper invocation）に従う。
4. **no-work 停止**: 2. と 3. の結果を渡して decide を実行する:
"""

# The sentence of the base-commit step 3 that told the orchestrator to extract
# the JSON object part; the negative twin puts it back into the real region.
OLD_EXTRACTION_SENTENCE = """\
   JSON オブジェクトの部分だけを別の一時ファイル（`/tmp/` 配下。コミット
   しない）に保存し、バナーと `[exited with code N]` の行は含めない。JSON の
   中身は加工しない。4. の decide には、答えたエントリの終了ステータスと、
   この JSON だけを保存したファイルを渡す。
"""


# ---------------------------------------------------------------------------
# AC-1 / AC-2 / AC-3 on the real step 3.
# ---------------------------------------------------------------------------


class TestStep3RawOutputHandoff(unittest.TestCase):
    def test_ac1_step3_has_no_extraction_instruction(self):
        for phrase in EXTRACTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertFalse(_contains(REAL_REGION, phrase))
        self.assertTrue(_extraction_absent(REAL_REGION))

    def test_ac2_step3_removes_only_the_diagnostic_lines_and_hands_the_rest_over(self):
        for phrase in RAW_HANDOFF_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                self.assertTrue(_contains(REAL_REGION, phrase))
        self.assertTrue(_raw_handoff_present(REAL_REGION))

    def test_ac3_step3_states_an_unreadable_output_is_an_unusable_pre_survey(self):
        for phrase in UNUSABLE_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                self.assertTrue(_contains(REAL_REGION, phrase))
        self.assertTrue(_unusable_statement_present(REAL_REGION))

    def test_ac3_step3_does_not_copy_the_usability_rules(self):
        for phrase in USABILITY_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertFalse(_contains(REAL_REGION, phrase))

    def test_ac4_step3_keeps_the_last_tried_entry_and_status_1_rules(self):
        for phrase in KEPT_RULE_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                self.assertTrue(_contains(REAL_REGION, phrase))
        self.assertTrue(_kept_rules_present(REAL_REGION))


# ---------------------------------------------------------------------------
# Negative twins: the predicates are shown to fail on the wording they guard
# against, so none of them passes vacuously.
# ---------------------------------------------------------------------------


class TestStep3PredicatesCanFail(unittest.TestCase):
    def setUp(self):
        self.base_region = _step3_region(BASE_COMMIT_STEP3_TEXT)

    def test_base_commit_literal_is_non_trivial(self):
        self.assertGreater(len(_squash(self.base_region)), 500)
        for phrase in EXTRACTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertTrue(_contains(self.base_region, phrase))

    def test_base_commit_step3_fails_the_extraction_absent_predicate(self):
        self.assertFalse(_extraction_absent(self.base_region))

    def test_base_commit_step3_fails_the_raw_handoff_predicate(self):
        self.assertFalse(_raw_handoff_present(self.base_region))

    def test_base_commit_step3_fails_the_unusable_statement_predicate(self):
        self.assertFalse(_unusable_statement_present(self.base_region))

    def test_base_commit_step3_still_carries_the_kept_rules(self):
        # The rules this feature leaves alone are part of the base text, so the
        # kept-rules predicate is a statement about unchanged wording.
        self.assertTrue(_kept_rules_present(self.base_region))

    def test_old_extraction_sentence_put_back_fails_the_extraction_absent_predicate(self):
        forged = REAL_REGION + "\n" + OLD_EXTRACTION_SENTENCE
        self.assertNotEqual(forged, REAL_REGION)
        self.assertFalse(_extraction_absent(_step3_region(STEP3_START_MARKER + forged + STEP3_END_MARKER)))

    def test_each_extraction_phrase_alone_fails_the_extraction_absent_predicate(self):
        for phrase in EXTRACTION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertFalse(_extraction_absent(REAL_REGION + "\n   " + phrase + "\n"))

    def test_removing_any_raw_handoff_phrase_fails_the_predicate(self):
        squashed = _squash(REAL_REGION)
        for phrase in RAW_HANDOFF_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                forged = squashed.replace(_squash(phrase), "")
                self.assertNotEqual(forged, squashed)
                self.assertFalse(_raw_handoff_present(forged))

    def test_removing_any_unusable_phrase_fails_the_predicate(self):
        squashed = _squash(REAL_REGION)
        for phrase in UNUSABLE_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                forged = squashed.replace(_squash(phrase), "")
                self.assertNotEqual(forged, squashed)
                self.assertFalse(_unusable_statement_present(forged))

    def test_removing_any_kept_rule_phrase_fails_the_predicate(self):
        squashed = _squash(REAL_REGION)
        for phrase in KEPT_RULE_PHRASES:
            with self.subTest(phrase=phrase[:60]):
                forged = squashed.replace(_squash(phrase), "")
                self.assertNotEqual(forged, squashed)
                self.assertFalse(_kept_rules_present(forged))

    def test_a_blank_text_fails_both_presence_predicates(self):
        self.assertFalse(_raw_handoff_present("何も書いていない"))
        self.assertFalse(_unusable_statement_present("何も書いていない"))
        self.assertFalse(_raw_handoff_present(""))
        self.assertFalse(_unusable_statement_present(""))


# ---------------------------------------------------------------------------
# The slicer fails loudly instead of returning an empty or wrong region.
# ---------------------------------------------------------------------------


class TestStep3Slicer(unittest.TestCase):
    def test_real_region_is_located_and_non_empty(self):
        self.assertGreater(len(_squash(REAL_REGION)), 500)
        self.assertNotIn(STEP3_END_MARKER, REAL_REGION)

    def test_slicer_raises_on_a_missing_start_marker(self):
        forged = BASE_COMMIT_STEP3_TEXT.replace(STEP3_START_MARKER, "3. **調査**")
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_raises_on_a_missing_end_marker(self):
        forged = BASE_COMMIT_STEP3_TEXT.replace(STEP3_END_MARKER, "4. **停止**")
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_raises_on_a_duplicated_marker(self):
        with self.assertRaises(AssertionError):
            _step3_region(BASE_COMMIT_STEP3_TEXT + BASE_COMMIT_STEP3_TEXT)

    def test_slicer_raises_when_the_markers_are_out_of_order(self):
        start = BASE_COMMIT_STEP3_TEXT.index(STEP3_START_MARKER)
        end = BASE_COMMIT_STEP3_TEXT.index(STEP3_END_MARKER)
        forged = BASE_COMMIT_STEP3_TEXT[end:] + BASE_COMMIT_STEP3_TEXT[start:end]
        with self.assertRaises(AssertionError):
            _step3_region(forged)

    def test_slicer_raises_on_an_empty_region(self):
        with self.assertRaises(AssertionError):
            _step3_region(STEP3_START_MARKER + "\n" + STEP3_END_MARKER + ": text\n")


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
