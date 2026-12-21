"""Tests for task0004 (batch-nonterminal-turn-result): the four batch sites of
`em-workflow/skills/develop/SKILL.md` that state what a non-terminal turn's
final assistant message is.

Covers task0004 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0004.md):

- AC-1: the batch note after the stop list states that stop condition 5's
  wait turn, in both forms (a) and (b), ends with only the result the SSOT
  defines under `## Result on a non-terminal turn`; it does not name the
  marker line; items 1-8 are unchanged (held as a SHA-256 digest of the
  block from the stop-list heading up to the batch note). (Retargeted twice
  since: see the notes below.)
- AC-2: the non-boundary note keeps its four pinned phrases and its batch
  parenthetical cites the same SSOT section instead of the marker line.
- AC-3: the batch structured result section no longer calls the structured
  result a different thing from the marker line, no longer states that a turn
  without a terminal state emits no structured result, and states that the
  stop condition 5 wait turn, the launch turn and the wake turn end with the
  SSOT's non-terminal result, citing the section.
- AC-4: the cap-reached paragraph states one TERMINAL result per run and
  does not contain the unconditional pre-change one-result-per-run sentence;
  it keeps the Step C report first and the result last.
- AC-5: SKILL.md contains no SC3 literal (IMPLEMENTATION.md) and the edited
  passages state neither the result's keys nor its values.

(AC-6's pinned stop-list digest lives in
`tests/test_spec_change_verify_pending.py`; AC-7 is the whole-suite check.)

Documentation-contract task (unit-level assertions over raw file text):
standard library only, no import from another test module, every constant
re-declared locally. This module asserts only SKILL.md's own citation of the
SSOT section, never that the SSOT defines it (cross-task safety:
`batch-terminal-line.md` belongs to task0001 and may not be merged into this
worktree yet).

SKILL.md hard-wraps Japanese prose without a space at the break point, so
prose is compared after stripping ALL whitespace.

Matcher -> negative-proof inventory (every matcher carries a negative proof
over a forged document built from the real pre-change wording, and a
non-vacuity guard proving the forged document is well formed and found by the
slicer):

- `_batch_note_states_nonterminal_result_only` (AC-1): negative proof is
  TestBatchNoteMatcherCanFail.test_matcher_rejects_pre_change_note (and the
  three single-defect forgeries), non-vacuity guard is
  TestBatchNoteMatcherCanFail.test_forged_notes_are_well_formed_and_found.
- `_items_1_to_8_digest` (AC-1, items 1-8 unchanged): negative proof is
  TestItems1To8Unchanged.test_digest_changes_on_a_one_character_edit,
  non-vacuity guard is
  TestItems1To8Unchanged.test_block_extractor_reads_up_to_the_batch_note.
- `_non_boundary_note_states_nonterminal_result` (AC-2): negative proof is
  TestNonBoundaryNoteMatcherCanFail.test_matcher_rejects_pre_change_note
  (and the single-defect forgeries), non-vacuity guard is
  TestNonBoundaryNoteMatcherCanFail.test_forged_notes_are_well_formed_and_found.
- `_opening_paragraph_states_nonterminal_result` and
  `_no_result_paragraph_states_nonterminal_result` (AC-3): negative proof is
  TestResultSectionMatchersCanFail (pre-change paragraph rejected, the other
  paragraphs of the same forged section accepted), non-vacuity guard is
  TestResultSectionMatchersCanFail.test_forged_sections_are_well_formed_and_found.
- `_cap_paragraph_states_one_terminal_result_per_run` (AC-4): negative proof
  is TestCapParagraphMatcherCanFail.test_matcher_rejects_pre_change_paragraph,
  non-vacuity guard is
  TestCapParagraphMatcherCanFail.test_forged_paragraph_is_well_formed_and_found.
- `_find_sc3_violations` (AC-5): negative proof is
  TestSc3LiteralMatcherCanFail.test_matcher_rejects_each_forged_literal,
  non-vacuity guard is
  TestSc3LiteralMatcherCanFail.test_forged_literals_are_present_in_the_forgeries.

Retargeted by emit-batch-result-script/task0003 (FR1, FR6, FR7): the batch
structured result is now produced by `emit-batch-result.py`, so the three
notes and the section no longer cite the SSOT's non-terminal result as the
text of the final message. The batch note, the non-boundary note and the
section's two paragraphs state that the final assistant message is the
script's output (the non-boundary note keeps the SSOT citation only for the
first-match rule that picks the stop point). The text each matcher accepted at the base commit is kept as a
`BASE_COMMIT_*` constant: it is the forged material of the new negative
proofs (the matchers must reject it), next to the older `PRE_CHANGE_*` text.
Every test class and method keeps its name (recorded test IDs); only bodies
change. The section's second paragraph (the former no-result paragraph) is
now the occasion list that carries the non-terminal occasions; it is found
by either anchor.

Retargeted again by batch-result-doc-test-drift/task0001 (FR1, FR2): the batch
note no longer fixes stop point `wait`. It says the final message is the
script's output only and that the stop point is chosen by the first-match rule
of the SSOT's `## Result on a non-terminal turn`, so the batch-note matcher
requires that citation and the word first-match, and rejects a note that
fixes stop point `wait`. The note that fixed stop point `wait` is kept as
`FIXED_WAIT_BATCH_NOTE`, next to the older `PRE_CHANGE_*` and `BASE_COMMIT_*`
text, as forged material of the negative proofs. Test classes and methods
keep their names; the single-defect forgery that dropped the wait stop point
is split in two (the stop point clause dropped, and the fixed `wait` put
back).
"""

import ast
import hashlib
import re
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

# SC2 citation form for SKILL.md: the plugin-root-prefixed SSOT path together
# with the heading citation.
SSOT_PATH_CITATION = "${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md"
SSOT_SECTION_CITATION = "## Result on a non-terminal turn"
# The citation's heading must follow the path closely (same sentence); the
# distance is measured on whitespace-stripped text.
CITATION_MAX_DISTANCE = 60

# emit-batch-result-script/task0003: the script that produces the result, and
# the invocation the section states. Declared locally; this module reads
# SKILL.md as text and never runs, imports or stats the script.
SCRIPT_NAME = "emit-batch-result.py"
SCRIPT_COMMAND = (
    "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH"
)
# batch-result-doc-test-drift/task0001: the stop condition 5 note names no stop
# point. The fixed-stop-point phrase it used to carry must not occur, and the
# stop point clause (the citation of the first-match rule) starts at the
# phrase below.
FIXED_WAIT_PHRASE = "stop point `wait`"
STOP_POINT_CLAUSE_START = "stop point は"
FIRST_MATCH_WORD = "first-match"
# The note must not say the SSOT defines the text of the final message.
SSOT_DEFINES_RESULT_PHRASE = "が定める結果のみを出す"

# Anchors of the four sites, slicing SKILL.md by this module's own anchors.
STOP_LIST_START = "### ターンを終わらせていい唯一の条件"
BATCH_NOTE_START = "batch: 停止条件 5 の待機ターンは"
BATCH_NOTE_END = "条件 1・条件 3 は"
NON_BOUNDARY_START = "**非境界**"
NON_BOUNDARY_END = "**`--pr` との関係**"
RESULT_HEADING = "## バッチ構造化結果"
FILE_END_MARKER = "$ARGUMENTS"
# The occasion list paragraph is found by either anchor: the former
# no-result paragraph carries the legacy one, the occasion list of the
# script-emission section carries the new one.
NO_RESULT_ANCHOR = "ターンが終わる時点でランが終端状態"
OCCASION_ANCHOR = "ランが終端状態に達しないままターンを終える場合"
NO_RESULT_ANCHORS = (NO_RESULT_ANCHOR, OCCASION_ANCHOR)
CAP_ANCHOR = "cap 到達走行（stop point"

