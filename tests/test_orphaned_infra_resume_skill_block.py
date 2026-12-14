"""Detection test for the develop skill's batch auto-resume block
(orphaned-infra-resume, task0003).

`em-workflow/skills/develop/SKILL.md` holds the block headed
"**batch: implement の failed_kind による自動再開**（FR6, FR7, FR8）:". Its
step 4 used to claim that an implement failure caused by the batch run itself
never reaches the branch. This task replaces step 4's second paragraph only:
the branch now applies to an external-cause value of either origin (a value an
earlier interactive run left, or the value this batch run's own second-failure
abort wrote, including the same run's next Step B evaluation), and the
classification and the resumed phase's extra automatic retry are cited to
`references/implement-phase.md` Step I.2.c, never restated.

Covers task0003 Acceptance Criteria
(feature-docs/orphaned-infra-resume/tasks/task0003.md):

- AC-1 (FR2, FR6; TS-2): `TestAC1BothOriginsAndRemovedClaim` -- the
  "この分岐には到達しない" claim and its justification are gone; the paragraph
  states both origins, including the same run's next Step B evaluation, and
  cites Step I.2.c for the abort's classification.
- AC-2 (FR2, NFR2; TS-2): `TestAC2UnchangedRegionsAreByteIdentical` -- steps
  1, 2, 3, 5 and 6, the first paragraph of step 4, the heading and lead
  paragraph, the `tasks.*` rationale paragraph, the three-unchanged-points
  list, the out-of-scope sentence and the Step A.6 sentence are pinned with
  verbatim constants captured from the base revision, and the whole block is
  checked to differ from the base revision in step 4's second paragraph only.
- AC-3 (FR4; TS-6; TM-2): `TestAC3CapGateIsStillPassedBeforeStepSix` -- step
  5 still sits between steps 4 and 6 and reads unchanged; the new step-4 text
  names no exception to the cap and no way past step 5.
- AC-4 (FR5; TS-8): `TestAC4InteractiveBehaviorUnchanged` -- step 3 is
  byte-identical and the new text says nothing more about interactive runs
  than the origin it names.
- AC-5 (FR6; TS-3): `TestAC5RetryOwnerCitedNotRestated` -- the resumed
  phase's automatic retry is cited to Step I.2.c; the round rule is not
  restated.
- AC-6 (NFR1): `TestAC6LiteralDiscipline` -- no backticked kind value, no
  default numerals of the auto-resume record, no stop reason code literal, no
  `gate_id`, no decision-table wording; the heading anchor occurs once.
- AC-7 (FR7, NFR3, NFR4): this module imports the standard library only
  (`TestAC7ModuleHygiene`); Japanese phrases are matched after removing all
  whitespace (the suite's convention for this file: the document hard-wraps
  mid-phrase); every matcher has a negative proof in
  `TestNegativeProofs` against the verbatim base-revision block or a
  synthetic variant (for example one with step 5 deleted); non-vacuity
  guards are in `TestNonVacuity`.

Region discipline: this module reads only `em-workflow/skills/develop/SKILL.md`
(the one document task0003 owns) and pins nothing owned by another task.
The `BASE_*` constants below are verbatim copies of the base revision of that
block (the block from its heading to the start of the "**Tier 削減表**"
paragraph), captured with `git show`, never paraphrased.

Refreshed by develop-next-action-script/task0002 (FR12, SPEC A3): the block no
longer walks the orchestrator through six decision steps. next-action decides
which branch applies and returns `auto_resume` or `stop`; the block keeps the
two things the orchestrator still does (the ordered write set with its single
commit before the phase, and the stop with the cap-reached report) as items 1
and 2, then the origins paragraph (the former step 4 second paragraph). The
`BASE_*` constants stay as the verbatim PRE-CHANGE block: forged material for
the negative proofs of the removed-claim matchers, and the source of the four
paragraphs that are still byte-identical. The `NA_*` constants are the
verbatim post-change pieces and are what the live document is pinned to.
Method names are unchanged; where a name keeps the old step number it now
checks the region that took that step's place.
"""

import ast
import os
import re
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_PATH = os.path.join(REPO_ROOT, "em-workflow", "skills", "develop", "SKILL.md")

BLOCK_HEADING = "**batch: implement の failed_kind による自動再開**（FR6, FR7, FR8）:"
# The slice every existing test of this block uses: heading -> step table.
STEP_TABLE_MARKER = "| step | 実行方法 |"
# The block proper ends where the next labelled paragraph starts.
BLOCK_END_LABEL = "**Tier 削減表**"


def _read(path):
    if not os.path.isfile(path):
        raise AssertionError(f"expected file to exist: {path}")
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _strip_ws(text):
    # The document hard-wraps Japanese prose without a space at the break
    # point, so phrases are matched after removing ALL whitespace.
    return re.sub(r"\s+", "", text)


def _contains(haystack, phrase):
    return _strip_ws(phrase) in _strip_ws(haystack)


def _stripped_count(haystack, phrase):
    return _strip_ws(haystack).count(_strip_ws(phrase))


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


# ---------------------------------------------------------------------
# Base-revision pieces (verbatim). Concatenated in order they are the
# block as it stood before this task.
# ---------------------------------------------------------------------

