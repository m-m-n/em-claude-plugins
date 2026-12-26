"""Document tests for the verified-tip check (step-c-verified-tip-check
task0002).

Covers the task's Acceptance Criteria
(feature-docs/step-c-verified-tip-check/tasks/task0002.md):

- AC-1 (FR2; TS-10): the verify phase captures the tip before the first
  command and passes that value to both scripts; the tip at recording time is
  excluded.
- AC-2 (FR6; TS-10): Step B states the check before the next-action call, the
  passed option, the stop on a failed check and the handling of `reverify`.
- AC-3 (FR7; TS-10): Step C states the second check immediately before the
  merge and before the push.
- AC-4 (FR8; TS-10): the retrospect phase states how the implementer signals
  and `lessons_candidates` of an existing file are carried over.
- AC-5 (FR9; TS-10): workflow-schema.md defines `verified_commit`.

Each place is sliced by its heading or its step number and matched with all
whitespace removed. Every phrase is also removed from a copy of the live text,
on which the matcher must report it. This module imports the standard library
only.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"

VERIFY_HEADING = "### verify フェーズ"
RESOLUTION_HEADING = "#### verify pass による deferred 指摘の解決"
RETROSPECT_HEADING = "### retrospect フェーズ（収集は自動・承認不要）"
STEP_B_HEADING = "## Step B: 自走ループ"
BACKFILL_LABEL = "**design-system backfill**"
STEP_C_MARKER = "\n## Step C"
ONCE_MARKER = "\n## `--once` のフェーズ境界"
SCHEMA_HEADING = "## `verified_commit`"

VERIFIED_TIP_CALL = (
    "`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/verified-tip.py "
    "--project-root {プロジェクトのルートの絶対パス} --feature {feature}`"
)

# (place, phrases that the place must hold)
REQUIRED = {
    "verify step 2": (
        "最初のコマンドを実行する前に、integration ブランチの先端を完全なコミット ID として 1 度だけ捕捉する",
        "`git -C {integration worktree の絶対パス} rev-parse HEAD`",
        "記録する時点の先端は使わない",
    ),
    "verify step 4": (
        "`--verified-commit {2. で捕捉した検証したコミット}`",
        "の 5 つの引数で実行する",
        "記録スクリプトを再実行しない",
    ),
    "resolution step 2": (
        "このフェーズの手順 2. で捕捉した 1 つの値を使い、ここでは捕捉し直さない",
        "スクリプトを実行する時点の先端ではない",
    ),
    "step B call": (
        "verify step が `completed` の状態で next-action を呼ぶ前に、毎回",
        VERIFIED_TIP_CALL,
        "出力の `verified_tip`",
        "`--verified-tip {VALUE}`",
        "前の呼び出しの結果は使い回さない",
        "終了コードが 0 でないときは、next-action を呼ばず、next-action の終了コードが 0 でない場合と同じ扱いで止まる",
    ),
    "step B reverify": (
        "`write_set` の entry を、返された順に workflow.yaml へ書く",
        "`auto_resume` と同じ読み方",
        "1 回の `commit-docs.sh` コミットにまとめる",
        "このコミットには `--last-commit` を付けず",
        "同じターンで next-action を呼び直す",
    ),
    "step B no last-commit list": (
        "`reverify` の `write_set` のコミット",
    ),
    "step C": (
        "ローカルマージの `git merge` を実行する直前と、PR 作成の `git push` を実行する直前に、それぞれ",
        "verify step が `completed` のとき",
        VERIFIED_TIP_CALL,
        "前の結果は使い回さない",
        "`moved` なら、マージも push もせず Step B に戻る",
        "終了コードが 0 でないときは、Step C 内の中断の既存の停止点 `step-c-abort` で Step C を中断し",
        "ブランチを残す分岐はマージも push もしないので、この再確認は要らない",
    ),
    "retrospect": (
        "収集スクリプトがファイルを置き換える前に Read し",
        "`signals.conflict_reworks`・`signals.file_prediction_misses`・`lessons_candidates`",
        "手元に完了報告があるタスクは、完了報告から要素を作る",
        "完了報告が無いタスクは、読み取った 2 つの一覧から要素を作る",
        "読み取った `lessons_candidates` は新しいファイルにも残す",
    ),
    "schema": (
        "the commit that the last recorded verification ran on",
        "captured before the first verification command",
        "a full lowercase hexadecimal commit ID of 40 or 64 characters",
        "Writer: `scripts/verify-record.py`",
        "Reader: `scripts/verified-tip.py`",
        "An absent or null value is read as not verified at any commit",
    ),
}


def _squash(text):
    return re.sub(r"\s+", "", text)


def _between(text, start_marker, end_marker):
    start = text.find(start_marker)
    if start < 0:
        return ""
    end = text.find(end_marker, start + len(start_marker))
    return text[start:] if end < 0 else text[start:end]


def _numbered_step(part, number):
    """The column-0 numbered step `number`, up to the next one."""
    steps = list(re.finditer(r"^(\d+)\. ", part, re.MULTILINE))
    for position, match in enumerate(steps):
        if int(match.group(1)) == number:
            following = steps[position + 1:]
            end = following[0].start() if following else len(part)
            return part[match.start():end]
    return ""


def _bullet(region, head):
    """The top-level bullet that starts with `head`, with its indented
    continuation lines."""
    lines = region.split("\n")
    for index, line in enumerate(lines):
        if line.startswith(head):
            taken = [line]
            for following in lines[index + 1:]:
                if not following.startswith("  "):
                    break
                taken.append(following)
            return "\n".join(taken)
    return ""


def _places(skill_text, schema_text):
    verify = _between(skill_text, VERIFY_HEADING, RETROSPECT_HEADING)
    phase = _between(verify, VERIFY_HEADING, RESOLUTION_HEADING)
    resolution = verify[len(phase):]
    call = _between(skill_text, STEP_B_HEADING, BACKFILL_LABEL)
    return {
        "verify step 2": _numbered_step(phase, 2),
        "verify step 4": _numbered_step(phase, 4),
        "resolution step 2": _numbered_step(resolution, 2),
        "step B call": _bullet(call, "- `--verified-tip"),
        "step B reverify": _bullet(call, "- `reverify`"),
        "step B no last-commit list": _bullet(call, "- `--last-commit"),
        "step C": _between(skill_text, STEP_C_MARKER, ONCE_MARKER),
        "retrospect": _between(skill_text, RETROSPECT_HEADING, STEP_C_MARKER),
        "schema": _between(schema_text, "\n" + SCHEMA_HEADING + "\n", "\n## "),
    }


def _missing(text, phrases):
    squashed = _squash(text)
    return [phrase for phrase in phrases if _squash(phrase) not in squashed]


class DocumentCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.places = _places(
            SKILL_PATH.read_text(encoding="utf-8"),
            SCHEMA_PATH.read_text(encoding="utf-8"),
        )

    def assert_states(self, *names):
        for name in names:
            with self.subTest(place=name):
                self.assertEqual(_missing(self.places[name], REQUIRED[name]), [])


class TestVerifyPhase(DocumentCase):
    def test_ac1_the_tip_is_captured_once_and_passed_to_both_scripts(self):
        self.assert_states("verify step 2", "verify step 4", "resolution step 2")

    def test_ac1_the_capture_is_stated_before_the_record_call(self):
        self.assertNotIn("rev-parse", self.places["verify step 4"])
        self.assertNotIn("rev-parse", self.places["resolution step 2"])


class TestStepB(DocumentCase):
    def test_ac2_the_check_and_the_option(self):
        self.assert_states("step B call")

    def test_ac2_the_reverify_action(self):
        self.assert_states("step B reverify", "step B no last-commit list")


class TestStepC(DocumentCase):
    def test_ac3_the_second_check(self):
        self.assert_states("step C")


class TestRetrospectPhase(DocumentCase):
    def test_ac4_the_signals_and_lessons_are_carried_over(self):
        self.assert_states("retrospect")


class TestSchema(DocumentCase):
    def test_ac5_verified_commit_is_defined(self):
        self.assert_states("schema")


class TestMatchersCanFail(DocumentCase):
    def test_a_copy_without_a_phrase_is_reported(self):
        for name, phrases in REQUIRED.items():
            for phrase in phrases:
                with self.subTest(place=name, removed=phrase):
                    squashed = _squash(self.places[name])
                    self.assertIn(_squash(phrase), squashed)
                    forged = squashed.replace(_squash(phrase), "")
                    self.assertIn(phrase, _missing(forged, phrases))

    def test_an_absent_place_reports_every_phrase(self):
        absent = _places("", "")
        for name, phrases in REQUIRED.items():
            with self.subTest(place=name):
                self.assertEqual(_missing(absent[name], phrases), list(phrases))


if __name__ == "__main__":
    unittest.main()