# SHA-256 of the block from 「### ターンを終わらせていい唯一の条件」 up to
# (not including) the batch note: the heading, its lead-in and items 1-8.
#
# develop-next-action-script/task0002 refreshed this value: items 1, 2, 3, 4
# and 7 now say that next-action decides the condition and name its result
# (FR12, SPEC A3); items 5, 6 and 8 are byte-identical to the base revision
# (pinned separately in tests/test_develop_once_option.py). The value was
# recomputed from the new block text; the digest-sensitivity check below is
# unchanged and still proves a one-character edit changes it.
#
# review-cap-same-feature-rework/task0004 refreshed this value: the stop list
# gains item 9 (the review rework-pending stop), which sits inside this block.
# Items 1-8 are byte-identical to the base revision (pinned item by item in
# tests/test_develop_once_option.py and tests/test_review_cap_rework_develop_skill.py).
# The value was recomputed from the new block text; the digest-sensitivity
# check below is unchanged. The constant and test names keep "1_TO_8".
BASE_ITEMS_1_TO_8_SHA256 = (
    "9ebc071e3736c16e97019136b57c8795baf80737a14df4b3ef572e530b8b02d8"
)

# The phrases of the non-boundary note that other modules pin and that stay.
NON_BOUNDARY_KEPT_PHRASES = (
    "implement フェーズの途中ではターンを終えない",
    "in-flight の実装者がプロセス終了で失われるため",
    "停止条件 5",
    "launch / wake ターンは非終端",
)

# The pre-change sentence of the cap-reached paragraph, as a substring.
PRE_CHANGE_ONE_RESULT_SENTENCE = "構造化結果は 1 走行につき 1 件出力し"
# What the cap-reached paragraph keeps (the Step C report first, the result
# as the final message).
CAP_ORDERING_SENTENCE = (
    "cap 到達走行では Step C の完了報告を先に出力してから、"
    "その直後の最後の assistant メッセージとして構造化結果を出す"
)

# IMPLEMENTATION.md SC3, re-declared locally for ABSENCE checks only.
SC3_REASON_CODES = (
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
    "context_budget_reached",
    "unmapped_stop",
)
SC3_KEY_TOKENS = (
    "`state`",
    "`step`",
    "`reason`",
    "`detail`",
    "`feature`",
    "`branch`",
    "`pr_url`",
    "`resume_conditions`",
)
SC3_BARE_LITERALS = (
    "phase_done",
    "no-step",
    "EM_WORKFLOW_TERMINAL:",
    "EM_WORKFLOW_PROGRESS:",
)
SC3_SHAPES = ("state=", "step=", "reason=")

# ---------------------------------------------------------------------------
# Verbatim pre-change wording of each site (forged-section material).
# ---------------------------------------------------------------------------

PRE_CHANGE_BATCH_NOTE = (
    "batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\n"
    "メッセージとして `${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の\n"
    "出力抑制規律が定めるマーカー行のみを出す（implement の launch / wake\n"
    "ターンについては下記「`--once` のフェーズ境界」の非境界の note も参照）。\n"
    "\n"
)

PRE_CHANGE_NON_BOUNDARY_NOTE = (
    "**非境界**: `--once` は implement フェーズの途中ではターンを終えない\n"
    "（in-flight の実装者がプロセス終了で失われるため）。停止条件 5 の待機ターン、\n"
    "および implement の launch / wake ターンは非終端（batch: これらのターンは\n"
    "構造化結果の代わりに、`${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の\n"
    "出力抑制規律が定めるマーカー行だけを最後の assistant メッセージとして\n"
    "出す）。\n"
    "\n"
)

PRE_CHANGE_OPENING_PARAGRAPH = (
    "`--batch` 実行では、そのターンでランが同 SSOT の定める終端状態に達した\n"
    "場合、その終端状態に達したターンの最後の assistant メッセージの全体を\n"
    "構造化結果とする。Step C の完了処理・`--once` のフェーズ境界・下記に\n"
    "列挙する終端の停止条件は、いずれもこの条件が成り立つ場合の列挙であり、\n"
    "条件に対する追加の制限ではない。キーの集合・順序・エスケープ・値の集合は\n"
    "`references/batch-terminal-line.md` を唯一の SSOT とし、ここでは\n"
    "「いつ出すか」だけを定める。出力の直前に\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` を Read し、\n"
    "そこに定義されたキーの集合・順序・値の集合をそのまま使う。この構造化\n"
    "結果は、ランが終端状態に達していないターンの最後の assistant メッセージ\n"
    "として `${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の出力抑制規律が\n"
    "定める非終端のマーカー行とは別物である。"
)

PRE_CHANGE_NO_RESULT_PARAGRAPH = (
    "ターンが終わる時点でランが終端状態（同 SSOT が定める終端状態のいずれか）\n"
    "に達していない場合は、構造化結果を出力しない。停止条件 5\n"
    "（implementer の完了通知待ち）はこの規則のインスタンスであり、implement\n"
    "フェーズの launch ターン（起動直後にターンを終える）と wake ターン\n"
    "（補充後にターンを終える）も同様である。"
)

PRE_CHANGE_CAP_PARAGRAPH = (
    "cap 到達走行（stop point `verify-rework-cap`。値そのものは\n"
    "`references/batch-terminal-line.md` の Stop point coverage 表が対応する\n"
    "reason code に既に束ねているためここでは書かない）は、Step C の完了処理\n"
    "まで到達し worktree 掃除と終了報告を完了させたうえで、通常完了ではなく\n"
    "停止として構造化結果を出す — 外部サービスが cap 到達走行を成功と誤判定\n"
    "しないため。cap 到達走行の実行した step は verify である。`detail` には\n"
    "「Step C まで到達し、worktree 掃除と終了報告は完了した」旨を含める。\n"
    "構造化結果は 1 走行につき 1 件出力し、cap 到達走行では Step C の完了\n"
    "報告を先に出力してから、その直後の最後の assistant メッセージとして\n"
    "構造化結果を出す。"
)

# ---------------------------------------------------------------------------
# Verbatim base-commit wording (emit-batch-result-script/task0003): the text
# each site carried before the script took over the result. It cites the SSOT
# for the text of the final message and never names the script, so each
# matcher below must reject it.
# ---------------------------------------------------------------------------

BASE_COMMIT_BATCH_NOTE = (
    "batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\n"
    "メッセージとして `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md`\n"
    "の `## Result on a non-terminal turn` が定める結果のみを出す（implement の\n"
    "launch / wake ターンについては下記「`--once` のフェーズ境界」の非境界の\n"
    "note も参照）。\n"
    "\n"
)

BASE_COMMIT_NON_BOUNDARY_NOTE = (
    "**非境界**: `--once` は implement フェーズの途中ではターンを終えない\n"
    "（in-flight の実装者がプロセス終了で失われるため）。停止条件 5 の待機ターン、\n"
    "および implement の launch / wake ターンは非終端（batch: これらのターンは\n"
    "最後の assistant メッセージとして\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
    "`## Result on a non-terminal turn` が定める結果のみを出す）。\n"
    "\n"
)