BASE_LEAD = """\
**batch: implement の failed_kind による自動再開**（FR6, FR7, FR8）:
`implement` step の `status` が `failed` のとき、停止条件 3 が発火するのは
`failed_kind` が要ユーザー判断の値を示す場合に限る。定義・許容値・値が
無い場合の読み方は `references/workflow-schema.md` が唯一の定義元であり、
ここでは繰り返さない。この判定は、Step B が実行対象の step として
`implement` を特定し、その `status` を `failed` と読み取った時点
（IMPLEMENTATION.md D4）で、次の手順として順に評価する。この block は
上記「**停止条件 3 との優先関係**」および「**batch: verify の cap 到達に
対する停止条件の例外**」のいずれとも独立しており、両ブロックの本文を
変更しない。

"""
BASE_STEP1 = """\
1. `failed_kind` を読む。
"""
BASE_STEP2 = """\
2. 値が要ユーザー判断を示す場合 → 停止条件 3 が従来どおり発火する。以降の
   手順は実行しない。
"""
BASE_STEP3 = """\
3. 値が外部要因を示し、かつ対話実行の場合 → 停止条件 3 が従来どおり発火
   する（FR8: 自動再開は batch 専用であり、対話実行の挙動はこの変更で
   一切変わらない）。
"""
# Includes the blank line that follows the paragraph.
BASE_STEP4_FIRST = """\
4. 値が外部要因を示し、かつ batch 実行の場合 → `batch` ブロックが持つ
   自動再開の記録の 2 つのメンバーを読む。そのキーパス・意味・未設定時の
   読み方は `references/workflow-schema.md` が定義し、ここでは繰り返さ
   ない。`batch` ブロック自体の作成規則は `references/batch-mode.md` が
   定義し、ここでは繰り返さない。

"""
# The paragraph this task replaces (step 4's second paragraph).
BASE_STEP4_SECOND = """\
   この分岐は、直前の interactive 実行が残した `failed_kind` を batch
   実行が引き継いだ workflow.yaml を対象とする。batch 実行そのものが
   起こした implement 失敗は、`references/batch-mode.md` の自動リトライ
   と 2 回目失敗時の扱いを経由するため、この分岐には到達しない
   （`references/implement-phase.md` が定める書き込み規則の帰結であり、
   ここでは繰り返さない）。
"""
BASE_STEP5 = """\
5. 実行済み回数が cap に達している場合 → 要ユーザー判断の場合と同じ扱い
   とし、停止条件 3 が発火する。レポートには cap への到達を理由として
   明記し、通常の停止と区別できるようにする。この分岐では workflow.yaml
   への書き込みは一切行わない。
"""
BASE_STEP6 = """\
6. それ以外の場合 → 1 つの順序付き workflow.yaml 書き込みセット:
   `implement` の `status` を `pending` へ戻す、`failed_kind` を null へ
   戻す（FR2 — `failed` を離れる同じ書き込みセットでフィールドをクリア
   する既存規則と同じ）、実行済み回数を 1 増やす。この書き込みセットを、
   フェーズを実行する**前**に `commit-docs.sh` で 1 回だけコミットする
   （NFR2: 1 つの書き込みセット、1 回のコミット、その後にフェーズを
   実行）。その後、Step B の通常シーケンスで implement フェーズを実行
   する。

"""
# implement-queue-state-script/task0002 reworded the clause that cited the
# recycled-task-id carve-out (a rule now owned by the queue state script), so
# this holds the post-change bytes.
BASE_TASKS_RATIONALE = """\
この書き込みセットは `tasks.*` のいずれのキーも変更しない設計である。
タスクの `status` をここで巻き戻さない理由: `tasks.{T}.status` をリセット
すると、I.2.a で読む queue-state スクリプトの出力でそのタスクが未起動
（`unlaunched`）として選択可能になり、I.2.c の failure handling を経由
せずに再起動されてしまう。再開後の implement フェーズは、この失敗タスクを自身の reconcile
と failure handling（`references/implement-phase.md` の Step I.2.b /
I.2.c、引用のみでここでは繰り返さない）を通じて扱う。

"""
BASE_THREE_UNCHANGED = """\
この自動再開について、次の 3 点は変更しない:
- 実行済み回数は feature ごとに単調増加し、リセットされない
  （workflow.yaml の同じブロックが持つ既存の rework カウンタと同様）。
- 自動再開は停止ではない: バッチ構造化結果を出さず、新しい stop reason
  code も追加しない（`references/batch-terminal-line.md` — 引用のみで
  繰り返さない）。
- 自動再開はそれ自体で `--once` のフェーズ境界にはならない。境界は
  implement フェーズ自身が定める位置のままである。

"""
BASE_OUT_OF_SCOPE = """\
停止条件 3 のもう一方の発火条件（`needs_update`）、および `review` /
`verify` step に対する挙動はこの block の対象外であり、一切変更しない
（SPEC assumption A3）。

"""
BASE_STEP_A6 = """\
feature 名を指定した再実行の開始時に限り、この block の判定より前に Step A.6
の入口が 1 度評価される。この block の判定は Step A.6 の結果にかかわらず
上記のとおりで、変更しない。

"""