BASE_COMMIT_OPENING_PARAGRAPH = (
    "`--batch` 実行では、そのターンでランが同 SSOT の定める終端状態に達した\n"
    "場合、その終端状態に達したターンの最後の assistant メッセージの全体を\n"
    "構造化結果とする。Step C の完了処理・`--once` のフェーズ境界・下記に\n"
    "列挙する終端の停止条件は、いずれもこの条件が成り立つ場合の列挙であり、\n"
    "条件に対する追加の制限ではない。キーの集合・順序・エスケープ・値の集合は\n"
    "`references/batch-terminal-line.md` を唯一の SSOT とし、ここでは\n"
    "「いつ出すか」だけを定める。出力の直前に\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` を Read し、\n"
    "そこに定義されたキーの集合・順序・値の集合をそのまま使う。ランが終端状態\n"
    "に達しないままターンを終える場合 — 停止条件 5 の待機ターン、implement\n"
    "フェーズの launch ターン、wake ターン — は、そのターンの最後の assistant\n"
    "メッセージが `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
    "`## Result on a non-terminal turn` が定める結果となる。最後のメッセージが\n"
    "その結果のみを含み、そのターンの他の出力はそれより前のメッセージで出す、\n"
    "という規則は、これらのターンにも同様に適用する。"
)

BASE_COMMIT_NO_RESULT_PARAGRAPH = (
    "ターンが終わる時点でランが終端状態（同 SSOT が定める終端状態のいずれか）\n"
    "に達していない場合は、そのターンの最後の assistant メッセージとして\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
    "`## Result on a non-terminal turn` が定める結果を出す。停止条件 5\n"
    "（implementer の完了通知待ち）はこの規則のインスタンスであり、implement\n"
    "フェーズの launch ターン（起動直後にターンを終える）と wake ターン\n"
    "（補充後にターンを終える）も同様である。"
)

# batch-result-doc-test-drift/task0001: the batch note as it stood after
# emit-batch-result-script/task0003. It names the script and exclusivity and
# keeps both wait forms and the pointer, but fixes stop point `wait` instead
# of leaving the choice to the SSOT's first-match rule, so the matcher must
# reject it.
FIXED_WAIT_BATCH_NOTE = (
    "batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\n"
    "メッセージを `emit-batch-result.py` の出力のみとする（stop point `wait`。\n"
    "下記「バッチ構造化結果」参照。implement の launch / wake ターンについては\n"
    "下記「`--once` のフェーズ境界」の非境界の note も参照）。\n"
    "\n"
)

# A pre-change-shaped line list for the forged stop list: items 1-8 stand in
# as a placeholder; the batch-note slicer reads from the note's own anchor.
FORGED_ITEMS_PLACEHOLDER = "1. 条件 1\n2. 条件 2\n8. 条件 8\n\n"
FORGED_NOTE_TAIL = (
    "条件 1・条件 3 は、batch で verify が系譜 cap または hard cap の到達に\n"
    "より `failed` である場合の例外も含む。\n"
)


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _strip_ws(text):
    # Strip ALL whitespace (not collapse): the document hard-wraps Japanese
    # prose without a space at the break point.
    return re.sub(r"\s+", "", text)


def _sha256_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _paragraphs(section):
    return section.split("\n\n")


def _paragraph_containing(section, anchor):
    for paragraph in _paragraphs(section):
        if anchor in paragraph:
            return paragraph
    raise ValueError(f"no paragraph contains {anchor!r}")


# --- slicers (each reads from its own anchors) -----------------------------


def _batch_note(text):
    return _section(text, BATCH_NOTE_START, BATCH_NOTE_END)


def _items_1_to_8_block(text):
    return _section(text, STOP_LIST_START, BATCH_NOTE_START)


def _non_boundary_note(text):
    return _section(text, NON_BOUNDARY_START, NON_BOUNDARY_END)


def _result_section(text):
    return _section(text, RESULT_HEADING, FILE_END_MARKER)


def _opening_paragraph(text):
    # The paragraph right after the heading.
    return _paragraphs(_result_section(text))[1]


def _paragraph_containing_any(section, anchors):
    for paragraph in _paragraphs(section):
        if any(anchor in paragraph for anchor in anchors):
            return paragraph
    raise ValueError(f"no paragraph contains any of {anchors!r}")


def _no_result_paragraph(text):
    # The occasion list of the script-emission section (or, in a forged
    # section, the former no-result paragraph).
    return _paragraph_containing_any(_result_section(text), NO_RESULT_ANCHORS)


def _cap_paragraph(text):
    return _paragraph_containing(_result_section(text), CAP_ANCHOR)


# --- matchers --------------------------------------------------------------


def _cites_nonterminal_result_section(text):
    """True iff `text` names the SSOT path together with the heading citation
    (the heading follows the path within the same sentence)."""
    stripped = _strip_ws(text)
    path = _strip_ws(SSOT_PATH_CITATION)
    heading = _strip_ws(SSOT_SECTION_CITATION)
    # The path may occur more than once (a Read instruction, then the
    # citation): any occurrence followed closely by the heading counts.
    path_idx = stripped.find(path)
    while path_idx >= 0:
        heading_idx = stripped.find(heading, path_idx)
        if heading_idx < 0:
            return False
        if heading_idx - (path_idx + len(path)) <= CITATION_MAX_DISTANCE:
            return True
        path_idx = stripped.find(path, path_idx + 1)
    return False


def _states_exclusivity(text):
    return "のみ" in text or "だけ" in text


def _batch_note_states_nonterminal_result_only(note):
    """AC-1 (retargeted by emit-batch-result-script/task0003, AC-4, and again
    by batch-result-doc-test-drift/task0001, AC-2): the batch note says the
    wait turn (both forms) ends with only the script's output, leaves the
    choice of stop point to the first-match rule of the SSOT's
    `## Result on a non-terminal turn` (path and heading cited, the word
    first-match present), never fixes stop point `wait`, keeps its pointer to
    the non-boundary note, and does not name the marker line."""
    return (
        _strip_ws(SCRIPT_NAME) in _strip_ws(note)
        and _cites_nonterminal_result_section(note)
        and FIRST_MATCH_WORD in note
        and _strip_ws(FIXED_WAIT_PHRASE) not in _strip_ws(note)
        and "停止条件 5" in note
        and "(a)(b)" in note
        and _states_exclusivity(note)
        and "非境界" in note
        and "マーカー行" not in note
    )


def _stop_point_clause(note):
    """The stop point clause of the batch note, whitespace stripped: from
    「stop point は」 up to the sentence's 「。」."""
    stripped = _strip_ws(note)
    start = stripped.index(_strip_ws(STOP_POINT_CLAUSE_START))
    end = stripped.index("。", start)
    return stripped[start:end]


def _items_1_to_8_digest(text):
    return _sha256_of(_items_1_to_8_block(text))


def _non_boundary_note_states_nonterminal_result(note):
    """AC-2 (retargeted by emit-batch-result-script/task0003, AC-4): the four
    pinned phrases are kept, the batch parenthetical says those turns end with
    only the script's output, the SSOT's non-terminal section stays cited for
    the first-match rule that picks the stop point, and the marker line is not
    named."""
    stripped = _strip_ws(note)
    return (
        all(_strip_ws(phrase) in stripped for phrase in NON_BOUNDARY_KEPT_PHRASES)
        and _strip_ws(SCRIPT_NAME) in stripped
        and _cites_nonterminal_result_section(note)
        and "first-match" in note
        and _states_exclusivity(note)
        and "マーカー行" not in note
    )