# Everything before and after the replaced paragraph, in document order.
BASE_BEFORE_PARAGRAPH = (
    BASE_LEAD + BASE_STEP1 + BASE_STEP2 + BASE_STEP3 + BASE_STEP4_FIRST
)
BASE_AFTER_PARAGRAPH = (
    BASE_STEP5
    + BASE_STEP6
    + BASE_TASKS_RATIONALE
    + BASE_THREE_UNCHANGED
    + BASE_OUT_OF_SCOPE
    + BASE_STEP_A6
)
BASE_BLOCK = BASE_BEFORE_PARAGRAPH + BASE_STEP4_SECOND + BASE_AFTER_PARAGRAPH

# ---------------------------------------------------------------------
# Post-change pieces (verbatim, develop-next-action-script/task0002).
# ---------------------------------------------------------------------

NA_LEAD = """\
**batch: implement の failed_kind による自動再開**（FR6, FR7, FR8）:
`implement` step の `status` が `failed` のとき、停止条件 3 が発火するのは
`failed_kind` が要ユーザー判断の値を示す場合に限る。定義・許容値・値が
無い場合の読み方は `references/workflow-schema.md` が唯一の定義元であり、
ここでは繰り返さない。この判定は next-action が行い、あなたは `implement`
の `failed` を読んで自分で分岐しない。この block は上記「停止条件 3 との
優先関係」および「batch: verify の cap 到達に対する停止条件の例外」の
いずれとも独立しており、両ブロックの本文を変更しない。

"""
NA_ITEMS_INTRO = """\
next-action の結果ごとに、あなたが行うのは次のことだけである。

"""
# Item 1: the `auto_resume` result (the ordered write set and its commit).
NA_ITEM1 = """\
1. `auto_resume`（`failed_kind` が外部要因を示し、batch 実行で、実行済み
   回数が cap に達していないとき）→ 1 つの順序付き workflow.yaml 書き込み
   セット: `implement` の `status` を `pending` へ戻す、`failed_kind` を
   null へ戻す（FR2 — `failed` を離れる同じ書き込みセットでフィールドを
   クリアする既存規則と同じ）、実行済み回数を 1 増やす。`write_set` の
   entry をこの順に書き、この書き込みセットを、フェーズを実行する**前**に
   `commit-docs.sh` で 1 回だけコミットする（NFR2: 1 つの書き込みセット、
   1 回のコミット、その後にフェーズを実行）。その後、Step B の通常
   シーケンスで implement フェーズを実行する。
"""
# Item 2: the `stop` result (includes the cap-reached report). Includes the
# blank line that follows the item.
NA_ITEM2 = """\
2. `stop`（`failed_kind` が要ユーザー判断を示す場合、対話実行の場合、
   実行済み回数が cap に達している場合）→ 停止条件 3 が従来どおり発火する
   （FR8: 自動再開は batch 専用であり、対話実行の挙動はこの変更で一切
   変わらない）。cap への到達が原因の停止では、レポートには cap への到達を
   理由として明記し、通常の停止と区別できるようにする。この分岐では
   workflow.yaml への書き込みは一切行わない。

"""
# The origins paragraph: the former step 4 second paragraph. Includes the blank
# line that follows it.
NA_ORIGINS = """\
next-action の自動再開の判定は、外部要因を示す値の次の 2 つの由来のどちら
にも適用される。1 つは、直前の interactive 実行が残した `failed_kind` を
batch 実行が引き継いだ workflow.yaml の値。もう 1 つは、この batch 実行
自身が implement の 2 回目の失敗による中断で書いた値であり、その直後に
行われる同じ実行の次の Step B の評価もこれに含まれる。中断がどの値を書く
かの分類は `references/implement-phase.md` の Step I.2.c が定めており、
ここでは繰り返さない。再開後の implement フェーズが外部要因による失敗
タスクに与える追加の自動リトライも、`references/implement-phase.md` の Step
I.2.c が定めており、ここでは繰り返さない。

"""

NA_BEFORE_PARAGRAPH = NA_LEAD + NA_ITEMS_INTRO + NA_ITEM1 + NA_ITEM2
NA_AFTER_PARAGRAPH = (
    BASE_TASKS_RATIONALE
    + BASE_THREE_UNCHANGED
    + BASE_OUT_OF_SCOPE
    + BASE_STEP_A6
)
NA_BLOCK = NA_BEFORE_PARAGRAPH + NA_ORIGINS + NA_AFTER_PARAGRAPH

# (name, verbatim piece) for every region AC-2 lists as byte-identical.
PINNED_PIECES = (
    ("heading and lead paragraph", NA_LEAD),
    ("intro of the two results", NA_ITEMS_INTRO),
    ("item 1 (auto_resume)", NA_ITEM1),
    ("item 2 (stop)", NA_ITEM2),
    ("tasks.* rationale paragraph", BASE_TASKS_RATIONALE),
    ("three unchanged points", BASE_THREE_UNCHANGED),
    ("out-of-scope sentence", BASE_OUT_OF_SCOPE),
    ("Step A.6 sentence", BASE_STEP_A6),
)

# ---------------------------------------------------------------------
# Wording constants of the new step-4 paragraph (matched after removing
# all whitespace).
# ---------------------------------------------------------------------

UNREACHABLE_CLAIM = "この分岐には到達しない"
JUSTIFICATION_MARKERS = (
    "書き込み規則の帰結",
    "自動リトライと 2 回目失敗時の扱いを経由する",
)
INTERACTIVE_ORIGIN = (
    "直前の interactive 実行が残した `failed_kind` を batch 実行が"
    "引き継いだ workflow.yaml"
)
BATCH_ABORT_ORIGIN = (
    "この batch 実行自身が implement の 2 回目の失敗による中断で書いた値"
)
SAME_RUN_NEXT_EVALUATION = "同じ実行の次の Step B の評価もこれに含まれる"
CLASSIFICATION_CITATION = (
    "中断がどの値を書くかの分類は `references/implement-phase.md` の "
    "Step I.2.c が定めており、ここでは繰り返さない"
)
RETRY_CITATION = (
    "再開後の implement フェーズが外部要因による失敗タスクに与える追加の"
    "自動リトライも、`references/implement-phase.md` の Step I.2.c が"
    "定めており、ここでは繰り返さない"
)

# Words that would restate the round rule (owned by Step I.2.c) or name a
# way past the cap gate (step 5) / a jump to the write set (step 6).
ROUND_RULE_WORDS = ("round", "ラウンド", "notes")
CAP_BYPASS_FRAGMENTS = (
    "cap",
    "上限",
    "例外",
    "手順 5",
    "手順 6",
    "書き込みセット",
)

# AC-6: literals the block must never contain (IMPLEMENTATION.md, Literal
# discipline). The stop reason codes are the closed set of
# `references/batch-terminal-line.md`; they are listed here, not read from
# that document, because another task edits it.
STOP_REASON_CODES = (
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
    "no_work_required",
    "unmapped_stop",
)
FORBIDDEN_LITERALS = (
    "`infra`",
    "`decision`",
    "rounds: 0",
    "cap: 2",
    "infra_resume",
    "gate_id",
    "decision table",
    "決定表",
) + STOP_REASON_CODES


# ---------------------------------------------------------------------
# Matchers. Each one is a pure predicate over text so a negative proof can
# feed it the verbatim base block or a synthetic variant.
# ---------------------------------------------------------------------


def origins_paragraph(block):
    """The paragraph that follows the last numbered item (the former step 4
    second paragraph), including the blank line after it. The last numbered
    item runs to its blank line; the paragraph runs to the next blank line."""
    last_item = list(re.finditer(r"^\d+\. ", block, re.MULTILINE))[-1]
    item_end = block.index("\n\n", last_item.start()) + 2
    paragraph_end = block.index("\n\n", item_end) + 2
    return block[item_end:paragraph_end]


def states_unreachable_claim(text):
    return _contains(text, UNREACHABLE_CLAIM)


def states_justification(text):
    return any(_contains(text, marker) for marker in JUSTIFICATION_MARKERS)


def states_interactive_origin(text):
    return _contains(text, INTERACTIVE_ORIGIN)


def states_batch_abort_origin(text):
    return _contains(text, BATCH_ABORT_ORIGIN)


def states_same_run_next_evaluation(text):
    return _contains(text, SAME_RUN_NEXT_EVALUATION)


def cites_classification_owner(text):
    return _contains(text, CLASSIFICATION_CITATION)


def cites_retry_owner(text):
    return _contains(text, RETRY_CITATION)


def restates_round_rule(text):
    lowered = _strip_ws(text).lower()
    return any(word.lower() in lowered for word in ROUND_RULE_WORDS)


def names_cap_bypass(text):
    lowered = _strip_ws(text).lower()
    return any(_strip_ws(f).lower() in lowered for f in CAP_BYPASS_FRAGMENTS)


def says_more_about_interactive_than_the_origin(text):
    """True when `text` mentions interactive runs anywhere other than inside
    the origin phrase the block already carried."""
    remainder = _strip_ws(text).replace(_strip_ws(INTERACTIVE_ORIGIN), "")
    lowered = remainder.lower()
    return "interactive" in lowered or "対話" in lowered


def step_numbers(block):
    return [int(m.group(1)) for m in re.finditer(r"^(\d+)\. ", block, re.MULTILINE)]


def step5_states_the_cap_stop(block):
    """The `stop` item (the former step 5): the cap-reached stop, the report
    that names the cap, and no workflow.yaml write."""
    return all(
        _contains(block, phrase)
        for phrase in (
            "2. `stop`",
            "実行済み回数が cap に達している場合",
            "停止条件 3 が従来どおり発火する",
            "レポートには cap への到達を理由として明記",
            "この分岐では workflow.yaml への書き込みは一切行わない",
        )
    )


def step6_states_the_write_set(block):
    return all(
        _contains(block, phrase)
        for phrase in (
            "`implement` の `status` を `pending` へ戻す",
            "`failed_kind` を null へ戻す",
            "実行済み回数を 1 増やす",
            "フェーズを実行する**前**に `commit-docs.sh` で 1 回だけコミットする",
        )
    )


def forbidden_literals_in(text):
    stripped = _strip_ws(text).lower()
    return [lit for lit in FORBIDDEN_LITERALS if _strip_ws(lit).lower() in stripped]