def _opening_paragraph_states_nonterminal_result(paragraph):
    """AC-3 (opening paragraph; retargeted by emit-batch-result-script/task0003,
    AC-1): the first paragraph states that the final assistant message is the
    script's standard output with nothing else, names the invocation, no longer
    instructs a Read before output, and has no 「マーカー行とは別物」
    sentence."""
    stripped = _strip_ws(paragraph)
    return (
        _strip_ws(SCRIPT_COMMAND) in stripped
        and _strip_ws("最後の assistant メッセージの全体を") in stripped
        and _strip_ws("標準出力そのもの") in stripped
        and _strip_ws("それ以外の内容を一切含まない") in stripped
        and "マーカー行" not in paragraph
        and _strip_ws("マーカー行とは別物") not in stripped
        and _strip_ws("を Read し") not in stripped
    )


def _no_result_paragraph_states_nonterminal_result(paragraph):
    """AC-3 (occasion list; retargeted by emit-batch-result-script/task0003,
    AC-1): the turn that ends without a terminal state is an occasion of the
    same rule -- stop condition 5, the launch turn and the wake turn, with the
    stop point chosen by the SSOT's `## Result on a non-terminal turn` -- and
    the list no longer says such a turn emits no structured result."""
    stripped = _strip_ws(paragraph)
    return (
        _strip_ws(SSOT_PATH_CITATION) in stripped
        and _strip_ws(SSOT_SECTION_CITATION) in stripped
        and _strip_ws(OCCASION_ANCHOR) in stripped
        and _strip_ws("構造化結果を出力しない") not in stripped
        and "停止条件 5" in paragraph
        and _strip_ws("launch ターン") in stripped
        and _strip_ws("wake ターン") in stripped
    )


def _cap_paragraph_states_one_terminal_result_per_run(paragraph):
    """AC-4: one TERMINAL result per run, never the unconditional pre-change
    sentence as a substring; the Step C report first and the result last are
    kept."""
    stripped = _strip_ws(paragraph)
    return (
        _strip_ws(PRE_CHANGE_ONE_RESULT_SENTENCE) not in stripped
        and _strip_ws("終端の構造化結果は 1 走行につき 1 件") in stripped
        and _strip_ws(CAP_ORDERING_SENTENCE) in stripped
    )


def _find_sc3_violations(text):
    """AC-5: SC3's forbidden literals (whole-file absence guard)."""
    violations = []
    for literal in SC3_BARE_LITERALS:
        if literal in text:
            violations.append(f"literal {literal!r} present")
    for code in SC3_REASON_CODES:
        if code in text:
            violations.append(f"reason code {code!r} present")
    for shape in SC3_SHAPES:
        if shape in text:
            violations.append(f"shape {shape!r} present")
    if all(token in text for token in SC3_KEY_TOKENS):
        violations.append("all eight key tokens present together")
    return violations


def _find_key_or_value_statements(passage):
    """AC-5, stricter scope for the edited passages: they state no key token
    at all (not only the whole group) and none of SC3's literals."""
    problems = _find_sc3_violations(passage)
    for token in SC3_KEY_TOKENS:
        if token in passage:
            problems.append(f"key token {token!r} present")
    return problems


# ===========================================================================
# AC-1: the batch note after the stop list
# ===========================================================================


class TestBatchNoteAfterStopList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.note = _batch_note(cls.text)

    def test_note_states_wait_turn_ends_with_only_the_nonterminal_result(self):
        # Name kept so recorded test IDs stay valid; since
        # emit-batch-result-script/task0003 the wait turn's final assistant
        # message is the script's output, only; since
        # batch-result-doc-test-drift/task0001 the stop point is chosen by the
        # first-match rule of the SSOT, not fixed by the note.
        self.assertTrue(
            _batch_note_states_nonterminal_result_only(self.note),
            "expected the batch note to say that stop condition 5's wait turn "
            "(both forms) ends with only the output of emit-batch-result.py, "
            "with the stop point chosen by the first-match rule of the SSOT's "
            "`## Result on a non-terminal turn`",
        )

    def test_note_does_not_name_the_marker_line(self):
        self.assertNotIn("マーカー行", self.note)

    def test_note_opens_with_the_pinned_phrase_and_no_longer_cites_the_ssot(self):
        # Name kept so recorded test IDs stay valid. AC-4
        # (emit-batch-result-script/task0003): the note still opens with the
        # pinned phrase; the text of the final message is the script's output,
        # so the note does not cite the SSOT for it. AC-2
        # (batch-result-doc-test-drift/task0001): the SSOT is cited for the
        # stop point only -- the citation sits in the stop point clause, after
        # 「stop point は」, and the note does not say the SSOT defines the
        # result.
        self.assertTrue(self.note.startswith(BATCH_NOTE_START))
        clause = _stop_point_clause(self.note)
        self.assertTrue(_cites_nonterminal_result_section(clause))
        self.assertIn(FIRST_MATCH_WORD, clause)
        self.assertNotIn(_strip_ws(SSOT_DEFINES_RESULT_PHRASE), _strip_ws(self.note))
        self.assertNotIn(_strip_ws(FIXED_WAIT_PHRASE), _strip_ws(self.note))

    def test_note_keeps_the_pointer_to_the_non_boundary_note(self):
        self.assertIn(
            _strip_ws("launch / wake ターンについては下記「`--once` のフェーズ境界」の非境界の note も参照"),
            _strip_ws(self.note),
        )


def _forged_stop_list(note):
    return (
        f"{STOP_LIST_START}\n\n{FORGED_ITEMS_PLACEHOLDER}{note}\n{FORGED_NOTE_TAIL}"
    )