def broken_pins(block):
    """Names of the byte-identical regions `block` no longer carries."""
    broken = [name for name, piece in PINNED_PIECES if piece not in block]
    if not block.startswith(NA_BEFORE_PARAGRAPH):
        broken.append("everything before step 4's second paragraph")
    if not block.endswith(NA_AFTER_PARAGRAPH):
        broken.append("everything after step 4's second paragraph")
    return broken


# ---------------------------------------------------------------------
# Live document
# ---------------------------------------------------------------------


class SkillBlockTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        # The slice the existing tests of this block use.
        cls.wide = _section(cls.text, BLOCK_HEADING, STEP_TABLE_MARKER)
        # The block proper (heading to the next labelled paragraph).
        cls.block = _section(cls.text, BLOCK_HEADING, BLOCK_END_LABEL)
        cls.paragraph = origins_paragraph(cls.block)


class TestNonVacuity(SkillBlockTestCase):
    """The slices and anchors every other check depends on exist."""

    def test_heading_anchor_found_and_slices_non_empty(self):
        self.assertTrue(self.text)
        self.assertTrue(self.wide.startswith(BLOCK_HEADING))
        self.assertTrue(self.block.startswith(BLOCK_HEADING))
        self.assertGreater(len(self.block), len(BLOCK_HEADING) + 500)
        self.assertGreaterEqual(len(self.wide), len(self.block))

    def test_block_lies_inside_the_wide_slice(self):
        self.assertIn(self.block, self.wide)

    def test_six_steps_are_found_in_order(self):
        # Historic name: the block used to hold six numbered decision steps.
        # It now holds the two results the orchestrator acts on (the
        # `auto_resume` item and the `stop` item).
        self.assertEqual(step_numbers(self.block), [1, 2])

    def test_step4_second_paragraph_extracted_and_single_paragraph(self):
        self.assertTrue(self.paragraph.strip())
        self.assertNotIn("\n\n", self.paragraph.strip("\n"))

    def test_base_pieces_reassemble_into_the_base_block(self):
        # The pre-change block (forged material of the negative proofs).
        self.assertEqual(
            BASE_BEFORE_PARAGRAPH + BASE_STEP4_SECOND + BASE_AFTER_PARAGRAPH,
            BASE_BLOCK,
        )
        self.assertTrue(BASE_BLOCK.startswith(BLOCK_HEADING))
        self.assertEqual(step_numbers(BASE_BLOCK), [1, 2, 3, 4, 5, 6])
        # The post-change block the live document is pinned to.
        self.assertEqual(
            NA_BEFORE_PARAGRAPH + NA_ORIGINS + NA_AFTER_PARAGRAPH, NA_BLOCK
        )
        self.assertTrue(NA_BLOCK.startswith(BLOCK_HEADING))
        self.assertEqual(step_numbers(NA_BLOCK), [1, 2])
        self.assertEqual(origins_paragraph(NA_BLOCK), NA_ORIGINS)

    def test_step4_second_paragraph_was_actually_replaced(self):
        # Guard: the byte-identity pins of AC-2 are also satisfied by an
        # untouched file, so the replacement itself is asserted here.
        self.assertNotEqual(self.paragraph, BASE_STEP4_SECOND)
        self.assertEqual(self.paragraph, NA_ORIGINS)

    def test_every_pinned_piece_is_non_empty(self):
        for name, piece in PINNED_PIECES:
            with self.subTest(name=name):
                self.assertGreater(len(piece.strip()), 10)


# ---------------------------------------------------------------------
# AC-1
# ---------------------------------------------------------------------


class TestAC1BothOriginsAndRemovedClaim(SkillBlockTestCase):
    def test_unreachable_claim_is_gone_from_the_whole_slice(self):
        self.assertFalse(states_unreachable_claim(self.wide))
        self.assertFalse(states_unreachable_claim(self.text))

    def test_justification_sentence_is_gone(self):
        self.assertFalse(states_justification(self.block))

    def test_states_the_interactive_origin(self):
        self.assertTrue(states_interactive_origin(self.paragraph))

    def test_states_the_batch_abort_origin(self):
        self.assertTrue(states_batch_abort_origin(self.paragraph))

    def test_states_the_same_runs_next_step_b_evaluation(self):
        self.assertTrue(states_same_run_next_evaluation(self.paragraph))

    def test_cites_step_i2c_for_the_aborts_classification(self):
        self.assertTrue(cites_classification_owner(self.paragraph))


# ---------------------------------------------------------------------
# AC-2
# ---------------------------------------------------------------------


class TestAC2UnchangedRegionsAreByteIdentical(SkillBlockTestCase):
    def test_every_listed_region_is_byte_identical_to_the_base_revision(self):
        for name, piece in PINNED_PIECES:
            with self.subTest(region=name):
                self.assertIn(piece, self.block)

    def test_only_step4_second_paragraph_differs_from_the_base_revision(self):
        # The four paragraphs after the origins paragraph are byte-identical
        # to the pre-change block (BASE_*); everything before it is the
        # post-change lead and the two result items (NA_*).
        self.assertEqual(broken_pins(self.block), [])
        self.assertTrue(self.block.startswith(NA_BEFORE_PARAGRAPH))
        self.assertTrue(self.block.endswith(NA_AFTER_PARAGRAPH))
        self.assertTrue(self.block.endswith(BASE_TASKS_RATIONALE + BASE_THREE_UNCHANGED + BASE_OUT_OF_SCOPE + BASE_STEP_A6))

    def test_step4_second_paragraph_is_one_paragraph_in_place(self):
        middle = self.block[
            len(NA_BEFORE_PARAGRAPH) : len(self.block) - len(NA_AFTER_PARAGRAPH)
        ]
        self.assertEqual(middle, self.paragraph)
        self.assertTrue(middle.endswith("\n\n"))
        self.assertNotIn("\n\n", middle.strip("\n"))

    def test_write_set_still_says_pending_null_count_and_one_commit(self):
        self.assertTrue(step6_states_the_write_set(self.block))

    def test_heading_anchor_stays_the_block_s_opening_line(self):
        self.assertTrue(self.block.startswith(BLOCK_HEADING + "\n"))