class TestBatchNoteMatcherCanFail(unittest.TestCase):
    """Negative proof + non-vacuity for the batch-note matcher."""

    @classmethod
    def setUpClass(cls):
        live = _batch_note(_read(SKILL_PATH))
        cls.live = live
        # The stop point clause of the live note, byte for byte, as the
        # forgeries replace it.
        cls.live_clause = (
            "stop point は\n"
            "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
            "`## Result on a non-terminal turn` の first-match 規則で選ぶ。"
        )
        # Single-defect forgeries built from the live (accepted) note.
        cls.without_script = live.replace(SCRIPT_NAME, "結果")
        cls.without_first_match_citation = live.replace(cls.live_clause, "")
        cls.with_fixed_wait = live.replace(cls.live_clause, "stop point `wait`。")
        cls.without_first_match_word = live.replace("first-match 規則", "規則")
        cls.without_heading_citation = live.replace(SSOT_SECTION_CITATION, "")
        cls.with_marker_line = live.replace("の出力のみとする", "の出力とマーカー行のみとする")
        cls.without_exclusivity = live.replace("のみ", "")

    def test_matcher_rejects_pre_change_note(self):
        forged = _batch_note(_forged_stop_list(PRE_CHANGE_BATCH_NOTE))
        self.assertFalse(_batch_note_states_nonterminal_result_only(forged))

    def test_matcher_rejects_base_commit_note(self):
        # The note as it stood before the script took over: it cites the
        # SSOT's non-terminal result section and states exclusivity, but never
        # names the script or the first-match rule.
        forged = _batch_note(_forged_stop_list(BASE_COMMIT_BATCH_NOTE))
        self.assertFalse(_batch_note_states_nonterminal_result_only(forged))

    def test_matcher_rejects_the_fixed_wait_note(self):
        # The note as it stood after emit-batch-result-script/task0003: it
        # names the script and fixes stop point `wait`, with no citation of
        # the first-match rule.
        forged = _batch_note(_forged_stop_list(FIXED_WAIT_BATCH_NOTE))
        self.assertFalse(_batch_note_states_nonterminal_result_only(forged))

    def test_forged_notes_are_well_formed_and_found(self):
        forged = _batch_note(_forged_stop_list(PRE_CHANGE_BATCH_NOTE))
        # The slicer finds the pre-change note and it genuinely carries the
        # old pointer and the marker line, so the rejection above exercises
        # the script / marker-line checks, not a slicing defect.
        self.assertIn("batch-mode.md", forged)
        self.assertIn("マーカー行", forged)
        self.assertIn("(a)(b)", forged)
        self.assertIn("停止条件 5", forged)
        # The base-commit forgery is well formed too: it carries the pinned
        # opening, both forms, the exclusivity wording, the pointer to the
        # non-boundary note and the SSOT citation, and lacks only the script
        # and the first-match rule.
        base_forged = _batch_note(_forged_stop_list(BASE_COMMIT_BATCH_NOTE))
        self.assertTrue(base_forged.startswith(BATCH_NOTE_START))
        self.assertIn("(a)(b)", base_forged)
        self.assertIn("停止条件 5", base_forged)
        self.assertTrue(_states_exclusivity(base_forged))
        self.assertIn("非境界", base_forged)
        self.assertNotIn("マーカー行", base_forged)
        self.assertTrue(_cites_nonterminal_result_section(base_forged))
        self.assertNotIn(SCRIPT_NAME, base_forged)
        self.assertNotIn(FIRST_MATCH_WORD, base_forged)
        # The fixed-`wait` forgery is well formed too: it carries the pinned
        # opening, both forms, the script name, the exclusivity wording and the
        # pointer to the non-boundary note, and lacks only the citation of the
        # first-match rule while fixing stop point `wait`.
        fixed = _batch_note(_forged_stop_list(FIXED_WAIT_BATCH_NOTE))
        self.assertTrue(fixed.startswith(BATCH_NOTE_START))
        self.assertIn("(a)(b)", fixed)
        self.assertIn("停止条件 5", fixed)
        self.assertIn(SCRIPT_NAME, fixed)
        self.assertTrue(_states_exclusivity(fixed))
        self.assertIn("非境界", fixed)
        self.assertNotIn("マーカー行", fixed)
        self.assertIn(FIXED_WAIT_PHRASE, fixed)
        self.assertFalse(_cites_nonterminal_result_section(fixed))
        self.assertNotIn(FIRST_MATCH_WORD, fixed)
        # The single-defect forgeries differ from the live note in exactly
        # the intended way.
        live = self.live
        self.assertTrue(_batch_note_states_nonterminal_result_only(live))
        self.assertIn(self.live_clause, live)
        self.assertNotIn(SCRIPT_NAME, self.without_script)
        self.assertNotIn(SSOT_SECTION_CITATION, self.without_first_match_citation)
        self.assertNotIn(FIRST_MATCH_WORD, self.without_first_match_citation)
        self.assertNotIn(FIXED_WAIT_PHRASE, self.without_first_match_citation)
        self.assertIn(SCRIPT_NAME, self.without_first_match_citation)
        self.assertIn("(a)(b)", self.without_first_match_citation)
        self.assertTrue(_states_exclusivity(self.without_first_match_citation))
        self.assertIn("非境界", self.without_first_match_citation)
        self.assertIn(FIXED_WAIT_PHRASE, self.with_fixed_wait)
        self.assertNotIn(SSOT_SECTION_CITATION, self.with_fixed_wait)
        self.assertNotIn(FIRST_MATCH_WORD, self.with_fixed_wait)
        self.assertIn(SCRIPT_NAME, self.with_fixed_wait)
        self.assertIn("(a)(b)", self.with_fixed_wait)
        self.assertTrue(_states_exclusivity(self.with_fixed_wait))
        self.assertIn("非境界", self.with_fixed_wait)
        self.assertNotIn(FIRST_MATCH_WORD, self.without_first_match_word)
        self.assertTrue(_cites_nonterminal_result_section(self.without_first_match_word))
        self.assertNotIn(SSOT_SECTION_CITATION, self.without_heading_citation)
        self.assertIn(FIRST_MATCH_WORD, self.without_heading_citation)
        self.assertIn("マーカー行", self.with_marker_line)
        self.assertFalse(_states_exclusivity(self.without_exclusivity))

    def test_matcher_rejects_note_without_the_script(self):
        self.assertFalse(_batch_note_states_nonterminal_result_only(self.without_script))

    def test_matcher_rejects_note_without_the_wait_stop_point(self):
        # Name kept so recorded test IDs stay valid. Since
        # batch-result-doc-test-drift/task0001 the note names no stop point
        # itself; the forgery drops the stop point clause, with its citation
        # of the SSOT and of the first-match rule.
        self.assertFalse(
            _batch_note_states_nonterminal_result_only(self.without_first_match_citation)
        )

    def test_matcher_rejects_note_with_the_fixed_wait_stop_point_put_back(self):
        self.assertFalse(_batch_note_states_nonterminal_result_only(self.with_fixed_wait))

    def test_matcher_rejects_note_missing_one_half_of_the_citation(self):
        # The citation is the heading together with the word first-match:
        # dropping either half alone is rejected.
        self.assertFalse(
            _batch_note_states_nonterminal_result_only(self.without_first_match_word)
        )
        self.assertFalse(
            _batch_note_states_nonterminal_result_only(self.without_heading_citation)
        )

    def test_matcher_rejects_note_naming_the_marker_line(self):
        self.assertFalse(_batch_note_states_nonterminal_result_only(self.with_marker_line))

    def test_matcher_rejects_note_without_exclusivity(self):
        self.assertFalse(_batch_note_states_nonterminal_result_only(self.without_exclusivity))