# ---------------------------------------------------------------------
# AC-3
# ---------------------------------------------------------------------


class TestAC3CapGateIsStillPassedBeforeStepSix(SkillBlockTestCase):
    def test_step5_sits_between_step4_and_step6(self):
        # The `stop` item (the former step 5, which carries the cap stop)
        # follows the `auto_resume` item and precedes the origins paragraph.
        self.assertEqual(step_numbers(self.block), [1, 2])
        self.assertLess(self.block.index(NA_ITEM1), self.block.index(NA_ITEM2))
        self.assertLess(
            self.block.index(NA_ITEM2), self.block.index(self.paragraph)
        )

    def test_step5_is_unchanged_and_follows_the_new_step4_text_directly(self):
        # The origins paragraph directly follows the `stop` item, which holds
        # the cap stop; the cap stop is stated there and nowhere in between.
        self.assertIn(NA_ITEM2 + self.paragraph, self.block)
        self.assertTrue(step5_states_the_cap_stop(self.block))

    def test_new_step4_text_names_no_exception_to_the_cap(self):
        self.assertFalse(names_cap_bypass(self.paragraph))


# ---------------------------------------------------------------------
# AC-4
# ---------------------------------------------------------------------


class TestAC4InteractiveBehaviorUnchanged(SkillBlockTestCase):
    def test_step3_is_byte_identical(self):
        # The interactive rule (the former step 3) now lives in the `stop`
        # item, which is pinned verbatim.
        self.assertIn(NA_ITEM2, self.block)

    def test_step3_still_fires_stop_condition_3_for_interactive_runs(self):
        self.assertTrue(
            _contains(
                self.block,
                "2. `stop`（`failed_kind` が要ユーザー判断を示す場合、対話実行の場合、",
            )
        )
        self.assertTrue(_contains(self.block, "停止条件 3 が従来どおり発火する"))
        self.assertTrue(
            _contains(self.block, "対話実行の挙動はこの変更で一切変わらない")
        )

    def test_new_text_says_nothing_about_interactive_runs_beyond_the_origin(self):
        self.assertFalse(says_more_about_interactive_than_the_origin(self.paragraph))


# ---------------------------------------------------------------------
# AC-5
# ---------------------------------------------------------------------


class TestAC5RetryOwnerCitedNotRestated(SkillBlockTestCase):
    def test_cites_step_i2c_as_owner_of_the_resumed_phases_retry(self):
        self.assertTrue(cites_retry_owner(self.paragraph))

    def test_does_not_restate_the_round_rule(self):
        self.assertFalse(restates_round_rule(self.paragraph))


# ---------------------------------------------------------------------
# AC-6
# ---------------------------------------------------------------------


class TestAC6LiteralDiscipline(SkillBlockTestCase):
    def test_wide_slice_carries_no_forbidden_literal(self):
        self.assertEqual(forbidden_literals_in(self.wide), [])

    def test_block_proper_carries_no_forbidden_literal(self):
        self.assertEqual(forbidden_literals_in(self.block), [])

    def test_heading_anchor_occurs_exactly_once_in_the_file(self):
        self.assertEqual(_stripped_count(self.text, BLOCK_HEADING), 1)


# ---------------------------------------------------------------------
# Negative proofs (AC-7): every matcher fails against the verbatim base
# block or a synthetic variant that lacks / contradicts what it detects.
# ---------------------------------------------------------------------


def _with_second_paragraph(paragraph):
    """NA_BLOCK with the origins paragraph swapped for `paragraph`."""
    paragraph = paragraph.rstrip("\n") + "\n\n"
    return NA_BEFORE_PARAGRAPH + paragraph + NA_AFTER_PARAGRAPH


# Synthetic paragraphs. Each keeps the statements the matcher under test does
# not look at, so only the statement under test differs.
SYNTHETIC_INTERACTIVE_ONLY = (
    "   この分岐は、直前の interactive 実行が残した `failed_kind` を batch\n"
    "   実行が引き継いだ workflow.yaml を対象とする。\n"
)
SYNTHETIC_ABORT_ORIGIN_WITHOUT_NEXT_EVALUATION = (
    "   この分岐は、直前の interactive 実行が残した `failed_kind` を batch\n"
    "   実行が引き継いだ workflow.yaml の値と、この batch 実行自身が implement\n"
    "   の 2 回目の失敗による中断で書いた値の両方に適用される。\n"
)
SYNTHETIC_CITES_THE_OLD_WRITE_RULE_ONLY = (
    "   この分岐は、直前の interactive 実行が残した `failed_kind` を batch\n"
    "   実行が引き継いだ workflow.yaml を対象とする。書き込み規則は\n"
    "   `references/implement-phase.md` が定めており、ここでは繰り返さない。\n"
)
SYNTHETIC_RESTATES_THE_ROUND_RULE = (
    "   再開後の implement フェーズが外部要因による失敗タスクに与える追加の\n"
    "   自動リトライも、`references/implement-phase.md` の Step I.2.c が\n"
    "   定めており、ここでは繰り返さない。リトライを使い切った記録は、その\n"
    "   round を tasks の notes に書いて判定する。\n"
)
SYNTHETIC_CAP_EXCEPTION = (
    "   この分岐は、実行済み回数が cap に達していても再開する。\n"
)
SYNTHETIC_JUMP_TO_STEP6 = (
    "   この分岐は、外部要因を示す値なら手順 6 の書き込みセットへ進む。\n"
)
SYNTHETIC_INTERACTIVE_EXTENSION = (
    "   この分岐は、interactive 実行が残した値にも、interactive 実行そのもの\n"
    "   が書いた値にも適用される。\n"
)