class TestItems1To8Unchanged(unittest.TestCase):
    """AC-1: the heading's lead-in and items 1-8 are unchanged (digest of the
    block up to the batch note, taken from the base revision)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)

    def test_items_1_to_8_digest_matches_the_base_revision(self):
        self.assertEqual(_items_1_to_8_digest(self.text), BASE_ITEMS_1_TO_8_SHA256)

    def test_block_extractor_reads_up_to_the_batch_note(self):
        block = _items_1_to_8_block(f"x\n{STOP_LIST_START}\n\nbody\n\n{BATCH_NOTE_START}\nmore")
        self.assertEqual(block, f"{STOP_LIST_START}\n\nbody\n\n")
        self.assertIn("8. Step A の事前見積り", _items_1_to_8_block(self.text))
        self.assertNotIn(BATCH_NOTE_START, _items_1_to_8_block(self.text))

    def test_digest_changes_on_a_one_character_edit(self):
        block = _items_1_to_8_block(self.text)
        self.assertEqual(_sha256_of(block), BASE_ITEMS_1_TO_8_SHA256)
        for edited in (
            block.replace("スタック", "スタック状態", 1),
            block.replace("2 回連続", "3 回連続", 1),
            block.replace("8. ", "9. ", 1),
        ):
            self.assertNotEqual(edited, block)
            self.assertNotEqual(_sha256_of(edited), BASE_ITEMS_1_TO_8_SHA256)


# ===========================================================================
# AC-2: the non-boundary note
# ===========================================================================


class TestNonBoundaryNote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.note = _non_boundary_note(cls.text)

    def test_note_keeps_pinned_phrases_and_cites_the_nonterminal_result(self):
        # Name kept so recorded test IDs stay valid: the note still cites the
        # SSOT's non-terminal result section (for the first-match rule that
        # picks the stop point) and now says the turns end with the script's
        # output.
        self.assertTrue(
            _non_boundary_note_states_nonterminal_result(self.note),
            "expected the non-boundary note to keep its pinned phrases, to "
            "say those turns end with only the output of "
            "emit-batch-result.py, and to cite the SSOT's non-terminal "
            "result section for the first-match rule",
        )

    def test_each_kept_phrase_is_present(self):
        stripped = _strip_ws(self.note)
        for phrase in NON_BOUNDARY_KEPT_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(_strip_ws(phrase), stripped)

    def test_note_does_not_name_the_marker_line(self):
        self.assertNotIn("マーカー行", self.note)

    def test_note_no_longer_says_the_ssot_defines_the_result_text(self):
        # AC-4: the SSOT is cited for the stop point only; it is no longer
        # said to define the result the turn ends with.
        self.assertNotIn(_strip_ws("が定める結果のみを出す"), _strip_ws(self.note))


class TestNonBoundaryNoteMatcherCanFail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live = _non_boundary_note(_read(SKILL_PATH))
        cls.live = live
        cls.without_script = live.replace(SCRIPT_NAME, "結果")
        cls.without_heading = live.replace(SSOT_SECTION_CITATION, "")
        cls.with_marker_line = live.replace("の出力のみを出す", "の出力とマーカー行のみを出す")
        cls.without_kept_phrase = live.replace("停止条件 5", "停止条件")

    def test_matcher_rejects_pre_change_note(self):
        forged = _non_boundary_note(
            f"{PRE_CHANGE_NON_BOUNDARY_NOTE}{NON_BOUNDARY_END}\n"
        )
        self.assertFalse(_non_boundary_note_states_nonterminal_result(forged))

    def test_matcher_rejects_base_commit_note(self):
        # The note as it stood before the script took over: it cites the
        # SSOT's non-terminal result section with exclusivity and keeps every
        # pinned phrase, but never names the script.
        forged = _non_boundary_note(
            f"{BASE_COMMIT_NON_BOUNDARY_NOTE}{NON_BOUNDARY_END}\n"
        )
        self.assertFalse(_non_boundary_note_states_nonterminal_result(forged))

    def test_forged_notes_are_well_formed_and_found(self):
        forged = _non_boundary_note(
            f"{PRE_CHANGE_NON_BOUNDARY_NOTE}{NON_BOUNDARY_END}\n"
        )
        # The pre-change note carries every kept phrase, so the rejection
        # exercises the script / marker-line checks, not the kept phrases.
        stripped = _strip_ws(forged)
        for phrase in NON_BOUNDARY_KEPT_PHRASES:
            self.assertIn(_strip_ws(phrase), stripped)
        self.assertIn("マーカー行", forged)
        self.assertIn("batch-mode.md", forged)
        # The base-commit forgery is well formed: every kept phrase, the SSOT
        # citation and exclusivity, but no script and no first-match wording.
        base_forged = _non_boundary_note(
            f"{BASE_COMMIT_NON_BOUNDARY_NOTE}{NON_BOUNDARY_END}\n"
        )
        base_stripped = _strip_ws(base_forged)
        for phrase in NON_BOUNDARY_KEPT_PHRASES:
            self.assertIn(_strip_ws(phrase), base_stripped)
        self.assertTrue(_cites_nonterminal_result_section(base_forged))
        self.assertTrue(_states_exclusivity(base_forged))
        self.assertNotIn("マーカー行", base_forged)
        self.assertNotIn(SCRIPT_NAME, base_forged)
        self.assertNotIn("first-match", base_forged)
        self.assertTrue(_non_boundary_note_states_nonterminal_result(self.live))
        self.assertNotIn(SCRIPT_NAME, self.without_script)
        self.assertNotIn(SSOT_SECTION_CITATION, self.without_heading)
        self.assertIn("マーカー行", self.with_marker_line)
        self.assertNotIn(_strip_ws("停止条件 5"), _strip_ws(self.without_kept_phrase))

    def test_matcher_rejects_note_without_the_script(self):
        self.assertFalse(_non_boundary_note_states_nonterminal_result(self.without_script))

    def test_matcher_rejects_note_without_the_heading_citation(self):
        self.assertFalse(_non_boundary_note_states_nonterminal_result(self.without_heading))

    def test_matcher_rejects_note_naming_the_marker_line(self):
        self.assertFalse(_non_boundary_note_states_nonterminal_result(self.with_marker_line))

    def test_matcher_rejects_note_missing_a_kept_phrase(self):
        self.assertFalse(
            _non_boundary_note_states_nonterminal_result(self.without_kept_phrase)
        )


# ===========================================================================
# AC-4 (emit-batch-result-script/task0003): the batch モードの終了行 note and
# the markers of the `--once` section
# ===========================================================================

ENDING_NOTE_START = "**batch モードの終了行**"
ENDING_NOTE_END = "## 停止時の報告"
ONCE_SECTION_MARKERS = (
    "**非境界**",
    "**`--pr` との関係**",
    "**batch モードの終了行**",
)

BASE_COMMIT_BATCH_ENDING_NOTE = (
    "**batch モードの終了行**: batch モードで `--once` 指定のターンが上記いずれ\n"
    "かの境界で終わるとき、`${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の\n"
    "出力抑制規律に従い、下記「バッチ構造化結果」が定める構造化結果以外の\n"
    "ナラティブは一切出さない。\n"
    "\n"
)


def _batch_ending_note(text):
    return _section(text, ENDING_NOTE_START, ENDING_NOTE_END)


def _batch_ending_note_states_script_output_only(note):
    """AC-4: the batch モードの終了行 note says the turn emits only the
    script's output, and no other narration; it keeps its pointer to the
    output-suppression discipline."""
    stripped = _strip_ws(note)
    return (
        _strip_ws(f"`{SCRIPT_NAME}`の出力以外のナラティブは一切出さない") in stripped
        and "batch-mode.md" in note
        and "マーカー行" not in note
    )


class TestBatchEndingNote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.note = _batch_ending_note(cls.text)

    def test_note_says_the_turn_emits_only_the_script_output(self):
        self.assertTrue(
            _batch_ending_note_states_script_output_only(self.note),
            "expected the batch モードの終了行 note to say that the turn "
            "emits no narration other than the output of emit-batch-result.py",
        )

    def test_the_three_markers_of_the_once_section_are_present(self):
        section = _section(self.text, "## `--once` のフェーズ境界", ENDING_NOTE_END)
        for marker in ONCE_SECTION_MARKERS:
            with self.subTest(marker=marker):
                self.assertEqual(section.count(marker), 1)


class TestBatchEndingNoteMatcherCanFail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live = _batch_ending_note(_read(SKILL_PATH))
        cls.live = live
        cls.without_script = live.replace(SCRIPT_NAME, "結果")
        cls.without_pointer = live.replace("batch-mode.md", "別紙")
        cls.with_marker_line = live + "マーカー行を出す。"

    def test_matcher_rejects_base_commit_note(self):
        # The note as it stood before the script took over: it names the
        # structured result, not the script's output.
        forged = _batch_ending_note(
            f"{BASE_COMMIT_BATCH_ENDING_NOTE}{ENDING_NOTE_END}\n"
        )
        self.assertFalse(_batch_ending_note_states_script_output_only(forged))

    def test_forged_notes_are_well_formed_and_found(self):
        forged = _batch_ending_note(
            f"{BASE_COMMIT_BATCH_ENDING_NOTE}{ENDING_NOTE_END}\n"
        )
        # The base-commit forgery keeps the pointer and the exclusivity
        # clause, so the rejection is attributable to the missing script.
        self.assertEqual(forged, BASE_COMMIT_BATCH_ENDING_NOTE)
        self.assertIn("batch-mode.md", forged)
        self.assertIn(_strip_ws("以外のナラティブは一切出さない"), _strip_ws(forged))
        self.assertNotIn(SCRIPT_NAME, forged)
        self.assertTrue(_batch_ending_note_states_script_output_only(self.live))
        self.assertNotIn(SCRIPT_NAME, self.without_script)
        self.assertNotIn("batch-mode.md", self.without_pointer)
        self.assertIn("マーカー行", self.with_marker_line)

    def test_matcher_rejects_note_without_the_script(self):
        self.assertFalse(_batch_ending_note_states_script_output_only(self.without_script))

    def test_matcher_rejects_note_without_the_discipline_pointer(self):
        self.assertFalse(_batch_ending_note_states_script_output_only(self.without_pointer))

    def test_matcher_rejects_note_naming_the_marker_line(self):
        self.assertFalse(_batch_ending_note_states_script_output_only(self.with_marker_line))


# ===========================================================================
# AC-3: the batch structured result section (opening + no-result paragraphs)
# ===========================================================================


class TestResultSectionNonterminalParagraphs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _result_section(cls.text)
        cls.opening = _opening_paragraph(cls.text)
        cls.no_result = _no_result_paragraph(cls.text)

    def test_section_no_longer_calls_the_result_a_different_thing_from_the_marker_line(self):
        self.assertNotIn(_strip_ws("マーカー行とは別物"), _strip_ws(self.section))
        self.assertNotIn("マーカー行", self.section)

    def test_section_no_longer_states_a_non_terminal_turn_emits_no_result(self):
        self.assertNotIn(_strip_ws("構造化結果を出力しない"), _strip_ws(self.section))

    def test_opening_paragraph_states_the_nonterminal_result(self):
        # Name kept so recorded test IDs stay valid: the opening paragraph is
        # now the emission rule -- the final assistant message is the
        # script's standard output, nothing else -- that every occasion below,
        # the non-terminal ones included, falls under.
        self.assertTrue(
            _opening_paragraph_states_nonterminal_result(self.opening),
            "expected the opening paragraph to state that the final "
            "assistant message is the standard output of "
            "emit-batch-result.py and nothing else",
        )

    def test_no_result_paragraph_states_the_nonterminal_result(self):
        # Name kept so recorded test IDs stay valid: the former no-result
        # paragraph is now the occasion list; its non-terminal occasion names
        # the wait, launch and wake turns and the SSOT's section that picks
        # the stop point.
        self.assertTrue(
            _no_result_paragraph_states_nonterminal_result(self.no_result),
            "expected the occasion list to name the wait, launch and wake "
            "turns and to cite the SSOT's non-terminal result section",
        )

    def test_occasion_list_keeps_the_terminal_state_definition(self):
        self.assertIn(
            _strip_ws("ランが終端状態に達したターン"), _strip_ws(self.no_result)
        )

    def test_occasion_list_names_the_terminal_occasions_by_the_coverage_table(self):
        # AC-3 (emit-batch-result-script/task0003): the terminal occasions are
        # named by citing the SSOT's `## Stop point coverage` table, so the
        # stop report's reference to the stop points the section enumerates
        # still resolves.
        stripped = _strip_ws(self.no_result)
        self.assertIn(_strip_ws(SSOT_PATH_CITATION), stripped)
        self.assertIn(_strip_ws("## Stop point coverage"), stripped)
        self.assertIn(_strip_ws("Step C の完了処理"), stripped)
        self.assertIn(_strip_ws("`--once` のフェーズ境界で終わるターン"), stripped)


class TestResultSectionMatchersCanFail(unittest.TestCase):
    """Negative proofs over forged sections whose paragraphs are the real
    pre-change wording; the matcher for the other paragraph accepts the live
    one, so each rejection is attributable to its own paragraph."""

    @classmethod
    def setUpClass(cls):
        live = _read(SKILL_PATH)
        cls.live_opening = _opening_paragraph(live)
        cls.live_no_result = _no_result_paragraph(live)
        cls.live_cap = _cap_paragraph(live)

    def _forged(self, opening, no_result):
        return (
            f"{RESULT_HEADING}\n\n{opening}\n\n"
            f"{no_result}\n\n{self.live_cap}\n\n{FILE_END_MARKER}\n"
        )

    def test_forged_sections_are_well_formed_and_found(self):
        forged_opening = self._forged(PRE_CHANGE_OPENING_PARAGRAPH, self.live_no_result)
        forged_no_result = self._forged(self.live_opening, PRE_CHANGE_NO_RESULT_PARAGRAPH)
        # The slicers find the forged paragraphs, and each genuinely carries
        # the pre-change sentence under test.
        self.assertEqual(_opening_paragraph(forged_opening), PRE_CHANGE_OPENING_PARAGRAPH)
        self.assertIn("マーカー行とは別物", _strip_ws(_opening_paragraph(forged_opening)))
        self.assertEqual(_no_result_paragraph(forged_no_result), PRE_CHANGE_NO_RESULT_PARAGRAPH)
        self.assertIn(
            _strip_ws("構造化結果を出力しない"),
            _strip_ws(_no_result_paragraph(forged_no_result)),
        )
        # The paragraphs kept from the live text are accepted by their own
        # matchers.
        self.assertTrue(
            _opening_paragraph_states_nonterminal_result(_opening_paragraph(forged_no_result))
        )
        self.assertTrue(
            _no_result_paragraph_states_nonterminal_result(_no_result_paragraph(forged_opening))
        )

    def test_opening_matcher_rejects_pre_change_opening_paragraph(self):
        forged = self._forged(PRE_CHANGE_OPENING_PARAGRAPH, self.live_no_result)
        self.assertFalse(
            _opening_paragraph_states_nonterminal_result(_opening_paragraph(forged))
        )

    def test_no_result_matcher_rejects_pre_change_no_result_paragraph(self):
        forged = self._forged(self.live_opening, PRE_CHANGE_NO_RESULT_PARAGRAPH)
        self.assertFalse(
            _no_result_paragraph_states_nonterminal_result(_no_result_paragraph(forged))
        )

    def test_opening_matcher_rejects_base_commit_opening_paragraph(self):
        # The paragraph as it stood before the script took over: it says the
        # final message is the structured result and tells the model to Read
        # the SSOT immediately before output; it never names the script.
        forged = self._forged(BASE_COMMIT_OPENING_PARAGRAPH, self.live_no_result)
        self.assertEqual(_opening_paragraph(forged), BASE_COMMIT_OPENING_PARAGRAPH)
        self.assertFalse(
            _opening_paragraph_states_nonterminal_result(_opening_paragraph(forged))
        )

    def test_no_result_matcher_rejects_base_commit_no_result_paragraph(self):
        # The paragraph as it stood before the script took over: it cites the
        # SSOT's non-terminal result section and names all three turns, but
        # states the SSOT's result, not the script's output, and carries no
        # occasion list.
        forged = self._forged(self.live_opening, BASE_COMMIT_NO_RESULT_PARAGRAPH)
        self.assertEqual(_no_result_paragraph(forged), BASE_COMMIT_NO_RESULT_PARAGRAPH)
        self.assertFalse(
            _no_result_paragraph_states_nonterminal_result(_no_result_paragraph(forged))
        )

    def test_base_commit_paragraphs_are_well_formed_and_found(self):
        # Non-vacuity guard for the two rejections above: each forged
        # paragraph carries what the live matcher would otherwise accept
        # (the SSOT citation, the three turns), so the rejection is
        # attributable to the missing script wording only.
        stripped_opening = _strip_ws(BASE_COMMIT_OPENING_PARAGRAPH)
        self.assertIn(_strip_ws("最後の assistant メッセージの全体を"), stripped_opening)
        self.assertIn(_strip_ws("を Read し"), stripped_opening)
        self.assertNotIn(SCRIPT_NAME, BASE_COMMIT_OPENING_PARAGRAPH)
        stripped_no_result = _strip_ws(BASE_COMMIT_NO_RESULT_PARAGRAPH)
        self.assertIn(_strip_ws(SSOT_PATH_CITATION), stripped_no_result)
        self.assertIn(_strip_ws(SSOT_SECTION_CITATION), stripped_no_result)
        self.assertIn(_strip_ws("launch ターン"), stripped_no_result)
        self.assertIn(_strip_ws("wake ターン"), stripped_no_result)
        self.assertNotIn(OCCASION_ANCHOR, BASE_COMMIT_NO_RESULT_PARAGRAPH)

    def test_opening_matcher_rejects_live_paragraph_with_the_different_thing_sentence(self):
        forged = self.live_opening + "この構造化結果は、マーカー行とは別物である。"
        self.assertFalse(_opening_paragraph_states_nonterminal_result(forged))

    def test_opening_matcher_rejects_live_paragraph_with_a_read_instruction(self):
        forged = (
            self.live_opening
            + "出力の直前に `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` を Read し、"
        )
        self.assertFalse(_opening_paragraph_states_nonterminal_result(forged))

    def test_no_result_matcher_rejects_live_paragraph_with_the_no_result_sentence(self):
        forged = self.live_no_result + "この場合、構造化結果を出力しない。"
        self.assertFalse(_no_result_paragraph_states_nonterminal_result(forged))


# ===========================================================================
# AC-4: the cap-reached paragraph
# ===========================================================================


class TestCapReachedParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.paragraph = _cap_paragraph(cls.text)

    def test_paragraph_states_one_terminal_result_per_run(self):
        self.assertTrue(
            _cap_paragraph_states_one_terminal_result_per_run(self.paragraph),
            "expected the cap-reached paragraph to state one terminal result "
            "per run, keeping the Step C report first and the result last",
        )

    def test_paragraph_does_not_contain_the_unconditional_pre_change_sentence(self):
        self.assertNotIn(_strip_ws(PRE_CHANGE_ONE_RESULT_SENTENCE), _strip_ws(self.paragraph))
        self.assertNotIn(PRE_CHANGE_ONE_RESULT_SENTENCE, self.paragraph)

    def test_paragraph_keeps_the_step_c_report_first_and_the_result_last(self):
        self.assertIn(_strip_ws(CAP_ORDERING_SENTENCE), _strip_ws(self.paragraph))


class TestCapParagraphMatcherCanFail(unittest.TestCase):
    def test_matcher_rejects_pre_change_paragraph(self):
        forged = _cap_paragraph(
            f"{RESULT_HEADING}\n\n{PRE_CHANGE_CAP_PARAGRAPH}\n\n{FILE_END_MARKER}\n"
        )
        self.assertFalse(_cap_paragraph_states_one_terminal_result_per_run(forged))

    def test_forged_paragraph_is_well_formed_and_found(self):
        forged = _cap_paragraph(
            f"{RESULT_HEADING}\n\n{PRE_CHANGE_CAP_PARAGRAPH}\n\n{FILE_END_MARKER}\n"
        )
        self.assertEqual(forged, PRE_CHANGE_CAP_PARAGRAPH)
        # It carries the unconditional sentence and the ordering sentence, so
        # the rejection exercises the one-result-per-run qualification only.
        self.assertIn(_strip_ws(PRE_CHANGE_ONE_RESULT_SENTENCE), _strip_ws(forged))
        self.assertIn(_strip_ws(CAP_ORDERING_SENTENCE), _strip_ws(forged))

    def test_matcher_rejects_paragraph_that_drops_the_ordering(self):
        live = _cap_paragraph(_read(SKILL_PATH))
        self.assertTrue(_cap_paragraph_states_one_terminal_result_per_run(live))
        dropped = live.replace("先に出力してから", "出力してから")
        self.assertNotEqual(dropped, live)
        self.assertFalse(_cap_paragraph_states_one_terminal_result_per_run(dropped))


# ===========================================================================
# AC-5: no SC3 literal, no key or value of the result
# ===========================================================================


class TestNoSc3LiteralInSkillMd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)

    def test_whole_file_contains_no_sc3_literal(self):
        self.assertEqual(_find_sc3_violations(self.text), [])

    def test_edited_passages_state_neither_keys_nor_values(self):
        passages = {
            "batch note": _batch_note(self.text),
            "non-boundary note": _non_boundary_note(self.text),
            "batch ending note": _batch_ending_note(self.text),
            "opening paragraph": _opening_paragraph(self.text),
            "no-result paragraph": _no_result_paragraph(self.text),
        }
        for label, passage in passages.items():
            with self.subTest(passage=label):
                self.assertEqual(_find_key_or_value_statements(passage), [])


class TestSc3LiteralMatcherCanFail(unittest.TestCase):
    FORGERIES = {
        "bare state value": "この結果の値は phase_done とする。",
        "reason code": "reason code step_stuck を使う。",
        "sentinel": "step は no-step とする。",
        "state shape": "state=stopped を出す。",
        "step shape": "step=verify を出す。",
        "reason shape": "reason=none を出す。",
        "marker prefix": "EM_WORKFLOW_PROGRESS: を出す。",
        "terminal prefix": "EM_WORKFLOW_TERMINAL: を出す。",
        "all eight keys": " ".join(SC3_KEY_TOKENS),
    }

    def test_forged_literals_are_present_in_the_forgeries(self):
        self.assertIn("phase_done", self.FORGERIES["bare state value"])
        self.assertIn("step_stuck", self.FORGERIES["reason code"])
        self.assertIn("no-step", self.FORGERIES["sentinel"])
        self.assertIn("state=", self.FORGERIES["state shape"])
        self.assertIn("step=", self.FORGERIES["step shape"])
        self.assertIn("reason=", self.FORGERIES["reason shape"])
        self.assertIn("EM_WORKFLOW_PROGRESS:", self.FORGERIES["marker prefix"])
        self.assertIn("EM_WORKFLOW_TERMINAL:", self.FORGERIES["terminal prefix"])
        self.assertTrue(all(t in self.FORGERIES["all eight keys"] for t in SC3_KEY_TOKENS))
        self.assertEqual(_find_sc3_violations("ordinary prose with `detail` only."), [])

    def test_matcher_rejects_each_forged_literal(self):
        for label, forged in self.FORGERIES.items():
            with self.subTest(forgery=label):
                self.assertTrue(_find_sc3_violations(forged))

    def test_passage_matcher_rejects_a_single_key_token(self):
        self.assertTrue(_find_key_or_value_statements("値は `detail` に入る。"))
        self.assertEqual(_find_key_or_value_statements("値は入る。"), [])


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """This module imports the Python standard library only."""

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
        self.assertEqual(imported - stdlib_names, set())


if __name__ == "__main__":
    unittest.main()