class TestNegativeProofs(unittest.TestCase):
    def test_unreachable_claim_matcher_fires_on_the_base_block_only(self):
        self.assertTrue(states_unreachable_claim(BASE_BLOCK))
        self.assertTrue(states_unreachable_claim(BASE_STEP4_SECOND))
        self.assertFalse(states_unreachable_claim(SYNTHETIC_INTERACTIVE_ONLY))

    def test_justification_matcher_fires_on_the_base_block(self):
        self.assertTrue(states_justification(BASE_BLOCK))
        self.assertTrue(states_justification(BASE_STEP4_SECOND))
        self.assertFalse(states_justification(SYNTHETIC_INTERACTIVE_ONLY))

    def test_interactive_origin_matcher_passes_and_fails(self):
        self.assertTrue(states_interactive_origin(BASE_STEP4_SECOND))
        self.assertTrue(states_interactive_origin(SYNTHETIC_INTERACTIVE_ONLY))
        self.assertFalse(
            states_interactive_origin(
                "   この分岐は、batch 実行自身が書いた値だけを対象とする。\n"
            )
        )

    def test_batch_abort_origin_matcher_fails_on_the_base_paragraph(self):
        self.assertFalse(states_batch_abort_origin(BASE_STEP4_SECOND))
        self.assertFalse(states_batch_abort_origin(BASE_BLOCK))
        self.assertTrue(states_batch_abort_origin(NA_ORIGINS))
        self.assertFalse(states_batch_abort_origin(SYNTHETIC_INTERACTIVE_ONLY))
        self.assertTrue(
            states_batch_abort_origin(SYNTHETIC_ABORT_ORIGIN_WITHOUT_NEXT_EVALUATION)
        )

    def test_same_run_next_evaluation_matcher_fails_without_the_clause(self):
        self.assertFalse(states_same_run_next_evaluation(BASE_BLOCK))
        self.assertTrue(states_same_run_next_evaluation(NA_ORIGINS))
        self.assertFalse(
            states_same_run_next_evaluation(
                SYNTHETIC_ABORT_ORIGIN_WITHOUT_NEXT_EVALUATION
            )
        )

    def test_classification_citation_matcher_fails_on_base_and_old_write_rule(self):
        self.assertFalse(cites_classification_owner(BASE_BLOCK))
        self.assertFalse(
            cites_classification_owner(SYNTHETIC_CITES_THE_OLD_WRITE_RULE_ONLY)
        )
        # The citation of the OLD paragraph names the same document, yet it
        # is not the classification citation.
        self.assertIn("references/implement-phase.md", BASE_STEP4_SECOND)
        self.assertFalse(cites_classification_owner(BASE_STEP4_SECOND))

    def test_retry_citation_matcher_fails_on_base_and_on_classification_only(self):
        self.assertFalse(cites_retry_owner(BASE_BLOCK))
        self.assertFalse(
            cites_retry_owner(
                "   " + CLASSIFICATION_CITATION + "。\n"
            )
        )
        self.assertTrue(cites_retry_owner("   " + RETRY_CITATION + "。\n"))

    def test_round_rule_matcher_fires_on_a_restatement_and_not_on_the_citation(self):
        self.assertTrue(restates_round_rule(SYNTHETIC_RESTATES_THE_ROUND_RULE))
        self.assertFalse(restates_round_rule("   " + RETRY_CITATION + "。\n"))
        self.assertFalse(restates_round_rule(BASE_STEP4_SECOND))

    def test_cap_bypass_matcher_fires_on_synthetic_exceptions(self):
        self.assertTrue(names_cap_bypass(SYNTHETIC_CAP_EXCEPTION))
        self.assertTrue(names_cap_bypass(SYNTHETIC_JUMP_TO_STEP6))
        self.assertFalse(names_cap_bypass(BASE_STEP4_SECOND))
        self.assertFalse(names_cap_bypass("   " + RETRY_CITATION + "。\n"))

    def test_interactive_matcher_fires_on_an_extension_and_tolerates_the_origin(self):
        self.assertTrue(
            says_more_about_interactive_than_the_origin(SYNTHETIC_INTERACTIVE_EXTENSION)
        )
        self.assertFalse(
            says_more_about_interactive_than_the_origin(SYNTHETIC_INTERACTIVE_ONLY)
        )
        self.assertFalse(
            says_more_about_interactive_than_the_origin(BASE_STEP4_SECOND)
        )

    def test_step_order_matcher_fails_when_step5_is_deleted_or_moved(self):
        self.assertEqual(step_numbers(NA_BLOCK), [1, 2])
        no_stop_item = NA_BLOCK.replace(NA_ITEM2, "", 1)
        self.assertNotEqual(no_stop_item, NA_BLOCK)
        self.assertEqual(step_numbers(no_stop_item), [1])
        swapped = NA_BLOCK.replace(NA_ITEM1 + NA_ITEM2, NA_ITEM2 + NA_ITEM1, 1)
        self.assertNotEqual(swapped, NA_BLOCK)
        self.assertNotEqual(step_numbers(swapped), [1, 2])
        # The pre-change block's numbering is still recognised as six steps.
        self.assertEqual(step_numbers(BASE_BLOCK), [1, 2, 3, 4, 5, 6])

    def test_step5_cap_stop_matcher_fails_without_step5_or_its_last_sentence(self):
        self.assertTrue(step5_states_the_cap_stop(NA_BLOCK))
        self.assertFalse(step5_states_the_cap_stop(NA_BLOCK.replace(NA_ITEM2, "", 1)))
        without_no_write = NA_BLOCK.replace(
            "この分岐では\n   workflow.yaml への書き込みは一切行わない。", "", 1
        )
        self.assertNotEqual(without_no_write, NA_BLOCK)
        self.assertFalse(step5_states_the_cap_stop(without_no_write))
        # The pre-change block has no `stop` item at all.
        self.assertFalse(step5_states_the_cap_stop(BASE_BLOCK))

    def test_write_set_matcher_fails_when_a_member_is_changed(self):
        self.assertTrue(step6_states_the_write_set(NA_BLOCK))
        for member in (
            "`status` を `pending` へ戻す",
            "`failed_kind` を null へ戻す",
            "実行済み回数を 1 増やす",
            "フェーズを実行する**前**に `commit-docs.sh` で 1 回だけコミットする",
        ):
            with self.subTest(member=member):
                text = _strip_ws(NA_BLOCK).replace(_strip_ws(member), "x", 1)
                self.assertNotEqual(text, _strip_ws(NA_BLOCK))
                self.assertFalse(step6_states_the_write_set(text))

    def test_pin_checker_reports_each_region_when_it_is_altered(self):
        self.assertEqual(broken_pins(NA_BLOCK), [])
        for name, piece in PINNED_PIECES:
            with self.subTest(region=name):
                altered = NA_BLOCK.replace(piece, piece[1:], 1)
                self.assertNotEqual(altered, NA_BLOCK)
                self.assertIn(name, broken_pins(altered))
        # The pre-change block fails the pins: its lead and steps differ.
        self.assertNotEqual(broken_pins(BASE_BLOCK), [])

    def test_pin_checker_reports_a_change_outside_the_listed_regions(self):
        self.assertIn(
            "everything after step 4's second paragraph",
            broken_pins(NA_BLOCK + "追加の段落。\n"),
        )
        self.assertIn(
            "everything before step 4's second paragraph",
            broken_pins("先頭に追加。\n" + NA_BLOCK),
        )

    def test_pin_checker_accepts_a_replaced_second_paragraph(self):
        replaced = _with_second_paragraph(
            "   " + BATCH_ABORT_ORIGIN + "。\n"
        )
        self.assertEqual(broken_pins(replaced), [])
        self.assertEqual(step_numbers(replaced), [1, 2])

    def test_forbidden_literal_matcher_fires_on_each_literal(self):
        self.assertEqual(forbidden_literals_in(BASE_BLOCK), [])
        self.assertEqual(forbidden_literals_in(NA_BLOCK), [])
        for literal in FORBIDDEN_LITERALS:
            with self.subTest(literal=literal):
                injected = NA_BLOCK + "\n" + literal + "\n"
                self.assertIn(literal, forbidden_literals_in(injected))

    def test_forbidden_literal_matcher_tolerates_the_bare_failed_kind_key(self):
        self.assertEqual(forbidden_literals_in("`failed_kind` を null へ戻す"), [])
        self.assertEqual(forbidden_literals_in("infra と decision の語"), [])

    def test_heading_counter_counts_a_second_occurrence(self):
        once = BLOCK_HEADING + "\n本文\n"
        twice = once + "引用: " + BLOCK_HEADING + "\n"
        self.assertEqual(_stripped_count(once, BLOCK_HEADING), 1)
        self.assertEqual(_stripped_count(twice, BLOCK_HEADING), 2)
        self.assertEqual(_stripped_count("", BLOCK_HEADING), 0)

    def test_paragraph_extractor_follows_a_replaced_paragraph(self):
        replaced = _with_second_paragraph("   新しい段落。\n")
        self.assertEqual(origins_paragraph(replaced), "   新しい段落。\n\n")


# ---------------------------------------------------------------------
# AC-7: module hygiene
# ---------------------------------------------------------------------


class TestAC7ModuleHygiene(unittest.TestCase):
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
